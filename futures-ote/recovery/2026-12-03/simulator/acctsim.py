"""ALPHA TERMINAL — local two-stage account simulator (evaluation + simulated funded) on exported trade lists.

SIMULATED research only. Input: trade dumps from QuantConnect jobs N:DUMP / N:DUMPN (1 contract per trade):
  per trade 'days since previous exit day, net $, adverse excursion $'. Every plan replays the SAME trades from the SAME
weekly start dates. Rules: ALPHA_TERMINAL_account_plan_comparison_2026-12-02.md section 1.
"""
from __future__ import annotations

import datetime as dt
import json
import statistics as st
from typing import Dict, List, Tuple

Day = Tuple[dt.date, List[Tuple[float, float]]]   # (session day, [(net, adverse excursion $), ...])


def load(parts: List[dict]) -> List[Tuple[dt.date, float, float]]:
    """Concatenate dump parts -> [(day, net, mae)]."""
    out = []
    for p in parts:
        d = dt.date.fromisoformat(p["d0"])
        for i, row in enumerate(p["t"].split(";")):
            g, n, m = row.split(",")
            d = d + dt.timedelta(days=int(g)) if i else d
            out.append((d, float(n), float(m)))
    return out


def by_day(tr) -> List[Day]:
    D: Dict[dt.date, list] = {}
    for d, n, m in tr:
        D.setdefault(d, []).append((n, m))
    return sorted(D.items())


# ---- plan definitions ---------------------------------------------------------------------------------------------
PLANS = {
    # name: evaluation / funded rules
    "Miami V2": dict(tgt=2000.0, ev_lock=None, f_lock=None, intraday=True, dll=0.0, md=0, cons=0.0, split=0.8, firm="T"),
    "Builder": dict(tgt=1500.0, ev_lock=100.0, f_lock=0.0, intraday=False, dll=600.0, md=1, cons=0.0, split=0.8, firm="B"),
    "Rapid EOD": dict(tgt=1500.0, ev_lock=100.0, f_lock=100.0, intraday=False, dll=0.0, md=4, cons=0.3, split=0.9, firm="R"),
    # MFFU Signature 20K (help.myfundedfutures.com 18543937, read 2026-12-03): $2,000 target, $1,000 static MLL (never
    # moves), no DLL, no consistency, no min days, 20 micros; sim funded from $0, min payout $250, no buffer / waiting /
    # qualifying days, 80/20; live transition after 5 approved payouts or $5,000 requested; 7-calendar-day inactivity.
    "Signature 20K": dict(tgt=2000.0, ev_lock=None, f_lock=None, intraday=True, dll=0.0, md=0, cons=0.0, split=0.8, firm="S"),
}
FEES = {"Miami V2": 368.0, "Builder": 105.0, "Rapid EOD": 145.0, "Signature 20K": 280.0}   # list prices; see report for sources/uncertainty


