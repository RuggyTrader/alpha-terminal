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


# merged from amd/fc2.py
import math
from typing import Dict
try:
    from amd_ext import _Sim, _days, _mod
    from amd_unified import _day, LOOK, _sgn
    from amd_fc import features as fc_features, labels as fc_labels, _lr
    from amd_xa import xa_root, xa_cov
except ImportError:
    from amd_core import _Sim, _days, _mod
    from amd_model import _day, LOOK, _sgn, xa_root, xa_cov
    from amd_v2 import features as fc_features, labels as fc_labels, _lr
XROOTS = ('ES', 'RTY', 'YM', 'ZN', 'VX', '6E', 'GC', 'CL', 'VIX')
EQ = ('ES', 'RTY', 'YM')
LAB2 = ('RNG', 'MFE', 'MAE', 'MOVE', 'TRD', 'RET', 'R30', 'PER', 'BRK', 'UPX')
CLF2 = ('PER', 'BRK', 'UPX')
MIN_TRAIN, BETA_N, BETA_MIN = (250, 60, 30)
STORE2: Dict[str, dict] = {}
NAN = float('nan')
_ZK = {k: 0 for k in ('nb_rev_ot', 'ot_rev_nb', 'nb_take', 'ot_take', 'nb_busy', 'ot_busy', 'c_block')}

def _nz(v):
    return NAN if v is None else float(v)

def _mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None

def xfeat(day, mo, mp, pairs):
    R = {r: xa_root(r, day) for r in XROOTS}
    f = []
    for r in XROOTS:
        f += [R[r][0], R[r][1]]
    es = R['ES']
    div_es = mo - es[1] if mo is not None and es[1] is not None else None
    pp = [(x, y) for x, y in pairs if x is not None and y is not None][-BETA_N:]
    sxx = sum((y * y for x, y in pp))
    res = None
    if len(pp) >= BETA_MIN and sxx > 0 and (div_es is not None):
        res = mo - sum((x * y for x, y in pp)) / sxx * es[1]
    eq_or = [R[r][1] for r in EQ if R[r][1] is not None]
    conf = _sgn(mo) * sum((_sgn(x) for x in eq_or)) if mo is not None and eq_or else None
    div_rty = R['RTY'][1] - es[1] if R['RTY'][1] is not None and es[1] is not None else None
    lead = mp - es[3] if mp is not None and es[3] is not None else None
    a1, a0 = (_mean([R[r][1] for r in EQ]), _mean([R[r][0] for r in EQ]))
    acc = a1 - a0 if a1 is not None and a0 is not None else None
    xl = _mean([R[r][2] for r in EQ])
    f += [div_es, res, conf, div_rty, lead, acc, None if xl is None else xl - 0.5]
    return ([_nz(v) for v in f], es[1])

def _fit2(model, clf, X, Y):
    mu = sum(Y) / len(Y)
    if model == 'BASE' or (clf and len(set(Y)) < 2):
        return lambda x: mu
    import numpy as np
    from sklearn.preprocessing import StandardScaler
    A = np.asarray(X, dtype=float)
    keep = ~np.all(np.isnan(A), axis=0)
    A = A[:, keep]
    sc = StandardScaler().fit(A)
    Z = sc.transform(A)
    if model == 'LIN':
        from sklearn.linear_model import LogisticRegression, Ridge
        Z = np.nan_to_num(Z, nan=0.0)
        m = LogisticRegression(C=1.0, max_iter=1000).fit(Z, Y) if clf else Ridge(alpha=1.0).fit(Z, Y)
        tf = lambda x: np.nan_to_num(sc.transform(np.asarray([x], dtype=float)[:, keep]), nan=0.0)
    else:
        from sklearn.ensemble import HistGradientBoostingClassifier as G1, HistGradientBoostingRegressor as G2
        kw = dict(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0)
        m = (G1 if clf else G2)(**kw).fit(Z, Y)
        tf = lambda x: sc.transform(np.asarray([x], dtype=float)[:, keep])
    if clf:
        return lambda x: float(m.predict_proba(tf(x))[0][1])
    return lambda x: float(m.predict(tf(x))[0])

