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
