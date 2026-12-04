"""EV-1 event-conditioned price discovery around Tier 1 US releases (pre-registration research/prereg/EV-1-EVENTS.md).

Events: the primary-source calendar mffu/t1_calendar.py (CPI and Employment Situation 08:30, FOMC statements and FOMC
minutes, mostly 14:00, New York). No consensus forecast is available from a free authorised source, so the surprise is
proxied by the market's own first reaction: R0 = close of the bar ending release + 5 min minus close of the bar ending at
the release (minute bars stamped at their START time). Nothing revised or published later is used.

For every event with sign(R0) != 0 a hypothetical 1-MNQ trade in the CONTINUATION direction (side = sign(R0)) is opened
at the open of the bar starting release + 5 min (outside the MFFU T1 window of +/- 2 min) and closed at the open of the
bar starting entry + h minutes, h in H30 / H120, or at the close of the 15:59 bar (EOD); H120 is capped at EOD. The
REVERSAL trade is the same trade with the opposite side; both are evaluated locally from the exported mid-free gross:
  g = side * (exit open - entry open) * point value   (no slippage, no commission; costs are applied locally)
Control: every RTH day of the window with NO T1 event gets pseudo-events at 08:30 and 14:00 with the same rule; only
summary moments (n, sum, sum of squares of g, per clock time and horizon) are exported.
Export: per event 'type,days since previous event,sign,g_H30,g_H120,g_EOD' ($, rounded to 0.5) — our own hypothetical
trade results; no price, return size or volume of any bar is exported."""
from __future__ import annotations

import bisect as _bisect
import datetime as _dt
from typing import Dict, List, Optional, Tuple

EV_H = (("H30", 30), ("H120", 120), ("EOD", None))
EV_TYPES = {"CPI": "C", "EMP": "E", "FOMC": "F", "MIN": "M"}
EV_LAST = 15 * 60 + 59
EV_PV = 2.0


def _evm(t) -> int:
    return t.hour * 60 + t.minute


def _naive(t):
    """New York wall time without tzinfo (bars and calendar may be aware or naive)."""
    if getattr(t, "tzinfo", None) is not None:
        try:
            from zoneinfo import ZoneInfo
            t = t.astimezone(ZoneInfo("America/New_York"))
        except Exception:
            pass
        t = t.replace(tzinfo=None)
    return _dt.datetime(t.year, t.month, t.day, t.hour, t.minute)


def ev_type(label: str) -> Optional[str]:
    u = label.upper()
    if "MINUTE" in u:
        return "M"
    if "FOMC" in u or "STATEMENT" in u:
        return "F"
    if "CPI" in u:
        return "C"
    if "EMPLOY" in u or "PAYROLL" in u or "NFP" in u:
        return "E"
    return None


def ev_calendar() -> List[Tuple[_dt.datetime, str]]:
    try:
        from mffu.t1_calendar import events as _ev
    except ImportError:                                  # cloud bundle
        from mffu_t1_calendar import events as _ev
    out = {}
    for t0, lab in _ev("official"):                      # primary-source release times only
        t = _naive(t0)
        ty = ev_type(str(lab))
        if ty is not None:
            out.setdefault(t, ty)
    return sorted(out.items())


