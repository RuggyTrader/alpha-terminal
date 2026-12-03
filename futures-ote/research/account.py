"""Shared-account simulation and weekly statistics (standard library only, Python 3.9+).

Combines several strategies' trade lists (e.g. NB-1 and ORB-T, 1 MNQ each) into ONE account and reports what the
owner's target is measured in: average weekly net over ALL calendar weeks (weeks without trades count as $0).

Drawdown is reported two ways:
  * closed:       on the closed-trade equity curve (what most trade exports allow; understates the true drawdown);
  * conservative: closed equity plus the MAE of EVERY trade open at that moment, as if all hit their worst point
                  together (needs an `mae` column; an upper bound on intratrade drawdown, not an estimate of it).
Optional prop-style rules: a trailing drawdown limit on closed equity (`trailing_dd`) and a daily loss limit
(`daily_loss`). Breaches are counted; after a breach the account is reset (a new evaluation) and counting continues.

  python3 -m research.account NB-1=path/nb1.csv ORB-T=path/orbt.csv [--trailing-dd 2000] [--out result.json]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

from .trades import Trade, load_trades

NY = ZoneInfo("America/New_York")


def week_key(t: datetime) -> date:
    """Trading week: Monday (New York date) of the week containing the trade's exit. Sunday-evening Globex trades
    belong to the following Monday's week."""
    d = t.astimezone(NY)
    day = d.date() + (timedelta(days=1) if d.weekday() == 6 else timedelta(0))
    return day - timedelta(days=day.weekday())


def weekly_series(trades: List[Trade], start: Optional[date] = None, end: Optional[date] = None) -> Dict[date, float]:
    """Net P&L per trading week, INCLUDING zero weeks between start and end (default: first and last trade)."""
    by = defaultdict(float)
    for t in trades:
        by[week_key(t.exit)] += t.net
    if not by and (start is None or end is None):
        return {}
    w, last = (start or min(by)), (end or max(by))
    w -= timedelta(days=w.weekday()); out = {}
    while w <= last:
        out[w] = by.get(w, 0.0); w += timedelta(days=7)
    return out


def block_bootstrap_mean(xs: List[float], level: float = 0.95, block: int = 4, B: int = 4000, seed: int = 7):
    n = len(xs)
    if n < 2 * block:
        return None
    rng = random.Random(seed); ms = []
    for _ in range(B):
        tot, k = 0.0, 0
        while k < n:
            s = rng.randrange(0, n - block + 1)
            for j in range(block):
                if k >= n:
                    break
                tot += xs[s + j]; k += 1
        ms.append(tot / n)
    ms.sort()
    return [ms[int((1 - level) / 2 * B)], ms[int((1 + level) / 2 * B) - 1]]


def max_drawdown(curve: List[float], start: float = 0.0):
    peak, dd, peak_i, longest, cur_start = start, 0.0, -1, 0, -1
    for i, eq in enumerate(curve):
        if eq >= peak:
            peak = eq
            if cur_start >= 0:
                longest = max(longest, i - cur_start); cur_start = -1
        else:
            if cur_start < 0:
                cur_start = i
            dd = max(dd, peak - eq)
    if cur_start >= 0:
        longest = max(longest, len(curve) - cur_start)
    return dd, longest


def conservative_drawdown(trades: List[Trade]) -> Optional[float]:
    """Max drawdown of closed equity + sum of MAE of all trades open at each entry/exit event (upper bound)."""
    if any(t.mae is None for t in trades):
        return None
    events = sorted([(t.entry, 1, i) for i, t in enumerate(trades)] + [(t.exit, 0, i) for i, t in enumerate(trades)])
    closed, peak, dd, open_ = 0.0, 0.0, 0.0, set()
    for _, kind, i in events:  # at equal times exits (0) are processed before entries (1)
        if kind == 0:
            open_.discard(i); closed += trades[i].net
        else:
            open_.add(i)
        peak = max(peak, closed)
        dd = max(dd, peak - (closed + sum(trades[j].mae for j in open_)))
    return dd


def prop_rules(trades: List[Trade], trailing_dd: Optional[float] = None, daily_loss: Optional[float] = None) -> dict:
    """Counts trailing-drawdown and daily-loss breaches on closed equity, resetting the account after each breach."""
    out = {"trailing_dd": trailing_dd, "daily_loss": daily_loss, "breaches": [], "resets": 0}
    if trailing_dd is None and daily_loss is None:
        return out
    eq, peak, day, day_pnl = 0.0, 0.0, None, 0.0
    for t in trades:
        d = t.exit.astimezone(NY).date()
        if d != day:
            day, day_pnl = d, 0.0
        eq += t.net; day_pnl += t.net; peak = max(peak, eq)
        reason = None
        if trailing_dd is not None and peak - eq >= trailing_dd:
            reason = "TRAILING_DD"
        elif daily_loss is not None and -day_pnl >= daily_loss:
            reason = "DAILY_LOSS"
        if reason:
            out["breaches"].append({"at": t.exit.isoformat(), "reason": reason, "equity_since_reset": round(eq, 2)})
            out["resets"] += 1; eq, peak, day_pnl = 0.0, 0.0, 0.0
    return out


