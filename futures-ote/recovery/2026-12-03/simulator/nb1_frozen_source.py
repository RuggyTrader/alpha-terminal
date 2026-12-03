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
def execution(scenario: str):
    """AMD baseline (the user's spec): $0.74/side, 1 tick on stops / forced exits, limits need a 1-tick trade-through
    (a mere touch does not fill), adverse-first intrabar path. Stress: $1.50 / 2 ticks; $2.00 / 4 ticks."""
    from ote_engine.strategy import Execution
    c = {"B": (0.74, 1), "S": (1.50, 2), "X": (2.00, 4)}[scenario]
    return Execution(name=f"AMD_{scenario}", path="conservative", sizing="fixed1", tick=0.25, point_value=2.0,
                     commission_per_side=c[0], stop_slip_ticks=c[1], limit_through_ticks=1)
