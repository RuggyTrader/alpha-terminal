"""Recovered QuantConnect trade dumps (amd/nbx.py `dump`): parts of {"d0": first exit day, "t": "gap,net,mae;..."},
1 contract per trade, net rounded to $0.10, adverse excursion to $1. Standard library only.

The original NB-1 analyses add back $0.02 per trade: a cost-B net is (gross, a multiple of $0.50) - $1.48 commission,
so it ends in .02 or .52 and the dump's 0.1 rounding cut exactly $0.02. That correction is valid ONLY when every dumped
net lies on the $0.50 grid; `on_half_dollar_grid` checks it and nothing applies the correction blindly.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import List, Tuple
from zoneinfo import ZoneInfo

from .trades import Trade

NY = ZoneInfo("America/New_York")
Row = Tuple[dt.date, float, float]   # (exit day, net $, adverse excursion $ >= 0)


def load_parts(parts) -> List[Row]:
    out: List[Row] = []
    for p in parts:
        d = dt.date.fromisoformat(p["d0"])
        for i, row in enumerate(p["t"].split(";")):
            g, n, m = row.split(",")
            if i:
                d = d + dt.timedelta(days=int(g))
            out.append((d, float(n), float(m)))
    return out


def load_file(path) -> List[Row]:
    with open(path) as f:
        P = json.load(f)
    return load_parts(P if isinstance(P, list) else P["parts"])


def on_half_dollar_grid(rows: List[Row]) -> bool:
    return all(abs(n * 2 - round(n * 2)) < 1e-9 for _, n, _ in rows)


def corrected(rows: List[Row]) -> List[Row]:
    if not on_half_dollar_grid(rows):
        raise ValueError("dumped nets are not all on the $0.50 grid: the +$0.02 rounding correction does not apply")
    return [(d, round(n + 0.02, 2), m) for d, n, m in rows]


def to_trades(rows: List[Row], strategy: str, entry_hm=(10, 0), exit_hm=(16, 0)) -> List[Trade]:
    """Day-level rows -> Trade objects (entry/exit times are the session placeholders documented in the
    pre-registration addendum; mae is stored as a negative adverse P&L)."""
    out = []
    for d, n, m in rows:
        en = dt.datetime(d.year, d.month, d.day, *entry_hm, tzinfo=NY)
        ex = dt.datetime(d.year, d.month, d.day, *exit_hm, tzinfo=NY)
        out.append(Trade(strategy=strategy, entry=en, exit=ex, net=n, mae=-abs(m)))
    return out