def _acc2(dg, st, lab, pm, px, y, mu):

    def g(k, v):
        dg[f'{lab}_{k}'] = dg.get(f'{lab}_{k}', 0.0) + v
    g('n', 1)
    if lab in CLF2:
        qb = min(max(mu, 1e-06), 1 - 1e-06)
        g('pos', y)
        g('llb', -(y * math.log(qb) + (1 - y) * math.log(1 - qb)))
        ll = {}
        for v, p in (('M', pm), ('X', px)):
            q = min(max(p, 1e-06), 1 - 1e-06)
            ll[v] = -(y * math.log(q) + (1 - y) * math.log(1 - q))
            g(v + 'll', ll[v])
            prev = st['oos'].setdefault(lab + v, [])
            g(v + 'U', sum((1.0 if (p > pp if y else pp > p) else 0.5 if p == pp else 0.0 for pp, yy in prev if yy != y)))
            prev.append((p, y))
        d = ll['M'] - ll['X']
    else:
        for k, v in (('sy', y), ('syy', y * y), ('sseb', (y - mu) ** 2)):
            g(k, v)
        for v, p in (('M', pm), ('X', px)):
            for k, w in (('sp', p), ('spp', p * p), ('spy', p * y), ('sse', (y - p) ** 2)):
                g(v + k, w)
        d = (y - pm) ** 2 - (y - px) ** 2
    g('sd', d)
    g('sdd', d * d)

def _day_net(ex, s, e, x):
    return (s * (x - e) - 2 * ex.stop_slip_ticks * ex.tick) * ex.point_value - 2 * ex.commission_per_side

def _tally(dg, k, net):
    dg[k + '_n'] = dg.get(k + '_n', 0) + 1
    dg[k + '_s'] = dg.get(k + '_s', 0.0) + net
    dg[k + '_ss'] = dg.get(k + '_ss', 0.0) + net * net

