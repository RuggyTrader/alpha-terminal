from __future__ import annotations
import math
from typing import Any, Dict, List
from ote_indicators import atr, round_to_mintick
from amd_core import ZONES, NEXT_STOP, fib, htf, fractals, pools, setups, PDArrays, cvd_series, divergence, hidden_divergence, session_of
ACCOUNT = 25000.0
MAX_CONTRACTS = 30
SPLIT = '2023-01-01'

def _wstats(nets, wk):
    gw, gl = (sum((v for v in nets if v > 0)), -sum((v for v in nets if v <= 0)))
    sd = float(wk.std(ddof=1)) if len(wk) > 1 else 0.0
    return {'n': len(nets), 'net': round(sum(nets), 2), 'pf': round(gw / gl, 2) if gl > 0 else None, 'wk_avg': round(float(wk.mean()), 2) if len(wk) else None, 'wk_med': round(float(wk.median()), 2) if len(wk) else None, 'weeks': len(wk), 'wk_pos': int((wk > 0).sum()), 'wk_t': round(float(wk.mean()) / sd * math.sqrt(len(wk)), 2) if sd > 0 else None}

def summary(res, times):
    import pandas as pd
    tr = res['trades']
    i0, i1 = (pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None))
    wk = pd.Series(0.0, index=pd.period_range(i0.to_period('W-SUN'), i1.to_period('W-SUN'), freq='W-SUN'))
    yr: Dict[str, float] = {}
    ex: Dict[str, list] = {}
    peak = cum = dd = 0.0
    for x in tr:
        et = pd.Timestamp(x.exit_time).tz_localize(None)
        wk[et.to_period('W-SUN')] += x.net
        yr[str(et.year)] = round(yr.get(str(et.year), 0.0) + x.net, 2)
        e = ex.setdefault(x.reason, [0, 0.0])
        e[0] += 1
        e[1] = round(e[1] + x.net, 2)
        cum += x.net
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    nets = [x.net for x in tr]
    out = _wstats(nets, wk)
    c = pd.Timestamp(SPLIT)
    split = {}
    for name, sel in (('train', lambda t: t < c), ('val', lambda t: t >= c)):
        z = [x for x in tr if sel(pd.Timestamp(x.exit_time).tz_localize(None))]
        split[name] = dict(_wstats([x.net for x in z], wk[[sel(p.start_time) for p in wk.index]]), gross=round(sum((x.gross for x in z)), 2))
    out.update(gross=round(sum((x.gross for x in tr)), 2), comm=round(sum((x.commission for x in tr)), 2), win=round(100 * sum((1 for v in nets if v > 0)) / len(nets), 2) if nets else None, avg=round(sum(nets) / len(nets), 2) if nets else None, ddi=round(res.get('max_drawdown_intraday') or 0.0, 2), ddr=round(dd, 2), tpw=round(len(tr) / max(1, len(wk)), 2), years=yr, long=round(sum((x.net for x in tr if x.side > 0)), 2), short=round(sum((x.net for x in tr if x.side < 0)), 2), exits=ex, split=split, span=[str(times[0])[:16], str(times[-1])[:16]])
    return out

def _diag(tr, tick):
    if not tr:
        return {}
    import pandas as pd
    edges = (0.5, 1, 2, 3, 5)
    mfe = [0] * 6
    for x in tr:
        mfe[sum((1 for e in edges if x.mfe_r >= e))] += 1
    los = [x for x in tr if x.net <= 0]
    tps = [x for x in tr if x.reason == 'TP']
    be = [x for x in tr if x.reason == 'STOP' and abs(x.exit - x.entry) <= 2 * tick]
    streak = cur = 0
    for x in tr:
        cur = cur + 1 if x.net <= 0 else 0
        streak = max(streak, cur)
    q: Dict[str, float] = {}
    for x in tr:
        kq = str(pd.Timestamp(x.exit_time).tz_localize(None).to_period('Q'))
        q[kq] = round(q.get(kq, 0.0) + x.net, 2)
    win = [x for x in tr if x.net > 0]
    cls: Dict[str, list] = {}
    for x in tr:
        c = (getattr(x, 'meta', {}) or {}).get('cls', '-')
        e = cls.setdefault(c, [0, 0.0, 0])
        e[0] += 1
        e[1] = round(e[1] + x.net, 2)
        e[2] += int(x.net > 0)
    big = {str(b): sum((1 for x in tr if x.net >= b)) for b in (250, 500, 1000, 2000, 3000)}
    return {'mfe_R_hist(<.5,<1,<2,<3,<5,5+)': mfe, 'losers_reached_1R': sum((1 for x in los if x.mfe_r >= 1)), 'losers_reached_2R': sum((1 for x in los if x.mfe_r >= 2)), 'n_losers': len(los), 'tp_exits': len(tps), 'tp_then_ran_1R': sum((1 for x in tps if x.post_r >= 1)), 'tp_then_ran_3R': sum((1 for x in tps if x.post_r >= 3)), 'be_exits': len(be), 'be_then_ran_1R': sum((1 for x in be if x.post_r >= 1)), 'hold_win': round(sum((x.hold for x in win)) / len(win), 1) if win else None, 'hold_loss': round(sum((x.hold for x in los)) / len(los), 1) if los else None, 'max_win': round(max((x.net for x in tr)), 2), 'max_loss': round(min((x.net for x in tr)), 2), 'loss_streak': streak, 'risk_pts_avg': round(sum((abs(x.entry - x.init_stop) for x in tr)) / len(tr), 2), 'wins_at_least': big, 'cls': cls, 'quarters': q, 'max_qty': max((x.qty for x in tr))}

