"""ALPHA TERMINAL — independently re-implemented PUBLIC strategies (external research, 2026-12-02). SIMULATED only.

Separate from the AMD strategy and from OTE. Only rules that are publicly disclosed are implemented; nothing
proprietary is guessed. One MNQ contract, MFFU costs (commission per side, 1-tick market / stop slippage, limit
targets need a 1-tick trade-through), adverse-first inside a bar, every position flat before 16:10 New York.

ORB  Zarattini & Aziz (2023), "Can Day Trading Really Be Profitable?" (SSRN 4416622), as replicated by others:
     the first m-minute candle of the 09:30 cash session sets direction (close > open long, < short, = none);
     market entry at the open of the next bar; stop at the other side of that candle; target 10R; otherwise exit at
     the 15:59 bar close.                                                            item  X:ORB<m>        m = 5, 15, 30
ORBB classic breakout of the first m-minute range: stop entry 1 tick beyond the range high / low after it closes,
     first breakout only, stop at the other side, target k x range (k = 2 or 10), else 15:59 close.
                                                                                     item  X:ORBB<m>[:k]
NOISE Zarattini, Aziz & Barbon (2024), "Beat the Market" (SSRN 4824172), adapted from SPY to MNQ: noise area per
     minute of day = mean |close / open - 1| over the previous 14 sessions; upper = max(open, previous close) x (1 + s),
     lower = min(open, previous close) x (1 - s); checked at HH:00 / HH:30 from 10:00 to 15:30 on the bar close; long
     above, short below (reversals allowed); trailing exit when the check close falls back through max(upper, VWAP)
     (long) / min(lower, VWAP) (short); market fills at the next bar open; flat at 15:59. The paper sizes by volatility;
     here it is 1 contract.                                                          item  X:NOISE
     X:NOISE:S adds a protective stop at the noise boundary that is also checked inside every bar.
NOISE:V  the original authors' published Python (concretumgroup.com, 2024): entry needs the check close beyond the band
     AND on the same side of VWAP; the position is closed at the next check whose signal is no longer on (no intrabar
     stop, no trailing level); flat at 15:59.                                        item  X:NOISE:V
CHUK the frozen executable rule of Chuk (2026), "Noise-band Intraday Momentum in Nasdaq-100 Futures" (SSRN 7609644),
     Table 1: same band; entry checks only at :00 / :30, 10:00-15:30, long if close > upper and > VWAP (short mirrored),
     filled at the next bar open; a RESTING trailing stop at the band or VWAP, whichever is closer to price, recomputed at
     every 5-minute bar close and active from the next bar (intrabar fills); flat at 15:55; one MNQ. The paper runs on
     5-minute bars and charges $2 per round trip with no slippage; here it runs on 1-minute bars with the stop updated
     on 5-minute boundaries. Its ORB conflict lock is not modelled (no ORB position here).  item  X:CHUK
Cost scenarios: @B ($0.74/side + 1 tick on market and stop fills), @S, @X (amd/model.py), @C (paper: $1.00/side,
     no slippage), @P (paper costs + 4 ticks = 1 index point on every stop fill, the paper's stress test).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from ote_engine.strategy import Trade

RTH_OPEN, LAST = 9 * 60 + 30, 15 * 60 + 59


def _mod(t) -> int:
    return t.hour * 60 + t.minute


class _Sim:
    """Minimal one-position simulator: market fills at a given price + 1 tick slippage, stop fills (gap aware) with slip,
    targets need a 1-tick trade-through, stop checked before target inside a bar (adverse first)."""

    def __init__(self, ex):
        self.ex, self.pos, self.closed = ex, None, []

    def enter(self, k, t, side, px, stop, tp):
        tick = self.ex.tick
        self.pos = Trade(side=side, qty=1.0, entry_bar=k, entry_time=t, entry=px + side * tick * self.ex.stop_slip_ticks,
                         init_stop=stop if stop is not None else px, tp2=tp if tp is not None else math.nan)
        self.pos._stop, self.pos._tp = stop, tp

    def bar(self, k, t, o, h, l, c, first=False):
        """Process bar k for an open position. first=True: the position was entered at this bar's open."""
        p = self.pos
        if p is None:
            return
        tick, slip = self.ex.tick, self.ex.stop_slip_ticks * self.ex.tick
        thr = self.ex.limit_through_ticks * tick
        s, tp = p._stop, p._tp
        p.mae_points = max(p.mae_points, (p.entry - l) if p.side > 0 else (h - p.entry))
        if s is not None:
            if p.side > 0 and (l <= s):
                return self._close(k, t, (min(o, s) if not first else s) - slip, "STOP", slip)
            if p.side < 0 and (h >= s):
                return self._close(k, t, (max(o, s) if not first else s) + slip, "STOP", slip)
        p.mfe_points = max(p.mfe_points, (h - p.entry) if p.side > 0 else (p.entry - l))
        if tp is not None:
            if p.side > 0 and h >= tp + thr:
                return self._close(k, t, max(tp, o) if not first else tp, "TP", 0.0)
            if p.side < 0 and l <= tp - thr:
                return self._close(k, t, min(tp, o) if not first else tp, "TP", 0.0)

    def market_exit(self, k, t, px, kind):
        if self.pos is not None:
            slip = self.ex.stop_slip_ticks * self.ex.tick
            self._close(k, t, px - self.pos.side * slip, kind, slip)

    def _close(self, k, t, px, kind, slip):
        p = self.pos
        p.exit_bar, p.exit_time, p.exit, p.reason = k, t, px, kind
        pv = self.ex.point_value
        p.gross = p.side * (px - p.entry) * pv
        p.commission = 2 * self.ex.commission_per_side
        p.slippage_usd = slip * pv
        p.net = p.gross - p.commission
        risk = abs(p.entry - p.init_stop)
        p.risk_usd = risk * pv
        p.r_multiple = p.side * (px - p.entry) / risk if risk > 0 else 0.0
        p.meta = getattr(p, "meta", {})
        self.closed.append(p)
        self.pos = None


