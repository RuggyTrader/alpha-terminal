"""U-1 unified NB-1 + ORB-T engine and VF-1 volatility forecast (pre-registered: research/prereg/U-1-UNIFIED-ENGINE.md).

ONE simulator (one position, at most 1 MNQ), ONE risk layer, two signal modules evaluated bar by bar in chronological
order on the same minute bars. No completed trades are merged: every fill comes from this bar loop.

Modules (re-implemented here; the frozen amd/ext.py run_noise and amd/ext2.py run_orb_x are NOT edited. Policies "NB"
and "OT" must reproduce them trade for trade: tests/test_unified.py and the cloud parity gate):
  NB  = NB-1  X:NOISE@B      noise-band momentum, 30-minute checkpoints 10:00..15:30, VWAP / band trail, no stop.
  OT  = ORB-T X:ORBB30:10:T  first break of the 30-minute opening range, stop at the far side, 10x range target, skipped
                             when the break is in yesterday's RTH direction; one evaluation per day.
Policies (one contract maximum in all of them; opposing positions are impossible by construction):
  NB, OT  single module (parity controls)
  A  latest signal wins: a signal from the other module takes over a same-side position or reverses an opposite one
  B  first signal controls the position until its exit; the other module's signals are ignored meanwhile
  C  agreement: an entry needs the other module's current state on the same side (NB: last checkpoint band state;
     ORB: direction of the day's first range break); exits unchanged
  D  ORB-T entries only; after NB's band state has agreed once, NB's trail / reversal rule exits (ORB stop kept,
     10x target removed)
  E  NB-1 entries and exits plus a structural stop at the far side of the 30-minute opening range
  F  regime selection: the module allowed to trade a day is chosen by the day's HAR volatility forecast tercile; the
     tercile cut-offs and the module map are frozen from TRAIN days only (< 2023-01-01) and used from 2023-01-01.
     F does not trade before 2023 (its train period is the estimation sample)
  G  NB-1 priority: NB signals take over or reverse ORB positions; ORB-T enters only when the account is flat
"""
from __future__ import annotations

import datetime as _dt
import math
from typing import Dict, List

try:
    from .ext import _Sim, _days, _mod, RTH_OPEN
except ImportError:                                      # cloud bundle: amd/ext.py is merged into amd_core.py
    from .core import _Sim, _days, _mod, RTH_OPEN

LOOK, M_OR, K_TP = 14, 30, 10.0
POLICIES = ("NB", "OT", "A", "B", "C", "D", "E", "F", "G", "FH", "F0", "FI", "FR")
# H-1 (research/prereg/H-1-F-HOLDOUT.md): F with its dev-estimated cut-offs and map FROZEN as constants (FH), plus
# selection controls on the same forecast: F0 ORB-T on mid/high days only, FI the inverted map, FR a date-hashed
# random module (NB on 1 day in 3). HAR methodology unchanged (refit per segment on all earlier days). Trade >= 2023.
FROZEN_CUT = (-9.4901, -8.7987)
FROZEN_MAP = {"FH": ("NB", "OT", "OT"), "F0": ("-", "OT", "OT"), "FI": ("OT", "NB", "NB")}
SPLIT_DAY = _dt.date(2023, 1, 1)
HAR_MIN = 250
STORE: Dict[str, dict] = {}                              # per job: HAR history, F estimation sample, frozen map


def _sgn(x):
    return (x > 0) - (x < 0)


