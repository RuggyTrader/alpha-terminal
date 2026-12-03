"""Imports the recovered QuantConnect backtest index (recovery/2026-12-03/qc_backtest_index.txt, project 40263902)
into the durable queue, so no completed experiment is ever re-run. Idempotent. Run from futures-ote/:

  python3 -m research.import_recovery [--dry-run]

Mapping: Completed -> done (external result qc:40263902/<id>); Runtime Error -> failed (each was re-run under a new
backtest); In Queue (stale) -> failed (superseded). Evidence = the first recovered report that names the run.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .queue import Queue

REC = Path("recovery/2026-12-03")
PROJECT = 40263902


def parse_index(path: Path):
    rows = []
    for line in path.read_text().splitlines():
        p = line.split("|")
        if len(p) < 4 or not re.fullmatch(r"[0-9a-f]{32}", p[0].strip()):
            continue
        bid, status, finished, name = (x.strip() for x in p[:4])
        rows.append({"backtest_id": bid, "status": status, "finished": finished or None, "name": name})
    return rows


def evidence_for(token: str, reports):
    """The first report naming the run; else one naming its family (token without the trailing part number, e.g.
    XM-MES0 -> XM-MES, DP-OT1 -> DP-OT); else the backtest index itself (the record that the run completed)."""
    fam = re.sub(r"\d+$", "", token)
    for t in dict.fromkeys([token, fam]):
        if len(t) < 3:
            continue
        pat = re.compile(r"(?<![A-Za-z0-9-])" + re.escape(t) + r"(?![a-z])")
        for r in reports:
            if pat.search(r.read_text(errors="ignore")):
                return str(r)
    return str(REC / "qc_backtest_index.txt")


def plan(rows, reports):
    out, seen = [], {}
    for r in rows:
        token = r["name"].split()[0]
        exp_id = f"QC-{token}"
        if exp_id in seen:  # a re-run under the same label: disambiguate by backtest id, keep both
            exp_id = f"{exp_id}-{r['backtest_id'][:8]}"
        seen[exp_id] = True
        st = r["status"]
        status = "done" if st == "Completed" else "failed"
        note = r["name"] if st == "Completed" else f"{st}: {r['name']}"
        spec = {"qc_project": PROJECT, "backtest_id": r["backtest_id"], "name": r["name"]}
        out.append((exp_id, spec, status, f"qc:{PROJECT}/{r['backtest_id']}", evidence_for(token, reports), note))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.import_recovery")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    rows = parse_index(REC / "qc_backtest_index.txt")
    reports = sorted((REC / "reports").glob("*.md")) + [REC / "MANIFEST.md"]
    items = plan(rows, reports)
    summary = {"backtests": len(rows), "done": sum(1 for i in items if i[2] == "done"), "failed": sum(1 for i in items if i[2] == "failed"),
               "without_local_evidence": [i[0] for i in items if not i[4]]}
    if not a.dry_run:
        q = Queue()
        for exp_id, spec, status, ext, ev, note in items:
            q.record_external(exp_id, spec, status, ext, ev, note)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
