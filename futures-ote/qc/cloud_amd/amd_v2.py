from __future__ import annotations
from typing import Any, Dict, List
from ote_indicators import atr, round_to_mintick
from amd_core import LEVELS, fib, htf, fractals, pools, setups, cvd_series, PDArrays, session_of
DG_KEEP = ('mfe_R_hist(<.5,<1,<2,<3,<5,5+)', 'losers_reached_1R', 'losers_reached_2R', 'n_losers', 'be_exits', 'hold_win', 'hold_loss', 'max_win', 'max_loss', 'loss_streak', 'wins_at_least')

def eval_sim(tr, times, horizon_days: int=60, scale: float=1.0):
    import pandas as pd
    if not tr:
        return None
    pv = 2.0
    rows = []
    for x in sorted(tr, key=lambda x: str(x.exit_time)):
        et = pd.Timestamp(x.exit_time).tz_localize(None)
        day = (et + pd.Timedelta(hours=6)).normalize()
        rows.append((pd.Timestamp(x.entry_time).tz_localize(None), day, scale * x.net, -scale * abs(x.mae_points) * pv * x.qty, scale * (abs(x.mfe_points) * pv * x.qty - (x.commission or 0.0))))
    t0, t1 = (pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None))
    starts = pd.date_range(t0.normalize() + pd.Timedelta(days=(7 - t0.weekday()) % 7), t1 - pd.Timedelta(days=horizon_days), freq='7D')
    out = {}
    for plan in ('builder_strict', 'builder_eod', 'rapid'):
        res = {'pass': 0, 'breach': 0, 'open': 0}
        days = []
        i0 = 0
        for st in starts:
            while i0 < len(rows) and rows[i0][0] < st:
                i0 += 1
            end = st + pd.Timedelta(days=horizon_days)
            bal, hi, floor, peak = (0.0, 0.0, -1000.0, 0.0)
            daily: Dict[Any, float] = {}
            cur, dll_hit, status = (None, False, 'open')

            def day_end():
                nonlocal hi, floor
                if plan == 'builder_eod' and bal < floor:
                    return 'breach'
                if plan != 'rapid':
                    hi = max(hi, bal)
                    floor = max(floor, min(hi - 1000.0, 100.0))
                if bal >= 1500 and (plan != 'rapid' or max(daily.values()) <= 0.5 * bal):
                    return 'pass'
                return 'open'
            for i in range(i0, len(rows) + 1):
                et, day, net, mae, mfe = rows[i] if i < len(rows) else (end, None, 0.0, 0.0, 0.0)
                if et >= end or day != cur:
                    if cur is not None:
                        status = day_end()
                        if status != 'open':
                            break
                    if et >= end:
                        break
                    cur, dll_hit = (day, False)
                if dll_hit and plan != 'rapid':
                    continue
                if plan == 'rapid':
                    peak = max(peak, bal + mfe)
                    floor = max(floor, min(peak - 1000.0, 100.0))
                if plan != 'builder_eod' and bal + mae < floor:
                    status = 'breach'
                    break
                bal += net
                daily[day] = daily.get(day, 0.0) + net
                if plan == 'rapid' and bal < floor:
                    status = 'breach'
                    break
                if plan != 'rapid' and daily[day] <= -600:
                    dll_hit = True
            res[status] += 1
            if status == 'pass':
                days.append((cur - st).days)
        n = max(1, len(starts))
        out[plan] = {k: round(100 * v / n, 1) for k, v in res.items()}
        out[plan]['days_med'] = float(pd.Series(days).median()) if days else None
    out['starts'] = len(starts)
    return out

def job(item: str):
    if item.startswith('N:'):
        try:
            from amd_nbx import NJob
        except ImportError:
            from amd_study import NJob
        return NJob(item)
    if item.startswith('X:'):
        try:
            from amd_ext2 import XJob2
        except ImportError:
            from amd_v2 import XJob2
        return XJob2(item)
    if 'V2Job' not in globals():
        raise ValueError(f'{item}: AMD v2 jobs are archived; rebuild with ARCHIVE_AMD_V1 = False')
    return V2Job(item)


# merged from amd/ext2.py
from typing import Any, Dict, List
try:
    from amd_ext import _Sim, _days, _mod, XJob, parse as _parse0, run as _run0, RTH_OPEN
except ImportError:
    from amd_core import _Sim, _days, _mod, XJob, parse as _parse0, run as _run0, RTH_OPEN
SIGMA_GATE = 0.00394