def _day(bars, ex, sim, a, b, ctx, pol, elig, dg):
    """One RTH session for policy pol; modules allowed to ENTER today: elig. Flat by the 15:59 bar close."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    tick = ex.tick
    op, pc, sig, yd0 = ctx["op"], ctx["pc"], ctx["sig"], ctx["yd0"]
    nb_on = "NB" in elig and sig is not None
    ot_on = "OT" in elig
    e = a
    while e <= b and _mod(T[e]) < RTH_OPEN + M_OR:
        e += 1
    rh, rl = (max(H[a:e]), min(L[a:e])) if e > a else (None, None)
    cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
    ot_done = e > b
    raw_or = nb_state = 0
    pending = None
    pv_cum = vol_cum = 0.0
    s_now = 0.0
    act = False

    def band(s):
        return max(op, pc) * (1 + s), min(op, pc) * (1 - s)

    for k in range(a, b + 1):
        entered = False
        if pending is not None:                          # NB order at this bar's open
            side, pending = pending, None
            if sim.pos is not None and sim.pos.side != side:
                if sim.pos.meta.get("own") == "OT":
                    dg["nb_rev_ot"] += 1
                sim.market_exit(k, T[k], O[k], "REV" if side else "TRAIL")
            if side and sim.pos is None:
                ub, lb = band(s_now)
                sim.enter(k, T[k], side, O[k], None, None)
                sim.pos.init_stop = ub if side > 0 else lb
                sim.pos.meta = {"own": "NB"}
                if pol == "E" and rh is not None:
                    st = rl if side > 0 else rh
                    if side * (O[k] - st) > 0:
                        sim.pos._stop = st
                entered = True
        ot_new = False
        if not ot_done and k >= e:                       # ORB: only the day's first range break is evaluated
            side = 1 if H[k] >= rh + tick else -1 if L[k] <= rl - tick else 0
            if side:
                ot_done, raw_or = True, side
                px = max(O[k], rh + tick) if side > 0 else min(O[k], rl - tick)
                rng = rh - rl
                ok = ot_on and side != yd0 and rng >= 2 * cost_pts
                if ok and pol == "C" and nb_state != side:
                    ok = False; dg["c_block"] += 1
                if ok:
                    stop, tp = round((rl if side > 0 else rh) / tick) * tick, px + side * K_TP * rng
                    p = sim.pos
                    if p is None:
                        sim.enter(k, T[k], side, px, stop, tp)
                        sim.pos.meta = {"own": "OT"}
                        ot_new, act = True, False
                        if pol == "D":
                            sim.pos._tp = None
                    elif pol == "A" and p.side == side:  # take over a same-side position: ORB stop and target
                        p._stop, p._tp, p.meta = stop, tp, {"own": "OT"}; dg["ot_take"] += 1
                    elif pol == "A":                     # reverse at the break (stop order for 2 contracts)
                        sim.market_exit(k, T[k], px, "REV")
                        sim.enter(k, T[k], side, px, stop, tp)
                        sim.pos.meta = {"own": "OT"}
                        ot_new = True; dg["ot_rev_nb"] += 1
                    else:
                        dg["ot_busy"] += 1
        if sim.pos is not None:
            if ot_new:
                sim.bar(k, T[k], sim.pos.entry, H[k], L[k], C[k], first=True)
            else:
                sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=entered)
        pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
        vol_cum += V[k] or 0.0
        vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
        mm = _mod(T[k]) + 1
        if k == b:
            if sim.pos is not None:
                sim.market_exit(k, T[k], C[k], "EOD")
            break
        if sig is not None and mm % 30 == 0 and 10 * 60 <= mm <= 15 * 60 + 30:
            s_now = sig.get(mm, 0.0)
            ub, lb = band(s_now)
            c = C[k]
            want = 1 if c > ub else -1 if c < lb else 0
            nb_state = want
            nb_ok = nb_on and (pol != "C" or raw_or == want)
            p = sim.pos
            own = p.meta.get("own") if p is not None else None
            if p is not None and (own == "NB" or pol == "D"):
                if pol == "D" and want == p.side:
                    act = True
                if own == "NB" or act:
                    trail = max(ub, vwap) if p.side > 0 else min(lb, vwap)
                    if want == -p.side:
                        pending = want if (nb_ok and own == "NB") else 0
                        if pol == "C" and nb_on and not nb_ok and want:
                            dg["c_block"] += 1
                    elif p.side * (c - trail) < 0:
                        pending = 0
            elif p is not None:                          # ORB-owned position, NB signal
                if want and nb_on and pol in ("A", "G"):
                    if want == p.side:
                        p._stop, p._tp, p.meta = None, None, {"own": "NB"}; dg["nb_take"] += 1
                    else:
                        pending = want
                elif want and nb_on:
                    dg["nb_busy"] += 1
            elif want and nb_ok:
                pending = want
            elif want and pol == "C" and nb_on:
                dg["c_block"] += 1


def _ols(X, y):
    """Least squares by normal equations (4 x 4 Gauss-Jordan); returns None if singular."""
    n = len(X[0])
    A = [[sum(r[i] * r[j] for r in X) for j in range(n)] + [sum(r[i] * v for r, v in zip(X, y))] for i in range(n)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(A[r][i]))
        if abs(A[piv][i]) < 1e-12:
            return None
        A[i], A[piv] = A[piv], A[i]
        for r in range(n):
            if r != i:
                f = A[r][i] / A[i][i]
                A[r] = [x - f * z for x, z in zip(A[r], A[i])]
    return [A[i][n] / A[i][i] for i in range(n)]


def _har_x(lv, i):
    """HAR regressors for day i from the log daily RTH variances of days < i (Corsi 2009, in logs)."""
    m = lambda w: math.log(sum(math.exp(v) for v in lv[i - w:i]) / w)
    return [1.0, lv[i - 1], m(5), m(22)]


def _har_fit(lv):
    rows = [(_har_x(lv, i), lv[i]) for i in range(22, len(lv))]
    if len(rows) < HAR_MIN:
        return None
    return _ols([r[0] for r in rows], [r[1] for r in rows])


def _vf_add(dg, h, f, y, naive, m22):
    for key, v in (("n", 1.0), ("sy", y), ("syy", y * y), ("sf", f), ("sff", f * f), ("sfy", f * y),
                   ("e_har", (y - f) ** 2), ("e_naive", (y - naive) ** 2), ("e_m22", (y - m22) ** 2)):
        dg[f"vf_{h}_{key}"] = dg.get(f"vf_{h}_{key}", 0.0) + v


def run_unified(bars, ex, lo, hi, pol):
    if pol not in POLICIES:
        raise ValueError(pol)
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    sim = _Sim(ex)
    st = STORE.setdefault(f"{pol}|{ex.name}", {"lv": {}, "est": [], "map": None, "cut": None})
    dg = {k: 0 for k in ("days", "nb_rev_ot", "ot_rev_nb", "nb_take", "ot_take", "nb_busy", "ot_busy", "c_block")}
    shadow = {m: _Sim(ex) for m in ("NB", "OT")} if pol == "F" else {}
    hist: List[Dict[int, float]] = []
    prev_close, yd, coef, fitted = None, 0, None, False
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = yd, _sgn(C[b] - O[a])
        rv2 = sum(math.log(C[j] / C[j - 1]) ** 2 for j in range(a + 1, b + 1) if C[j] > 0 and C[j - 1] > 0)
        if a >= lo:
            dg["days"] += 1
            sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-LOOK:]) / LOOK for mm in moves} \
                if len(hist) >= LOOK and prev_close is not None else None
            ctx = {"op": op, "pc": prev_close, "sig": sig, "yd0": yd0}
            elig = {"NB": {"NB"}, "OT": {"OT"}, "D": {"OT"}, "E": {"NB"}}.get(pol, {"NB", "OT"})
            if pol in ("FH", "F0", "FI", "FR"):
                lvd = st["lv"]
                past = sorted(x for x in lvd if x < d)
                if not fitted:
                    coef, fitted = _har_fit([lvd[x] for x in past]), True
                elig = set()
                if coef is not None and len(past) >= 22 and d >= SPLIT_DAY:
                    lv = [lvd[x] for x in past[-22:]] + [0.0]
                    f = sum(c_ * x_ for c_, x_ in zip(coef, _har_x(lv, 22)))
                    t = (f >= FROZEN_CUT[0]) + (f >= FROZEN_CUT[1])
                    if pol == "FR":
                        m = "NB" if (d.toordinal() * 2654435761) % 2 ** 32 % 3 == 0 else "OT"
                    else:
                        m = FROZEN_MAP[pol][t]
                    elig = {m} - {"-"}
                    dg[f"fz_t{t}"] = dg.get(f"fz_t{t}", 0) + 1
                _day(bars, ex, sim, a, b, ctx, "B", elig, dg)
            elif pol == "F":
                lvd = st["lv"]
                past = sorted(x for x in lvd if x < d)
                if not fitted:                           # refit once per segment, on days before the segment only
                    coef, fitted = _har_fit([lvd[x] for x in past]), True
                f = None
                if coef is not None and len(past) >= 22:
                    lv = [lvd[x] for x in past[-22:]] + [0.0]
                    f = sum(c_ * x_ for c_, x_ in zip(coef, _har_x(lv, 22)))
                    if rv2 > 0:
                        y = math.log(rv2)
                        _vf_add(dg, "tr" if d < SPLIT_DAY else "va", f, y, lv[21], _har_x(lv, 22)[3])
                nets = {}
                for m, s0 in shadow.items():             # standalone modules on the same day (estimation / info only)
                    n0 = len(s0.closed)
                    _day(bars, ex, s0, a, b, ctx, m, {m}, dict.fromkeys(dg, 0))
                    nets[m] = [x.net for x in s0.closed[n0:]]
                if d < SPLIT_DAY:
                    if f is not None:
                        st["est"].append((f, nets["NB"], nets["OT"]))
                    elig = set()
                else:
                    if st["map"] is None:                # freeze cut-offs and the module map from TRAIN days only
                        fs = sorted(x[0] for x in st["est"])
                        st["cut"] = (fs[len(fs) // 3], fs[2 * len(fs) // 3]) if fs else (0.0, 0.0)
                        mp = []
                        for t in range(3):
                            rows = [x for x in st["est"] if (x[0] >= st["cut"][0]) + (x[0] >= st["cut"][1]) == t]
                            mean = {m: (sum(sum(r[1 + i]) for r in rows) / max(1, sum(len(r[1 + i]) for r in rows)))
                                    for i, m in enumerate(("NB", "OT"))}
                            best = max(mean, key=mean.get)
                            mp.append(best if mean[best] > 0 else "-")
                        st["map"] = mp
                    elig = set()
                    if f is not None:
                        t = (f >= st["cut"][0]) + (f >= st["cut"][1])
                        elig = {st["map"][t]} - {"-"}
                        for m in ("NB", "OT"):
                            for x in nets[m]:
                                key = f"t{t}_{m}"
                                dg[key + "_n"] = dg.get(key + "_n", 0) + 1
                                dg[key + "_s"] = round(dg.get(key + "_s", 0.0) + x, 2)
                _day(bars, ex, sim, a, b, ctx, "B", elig, dg)
            else:
                _day(bars, ex, sim, a, b, ctx, pol, elig, dg)
        if rv2 > 0:
            st["lv"].setdefault(d, math.log(rv2))
        hist.append(moves)
        prev_close = C[b]
    if pol == "F" and st["map"] is not None and not st.get("emitted"):
        st["emitted"] = True                             # numeric, emitted once (segment diags are summed)
        for t in range(3):
            dg[f"f_map{t}"] = {"-": 0, "NB": 1, "OT": 2}[st["map"][t]]
            dg[f"f_cut{t}"] = round(st["cut"][t], 4) if t < 2 else 0
            rows = [x for x in st["est"] if (x[0] >= st["cut"][0]) + (x[0] >= st["cut"][1]) == t]
            for i, m in enumerate(("NB", "OT")):         # train per-tercile module stats (the estimation sample)
                dg[f"tr{t}_{m}_n"] = sum(len(r[1 + i]) for r in rows)
                dg[f"tr{t}_{m}_s"] = round(sum(sum(r[1 + i]) for r in rows), 2)
    return sim.closed, dg