def stage(D: List[Day], i: int, plan: dict, funded: bool, k: int, horizon: int, strict: bool, keep: float = 0.0,
          dll_on: bool = True):
    """Run one stage from day index i. Returns dict(status, j, pays=[(amount, day)], first_pay_j, breach_after_pay,
    inactive)."""
    if i >= len(D):
        return dict(status="open", j=i, pays=[])
    firm = plan["firm"]
    bal = hi = 0.0
    floor = -1000.0
    lock = plan["f_lock"] if funded else plan["ev_lock"]
    intraday = plan["intraday"] or strict
    dll = plan["dll"] if dll_on else 0.0
    pays: list = []
    days = 0
    best = cyc = 0.0
    qd = 0
    last = 0.0
    end = D[i][0] + dt.timedelta(days=horizon)
    prev_day = None
    j = i
    while j < len(D) and D[j][0] < end:
        day, trs = D[j]
        if INACT == "v1":
            if funded and firm == "B" and prev_day is not None and (day - prev_day).days > 7:
                return dict(status="inactive", j=j, pays=pays)             # v1 model: MFFU Builder funded only
        elif INACT == "v2" and _idle(firm, prev_day if prev_day is not None else D[i][0] - dt.timedelta(days=1), day):
            return dict(status="inactive", j=j, pays=pays)                 # audited rules: both firms, eval AND funded
        prev_day = day
        dn = 0.0
        for net, mae in trs:
            if dll and dn <= -dll:
                break                                                        # soft DLL: no more trades that session
            if intraday and bal + dn - k * mae < floor:
                return dict(status="breach", j=j, pays=pays)
            dn += k * net
        bal += dn
        days += 1
        if bal < floor:
            return dict(status="breach", j=j, pays=pays)
        if lock is not None:
            hi = max(hi, bal)
            floor = max(floor, min(hi - 1000.0, lock))
        best = max(best, dn)
        if not funded:
            if bal >= plan["tgt"] and days >= plan["md"] and (not plan["cons"] or best <= plan["cons"] * bal):
                return dict(status="pass", j=j, pays=pays)
        else:
            cyc += dn
            qd += dn > 0
            amt = 0.0
            if firm == "T" and bal - keep >= 400:
                amt = min(bal - keep, 12000.0 - sum(a for a, _ in pays))
            elif firm == "B" and days >= 2 and qd >= 2 and bal - 1100 >= 250 and bal - (1100 if not pays else last) >= 250 \
                    and best <= 0.5 * cyc:
                amt = min(1000.0, bal - 1100)
            elif firm == "R" and bal - 1100 >= 500 and (not pays or bal - last >= 250):
                amt = bal - 1100
            elif firm == "S" and bal - keep >= 250:
                amt = bal - keep
            if amt > 0:
                pays.append((amt, day))
                bal -= amt
                last, cyc, qd, best = bal, 0.0, 0, 0.0
                if (firm == "T" and sum(a for a, _ in pays) >= 12000.0 - 1e-9) or (firm == "B" and len(pays) >= 5) or \
                        (firm == "S" and (len(pays) >= 5 or sum(a for a, _ in pays) >= 5000.0)):
                    return dict(status="live", j=j, pays=pays)
        j += 1
    return dict(status="open", j=j, pays=pays)


# ---- inactivity (audit 2026-12-03) ----------------------------------------------------------------------------------
# v1 (sizing study): only MFFU Builder funded, >7 calendar days between trading days.
# v2 (official help centres, checked 2026-12-03): Tradeify: >= 1 trade per Mon-Fri week on evaluation AND funded accounts
#   ("deleted after an email warning"); MFFU one-time-payment model (from 2026-08-25): no trade for 7 consecutive calendar
#   days -> account could be closed, evaluations AND sim-funded. v2 treats a violation as a closure (conservative).
INACT = "v1"


def _idle(firm, prev_day, day):
    if firm == "T":                                   # a whole Mon-Fri week without a trade between prev_day and day
        w_prev = prev_day - dt.timedelta(days=prev_day.weekday())
        w_day = day - dt.timedelta(days=day.weekday())
        return (w_day - w_prev).days > 7
    return (day - prev_day).days > 7


def keep_alive_trades(tr, firm, cost=3.0, mae=10.0):
    """Insert 1-contract activity trades (net -cost: commission + ~1 tick; adverse excursion `mae`) wherever the rule would
    otherwise be violated: Tradeify on the Friday of a trade-less week; MFFU on the last weekday <= 7 days after the
    previous trading day. tr: [(day, net, mae)] -> new list, number inserted."""
    out, n, prev = [], 0, None
    for d, x, m in tr:
        while prev is not None and _idle(firm, prev, d):
            if firm == "T":
                ka = prev - dt.timedelta(days=prev.weekday()) + dt.timedelta(days=11)
            else:
                ka = prev + dt.timedelta(days=7)
                while ka.weekday() > 4:
                    ka -= dt.timedelta(days=1)
            out.append((ka, -cost, mae)); n += 1
            prev = ka
        out.append((d, x, m)); prev = d
    return out, n


