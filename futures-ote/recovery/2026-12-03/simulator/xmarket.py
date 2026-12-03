"""ALPHA TERMINAL — cross-market NB-1 (frozen rule, unchanged parameters) analysis from QC trade dumps. SIMULATED only.

Inputs: results/dumps/NB.json (MNQ) and results/dumps/XM_<ROOT>.json (3 parts each, N:DUMP_i_3:X:NOISE@B with root=<ROOT>).
Per root: weekly avg/median (incl. no-trade weeks), PF, win rate, expectancy, annualised Sharpe (weekly), max DD,
per-year net, train (<2023) / validation (>=2023) weekly averages and t, daily-P&L correlation with MNQ and same-day
overlap. Portfolio: chronological shared-account simulation (acctsim, Miami V2 / Rapid EOD rules) where all trades of
one day are merged into one pseudo-trade with net = sum and adverse excursion = SUM of adverse excursions (assumes all
positions hit their worst point at the same moment: conservative for intraday trailing/static floors).
"""
import datetime as dt
import json
import math
import os
import statistics as st
import sys

from acctsim import load, by_day, simulate, block_ci

ROOTS = ["MNQ", "MES", "M2K", "MYM", "MGC", "MCL"]
CUT = dt.date(2023, 1, 1)


def trades(root):
    p = "results/dumps/NB.json" if root == "MNQ" else f"results/dumps/XM_{root}.json"
    if not os.path.exists(p):
        return None
    P = json.load(open(p))
    t = load(P if isinstance(P, list) else P["parts"])
    if root == "MNQ":
        t = [(d, n + 0.02, m) for d, n, m in t]   # verified rounding correction (sizing study)
    return t


def mon(d):
    return d - dt.timedelta(days=d.weekday())


def weeks(t, d0, d1):
    W = {}
    w = mon(d0)
    while w <= mon(d1):
        W[w] = 0.0
        w += dt.timedelta(days=7)
    for d, n, _ in t:
        if mon(d) in W:
            W[mon(d)] += n
    return W


def stats(t, d0, d1):
    W = weeks(t, d0, d1)
    wk = list(W.values())
    win = [n for _, n, _ in t if n > 0]
    los = [n for _, n, _ in t if n <= 0]
    eq = pk = dd = 0.0
    for _, n, _ in t:
        eq += n; pk = max(pk, eq); dd = max(dd, pk - eq)
    yrs = {}
    for d, n, _ in t:
        yrs[d.year] = round(yrs.get(d.year, 0.0) + n, 2)
    def half(f):
        v = [x for w, x in W.items() if f(w)]
        if len(v) < 2:
            return None
        m, s = st.mean(v), st.pstdev(v)
        return {"wk": round(m, 2), "t": round(m / (s / math.sqrt(len(v))), 2) if s else None, "weeks": len(v)}
    mu, sd = st.mean(wk), st.pstdev(wk)
    return {"n": len(t), "weeks": len(wk), "tpw": round(len(t) / len(wk), 2), "net": round(sum(n for _, n, _ in t), 2),
            "wk_avg": round(mu, 2), "wk_med": round(st.median(wk), 2), "pf": round(sum(win) / -sum(los), 3) if los else None,
            "win": round(100 * len(win) / len(t), 1), "exp": round(sum(n for _, n, _ in t) / len(t), 2),
            "avg_win": round(st.mean(win), 2), "avg_loss": round(st.mean(los), 2), "sharpe": round(mu / sd * math.sqrt(52), 2),
            "max_dd": round(dd, 2), "ret_dd": round(52 * mu / dd, 2) if dd else None, "worst_trade": round(min(n for _, n, _ in t), 2),
            "best_trade": round(max(n for _, n, _ in t), 2), "years": yrs,
            "train": half(lambda w: w < CUT), "val": half(lambda w: w >= CUT), "wk_ci95": wk_ci(wk)}


def wk_ci(wk, block=8, reps=2000, seed=7):
    """95% moving-block bootstrap interval ($) for the average weekly net (8-week blocks)."""
    import random
    rnd = random.Random(seed); n = len(wk); ms = []
    for _ in range(reps):
        v = []
        while len(v) < n:
            i = rnd.randrange(0, n - block + 1); v += wk[i:i + block]
        ms.append(sum(v[:n]) / n)
    ms.sort()
    return [round(ms[int(0.025 * reps)], 2), round(ms[int(0.975 * reps)], 2)]