def run_noise_x(bars, ex, lo, hi, gate=0.0, no_trend=False, look=14):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {'gated': 0}
    hist: List[Dict[int, float]] = []
    prev_close = prev_open = None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and (prev_close is not None):
            sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-look:])) / look for mm in moves}
            ydir = (prev_close > prev_open) - (prev_close < prev_open)
            pv_cum = vol_cum = 0.0
            pending = None
            s_now = 0.0
            for k in range(a, b + 1):
                if pending is not None:
                    side = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], 'REV' if side else 'TRAIL')
                    if side and sim.pos is None:
                        ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                        sim.enter(k, T[k], side, O[k], None, None)
                        sim.pos.init_stop = ub if side > 0 else lb
                    pending = None
                    if sim.pos is not None:
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                elif sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                mm = _mod(T[k]) + 1
                if k == b:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], C[k], 'EOD')
                    break
                if mm % 30 == 0 and 10 * 60 <= mm <= 15 * 60 + 30:
                    s_now = sig.get(mm, 0.0)
                    ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                    c = C[k]
                    want = 1 if c > ub else -1 if c < lb else 0
                    if want and (s_now < gate or (no_trend and want == ydir)):
                        diag['gated'] += 1
                        want_new = 0
                    else:
                        want_new = want
                    if sim.pos is not None:
                        p = sim.pos
                        trail = max(ub, vwap) if p.side > 0 else min(lb, vwap)
                        if want == -p.side:
                            pending = want_new
                        elif p.side * (c - trail) < 0:
                            pending = 0
                    elif want_new:
                        pending = want_new
        hist.append(moves)
        prev_close, prev_open = (C[b], op)
    return (sim.closed, diag)

