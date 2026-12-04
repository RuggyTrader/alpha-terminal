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
    if p[0] == 'U' and len(p) > 1 and (p[1] in ('NB', 'OT', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'FH', 'F0', 'FI', 'FR')):
        return {'kind': 'unified', 'pol': p[1]}
    return _parse0(item)

def run_x(bars, ex, window, cfg):
    k0 = cfg['kind']
    if k0 not in ('noise_x', 'orb_x', 'imom_g', 'imom_b', 'cooc', 'noise_exit', 'overnight', 'pred', 'unified'):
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
            from amd_v2 import run_pred
        tr, dg = run_pred(bars, ex, lo, hi, cfg['model'])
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


# merged from amd/nbexit.py
from typing import Dict, List
try:
    from amd_ext import _Sim, _days, _mod
except ImportError:
    from amd_core import _Sim, _days, _mod

def run_noise_exit(bars, ex, lo, hi, mode, look=14):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    sim = _Sim(ex)
    tick = ex.tick
    hist: List[Dict[int, float]] = []
    prev_close = None
    every = 15 if mode == 'X2' else 30
    cand = [0, 0]
    ev_in = {'I5': 5, 'I15': 15}.get(mode, 30)
    every = ev_in if mode in ('I5', 'I15') else every
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and (prev_close is not None):
            sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-look:])) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending, s_now = (None, 0.0)
            for k in range(a, b + 1):
                if pending is not None:
                    side = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], 'REV' if side else 'TRAIL')
                    if side and sim.pos is None:
                        ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                        sim.enter(k, T[k], side, O[k], None, None)
                        p = sim.pos
                        p.init_stop = ub if side > 0 else lb
                        p.sg, p.best = (max(op * s_now, 4 * tick), p.entry)
                    pending = None
                    if sim.pos is not None:
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                elif sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                p = sim.pos
                if p is not None:
                    r = p.side
                    p.best = max(p.best, H[k]) if r > 0 else min(p.best, L[k])
                    ns = None
                    if mode == 'X1':
                        ns = p.best - r * p.sg
                    elif mode == 'X4' and r * (p.best - p.entry) >= p.sg:
                        ns = p.entry + r * 2 * tick
                    if ns is not None:
                        ns = round(ns / tick) * tick
                        if p._stop is None or r * (ns - p._stop) > 0:
                            if r * (C[k] - ns) > 0:
                                p._stop = ns
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                mm = _mod(T[k]) + 1
                if k == b:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], C[k], 'EOD')
                    break
                entry_check = mm % ev_in == 0 and 10 * 60 <= mm <= 15 * 60 + 30
                exit_check = mm % every == 0 and 10 * 60 <= mm <= 15 * 60 + 30
                if entry_check or exit_check:
                    s_now = sig.get(mm, 0.0)
                    ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                    c = C[k]
                    want = (1 if c > ub else -1 if c < lb else 0) if entry_check else 0
                    if mode == 'D2' and abs(c - op) < 2.0 * op * s_now:
                        want = 0
                    if mode in ('R1', 'L1030') and want and (mm < 630):
                        want = 0
                    if mode == 'R1' and want:
                        try:
                            from amd_model import AUX_ROOTS, aux_disp
                        except ImportError:
                            from amd_model import AUX_ROOTS, aux_disp
                        ds = [aux_disp(r_, str(d), mm) for r_ in AUX_ROOTS]
                        cand[0] += 1
                        cand[1] += any((x is None for x in ds))
                        if not AUX_ROOTS or any((x is None for x in ds)) or s_now <= 0 or (want * ((c / op - 1.0) / s_now - sum(ds) / len(ds)) < 0.5):
                            want = 0
                    if sim.pos is not None:
                        p = sim.pos
                        trail = (vwap if mode == 'X5' else max(ub, vwap)) if p.side > 0 else vwap if mode == 'X5' else min(lb, vwap)
                        if want == -p.side:
                            pending = want
                        elif p.side * (c - trail) < 0:
                            pending = 0
                        elif mode == 'X3' and k - p.entry_bar >= 59 and (p.side * (c - p.entry) <= 0):
                            pending = 0
                    elif want:
                        pending = want
        hist.append(moves)
        prev_close = C[b]
    trades = sim.closed
    if mode == 'X6':
        trades = trades + [_leg_a(bars, ex, x) for x in trades if getattr(x, 'sg', None)]
    if mode == 'R1':
        return (trades, {'exit_trades': len(trades), 'r1_candidates': cand[0], 'r1_aux_missing': cand[1]})
    return (trades, {'exit_trades': len(trades)})

