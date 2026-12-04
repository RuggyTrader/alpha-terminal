"""Why does F work? Selection controls from the verified U-1 summaries (development period only; no holdout data).

F's validation net equals the sum of the standalone modules' validation nets on the days each tercile assigns to them
(checked exactly below), so any fixed tercile map can be scored from the per-tercile sums in F's diagnostics. Drawdowns
of the controls need trade-level runs (policies F0 / FI / FR in H-1); here only nets, trades and weekly means.

  python3 -m research.f_analysis results/u1/runs_3_B.json results/u1/runs_5_S.json results/u1/runs_1_B.json
"""
from __future__ import annotations

import itertools
import json
import sys

VAL_WEEKS = 139
TRAIN_WEEKS_WITH_FORECAST = None   # train map is in-sample (it was estimated there); reported for reference only


def tercile_sums(dg, pre):
    return {(t, m): (dg.get(f"{pre}{t}_{m}_n", 0), dg.get(f"{pre}{t}_{m}_s", 0.0)) for t in range(3) for m in ("NB", "OT")}


def score(s, mp):
    n = sum(s[(t, m)][0] for t, m in enumerate(mp) if m != "-")
    net = sum(s[(t, m)][1] for t, m in enumerate(mp) if m != "-")
    return n, round(net, 2)


def analyse(f_run, f_name, largest_win=None):
    dg = f_run["diag"]
    val, tr = tercile_sums(dg, "t"), tercile_sums(dg, "tr")
    fmap = ("NB", "OT", "OT")
    n, net = score(val, fmap)
    out = {"check_F_val_net_equals_tercile_sum": abs(net - f_run["split"]["val"]["net"]) < 0.05,
           "F_val": {"n": n, "net": net, "wk": round(net / VAL_WEEKS, 2)},
           "trades_per_week": {"val_weeks_139": round(f_run["n"] / VAL_WEEKS, 2), "all_330_weeks_incl_train_no_trading": f_run["tpw"]}}
    maps = {}
    for mp in itertools.product(("NB", "OT", "-"), repeat=3):
        n, net = score(val, mp)
        tn, tnet = score(tr, mp)
        maps["/".join(mp)] = {"val_n": n, "val_net": net, "val_wk": round(net / VAL_WEEKS, 2), "train_n": tn, "train_net": tnet}
    out["all_27_tercile_maps_val"] = maps
    rank = sorted(maps, key=lambda k: -maps[k]["val_net"])
    out["F_rank_of_27_in_val"] = rank.index("NB/OT/OT") + 1
    out["best_val_map"] = rank[0]
    out["train_selected_map"] = max(maps, key=lambda k: maps[k]["train_net"])
    out["F_minus_ORB-T_always_val_wk"] = round((maps["NB/OT/OT"]["val_net"] - maps["OT/OT/OT"]["val_net"]) / VAL_WEEKS, 2)
    out["F_minus_NB-1_always_val_wk"] = round((maps["NB/OT/OT"]["val_net"] - maps["NB/NB/NB"]["val_net"]) / VAL_WEEKS, 2)
    out["selection_gain_sources"] = {
        "low_tercile_NB_minus_OT_net": round(val[(0, "NB")][1] - val[(0, "OT")][1], 2),
        "low_tercile_per_trade": {"NB": round(val[(0, "NB")][1] / val[(0, "NB")][0], 2), "OT": round(val[(0, "OT")][1] / val[(0, "OT")][0], 2)},
        "low_tercile_trades": {"NB": val[(0, "NB")][0], "OT": val[(0, "OT")][0]},
        "high_tercile_share_of_F_net": round(val[(2, "OT")][1] / out["F_val"]["net"], 3)}
    if largest_win is not None:
        out["F_val_wk_without_largest_win"] = round((out["F_val"]["net"] - largest_win) / VAL_WEEKS, 2)
    out["label"] = f"{f_name}: DEVELOPMENT validation 2023-01..2025-08 (inspected); nets only, drawdowns need runs"
    return out


def main(argv):
    fb = json.load(open(argv[0]))["runs"]["X:U:F@B"]
    fs = json.load(open(argv[1]))["runs"]["X:U:F@S"]
    r1 = json.load(open(argv[2]))["runs"]
    res = {"B": analyse(fb, "F@B", fb["top"][0][2]), "S": analyse(fs, "F@S", fs["top"][0][2])}
    res["standalone_val_without_largest_win_B"] = {
        k: round((v["split"]["val"]["net"] - v["top"][0][2]) / VAL_WEEKS, 2) for k, v in r1.items() if k in ("X:U:NB@B", "X:U:OT@B")}
    res["largest_wins_B"] = {k: v["top"][0] for k, v in list(r1.items()) + [("X:U:F@B", fb)] if k in ("X:U:NB@B", "X:U:OT@B", "X:U:F@B")}
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