def run_orb_x(bars, ex, lo, hi, m=30, k_tp=10.0, width_cap=0.0, mid_stop=False, look=20, no_trend=False):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    sim, tick = (_Sim(ex), ex.tick)
    diag = {'wide': 0}
    widths: List[float] = []
    yd = 0
    for d, a, b in _days(T, 0, hi):
        yd0, yd = (yd, (C[b] > O[a]) - (C[b] < O[a]))
        e = a
        while e <= b and _mod(T[e]) < RTH_OPEN + m:
            e += 1
        if e > b:
            continue
        rh, rl = (max(H[a:e]), min(L[a:e]))
        w = (rh - rl) / O[a]
        hist = sorted(widths[-look:])
        widths.append(w)
        if a < lo:
            continue
        if width_cap and len(hist) >= look and (w > width_cap * hist[len(hist) // 2]):
            diag['wide'] += 1
            continue
        cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
        start, side = (None, 0)
        for k in range(e, b + 1):
            if H[k] >= rh + tick:
                side, px = (1, max(O[k], rh + tick))
            elif L[k] <= rl - tick:
                side, px = (-1, min(O[k], rl - tick))
            if side and no_trend and (side == yd0):
                break
            if side:
                rng = rh - rl
                if rng < 2 * cost_pts:
                    side = 0
                    break
                stop = (rh + rl) / 2.0 if mid_stop else rl if side > 0 else rh
                stop = round(stop / tick) * tick
                sim.enter(k, T[k], side, px, stop, px + side * k_tp * rng)
                start = k
                break
        if start is None:
            continue
        for k in range(start, b + 1):
            if sim.pos is None:
                break
            sim.bar(k, T[k], sim.pos.entry if k == start else O[k], H[k], L[k], C[k], first=k == start)
            if sim.pos is not None and k == b:
                sim.market_exit(k, T[k], C[k], 'EOD')
    return (sim.closed, diag)
ON_ENTRY, ON_EXIT = ({'A': 18 * 60, 'B': 18 * 60, 'C': 18 * 60}, {'A': 8 * 60 + 25, 'B': 4 * 60, 'C': 8 * 60 + 25})

def run_overnight(bars, ex, lo, hi, variant='A'):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    sim, diag = (_Sim(ex), {'nights': 0, 'skipped_gap': 0, 'skipped_filter': 0})
    rth = {d: (a, b) for d, a, b in _days(T, 0, hi)}
    en_m, ex_m = (ON_ENTRY[variant], ON_EXIT[variant])
    k, n = (max(lo, 1), min(hi, len(T)))
    while k < n:
        if not (_mod(T[k]) >= en_m and (_mod(T[k - 1]) < en_m or T[k - 1].date() != T[k].date())):
            k += 1
            continue
        d0 = T[k].date()
        e = k + 1
        while e < n and (not (T[e].date() > d0 and _mod(T[e]) >= ex_m)):
            e += 1
        if e >= n:
            break
        if (T[e].date() - d0).days != 1:
            diag['skipped_gap'] += 1
            k = e
            continue
        if variant == 'C':
            s = rth.get(d0)
            if s is None or not C[s[1]] < O[s[0]]:
                diag['skipped_filter'] += 1
                k = e
                continue
        diag['nights'] += 1
        sim.enter(k, T[k], 1, O[k], None, None)
        sim.pos.init_stop = O[k] * 0.99
        for j in range(k, e):
            sim.bar(j, T[j], O[j], H[j], L[j], C[j], first=j == k)
        sim.market_exit(e, T[e], O[e], 'TIME')
        k = e + 1
    return (sim.closed, diag)

def parse_x(item: str) -> Dict[str, Any]:
    body = item[2:] if item.startswith('X:') else item
    p = body.split(':')
    if p[0] == 'NOISE' and len(p) > 1 and (p[1] in ('X1', 'X2', 'X3', 'X4', 'X5', 'X6', 'I5', 'I15', 'D2', 'L1030', 'R1')):
        return {'kind': 'noise_exit', 'mode': p[1]}
    if p[0] == 'NOISE' and len(p) > 1 and (p[1] in ('G', 'T')):
        return {'kind': 'noise_x', 'gate': SIGMA_GATE if p[1] == 'G' else 0.0, 'no_trend': p[1] == 'T'}
    if p[0].startswith('ORBB') and len(p) > 2 and (p[2] in ('W', 'M', 'T', 'WT')):
        return {'kind': 'orb_x', 'm': int(p[0][4:]), 'k': float(p[1]), 'w': 1.5 if 'W' in p[2] else 0.0, 'mid': p[2] == 'M', 'nt': 'T' in p[2]}
    if p[0] == 'IMOM':
        return {'kind': 'imom_g' if len(p) < 2 or p[1] == 'G' else 'imom_b'}
    if p[0] == 'COOC':
        return {'kind': 'cooc'}
    if p[0] == 'ON' and len(p) > 1 and (p[1] in ('A', 'B', 'C')):
        return {'kind': 'overnight', 'variant': p[1]}
    if p[0] == 'PRED' and len(p) > 1 and (p[1] in ('BASE', 'MOM', 'LOGIT', 'GBM')):
        return {'kind': 'pred', 'model': p[1]}
    if p[0] == 'FC' and len(p) > 1 and (p[1] in ('BASE', 'SIMPLE', 'LIN', 'GBM')):
        return {'kind': 'fc', 'model': p[1]}
    if p[0] == 'FC2' and len(p) > 1 and (p[1] in ('COV', 'LIN', 'GBM')):
        return {'kind': 'fc2', 'model': p[1]}
    if p[0] == 'FC2C' and len(p) > 1 and (p[1] in ('BASE', 'CA', 'RAND', 'VOL')):
        return {'kind': 'fc2c', 'model': p[1]}
    if p[0] == 'FC2B' and len(p) > 1 and (p[1] in ('OT', 'OTF')):
        return {'kind': 'fc2b', 'model': p[1]}
    if p[0] == 'U' and len(p) > 1 and (p[1] in ('NB', 'OT', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'FH', 'F0', 'FI', 'FR')):
        return {'kind': 'unified', 'pol': p[1]}
    return _parse0(item)

def run_x(bars, ex, window, cfg):
    k0 = cfg['kind']
    if k0 not in ('noise_x', 'orb_x', 'imom_g', 'imom_b', 'cooc', 'noise_exit', 'overnight', 'pred', 'unified', 'fc', 'fc2', 'fc2b', 'fc2c'):
        return _run0(bars, ex, window, cfg)
    T = bars['t']
    lo, hi = (0, len(T))
    if window is not None:
        lo = next((k for k, t in enumerate(T) if t >= window[0]), len(T))
        hi = next((k for k, t in enumerate(T) if t >= window[1]), len(T))
    if k0 == 'noise_exit':
        try:
            from amd_nbexit import run_noise_exit
        except ImportError:
            from amd_v2 import run_noise_exit
        tr, dg = run_noise_exit(bars, ex, lo, hi, cfg['mode'])
    elif k0 == 'noise_x':
        tr, dg = run_noise_x(bars, ex, lo, hi, cfg['gate'], cfg['no_trend'])
    elif k0 == 'overnight':
        tr, dg = run_overnight(bars, ex, lo, hi, cfg['variant'])
    elif k0 == 'pred':
        try:
            from amd_pred import run_pred
        except ImportError:
            from amd_model import run_pred
        tr, dg = run_pred(bars, ex, lo, hi, cfg['model'])
    elif k0 == 'fc':
        try:
            from amd_fc import run_fc
        except ImportError:
            from amd_v2 import run_fc
        tr, dg = run_fc(bars, ex, lo, hi, cfg['model'])
    elif k0 == 'fc2':
        try:
            from amd_fc2 import run_fc2
        except ImportError:
            from amd_study import run_fc2
        tr, dg = run_fc2(bars, ex, lo, hi, cfg['model'])
    elif k0 == 'fc2c':
        try:
            from amd_fc2c import run_fc2c
        except ImportError:
            from amd_v2 import run_fc2c
        tr, dg = run_fc2c(bars, ex, lo, hi, cfg['model'])
    elif k0 == 'fc2b':
        try:
            from amd_fc2b import run_fc2b
        except ImportError:
            from amd_model import run_fc2b
        tr, dg = run_fc2b(bars, ex, lo, hi, cfg['model'])
    elif k0 == 'unified':
        try:
            from amd_unified import run_unified
        except ImportError:
            from amd_model import run_unified
        tr, dg = run_unified(bars, ex, lo, hi, cfg['pol'])
    elif k0 == 'orb_x':
        tr, dg = run_orb_x(bars, ex, lo, hi, cfg['m'], cfg['k'], cfg['w'], cfg['mid'], no_trend=cfg.get('nt', False))
    else:
        try:
            from amd_ext3 import run_window
        except ImportError:
            from amd_study import run_window
        tr, dg = run_window(bars, ex, lo, hi, k0)
    eq, realized, j = ([], 0.0, 0)
    ts = sorted(tr, key=lambda x: x.exit_bar)
    for k in range(len(T)):
        while j < len(ts) and ts[j].exit_bar <= k:
            realized += ts[j].net
            j += 1
        eq.append(realized)
    return {'trades': tr, 'open': None, 'eq_close': eq, 'eq_low': list(eq), 'diag': dg, 'settings': {}, 'execution': {'name': ex.name}}

class XJob2(XJob):

    def __init__(self, item: str):
        spec, _, sc = item.partition('@')
        try:
            _parse0(spec)
            super().__init__(item)
        except ValueError:
            super().__init__(f"X:ORB5@{sc or 'B'}")
        self.cfg = parse_x(spec)
        self.name = item if '@' in item else f'{item}@{self.sc}'

    def warm(self, bars, seg):
        if self.cfg.get('kind') == 'unified' and self.cfg['pol'] in ('FH', 'F0', 'FI', 'FR'):
            try:
                from amd_unified import run_unified
            except ImportError:
                from amd_model import run_unified
            n = len(bars['t'])
            run_unified(bars, self.ex, n, n, self.cfg['pol'])

    def segment(self, bars, seg, lo, hi, st, bar_at):
        try:
            from ote_replay import window
        except ImportError:
            from ote_replay import window
        w = window(seg, lo, hi)
        if w is not None:
            self.acc.add(run_x(bars, self.ex, w, self.cfg), bars['t'], w[0], w[1], seg['symbol'])


# merged from amd/fc.py
import math
from typing import Dict
try:
    from amd_ext import _Sim, _days, _mod
    from amd_unified import _day, LOOK, _sgn, _ols
except ImportError:
    from amd_core import _Sim, _days, _mod
    from amd_model import _day, LOOK, _sgn, _ols
LABELS = ('RNG', 'EXP', 'TRD', 'PER', 'BRK', 'MFE', 'MAE', 'MOVE', 'NB', 'OT', 'NBP', 'OTP', 'NONE')
CLF = ('PER', 'BRK', 'NBP', 'OTP', 'NONE')
SIMPLE_F = {'RNG': 1, 'MFE': 1, 'MAE': 1, 'MOVE': 1}
MODELS = ('BASE', 'SIMPLE', 'LIN', 'GBM')
MIN_TRAIN, TRAIL = (250, 20)
STORE: Dict[str, dict] = {}

def _lr(c, j):
    return math.log(c[j] / c[j - 1]) if c[j] > 0 and c[j - 1] > 0 else 0.0

def _phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def features(bars, a, pb, rec):
    O, H, L, C = (bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    k = a + 29
    atr = sum((r['rng'] for r in rec[-20:])) / 20 or 1e-09
    m = lambda w: math.log(sum((math.exp(r['lv']) for r in rec[-w:])) / w)
    pc = rec[-1]
    orh, orl = (max(H[a:k + 1]), min(L[a:k + 1]))
    ov = sum(V[a:k + 1])
    pv = [r['orv'] for r in rec[-10:]]
    s1 = math.sqrt(sum((_lr(C, j) ** 2 for j in range(a + 1, k + 1))) / 29) or 1e-09
    bvc = sum((V[j] * (2 * _phi(_lr(C, j) / s1) - 1) for j in range(a + 1, k + 1))) / ov if ov > 0 else 0.0
    on = (max(H[pb + 1:a]) - min(L[pb + 1:a])) / atr if pb is not None and a - pb > 1 else 0.0
    return [pc['lv'], m(5), m(22), (O[a] - pc['c']) / atr, on, (orh - orl) / atr, (C[k] - O[a]) / atr, ov / (sum(pv) / len(pv)) if sum(pv) > 0 else 1.0, bvc, pc['ret'] / atr, pc['cl'], float(bars['t'][a].weekday()), (C[k] - orl) / (orh - orl) if orh > orl else 0.5, sum((r['nb'] for r in rec[-10:])) / 10, sum((r['ot'] for r in rec[-10:])) / 10, atr / C[k]]

def labels(bars, a, b, ex, atr, nb, ot, nb_tr, ot_tr):
    O, H, L, C = (bars['o'], bars['h'], bars['l'], bars['c'])
    k0 = a + 30
    e = O[k0]
    rh, rl = (max(H[k0:b + 1]), min(L[k0:b + 1]))
    rng = rh - rl
    orh, orl = (max(H[a:k0]), min(L[a:k0]))
    s0 = _sgn(C[k0 - 1] - O[a])
    rv_or = math.sqrt(sum((_lr(C, j) ** 2 for j in range(a + 1, k0))) / 29)
    rv_r = math.sqrt(sum((_lr(C, j) ** 2 for j in range(k0 + 1, b + 1))) / max(1, b - k0))
    y = {'RNG': math.log(rng / atr) if rng > 0 else None, 'EXP': math.log(rv_r / rv_or) if rv_or > 0 and rv_r > 0 else None, 'TRD': abs(C[b] - e) / rng if rng > 0 else None, 'PER': (1 if _sgn(C[b] - e) == s0 else 0) if s0 and C[b] != e else None, 'BRK': None, 'MFE': None, 'MAE': None, 'MOVE': max(rh - e, e - rl) * ex.point_value - 2 * ex.commission_per_side - 2 * ex.stop_slip_ticks * ex.tick * ex.point_value, 'NB': nb, 'OT': ot, 'NBP': (1 if nb > 0 else 0) if nb_tr else None, 'OTP': (1 if ot > 0 else 0) if ot_tr else None, 'NONE': 1 if max(nb, ot) <= 0 else 0}
    if s0:
        y['MFE'] = (rh - e if s0 > 0 else e - rl) / atr
        y['MAE'] = (e - rl if s0 > 0 else rh - e) / atr
    for j in range(k0, b + 1):
        up, dn = (H[j] > orh, L[j] < orl)
        if up or dn:
            if not (up and dn):
                lvl, s = (orh, 1) if up else (orl, -1)
                y['BRK'] = 1 if s * (C[b] - lvl) > 0 else 0
            break
    return y

def _fit(model, lab, X, Y, hist):
    clf = lab in CLF
    mu = sum(Y) / len(Y)
    if model == 'BASE' or (clf and len(set(Y)) < 2):
        return lambda x: mu
    if model == 'SIMPLE':
        if lab in SIMPLE_F:
            i = SIMPLE_F[lab]
            c = _ols([[1.0, r[i]] for r in X], Y) or [mu, 0.0]
            return lambda x: c[0] + c[1] * x[i]

        def naive(x):
            v = [h for h in hist[-3 * TRAIL:] if h is not None][-TRAIL:]
            m_ = sum(v) / len(v) if v else mu
            return min(max(m_, 0.01), 0.99) if clf else m_
        return naive
    from sklearn.preprocessing import StandardScaler
    sc = StandardScaler().fit(X)
    Z = sc.transform(X)
    if model == 'LIN':
        from sklearn.linear_model import LogisticRegression, Ridge
        m = LogisticRegression(C=1.0, max_iter=1000).fit(Z, Y) if clf else Ridge(alpha=1.0).fit(Z, Y)
    else:
        from sklearn.ensemble import HistGradientBoostingClassifier as G1, HistGradientBoostingRegressor as G2
        kw = dict(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0)
        m = (G1 if clf else G2)(**kw).fit(Z, Y)
    if clf:
        return lambda x: float(m.predict_proba(sc.transform([x]))[0][1])
    return lambda x: float(m.predict(sc.transform([x]))[0])

def _acc(dg, st, lab, p, y, mu):
    g = lambda k, v: dg.__setitem__(f'{lab}_{k}', dg.get(f'{lab}_{k}', 0.0) + v)
    g('n', 1)
    if lab in CLF:
        q, qb = (min(max(p, 1e-06), 1 - 1e-06), min(max(mu, 1e-06), 1 - 1e-06))
        g('pos', y)
        g('ll', -(y * math.log(q) + (1 - y) * math.log(1 - q)))
        g('llb', -(y * math.log(qb) + (1 - y) * math.log(1 - qb)))
        prev = st['oos'].setdefault(lab, [])
        g('U', sum((1.0 if (p > pp if y else pp > p) else 0.5 if p == pp else 0.0 for pp, yy in prev if yy != y)))
        prev.append((p, y))
    else:
        for k, v in (('sp', p), ('sy', y), ('spp', p * p), ('syy', y * y), ('spy', p * y), ('sse', (y - p) ** 2), ('sseb', (y - mu) ** 2)):
            g(k, v)

def run_fc(bars, ex, lo, hi, model):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    st = STORE.setdefault(f'{model}|{ex.name}', {'rec': {}, 'X': [], 'Y': {k: [] for k in LABELS}, 'D': [], 'oos': {}})
    rec = st['rec']
    sim, sh = (_Sim(ex), {'NB': _Sim(ex), 'OT': _Sim(ex)})
    dg = {'days': 0, 'oos_days': 0, 'sel_NB': 0, 'sel_OT': 0, 'sel_none': 0, 'per_n': 0, 'per_s': 0.0, 'per_ss': 0.0}
    hist, prev_close, yd, pb, fits = ([], None, 0, None, None)
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = (yd, _sgn(C[b] - O[a]))
        sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-LOOK:])) / LOOK for mm in moves} if len(hist) >= LOOK and prev_close is not None else None
        ctx = {'op': op, 'pc': prev_close, 'sig': sig, 'yd0': yd0}
        nets, ntr = ({}, {})
        for m, s0 in sh.items():
            n0 = len(s0.closed)
            _day(bars, ex, s0, a, b, ctx, m, {m}, {k: 0 for k in ('nb_rev_ot', 'ot_rev_nb', 'nb_take', 'ot_take', 'nb_busy', 'ot_busy', 'c_block')})
            nets[m], ntr[m] = (round(sum((x.net for x in s0.closed[n0:])), 2), len(s0.closed) > n0)
        past = [rec[x] for x in sorted(rec) if x < d]
        x = features(bars, a, pb, past) if len(past) >= 22 and b - a > 60 else None
        elig = set()
        if a >= lo:
            dg['days'] += 1
            if fits is None:
                ok = [i for i, dd in enumerate(st['D']) if dd < d]
                fits = {}
                if len(ok) >= MIN_TRAIN:
                    for lab in LABELS:
                        rows = [(st['X'][i], st['Y'][lab][i]) for i in ok if st['Y'][lab][i] is not None]
                        if len(rows) >= 50:
                            Y = [r[1] for r in rows]
                            fits[lab] = (_fit(model, lab, [r[0] for r in rows], Y, st['Y'][lab]), sum(Y) / len(Y))
            if x is not None:
                atr = sum((r['rng'] for r in past[-20:])) / 20
                y = labels(bars, a, b, ex, atr, nets['NB'], nets['OT'], ntr['NB'], ntr['OT'])
                if fits:
                    dg['oos_days'] += 1
                    pr = {lab: f(x) for lab, (f, mu) in fits.items()}
                    for lab, (f, mu) in fits.items():
                        if y[lab] is not None:
                            _acc(dg, st, lab, pr[lab], y[lab], mu)
                    if 'NB' in pr and 'OT' in pr:
                        best = 'NB' if pr['NB'] >= pr['OT'] else 'OT'
                        elig = {best} if pr[best] > 0 else set()
                        dg['sel_' + (best if elig else 'none')] += 1
                    if 'PER' in pr and y['PER'] is not None:
                        s = _sgn(C[a + 29] - O[a]) * (1 if pr['PER'] >= 0.5 else -1)
                        net = (s * (C[b] - O[a + 30]) - 2 * ex.stop_slip_ticks * ex.tick) * ex.point_value - 2 * ex.commission_per_side
                        dg['per_n'] += 1
                        dg['per_s'] += net
                        dg['per_ss'] += net * net
                st['X'].append(x)
                st['D'].append(d)
                for lab in LABELS:
                    st['Y'][lab].append(y[lab])
            _day(bars, ex, sim, a, b, ctx, 'B', elig, {k: 0 for k in ('nb_rev_ot', 'ot_rev_nb', 'nb_take', 'ot_take', 'nb_busy', 'ot_busy', 'c_block')})
        if d not in rec:
            rv2 = sum((_lr(C, j) ** 2 for j in range(a + 1, b + 1)))
            rec[d] = {'d': d, 'rng': max(H[a:b + 1]) - min(L[a:b + 1]), 'lv': math.log(rv2) if rv2 > 0 else -20.0, 'orv': sum(V[a:a + 30]), 'c': C[b], 'ret': C[b] - O[a], 'nb': nets['NB'], 'ot': nets['OT'], 'cl': (C[b] - min(L[a:b + 1])) / (max(H[a:b + 1]) - min(L[a:b + 1])) if max(H[a:b + 1]) > min(L[a:b + 1]) else 0.5}
        hist.append(moves)
        prev_close, pb = (C[b], b)
    for k in list(dg):
        if isinstance(dg[k], float):
            dg[k] = round(dg[k], 4)
    return (sim.closed, dg)