def ev_trade(T, O, C, lo, hi, rel: _dt.datetime):
    """(side, {h: g$}) for a release at New York time rel, or None if the bars needed are missing in [lo, hi)."""
    def first_at(t, a=lo):
        k = _bisect.bisect_left(T, t, a, hi)
        return k if k < hi else None
    kp = first_at(rel - _dt.timedelta(minutes=1))           # bar starting rel-1 (its close = price at the release)
    if kp is None or T[kp] != rel - _dt.timedelta(minutes=1):
        return None
    kr = first_at(rel + _dt.timedelta(minutes=4), kp)       # bar starting rel+4 (its close = price at rel+5)
    if kr is None or T[kr] != rel + _dt.timedelta(minutes=4):
        return None
    side = (C[kr] > C[kp]) - (C[kr] < C[kp])
    if side == 0:
        return 0, None
    ke = kr + 1
    if ke >= hi or T[ke] != rel + _dt.timedelta(minutes=5):
        return None
    d = T[ke].date()
    keod = first_at(_dt.datetime(d.year, d.month, d.day, EV_LAST // 60, EV_LAST % 60), ke)
    if keod is not None and T[keod] != _dt.datetime(d.year, d.month, d.day, EV_LAST // 60, EV_LAST % 60):
        keod = None
    if keod is None or _evm(T[ke]) >= EV_LAST:
        return None
    g = {}
    for hn, h in EV_H:
        if h is None or _evm(T[ke]) + h > EV_LAST:
            g[hn] = side * (C[keod] - O[ke]) * EV_PV
            continue
        kx = first_at(T[ke] + _dt.timedelta(minutes=h), ke)
        if kx is None or kx > keod:
            return None
        g[hn] = side * (O[kx] - O[ke]) * EV_PV
    return side, g


def _naive_bars(T):
    return [_naive(t) for t in T]


class EVJob:
    """mode=amd job 'EV:EV1' (one job: events and controls, development period only)."""

    def __init__(self, item: str):
        if item != "EV:EV1":
            raise ValueError(f"unknown EV job {item}")
        self.name = item
        self.cal = ev_calendar()
        self.rows: List[Tuple[_dt.datetime, str, int, Dict[str, float]]] = []
        self.diag = {"events_in_window": 0, "flat_r0": 0, "missing_bars": 0}
        self.ctl: Dict[str, List[float]] = {}
        self.seen_days = set()

    def segment(self, bars, seg, lo, hi, st, bar_at):
        try:
            from ote_engine.replay import window
        except ImportError:
            from ote_replay import window
        w = window(seg, lo, hi)
        if w is None:
            return
        T = _naive_bars(bars["t"])
        O, C = bars["o"], bars["c"]
        a, b = _naive(w[0]), _naive(w[1])
        i0, i1 = _bisect.bisect_left(T, a), _bisect.bisect_left(T, b)
        evd = {t.date() for t, _ in self.cal}
        for t, ty in self.cal:
            if not (a <= t - _dt.timedelta(minutes=1) and t + _dt.timedelta(minutes=6) < b):
                continue
            self.diag["events_in_window"] += 1
            r = ev_trade(T, O, C, i0, i1, t)
            if r is None:
                self.diag["missing_bars"] += 1
            elif r[1] is None:
                self.diag["flat_r0"] += 1
            else:
                self.rows.append((t, ty, r[0], r[1]))
        days = sorted({T[k].date() for k in range(i0, i1) if _evm(T[k]) == 9 * 60 + 30})
        for d in days:
            if d in evd or d in self.seen_days:
                continue
            self.seen_days.add(d)
            for hm in ((8, 30), (14, 0)):
                rel = _dt.datetime(d.year, d.month, d.day, *hm)
                r = ev_trade(T, O, C, i0, i1, rel)
                if r is None or r[1] is None:
                    continue
                for hn, gv in r[1].items():
                    m = self.ctl.setdefault(f"{hm[0]:02d}{hm[1]:02d}|{hn}", [0, 0.0, 0.0])
                    m[0] += 1
                    m[1] += gv
                    m[2] += gv * gv

    def result(self, hold_start):
        rows = sorted(self.rows)
        out, prev = [], None
        for t, ty, side, g in rows:
            dd = (t.date() - prev).days if prev else 0
            prev = t.date()
            out.append(",".join([ty, str(dd), str(side)] + [f"{round(g[h] * 2) / 2:g}" for h, _ in EV_H]))
        return {"d0": str(rows[0][0].date()) if rows else None, "n": len(rows), "diag": self.diag,
                "cols": "type,days since previous event,sign(R0),g_H30,g_H120,g_EOD ($, continuation side, no costs)",
                "rows": ";".join(out),
                "ctl": {k: [v[0], round(v[1], 1), round(v[2], 1)] for k, v in sorted(self.ctl.items())}}