def execution(scenario: str):
    from ote_strategy import Execution
    c = {'B': (0.74, 1), 'S': (1.5, 2), 'X': (2.0, 4)}[scenario]
    return Execution(name=f'AMD_{scenario}', path='conservative', sizing='fixed1', tick=0.25, point_value=2.0, commission_per_side=c[0], stop_slip_ticks=c[1], limit_through_ticks=1)
ROOTS = {'MNQ': (0.25, 2.0, 1.0), 'MES': (0.25, 5.0, 1.0), 'M2K': (0.1, 5.0, 1.0), 'MYM': (1.0, 0.5, 1.0), 'MGC': (0.1, 10.0, 2.2 / 1.9), 'MCL': (0.01, 100.0, 1.16 / 1.9)}
INSTR = {'root': 'MNQ', 'tick': 0.25, 'pv': 2.0, 'cf': 1.0}
_execution_mnq = execution

def set_root(root: str):
    global execution
    t, pv, cf = ROOTS[root]
    INSTR.update(root=root, tick=t, pv=pv, cf=cf)
    if root == 'MNQ':
        execution = _execution_mnq
        return
    from ote_strategy import Execution

    def execution(scenario: str):
        c = {'B': (0.74, 1), 'S': (1.5, 2), 'X': (2.0, 4)}[scenario]
        return Execution(name=f'AMD_{scenario}_{root}', path='conservative', sizing='fixed1', tick=t, point_value=pv, commission_per_side=round(c[0] * cf, 4), stop_slip_ticks=c[1], limit_through_ticks=1)

def amd_jobs(items):
    from amd_v2 import job as V2Job
    out = []
    for it in items:
        if it.startswith('EV:'):
            try:
                from amd_ev import EVJob
            except ImportError:
                from ote_data import EVJob
            out.append(EVJob(it))
            continue
        if it.startswith(('V', 'X:', 'N:', 'EXV:')):
            out.append(V2Job(it))
            continue
        if 'AmdJob' not in globals():
            raise ValueError(f'{it}: AMD v1 / event-study jobs are archived; rebuild with ARCHIVE_AMD_V1 = False')
        if it == 'ES' or it.startswith('AU:'):
            from amd_study import StudyJob
            out.append(StudyJob(it))
        else:
            out.append(AmdJob(it))
    return out
AUX: dict = {}
AUX_ROOTS: list = []
AUX_CHECKS = tuple(range(600, 931, 30))
_AUX_SORTED: dict = {}

def aux_bar(root, expiry, t_end, o, c, v):
    mm = t_end.hour * 60 + t_end.minute
    if mm < 571 or mm > 960:
        return
    day = AUX.setdefault(root, {}).setdefault(str(t_end.date()), {})
    rec = day.setdefault(expiry, {'o': None, 'c': {}, 'v': 0.0})
    if mm == 571:
        rec['o'] = o
    rec['v'] += v or 0.0
    for chk in AUX_CHECKS:
        if chk - 5 <= mm <= chk:
            rec['c'][chk] = c
    _AUX_SORTED.pop(root, None)

def _aux_front(days, key):
    i = days[1].get(key)
    if i is None or i == 0:
        return None
    prev = days[2][days[0][i - 1]]
    today = days[2][key]
    cands = [e for e in sorted(prev, key=lambda e: -prev[e]['v']) if e in today]
    return today[cands[0]] if cands else None

