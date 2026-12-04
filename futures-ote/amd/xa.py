"""FC-2A cross-asset information store (runs INSIDE QuantConnect; nothing here is ever logged or exported).

main.py (parameter xa=ES,RTY,YM,ZN,VX,6E,GC,CL,VIX; mode=amd, period=dev only) feeds every genuine (non fill-forward)
minute bar of each auxiliary root's INDIVIDUAL contracts (futures) or of the cash index (VIX, expiry "IDX") to xa_bar.

Per root, session day (New York date of the bar END) and contract, only what a 10:00 decision may use plus the
same-day closes needed for the next day's overnight return:
  o      open of the first bar ending 09:31..09:35 (the 09:30 price; a later bar is stale and gives None)
  h, l   high / low of the bars ending 09:31..10:00 (opening range)
  c[mm]  close of the latest bar ending within [mm - 5, mm] minutes, mm in XA_CHK (10:00, 10:30, 16:00); a price older
         than 5 minutes is never used
  v      volume of the bars ending 09:31..16:00 (roll choice only)
Roll: the contract used on a day is the one with the largest volume on the PREVIOUS stored session that also has data
today (causal). The overnight return uses the SAME contract's previous 16:00 close (within 5 stored sessions).
"""
from __future__ import annotations

import bisect
import math

XA: dict = {}
XA_ROOTS: list = []
XA_META: dict = {"missing": []}
XA_CHK = (600, 630, 960)
_XS: dict = {}
_XR: dict = {}


def xa_bar(root, expiry, t_end, o, h, l, c, v):
    """t_end: bar END time in New York time."""
    mm = t_end.hour * 60 + t_end.minute
    if mm < 571 or mm > 960:
        return
    day = XA.setdefault(root, {}).setdefault(str(t_end.date()), {})
    if not day:
        _XS.pop(root, None)
    rec = day.get(expiry)
    if rec is None:
        rec = day[expiry] = {"o": None, "h": None, "l": None, "c": {}, "v": 0.0, "f": mm}
    if rec["o"] is None and rec["f"] <= 575 and mm <= 575:
        rec["o"] = o
    if mm <= 600:
        rec["h"] = h if rec["h"] is None else max(rec["h"], h)
        rec["l"] = l if rec["l"] is None else min(rec["l"], l)
    rec["v"] += v or 0.0
    for k in XA_CHK:
        if k - 5 <= mm <= k:
            rec["c"][k] = c


def _keys(root):
    s = _XS.get(root)
    if s is None:
        ks = sorted(XA.get(root) or {})
        s = _XS[root] = (ks, {k: i for i, k in enumerate(ks)})
    return s


def _front(root, day):
    D = XA[root]
    ks, ix = _keys(root)
    i = ix.get(day)
    if not i:
        return None, None
    prev, today = D[ks[i - 1]], D[day]
    c = [e for e in sorted(prev, key=lambda e: (-prev[e]["v"], e)) if e in today]
    return (c[0], today[c[0]]) if c else (None, None)


def _raw(root, day):
    """(overnight log return, opening-range log return to 10:00, 10:00 location in the opening range, previous day's
    09:30 -> 16:00 log return), each None when missing or stale. Uses day `day` up to 10:00 and earlier days only."""
    key = (root, day)
    if key in _XR:
        return _XR[key]
    out = None
    D = XA.get(root)
    if D and day in D:
        e, r = _front(root, day)
        if r is not None and r["o"] and 600 in r["c"]:
            ks, ix = _keys(root)
            pc = po = None
            for k in reversed(ks[max(0, ix[day] - 5):ix[day]]):
                q = D[k].get(e)
                if q is not None and 960 in q["c"]:
                    pc, po = q["c"][960], q["o"]
                    break
            on = math.log(r["o"] / pc) if pc else None
            orr = math.log(r["c"][600] / r["o"])
            loc = (r["c"][600] - r["l"]) / (r["h"] - r["l"]) if r["h"] is not None and r["h"] > r["l"] else None
            prd = math.log(pc / po) if pc and po else None
            out = (on, orr, loc, prd)
    _XR[key] = out
    return out


def xa_root(root, day, look=20, need=10):
    """Normalised (overnight, opening, location, previous-day) for `root` on `day` (an ISO date string). Returns are
    divided by the mean absolute value of the same quantity over the previous `look` stored sessions (>= `need`
    observations); location is raw. None where missing."""
    if root not in XA:
        return (None, None, None, None)
    r = _raw(root, day)
    if r is None:
        return (None, None, None, None)
    ks, ix = _keys(root)
    i = bisect.bisect_left(ks, day)
    hist = [h for h in (_raw(root, k) for k in ks[max(0, i - look):i]) if h is not None]
    out = []
    for j in range(4):
        if j == 2:
            out.append(r[2])
            continue
        vals = [abs(h[j]) for h in hist if h[j] is not None]
        s = sum(vals) / len(vals) if len(vals) >= need else 0.0
        out.append(r[j] / s if r[j] is not None and s > 0 else None)
    return tuple(out)


def xa_cov(days):
    """Coverage counts (no market data) for the session dates `days`: per root, sessions with a raw record and with
    every normalised return available."""
    dg = {"cov_days": len(days)}
    for root in XA_ROOTS:
        dg[f"cov_{root}_raw"] = sum(1 for d in days if root in XA and _raw(root, d) is not None)
        dg[f"cov_{root}_ok"] = sum(1 for d in days if None not in xa_root(root, d)[:2])
    for root in XA_META["missing"]:
        dg[f"miss_{root}"] = 1
    return dg


def xa_reset():
    XA.clear(); _XS.clear(); _XR.clear(); XA_META["missing"] = []