def exact_auc(n, pos, U):
    P, N = (pos, n - pos)
    if not P or not N:
        return (None, None)
    auc = U / (P * N)
    q1, q2 = (auc / (2 - auc), 2 * auc * auc / (1 + auc))
    return (auc, math.sqrt((auc * (1 - auc) + (P - 1) * (q1 - auc * auc) + (N - 1) * (q2 - auc * auc)) / (P * N)))


# merged from amd/fc2c.py
import hashlib
import math
from typing import Dict
try:
    from amd_ext import _Sim, _days, _mod
    from amd_unified import _day, LOOK, _sgn
    from amd_fc import features as fc_features
except ImportError:
    from amd_core import _Sim, _days, _mod
    from amd_model import _day, LOOK, _sgn
    from amd_v2 import features as fc_features
VARIANTS = ('BASE', 'CA', 'RAND', 'VOL')
MIN_TRAIN3, CAL_FRAC = (250, 0.3)
STORE3: Dict[str, dict] = {}
_ZK3 = ('nb_rev_ot', 'ot_rev_nb', 'nb_take', 'ot_take', 'nb_busy', 'ot_busy', 'c_block')

def h01(d):
    return int(hashlib.sha256(('FC2C|' + str(d)).encode()).hexdigest()[:8], 16) / 2 ** 32