def aux_disp(root, day, mm, look=14, need=10):
    D = AUX.get(root)
    if not D:
        return None
    if root not in _AUX_SORTED:
        ks = sorted(D)
        _AUX_SORTED[root] = (ks, {k: n for n, k in enumerate(ks)}, D)
    days = _AUX_SORTED[root]
    cur = _aux_front(days, day)
    if cur is None or not cur['o'] or mm not in cur['c']:
        return None
    i = days[1][day]
    hist = []
    for k in days[0][max(0, i - look):i]:
        r = _aux_front(days, k)
        if r is not None and r['o'] and (mm in r['c']):
            hist.append(abs(r['c'][mm] / r['o'] - 1.0))
    if len(hist) < need or sum(hist) <= 0:
        return None
    return (cur['c'][mm] / cur['o'] - 1.0) / (sum(hist) / len(hist))


# merged from amd/plans.py
PLANS = {'M': dict(tgt=2000.0, st=1, lk=None, dll=0.0, md=0, cons=0.0), 'B': dict(tgt=1500.0, st=0, lk=100.0, dll=600.0, md=1, cons=0.0), 'R': dict(tgt=1500.0, st=0, lk=100.0, dll=0.0, md=4, cons=0.3)}

def _run(D, i, p, ix, k, funded, horizon):
    import pandas as pd
    kind = p
    p = PLANS[p]
    bal = hi = 0.0
    floor = -1000.0
    lock = (0.0 if kind == 'B' else p['lk']) if funded else p['lk']
    pays, days, best, cyc, qd, last = ([], 0, 0.0, 0.0, 0, 0.0)
    end = D[i][0] + pd.Timedelta(days=horizon) if i < len(D) else None
    j = i
    while j < len(D) and D[j][0] < end:
        day, trs = D[j]
        dn = 0.0
        for net, mae in trs:
            if p['dll'] and dn <= -p['dll']:
                break
            if (p['st'] or ix) and bal + dn - k * mae < floor:
                return ('breach', j, pays)
            dn += k * net
        bal += dn
        days += 1
        if bal < floor:
            return ('breach', j, pays)
        if lock is not None:
            hi = max(hi, bal)
            floor = max(floor, min(hi - 1000.0, lock))
        if not funded:
            best = max(best, dn)
            if bal >= p['tgt'] and days >= p['md'] and (not p['cons'] or best <= p['cons'] * bal):
                return ('pass', j, pays)
        else:
            cyc += dn
            qd += dn > 0
            best = max(best, dn)
            amt = 0.0
            if kind == 'M' and bal >= 400:
                amt = min(bal, 12000.0 - sum((a for a, _ in pays)))
            elif kind == 'B' and days >= 2 and (qd >= 2) and (bal - 1100 >= 250) and (bal - (1100 if not pays else last) >= 250) and (best <= 0.5 * cyc):
                amt = min(1000.0, bal - 1100)
            elif kind == 'R' and bal - 1100 >= 500 and (not pays or bal - last >= 250):
                amt = bal - 1100
            if amt > 0:
                pays.append((amt, j))
                bal -= amt
                last, cyc, qd, best = (bal, 0.0, 0, 0.0)
                if kind == 'M' and sum((a for a, _ in pays)) >= 12000.0 or (kind == 'B' and len(pays) >= 5):
                    return ('live', j, pays)
        j += 1
    return ('open', j, pays)

