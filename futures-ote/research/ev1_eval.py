"""EV-1 verdict (pre-registered: research/prereg/EV-1-EVENTS.md). Applies the frozen gates to the imported QuantConnect
result (per-event CONT gross rows and control moments). Standard library only (plus the repo's own T1 calendar).

  python3 -m research.ev1_eval results/ev1/runs_EV1.json [--out results/ev1/verdict.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .account import summarize
from .trades import Trade

NY = ZoneInfo("America/New_York")
HOR = ("H30", "H120", "EOD")
MINS = {"H30": 30, "H120": 120, "EOD": None}
COST = {"B": 1.48 + 2 * 1 * 0.25 * 2.0, "S": 1.48 + 2 * 2 * 0.25 * 2.0}      # $2.48 / $3.48 per round turn
SPLIT = date(2023, 1, 1)
WSTART, WEND = date(2019, 5, 7), date(2025, 8, 31)
ZI, ZC = 2.39, 1.96


def _mt(xs):
    n = len(xs)
    if n < 2:
        return {"n": n, "mean": round(xs[0], 2) if xs else None, "t": None}
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return {"n": n, "mean": round(m, 3), "t": round(m / (sd / math.sqrt(n)), 3) if sd > 0 else None}


def events(run: dict):
    """Rows -> [(release datetime NY, type, sign, {h: g})], release time taken from the primary-source calendar."""
    from amd.ev import ev_calendar
    cal = {}
    for t, ty in ev_calendar():
        cal.setdefault((t.date(), ty), t)
    out, d = [], date.fromisoformat(run["d0"])
    for i, r in enumerate(run["rows"].split(";")):
        ty, dd, sg, *g = r.split(",")
        d = d + timedelta(days=int(dd)) if i else d
        t = cal[(d, ty)]
        out.append((t, ty, int(sg), dict(zip(HOR, map(float, g)))))
    if len(out) != run["n"]:
        raise SystemExit(f"row count {len(out)} != n {run['n']}")
    return out


def _exit(t: datetime, h: str) -> datetime:
    en = t + timedelta(minutes=5)
    eod = datetime(t.year, t.month, t.day, 15, 59)
    m = MINS[h]
    return eod if m is None or en + timedelta(minutes=m) > eod else en + timedelta(minutes=m)


def info(evs, ctl):
    out = {}
    for h in HOR:
        g = [e[3][h] for e in evs]
        base = _mt(g)
        cm = {}
        for c in ("0830", "1400"):
            n, s, ss = ctl[f"{c}|{h}"]
            mu = s / n
            cm[c] = (n, mu, (ss - n * mu * mu) / (n - 1))
        clock = lambda t: "0830" if t.hour < 12 else "1400"
        w = {c: sum(1 for e in evs if clock(e[0]) == c) / len(evs) for c in cm}
        mc = sum(w[c] * cm[c][1] for c in cm)
        ve = sum((x - sum(g) / len(g)) ** 2 for x in g) / (len(g) - 1)
        se = math.sqrt(ve / len(g) + sum(w[c] ** 2 * cm[c][2] / cm[c][0] for c in cm))
        diff = sum(g) / len(g) - mc
        tc = diff / se if se > 0 else None
        i1 = base["t"] is not None and abs(base["t"]) > ZI
        i2 = tc is not None and abs(tc) > ZC and (diff > 0) == (base["mean"] > 0)
        by = {ty: _mt([e[3][h] for e in evs if e[1] == ty]) for ty in "CEFM"}
        out[h] = {"cont_gross": base, "control": {c: {"n": cm[c][0], "mean": round(cm[c][1], 3)} for c in cm},
                  "diff_vs_control": round(diff, 3), "t_vs_control": round(tc, 3) if tc is not None else None,
                  "I1": i1, "I2": i2, "informative": i1 and i2, "by_type_info_only": by,
                  "train": _mt([e[3][h] for e in evs if e[0].date() < SPLIT]),
                  "val": _mt([e[3][h] for e in evs if e[0].date() >= SPLIT])}
    return out


def trades(evs, h, d, sc):
    """1-MNQ trades in direction d (+1 CONT, -1 REV); a later event is skipped while a trade is still open."""
    out, busy = [], None
    for t, ty, sg, g in sorted(evs):
        en, ex = t + timedelta(minutes=5), _exit(t, h)
        if busy is not None and en < busy:
            continue
        busy = ex
        gross = d * g[h]
        out.append(Trade("EV1", en.replace(tzinfo=NY), ex.replace(tzinfo=NY), gross - COST[sc], gross, COST[sc],
                         "long" if d * sg > 0 else "short"))
    return out


def econ(evs, h):
    tr_mean = sum(e[3][h] for e in evs if e[0].date() < SPLIT)
    d = 1 if tr_mean > 0 else -1
    r = {"direction": "CONT" if d > 0 else "REV"}
    for sc in ("B", "S"):
        tt = trades(evs, h, d, sc)
        tr = [x for x in tt if x.entry.date() < SPLIT]
        va = [x for x in tt if x.entry.date() >= SPLIT]
        r[sc] = {"full": summarize(tt, WSTART, WEND), "train": _mt([x.net for x in tr]), "val": _mt([x.net for x in va]),
                 "skipped_overlap": len(evs) - len(tt)}
    b, s = r["B"], r["S"]
    pf = b["full"]["profit_factor"]
    r["E1"] = (b["val"]["mean"] or 0) > 0 and (b["val"]["t"] or 0) >= 2.0
    r["E2"] = (b["train"]["mean"] or 0) > 0
    r["E3"] = pf is not None and pf >= 1.1 and b["full"]["trades"] >= 100
    r["E4"] = (s["val"]["mean"] or 0) > 0
    return r


def verdict(run: dict) -> dict:
    evs = events(run)
    inf = info(evs, run["ctl"])
    out = {"n_events": len(evs), "diag": run["diag"], "info": inf, "econ": {}}
    passed = []
    for h in HOR:
        e = econ(evs, h)
        e["eligible"] = inf[h]["informative"]
        e["pass"] = e["eligible"] and all(e[k] for k in ("E1", "E2", "E3", "E4"))
        out["econ"][h] = e
        if e["pass"]:
            passed.append(h)
    out["verdict"] = ("DEVELOPMENT SIGNAL (needs prospective validation after 2026-09-01): " + ", ".join(passed)) if passed \
        else "FAILED: no horizon passes the information gate and E1-E4"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.ev1_eval")
    ap.add_argument("runs")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    with open(a.runs) as f:
        runs = json.load(f)
    run = runs.get("EV:EV1", runs)
    v = verdict(run)
    s = json.dumps(v, indent=1, default=str)
    if a.out:
        with open(a.out, "w") as f:
            f.write(s + "\n")
    print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