def calib(X, Y, NB):
    import numpy as np
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    k = int(len(Y) * (1 - CAL_FRAC))
    if len(set(Y[:k])) < 2 or len(set(Y[k:])) < 2:
        return None
    g = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0).fit(np.asarray(X[:k]), Y[:k])
    lo_ = lambda P: np.log(np.clip(P, 1e-06, 1 - 1e-06) / (1 - np.clip(P, 1e-06, 1 - 1e-06))).reshape(-1, 1)
    pl = LogisticRegression(C=1000000.0, max_iter=1000).fit(lo_(g.predict_proba(np.asarray(X[k:]))[:, 1]), Y[k:])
    f = lambda x: float(pl.predict_proba(lo_(g.predict_proba(np.asarray([x]))[:, 1]))[0][1])
    n1 = [v for v, y in zip(NB, Y) if y]
    n0 = [v for v, y in zip(NB, Y) if not y]
    mu1, mu0 = (sum(n1) / len(n1) if n1 else 0.0, sum(n0) / len(n0) if n0 else 0.0)
    ps = 1.0 if mu1 >= 0 else 0.0 if mu0 <= 0 else mu0 / (mu0 - mu1)
    q = sum((1 for x in X[k:] if f(x) > ps)) / (len(Y) - k)
    vs = sorted((x[5] for x in X))
    vcut = vs[min(int(q * len(vs)), len(vs) - 1)] if q > 0 else -math.inf
    return {'f': f, 'ps': ps, 'q': q, 'vcut': vcut, 'base': sum(Y) / len(Y)}

