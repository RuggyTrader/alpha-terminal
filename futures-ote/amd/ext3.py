"""ALPHA TERMINAL research batch R2: fixed-window public strategies (see amd/ext2.py for sources). SIMULATED only."""
from __future__ import annotations

try:
    from .ext import _Sim, _days, _mod
except ImportError:                                      # cloud bundle: amd/ext.py is merged into amd_core.py
    from .core import _Sim, _days, _mod


def run_window(bars, ex, lo, hi, kind):
    """IMOM:G / IMOM:B (enter 15:30 bar open, exit 15:59 bar close) and COOC (enter 09:30 open, exit 15:59 close)."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    sim, pc = _Sim(ex), None
    for d, a, b in _days(T, 0, hi):
        if a >= lo and pc is not None:
            e = a
            if kind != "cooc":
                while e <= b and _mod(T[e]) < 930:
                    e += 1
            s = a + 29                                   # the 09:59 bar closes at 10:00 (full sessions only)
            ref = O[a] if kind == "cooc" else C[s] if kind == "imom_g" else C[e - 1]
            side = (ref > pc) - (ref < pc)
            side = -side if kind == "cooc" else side
            if side and e <= b and _mod(T[s]) == 599:
                sim.enter(e, T[e], side, O[e], None, None)
                sim.pos.init_stop = O[e] - side * max(1.0, abs(O[e] - pc))
                for k in range(e, b + 1):
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=(k == e))
                sim.market_exit(b, T[b], C[b], "EOD")
        pc = C[b]
    return sim.closed, {}