def plan_sim(trades, times, plan, k=1, eval_days=365, funded_days=180):
    import pandas as pd
    if not trades:
        return None
    D = {}
    for x in sorted(trades, key=lambda x: str(x.exit_time)):
        day = (pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).normalize()
        D.setdefault(day, []).append((x.net, abs(x.mae_points) * 2.0 * abs(x.qty)))
    D = sorted(D.items())
    t0, t1 = (pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None))
    starts = pd.date_range(t0.normalize() + pd.Timedelta(days=(7 - t0.weekday()) % 7), t1 - pd.Timedelta(days=eval_days), freq='7D')
    share = {'M': 0.8, 'B': 0.8, 'R': 0.9}[plan[0]]
    ix = plan.endswith('s')
    ev, fu, dpass, dpay, paid, npay = ({'pass': 0, 'breach': 0, 'open': 0}, {'breach': 0, 'live': 0, 'open': 0}, [], [], [], [])
    i = 0
    for st in starts:
        while i < len(D) and D[i][0] < st:
            i += 1
        s, j, _ = _run(D, i, plan[0], ix, k, False, eval_days)
        ev[s] += 1
        if s != 'pass':
            paid.append(0.0)
            continue
        dpass.append((D[j][0] - st).days)
        f, j2, pays = _run(D, j + 1, plan[0], ix, k, True, funded_days)
        fu[f] += 1
        paid.append(share * sum((a for a, _ in pays)))
        npay.append(len(pays))
        if pays:
            dpay.append((D[pays[0][1]][0] - D[j][0]).days)
    n = max(1, len(starts))
    npass = max(1, ev['pass'])
    med = lambda v: float(pd.Series(v).median()) if v else None
    return {'ev': [round(100 * ev[x] / n, 1) for x in ('pass', 'breach', 'open')], 'd_pass': med(dpass), 'fu': [round(100 * fu[x] / npass, 1) for x in ('breach', 'live', 'open')], 'd_pay1': med(dpay), 'paid_1': round(100 * sum((1 for v in npay if v)) / npass, 1), 'n_pay': round(sum(npay) / npass, 2), 'usd_per_start': round(sum(paid) / n, 2), 'usd_per_pass': round(sum(paid) / npass, 2), 'starts': len(starts)}


# merged from amd/unified.py
import datetime as _dt
import math
from typing import Dict, List
try:
    from amd_ext import _Sim, _days, _mod, RTH_OPEN
except ImportError:
    from amd_core import _Sim, _days, _mod, RTH_OPEN
LOOK, M_OR, K_TP = (14, 30, 10.0)
POLICIES = ('NB', 'OT', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'FH', 'F0', 'FI', 'FR')
FROZEN_CUT = (-9.4901, -8.7987)
FROZEN_MAP = {'FH': ('NB', 'OT', 'OT'), 'F0': ('-', 'OT', 'OT'), 'FI': ('OT', 'NB', 'NB')}
SPLIT_DAY = _dt.date(2023, 1, 1)
HAR_MIN = 250
STORE: Dict[str, dict] = {}

def _sgn(x):
    return (x > 0) - (x < 0)

def _day(bars, ex, sim, a, b, ctx, pol, elig, dg):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    tick = ex.tick
    op, pc, sig, yd0 = (ctx['op'], ctx['pc'], ctx['sig'], ctx['yd0'])
    nb_on = 'NB' in elig and sig is not None
    ot_on = 'OT' in elig
    e = a
    while e <= b and _mod(T[e]) < RTH_OPEN + M_OR:
        e += 1
    rh, rl = (max(H[a:e]), min(L[a:e])) if e > a else (None, None)
    cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
    ot_done = e > b
    raw_or = nb_state = 0
    pending = None
    pv_cum = vol_cum = 0.0
    s_now = 0.0
    act = False

    def band(s):
        return (max(op, pc) * (1 + s), min(op, pc) * (1 - s))
    for k in range(a, b + 1):
        entered = False
        if pending is not None:
            side, pending = (pending, None)
            if sim.pos is not None and sim.pos.side != side:
                if sim.pos.meta.get('own') == 'OT':
                    dg['nb_rev_ot'] += 1
                sim.market_exit(k, T[k], O[k], 'REV' if side else 'TRAIL')
            if side and sim.pos is None:
                ub, lb = band(s_now)
                sim.enter(k, T[k], side, O[k], None, None)
                sim.pos.init_stop = ub if side > 0 else lb
                sim.pos.meta = {'own': 'NB'}
                if pol == 'E' and rh is not None:
                    st = rl if side > 0 else rh
                    if side * (O[k] - st) > 0:
                        sim.pos._stop = st
                entered = True
        ot_new = False
        if not ot_done and k >= e:
            side = 1 if H[k] >= rh + tick else -1 if L[k] <= rl - tick else 0
            if side:
                ot_done, raw_or = (True, side)
                px = max(O[k], rh + tick) if side > 0 else min(O[k], rl - tick)
                rng = rh - rl
                ok = ot_on and side != yd0 and (rng >= 2 * cost_pts)
                if ok and pol == 'C' and (nb_state != side):
                    ok = False
                    dg['c_block'] += 1
                if ok:
                    stop, tp = (round((rl if side > 0 else rh) / tick) * tick, px + side * K_TP * rng)
                    p = sim.pos
                    if p is None:
                        sim.enter(k, T[k], side, px, stop, tp)
                        sim.pos.meta = {'own': 'OT'}
                        ot_new, act = (True, False)
                        if pol == 'D':
                            sim.pos._tp = None
                    elif pol == 'A' and p.side == side:
                        p._stop, p._tp, p.meta = (stop, tp, {'own': 'OT'})
                        dg['ot_take'] += 1
                    elif pol == 'A':
                        sim.market_exit(k, T[k], px, 'REV')
                        sim.enter(k, T[k], side, px, stop, tp)
                        sim.pos.meta = {'own': 'OT'}
                        ot_new = True
                        dg['ot_rev_nb'] += 1
                    else:
                        dg['ot_busy'] += 1
        if sim.pos is not None:
            if ot_new:
                sim.bar(k, T[k], sim.pos.entry, H[k], L[k], C[k], first=True)
            else:
                sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=entered)
        pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
        vol_cum += V[k] or 0.0
        vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
        mm = _mod(T[k]) + 1
        if k == b:
            if sim.pos is not None:
                sim.market_exit(k, T[k], C[k], 'EOD')
            break
        if sig is not None and mm % 30 == 0 and (10 * 60 <= mm <= 15 * 60 + 30):
            s_now = sig.get(mm, 0.0)
            ub, lb = band(s_now)
            c = C[k]
            want = 1 if c > ub else -1 if c < lb else 0
            nb_state = want
            nb_ok = nb_on and (pol != 'C' or raw_or == want)
            p = sim.pos
            own = p.meta.get('own') if p is not None else None
            if p is not None and (own == 'NB' or pol == 'D'):
                if pol == 'D' and want == p.side:
                    act = True
                if own == 'NB' or act:
                    trail = max(ub, vwap) if p.side > 0 else min(lb, vwap)
                    if want == -p.side:
                        pending = want if nb_ok and own == 'NB' else 0
                        if pol == 'C' and nb_on and (not nb_ok) and want:
                            dg['c_block'] += 1
                    elif p.side * (c - trail) < 0:
                        pending = 0
            elif p is not None:
                if want and nb_on and (pol in ('A', 'G')):
                    if want == p.side:
                        p._stop, p._tp, p.meta = (None, None, {'own': 'NB'})
                        dg['nb_take'] += 1
                    else:
                        pending = want
                elif want and nb_on:
                    dg['nb_busy'] += 1
            elif want and nb_ok:
                pending = want
            elif want and pol == 'C' and nb_on:
                dg['c_block'] += 1