def _t(dg, k, v):
    dg[k] = dg.get(k, 0.0) + v

def _walk(bars, ex, hi, rec):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    sh = {'NB': _Sim(ex), 'OT': _Sim(ex)}
    hist, prev_close, yd, pb = ([], None, 0, None)
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = (yd, _sgn(C[b] - O[a]))
        sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-LOOK:])) / LOOK for mm in moves} if len(hist) >= LOOK and prev_close is not None else None
        ctx = {'op': op, 'pc': prev_close, 'sig': sig, 'yd0': yd0}
        nets = {}
        for m, s0 in sh.items():
            n0 = len(s0.closed)
            _day(bars, ex, s0, a, b, ctx, m, {m}, {k: 0 for k in _ZK3})
            nets[m] = round(sum((x.net for x in s0.closed[n0:])), 2)
        past = [rec[x] for x in sorted(rec) if x < d]
        x = fc_features(bars, a, pb, past) if len(past) >= 22 and b - a > 60 else None
        yield (d, a, b, ctx, nets, past, x)
        if d not in rec:
            rv2 = sum(((math.log(C[j] / C[j - 1]) if C[j] > 0 and C[j - 1] > 0 else 0.0) ** 2 for j in range(a + 1, b + 1)))
            rec[d] = {'d': d, 'rng': max(H[a:b + 1]) - min(L[a:b + 1]), 'lv': math.log(rv2) if rv2 > 0 else -20.0, 'orv': sum(V[a:a + 30]), 'c': C[b], 'ret': C[b] - O[a], 'nb': nets['NB'], 'ot': nets['OT'], 'cl': (C[b] - min(L[a:b + 1])) / (max(H[a:b + 1]) - min(L[a:b + 1])) if max(H[a:b + 1]) > min(L[a:b + 1]) else 0.5}
        hist.append(moves)
        prev_close, pb = (C[b], b)

