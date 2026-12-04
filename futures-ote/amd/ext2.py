"""ALPHA TERMINAL — research batch R2 (2026-12-02): NB-1 regime tests, ORB drawdown tests, new public strategies.

SIMULATED research only. This module never edits the frozen NB-1 code in amd/ext.py: every item that ext.py already
knows is delegated to ext.parse / ext.run unchanged; new items are implemented here as separate functions.

Pre-registered items (one test each, counted in the multiple-testing ledger):
  X:NOISE:G   NB-1 with a volatility gate: no NEW entry when the noise band sigma at the check minute is below 0.394 %
              (the lowest-tercile cut-off measured on the 2019-2022 train half in NB-FT1). Exits unchanged.
  X:NOISE:T   NB-1 without entries in the direction of the previous RTH session (prev close vs prev open); NB-FT1 showed
              "against yesterday" trades earned more in both halves.
  X:ORBB30:10:W  ORB breakout, but skip the day when the 30-minute range / open is above 1.5 x the median of the
              previous 20 sessions' range / open (large ranges = large stop distance = the drawdown source).
  X:ORBB30:10:M  ORB breakout with the stop at the range midpoint instead of the far side (half the risk).
  X:IMOM:G    Market intraday momentum, Gao, Han, Li & Zhou (2018, JFE 129(2)): sign of the return from the previous
              RTH close to 10:00 -> position from the 15:30 bar open to the 15:59 bar close.
  X:IMOM:B    Baltussen, Da, Lammers & Martens (2021, JFE): sign of the return from the previous close to 15:30
              -> same 15:30-16:00 holding window. Replicated on 60+ futures 1974-2020.
  X:COOC      Overnight-intraday reversal: fade the overnight gap -- position = -sign(open / previous close - 1)
              from the 09:30 bar open to the 15:59 bar close.
All: 1 MNQ, market fills at bar opens with the cost model's slippage, flat by the 15:59 bar close.
"""
from __future__ import annotations

from typing import Any, Dict, List

try:
    from .ext import _Sim, _days, _mod, XJob, parse as _parse0, run as _run0, RTH_OPEN
except ImportError:                                      # cloud bundle: amd/ext.py is merged into amd_core.py
    from .core import _Sim, _days, _mod, XJob, parse as _parse0, run as _run0, RTH_OPEN

SIGMA_GATE = 0.00394


