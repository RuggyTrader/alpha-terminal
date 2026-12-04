"""FC-1 verdict from the verified in-cloud summaries (research/prereg/FC-1-PREDICTIVE-OPPORTUNITY.md).

  python3 -m research.fc1_eval RUNS.json [RUNS2.json ...] > results/fc1/verdict.json

Summable statistics only (no market data). Gates exactly as pre-registered; nothing is tuned here.
"""
from __future__ import annotations

import json
import math
import sys

LABELS = ("RNG", "EXP", "TRD", "PER", "BRK", "MFE", "MAE", "MOVE", "NB", "OT", "NBP", "OTP", "NONE")
CLF = ("PER", "BRK", "NBP", "OTP", "NONE")
Z = 2.89                                                 # one-sided Bonferroni z for 0.05 / 26
TESTED = ("LIN", "GBM")


def exact_auc(n, pos, U):
    P, N = pos, n - pos
    if not P or not N:
        return None, None
    auc = U / (P * N)
    q1, q2 = auc / (2 - auc), 2 * auc * auc / (1 + auc)
    return auc, math.sqrt((auc * (1 - auc) + (P - 1) * (q1 - auc * auc) + (N - 1) * (q2 - auc * auc)) / (P * N))


def label_stats(dg, lab):
    g = lambda k: dg.get(f"{lab}_{k}")
    n = g("n")
    if not n:
        return None
    if lab in CLF:
        auc, se = exact_auc(n, g("pos"), g("U"))
        return {"n": int(n), "pos_rate": round(g("pos") / n, 4), "auc": None if auc is None else round(auc, 4),
                "se": None if se is None else round(se, 4), "ll": round(g("ll") / n, 5), "ll_base": round(g("llb") / n, 5)}
    sp, sy, spp, syy, spy = g("sp"), g("sy"), g("spp"), g("syy"), g("spy")
    vp, vy = spp - sp * sp / n, syy - sy * sy / n
    r = (spy - sp * sy / n) / math.sqrt(vp * vy) if vp > 0 and vy > 0 else 0.0
    r = max(min(r, 0.999999), -0.999999)
    return {"n": int(n), "r2_oos": round(1 - g("sse") / g("sseb"), 4) if g("sseb") else None, "r": round(r, 4),
            "fisher_z": round(math.atanh(r) * math.sqrt(max(n - 3, 1)), 2)}


def info_pass(lab, s):
    if s is None:
        return False
    if lab in CLF:
        return s["auc"] is not None and s["auc"] - Z * s["se"] > 0.5 and s["ll"] < s["ll_base"]
    return s["r2_oos"] is not None and s["r2_oos"] > 0 and s["fisher_z"] > Z


def useful(lab, s):
    return info_pass(lab, s) and ((s["auc"] >= 0.55) if lab in CLF else (s["r2_oos"] >= 0.05))


def sel_stats(r):
    sp = r.get("split", {})
    dd = r.get("ddr") or 0.0
    return {"n": r["n"], "net": r["net"], "wk_avg": r["wk_avg"], "wk_med": r.get("wk_med"), "wk_t": r.get("wk_t"),
            "pf": r.get("pf"), "avg_trade": r.get("avg"), "max_dd": dd, "ret_dd": round(52 * r["wk_avg"] / dd, 3) if dd else None,
            "train_wk": sp.get("train", {}).get("wk_avg"), "val_wk": sp.get("val", {}).get("wk_avg"), "ev": r.get("ev")}


def evaluate(runs):
    by = {}
    for job, r in runs.items():
        m = job.split(":")[2].split("@")[0]
        by[m] = r
    out = {"labels": {}, "selector": {}, "persistence_trade": {}, "z_star": Z}
    for lab in LABELS:
        row = {}
        for m, r in by.items():
            s = label_stats(r.get("diag") or {}, lab)
            row[m] = s
        simple = row.get("SIMPLE")
        for m in TESTED:
            s = row.get(m)
            if s is None:
                continue
            s["info_pass"] = info_pass(lab, s)
            s["useful"] = useful(lab, s)
            if simple:
                key = "auc" if lab in CLF else "r2_oos"
                s["beats_simple"] = s[key] is not None and simple.get(key) is not None and s[key] > simple[key]
        out["labels"][lab] = row
    for m, r in by.items():
        out["selector"][m] = sel_stats(r)
        dg = r.get("diag") or {}
        n = dg.get("per_n", 0)
        if n > 1:
            mu = dg["per_s"] / n
            sd = math.sqrt(max(dg["per_ss"] / n - mu * mu, 0) * n / (n - 1))
            out["persistence_trade"][m] = {"n": n, "mean_net": round(mu, 2), "t": round(mu / (sd / math.sqrt(n)), 2) if sd else None}
        out["selector"][m]["days"] = {k: dg.get(k) for k in ("oos_days", "sel_NB", "sel_OT", "sel_none")}
    ctrl = [out["selector"][c]["ret_dd"] for c in ("BASE", "SIMPLE") if c in out["selector"] and out["selector"][c]["ret_dd"] is not None]
    for m in TESTED:
        if m not in out["selector"]:
            continue
        s = out["selector"][m]
        eligible = any((out["labels"][lab].get(m) or {}).get("info_pass") for lab in ("NB", "OT"))
        e = {"E1": (s["train_wk"] or 0) > 0 and (s["val_wk"] or 0) > 0,
             "E2": s["ret_dd"] is not None and len(ctrl) == 2 and s["ret_dd"] > max(ctrl),
             "E3": (s["wk_t"] or 0) >= 3.0}
        s["eligible_NB_or_OT_info_pass"] = eligible
        s["gate"] = e
        s["verdict"] = ("E1-E3 PASS: run stress S (E4)" if all(e.values()) else "FAILED") if eligible else "INFORMATION ONLY (NB / OT labels fail A)"
    return out


def main(argv):
    runs = {}
    for p in argv:
        runs.update(json.load(open(p))["runs"])
    print(json.dumps(evaluate(runs), indent=1, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
