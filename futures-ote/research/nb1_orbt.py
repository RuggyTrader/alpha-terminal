"""NB-1 + ORB-T shared-account test (pre-registered: research/prereg/NB1-ORBT-SHARED-ACCOUNT.md).

Uses the ORIGINAL recovered analysis code unchanged (recovery/2026-12-03/simulator/xmarket.py + acctsim.py). Run from
futures-ote/ once the ORB-T dump (QuantConnect DP-OT0..2, project 40263902) is saved as JSON parts:

  ~/.venvs/alpha-futures/bin/python -m research.nb1_orbt --orbt recovery/2026-12-03/results/dumps/OT.json \
      --out recovery/2026-12-03/results/nb1_orbt.json

Order is fixed: (1) reproduction gate on ORB-T alone; only if it passes, (2) the shared-account comparison and the
frozen acceptance. Historical simulation only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from .dumps import corrected, load_file, on_half_dollar_grid

SIM = Path(__file__).resolve().parent.parent / "recovery" / "2026-12-03" / "simulator"
WINDOW = (dt.date(2019, 5, 7), dt.date(2025, 8, 31))   # the QuantConnect run window (330 weeks), validated on NB-1
ORBT_REPORTED = {"wk_avg": 65.42, "pf": 1.36, "max_dd": 2946.0, "train": 44.52, "val": 94.14}  # R4-1, run 5a6a7177...
NB1_REPORTED = {"wk_avg": 54.51, "pf": 1.32, "max_dd": 1783.66, "train": 37.00, "val": 78.57}


def _sim():
    if str(SIM) not in sys.path:
        sys.path.insert(0, str(SIM))
    import acctsim as A  # noqa: E402  (original, unchanged)
    import xmarket as X  # noqa: E402
    return A, X


def gate(s, ref, tol_wk=0.02, tol_pf=0.005, tol_dd=1.0):
    diffs = []
    if abs(s["wk_avg"] - ref["wk_avg"]) > tol_wk:
        diffs.append(f"weekly {s['wk_avg']} vs {ref['wk_avg']}")
    if abs(round(s["pf"], 2) - ref["pf"]) > tol_pf:
        diffs.append(f"PF {s['pf']} vs {ref['pf']}")
    if abs(s["max_dd"] - ref["max_dd"]) > tol_dd:
        diffs.append(f"max DD {s['max_dd']} vs {ref['max_dd']}")
    for h in ("train", "val"):
        if s[h] is None or abs(s[h]["wk"] - ref[h]) > tol_wk:
            diffs.append(f"{h} {s[h] and s[h]['wk']} vs {ref[h]}")
    return {"reproduces": not diffs, "diffs": diffs}


def run(orbt_path: str) -> dict:
    A, X = _sim()
    nb = corrected(load_file(SIM.parent / "results" / "dumps" / "NB.json"))   # frozen NB-1 export, 1,193 trades
    raw = load_file(orbt_path)
    grid = on_half_dollar_grid(raw)
    ot = corrected(raw) if grid else raw
    out = {"label": "HISTORICAL SIMULATION; NB-1 + ORB-T shared account (pre-registered)", "orbt_rounding_correction_applied": grid,
           "window": [str(WINDOW[0]), str(WINDOW[1])]}
    s_nb, s_ot = X.stats(nb, *WINDOW), X.stats(ot, *WINDOW)
    out["gate_nb1"] = gate(s_nb, NB1_REPORTED, tol_dd=1.0)
    out["gate_orbt"] = gate(s_ot, ORBT_REPORTED)
    out["orbt_alone"] = {k: s_ot[k] for k in ("n", "weeks", "net", "wk_avg", "wk_med", "pf", "max_dd", "ret_dd", "train", "val", "years", "wk_ci95", "best_trade", "worst_trade")}
    if not (out["gate_nb1"]["reproduces"] and out["gate_orbt"]["reproduces"]):
        out["verdict"] = "STOPPED: reproduction gate failed; no combined result is reported (pre-registration)"
        return out
    a = max(nb[0][0], ot[0][0])
    clip = lambda t: [x for x in t if x[0] >= a]
    combos = {"NB-1 x1": ([nb], [1]), "NB-1 x2": ([nb], [2]), "ORB-T x1": ([ot], [1]), "NB-1 + ORB-T": ([nb, ot], [1, 1])}
    res = {}
    for name, (ts, ks) in combos.items():
        t = X.merge([clip(x) for x in ts], ks)
        s = X.stats(t, a, WINDOW[1])
        row = {k: s[k] for k in ("wk_avg", "wk_med", "pf", "sharpe", "max_dd", "ret_dd", "train", "val", "wk_ci95", "years")}
        W = X.weeks(t, a, WINDOW[1]); row["no_trade_weeks_pct"] = round(100 * sum(1 for v in W.values() if v == 0) / len(W), 1)
        for mode in ("v1", "v2"):
            A.INACT = mode
            row[f"miami_{mode}"] = X.acct(t, "Miami V2"); row[f"rapid_{mode}"] = X.acct(t, "Rapid EOD")
        res[name] = row
    out["period_start"] = str(a)
    out["portfolios"] = res
    dn, do = X.daily(clip(nb)), X.daily(clip(ot))
    days = sorted(set(dn) | set(do))
    out["daily_corr_nb1_orbt"] = X.corr(dn, do, days)
    out["same_day_share_of_orbt_days_pct"] = round(100 * len(set(dn) & set(do)) / len(do), 1) if do else None
    c, n1, n2 = res["NB-1 + ORB-T"], res["NB-1 x1"], res["NB-1 x2"]
    br = lambda r: (r["miami_v2"].get("eval_breach") or 0.0)
    crit = {
        "c1_more_profit": c["wk_avg"] >= n1["wk_avg"] + 20,
        "c2_ret_dd_not_worse": (c["ret_dd"] or 0) >= (n1["ret_dd"] or 0),
        "c3_beats_scaling": c["max_dd"] < n2["max_dd"] and c["wk_avg"] > n2["wk_avg"],
        "c4_both_halves": all(c[h] and c[h]["wk"] > 0 and (c[h]["t"] or 0) >= 2.0 for h in ("train", "val")),
        "c5_account_risk": br(c) <= br(n1) + 5.0,
    }
    out["criteria"] = crit
    out["verdict"] = "PORTFOLIO CANDIDATE (needs prospective paper testing)" if all(crit.values()) else "NOT ACCEPTED: " + ", ".join(k for k, v in crit.items() if not v)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.nb1_orbt")
    ap.add_argument("--orbt", required=True); ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = run(a.orbt)
    txt = json.dumps(res, indent=1, default=str)
    if a.out:
        Path(a.out).write_text(txt + "\n")
    print(json.dumps({k: res.get(k) for k in ("gate_nb1", "gate_orbt", "criteria", "verdict")}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
