"""Durable experiment queue and checkpoints (standard library only, Python 3.9+).

State:   research/queue.json     current status of every experiment (rewritten atomically)
History: research/journal.jsonl  append-only log of every transition, never edited

Each experiment has a deterministic spec hash (sha256 of its canonical JSON spec). A spec whose status is `done` or
`rejected` is never queued or run again. An experiment left `running` by an interrupted session shows as stale, and
must be resumed (`start` again) or failed explicitly; it is never silently re-run.

  python3 -m research.queue add --id ORB-T-DD-O3 --spec '{"study":"drawdown","overlay":"O3"}' [--note ...]
  python3 -m research.queue list [--status queued]
  python3 -m research.queue next                    # first queued experiment (FIFO by added_at)
  python3 -m research.queue start ID
  python3 -m research.queue done ID --result path/to/result.json [--note ...]
  python3 -m research.queue fail ID --note reason
  python3 -m research.queue reject ID --note reason # a configuration rejected on evidence; kept forever
  python3 -m research.queue status
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATUSES = ("queued", "running", "done", "failed", "rejected")
FINAL = ("done", "rejected")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def spec_hash(spec: dict) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]


def file_hash(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


class Queue:
    def __init__(self, root: Path = HERE):
        self.root = Path(root)
        self.state_path = self.root / "queue.json"
        self.journal_path = self.root / "journal.jsonl"

    # -- storage -------------------------------------------------------------------------------------------------
    def load(self) -> dict:
        if not self.state_path.exists():
            return {"experiments": {}}
        return json.loads(self.state_path.read_text())

    def _save(self, state: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.root, prefix=".queue.", suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            json.dump(state, f, indent=1, sort_keys=True)
            f.write("\n")
        os.replace(tmp, self.state_path)  # atomic: a crash never leaves a half-written queue

    def _journal(self, event: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.journal_path, "a") as f:
            f.write(json.dumps({"at": now_iso(), **event}, sort_keys=True) + "\n")

    # -- transitions ---------------------------------------------------------------------------------------------
    def add(self, exp_id: str, spec: dict, note: str = "") -> dict:
        state, h = self.load(), spec_hash(spec)
        for e in state["experiments"].values():
            if e["spec_hash"] == h and e["status"] in FINAL:
                raise ValueError(f"spec already {e['status']} as {e['id']} (hash {h}); not queued again")
            if e["spec_hash"] == h and e["status"] in ("queued", "running"):
                raise ValueError(f"spec already {e['status']} as {e['id']} (hash {h})")
        if exp_id in state["experiments"]:
            raise ValueError(f"id {exp_id} exists; use a new id (history is never overwritten)")
        e = {"id": exp_id, "spec": spec, "spec_hash": h, "status": "queued", "added_at": now_iso(), "note": note, "history": []}
        state["experiments"][exp_id] = e
        self._save(state)
        self._journal({"event": "add", "id": exp_id, "spec_hash": h, "note": note})
        return e

    def _transition(self, exp_id: str, to: str, allowed_from: tuple, **fields) -> dict:
        state = self.load()
        e = state["experiments"].get(exp_id)
        if e is None:
            raise KeyError(f"no experiment {exp_id}")
        if e["status"] not in allowed_from:
            raise ValueError(f"{exp_id} is {e['status']}; cannot move to {to}")
        e["history"].append({"from": e["status"], "to": to, "at": now_iso()})
        e["status"] = to
        e.update({k: v for k, v in fields.items() if v is not None})
        self._save(state)
        self._journal({"event": to, "id": exp_id, **{k: v for k, v in fields.items() if v is not None}})
        return e

    def start(self, exp_id: str) -> dict:
        # running -> running is a resume after an interruption, recorded as such
        return self._transition(exp_id, "running", ("queued", "running", "failed"), started_at=now_iso())

    def done(self, exp_id: str, result: str, note: str = "") -> dict:
        p = Path(result)
        if not p.exists():
            raise FileNotFoundError(f"result file {result} does not exist; nothing is marked done without its result")
        return self._transition(exp_id, "done", ("running",), result=str(result), result_sha=file_hash(p), finished_at=now_iso(), note=note or None)

    def fail(self, exp_id: str, note: str) -> dict:
        return self._transition(exp_id, "failed", ("queued", "running"), note=note, finished_at=now_iso())

    def reject(self, exp_id: str, note: str) -> dict:
        return self._transition(exp_id, "rejected", ("queued", "running", "done", "failed"), note=note, rejected_at=now_iso())

    def record_external(self, exp_id: str, spec: dict, status: str, external: str, evidence: str = "", note: str = "") -> dict:
        """Imports an experiment that already ran elsewhere (e.g. a QuantConnect backtest) so it is never repeated.
        `external` names where the result lives (e.g. "qc:40263902/<backtestId>"); `evidence` is an optional local file
        (a report) whose hash is recorded. Idempotent: re-importing the same id with the same spec is a no-op."""
        if status not in ("done", "failed", "rejected"):
            raise ValueError("an imported experiment must be done, failed or rejected")
        state, h = self.load(), spec_hash(spec)
        cur = state["experiments"].get(exp_id)
        if cur is not None:
            if cur["spec_hash"] != h:
                raise ValueError(f"id {exp_id} exists with a different spec; history is never overwritten")
            return cur
        ev_sha = file_hash(Path(evidence)) if evidence else None
        e = {"id": exp_id, "spec": spec, "spec_hash": h, "status": status, "added_at": now_iso(), "note": note, "history": [{"from": None, "to": status, "at": now_iso(), "imported": True}],
             "external_result": external, "evidence": evidence or None, "evidence_sha": ev_sha}
        state["experiments"][exp_id] = e
        self._save(state)
        self._journal({"event": "import", "id": exp_id, "status": status, "spec_hash": h, "external_result": external})
        return e

    def next(self):
        q = [e for e in self.load()["experiments"].values() if e["status"] == "queued"]
        return sorted(q, key=lambda e: (e["added_at"], e["id"]))[0] if q else None

    def status(self) -> dict:
        exps = list(self.load()["experiments"].values())
        counts = {s: sum(1 for e in exps if e["status"] == s) for s in STATUSES}
        stale = [e["id"] for e in exps if e["status"] == "running"]
        return {"counts": counts, "running_or_stale": stale}

    def verify_results(self) -> list:
        """Every done experiment's result file still exists with the recorded hash."""
        bad = []
        for e in self.load()["experiments"].values():
            if e.get("external_result"):
                ev = e.get("evidence")
                if ev and (not Path(ev).exists() or file_hash(Path(ev)) != e["evidence_sha"]):
                    bad.append(e["id"])
            elif e["status"] == "done":
                p = Path(e["result"])
                if not p.exists() or file_hash(p) != e["result_sha"]:
                    bad.append(e["id"])
        return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.queue")
    ap.add_argument("--root", default=str(HERE))
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("--id", required=True); a.add_argument("--spec", required=True); a.add_argument("--note", default="")
    l = sub.add_parser("list"); l.add_argument("--status")
    sub.add_parser("next"); sub.add_parser("status"); sub.add_parser("verify")
    for name in ("start",):
        p = sub.add_parser(name); p.add_argument("id")
    d = sub.add_parser("done"); d.add_argument("id"); d.add_argument("--result", required=True); d.add_argument("--note", default="")
    for name in ("fail", "reject"):
        p = sub.add_parser(name); p.add_argument("id"); p.add_argument("--note", required=True)
    args = ap.parse_args(argv)
    q = Queue(Path(args.root))
    if args.cmd == "add":
        out = q.add(args.id, json.loads(args.spec), args.note)
    elif args.cmd == "list":
        out = [{k: e[k] for k in ("id", "status", "spec_hash", "note")} for e in q.load()["experiments"].values() if not args.status or e["status"] == args.status]
    elif args.cmd == "next":
        out = q.next()
    elif args.cmd == "start":
        out = q.start(args.id)
    elif args.cmd == "done":
        out = q.done(args.id, args.result, args.note)
    elif args.cmd == "fail":
        out = q.fail(args.id, args.note)
    elif args.cmd == "reject":
        out = q.reject(args.id, args.note)
    elif args.cmd == "verify":
        out = {"mismatched_results": q.verify_results()}
    else:
        out = q.status()
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