def _leg_a(bars, ex, x):
    import copy
    H, L, O = (bars['h'], bars['l'], bars['o'])
    y = copy.copy(x)
    tp = round((x.entry + x.side * x.sg) / ex.tick) * ex.tick
    thr = ex.limit_through_ticks * ex.tick
    for k in range(x.entry_bar, x.exit_bar + 1):
        if x.side > 0 and H[k] >= tp + thr or (x.side < 0 and L[k] <= tp - thr):
            if k == x.exit_bar and x.reason == 'STOP':
                break
            y.exit_bar, y.exit_time, y.exit, y.reason = (k, bars['t'][k], tp if k == x.entry_bar else max(tp, O[k]) if x.side > 0 else min(tp, O[k]), 'TP1')
            y.gross = x.side * (y.exit - x.entry) * ex.point_value
            y.net = y.gross - x.commission
            y.mfe_points = min(x.mfe_points, abs(y.exit - x.entry))
            return y
    return y


# merged from amd/pred.py
import math
from typing import Dict, List
try:
    from amd_ext import _Sim, _days, _mod
except ImportError:
    from amd_core import _Sim, _days, _mod
CHECKS = [600 + 30 * i for i in range(11)]
H, MIN_TRAIN, NBINS = (60, 2000, 20)
STORE: Dict[str, dict] = {}

def _phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def _lr(c, j):
    return math.log(c[j] / c[j - 1]) if c[j] > 0 and c[j - 1] > 0 else 0.0

