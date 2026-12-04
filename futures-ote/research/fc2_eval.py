"""FC-2A verdict from the verified in-cloud summaries (research/prereg/FC-2A-CROSS-ASSET.md).

  python3 -m research.fc2_eval RUNS.json [RUNS2.json ...] > results/fc2/verdict.json

Summable statistics only (no market data). Gates exactly as pre-registered; nothing is tuned here.
"""
from __future__ import annotations

import json
import math
import sys

from research.fc1_eval import exact_auc

LABELS = ("RNG", "MFE", "MAE", "MOVE", "TRD", "RET", "R30", "PER", "BRK", "UPX")
CLF = ("PER", "BRK", "UPX")
DIRECTION = ("RET", "UPX", "PER")
Z = 2.81                                                 # one-sided Bonferroni z for 0.05 / 20
ROOTS = ("ES", "RTY", "YM", "ZN", "VX", "6E", "GC", "CL", "VIX")


def variant(dg, lab, v):
    g = lambda k: dg.get(f"{lab}_{k}")
    n = g("n")
    if not n:
        return None
    if lab in CLF:
        auc, se = exact_auc(n, g("pos"), g(v + "U"))
        return {"n": int(n), "auc": None if auc is None else round(auc, 4), "se": None if se is None else round(se, 4),
                "ll": round(g(v + "ll") / n, 5), "ll_base": round(g("llb") / n, 5)}
    sp, sy, spp, syy, spy = g(v + "sp"), g("sy"), g(v + "spp"), g("syy"), g(v + "spy")
    vp, vy = spp - sp * sp / n, syy - sy * sy / n
    r = (spy - sp * sy / n) / math.sqrt(vp * vy) if vp > 0 and vy > 0 else 0.0
    r = max(min(r, 0.999999), -0.999999)
    return {"n": int(n), "r2_oos": round(1 - g(v + "sse") / g("sseb"), 4) if g("sseb") else None, "r": round(r, 4),
            "fisher_z": round(math.atanh(r) * math.sqrt(max(n - 3, 1)), 2)}


def info_pass(lab, s):
    if s is None:
        return False
    if lab in CLF:
        return s["auc"] is not None and s["auc"] - Z * s["se"] > 0.5 and s["ll"] < s["ll_base"]
    return s["r2_oos"] is not None and s["r2_oos"] > 0 and s["fisher_z"] > Z


def dm(dg, lab):
    n, sd, sdd = dg.get(f"{lab}_n"), dg.get(f"{lab}_sd"), dg.get(f"{lab}_sdd")
    if not n or n < 3:
        return None
    mu = sd / n
    var = max(sdd / n - mu * mu, 0.0) * n / (n - 1)
    return round(mu / math.sqrt(var / n), 2) if var > 0 else None


def day_stats(dg, k):
    n = dg.get(k + "_n", 0)
    if n < 2:
        return {"n": n}
    mu = dg[k + "_s"] / n
    sd = math.sqrt(max(dg[k + "_ss"] / n - mu * mu, 0) * n / (n - 1))
    return {"n": n, "mean_net": round(mu, 2), "total": round(dg[k + "_s"], 2), "t": round(mu / (sd / math.sqrt(n)), 2) if sd else None}


def evaluate(runs):
    out = {"z_star": Z, "models": {}}
    for job, r in runs.items():
        m = job.split(":")[2].split("@")[0]
        dg = r.get("diag") or {}
        if m == "COV":
            out["coverage"] = dg
            continue
        labs = {}
        for lab in LABELS:
            X, M = variant(dg, lab, "X"), variant(dg, lab, "M")
            z = dm(dg, lab)
            row = {"M": M, "X": X, "dm_z": z, "X_info": info_pass(lab, X), "M_info": info_pass(lab, M)}
            row["xa_informative"] = row["X_info"] and z is not None and z > Z
            row["useful"] = row["xa_informative"] and X is not None and (
                (X["auc"] or 0) >= 0.55 if lab in CLF else (X["r2_oos"] or 0) >= 0.05)
            labs[lab] = row
        sp = r.get("split", {})
        dd = r.get("ddr") or 0.0
        sel = {"n": r.get("n"), "net": r.get("net"), "wk_avg": r.get("wk_avg"), "wk_med": r.get("wk_med"), "wk_t": r.get("wk_t"),
               "pf": r.get("pf"), "max_dd": dd, "ret_dd": round(52 * r["wk_avg"] / dd, 3) if dd and r.get("wk_avg") is not None else None,
               "train_wk": sp.get("train", {}).get("wk_avg"), "val_wk": sp.get("val", {}).get("wk_avg")}
        days = {k: day_stats(dg, k) for k in ("tx", "tm", "tl", "t3x", "t3m")}
        eligible = any(labs[lab]["xa_informative"] for lab in DIRECTION)
        mx = days["tx"].get("mean_net")
        e = {"E1": (sel["train_wk"] or 0) > 0 and (sel["val_wk"] or 0) > 0,
             "E2": (sel["wk_t"] or 0) >= 3.0,
             "E3": mx is not None and all(days[c].get("mean_net") is not None and mx > days[c]["mean_net"] for c in ("tm", "tl"))}
        verdict = ("E1-E3 PASS: run stress S (E4)" if all(e.values()) else "FAILED") if eligible \
            else "INFORMATION ONLY (no direction label is cross-asset informative)"
        cov = {root: [dg.get(f"cov_{root}_raw"), dg.get(f"cov_{root}_ok")] for root in ROOTS}
        out["models"][m] = {"labels": labs, "trade_X": sel, "day_level": days, "gate": e, "eligible": eligible,
                            "verdict": verdict, "oos_days": dg.get("oos_days"), "coverage": cov, "cov_days": dg.get("cov_days")}
    return out


def main(argv):
    runs = {}
    for p in argv:
        runs.update(json.load(open(p))["runs"])
    print(json.dumps(evaluate(runs), indent=1, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