def _fin(dg):
    for k in list(dg):
        if isinstance(dg[k], float):
            dg[k] = round(dg[k], 4)
    return dg

def run_fc2c(bars, ex, lo, hi, var):
    if var not in VARIANTS:
        raise ValueError(var)
    T = bars['t']
    st = STORE3.setdefault(f'{var}|{ex.name}', {'rec': {}, 'X': [], 'Y': [], 'NB': [], 'D': [], 'oos': []})
    sim = _Sim(ex)
    dg = {'days': 0, 'pred_days': 0, 'skip': 0, 'skip_ca': 0}
    fit, wk_d = (False, set())
    for d, a, b, ctx, nets, past, x in _walk(bars, ex, hi, st['rec']):
        if a < lo:
            continue
        skip = False
        dg['days'] += 1
        wk_d.add(tuple(T[a].isocalendar())[:2])
        if fit is False:
            fit = calib(st['X'], st['Y'], st['NB']) if len(st['D']) >= MIN_TRAIN3 else None
        if x is not None:
            y = 1 if max(nets['NB'], nets['OT']) <= 0 else 0
            if fit:
                p = fit['f'](x)
                ca = p > fit['ps']
                skip = {'BASE': False, 'CA': ca, 'RAND': h01(d) < fit['q'], 'VOL': x[5] < fit['vcut']}[var]
                dg['pred_days'] += 1
                dg['skip'] += int(skip)
                dg['skip_ca'] += int(ca)
                qb = min(max(fit['base'], 1e-06), 1 - 1e-06)
                qq = min(max(p, 1e-06), 1 - 1e-06)
                _t(dg, 'n', 1)
                _t(dg, 'pos', y)
                _t(dg, 'sp', p)
                _t(dg, 'll', -(y * math.log(qq) + (1 - y) * math.log(1 - qq)))
                _t(dg, 'llb', -(y * math.log(qb) + (1 - y) * math.log(1 - qb)))
                _t(dg, 'br', (p - y) ** 2)
                _t(dg, 'brb', (fit['base'] - y) ** 2)
                _t(dg, 'U', sum((1.0 if (p > pp if y else pp > p) else 0.5 if p == pp else 0.0 for pp, yy in st['oos'] if yy != y)))
                st['oos'].append((p, y))
                for m, k in (('NB', 'nbd'), ('OT', 'otd')):
                    dlt = -nets[m] if skip else 0.0
                    _t(dg, k + '_s', dlt)
                    _t(dg, k + '_ss', dlt * dlt)
            st['X'].append(x)
            st['Y'].append(y)
            st['NB'].append(nets['NB'])
            st['D'].append(d)
        _day(bars, ex, sim, a, b, ctx, 'B', set() if skip else {'NB'}, {k: 0 for k in _ZK3})
    dg['wk_seg'] = len(wk_d)
    dg['wk_act'] = len({tuple(z.entry_time.isocalendar())[:2] for z in sim.closed} & wk_d)
    return (sim.closed, _fin(dg))