def _ols(X, y):
    n = len(X[0])
    A = [[sum((r[i] * r[j] for r in X)) for j in range(n)] + [sum((r[i] * v for r, v in zip(X, y)))] for i in range(n)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(A[r][i]))
        if abs(A[piv][i]) < 1e-12:
            return None
        A[i], A[piv] = (A[piv], A[i])
        for r in range(n):
            if r != i:
                f = A[r][i] / A[i][i]
                A[r] = [x - f * z for x, z in zip(A[r], A[i])]
    return [A[i][n] / A[i][i] for i in range(n)]

def _har_x(lv, i):
    m = lambda w: math.log(sum((math.exp(v) for v in lv[i - w:i])) / w)
    return [1.0, lv[i - 1], m(5), m(22)]

def _har_fit(lv):
    rows = [(_har_x(lv, i), lv[i]) for i in range(22, len(lv))]
    if len(rows) < HAR_MIN:
        return None
    return _ols([r[0] for r in rows], [r[1] for r in rows])

def _vf_add(dg, h, f, y, naive, m22):
    for key, v in (('n', 1.0), ('sy', y), ('syy', y * y), ('sf', f), ('sff', f * f), ('sfy', f * y), ('e_har', (y - f) ** 2), ('e_naive', (y - naive) ** 2), ('e_m22', (y - m22) ** 2)):
        dg[f'vf_{h}_{key}'] = dg.get(f'vf_{h}_{key}', 0.0) + v