def samples(bars, lo, hi):
    T, O, Hh, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    days = _days(T, 0, hi)
    hist = []
    out, prev_close = ([], None)
    for d, a, b in days:
        sess = {'rv': math.sqrt(sum((_lr(C, j) ** 2 for j in range(a + 1, b + 1)))), 'v30': {}, 'ab': {}}
        cum_pv = cum_v = 0.0
        vw_upto = {}
        for j in range(a, b + 1):
            cum_pv += (Hh[j] + L[j] + C[j]) / 3.0 * V[j]
            cum_v += V[j]
            vw_upto[j] = cum_pv / cum_v if cum_v > 0 else C[j]
        for ci, cm in enumerate(CHECKS):
            k = a + (cm - 570) - 1
            if k + 1 > b or _mod(T[k]) != cm - 1 or k - 60 < 0:
                continue
            v30 = sum(V[k - 29:k + 1])
            rng30 = max(Hh[k - 29:k + 1]) - min(L[k - 29:k + 1])
            ab = v30 / rng30 if rng30 > 0 else None
            sess['v30'][ci], sess['ab'][ci] = (v30, ab)
            if a < lo or len(hist) < 10 or prev_close is None:
                continue
            pv = [h['v30'].get(ci) for h in hist[-10:]]
            pa = sorted((x for x in (h['ab'].get(ci) for h in hist[-10:]) if x))
            if None in pv or not pa or ab is None:
                continue
            r1 = [_lr(C, j) for j in range(k - 29, k + 1)]
            rv30 = math.sqrt(sum((x * x for x in r1)))
            s1 = rv30 / math.sqrt(30) or 1e-09
            bvc = sum((V[j] * (2 * _phi(_lr(C, j) / s1) - 1) for j in range(k - 29, k + 1))) / v30 if v30 > 0 else 0.0
            rvday = math.sqrt(sum((_lr(C, j) ** 2 for j in range(a + 1, k + 1)))) or 1e-09
            hi_s, lo_s = (max(Hh[a:k + 1]), min(L[a:k + 1]))
            x = [math.log(C[k] / C[k - 5]), math.log(C[k] / C[k - 15]), math.log(C[k] / C[k - 30]), math.log(C[k] / C[k - 60]), math.log(C[k] / O[a]), math.log(O[a] / prev_close), rv30, rvday, sum((h['rv'] for h in hist[-5:])) / 5, v30 / (sum(pv) / 10) if sum(pv) > 0 else 1.0, bvc, (C[k] - vw_upto[k]) / (C[k] * rvday), (C[k] - lo_s) / (hi_s - lo_s) if hi_s > lo_s else 0.5, ab / pa[len(pa) // 2], float(ci)]
            e = min(k + H, b)
            entry = O[k + 1]
            out.append((d, k, x, 1 if C[e] > entry else 0, k + 1, e, C[e] / entry - 1.0))
        hist.append(sess)
        prev_close = C[b]
    return out

def _fit(model, X, y):
    if model == 'BASE':
        p = sum(y) / len(y)
        return lambda Z: [p] * len(Z)
    from sklearn.preprocessing import StandardScaler
    if model == 'MOM':
        X = [[r[2]] for r in X]
    sc = StandardScaler().fit(X)
    if model in ('MOM', 'LOGIT'):
        from sklearn.linear_model import LogisticRegression
        m = LogisticRegression(C=1.0, max_iter=1000).fit(sc.transform(X), y)
    else:
        from sklearn.ensemble import HistGradientBoostingClassifier
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0).fit(sc.transform(X), y)
    sel = (lambda Z: [[r[2]] for r in Z]) if model == 'MOM' else lambda Z: Z
    return lambda Z: [float(p[1]) for p in m.predict_proba(sc.transform(sel(Z)))]

def run_pred(bars, ex, lo, hi, model):
    st = STORE.setdefault(f'{model}|{ex.name}', {'X': [], 'y': [], 'd': []})
    rows = samples(bars, lo, hi)
    diag = {'oos_n': 0, 'oos_pos': 0, 'll_sum': 0.0, 'br_sum': 0.0, 'sx': 0.0, 'sy': 0.0, 'sxx': 0.0, 'syy': 0.0, 'sxy': 0.0, 'segments_predicted': 0, 'train_n_last': 0}
    for i in range(NBINS):
        diag[f'b{i:02d}n'] = 0
        diag[f'b{i:02d}p'] = 0
    sim = _Sim(ex)
    if rows:
        d_first = rows[0][0]
        prior_days = sorted(set((dd for dd in st['d'] if dd < d_first)))
        cut = prior_days[-1] if prior_days else None
        idx = [i for i, dd in enumerate(st['d']) if dd < d_first and dd != cut]
        if len(idx) >= MIN_TRAIN and len(set((st['y'][i] for i in idx))) == 2:
            f = _fit(model, [st['X'][i] for i in idx], [st['y'][i] for i in idx])
            ps = f([r[2] for r in rows])
            diag['segments_predicted'] = 1
            diag['train_n_last'] = len(idx)
            busy_until = -1
            for (d, k, x, y, en, e, fr), p in zip(rows, ps):
                q = min(max(p, 1e-06), 1 - 1e-06)
                diag['oos_n'] += 1
                diag['oos_pos'] += y
                diag['ll_sum'] -= y * math.log(q) + (1 - y) * math.log(1 - q)
                diag['br_sum'] += (p - y) ** 2
                bi = min(NBINS - 1, int(p * NBINS))
                diag[f'b{bi:02d}n'] += 1
                diag[f'b{bi:02d}p'] += y
                xv = p - 0.5
                diag['sx'] += xv
                diag['sy'] += fr
                diag['sxx'] += xv * xv
                diag['syy'] += fr * fr
                diag['sxy'] += xv * fr
                side = 1 if p >= 0.55 else -1 if p <= 0.45 else 0
                if side and en > busy_until:
                    sim.enter(en, bars['t'][en], side, bars['o'][en], None, None)
                    for j in range(en, e + 1):
                        sim.bar(j, bars['t'][j], bars['o'][j], bars['h'][j], bars['l'][j], bars['c'][j], first=j == en)
                    sim.market_exit(e, bars['t'][e], bars['c'][e], 'TIME')
                    busy_until = e
    for d, k, x, y, en, e, fr in rows:
        st['X'].append(x)
        st['y'].append(y)
        st['d'].append(d)
    return (sim.closed, diag)

def auc_from_bins(diag):
    bins = [(diag[f'b{i:02d}n'], diag[f'b{i:02d}p']) for i in range(NBINS)]
    P = sum((p for _, p in bins))
    N = sum((n - p for n, p in bins))
    if not P or not N:
        return (None, None)
    neg_below = 0.0
    s = 0.0
    for n, p in bins:
        neg = n - p
        s += p * (neg_below + 0.5 * neg)
        neg_below += neg
    auc = s / (P * N)
    q1, q2 = (auc / (2 - auc), 2 * auc * auc / (1 + auc))
    se = math.sqrt((auc * (1 - auc) + (P - 1) * (q1 - auc * auc) + (N - 1) * (q2 - auc * auc)) / (P * N))
    return (auc, se)