def daily(t):
    D = {}
    for d, n, _ in t:
        D[d] = D.get(d, 0.0) + n
    return D


def corr(a, b, days):
    x = [a.get(d, 0.0) for d in days]
    y = [b.get(d, 0.0) for d in days]
    mx, my = st.mean(x), st.mean(y)
    sx, sy = st.pstdev(x), st.pstdev(y)
    return round(sum((p - mx) * (q - my) for p, q in zip(x, y)) / len(x) / (sx * sy), 3) if sx and sy else None


def merge(ts, ks):
    """Merge several roots into one chronological list of daily pseudo-trades (net sum, adverse excursion sum)."""
    D = {}
    for t, k in zip(ts, ks):
        for d, n, m in t:
            a = D.setdefault(d, [0.0, 0.0])
            a[0] += k * n; a[1] += k * m
    return [(d, v[0], v[1]) for d, v in sorted(D.items())]


def acct(t, name="Miami V2"):
    D = by_day(t)
    r = simulate(D, D, name, k=1)
    keep = ("eval_pass", "eval_breach", "eval_open", "days_to_pass_med", "surv90", "surv180", "p_first_payout",
            "funded_breach")
    out = {k: r.get(k) for k in keep}
    for k in r:
        if "trader" in k or "net" in k or "payout" in k:
            out[k] = r[k]
    return out


def main():
    T = {r: trades(r) for r in ROOTS}
    have = [r for r in ROOTS if T[r]]
    d0 = min(T[r][0][0] for r in have); d1 = max(T[r][-1][0] for r in have)
    out = {"roots": {}, "note": __doc__}
    dm = daily(T["MNQ"])
    for r in have:
        t = T[r]
        s = stats(t, t[0][0], d1)
        dr = daily(t)
        days = sorted(set(dm) | set(dr))
        days = [d for d in days if d >= t[0][0]]
        s["corr_daily_mnq"] = corr(dm, dr, days)
        s["same_day_share_with_mnq_pct"] = round(100 * len(set(dr) & set(dm)) / len(dr), 1)
        s["first_day"] = str(t[0][0])
        out["roots"][r] = s
    # portfolios: MNQ x k vs MNQ + others (1 micro each), common period from the latest first day
    good = [r for r in have if r != "MNQ" and out["roots"][r]["wk_avg"] > 0 and (out["roots"][r]["train"] or {}).get("wk", 0) > 0
            and (out["roots"][r]["val"] or {}).get("wk", 0) > 0]
    out["eligible_for_portfolio"] = good
    P = {}
    def clip(t, a):
        return [x for x in t if x[0] >= a]
    a = max([T[r][0][0] for r in ["MNQ"] + good]) if good else T["MNQ"][0][0]
    combos = {"MNQ x1": (["MNQ"], [1]), "MNQ x2": (["MNQ"], [2])}
    if good:
        combos["MNQ + " + "+".join(good)] = (["MNQ"] + good, [1] * (1 + len(good)))
        for g in good:
            combos[f"MNQ + {g}"] = (["MNQ", g], [1, 1])
    for name, (rs, ks) in combos.items():
        t = merge([clip(T[r], a) for r in rs], ks)
        s = stats(t, a, d1)
        P[name] = {"period_start": str(a), **{k: s[k] for k in ("wk_avg", "wk_med", "pf", "sharpe", "max_dd", "ret_dd", "train", "val")},
                   "miami": acct(t, "Miami V2"), "rapid": acct(t, "Rapid EOD")}
    out["portfolios"] = P
    json.dump(out, open("results/xmarket.json", "w"), indent=1, default=str)
    for r, s in out["roots"].items():
        print(r, s["first_day"], s["n"], s["wk_avg"], s["wk_med"], s["pf"], s["sharpe"], s["max_dd"], s["train"], s["val"],
              s.get("corr_daily_mnq"), s.get("same_day_share_with_mnq_pct"))
    for k, v in P.items():
        print(k, v["wk_avg"], v["pf"], v["sharpe"], v["max_dd"], v["ret_dd"], v["miami"]["eval_pass"], v["miami"]["eval_breach"])


if __name__ == "__main__":
    main()