def run_noise_x(bars, ex, lo, hi, gate=0.0, no_trend=False, look=14):
    """Copy of the frozen ext.run_noise (protective=False) with two optional entry filters; exits identical."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {"gated": 0}
    hist: List[Dict[int, float]] = []
    prev_close = prev_open = None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and prev_close is not None:
            sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-look:]) / look for mm in moves}
            ydir = (prev_close > prev_open) - (prev_close < prev_open)
            pv_cum = vol_cum = 0.0
            pending = None
            s_now = 0.0
            for k in range(a, b + 1):
                if pending is not None:
                    side = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], "REV" if side else "TRAIL")
                    if side and sim.pos is None:
                        ub, lb = max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now)
                        sim.enter(k, T[k], side, O[k], None, None)
                        sim.pos.init_stop = ub if side > 0 else lb
                    pending = None
                    if sim.pos is not None:
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                elif sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                mm = _mod(T[k]) + 1
                if k == b:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], C[k], "EOD")
                    break
                if mm % 30 == 0 and 10 * 60 <= mm <= 15 * 60 + 30:
                    s_now = sig.get(mm, 0.0)
                    ub, lb = max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now)
                    c = C[k]
                    want = 1 if c > ub else -1 if c < lb else 0
                    if want and ((s_now < gate) or (no_trend and want == ydir)):
                        diag["gated"] += 1
                        want_new = 0
                    else:
                        want_new = want
                    if sim.pos is not None:
                        p = sim.pos
                        trail = max(ub, vwap) if p.side > 0 else min(lb, vwap)
                        if want == -p.side:                 # reversal: exit always; re-entry only if allowed
                            pending = want_new
                        elif p.side * (c - trail) < 0:
                            pending = 0
                    elif want_new:
                        pending = want_new
        hist.append(moves)
        prev_close, prev_open = C[b], op
    return sim.closed, diag


def run_orb_x(bars, ex, lo, hi, m=30, k_tp=10.0, width_cap=0.0, mid_stop=False, look=20, no_trend=False):
    """ORB range breakout (as ext.run_orb with brk=True) plus an optional range-width filter or a midpoint stop."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    sim, tick = _Sim(ex), ex.tick
    diag = {"wide": 0}
    widths: List[float] = []
    yd = 0
    for d, a, b in _days(T, 0, hi):
        yd0, yd = yd, (C[b] > O[a]) - (C[b] < O[a])          # previous RTH session direction (for no_trend)
        e = a
        while e <= b and _mod(T[e]) < RTH_OPEN + m:
            e += 1
        if e > b:
            continue
        rh, rl = max(H[a:e]), min(L[a:e])
        w = (rh - rl) / O[a]
        hist = sorted(widths[-look:])
        widths.append(w)
        if a < lo:
            continue
        if width_cap and len(hist) >= look and w > width_cap * hist[len(hist) // 2]:
            diag["wide"] += 1
            continue
        cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
        start, side = None, 0
        for k in range(e, b + 1):
            if H[k] >= rh + tick:
                side, px = 1, max(O[k], rh + tick)
            elif L[k] <= rl - tick:
                side, px = -1, min(O[k], rl - tick)
            if side and no_trend and side == yd0:
                break
            if side:
                rng = rh - rl
                if rng < 2 * cost_pts:
                    side = 0
                    break
                stop = ((rh + rl) / 2.0) if mid_stop else (rl if side > 0 else rh)
                stop = round(stop / tick) * tick
                sim.enter(k, T[k], side, px, stop, px + side * k_tp * rng)
                start = k
                break
        if start is None:
            continue
        for k in range(start, b + 1):
            if sim.pos is None:
                break
            sim.bar(k, T[k], sim.pos.entry if k == start else O[k], H[k], L[k], C[k], first=(k == start))
            if sim.pos is not None and k == b:
                sim.market_exit(k, T[k], C[k], "EOD")
    return sim.closed, diag


ON_ENTRY, ON_EXIT = {"A": 18 * 60, "B": 18 * 60, "C": 18 * 60}, {"A": 8 * 60 + 25, "B": 4 * 60, "C": 8 * 60 + 25}


def run_overnight(bars, ex, lo, hi, variant="A"):
    """ON-1 overnight drift (Boyarchenko, Larsen & Whelan 2023, RFS 'The Overnight Drift'), LONG only, 1 contract.
    Pre-registered in research/prereg/ON-1-OVERNIGHT-DRIFT.md (2026-12-03):
      A: market buy at the open of the first bar at/after 18:00 New York (Globex reopen), market sell at the open of the
         first bar at/after 08:25 the next calendar morning (before the 08:30 data releases);
      B: same entry, exit at the first bar at/after 04:00 (the paper's drift is concentrated before the European open);
      C: A, only when the preceding RTH session (09:30 open -> 15:59 close) fell (the paper's inventory channel).
    No stop (time exit only); adverse excursion is recorded per trade. A night is skipped when its exit bar is not on
    the next calendar day (weekend/holiday gaps) or falls outside the contract segment [lo, hi). Decisions use only bars
    before the entry bar (C uses the finished RTH session)."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    sim, diag = _Sim(ex), {"nights": 0, "skipped_gap": 0, "skipped_filter": 0}
    rth = {d: (a, b) for d, a, b in _days(T, 0, hi)}
    en_m, ex_m = ON_ENTRY[variant], ON_EXIT[variant]
    k, n = max(lo, 1), min(hi, len(T))
    while k < n:
        if not (_mod(T[k]) >= en_m and (_mod(T[k - 1]) < en_m or T[k - 1].date() != T[k].date())):
            k += 1
            continue
        d0 = T[k].date()
        e = k + 1
        while e < n and not (T[e].date() > d0 and _mod(T[e]) >= ex_m):
            e += 1
        if e >= n:
            break
        if (T[e].date() - d0).days != 1:
            diag["skipped_gap"] += 1
            k = e
            continue
        if variant == "C":
            s = rth.get(d0)
            if s is None or not (C[s[1]] < O[s[0]]):
                diag["skipped_filter"] += 1
                k = e
                continue
        diag["nights"] += 1
        sim.enter(k, T[k], 1, O[k], None, None)
        sim.pos.init_stop = O[k] * 0.99                  # reporting only (R multiple at 1 %); never traded
        for j in range(k, e):
            sim.bar(j, T[j], O[j], H[j], L[j], C[j], first=(j == k))
        sim.market_exit(e, T[e], O[e], "TIME")
        k = e + 1
    return sim.closed, diag


def parse_x(item: str) -> Dict[str, Any]:
    body = item[2:] if item.startswith("X:") else item
    p = body.split(":")
    if p[0] == "NOISE" and len(p) > 1 and p[1] in ("X1", "X2", "X3", "X4", "X5", "X6", "I5", "I15", "D2", "L1030", "R1"):
        return {"kind": "noise_exit", "mode": p[1]}
    if p[0] == "NOISE" and len(p) > 1 and p[1] in ("G", "T"):
        return {"kind": "noise_x", "gate": SIGMA_GATE if p[1] == "G" else 0.0, "no_trend": p[1] == "T"}
    if p[0].startswith("ORBB") and len(p) > 2 and p[2] in ("W", "M", "T", "WT"):
        return {"kind": "orb_x", "m": int(p[0][4:]), "k": float(p[1]), "w": 1.5 if "W" in p[2] else 0.0, "mid": p[2] == "M",
                "nt": "T" in p[2]}
    if p[0] == "IMOM":
        return {"kind": "imom_g" if (len(p) < 2 or p[1] == "G") else "imom_b"}
    if p[0] == "COOC":
        return {"kind": "cooc"}
    if p[0] == "ON" and len(p) > 1 and p[1] in ("A", "B", "C"):
        return {"kind": "overnight", "variant": p[1]}
    if p[0] == "PRED" and len(p) > 1 and p[1] in ("BASE", "MOM", "LOGIT", "GBM"):
        return {"kind": "pred", "model": p[1]}
    if p[0] == "FC" and len(p) > 1 and p[1] in ("BASE", "SIMPLE", "LIN", "GBM"):
        return {"kind": "fc", "model": p[1]}
    if p[0] == "FC2" and len(p) > 1 and p[1] in ("COV", "LIN", "GBM"):
        return {"kind": "fc2", "model": p[1]}
    if p[0] == "FC2C" and len(p) > 1 and p[1] in ("BASE", "CA", "RAND", "VOL"):
        return {"kind": "fc2c", "model": p[1]}
    if p[0] == "FC2B" and len(p) > 1 and p[1] in ("OT", "OTF"):
        return {"kind": "fc2b", "model": p[1]}
    if p[0] == "U" and len(p) > 1 and p[1] in ("NB", "OT", "A", "B", "C", "D", "E", "F", "G", "FH", "F0", "FI", "FR"):
        return {"kind": "unified", "pol": p[1]}
    return _parse0(item)


def run_x(bars, ex, window, cfg):
    k0 = cfg["kind"]
    if k0 not in ("noise_x", "orb_x", "imom_g", "imom_b", "cooc", "noise_exit", "overnight", "pred", "unified", "fc", "fc2", "fc2b", "fc2c"):
        return _run0(bars, ex, window, cfg)
    T = bars["t"]
    lo, hi = 0, len(T)
    if window is not None:
        lo = next((k for k, t in enumerate(T) if t >= window[0]), len(T))
        hi = next((k for k, t in enumerate(T) if t >= window[1]), len(T))
    if k0 == "noise_exit":
        try:
            from .nbexit import run_noise_exit
        except ImportError:                              # cloud bundle: amd/nbexit.py rides in amd_v2.py
            from .v2 import run_noise_exit
        tr, dg = run_noise_exit(bars, ex, lo, hi, cfg["mode"])
    elif k0 == "noise_x":
        tr, dg = run_noise_x(bars, ex, lo, hi, cfg["gate"], cfg["no_trend"])
    elif k0 == "overnight":
        tr, dg = run_overnight(bars, ex, lo, hi, cfg["variant"])
    elif k0 == "pred":
        try:
            from .pred import run_pred
        except ImportError:                              # cloud bundle: amd/pred.py rides in amd_model.py (since FC-1)
            from .model import run_pred
        tr, dg = run_pred(bars, ex, lo, hi, cfg["model"])
    elif k0 == "fc":
        try:
            from .fc import run_fc
        except ImportError:                              # cloud bundle: amd/fc.py rides in amd_v2.py
            from .v2 import run_fc
        tr, dg = run_fc(bars, ex, lo, hi, cfg["model"])
    elif k0 == "fc2":
        try:
            from .fc2 import run_fc2
        except ImportError:                              # cloud bundle: amd/fc2.py rides in amd_study.py (FC-2A)
            from .study import run_fc2
        tr, dg = run_fc2(bars, ex, lo, hi, cfg["model"])
    elif k0 == "fc2c":
        try:
            from .fc2c import run_fc2c
        except ImportError:                              # cloud bundle: amd/fc2c.py rides in amd_v2.py (FC-2C)
            from .v2 import run_fc2c
        tr, dg = run_fc2c(bars, ex, lo, hi, cfg["model"])
    elif k0 == "fc2b":
        try:
            from .fc2b import run_fc2b
        except ImportError:                              # cloud bundle: amd/fc2b.py rides in amd_model.py (FC-2B)
            from .model import run_fc2b
        tr, dg = run_fc2b(bars, ex, lo, hi, cfg["model"])
    elif k0 == "unified":
        try:
            from .unified import run_unified
        except ImportError:                              # cloud bundle: amd/unified.py rides in amd_model.py
            from .model import run_unified
        tr, dg = run_unified(bars, ex, lo, hi, cfg["pol"])
    elif k0 == "orb_x":
        tr, dg = run_orb_x(bars, ex, lo, hi, cfg["m"], cfg["k"], cfg["w"], cfg["mid"], no_trend=cfg.get("nt", False))
    else:
        try:
            from .ext3 import run_window
        except ImportError:                              # cloud bundle: amd/ext3.py rides in amd_study.py
            from .study import run_window
        tr, dg = run_window(bars, ex, lo, hi, k0)
    eq, realized, j = [], 0.0, 0
    ts = sorted(tr, key=lambda x: x.exit_bar)
    for k in range(len(T)):
        while j < len(ts) and ts[j].exit_bar <= k:
            realized += ts[j].net
            j += 1
        eq.append(realized)
    return {"trades": tr, "open": None, "eq_close": eq, "eq_low": list(eq), "diag": dg, "settings": {}, "execution": {"name": ex.name}}


class XJob2(XJob):
    """XJob for every 'X:' item: known items behave exactly as before, new R2 items run from this module."""

    def __init__(self, item: str):
        spec, _, sc = item.partition("@")
        try:
            _parse0(spec)
            super().__init__(item)
        except ValueError:
            super().__init__(f"X:ORB5@{sc or 'B'}")
        self.cfg = parse_x(spec)
        self.name = item if "@" in item else f"{item}@{self.sc}"

    def warm(self, bars, seg):
        """Holdout runs only: a segment that ends before the trading window, passed so the frozen-F HAR forecast can
        rebuild its daily-variance history exactly as in the development run. Nothing trades (lo = hi = len)."""
        if self.cfg.get("kind") == "unified" and self.cfg["pol"] in ("FH", "F0", "FI", "FR"):
            try:
                from .unified import run_unified
            except ImportError:                          # cloud bundle: amd/unified.py rides in amd_model.py
                from .model import run_unified
            n = len(bars["t"])
            run_unified(bars, self.ex, n, n, self.cfg["pol"])

    def segment(self, bars, seg, lo, hi, st, bar_at):
        try:
            from ote_engine.replay import window
        except ImportError:
            from ote_replay import window
        w = window(seg, lo, hi)
        if w is not None:
            self.acc.add(run_x(bars, self.ex, w, self.cfg), bars["t"], w[0], w[1], seg["symbol"])

