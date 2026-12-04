"""H-1 verdict from the verified holdout summaries (research/prereg/H-1-F-HOLDOUT.md).

  python3 -m research.h1_eval HOLDOUT_B.json HOLDOUT_S.json [DEV_FH.json] > results/h1/verdict.json

Only fields of the in-cloud summaries are used (our own trade results; no market data). A figure the summary does not
carry is reported as None, never estimated.
"""
from __future__ import annotations

import json
import sys

SYSTEMS = ("FH", "E", "NB", "OT")
F_VAL = {"n": 433, "net": 14013.16}


def row(r):
    weeks = r["weeks"]
    top = r["top"][0][2] if r.get("top") and r["top"][0][2] > 0 else 0.0
    ret_dd = round(52 * r["wk_avg"] / r["ddr"], 3) if r.get("ddr") else None
    return {"n": r["n"], "weeks": weeks, "tpw": r.get("tpw"), "gross": r.get("gross"), "costs": r.get("comm"),
            "net": r["net"], "wk_avg": r["wk_avg"], "wk_med": r.get("wk_med"), "wk_t": r.get("wk_t"),
            "wk_pos_pct": round(r["wk_pos"] / weeks, 3) if r.get("wk_pos") is not None else None,
            "worst_week": r.get("wk_min"), "pf": r.get("pf"), "max_dd_closed": r.get("ddr"), "max_dd_intra": r.get("ddi"),
            "ret_dd": ret_dd, "largest_win": top, "largest_win_at": r["top"][0][0] if r.get("top") else None,
            "wk_avg_ex_largest_win": round((r["net"] - top) / weeks, 2), "eval": r.get("ev"), "eval_keys": r.get("evk")}


def table(run, cost):
    return {s: row(run["runs"][f"X:U:{s}@{cost}"]) for s in SYSTEMS if f"X:U:{s}@{cost}" in run["runs"]}


def verdict(hb, hs):
    b, s = table(hb, "B"), table(hs, "S")
    h1 = b["FH"]["wk_avg"] > 0 and s["FH"]["wk_avg"] > 0
    h2 = b["FH"]["ret_dd"] is not None and b["FH"]["ret_dd"] > max(b["NB"]["ret_dd"], b["OT"]["ret_dd"])
    h3 = b["FH"]["wk_avg_ex_largest_win"] > 0
    v = "CONFIRMED" if h1 and h2 and h3 else ("POSITIVE, SELECTION NOT CONFIRMED" if h1 and h3 else "FAILED")
    return {"criteria": {"H1_FH_weekly_gt_0_B_and_S": h1, "H2_FH_ret_dd_gt_max_NB_OT_B": h2,
                         "H3_FH_weekly_ex_largest_win_gt_0_B": h3}, "verdict": v, "B": b, "S": s,
            "window": [hb.get("window"), hs.get("window")], "period": [hb.get("period"), hs.get("period")]}


def dev_gate(dev):
    r = dev["runs"]["X:U:FH@B"]
    v = r["split"]["val"] if "split" in r else r
    return {"n": v["n"], "net": v["net"], "expected": F_VAL,
            "pass": v["n"] == F_VAL["n"] and abs(v["net"] - F_VAL["net"]) <= 1.0}


def main(argv):
    hb, hs = (json.load(open(p)) for p in argv[:2])
    out = verdict(hb, hs)
    if len(argv) > 2:
        out["dev_gate_FH"] = dev_gate(json.load(open(argv[2])))
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
