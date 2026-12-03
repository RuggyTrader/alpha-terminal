"""PRED-1 verdict from the verified QuantConnect summaries (pre-registered: research/prereg/PRED-1-FEATURE-PREDICTABILITY.md
@ e63a830). Standard library only.

  python3 -m research.pred1_eval results/pred1/ml_B.json results/pred1/base_B.json [--stress results/pred1/ml_S.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys

NB = 20


def info(diag):
    bins = [(diag[f"b{i:02d}n"], diag[f"b{i:02d}p"]) for i in range(NB)]
    P = sum(p for _, p in bins); N = sum(n - p for n, p in bins)
    below = s = 0.0
    for n, p in bins:
        s += p * (below + 0.5 * (n - p)); below += n - p
    auc = s / (P * N) if P and N else None
    q1, q2 = auc / (2 - auc), 2 * auc * auc / (1 + auc)
    se = math.sqrt((auc * (1 - auc) + (P - 1) * (q1 - auc * auc) + (N - 1) * (q2 - auc * auc)) / (P * N))
    n = diag["oos_n"]
    cov = diag["sxy"] / n - (diag["sx"] / n) * (diag["sy"] / n)
    vx, vy = diag["sxx"] / n - (diag["sx"] / n) ** 2, diag["syy"] / n - (diag["sy"] / n) ** 2
    return {"oos_n": n, "pos_rate": round(diag["oos_pos"] / n, 4), "auc": round(auc, 4), "auc_se": round(se, 4), "auc_minus_2se": round(auc - 2 * se, 4),
            "logloss": round(diag["ll_sum"] / n, 5), "brier": round(diag["br_sum"] / n, 5),
            "corr_p_fwdret": round(cov / math.sqrt(vx * vy), 4) if vx > 0 and vy > 0 else None,
            "calibration": [[i / NB, b[0], round(b[1] / b[0], 3) if b[0] else None] for i, b in enumerate(bins) if b[0]]}


def economics(r):
    return {"trades": r["n"], "net": r["net"], "gross": r["gross"], "comm": r["comm"], "pf": r["pf"], "wk_avg": r["wk_avg"], "wk_t": r["wk_t"],
            "max_dd": r["ddr"], "ret_dd": round(52 * r["wk_avg"] / r["ddr"], 3) if r["ddr"] else None,
            "train": r["split"]["train"], "val": r["split"]["val"], "years": r["years"]}


def verdict(ml, base, stress=None):
    runs = {**base, **ml}
    I = {k.split(":")[2].split("@")[0]: info(v["diag"]) for k, v in runs.items()}
    E = {k.split(":")[2].split("@")[0]: economics(v) for k, v in runs.items()}
    out = {"information": I, "economics": E, "models": {}}
    for m in ("LOGIT", "GBM"):
        a = {"A1_auc_minus_2se_gt_0.5": I[m]["auc_minus_2se"] > 0.5, "A2_logloss_lt_base": I[m]["logloss"] < I["BASE"]["logloss"],
             "A3_auc_ge_mom_plus_0.005": I[m]["auc"] >= I["MOM"]["auc"] + 0.005}
        res = {"A": a, "A_pass": all(a.values())}
        if res["A_pass"]:
            e = E[m]
            b = {"B1_both_halves_pos": e["train"]["wk_avg"] > 0 and e["val"]["wk_avg"] > 0, "B2_t_ge_3": (e["wk_t"] or 0) >= 3.0,
                 "B3_ret_dd_ge_2": (e["ret_dd"] or 0) >= 2.0}
            if stress is not None:
                s = stress.get(f"X:PRED:{m}@S")
                b["B4_stress_pos"] = bool(s) and s["wk_avg"] > 0
            res["B"] = b; res["B_pass"] = all(b.values()) and "B4_stress_pos" in b
        out["models"][m] = res
    passA = [m for m, r in out["models"].items() if r["A_pass"]]
    passB = [m for m, r in out["models"].items() if r.get("B_pass")]
    out["verdict"] = ("ECONOMIC CANDIDATE: " + ",".join(passB)) if passB else ("INFORMATION ONLY (not tradeable after costs): " + ",".join(passA)) if passA else \
        "FAILED: no model shows out-of-sample predictive information beyond the baselines"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.pred1_eval")
    ap.add_argument("ml"); ap.add_argument("base"); ap.add_argument("--stress")
    a = ap.parse_args(argv)
    ld = lambda p: json.load(open(p))["runs"]
    print(json.dumps(verdict(ld(a.ml), ld(a.base), ld(a.stress) if a.stress else None), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
