"""FC-2B and FC-2C verdicts from the verified in-cloud summaries (research/prereg/FC-2B-FORECAST-TARGET.md,
research/prereg/FC-2C-CALIBRATED-NO-TRADE.md).

  python3 -m research.fc2bc_eval RUNS.json [RUNS2.json ...] > results/fc2/verdict_bc.json

Summable statistics only (no market data). Gates exactly as pre-registered; nothing is tuned here.
"""
from __future__ import annotations

import json
import math
import sys

from research.fc1_eval import exact_auc

ORB_T = {"wk_avg": 65.42, "train_wk": 44.52, "val_wk": 94.14, "max_dd": 2946.0, "n": 761}   # frozen ORB-T export
NB_1 = {"wk_avg": 54.51, "n": 1193}                                                       # frozen NB-1 (U-1 NB)


def summ(r):
    sp = r.get("split", {})
    dd = r.get("ddr") or 0.0
    return {"n": r.get("n"), "net": r.get("net"), "wk_avg": r.get("wk_avg"), "wk_med": r.get("wk_med"), "wk_t": r.get("wk_t"),
            "pf": r.get("pf"), "max_dd": dd, "ret_dd": round(52 * r["wk_avg"] / dd, 3) if dd and r.get("wk_avg") is not None else None,
            "train_wk": sp.get("train", {}).get("wk_avg"), "val_wk": sp.get("val", {}).get("wk_avg"), "ev": r.get("ev")}


def paired_t(n, s, ss):
    if not n or n < 3:
        return None
    mu = s / n
    var = max(ss / n - mu * mu, 0.0) * n / (n - 1)
    return round(mu / math.sqrt(var / n), 2) if var > 0 else None


def evaluate(runs):
    out = {"FC2B": {}, "FC2C": {}}
    for job, r in runs.items():
        fam, var = job.split(":")[1], job.split(":")[2].split("@")[0]
        sc = job.partition("@")[2] or "B"
        dg = r.get("diag") or {}
        s = summ(r)
        if fam == "FC2B":
            pd = dg.get("pred_days", 0)
            s.update({"diag": {k: dg.get(k) for k in ("days", "pred_days", "tgt_f", "tgt_keep", "tp_hit")},
                      "paired_mean": round(dg.get("pd_s", 0.0) / pd, 2) if pd else None,
                      "paired_t": paired_t(pd, dg.get("pd_s", 0.0), dg.get("pd_ss", 0.0))})
            if var == "OTF" and sc == "B":
                s["gate"] = {"B1": (s["train_wk"] or -1e9) >= ORB_T["train_wk"] and (s["val_wk"] or -1e9) >= ORB_T["val_wk"],
                             "B2": 0 < s["max_dd"] < ORB_T["max_dd"],
                             "B3": (s["paired_t"] or 0) >= 2.0}
                s["verdict"] = "B1-B3 PASS: run stress S (B4)" if all(s["gate"].values()) else "FAILED"
            out["FC2B"][f"{var}@{sc}"] = s
        elif fam == "FC2C":
            n = dg.get("n", 0)
            auc, se = exact_auc(n, dg.get("pos", 0), dg.get("U", 0)) if n else (None, None)
            s.update({"calibration": {"n": n, "ll": round(dg["ll"] / n, 5) if n else None, "ll_base": round(dg["llb"] / n, 5) if n else None,
                                      "brier": round(dg["br"] / n, 5) if n else None, "brier_base": round(dg["brb"] / n, 5) if n else None,
                                      "auc": None if auc is None else round(auc, 4), "se": None if se is None else round(se, 4),
                                      "mean_p": round(dg["sp"] / n, 4) if n else None, "rate": round(dg["pos"] / n, 4) if n else None},
                      "skip": dg.get("skip"), "skip_ca": dg.get("skip_ca"), "pred_days": dg.get("pred_days"),
                      "nb_paired_t": paired_t(dg.get("pred_days"), dg.get("nbd_s", 0.0), dg.get("nbd_ss", 0.0)),
                      "nb_paired_total": dg.get("nbd_s"), "ot_paired_t": paired_t(dg.get("pred_days"), dg.get("otd_s", 0.0), dg.get("otd_ss", 0.0)),
                      "active_week_share": round(dg["wk_act"] / dg["wk_seg"], 4) if dg.get("wk_seg") else None})
            out["FC2C"][f"{var}@{sc}"] = s
    c = out["FC2C"]
    if all(f"{v}@B" in c for v in ("BASE", "CA", "RAND", "VOL")):
        ca, base = c["CA@B"], c["BASE@B"]
        cal = ca["calibration"]
        g = {"C0": cal["ll"] is not None and cal["ll"] < cal["ll_base"],
             "C1": all(ca["ret_dd"] is not None and c[v]["ret_dd"] is not None and ca["ret_dd"] > c[v]["ret_dd"] for v in ("BASE@B", "RAND@B", "VOL@B")),
             "C2": (ca["train_wk"] or 0) > 0 and (ca["val_wk"] or 0) > 0,
             "C3": (ca["nb_paired_t"] or 0) >= 2.0,
             "C4": ca["active_week_share"] is not None and base["active_week_share"] is not None
             and ca["active_week_share"] >= base["active_week_share"] - 0.10}
        ca["gate"] = g
        ca["base_parity"] = base["n"] == NB_1["n"] and abs((base["wk_avg"] or 0) - NB_1["wk_avg"]) < 0.01
        ca["verdict"] = ("C0-C4 PASS: run stress S (C5)" if all(g.values()) else "FAILED") if ca["base_parity"] else "INVALID (BASE parity)"
    return out


def main(argv):
    runs = {}
    for p in argv:
        runs.update(json.load(open(p))["runs"])
    print(json.dumps(evaluate(runs), indent=1, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