def simulate(D_eval: List[Day], D_fund: List[Day], name: str, k=1, strict=False, keep=0.0, dll_on=True,
             eval_days=365, fund_days=180, fee=None, start_step=7):
    plan = PLANS[name]
    fee = FEES[name] if fee is None else fee
    t0, t1 = D_eval[0][0], D_eval[-1][0]
    first = t0 + dt.timedelta(days=(7 - t0.weekday()) % 7)
    starts = []
    s = first
    while s <= t1 - dt.timedelta(days=eval_days):
        starts.append(s)
        s += dt.timedelta(days=start_step)
    idx_e = lambda day: next((n for n, (d, _) in enumerate(D_eval) if d >= day), len(D_eval))
    idx_f = lambda day: next((n for n, (d, _) in enumerate(D_fund) if d > day), len(D_fund))
    ev = {"pass": 0, "breach": 0, "open": 0, "inactive": 0}
    dpass, surv, sden = [], {30: 0, 60: 0, 90: 0, 180: 0}, {30: 0, 60: 0, 90: 0, 180: 0}
    last_day = D_fund[-1][0]
    fstat = {"breach": 0, "live": 0, "open": 0, "inactive": 0}
    got_pay, paid_gross, paid_trader, dpay1, br_after_pay, npays, live_fund = 0, [], [], [], 0, [], []
    trader_per_start = []
    for s in starts:
        e = stage(D_eval, idx_e(s), plan, False, k, eval_days, strict, dll_on=dll_on)
        ev[e["status"]] += 1
        if e["status"] != "pass":
            trader_per_start.append(0.0)
            continue
        pday = D_eval[e["j"]][0]
        dpass.append((pday - s).days)
        f = stage(D_fund, idx_f(pday), plan, True, k, fund_days, strict, keep=keep, dll_on=dll_on)
        fstat[f["status"]] += 1
        end_day = D_fund[min(f["j"], len(D_fund) - 1)][0] if f["status"] in ("breach", "inactive") else None
        for h in surv:
            dead = end_day is not None and (end_day - pday).days <= h
            if dead or (pday + dt.timedelta(days=h)) <= last_day:      # observed long enough (or already dead)
                sden[h] += 1
                surv[h] += not dead
        g = sum(a for a, _ in f["pays"])
        paid_gross.append(g)
        paid_trader.append(plan["split"] * g)
        live_fund.append(0.1 * g if plan["firm"] == "T" else 0.0)
        npays.append(len(f["pays"]))
        trader_per_start.append(plan["split"] * g)
        if f["pays"]:
            got_pay += 1
            dpay1.append((f["pays"][0][1] - pday).days)
            if f["status"] in ("breach", "inactive"):
                br_after_pay += 1
    n = len(starts)
    npass = max(1, ev["pass"])
    med = lambda v: round(st.median(v), 1) if v else None
    mean = lambda v: round(sum(v) / len(v), 2) if v else 0.0
    exp_trader = mean(trader_per_start)
    return {
        "plan": name, "k": k, "strict": strict, "keep": keep, "dll": dll_on, "starts": n,
        "eval_pass": round(100 * ev["pass"] / n, 1), "eval_breach": round(100 * ev["breach"] / n, 1),
        "eval_open": round(100 * ev["open"] / n, 1), "days_to_pass_med": med(dpass),
        "surv30": round(100 * surv[30] / sden[30], 1) if sden[30] else None, "surv60": round(100 * surv[60] / sden[60], 1) if sden[60] else None,
        "surv90": round(100 * surv[90] / sden[90], 1) if sden[90] else None, "surv180": round(100 * surv[180] / sden[180], 1) if sden[180] else None,
        "funded_breach": round(100 * fstat["breach"] / npass, 1), "funded_inactive": round(100 * fstat["inactive"] / npass, 1),
        "funded_live": round(100 * fstat["live"] / npass, 1),
        "p_first_payout": round(100 * got_pay / npass, 1), "days_to_first_payout_med": med(dpay1),
        "payouts_per_pass": mean(npays), "gross_payout_per_pass": mean(paid_gross), "trader_payout_per_pass": mean(paid_trader),
        "live_fund_per_pass": mean(live_fund),
        "p_breach_after_withdrawal": round(100 * br_after_pay / max(1, got_pay), 1),
        "trader_per_attempt": exp_trader, "fee": fee, "net_per_attempt": round(exp_trader - fee, 2),
        "fees_per_funded_account": round(fee * n / npass, 2) if ev["pass"] else None,
    }


