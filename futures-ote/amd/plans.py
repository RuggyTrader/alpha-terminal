"""ALPHA TERMINAL — two-stage prop-account simulator (evaluation + simulated funded). SIMULATED research only.

Rules read from the official help centers on 2026-12-02 (see ALPHA_TERMINAL_account_plan_comparison_2026-12-02.md):
  M   Tradeify Miami V2 25K: target +$2,000, STATIC floor $1,000 below the start (never moves, also after payouts),
      checked intraday; no minimum days, no consistency; funded: same static floor, payout request once profit
      >= $400 gross, split 80% trader / 10% live fund / 10% Tradeify, total requests capped at $12,000 (then live).
  B   MFFU Builder 25K: target +$1,500, EOD-trailing $1,000 MLL (locks at +$100 in evaluation), soft DLL $600;
      funded starts at $0 with the MLL at -$1,000 trailing to breakeven; payouts need the $1,100 buffer, +$250 net
      (first: above the buffer; later: since the last payout), 2 profitable days in the cycle, best day <= 50 % of the
      cycle profit, 48 h after the first funded trade; $250 min, $1,000 max per payout, 80/20; 5th payout -> live.
  R   MFFU Rapid EOD 25K: target +$1,500, EOD-trailing $1,000 MLL, 30 % consistency, 4 minimum days, no DLL;
      funded starts at $0, EOD trailing locking at +$100, $1,100 buffer, $500 minimum request, +$250 net between
      payouts, daily, no cap, 90/10.
  Suffix s = MFFU breach also checked intraday from each trade's adverse excursion (conservative);
         e = MFFU breach checked on end-of-day balance only (the help center: open losses count at the EOD check).
Every start date uses the same trades (same signals, same order); size = k contracts on every trade.
"""
from __future__ import annotations

PLANS = {"M": dict(tgt=2000.0, st=1, lk=None, dll=0.0, md=0, cons=0.0),
         "B": dict(tgt=1500.0, st=0, lk=100.0, dll=600.0, md=1, cons=0.0),
         "R": dict(tgt=1500.0, st=0, lk=100.0, dll=0.0, md=4, cons=0.3)}


def _run(D, i, p, ix, k, funded, horizon):
    """One stage from day index i. D = [(day, [(net, mae), ...]), ...]. Returns (status, end index, payouts)."""
    import pandas as pd
    kind = p
    p = PLANS[p]
    bal = hi = 0.0
    floor = -1000.0
    lock = (0.0 if kind == "B" else p["lk"]) if funded else p["lk"]
    pays, days, best, cyc, qd, last = [], 0, 0.0, 0.0, 0, 0.0
    end = D[i][0] + pd.Timedelta(days=horizon) if i < len(D) else None
    j = i
    while j < len(D) and D[j][0] < end:
        day, trs = D[j]
        dn = 0.0
        for net, mae in trs:
            if p["dll"] and dn <= -p["dll"]:
                break
            if (p["st"] or ix) and bal + dn - k * mae < floor:
                return "breach", j, pays
            dn += k * net
        bal += dn
        days += 1
        if bal < floor:
            return "breach", j, pays
        if lock is not None:
            hi = max(hi, bal)
            floor = max(floor, min(hi - 1000.0, lock))
        if not funded:
            best = max(best, dn)
            if bal >= p["tgt"] and days >= p["md"] and (not p["cons"] or best <= p["cons"] * bal):
                return "pass", j, pays
        else:
            cyc += dn
            qd += dn > 0
            best = max(best, dn)
            amt = 0.0
            if kind == "M" and bal >= 400:
                amt = min(bal, 12000.0 - sum(a for a, _ in pays))
            elif kind == "B" and days >= 2 and qd >= 2 and bal - 1100 >= 250 and bal - (1100 if not pays else last) >= 250 \
                    and best <= 0.5 * cyc:
                amt = min(1000.0, bal - 1100)
            elif kind == "R" and bal - 1100 >= 500 and (not pays or bal - last >= 250):
                amt = bal - 1100
            if amt > 0:
                pays.append((amt, j))
                bal -= amt
                last, cyc, qd, best = bal, 0.0, 0, 0.0
                if (kind == "M" and sum(a for a, _ in pays) >= 12000.0) or (kind == "B" and len(pays) >= 5):
                    return "live", j, pays
        j += 1
    return "open", j, pays


def plan_sim(trades, times, plan, k=1, eval_days=365, funded_days=180):
    import pandas as pd
    if not trades:
        return None
    D = {}
    for x in sorted(trades, key=lambda x: str(x.exit_time)):
        day = (pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).normalize()
        D.setdefault(day, []).append((x.net, abs(x.mae_points) * 2.0 * abs(x.qty)))
    D = sorted(D.items())
    t0, t1 = pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None)
    starts = pd.date_range(t0.normalize() + pd.Timedelta(days=(7 - t0.weekday()) % 7), t1 - pd.Timedelta(days=eval_days), freq="7D")
    share = {"M": 0.8, "B": 0.8, "R": 0.9}[plan[0]]
    ix = plan.endswith("s")
    ev, fu, dpass, dpay, paid, npay = {"pass": 0, "breach": 0, "open": 0}, {"breach": 0, "live": 0, "open": 0}, [], [], [], []
    i = 0
    for st in starts:
        while i < len(D) and D[i][0] < st:
            i += 1
        s, j, _ = _run(D, i, plan[0], ix, k, False, eval_days)
        ev[s] += 1
        if s != "pass":
            paid.append(0.0)
            continue
        dpass.append((D[j][0] - st).days)
        f, j2, pays = _run(D, j + 1, plan[0], ix, k, True, funded_days)
        fu[f] += 1
        paid.append(share * sum(a for a, _ in pays))
        npay.append(len(pays))
        if pays:
            dpay.append((D[pays[0][1]][0] - D[j][0]).days)
    n = max(1, len(starts))
    npass = max(1, ev["pass"])
    med = lambda v: float(pd.Series(v).median()) if v else None
    return {"ev": [round(100 * ev[x] / n, 1) for x in ("pass", "breach", "open")], "d_pass": med(dpass),
            "fu": [round(100 * fu[x] / npass, 1) for x in ("breach", "live", "open")], "d_pay1": med(dpay),
            "paid_1": round(100 * sum(1 for v in npay if v) / npass, 1), "n_pay": round(sum(npay) / npass, 2),
            "usd_per_start": round(sum(paid) / n, 2), "usd_per_pass": round(sum(paid) / npass, 2), "starts": len(starts)}