def _days(T, lo, hi):
    """Index ranges of RTH sessions (09:30..15:59 New York) fully inside [lo, hi)."""
    out, cur = [], None
    for k in range(lo, hi):
        m = _mod(T[k])
        if RTH_OPEN <= m <= LAST:
            d = T[k].date()
            if cur is None or cur[0] != d:
                if cur is not None:
                    out.append(cur)
                cur = [d, k, k]
            else:
                cur[2] = k
    if cur is not None:
        out.append(cur)
    return [c for c in out if _mod(T[c[1]]) == RTH_OPEN and _mod(T[c[2]]) >= LAST - 1]


def run_orb(bars, ex, lo, hi, m=5, brk=False, k_tp=10.0):
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    sim, tick = _Sim(ex), ex.tick
    diag = {"days": 0, "doji": 0, "no_break": 0, "tiny": 0}
    for d, a, b in _days(T, lo, hi):
        diag["days"] += 1
        e = a
        while e <= b and _mod(T[e]) < RTH_OPEN + m:
            e += 1
        if e > b:
            continue
        ro, rh, rl, rc = O[a], max(H[a:e]), min(L[a:e]), C[e - 1]
        cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
        if not brk:
            side = 1 if rc > ro else -1 if rc < ro else 0
            if side == 0:
                diag["doji"] += 1
                continue
            stop = rl if side > 0 else rh
            risk = side * (O[e] - stop)
            if risk < 2 * cost_pts:
                diag["tiny"] += 1
                continue
            sim.enter(e, T[e], side, O[e], stop, O[e] + side * k_tp * risk)
            start = e
        else:
            start, side = None, 0
            for k in range(e, b + 1):
                if H[k] >= rh + tick:
                    side, px = 1, max(O[k], rh + tick)
                elif L[k] <= rl - tick:
                    side, px = -1, min(O[k], rl - tick)
                if side:
                    rng = rh - rl
                    if rng < 2 * cost_pts:
                        diag["tiny"] += 1
                        side = 0
                        break
                    sim.enter(k, T[k], side, px, rl if side > 0 else rh, px + side * k_tp * rng)
                    start = k
                    break
            if start is None:
                diag["no_break"] += 1 if not side else 0
                continue
        for k in range(start, b + 1):
            if sim.pos is None:
                break
            if k == start and not brk:
                sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
            elif k == start:                                   # stop entry: only the part of the bar after the fill
                p = sim.pos
                sim.bar(k, T[k], p.entry, H[k], L[k], C[k], first=True)
            else:
                sim.bar(k, T[k], O[k], H[k], L[k], C[k])
            if sim.pos is not None and k == b:
                sim.market_exit(k, T[k], C[k], "EOD")
    return sim.closed, diag