def weekly(tr) -> Tuple[float, float, int]:
    W: Dict[Tuple[int, int], float] = {}
    if not tr:
        return 0.0, 0.0, 0
    d0, d1 = tr[0][0], tr[-1][0]
    w = d0 - dt.timedelta(days=d0.weekday())
    while w <= d1:
        W[w.isocalendar()[:2]] = 0.0
        w += dt.timedelta(days=7)
    for d, n, _ in tr:
        W[d.isocalendar()[:2]] = W.get(d.isocalendar()[:2], 0.0) + n
    v = list(W.values())
    return round(sum(v) / len(v), 2), round(st.median(v), 2), len(v)


if __name__ == "__main__":
    import sys
    print(json.dumps(weekly(load(json.load(open(sys.argv[1]))))))


# ---- sizing study ---------------------------------------------------------------------------------------------------
CAP = {"Miami V2": 20, "Builder": 20, "Rapid EOD": 20}     # max micros per the three 25K rulebooks


def risk_series(tr, q=0.95, warm=50):
    """Causal per-trade risk estimate in $ per contract, from trades BEFORE each trade only: the larger of the q-quantile
    of adverse excursions and the worst realized loss so far. Returns a list aligned with tr (None until `warm` trades)."""
    import bisect
    maes, worst, out = [], 0.0, []
    for d, n, m in tr:
        if len(maes) >= warm:
            out.append(max(maes[min(len(maes) - 1, int(q * len(maes)))], -worst))
        else:
            out.append(None)
        bisect.insort(maes, m)
        worst = min(worst, n)
    return out


def risk_all(tr, warm=50, win=250, vwin=20):
    """Causal risk estimates ($ per contract) for each trade, from earlier trades only:
    W    all-time worst of (largest adverse excursion, largest realized loss)
    Q95  rolling 95th percentile of adverse excursions over the last `win` trades (floored by nothing)
    Q99  rolling 99th percentile, same window
    VOL  volatility-adjusted: 95th pct of (excursion / recent-volatility) x current recent volatility, where recent
         volatility = mean adverse excursion of the previous `vwin` trades"""
    out, maes, worst, ratios = [], [], 0.0, []
    for i, (d, n, m) in enumerate(tr):
        if i >= warm:
            w = sorted(maes[-win:])
            v = sum(maes[-vwin:]) / vwin
            rr = sorted(ratios)
            out.append({"W": max(max(maes), -worst), "Q95": w[int(0.95 * (len(w) - 1))], "Q99": w[int(0.99 * (len(w) - 1))],
                        "VOL": rr[int(0.95 * (len(rr) - 1))] * v if rr else None})
        else:
            out.append(None)
        if i >= vwin:
            v0 = sum(maes[-vwin:]) / vwin
            if v0 > 0:
                ratios.append(m / v0)
        maes.append(m)
        worst = min(worst, n)
    return out