def run_fc2(bars, ex, lo, hi, model):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    if model == 'COV':
        return ([], xa_cov([str(d) for d, a, b in _days(T, 0, hi) if a >= lo]))
    st = STORE2.setdefault(f'{model}|{ex.name}', {'rec': {}, 'XM': [], 'XX': [], 'Y': {k: [] for k in LAB2}, 'D': [], 'oos': {}, 'pairs': []})
    rec = st['rec']
    sim, sh = (_Sim(ex), {'NB': _Sim(ex), 'OT': _Sim(ex)})
    cost = 2 * ex.commission_per_side + 2 * ex.stop_slip_ticks * ex.tick * ex.point_value
    dg = {'days': 0, 'oos_days': 0}
    hist, prev_close, yd, pb, fits, segd = ([], None, 0, None, None, [])
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = (yd, _sgn(C[b] - O[a]))
        sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-LOOK:])) / LOOK for mm in moves} if len(hist) >= LOOK and prev_close is not None else None
        ctx = {'op': op, 'pc': prev_close, 'sig': sig, 'yd0': yd0}
        nets, ntr = ({}, {})
        for m, s0 in sh.items():
            n0 = len(s0.closed)
            _day(bars, ex, s0, a, b, ctx, m, {m}, dict(_ZK))
            nets[m], ntr[m] = (round(sum((x.net for x in s0.closed[n0:])), 2), len(s0.closed) > n0)
        past = [rec[x] for x in sorted(rec) if x < d]
        ok_day = len(past) >= 22 and b - a > 60
        orl = math.log(C[a + 29] / O[a]) if ok_day else None
        if ok_day:
            so = _mean([abs(r['orl']) for r in past[-20:] if r.get('orl') is not None])
            sr = _mean([abs(r['rdl']) for r in past[-20:]])
            mo = orl / so if so else None
            mp = past[-1]['rdl'] / sr if sr else None
            xm = fc_features(bars, a, pb, past)
            xf, es_or = xfeat(str(d), mo, mp, st['pairs'])
            xx = xm + xf
        if a >= lo:
            dg['days'] += 1
            segd.append(str(d))
            if fits is None:
                ok = [i for i, dd in enumerate(st['D']) if dd < d]
                fits = {}
                if len(ok) >= MIN_TRAIN:
                    for lab in LAB2:
                        rows = [i for i in ok if st['Y'][lab][i] is not None]
                        if len(rows) >= 50:
                            Y = [st['Y'][lab][i] for i in rows]
                            fits[lab] = (_fit2(model, lab in CLF2, [st['XM'][i] for i in rows], Y), _fit2(model, lab in CLF2, [st['XX'][i] for i in rows], Y), sum(Y) / len(Y))
            if ok_day:
                atr = sum((r['rng'] for r in past[-20:])) / 20
                y0 = fc_labels(bars, a, b, ex, atr, nets['NB'], nets['OT'], ntr['NB'], ntr['OT'])
                e = O[a + 30]
                y = {k: y0[k] for k in ('RNG', 'MFE', 'MAE', 'MOVE', 'TRD', 'PER', 'BRK')}
                y['RET'], y['R30'] = ((C[b] - e) / atr, (C[a + 59] - e) / atr)
                y['UPX'] = 1 if _day_net(ex, 1, e, C[b]) > 0 else 0
                if fits:
                    dg['oos_days'] += 1
                    pr = {lab: (fm(xm), fx(xx), mu) for lab, (fm, fx, mu) in fits.items()}
                    for lab, (pm, px, mu) in pr.items():
                        if y[lab] is not None:
                            _acc2(dg, st, lab, pm, px, y[lab], mu)
                    _tally(dg, 'tl', _day_net(ex, 1, e, C[b]))
                    for lab, k, xe in (('RET', 't', C[b]), ('R30', 't3', C[a + 59])):
                        if lab not in pr:
                            continue
                        for v, p in (('m', pr[lab][0]), ('x', pr[lab][1])):
                            if abs(p) * atr * ex.point_value > cost:
                                s = 1 if p > 0 else -1
                                _tally(dg, k + v, _day_net(ex, s, e, xe))
                                if k == 't' and v == 'x':
                                    sim.enter(a + 30, T[a + 30], s, e, None, None)
                                    for j in range(a + 30, b + 1):
                                        sim.bar(j, T[j], O[j], H[j], L[j], C[j], first=j == a + 30)
                                    sim.market_exit(b, T[b], C[b], 'EOD')
                st['XM'].append(xm)
                st['XX'].append(xx)
                st['D'].append(d)
                for lab in LAB2:
                    st['Y'][lab].append(y[lab])
        if d not in rec:
            rv2 = sum((_lr(C, j) ** 2 for j in range(a + 1, b + 1)))
            rec[d] = {'d': d, 'rng': max(H[a:b + 1]) - min(L[a:b + 1]), 'lv': math.log(rv2) if rv2 > 0 else -20.0, 'orv': sum(V[a:a + 30]), 'c': C[b], 'ret': C[b] - O[a], 'nb': nets['NB'], 'ot': nets['OT'], 'cl': (C[b] - min(L[a:b + 1])) / (max(H[a:b + 1]) - min(L[a:b + 1])) if max(H[a:b + 1]) > min(L[a:b + 1]) else 0.5, 'orl': math.log(C[a + 29] / O[a]) if b - a > 30 else None, 'rdl': math.log(C[b] / O[a])}
            if ok_day:
                st['pairs'].append((mo, es_or))
        hist.append(moves)
        prev_close, pb = (C[b], b)
    dg.update(xa_cov(segd))
    for k in list(dg):
        if isinstance(dg[k], float):
            dg[k] = round(dg[k], 4)
    return (sim.closed, dg)