def run_noise(bars, ex, lo, hi, protective=False, look=14):
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {"days": 0, "signals": 0, "reversals": 0}
    days = _days(T, 0, hi)                                     # history before lo is warm-up only
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in days:
        op = O[a]
        moves = {}
        for k in range(a, b + 1):
            moves[_mod(T[k]) + 1] = abs(C[k] / op - 1.0)       # keyed by the minute the bar CLOSES
        trade = a >= lo and len(hist) >= look and prev_close is not None
        if trade:
            diag["days"] += 1
            sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-look:]) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending = None                                     # (side, reason) to execute at the next bar open
            for k in range(a, b + 1):
                if pending is not None:
                    side = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], "REV" if side else "TRAIL")
                    if side and sim.pos is None:
                        ub, lb = max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now)
                        sim.enter(k, T[k], side, O[k], (ub if side > 0 else lb) if protective else None, None)
                        sim.pos.init_stop = ub if side > 0 else lb
                    pending = None
                    if sim.pos is not None:
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                elif sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                tp_ = (H[k] + L[k] + C[k]) / 3.0
                pv_cum += tp_ * (V[k] or 0.0)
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
                    if sim.pos is not None:
                        p = sim.pos
                        trail = max(ub, vwap) if p.side > 0 else min(lb, vwap)
                        if protective:
                            p._stop = max(p._stop, trail) if p.side > 0 else min(p._stop, trail)
                        if want == -p.side:
                            pending = want; diag["reversals"] += 1
                        elif p.side * (c - trail) < 0:
                            pending = 0
                    elif want:
                        pending = want; diag["signals"] += 1
        hist.append(moves)
        prev_close = C[b]
    return sim.closed, diag


