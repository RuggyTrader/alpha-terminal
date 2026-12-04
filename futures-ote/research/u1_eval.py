"""U-1 verdict from the verified QuantConnect summaries (pre-registered: research/prereg/U-1-UNIFIED-ENGINE.md @ 618829b).
Standard library only.

  python3 -m research.u1_eval results/u1/runs_B.json [--stress results/u1/runs_S.json] > results/u1/verdict.json

Validation drawdowns of the single modules (needed for F) come from the verified exports NB.json / OT.json, which the
parity gate ties to the cloud runs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

from .dumps import corrected, load_file

DUMPS = Path(__file__).resolve().parent.parent / "recovery" / "2026-12-03" / "results" / "dumps"
NB1 = {"wk_avg": 54.51, "n": 1193}
ORBT = {"wk_avg": 65.42, "n": 761}
TRIALS = 161
SPLIT = dt.date(2023, 1, 1)


def val_dd(path):
    """Max closed-trade drawdown of trades exiting on/after the split, from a verified dump."""
    t = corrected(load_file(path))
    peak = cum = dd = 0.0
    for day, net, _ in t:
        if day >= SPLIT:
            cum += net; peak = max(peak, cum); dd = max(dd, peak - cum)
    return round(dd, 2)


def row(r):
    rd = 52 * r["wk_avg"] / r["ddr"] if r.get("ddr") else None
    t = r.get("wk_t") or 0.0
    p = math.erfc(abs(t) / math.sqrt(2))
    return {"n": r["n"], "wk_avg": r["wk_avg"], "wk_med": r["wk_med"], "wk_t": r["wk_t"], "pf": r["pf"], "max_dd": r["ddr"],
            "ret_dd": round(rd, 3) if rd is not None else None, "tpw": r.get("tpw"), "avg": r.get("avg"), "gross": r.get("gross"),
            "comm": r.get("comm"), "train": r["split"]["train"], "val": r["split"]["val"], "years": r.get("years"),
            "p_bonferroni": round(min(1.0, p * TRIALS), 4), "ev": r.get("ev"), "diag": r.get("diag")}


def vf1(dg):
    """VF-1 HAR information test from the summable diagnostics (log RTH realised variance, out of sample)."""
    out = {}
    for h in ("tr", "va"):
        g = lambda k: dg.get(f"vf_{h}_{k}")
        n = g("n")
        if not n:
            continue
        cov = g("sfy") / n - g("sf") / n * g("sy") / n
        vf, vy = g("sff") / n - (g("sf") / n) ** 2, g("syy") / n - (g("sy") / n) ** 2
        out[h] = {"days": int(n), "mse_har": round(g("e_har") / n, 4), "mse_naive": round(g("e_naive") / n, 4), "mse_m22": round(g("e_m22") / n, 4),
                  "r2_vs_m22": round(1 - g("e_har") / g("e_m22"), 3), "corr": round(cov / math.sqrt(vf * vy), 3),
                  "beats_both": g("e_har") < min(g("e_naive"), g("e_m22"))}
    out["gate_pass"] = bool(out.get("va", {}).get("beats_both"))
    m = {0: "-", 1: "NB-1", 2: "ORB-T"}
    out["f_map_low_mid_high"] = [m[int(dg.get(f"f_map{t}", 0))] for t in range(3)]
    out["per_trade_by_tercile"] = {f"{h}{t}_{mod}": round(dg[f"{pre}{t}_{mod}_s"] / dg[f"{pre}{t}_{mod}_n"], 2) if dg.get(f"{pre}{t}_{mod}_n") else None
                                   for h, pre in (("train", "tr"), ("val", "t")) for t in range(3) for mod in ("NB", "OT")}
    out["trades_by_tercile"] = {f"{h}{t}_{mod}": dg.get(f"{pre}{t}_{mod}_n") for h, pre in (("train", "tr"), ("val", "t")) for t in range(3) for mod in ("NB", "OT")}
    return out


def verdict(runs, stress=None):
    R = {k.split(":")[2].split("@")[0]: row(v) for k, v in runs.items()}
    out = {"label": "HISTORICAL SIMULATION; U-1 unified engine, 1 MNQ maximum, cost B", "rows": R}
    g = {"NB": abs(R["NB"]["wk_avg"] - NB1["wk_avg"]) <= 0.01 and R["NB"]["n"] == NB1["n"],
         "OT": abs(R["OT"]["wk_avg"] - ORBT["wk_avg"]) <= 0.01 and R["OT"]["n"] == ORBT["n"]}
    out["parity_gate"] = g
    if not all(g.values()):
        out["verdict"] = "STOPPED: parity gate failed; no policy result is valid (pre-registration)"
        return out
    best = max(R["NB"]["ret_dd"], R["OT"]["ret_dd"])
    vdd = {"NB": val_dd(DUMPS / "NB.json"), "OT": val_dd(DUMPS / "OT.json")}
    vrd = {m: round(52 * R[m]["val"]["wk_avg"] / vdd[m], 3) for m in ("NB", "OT")}
    out["reference"] = {"best_single_ret_dd": best, "val_dd": vdd, "val_ret_dd": vrd}
    res = {}
    for p, r in R.items():
        if p in ("NB", "OT"):
            continue
        s = (stress or {}).get(f"X:U:{p}@S")
        if p == "F":
            v_rd = 52 * r["val"]["wk_avg"] / r["max_dd"] if r["max_dd"] else None
            c = {"c1_val_pos": r["val"]["wk_avg"] > 0, "c2_val_ret_dd": (v_rd or 0) > max(vrd.values()),
                 "c3_val_t_ge_2": (r["val"]["wk_t"] or 0) >= 2.0}
            r["val_ret_dd"] = round(v_rd, 3) if v_rd is not None else None
        else:
            c = {"c1_both_halves_pos": r["train"]["wk_avg"] > 0 and r["val"]["wk_avg"] > 0, "c2_ret_dd_gt_best": (r["ret_dd"] or 0) > best,
                 "c3_t_ge_3": (r["wk_t"] or 0) >= 3.0}
        if all(c.values()) and s is not None:
            c["c4_stress_pos"] = s["wk_avg"] > 0
        res[p] = {"criteria": c, "pass": all(c.values()) and "c4_stress_pos" in c}
    out["policies"] = res
    if "F" in R and R["F"].get("diag"):
        out["vf1"] = vf1(R["F"]["diag"])
    passed = [p for p, x in res.items() if x["pass"]]
    pend = [p for p, x in res.items() if all(v for k, v in x["criteria"].items()) and "c4_stress_pos" not in x["criteria"]]
    if passed:
        fin = max(passed, key=lambda p: R[p].get("val_ret_dd") if p == "F" else R[p]["ret_dd"])
        out["verdict"] = f"FINALIST (holdout candidate only): {fin}"
    elif pend:
        out["verdict"] = "PENDING STRESS RUN for: " + ",".join(pend)
    else:
        out["verdict"] = "FAILED: no unified policy beats the best single frozen strategy on the pre-registered criteria"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.u1_eval")
    ap.add_argument("runs", nargs="+"); ap.add_argument("--stress")
    a = ap.parse_args(argv)
    runs = {}
    for p in a.runs:
        runs.update(json.load(open(p))["runs"])
    st = json.load(open(a.stress))["runs"] if a.stress else None
    print(json.dumps(verdict(runs, st), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