def run_unified(bars, ex, lo, hi, pol):
    if pol not in POLICIES:
        raise ValueError(pol)
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    sim = _Sim(ex)
    st = STORE.setdefault(f'{pol}|{ex.name}', {'lv': {}, 'est': [], 'map': None, 'cut': None})
    dg = {k: 0 for k in ('days', 'nb_rev_ot', 'ot_rev_nb', 'nb_take', 'ot_take', 'nb_busy', 'ot_busy', 'c_block')}
    shadow = {m: _Sim(ex) for m in ('NB', 'OT')} if pol == 'F' else {}
    hist: List[Dict[int, float]] = []
    prev_close, yd, coef, fitted = (None, 0, None, False)
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = (yd, _sgn(C[b] - O[a]))
        rv2 = sum((math.log(C[j] / C[j - 1]) ** 2 for j in range(a + 1, b + 1) if C[j] > 0 and C[j - 1] > 0))
        if a >= lo:
            dg['days'] += 1
            sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-LOOK:])) / LOOK for mm in moves} if len(hist) >= LOOK and prev_close is not None else None
            ctx = {'op': op, 'pc': prev_close, 'sig': sig, 'yd0': yd0}
            elig = {'NB': {'NB'}, 'OT': {'OT'}, 'D': {'OT'}, 'E': {'NB'}}.get(pol, {'NB', 'OT'})
            if pol in ('FH', 'F0', 'FI', 'FR'):
                lvd = st['lv']
                past = sorted((x for x in lvd if x < d))
                if not fitted:
                    coef, fitted = (_har_fit([lvd[x] for x in past]), True)
                elig = set()
                if coef is not None and len(past) >= 22 and (d >= SPLIT_DAY):
                    lv = [lvd[x] for x in past[-22:]] + [0.0]
                    f = sum((c_ * x_ for c_, x_ in zip(coef, _har_x(lv, 22))))
                    t = (f >= FROZEN_CUT[0]) + (f >= FROZEN_CUT[1])
                    if pol == 'FR':
                        m = 'NB' if d.toordinal() * 2654435761 % 2 ** 32 % 3 == 0 else 'OT'
                    else:
                        m = FROZEN_MAP[pol][t]
                    elig = {m} - {'-'}
                    dg[f'fz_t{t}'] = dg.get(f'fz_t{t}', 0) + 1
                _day(bars, ex, sim, a, b, ctx, 'B', elig, dg)
            elif pol == 'F':
                lvd = st['lv']
                past = sorted((x for x in lvd if x < d))
                if not fitted:
                    coef, fitted = (_har_fit([lvd[x] for x in past]), True)
                f = None
                if coef is not None and len(past) >= 22:
                    lv = [lvd[x] for x in past[-22:]] + [0.0]
                    f = sum((c_ * x_ for c_, x_ in zip(coef, _har_x(lv, 22))))
                    if rv2 > 0:
                        y = math.log(rv2)
                        _vf_add(dg, 'tr' if d < SPLIT_DAY else 'va', f, y, lv[21], _har_x(lv, 22)[3])
                nets = {}
                for m, s0 in shadow.items():
                    n0 = len(s0.closed)
                    _day(bars, ex, s0, a, b, ctx, m, {m}, dict.fromkeys(dg, 0))
                    nets[m] = [x.net for x in s0.closed[n0:]]
                if d < SPLIT_DAY:
                    if f is not None:
                        st['est'].append((f, nets['NB'], nets['OT']))
                    elig = set()
                else:
                    if st['map'] is None:
                        fs = sorted((x[0] for x in st['est']))
                        st['cut'] = (fs[len(fs) // 3], fs[2 * len(fs) // 3]) if fs else (0.0, 0.0)
                        mp = []
                        for t in range(3):
                            rows = [x for x in st['est'] if (x[0] >= st['cut'][0]) + (x[0] >= st['cut'][1]) == t]
                            mean = {m: sum((sum(r[1 + i]) for r in rows)) / max(1, sum((len(r[1 + i]) for r in rows))) for i, m in enumerate(('NB', 'OT'))}
                            best = max(mean, key=mean.get)
                            mp.append(best if mean[best] > 0 else '-')
                        st['map'] = mp
                    elig = set()
                    if f is not None:
                        t = (f >= st['cut'][0]) + (f >= st['cut'][1])
                        elig = {st['map'][t]} - {'-'}
                        for m in ('NB', 'OT'):
                            for x in nets[m]:
                                key = f't{t}_{m}'
                                dg[key + '_n'] = dg.get(key + '_n', 0) + 1
                                dg[key + '_s'] = round(dg.get(key + '_s', 0.0) + x, 2)
                _day(bars, ex, sim, a, b, ctx, 'B', elig, dg)
            else:
                _day(bars, ex, sim, a, b, ctx, pol, elig, dg)
        if rv2 > 0:
            st['lv'].setdefault(d, math.log(rv2))
        hist.append(moves)
        prev_close = C[b]
    if pol == 'F' and st['map'] is not None and (not st.get('emitted')):
        st['emitted'] = True
        for t in range(3):
            dg[f'f_map{t}'] = {'-': 0, 'NB': 1, 'OT': 2}[st['map'][t]]
            dg[f'f_cut{t}'] = round(st['cut'][t], 4) if t < 2 else 0
            rows = [x for x in st['est'] if (x[0] >= st['cut'][0]) + (x[0] >= st['cut'][1]) == t]
            for i, m in enumerate(('NB', 'OT')):
                dg[f'tr{t}_{m}_n'] = sum((len(r[1 + i]) for r in rows))
                dg[f'tr{t}_{m}_s'] = round(sum((sum(r[1 + i]) for r in rows)), 2)
    return (sim.closed, dg)


# merged from amd/xa.py
import bisect
import math
XA: dict = {}
XA_ROOTS: list = []
XA_META: dict = {'missing': []}
XA_CHK = (600, 630, 960)
_XS: dict = {}
_XR: dict = {}

def xa_bar(root, expiry, t_end, o, h, l, c, v):
    mm = t_end.hour * 60 + t_end.minute
    if mm < 571 or mm > 960:
        return
    day = XA.setdefault(root, {}).setdefault(str(t_end.date()), {})
    if not day:
        _XS.pop(root, None)
    rec = day.get(expiry)
    if rec is None:
        rec = day[expiry] = {'o': None, 'h': None, 'l': None, 'c': {}, 'v': 0.0, 'f': mm}
    if rec['o'] is None and rec['f'] <= 575 and (mm <= 575):
        rec['o'] = o
    if mm <= 600:
        rec['h'] = h if rec['h'] is None else max(rec['h'], h)
        rec['l'] = l if rec['l'] is None else min(rec['l'], l)
    rec['v'] += v or 0.0
    for k in XA_CHK:
        if k - 5 <= mm <= k:
            rec['c'][k] = c

def _keys(root):
    s = _XS.get(root)
    if s is None:
        ks = sorted(XA.get(root) or {})
        s = _XS[root] = (ks, {k: i for i, k in enumerate(ks)})
    return s

def _front(root, day):
    D = XA[root]
    ks, ix = _keys(root)
    i = ix.get(day)
    if not i:
        return (None, None)
    prev, today = (D[ks[i - 1]], D[day])
    c = [e for e in sorted(prev, key=lambda e: (-prev[e]['v'], e)) if e in today]
    return (c[0], today[c[0]]) if c else (None, None)

def _raw(root, day):
    key = (root, day)
    if key in _XR:
        return _XR[key]
    out = None
    D = XA.get(root)
    if D and day in D:
        e, r = _front(root, day)
        if r is not None and r['o'] and (600 in r['c']):
            ks, ix = _keys(root)
            pc = po = None
            for k in reversed(ks[max(0, ix[day] - 5):ix[day]]):
                q = D[k].get(e)
                if q is not None and 960 in q['c']:
                    pc, po = (q['c'][960], q['o'])
                    break
            on = math.log(r['o'] / pc) if pc else None
            orr = math.log(r['c'][600] / r['o'])
            loc = (r['c'][600] - r['l']) / (r['h'] - r['l']) if r['h'] is not None and r['h'] > r['l'] else None
            prd = math.log(pc / po) if pc and po else None
            out = (on, orr, loc, prd)
    _XR[key] = out
    return out

def xa_root(root, day, look=20, need=10):
    if root not in XA:
        return (None, None, None, None)
    r = _raw(root, day)
    if r is None:
        return (None, None, None, None)
    ks, ix = _keys(root)
    i = bisect.bisect_left(ks, day)
    hist = [h for h in (_raw(root, k) for k in ks[max(0, i - look):i]) if h is not None]
    out = []
    for j in range(4):
        if j == 2:
            out.append(r[2])
            continue
        vals = [abs(h[j]) for h in hist if h[j] is not None]
        s = sum(vals) / len(vals) if len(vals) >= need else 0.0
        out.append(r[j] / s if r[j] is not None and s > 0 else None)
    return tuple(out)

def xa_cov(days):
    dg = {'cov_days': len(days)}
    for root in XA_ROOTS:
        dg[f'cov_{root}_raw'] = sum((1 for d in days if root in XA and _raw(root, d) is not None))
        dg[f'cov_{root}_ok'] = sum((1 for d in days if None not in xa_root(root, d)[:2]))
    for root in XA_META['missing']:
        dg[f'miss_{root}'] = 1
    return dg

def xa_reset():
    XA.clear()
    _XS.clear()
    _XR.clear()
    XA_META['missing'] = []


# merged from amd/fc2b.py
def _deps():
    try:
        from amd_ext import _Sim, _mod
        from amd_unified import _sgn
        from amd_fc import labels, _fit
        from amd_fc2c import _walk, _t, _fin, MIN_TRAIN3, STORE3
    except ImportError:
        from amd_core import _Sim, _mod
        from amd_model import _sgn
        from amd_v2 import labels, _fit, _walk, _t, _fin, MIN_TRAIN3, STORE3
    return (_Sim, _mod, _sgn, labels, _fit, _walk, _t, _fin, MIN_TRAIN3, STORE3)

def run_fc2b(bars, ex, lo, hi, var):
    if var not in ('OT', 'OTF'):
        raise ValueError(var)
    _Sim, _mod, _sgn, fc_labels, fc_fit, _walk, _t, _fin, MIN_TRAIN3, STORE3 = _deps()
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    st = STORE3.setdefault(f'B{var}|{ex.name}', {'rec': {}, 'X': [], 'Y': {'MFE': [], 'MAE': []}, 'D': []})
    sim, tick = (_Sim(ex), ex.tick)
    cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
    dg = {'days': 0, 'pred_days': 0, 'tgt_f': 0, 'tgt_keep': 0, 'tp_hit': 0}
    fits, yd = (None, 0)
    for d, a, b, ctx, nets, past, x in _walk(bars, ex, hi, st['rec']):
        yd0, yd = (yd, (C[b] > O[a]) - (C[b] < O[a]))
        e = a
        while e <= b and _mod(T[e]) < 9 * 60 + 30 + 30:
            e += 1
        if e > b:
            continue
        rh, rl = (max(H[a:e]), min(L[a:e]))
        if a < lo:
            continue
        dg['days'] += 1
        if fits is None:
            fits = {}
            if len(st['D']) >= MIN_TRAIN3:
                for lab in ('MFE', 'MAE'):
                    rows = [(xx, yy) for xx, yy in zip(st['X'], st['Y'][lab]) if yy is not None]
                    if len(rows) >= 50:
                        fits[lab] = fc_fit('LIN', lab, [r[0] for r in rows], [r[1] for r in rows], [])
        atr = sum((r['rng'] for r in past[-20:])) / 20 if len(past) >= 20 else None
        fc_ = {lab: f(x) for lab, f in fits.items()} if x is not None and atr else {}
        if fc_:
            dg['pred_days'] += 1
        s0 = _sgn(C[a + 29] - O[a])
        n_before = len(sim.closed)
        start, side = (None, 0)
        for k in range(e, b + 1):
            if H[k] >= rh + tick:
                side, px = (1, max(O[k], rh + tick))
            elif L[k] <= rl - tick:
                side, px = (-1, min(O[k], rl - tick))
            if side and side == yd0:
                break
            if side:
                rng = rh - rl
                if rng < 2 * cost_pts:
                    side = 0
                    break
                stop = round((rl if side > 0 else rh) / tick) * tick
                tp = px + side * 10.0 * rng
                if var == 'OTF' and fc_ and s0:
                    lab = 'MFE' if side == s0 else 'MAE'
                    tf = O[e] + side * max(fc_.get(lab, 0.0), 0.0) * atr
                    if lab in fc_ and side * (tf - px) >= tick:
                        tp, _ = (tf, dg.__setitem__('tgt_f', dg['tgt_f'] + 1))
                    else:
                        dg['tgt_keep'] += 1
                sim.enter(k, T[k], side, px, stop, tp)
                start = k
                break
        if start is not None:
            for k in range(start, b + 1):
                if sim.pos is None:
                    break
                sim.bar(k, T[k], sim.pos.entry if k == start else O[k], H[k], L[k], C[k], first=k == start)
                if sim.pos is not None and k == b:
                    sim.market_exit(k, T[k], C[k], 'EOD')
        if fc_:
            dn = sum((z.net for z in sim.closed[n_before:])) - nets['OT']
            _t(dg, 'pd_s', dn)
            _t(dg, 'pd_ss', dn * dn)
            dg['tp_hit'] += sum((1 for z in sim.closed[n_before:] if z.reason == 'TP'))
        if x is not None and atr:
            y0 = fc_labels(bars, a, b, ex, atr, 0.0, 0.0, False, False)
            st['X'].append(x)
            st['D'].append(d)
            for lab in ('MFE', 'MAE'):
                st['Y'][lab].append(y0[lab])
    return (sim.closed, _fin(dg))