def run_chuk(bars, ex, lo, hi, look=14, flat_at=15 * 60 + 55):
    """Chuk (2026) frozen rule on 1-minute bars (see module docstring)."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {"days": 0, "signals": 0, "stop_moves": 0}
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and prev_close is not None:
            diag["days"] += 1
            sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-look:]) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending, next_stop = None, None
            for k in range(a, b + 1):
                mm_open = _mod(T[k])
                if mm_open >= flat_at:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], O[k], "EOD")
                    break
                if pending is not None:
                    side, st0 = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], "REV")
                    if sim.pos is None:
                        sim.enter(k, T[k], side, O[k], st0, None)
                        sim.pos.init_stop = st0
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                    pending = None
                elif sim.pos is not None:
                    if next_stop is not None:
                        p = sim.pos
                        if p.side * (next_stop - p._stop) > 0:
                            p._stop = next_stop; diag["stop_moves"] += 1
                        next_stop = None
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                mm = mm_open + 1                                  # minute at which this bar closes
                s_now = sig.get(mm, 0.0)
                ub, lb = max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now)
                if sim.pos is not None and mm % 5 == 0:           # 5-minute boundary: new resting stop for the next bar
                    next_stop = max(ub, vwap) if sim.pos.side > 0 else min(lb, vwap)
                if mm % 30 == 0 and 10 * 60 <= mm <= 15 * 60 + 30:
                    c = C[k]
                    want = 1 if (c > ub and c > vwap) else -1 if (c < lb and c < vwap) else 0
                    if want and (sim.pos is None or sim.pos.side != want):
                        pending = (want, max(ub, vwap) if want > 0 else min(lb, vwap))
                        diag["signals"] += 1
        hist.append(moves)
        prev_close = C[b]
    return sim.closed, diag


def run_noise_v(bars, ex, lo, hi, look=14):
    """Original authors' published code (signal on at the check -> hold; signal off at a later check -> exit)."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {"days": 0, "signals": 0}
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and prev_close is not None:
            diag["days"] += 1
            sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-look:]) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending = None
            for k in range(a, b + 1):
                if pending is not None:
                    want = pending
                    if sim.pos is not None and sim.pos.side != want:
                        sim.market_exit(k, T[k], O[k], "SIG")
                    if want and sim.pos is None:
                        sim.enter(k, T[k], want, O[k], None, None)
                        sim.pos.init_stop = O[k] - want * max(1.0, abs(O[k] - op))
                    pending = None
                if sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                if k == b:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], C[k], "EOD")
                    break
                mm = _mod(T[k]) + 1
                if mm % 30 == 0 and 10 * 60 <= mm:
                    s_now = sig.get(mm, 0.0)
                    ub, lb = max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now)
                    c = C[k]
                    want = 1 if (c > ub and c > vwap) else -1 if (c < lb and c < vwap) else 0
                    cur = sim.pos.side if sim.pos is not None else 0
                    if want != cur:
                        pending = want
                        diag["signals"] += int(want != 0)
        hist.append(moves)
        prev_close = C[b]
    return sim.closed, diag


def execution_x(sc: str):
    """External-strategy cost scenarios: B / S / X as in amd.model, C = Chuk (2026) $2 round trip without slippage,
    P = C plus 1 index point (4 ticks) of slippage on every stop / market exit (the paper's stress)."""
    from ote_engine.strategy import Execution
    if sc in ("C", "P"):
        return Execution(name=f"EXT_{sc}", path="conservative", sizing="fixed1", tick=0.25, point_value=2.0,
                         commission_per_side=1.0, stop_slip_ticks=0 if sc == "C" else 4, limit_through_ticks=0)
    from .model import execution
    return execution(sc)


def parse(item: str) -> Dict[str, Any]:
    body = item[2:] if item.startswith("X:") else item
    parts = body.split(":")
    name = parts[0]
    if name.startswith("ORBB"):
        return {"kind": "orb", "m": int(name[4:]), "brk": True, "k": float(parts[1]) if len(parts) > 1 else 10.0}
    if name.startswith("ORB"):
        return {"kind": "orb", "m": int(name[3:]), "brk": False, "k": 10.0}
    if name == "NOISE":
        if len(parts) > 1 and parts[1] == "V":
            return {"kind": "noise_v"}
        return {"kind": "noise", "prot": len(parts) > 1 and parts[1] == "S"}
    if name == "CHUK":
        return {"kind": "chuk"}
    raise ValueError(f"unknown external strategy {item}")


