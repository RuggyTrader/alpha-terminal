from __future__ import annotations
import math
from typing import Dict, List
from ote_indicators import atr
from amd_core import ZONES, fib, htf, fractals, pools, setups, PDArrays, cvd_series, divergence, session_of
CUT = '2023-01-01'

def pick(items, k):
    if len(items) <= k:
        return items
    step = len(items) / k
    return [items[int(i * step + step / 2)] for i in range(k)]


# merged from amd/nbx.py
import math
from typing import Any, Dict, List, Optional
TARGET, MLL, LOCK, DLL = (1500.0, 1000.0, 100.0, 600.0)
MAX_MICROS = {'builder': 20, 'rapid': 30}

def features(bars, trades, look=14):
    try:
        from amd_ext import _days, _mod
    except ImportError:
        from amd_core import _days, _mod
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    days = _days(T, 0, len(T))
    by_bar = {x.entry_bar: x for x in trades}
    hist: List[Dict[int, float]] = []
    rng_hist: List[float] = []
    hist_open: List[float] = []
    prev_close = None
    for d, a, b in days:
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if len(hist) >= look and prev_close is not None:
            sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-look:])) / look for mm in moves}
            e30 = a
            while e30 <= b and _mod(T[e30]) < 10 * 60:
                e30 += 1
            orb_dir = (1 if C[e30 - 1] > op else -1 if C[e30 - 1] < op else 0) if e30 > a else 0
            pv = vol = 0.0
            for k in range(a, b + 1):
                pv += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol += V[k] or 0.0
                x = by_bar.get(k + 1)
                if x is None or k + 1 > b:
                    continue
                mm = _mod(T[k]) + 1
                s = sig.get(mm, 0.0)
                ub, lb = (max(op, prev_close) * (1 + s), min(op, prev_close) * (1 - s))
                vwap = pv / vol if vol > 0 else C[k]
                r = x.side
                edge = ub if r > 0 else lb
                x.feat = {'band_pct': round(100 * s, 4), 'disp_sig': round(r * (C[k] - edge) / (op * s), 3) if s > 0 else 0.0, 'vwap_bp': round(10000.0 * r * (C[k] - vwap) / C[k], 2), 'minute': mm, 'orb_agree': int(orb_dir == r), 'gap_bp': round(10000.0 * r * (op / prev_close - 1.0), 2), 'vol_rank': None, 'trend_prev': int((prev_close - hist_open[-1]) * r > 0) if hist_open else 0, 'move_bp': round(10000.0 * r * (C[k] / op - 1.0), 2)}
                x.feat['_rng'] = sum(rng_hist[-20:]) / min(20, len(rng_hist)) if rng_hist else None
        hist.append(moves)
        rng_hist.append((max(H[a:b + 1]) - min(L[a:b + 1])) / op)
        hist_open.append(op)
        prev_close = C[b]
    return trades

