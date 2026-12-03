"""VS-1 volatility-scaled sizing (pre-registered: research/prereg/VS-1-VOLATILITY-SIZING.md). Standard library only.

Rows are (exit day, net per contract, adverse excursion per contract) from the verified dumps. Contracts for trade i
use only trades whose exit day is strictly before trade i's day (last LOOK of them).
  python3 -m research.volsize --out results/vs1/vs1.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import statistics as st
import sys
from pathlib import Path

from .dumps import corrected, load_file

LOOK, KMAX = 20, 3
SPLIT = dt.date(2023, 1, 1)
REC = Path(__file__).resolve().parent.parent / "recovery" / "2026-12-03" / "results" / "dumps"


def risks(rows, rule):
    """Per-trade causal risk estimate (None until LOOK earlier-day trades exist)."""
    out, hist, j = [], [], 0
    for i, (d, n, m) in enumerate(rows):
        while j < i and rows[j][0] < d:
            hist.append(rows[j]); j += 1
        h = hist[-LOOK:]
        if len(h) < LOOK:
            out.append(None)
        elif rule == "SD":
            out.append(st.pstdev([x[1] for x in h]) or None)
        else:
            out.append(st.mean([x[2] for x in h]) or None)
    return out


def contracts(rs, R):
    return [1 if r is None else max(0, min(KMAX, int(math.floor(R / r + 0.5)))) for r in rs]


def calibrate(rows, rs):
    """R such that the mean contract count over TRAIN trades is 1.00 (bisection on a monotone function)."""
    idx = [i for i, x in enumerate(rows) if x[0] < SPLIT]
    f = lambda R: st.mean(contracts([rs[i] for i in idx], R))
    lo, hi = 0.0, 1e6
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) < 1.0: lo = mid
        else: hi = mid
    return hi


def weekly(rows, d0, d1):
    mon = lambda d: d - dt.timedelta(days=d.weekday())
    W, w = {}, mon(d0)
    while w <= mon(d1):
        W[w] = 0.0; w += dt.timedelta(days=7)
    for d, n, _ in rows:
        if mon(d) in W:
            W[mon(d)] += n
    return list(W.values())


def stats(rows, d0, d1):
    w = weekly(rows, d0, d1)
    eq = pk = dd = 0.0
    for _, n, _ in rows:
        eq += n; pk = max(pk, eq); dd = max(dd, pk - eq)
    mu, sd = st.mean(w), st.pstdev(w)
    t = mu / (sd / math.sqrt(len(w))) if sd else None
    return {"weeks": len(w), "trades": sum(1 for r in rows if r[1] != 0 or r[2] != 0), "wk_avg": round(mu, 2), "wk_t": round(t, 2) if t else None,
            "max_dd": round(dd, 2), "ret_dd": round(52 * mu / dd, 3) if dd else None, "net": round(sum(n for _, n, _ in rows), 2)}


def scaled(rows, k):
    return [(d, n * c, m * c) for (d, n, m), c in zip(rows, k) if c > 0]


def run():
    D0, D1 = dt.date(2019, 5, 7), dt.date(2025, 8, 31)
    out = {"label": "HISTORICAL SIMULATION; VS-1 pre-registered volatility-scaled sizing", "look": LOOK, "kmax": KMAX, "results": {}}
    for name, f in (("NB-1", "NB.json"), ("ORB-T", "OT.json")):
        rows = sorted(corrected(load_file(REC / f)), key=lambda x: x[0])
        tr = lambda rr: [x for x in rr if x[0] < SPLIT]
        va = lambda rr: [x for x in rr if x[0] >= SPLIT]
        base = {"train": stats(tr(rows), D0, SPLIT - dt.timedelta(days=1)), "val": stats(va(rows), SPLIT, D1), "full": stats(rows, D0, D1)}
        res = {"baseline_1_contract": base}
        for rule in ("SD", "MAE"):
            rs = risks(rows, rule)
            R = calibrate(rows, rs)
            k = contracts(rs, R)
            sr = scaled(rows, k)
            kv = [c for (d, _, _), c in zip(rows, k) if d >= SPLIT]
            kt = [c for (d, _, _), c in zip(rows, k) if d < SPLIT]
            v = stats(va(sr), SPLIT, D1)
            b = base["val"]
            crit = {"c1_ret_dd_x1.2": v["ret_dd"] is not None and b["ret_dd"] is not None and v["ret_dd"] >= 1.2 * b["ret_dd"],
                    "c2_t_not_lower": (v["wk_t"] or 0) >= (b["wk_t"] or 0) - 0.2,
                    "c3_mean_contracts_0.7_1.5": 0.7 <= st.mean(kv) <= 1.5,
                    "c4_dd_le_1.1x": v["max_dd"] <= 1.1 * b["max_dd"]}
            res[f"VS-{rule}"] = {"R": round(R, 4), "mean_contracts_train": round(st.mean(kt), 3), "mean_contracts_val": round(st.mean(kv), 3),
                                 "contract_hist_val": {c: kv.count(c) for c in range(KMAX + 1)},
                                 "train": stats(tr(sr), D0, SPLIT - dt.timedelta(days=1)), "val": v, "full": stats(sr, D0, D1),
                                 "criteria": crit, "pass": all(crit.values()), "_rows": sr}
        out["results"][name] = res
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.volsize"); ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = run()
    clean = json.loads(json.dumps(res, default=str))
    for s in clean["results"].values():
        for k in list(s):
            s[k].pop("_rows", None)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(json.dumps(clean, indent=1) + "\n")
    print(json.dumps({n: {k: (v.get("pass"), v.get("val")) for k, v in s.items()} for n, s in clean["results"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
