"""Trade-export loader and validation (standard library only).

Required CSV columns: entry_time, exit_time (ISO 8601 WITH a UTC offset), net_pnl (USD per trade after all costs).
Optional: gross_pnl, costs, direction (long/short), contracts, mae (most adverse open P&L in USD, <= 0), strategy.
Rows are never repaired: a malformed row raises with its line number. Market prices are not required or stored.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional

REQUIRED = ("entry_time", "exit_time", "net_pnl")


@dataclass(frozen=True)
class Trade:
    strategy: str
    entry: datetime
    exit: datetime
    net: float
    gross: Optional[float] = None
    costs: Optional[float] = None
    direction: Optional[str] = None
    contracts: float = 1.0
    mae: Optional[float] = None


def _f(v):
    return None if v is None or str(v).strip() == "" else float(v)


def parse_time(s: str, line: int) -> datetime:
    t = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError(f"line {line}: time '{s}' has no UTC offset; exports must be time-zone aware")
    return t


def load_trades(path, strategy: Optional[str] = None) -> List[Trade]:
    path = Path(path)
    with open(path, newline="") as f:
        rd = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (rd.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name}: missing columns {missing}; required {list(REQUIRED)}")
        out = []
        for i, r in enumerate(rd, start=2):
            en, ex = parse_time(r["entry_time"], i), parse_time(r["exit_time"], i)
            if ex < en:
                raise ValueError(f"{path.name} line {i}: exit before entry")
            mae = _f(r.get("mae"))
            if mae is not None and mae > 0:
                raise ValueError(f"{path.name} line {i}: mae must be <= 0 (adverse excursion in USD)")
            out.append(Trade(strategy=strategy or r.get("strategy") or path.stem, entry=en, exit=ex, net=float(r["net_pnl"]), gross=_f(r.get("gross_pnl")),
                             costs=_f(r.get("costs")), direction=(r.get("direction") or None), contracts=_f(r.get("contracts")) or 1.0, mae=mae))
    return sorted(out, key=lambda t: (t.exit, t.entry))