def feature_table(trades, cut):
    import pandas as pd
    tr = [x for x in trades if getattr(x, 'feat', None)]
    for x in tr:
        x.feat['vol20_pct'] = round(100 * x.feat.pop('_rng'), 4) if x.feat.get('_rng') is not None else None
        x.feat.pop('vol_rank', None)
    c = pd.Timestamp(cut)
    is_tr = lambda x: pd.Timestamp(x.entry_time).tz_localize(None) < c
    out = {}
    for f in ('band_pct', 'disp_sig', 'vwap_bp', 'minute', 'gap_bp', 'vol20_pct', 'move_bp'):
        vals = sorted((x.feat[f] for x in tr if is_tr(x) and x.feat.get(f) is not None))
        if len(vals) < 30:
            continue
        q1, q2 = (vals[len(vals) // 3], vals[2 * len(vals) // 3])
        rows = []
        for lo, hi in ((-math.inf, q1), (q1, q2), (q2, math.inf)):
            sel = [x for x in tr if x.feat.get(f) is not None and lo <= x.feat[f] < hi]
            a = [x.net for x in sel if is_tr(x)]
            b = [x.net for x in sel if not is_tr(x)]
            rows.append([None if lo == -math.inf else round(lo, 3), None if hi == math.inf else round(hi, 3), len(a), round(sum(a) / len(a), 2) if a else None, len(b), round(sum(b) / len(b), 2) if b else None])
        out[f] = rows
    for f in ('orb_agree', 'trend_prev'):
        rows = []
        for v in (0, 1):
            sel = [x for x in tr if x.feat.get(f) == v]
            a = [x.net for x in sel if is_tr(x)]
            b = [x.net for x in sel if not is_tr(x)]
            rows.append([v, v, len(a), round(sum(a) / len(a), 2) if a else None, len(b), round(sum(b) / len(b), 2) if b else None])
        out[f] = rows
    return out

def noise_ctx(bars, look=14):
    try:
        from amd_ext import _days, _mod
    except ImportError:
        from amd_core import _days, _mod
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    n = len(C)
    ub, lb, vw, sg = ([None] * n, [None] * n, [None] * n, [None] * n)
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in _days(T, 0, n):
        op = O[a]
        if len(hist) >= look and prev_close is not None:
            pv = vol = 0.0
            for k in range(a, b + 1):
                pv += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol += V[k] or 0.0
                mm = _mod(T[k]) + 1
                s = sum((hh.get(mm, 0.0) for hh in hist[-look:])) / look
                ub[k], lb[k] = (max(op, prev_close) * (1 + s), min(op, prev_close) * (1 - s))
                vw[k], sg[k] = (pv / vol if vol > 0 else C[k], op * s)
        hist.append({_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)})
        prev_close = C[b]
    return {'ub': ub, 'lb': lb, 'vw': vw, 'sg': sg}

def nb_state(ctx, k, r, c):
    if ctx is None or ctx['ub'][k] is None:
        return ('na', None, None)
    ub, lb, vw, sg = (ctx['ub'][k], ctx['lb'][k], ctx['vw'][k], ctx['sg'][k])
    st = 'in' if lb <= c <= ub else 'with' if (c > ub) == (r > 0) else 'against'
    edge = ub if r > 0 else lb
    disp = round(r * (c - edge) / sg, 2) if sg else None
    return (st, int(r * (c - vw) > 0), disp)

def excursions(trades):
    w = [x for x in trades if x.net > 0]
    l = [x for x in trades if x.net <= 0]
    avg = lambda v: round(sum(v) / len(v), 2) if v else None
    rk = lambda x: abs(x.entry - x.init_stop) or 1.0
    return {'mfe_w': avg([x.mfe_points for x in w]), 'mae_w': avg([x.mae_points for x in w]), 'mfe_l': avg([x.mfe_points for x in l]), 'mae_l': avg([x.mae_points for x in l]), 'losers_up_1risk': round(100 * sum((1 for x in l if x.mfe_points >= rk(x))) / len(l), 1) if l else None, 'risk_pts': avg([rk(x) for x in trades])}

def eval_sized(trades, times, policy, horizon_days=60, plan='builder_strict', sigma=None):
    import pandas as pd
    if not trades:
        return None
    rows = []
    for x in sorted(trades, key=lambda x: str(x.exit_time)):
        et = pd.Timestamp(x.exit_time).tz_localize(None)
        rows.append((pd.Timestamp(x.entry_time).tz_localize(None), (et + pd.Timedelta(hours=6)).normalize(), x.net, abs(x.mae_points) * 2.0, abs(x.mfe_points) * 2.0 - (x.commission or 0.0), abs(x.entry - x.init_stop) * 2.0 + (x.commission or 0.0)))
    p75 = sorted((r[3] for r in rows))[int(0.75 * (len(rows) - 1))]
    t0, t1 = (pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None))
    starts = pd.date_range(t0.normalize() + pd.Timedelta(days=(7 - t0.weekday()) % 7), t1 - pd.Timedelta(days=horizon_days), freq='7D')
    cap = MAX_MICROS['rapid' if plan == 'rapid' else 'builder']
    res = {'pass': 0, 'breach': 0, 'open': 0}
    days, ks, skipped, taken = ([], [], 0, 0)
    i0 = 0
    for st in starts:
        while i0 < len(rows) and rows[i0][0] < st:
            i0 += 1
        end = st + pd.Timedelta(days=horizon_days)
        bal = hi = peak = 0.0
        floor = -MLL
        daily: Dict[Any, float] = {}
        cur, dll_hit, status = (None, False, 'open')
        for i in range(i0, len(rows) + 1):
            et, day, net, mae, mfe, risk1 = rows[i] if i < len(rows) else (end, None, 0, 0, 0, 1)
            if et >= end or day != cur:
                if cur is not None:
                    if plan == 'builder_eod' and bal < floor:
                        status = 'breach'
                        break
                    if plan != 'rapid':
                        hi = max(hi, bal)
                        floor = max(floor, min(hi - MLL, LOCK))
                    if bal >= TARGET and (plan != 'rapid' or max(daily.values()) <= 0.5 * bal):
                        status = 'pass'
                        break
                if et >= end:
                    break
                cur, dll_hit = (day, False)
            if dll_hit and plan != 'rapid':
                continue
            allow = bal - floor
            kind = policy[0]
            if kind == 'F':
                k = min(policy[1], cap)
            else:
                f = policy[1] if kind != 'DP' or bal < 0.5 * TARGET else policy[2]
                r1 = max(risk1, p75) if kind == 'DV' else risk1
                k = min(cap, int(f * allow // r1)) if r1 > 0 else 0
            if k <= 0:
                skipped += 1
                continue
            taken += 1
            ks.append(k)
            if plan == 'rapid':
                peak = max(peak, bal + k * mfe)
                floor = max(floor, min(peak - MLL, LOCK))
            if plan != 'builder_eod' and bal - k * mae < floor:
                status = 'breach'
                break
            bal += k * net
            daily[day] = daily.get(day, 0.0) + k * net
            if plan == 'rapid' and bal < floor:
                status = 'breach'
                break
            if plan != 'rapid' and daily[day] <= -DLL:
                dll_hit = True
        res[status] += 1
        if status == 'pass':
            days.append((cur - st).days)
    n = max(1, len(starts))
    out = {k: round(100 * v / n, 1) for k, v in res.items()}
    out.update(days_med=float(pd.Series(days).median()) if days else None, k_avg=round(sum(ks) / len(ks), 2) if ks else 0, skip_pct=round(100 * skipped / max(1, skipped + taken), 1), starts=len(starts))
    return out
POLICIES = [('F', 1), ('F', 2), ('F', 3), ('F', 5), ('D', 0.1), ('D', 0.2), ('D', 0.33), ('DP', 0.15, 0.3), ('DV', 0.2)]

def scaled_stats(trades, k):
    nets = [k * x.net for x in sorted(trades, key=lambda x: str(x.exit_time))]
    peak = cum = dd = 0.0
    streak = worst = 0
    for v in nets:
        cum += v
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
        streak = streak + 1 if v <= 0 else 0
        worst = max(worst, streak)
    ddi = max((k * abs(x.mae_points) * 2.0 for x in trades), default=0.0)
    return {'dd': round(dd, 2), 'worst_streak': worst, 'worst_trade_mae': round(ddi, 2), 'w': {str(t): sum((1 for v in nets if v >= t)) for t in (500, 1000, 2000, 3000)}}

def pair_stats(ta, tb, times):
    import pandas as pd
    day = lambda x: (pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).normalize()
    da: Dict[Any, float] = {}
    db: Dict[Any, float] = {}
    for x in ta:
        da[day(x)] = da.get(day(x), 0.0) + x.net
    for x in tb:
        db[day(x)] = db.get(day(x), 0.0) + x.net
    alld = sorted(set(da) | set(db))
    a = [da.get(d, 0.0) for d in alld]
    b = [db.get(d, 0.0) for d in alld]
    n = len(alld)
    ma, mb = (sum(a) / n, sum(b) / n)
    cov = sum(((x - ma) * (y - mb) for x, y in zip(a, b)))
    va = math.sqrt(sum(((x - ma) ** 2 for x in a)))
    vb = math.sqrt(sum(((y - mb) ** 2 for y in b)))
    both = [d for d in alld if d in da and d in db]
    same = 0
    for x in ta:
        for y in tb:
            if x.side == y.side and str(x.entry_time) < str(y.exit_time) and (str(y.entry_time) < str(x.exit_time)):
                same += 1
                break
    comb = sorted(list(ta) + list(tb), key=lambda x: str(x.exit_time))
    peak = cum = dd = 0.0
    for x in comb:
        cum += x.net
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    from amd_v2 import eval_sim
    return {'days_a': len(da), 'days_b': len(db), 'days_both': len(both), 'corr_daily': round(cov / (va * vb), 3) if va and vb else None, 'both_lose_days': sum((1 for d in both if da[d] < 0 and db[d] < 0)), 'only_a_win_days': sum((1 for d in alld if da.get(d, 0) > 0 and d not in db)), 'only_b_win_days': sum((1 for d in alld if db.get(d, 0) > 0 and d not in da)), 'a_trades_overlapping_b_same_dir_pct': round(100 * same / max(1, len(ta)), 1), 'net_a': round(sum(a), 2), 'net_b': round(sum(b), 2), 'combined_dd': round(dd, 2), 'combined_exp': round(cum / max(1, len(comb)), 2), 'combined_eval': eval_sim(comb, times)}

def news_adjust(bars, trades, ex, events=None):
    import copy
    import pandas as pd
    if events is None:
        try:
            from mffu_t1_calendar import events as _ev
        except ImportError:
            from mffu_t1_calendar import events as _ev
        events = [t for t, _ in _ev('union')]
    T, O = (bars['t'], bars['o'])
    nv = lambda t: pd.Timestamp(t).tz_convert('America/New_York').tz_localize(None) if pd.Timestamp(t).tzinfo else pd.Timestamp(t)
    ev = sorted((nv(t) for t in events))
    w2 = pd.Timedelta(minutes=2)
    out, nc, nd = ([], 0, 0)
    for x in trades:
        a, b = (nv(x.entry_time), nv(x.exit_time))
        hit = next((e for e in ev if a <= e + w2 and b >= e - w2), None)
        if hit is None:
            out.append(x)
            continue
        if a >= hit - w2:
            nd += 1
            continue
        kb = next((k for k in range(x.entry_bar, x.exit_bar + 1) if nv(T[k]) >= hit - pd.Timedelta(minutes=3)), None)
        if kb is None or kb <= x.entry_bar:
            nd += 1
            continue
        y = copy.copy(x)
        px = O[kb] - x.side * ex.stop_slip_ticks * ex.tick
        y.exit_bar, y.exit_time, y.exit, y.reason = (kb, T[kb], px, 'NEWS')
        y.gross = x.side * (px - x.entry) * ex.point_value * abs(x.qty)
        y.net = y.gross - x.commission
        out.append(y)
        nc += 1
    return (out, nc, nd)

def dump(trades, part=0, parts=1, pv=2.0):
    import pandas as pd
    tr = sorted(trades, key=lambda x: str(x.exit_time))
    m = -(-len(tr) // parts)
    tr = tr[part * m:(part + 1) * m]
    days = [(pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).normalize() for x in tr]
    rows = [f'{(d - (days[i - 1] if i else d)).days},{round(x.net, 1):g},{round(abs(x.mae_points) * pv * abs(x.qty)):g}' for i, (x, d) in enumerate(zip(tr, days))]
    return {'d0': str(days[0].date()) if days else None, 't': ';'.join(rows)}

class NJob:

    def __init__(self, item: str):
        from ote_replay import PeriodAccumulator
        try:
            from amd_ext2 import parse_x as parse
            from amd_ext import execution_x
        except ImportError:
            from amd_v2 import parse_x as parse
            from amd_core import execution_x
        self.name = item
        _, kind, rest = item.split(':', 2)
        self.kind = kind
        specs = rest.split('+') if kind == 'PAIR' else [rest]
        self.legs = []
        for sp in specs:
            sp = sp if sp.startswith('X:') else 'X:' + sp
            spec, _, sc = sp.partition('@')
            self.legs.append((sp, parse(spec), execution_x(sc or 'B'), PeriodAccumulator()))

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_replay import window
        try:
            from amd_ext2 import run_x as run
        except ImportError:
            from amd_v2 import run_x as run
        w = window(seg, lo, hi)
        if w is None:
            return
        for sp, cfg, ex, acc in self.legs:
            r = run(bars, ex, w, cfg)
            if self.kind.startswith('DUMPN'):
                r['trades'], c1, c2 = news_adjust(bars, r['trades'], ex)
                r['diag'] = dict(r.get('diag') or {}, news_cut=c1, news_drop=c2)
            if self.kind in ('FEAT', 'DIAG'):
                features(bars, r['trades'])
            if self.kind == 'DAYF' or self.kind.startswith('DAYX'):
                try:
                    from amd_nbdiag import day_rows
                except ImportError:
                    from amd_study import day_rows
                T = bars['t']
                i0 = next((k for k, t in enumerate(T) if t >= w[0]), len(T))
                i1 = next((k for k, t in enumerate(T) if t >= w[1]), len(T))
                self.rows = getattr(self, 'rows', []) + day_rows(bars, i0, i1)
            if self.kind == 'DIAG':
                try:
                    from amd_nbdiag import annotate, missed
                except ImportError:
                    from amd_study import annotate, missed
                annotate(bars, r['trades'])
                self.miss = getattr(self, 'miss', []) + missed(bars, r['trades'])
            acc.add(r, bars['t'], w[0], w[1], seg['symbol'])

    def result(self, hold_start):
        from amd_model import summary, SPLIT
        res = [acc.result() for _, _, _, acc in self.legs]
        r0, times = res[0]
        tr = r0['trades']
        out = {'base': {k: v for k, v in summary(r0, times).items() if k in ('n', 'wk_avg', 'wk_med', 'pf', 'ddi', 'win', 'tpw')}}
        if self.kind == 'FEAT':
            out['feat'] = feature_table(tr, SPLIT)
            out['exc'] = excursions(tr)
        elif self.kind == 'SIZE':
            out['cols'] = 'pass%, breach%, open%, median days to pass, avg contracts, skipped trades %'
            for hz in (60, 365):
                for plan in ('builder_strict', 'builder_eod', 'rapid'):
                    m = {}
                    for pol in POLICIES:
                        e = eval_sized(tr, times, pol, hz, plan)
                        if e:
                            m['_'.join((str(p) for p in pol))] = [e['pass'], e['breach'], e['open'], e['days_med'], e['k_avg'], e['skip_pct']]
                    out[f'{hz}|{plan}'] = m
            out['fixed'] = {str(k): dict(scaled_stats(tr, k), wk_avg=round(k * out['base']['wk_avg'], 2)) for k in (1, 2, 3, 5)}
        elif self.kind == 'DIAG':
            try:
                from amd_nbdiag import report
            except ImportError:
                from amd_study import report
            out['diag'] = report(tr, getattr(self, 'miss', []), SPLIT)
        elif self.kind == 'DAYF':
            try:
                from amd_nbdiag import day_summary
            except ImportError:
                from amd_study import day_summary
            out['days'] = day_summary(getattr(self, 'rows', []), tr, SPLIT)
        elif self.kind.startswith('DAYX'):
            q = self.kind.split('_')
            rows = getattr(self, 'rows', [])
            m = -(-len(rows) // int(q[2]))
            rows = rows[int(q[1]) * m:(int(q[1]) + 1) * m]
            import datetime as _dt
            ds = [_dt.date.fromisoformat(r.split(',')[0]) for r in rows]
            out = {'n': out['base']['n'], 'd0': str(ds[0]) if ds else None, 'dx': ';'.join((','.join([str((d - (ds[i - 1] if i else d)).days)] + [r.split(',')[k] for k in (4, 7, 17)]) for i, (r, d) in enumerate(zip(rows, ds))))}
        elif self.kind.startswith('DUMP'):
            q = self.kind.split('_')
            out = {'n': out['base']['n'], 'dump': dump(tr, int(q[1]), int(q[2]), self.legs[0][2].point_value) if len(q) == 3 else dump(tr, pv=self.legs[0][2].point_value), 'diag': r0.get('diag')}
        elif self.kind == 'PLAN':
            try:
                from amd_plans import plan_sim
            except ImportError:
                from amd_model import plan_sim
            out['cols'] = 'eval pass/breach/open %, median days to pass, funded breach/live/open % of passes, median days pass->1st payout, % passes with >=1 payout, payouts per pass, trader $ per eval start, trader $ per pass'
            for k in (1, 2):
                for pl in ('M', 'Bs', 'Be', 'Rs', 'Re'):
                    e = plan_sim(tr, times, pl, k)
                    if e:
                        out[f'{pl}{k}'] = [*e['ev'], e['d_pass'], *e['fu'], e['d_pay1'], e['paid_1'], e['n_pay'], e['usd_per_start'], e['usd_per_pass']]
            out['starts'] = e['starts'] if e else 0
        else:
            out['pair'] = pair_stats(tr, res[1][0]['trades'], times)
            out['b'] = {k: v for k, v in summary(res[1][0], res[1][1]).items() if k in ('n', 'wk_avg', 'wk_med', 'pf', 'ddi')}
        return out


# merged from amd/ext3.py
try:
    from amd_ext import _Sim, _days, _mod
except ImportError:
    from amd_core import _Sim, _days, _mod

def run_window(bars, ex, lo, hi, kind):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    sim, pc = (_Sim(ex), None)
    for d, a, b in _days(T, 0, hi):
        if a >= lo and pc is not None:
            e = a
            if kind != 'cooc':
                while e <= b and _mod(T[e]) < 930:
                    e += 1
            s = a + 29
            ref = O[a] if kind == 'cooc' else C[s] if kind == 'imom_g' else C[e - 1]
            side = (ref > pc) - (ref < pc)
            side = -side if kind == 'cooc' else side
            if side and e <= b and (_mod(T[s]) == 599):
                sim.enter(e, T[e], side, O[e], None, None)
                sim.pos.init_stop = O[e] - side * max(1.0, abs(O[e] - pc))
                for k in range(e, b + 1):
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=k == e)
                sim.market_exit(b, T[b], C[b], 'EOD')
        pc = C[b]
    return (sim.closed, {})


# merged from amd/nbdiag.py
from typing import Dict, List
PV = 2.0

def annotate(bars, trades):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    try:
        from amd_ext import _days
    except ImportError:
        from amd_core import _days
    ends = {}
    for d, a, b in _days(T, 0, len(T)):
        for k in range(a, b + 1):
            ends[k] = (a, b)
    for x in trades:
        if x.entry_bar not in ends:
            continue
        a, b = ends[x.entry_bar]
        r, e, q = (x.side, x.entry_bar, x.exit_bar)
        best, tb = (-1000000000.0, e)
        for k in range(e, q + 1):
            fav = H[k] - x.entry if r > 0 else x.entry - L[k]
            if fav > best:
                best, tb = (fav, k)
        adv30 = max((x.entry - L[k] if r > 0 else H[k] - x.entry for k in range(e, min(q, e + 29) + 1)))
        post_max = max([H[k] - x.exit if r > 0 else x.exit - L[k] for k in range(q + 1, b + 1)] or [0.0])
        k_prev = e - 31
        early = r * (x.entry - C[k_prev]) * PV if k_prev >= a else None
        x.dx = {'t_mfe': tb - e, 'hold': q - e, 'adv30': round(adv30 * PV, 1), 'giveback': round(best * PV - max(x.gross, 0.0), 1), 'post_close': round(r * (C[b] - x.exit) * PV, 1), 'post_max': round(post_max * PV, 1), 'early': None if early is None else round(early, 1), 'day_move': round(r * (C[b] - O[a]) * PV, 1)}
    return trades

def missed(bars, trades, look=14):
    T, O, C = (bars['t'], bars['o'], bars['c'])
    try:
        from amd_ext import _days, _mod
    except ImportError:
        from amd_core import _days, _mod
    traded = {x.entry_bar for x in trades}
    hist: List[Dict[int, float]] = []
    out = []
    for d, a, b in _days(T, 0, len(T)):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if len(hist) >= look and (not any((a <= k <= b for k in traded))):
            s_close = sum((h.get(max(moves), 0.0) for h in hist[-look:])) / look
            mv = abs(C[b] - op)
            out.append((round(mv * PV, 1), round(mv / (op * s_close), 2) if s_close > 0 else None))
        hist.append(moves)
    return out

def _bucket(trades, key, edges):
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        v = [x.net for x in trades if key(x) is not None and lo <= key(x) < hi]
        out.append([lo, hi, len(v), round(sum(v), 1), round(sum(v) / len(v), 2) if v else None])
    return out

def report(trades, miss, cut):
    import pandas as pd
    tr = [x for x in trades if getattr(x, 'dx', None) and getattr(x, 'feat', None)]
    c = pd.Timestamp(cut)
    isv = lambda x: pd.Timestamp(x.entry_time).tz_localize(None) >= c
    w = [x for x in tr if x.net > 0]
    lo = [x for x in tr if x.net <= 0]
    s = lambda v: round(sum(v), 1)
    m = lambda v: round(sum(v) / len(v), 1) if v else None
    out = {'n': len(tr), 'net': s((x.net for x in tr)), 'gross': s((x.gross for x in tr)), 'costs': s((x.gross - x.net for x in tr)), 'wins': [len(w), s((x.net for x in w))], 'losses': [len(lo), s((x.net for x in lo))]}
    out['giveback'] = {'all': s((x.dx['giveback'] for x in tr)), 'winners': s((x.dx['giveback'] for x in w)), 'losers_once_up': s((x.dx['giveback'] for x in lo if x.mfe_points * PV >= 50)), 'capture_winners_pct': round(100 * sum((max(x.gross, 0) for x in w)) / max(1e-09, sum((x.mfe_points * PV for x in w))), 1)}
    out['post_exit'] = {}
    for rs in sorted({x.reason for x in tr}):
        g = [x for x in tr if x.reason == rs]
        out['post_exit'][rs] = [len(g), m([x.dx['post_close'] for x in g]), m([x.dx['post_max'] for x in g]), s((x.net for x in g))]
    e = [x for x in tr if x.dx['early'] is not None]
    out['entry_one_check_earlier'] = {'n': len(e), 'avg_$': m([x.dx['early'] for x in e]), 'share_positive_pct': round(100 * sum((x.dx['early'] > 0 for x in e)) / max(1, len(e)), 1)}
    out['adv_first30_$'] = {'winners': m([x.dx['adv30'] for x in w]), 'losers': m([x.dx['adv30'] for x in lo])}
    out['t_mfe_min'] = {'winners': m([x.dx['t_mfe'] for x in w]), 'losers': m([x.dx['t_mfe'] for x in lo])}
    out['hold_min'] = {'winners': m([x.dx['hold'] for x in w]), 'losers': m([x.dx['hold'] for x in lo])}

    def both(key, edges):
        return {'train': _bucket([x for x in tr if not isv(x)], key, edges), 'val': _bucket([x for x in tr if isv(x)], key, edges)}
    f = lambda k: lambda x: x.feat.get(k)
    out['by_move_from_open_bp'] = both(f('move_bp'), [-1000000000.0, 40, 70, 100, 150, 1000000000.0])
    out['by_disp_sigma'] = both(f('disp_sig'), [-1000000000.0, 0.1, 0.3, 0.6, 1.0, 1000000000.0])
    out['by_band_pct'] = both(f('band_pct'), [0, 0.35, 0.5, 0.7, 1.0, 9])
    out['by_minute'] = both(f('minute'), [600, 630, 690, 780, 870, 960])
    out['by_prev_day_with'] = both(f('trend_prev'), [0, 1, 2])
    out['by_orb_agree'] = both(f('orb_agree'), [0, 1, 2])
    out['by_vwap_bp'] = both(f('vwap_bp'), [-1000000000.0, 20, 40, 70, 1000000000.0])
    out['by_weekday'] = both(lambda x: pd.Timestamp(x.entry_time).weekday(), [0, 1, 2, 3, 4, 5])
    out['by_day_move_$'] = both(lambda x: x.dx['day_move'], [-1000000000.0, -200, 0, 200, 600, 1000000000.0])
    keys = ('move_bp', 'disp_sig', 'band_pct', 'minute', 'vwap_bp', 'gap_bp', 'trend_prev')
    srt = sorted(tr, key=lambda x: x.net)
    for name, g in (('worst50', srt[:50]), ('best50', srt[-50:]), ('all', tr)):
        out.setdefault('extremes', {})[name] = {k: m([x.feat[k] for x in g if x.feat.get(k) is not None]) for k in keys}
        out['extremes'][name]['hold'] = m([x.dx['hold'] for x in g])
    big = [mv for mv, u in miss if u is not None and u >= 2.0]
    out['no_trade_days'] = {'n': len(miss), 'move_ge_2_bands': len(big), 'avg_abs_move_$': m([mv for mv, _ in miss]), 'avg_abs_move_big_$': m(big)}
    return out

def day_rows(bars, lo, hi, look=14):
    try:
        from amd_ext import _days, _mod
    except ImportError:
        from amd_core import _days, _mod
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [0.0] * len(C)
    hist, rows, prev = ([], [], None)
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        at = {_mod(T[k]) + 1: k for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and (prev is not None):
            bp = lambda x: round(10000.0 * (x / op - 1.0))
            sg = lambda mm: round(100000.0 * sum((h.get(mm, 0.0) for h in hist[-look:])) / look)
            cm = lambda mm: bp(C[at[mm]]) if mm in at else ''
            f30 = [k for k in range(a, b + 1) if _mod(T[k]) < 600]
            on = [k for k in range(prev[1] + 1, a)]
            rows.append(','.join((str(v) for v in (d, round(op, 4), bp(prev[0]), cm(600), cm(630), cm(720), cm(930), bp(C[b]), bp(max(H[a:b + 1])), bp(min(L[a:b + 1])), bp(max((H[k] for k in f30))), bp(min((L[k] for k in f30))), bp(max((H[k] for k in on))) if on else '', bp(min((L[k] for k in on))) if on else '', round(sum((V[k] or 0 for k in f30))), round(sum((V[k] or 0 for k in range(a, b + 1)))), sg(600), sg(930)))))
        hist.append(moves)
        prev = (C[b], b)
    return rows

def day_summary(rows, trades, cut, look=14):
    import pandas as pd
    c = pd.Timestamp(cut).date()
    nb = {}
    for x in trades:
        d = (pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).date()
        nb[d] = nb.get(d, 0.0) + x.net
    D, v30h = ([], [])
    for r in rows:
        f = r.split(',')
        d = pd.Timestamp(f[0]).date()
        num = lambda i: float(f[i]) if f[i] != '' else None
        pc, c10, c1030, cl, s10, s930, v30 = (num(2), num(3), num(4), num(7), num(16), num(17), num(14))
        onh, onl = (num(12), num(13))
        if None in (c10, c1030, cl) or not s10 or (not s930):
            v30h.append(v30 or 0.0)
            continue
        vr = v30 / (sum(v30h[-look:]) / look) if len(v30h) >= look and sum(v30h[-look:]) > 0 else None
        v30h.append(v30 or 0.0)
        dirn = 1 if c1030 > 0 else -1 if c1030 < 0 else 0
        s10b, s930b = (s10 / 10.0, s930 / 10.0)
        D.append({'d': d, 'val': d >= c, 'gap': -pc, 'gap_with': -pc * dirn, 'disp10': c10 / s10b, 'disp1030': c1030 / s10b, 'persist': 1.0 if c10 * c1030 > 0 else 0.0, 'onr': (onh - onl) / s10b if onh is not None and onl is not None else None, 'vr': vr, 's10': s10b, 'cont': dirn * (cl - c1030), 'trend': 100.0 * (abs(cl) > 2 * s930b), 'nb': nb.get(d, 0.0)})
    out = {'days': [sum((not x['val'] for x in D)), sum((x['val'] for x in D))]}
    for feat in ('gap', 'gap_with', 'disp10', 'disp1030', 'persist', 'onr', 'vr', 's10'):
        tr = sorted((abs(x[feat]) if feat in ('disp10', 'disp1030') else x[feat] for x in D if not x['val'] and x[feat] is not None))
        if not tr:
            continue
        key = (lambda x: abs(x[feat])) if feat in ('disp10', 'disp1030') else lambda x: x[feat]
        edges = sorted(set([tr[int(q * (len(tr) - 1))] for q in (0.2, 0.4, 0.6, 0.8)])) if feat != 'persist' else [0.5]
        res = {}
        for part in ('train', 'val'):
            rowsb = []
            for b in range(len(edges) + 1):
                lo_, hi_ = (edges[b - 1] if b else -1e+18, edges[b] if b < len(edges) else 1e+18)
                g = [x for x in D if x['val'] == (part == 'val') and x[feat] is not None and (lo_ <= key(x) < hi_)]
                if g:
                    m = lambda k: round(sum((x[k] for x in g)) / len(g), 1)
                    rowsb.append([len(g), m('cont'), m('trend'), m('nb')])
            res[part] = rowsb
        out[feat] = {'edges': [round(e, 2) for e in edges], **res}
    return out
