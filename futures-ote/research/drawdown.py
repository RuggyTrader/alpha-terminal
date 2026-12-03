"""Walk-forward drawdown overlays for a single strategy's trade list (pre-registered in
research/prereg/ORB-T-DRAWDOWN.md; standard library only).

An overlay decides, before each trade, whether to TAKE or SKIP it, using only trades that had already CLOSED by that
trade's entry time (strict information boundary; the trade's own outcome is never visible). Skipped trades still
count in the overlay's own record of the strategy (so filters that look at the strategy's recent performance see
every signal), but they add nothing to the account.

Walk-forward: the first 60% of calendar weeks are development, the rest holdout. One overlay is SELECTED on
development only; the holdout then confirms or rejects it. Every overlay is reported on both halves.

  python3 -m research.drawdown ORB-T=path/orbt.csv [--out result.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import timedelta
from typing import Callable, Dict, List

from .account import NY, summarize, week_key
from .trades import Trade, load_trades

# A decider gets (trade, closed_history) and returns True to take the trade. closed_history = list of (Trade, taken)
# for trades whose exit <= this trade's entry, in exit order.
Decider = Callable[[Trade, list], bool]


def _day(t):
    return t.astimezone(NY).date()


def day_stop_after_loss() -> Decider:
    def f(t, hist):
        d = _day(t.entry)
        return not any(taken and x.net < 0 and _day(x.exit) == d for x, taken in hist)
    return f


def consecutive_losses(k: int) -> Decider:
    """After k consecutive losing TAKEN trades, pause for the rest of that New York day."""
    def f(t, hist):
        taken = [x for x, tk in hist if tk]
        if len(taken) < k or not all(x.net < 0 for x in taken[-k:]):
            return True
        return _day(taken[-1].exit) != _day(t.entry)
    return f


def weekly_loss_cap(cap: float) -> Decider:
    def f(t, hist):
        w = week_key(t.entry)
        return sum(x.net for x, tk in hist if tk and week_key(x.exit) == w) > -cap
    return f


def equity_filter(n: int) -> Decider:
    """Take only if the strategy's last n closed signals (taken or not) summed >= 0."""
    def f(t, hist):
        last = [x.net for x, _ in hist[-n:]]
        return len(last) < n or sum(last) >= 0
    return f


OVERLAYS: Dict[str, Callable[[], Decider]] = {
    "O1_day_stop_after_loss": day_stop_after_loss,
    "O2_consec_losses_2": lambda: consecutive_losses(2),
    "O2_consec_losses_3": lambda: consecutive_losses(3),
    "O3_weekly_cap_300": lambda: weekly_loss_cap(300),
    "O3_weekly_cap_500": lambda: weekly_loss_cap(500),
    "O3_weekly_cap_800": lambda: weekly_loss_cap(800),
    "O4_equity_filter_10": lambda: equity_filter(10),
    "O4_equity_filter_20": lambda: equity_filter(20),
}


def apply_overlay(trades: List[Trade], decide: Decider) -> List[Trade]:
    by_exit = sorted(range(len(trades)), key=lambda i: (trades[i].exit, trades[i].entry))
    order = sorted(range(len(trades)), key=lambda i: (trades[i].entry, trades[i].exit))
    taken_flag: Dict[int, bool] = {}
    for i in order:
        t = trades[i]
        hist = [(trades[j], taken_flag[j]) for j in by_exit if trades[j].exit <= t.entry and j in taken_flag]
        taken_flag[i] = bool(decide(t, hist))
    return [trades[i] for i in by_exit if taken_flag[i]]


def split_weeks(trades: List[Trade], dev_share: float = 0.6):
    first, last = week_key(trades[0].exit), week_key(trades[-1].exit)
    n = (last - first).days // 7 + 1
    cut = first + timedelta(days=7 * int(n * dev_share))
    return first, cut, last


def evaluate(trades: List[Trade], dev_share: float = 0.6, min_net_share: float = 0.9, holdout_dd_cut: float = 0.2) -> dict:
    trades = sorted(trades, key=lambda t: (t.exit, t.entry))
    first, cut, last = split_weeks(trades, dev_share)
    def seg(ts, a, b):  # [a, b) by exit week, with zero weeks
        sub = [t for t in ts if a <= week_key(t.exit) < b]
        return summarize(sub, a, b - timedelta(days=7)) if b > a else None
    hold_end = last + timedelta(days=7)
    base = {"development": seg(trades, first, cut), "holdout": seg(trades, cut, hold_end)}
    rows = {}
    for name, mk in OVERLAYS.items():
        kept = apply_overlay(trades, mk())  # one pass over the full history: decisions never use the future
        rows[name] = {"development": seg(kept, first, cut), "holdout": seg(kept, cut, hold_end), "skipped": len(trades) - len(kept)}
    bd = base["development"]
    def ok_dev(r):
        d = r["development"]
        return d["avg_weekly_net"] is not None and bd["avg_weekly_net"] is not None and d["avg_weekly_net"] >= min_net_share * bd["avg_weekly_net"] and d["max_dd_closed"] < bd["max_dd_closed"]
    eligible = sorted([n for n, r in rows.items() if ok_dev(r)], key=lambda n: (rows[n]["development"]["max_dd_closed"], n))
    selected = eligible[0] if eligible else None
    verdict = {"selected_on_development": selected}
    if selected:
        bh, sh = base["holdout"], rows[selected]["holdout"]
        dd_red = 1 - sh["max_dd_closed"] / bh["max_dd_closed"] if bh["max_dd_closed"] else 0.0
        b, s = bh["avg_weekly_net"], sh["avg_weekly_net"]
        if b is None or s is None:
            net_ok = False
        elif b >= 0:
            net_ok = s >= min_net_share * b
        else:  # a negative baseline: the overlay must not be worse
            net_ok = s >= b
        verdict.update({"holdout_dd_reduction": round(dd_red, 3), "holdout_net_kept": net_ok,
                        "pass": dd_red >= holdout_dd_cut and net_ok})
    else:
        verdict["pass"] = False; verdict["reason"] = "no overlay reduced development drawdown while keeping >= 90% of development weekly net"
    return {"label": "HISTORICAL SIMULATION; walk-forward drawdown overlays (pre-registered)", "split": {"development": [first.isoformat(), cut.isoformat()], "holdout": [cut.isoformat(), hold_end.isoformat()]},
            "baseline": base, "overlays": rows, "verdict": verdict}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.drawdown")
    ap.add_argument("input", help="NAME=path.csv"); ap.add_argument("--out")
    a = ap.parse_args(argv)
    name, path = a.input.split("=", 1)
    res = evaluate(load_trades(path, name)); res["strategy"] = name
    txt = json.dumps(res, indent=1, default=str)
    if a.out:
        open(a.out, "w").write(txt + "\n")
    print(json.dumps({"strategy": name, "verdict": res["verdict"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
