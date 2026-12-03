"""ALPHA TERMINAL — NB-1 exit research (batch R5). SIMULATED only; NB-1 itself (amd/ext.py) is not modified.

Entries are IDENTICAL to frozen NB-1 (same band, same :00/:30 checks 10:00-15:30, same next-bar fills); only the exit
changes. One hypothesis per variant, each motivated by the NB-1 diagnosis (N:DIAG):
  X:NOISE:X1  volatility trailing stop: resting stop at best price - 1.0 x the entry's sigma move (open x sigma), intrabar
  X:NOISE:X2  exit checks every 15 minutes instead of 30 (entries unchanged)
  X:NOISE:X3  time stop: at a check >= 60 minutes after entry, exit if the trade is not in profit
  X:NOISE:X4  break-even: once the trade is +1 sigma move in profit, resting stop at entry + 2 ticks
  X:NOISE:X5  VWAP-only trailing exit (the band is ignored for exits)
  X:NOISE:I5 / I15  decision interval research: entry AND exit checks every 5 / 15 minutes (10:00-15:30), band unchanged
  X:NOISE:D2  ENTRY filter (pre-registered from the DS day-level study): new entries / reversals only when |close - open|
              at the check is >= 2.0 x the noise sigma move (open x sigma); exits unchanged
  X:NOISE:L1030  NB-1 with entries only at checks >= 10:30 (fair baseline for R1)
  X:NOISE:R1  L1030 + relative strength: MNQ move from open in sigma minus the mean of MES/M2K/MYM (each in its own
              sigma, same check, stale > 5 min = no entry), signed by the trade side, must be >= 0.5 (pre-registered)
  X:NOISE:X6  2 contracts: contract A takes profit at +1 sigma move (limit), contract B keeps the NB-1 exit (runner)
Fills: market exits at the next bar open + slippage; resting stops intrabar, adverse first; limits need a 1-tick trade-through.
"""
from __future__ import annotations

from typing import Dict, List

try:
    from .ext import _Sim, _days, _mod
except ImportError:                                      # cloud bundle
    from .core import _Sim, _days, _mod


def run_noise_exit(bars, ex, lo, hi, mode, look=14):
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    sim = _Sim(ex)
    tick = ex.tick
    hist: List[Dict[int, float]] = []
    prev_close = None
    every = 15 if mode == "X2" else 30
    cand = [0, 0]                                        # R1: entry candidates, candidates blocked by missing aux data
    ev_in = {"I5": 5, "I15": 15}.get(mode, 30)               # decision interval research: entries AND exits every ev_in min
    every = ev_in if mode in ("I5", "I15") else every
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and prev_close is not None:
            sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-look:]) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending, s_now = None, 0.0
            for k in range(a, b + 1):
                if pending is not None:
                    side = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], "REV" if side else "TRAIL")
                    if side and sim.pos is None:
                        ub, lb = max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now)
                        sim.enter(k, T[k], side, O[k], None, None)
                        p = sim.pos
                        p.init_stop = ub if side > 0 else lb
                        p.sg, p.best = max(op * s_now, 4 * tick), p.entry
                    pending = None
                    if sim.pos is not None:
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                elif sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                p = sim.pos
                if p is not None:                        # resting-stop management after the bar (active next bar)
                    r = p.side
                    p.best = max(p.best, H[k]) if r > 0 else min(p.best, L[k])
                    ns = None
                    if mode == "X1":
                        ns = p.best - r * p.sg
                    elif mode == "X4" and r * (p.best - p.entry) >= p.sg:
                        ns = p.entry + r * 2 * tick
                    if ns is not None:
                        ns = round(ns / tick) * tick
                        if p._stop is None or r * (ns - p._stop) > 0:
                            if r * (C[k] - ns) > 0:
                                p._stop = ns
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                mm = _mod(T[k]) + 1
                if k == b:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], C[k], "EOD")
                    break
                entry_check = mm % ev_in == 0 and 10 * 60 <= mm <= 15 * 60 + 30
                exit_check = mm % every == 0 and 10 * 60 <= mm <= 15 * 60 + 30
                if entry_check or exit_check:
                    s_now = sig.get(mm, 0.0)
                    ub, lb = max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now)
                    c = C[k]
                    want = (1 if c > ub else -1 if c < lb else 0) if entry_check else 0
                    if mode == "D2" and abs(c - op) < 2.0 * op * s_now:
                        want = 0                         # D2: enter only when the move from the open is >= 2 noise sigmas
                    if mode in ("R1", "L1030") and want and mm < 630:
                        want = 0                         # R1 / L1030: no entries before the 10:30 check
                    if mode == "R1" and want:            # R1: MNQ must lead the other indices by >= 0.5 sigma (signed)
                        try:
                            from .model import AUX_ROOTS, aux_disp
                        except ImportError:
                            from amd_model import AUX_ROOTS, aux_disp
                        ds = [aux_disp(r_, str(d), mm) for r_ in AUX_ROOTS]
                        cand[0] += 1
                        cand[1] += any(x is None for x in ds)
                        if not AUX_ROOTS or any(x is None for x in ds) or s_now <= 0 or \
                                want * ((c / op - 1.0) / s_now - sum(ds) / len(ds)) < 0.5:
                            want = 0
                    if sim.pos is not None:
                        p = sim.pos
                        trail = (vwap if mode == "X5" else max(ub, vwap)) if p.side > 0 else (vwap if mode == "X5" else min(lb, vwap))
                        if want == -p.side:
                            pending = want
                        elif p.side * (c - trail) < 0:
                            pending = 0
                        elif mode == "X3" and k - p.entry_bar >= 59 and p.side * (c - p.entry) <= 0:
                            pending = 0
                    elif want:
                        pending = want
        hist.append(moves)
        prev_close = C[b]
    trades = sim.closed
    if mode == "X6":
        trades = trades + [_leg_a(bars, ex, x) for x in trades if getattr(x, "sg", None)]
    if mode == "R1":
        return trades, {"exit_trades": len(trades), "r1_candidates": cand[0], "r1_aux_missing": cand[1]}
    return trades, {"exit_trades": len(trades)}


def _leg_a(bars, ex, x):
    """Second contract of X6: same entry as the runner, limit target at +1 sigma move, otherwise the runner's exit."""
    import copy
    H, L, O = bars["h"], bars["l"], bars["o"]
    y = copy.copy(x)
    tp = round((x.entry + x.side * x.sg) / ex.tick) * ex.tick
    thr = ex.limit_through_ticks * ex.tick
    for k in range(x.entry_bar, x.exit_bar + 1):
        if (x.side > 0 and H[k] >= tp + thr) or (x.side < 0 and L[k] <= tp - thr):
            if k == x.exit_bar and x.reason == "STOP":
                break                                    # same-bar stop and target: adverse first
            y.exit_bar, y.exit_time, y.exit, y.reason = k, bars["t"][k], tp if k == x.entry_bar else (max(tp, O[k]) if x.side > 0 else min(tp, O[k])), "TP1"
            y.gross = x.side * (y.exit - x.entry) * ex.point_value
            y.net = y.gross - x.commission
            y.mfe_points = min(x.mfe_points, abs(y.exit - x.entry))
            return y
    return y