def run(bars, ex, window, cfg):
    T = bars["t"]
    lo = 0
    hi = len(T)
    if window is not None:
        lo = next((k for k, t in enumerate(T) if t >= window[0]), len(T))
        hi = next((k for k, t in enumerate(T) if t >= window[1]), len(T))
    if cfg["kind"] == "orb":
        tr, dg = run_orb(bars, ex, lo, hi, cfg["m"], cfg["brk"], cfg["k"])
    elif cfg["kind"] == "chuk":
        tr, dg = run_chuk(bars, ex, lo, hi)
    elif cfg["kind"] == "noise_v":
        tr, dg = run_noise_v(bars, ex, lo, hi)
    else:
        tr, dg = run_noise(bars, ex, lo, hi, cfg["prot"])
    # equity per bar for the drawdown statistics used by amd.model.summary
    eq_c, eq_l, realized, j = [], [], 0.0, 0
    tr_sorted = sorted(tr, key=lambda x: x.exit_bar)
    for k in range(len(T)):
        while j < len(tr_sorted) and tr_sorted[j].exit_bar <= k:
            realized += tr_sorted[j].net; j += 1
        eq_c.append(realized); eq_l.append(realized)
    return {"trades": tr, "open": None, "eq_close": eq_c, "eq_low": eq_l, "diag": dg, "settings": {}, "execution": {"name": ex.name}}


class XJob:
    """mode=amd job 'X:<strategy>[@B|S|X]' (external public strategies)."""

    def __init__(self, item: str):
        from ote_engine.replay import PeriodAccumulator
        spec, _, sc = item.partition("@")
        self.cfg, self.sc = parse(spec), sc or "B"
        self.name = item if "@" in item else f"{item}@{self.sc}"
        self.ex, self.acc = execution_x(self.sc), PeriodAccumulator()

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_engine.replay import window
        w = window(seg, lo, hi)
        if w is not None:
            self.acc.add(run(bars, self.ex, w, self.cfg), bars["t"], w[0], w[1], seg["symbol"])

    def result(self, hold_start):
        from .model import summary, _diag, ACCOUNT
        from .v2 import eval_sim, DG_KEEP
        res, times = self.acc.result()
        tr = res["trades"]
        out = summary(res, times)
        for x in tr:
            rk = abs(x.entry - x.init_stop) or 0.25
            x.mfe_r, x.post_r, x.hold = x.mfe_points / rk, 0.0, x.exit_bar - x.entry_bar
        grp: Dict[str, list] = {}
        for x in tr:
            for g in (f"ex_{x.reason}", f"dir_{'L' if x.side > 0 else 'S'}"):
                e = grp.setdefault(g, [0, 0.0, 0]); e[0] += 1; e[1] = round(e[1] + x.net, 2); e[2] += int(x.net > 0)
        wins = [x.net for x in tr if x.net > 0]
        loss = [x.net for x in tr if x.net <= 0]
        top = sorted(tr, key=lambda x: -x.net)[:5]
        out.update(aw=round(sum(wins) / len(wins), 2) if wins else None, al=round(sum(loss) / len(loss), 2) if loss else None,
                   rr_real=round(sum(x.r_multiple for x in tr) / len(tr), 3) if tr else None, diag=res["diag"], by=grp,
                   wk_pct=round(out["wk_avg"] / ACCOUNT * 100, 3) if out.get("wk_avg") is not None else None,
                   stop_pts=round(sum(abs(x.entry - x.init_stop) for x in tr) / len(tr), 2) if tr else None,
                   gexp=round(sum(x.gross for x in tr) / len(tr), 2) if tr else None,
                   top=[[str(x.entry_time)[:16].replace(" ", "T"), "L" if x.side > 0 else "S", round(x.net, 2), round(x.r_multiple, 1), x.reason]
                        for x in top],
                   ev=eval_sim(tr, times),
                   dg={k: v for k, v in _diag(sorted(tr, key=lambda x: str(x.exit_time)), self.ex.tick).items() if k in DG_KEEP})
        out["evk"] = {k: {pl: [e[pl]["pass"], e[pl]["breach"]] for pl in ("builder_strict", "builder_eod", "rapid")}
                      for k, e in ((k, eval_sim(tr, times, scale=k)) for k in (2, 3, 5)) if e}
        nd = res["diag"].get("days") if isinstance(res.get("diag"), dict) else None
        if nd:
            out["per_day"] = round(sum(x.net for x in tr) / nd, 2)
        for k in ("exits", "span"):
            out.pop(k, None)
        return out