def stage_sized(D, i, plan, funded, horizon, strict, policy, keep=0.0, dll_on=True):
    """As stage(), but contracts per trade come from `policy(bal, floor, risk)`; D rows carry (net, mae, risk)."""
    if i >= len(D):
        return dict(status="open", j=i, pays=[], ks=[], dd=0.0, pnl=0.0, days=0)
    firm = plan["firm"]
    bal = hi = peak_eq = 0.0
    floor = -1000.0
    lock = plan["f_lock"] if funded else plan["ev_lock"]
    intraday = plan["intraday"] or strict
    dll = plan["dll"] if dll_on else 0.0
    pays, ks = [], []
    skip = [0]
    days, best, cyc, qd, last, ddmax = 0, 0.0, 0.0, 0, 0.0, 0.0
    end = D[i][0] + dt.timedelta(days=horizon)
    prev_day, j = None, i
    res = lambda s: dict(status=s, j=j, pays=pays, ks=ks, dd=ddmax, skip=skip[0], pnl=bal + sum(a for a, _ in pays),
                         days=(D[min(j, len(D) - 1)][0] - D[i][0]).days + 1)
    while j < len(D) and D[j][0] < end:
        day, trs = D[j]
        if INACT == "v1":
            if funded and firm == "B" and prev_day is not None and (day - prev_day).days > 7:
                return res("inactive")
        elif INACT == "v2" and _idle(firm, prev_day if prev_day is not None else D[i][0] - dt.timedelta(days=1), day):
            return res("inactive")
        prev_day = day
        dn = 0.0
        for net, mae, risk in trs:
            if dll and dn <= -dll:
                break
            k = policy(bal + dn, floor, risk)
            if k <= 0:
                skip[0] += 1
                continue
            ks.append(k)
            ddmax = max(ddmax, peak_eq - (bal + dn - k * mae))
            if intraday and bal + dn - k * mae < floor:
                return res("breach")
            dn += k * net
            peak_eq = max(peak_eq, bal + dn)
        bal += dn
        days += 1
        if bal < floor:
            return res("breach")
        if lock is not None:
            hi = max(hi, bal)
            floor = max(floor, min(hi - 1000.0, lock))
        best = max(best, dn)
        if not funded:
            if bal >= plan["tgt"] and days >= plan["md"] and (not plan["cons"] or best <= plan["cons"] * bal):
                return res("pass")
        else:
            cyc += dn
            qd += dn > 0
            amt = 0.0
            if firm == "T" and bal - keep >= 400:
                amt = min(bal - keep, 12000.0 - sum(a for a, _ in pays))
            elif firm == "B" and days >= 2 and qd >= 2 and bal - 1100 >= 250 and bal - (1100 if not pays else last) >= 250 \
                    and best <= 0.5 * cyc:
                amt = min(1000.0, bal - 1100)
            elif firm == "R" and bal - 1100 >= 500 and (not pays or bal - last >= 250):
                amt = bal - 1100
            elif firm == "S" and bal - keep >= 250:
                amt = bal - keep
            if amt > 0:
                pays.append((amt, day))
                bal -= amt
                last, cyc, qd, best = bal, 0.0, 0, 0.0
                if (firm == "T" and sum(a for a, _ in pays) >= 12000.0 - 1e-9) or (firm == "B" and len(pays) >= 5) or \
                        (firm == "S" and (len(pays) >= 5 or sum(a for a, _ in pays) >= 5000.0)):
                    return res("live")
        j += 1
    return res("open")


def fixed(k):
    return lambda bal, floor, risk: k