def overlap_stats(trades_by: Dict[str, List[Trade]]) -> dict:
    """Fraction of time-in-market that strategies share, and how often concurrent trades are on the same side."""
    names = sorted(trades_by)
    out = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both, same, pairs = 0.0, 0, 0
            for x in trades_by[a]:
                for y in trades_by[b]:
                    s, e = max(x.entry, y.entry), min(x.exit, y.exit)
                    if e > s:
                        both += (e - s).total_seconds(); pairs += 1
                        same += int(bool(x.direction) and x.direction == y.direction)
            ta = sum((t.exit - t.entry).total_seconds() for t in trades_by[a]) or 1
            out[f"{a}|{b}"] = {"overlapping_trade_pairs": pairs, "same_direction_pairs": same, "overlap_share_of_first": round(both / ta, 4)}
    return out


def correlation(x: List[float], y: List[float]) -> Optional[float]:
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sx = sum((a - mx) ** 2 for a in x) ** 0.5; sy = sum((b - my) ** 2 for b in y) ** 0.5
    return None if sx == 0 or sy == 0 else sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def summarize(trades: List[Trade], start: Optional[date] = None, end: Optional[date] = None) -> dict:
    weeks = weekly_series(trades, start, end); w = list(weeks.values())
    nets = [t.net for t in trades]; wins = sum(v for v in nets if v > 0); losses = -sum(v for v in nets if v < 0)
    dd, dd_len = max_drawdown(list(_cum(nets)))
    s = sorted(w)
    return {
        "trades": len(nets), "weeks": len(w), "weeks_with_trades": sum(1 for t in set(week_key(t.exit) for t in trades)),
        "net": round(sum(nets), 2), "gross": _sum_opt([t.gross for t in trades]), "costs": _sum_opt([t.costs for t in trades]),
        "avg_weekly_net": round(sum(w) / len(w), 2) if w else None, "median_week": round(s[len(s) // 2], 2) if s else None,
        "worst_week": round(min(w), 2) if w else None, "best_week": round(max(w), 2) if w else None,
        "pct_positive_weeks": round(100 * sum(1 for v in w if v > 0) / len(w), 1) if w else None,
        "weekly_mean_ci95": [round(v, 2) for v in (block_bootstrap_mean(w) or [])] or None,
        "profit_factor": round(wins / losses, 3) if losses > 0 else None, "win_rate": round(sum(1 for v in nets if v > 0) / len(nets), 3) if nets else None,
        "max_dd_closed": round(dd, 2), "max_dd_trades_long": dd_len,
        "max_dd_conservative_mae": (lambda v: None if v is None else round(v, 2))(conservative_drawdown(trades)),
        "sample_warning": None if len(nets) >= 100 and len(w) >= 52 else "fewer than 100 trades or 52 weeks: weekly average is unreliable",
    }


def _cum(xs):
    s = 0.0
    for x in xs:
        s += x
        yield s


def _sum_opt(xs):
    return None if any(x is None for x in xs) or not xs else round(sum(xs), 2)


def shared_account(trades_by: Dict[str, List[Trade]], trailing_dd: Optional[float] = None, daily_loss: Optional[float] = None) -> dict:
    allt = sorted([t for ts in trades_by.values() for t in ts], key=lambda t: (t.exit, t.entry))
    start = min(week_key(t.exit) for t in allt); end = max(week_key(t.exit) for t in allt)
    per = {k: summarize(v, start, end) for k, v in trades_by.items()}
    combined = summarize(allt, start, end)
    names = sorted(trades_by); corr = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            wa, wb = weekly_series(trades_by[a], start, end), weekly_series(trades_by[b], start, end)
            corr[f"{a}|{b}"] = (lambda v: None if v is None else round(v, 3))(correlation(list(wa.values()), list(wb.values())))
    sum_dd = sum(p["max_dd_closed"] for p in per.values())
    return {
        "label": "HISTORICAL SIMULATION (owner's trade exports); not live or funded results",
        "window": {"first_week": start.isoformat(), "last_week": end.isoformat()},
        "per_strategy": per, "combined": combined, "weekly_correlation": corr, "overlap": overlap_stats(trades_by),
        "diversification": {"sum_of_individual_max_dd": round(sum_dd, 2), "combined_max_dd": combined["max_dd_closed"],
                            "dd_ratio": round(combined["max_dd_closed"] / sum_dd, 3) if sum_dd else None},
        "max_concurrent_contracts": _max_concurrent(allt),
        "prop_rules": prop_rules(allt, trailing_dd, daily_loss),
    }


def _max_concurrent(trades: List[Trade]) -> float:
    ev = sorted([(t.entry, 1, t.contracts) for t in trades] + [(t.exit, 0, -t.contracts) for t in trades])
    cur = best = 0.0
    for _, _, c in ev:
        cur += c; best = max(best, cur)
    return best


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.account")
    ap.add_argument("inputs", nargs="+", help="NAME=path.csv")
    ap.add_argument("--trailing-dd", type=float); ap.add_argument("--daily-loss", type=float); ap.add_argument("--out")
    a = ap.parse_args(argv)
    by = {}
    for spec in a.inputs:
        name, path = spec.split("=", 1); by[name] = load_trades(path, name)
    res = shared_account(by, a.trailing_dd, a.daily_loss)
    txt = json.dumps(res, indent=1, default=str)
    if a.out:
        open(a.out, "w").write(txt + "\n")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