def dynamic(f, cap=20, kmin=0, method="Q95"):
    """Contracts = floor(f x (balance - floor) / risk), risk = causal historical 95th-pct adverse excursion or worst loss;
    0 contracts (skip) when even one contract exceeds the budget; capped at the plan maximum."""
    def pol(bal, floor, risk):
        r = risk.get(method) if isinstance(risk, dict) else risk
        if r is None or r <= 0:
            return 1
        return max(kmin, min(cap, int(f * (bal - floor) // r)))
    return pol


def sized_study(tr, tr_f, name, policy, strict=False, keep=0.0, dll_on=True, eval_days=365, fund_days=180, step=7):
    """Same weekly start dates for every policy. tr / tr_f: [(day, net, mae)] for evaluation / funded stage."""
    plan = PLANS[name]
    rs = risk_all(tr)
    rs_f = risk_all(tr_f)
    def days_of(t, r):
        D = {}
        for (d, n, m), x in zip(t, r):
            D.setdefault(d, []).append((n, m, x))
        return sorted(D.items())
    De, Df = days_of(tr, rs), days_of(tr_f, rs_f)
    t0, t1 = De[0][0], De[-1][0]
    s = t0 + dt.timedelta(days=(7 - t0.weekday()) % 7 + 70)        # leave ~50 trades of history for the risk estimate
    starts = []
    while s <= t1 - dt.timedelta(days=eval_days):
        starts.append(s)
        s += dt.timedelta(days=step)
    ie = lambda day: next((n for n, (d, _) in enumerate(De) if d >= day), len(De))
    jf = lambda day: next((n for n, (d, _) in enumerate(Df) if d > day), len(Df))
    ev = {"pass": 0, "breach": 0, "open": 0, "inactive": 0}
    outcomes, skips, tried = [], 0, 0
    dpass, wk, ks, dd, payg, surv, sden, paid1 = [], [], [], [], [], {30: 0, 90: 0, 180: 0}, {30: 0, 90: 0, 180: 0}, 0
    fdays, fpaid, dfirst = 0, 0.0, []
    fu_full, fu_pay, fu_stat = [], [], {}
    last_day = Df[-1][0]
    for s in starts:
        e = stage_sized(De, ie(s), plan, False, eval_days, strict, policy, dll_on=dll_on)
        ev[e["status"]] += 1
        outcomes.append(e["status"])
        skips += e["skip"]
        tried += e["skip"] + len(e["ks"])
        ks += e["ks"]
        dd.append(e["dd"])
        wk.append((e["pnl"], max(1.0, e["days"] / 7.0)))
        if e["status"] != "pass":
            payg.append(0.0)
            continue
        pday = De[e["j"]][0]
        dpass.append((pday - s).days)
        f = stage_sized(Df, jf(pday), plan, True, fund_days, strict, policy, keep=keep, dll_on=dll_on)
        g = sum(a for a, _ in f["pays"])
        fu_full.append((pday + dt.timedelta(days=fund_days)) <= last_day or f["status"] in ("breach", "inactive", "live"))
        fu_pay.append(bool(f["pays"]))
        fu_stat[f["status"]] = fu_stat.get(f["status"], 0) + 1
        payg.append(plan["split"] * g)
        paid1 += bool(f["pays"])
        fdays += f["days"]
        fpaid += plan["split"] * g
        if f["pays"]:
            dfirst.append((f["pays"][0][1] - s).days)
        end_day = Df[min(f["j"], len(Df) - 1)][0] if f["status"] in ("breach", "inactive") else None
        for h in surv:
            dead = end_day is not None and (end_day - pday).days <= h
            if dead or pday + dt.timedelta(days=h) <= last_day:
                sden[h] += 1
                surv[h] += not dead
    n = len(starts)
    npass = max(1, ev["pass"])
    med = lambda v: round(st.median(v), 1) if v else None
    lo, hi_ = block_ci([o == "breach" for o in outcomes])
    return {"plan": name, "starts": n, "pass": round(100 * ev["pass"] / n, 1), "breach": round(100 * ev["breach"] / n, 1),
            "breach_ci95": [lo, hi_], "skip_pct": round(100 * skips / max(1, tried), 1),
            "open": round(100 * ev["open"] / n, 1), "days_to_pass": med(dpass),
            "wk_avg_in_eval": round(sum(p for p, _ in wk) / sum(w for _, w in wk), 2),
            "wk_med_in_eval": med([p / w for p, w in wk]),
            "k_avg": round(sum(ks) / len(ks), 2) if ks else 0, "k_max": max(ks) if ks else 0,
            "eval_dd_med": med(dd), "eval_dd_max": round(max(dd), 2) if dd else None,
            "surv30": round(100 * surv[30] / sden[30], 1) if sden[30] else None,
            "surv90": round(100 * surv[90] / sden[90], 1) if sden[90] else None,
            "surv180": round(100 * surv[180] / sden[180], 1) if sden[180] else None,
            "p_first_payout": round(100 * paid1 / npass, 1),
            "p_first_payout_complete_followup": round(100 * sum(p for p, f in zip(fu_pay, fu_full) if f) / max(1, sum(fu_full)), 1),
            "passes_complete_followup": sum(fu_full), "funded_status": fu_stat,
            "trader_payout_per_attempt": round(sum(payg) / n, 2), "trader_payout_per_pass": round(sum(payg) / npass, 2),
            "net_per_attempt_after_fee": round(sum(payg) / n - FEES[name], 2),
            "payout_per_funded_month": round(fpaid / max(1.0, fdays / 30.44), 2) if fdays else 0.0,
            "days_start_to_first_payout": med(dfirst)}


def block_ci(x, block=26, reps=2000, seed=7):
    """95 % moving-block bootstrap interval (in %) for the mean of a 0/1 series of overlapping weekly starts (block = 26
    starts = half a year, because neighbouring starts share most of their trades)."""
    import random
    n = len(x)
    if n == 0:
        return None, None
    rnd = random.Random(seed)
    b = min(block, n)
    nb = -(-n // b)
    ms = []
    for _ in range(reps):
        v = []
        for _ in range(nb):
            i = rnd.randrange(0, n - b + 1)
            v += x[i:i + b]
        ms.append(sum(v[:n]) / n)
    ms.sort()
    return round(100 * ms[int(0.025 * reps)], 1), round(100 * ms[int(0.975 * reps)], 1)
