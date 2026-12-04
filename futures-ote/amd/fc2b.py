"""FC-2B forecast-based ORB-T target (pre-registered: research/prereg/FC-2B-FORECAST-TARGET.md).

ORB-T exactly as the frozen amd/ext2.py run_orb_x(m=30, k_tp=10, no_trend=True), except the 10x-range target is replaced
by a forecast target: the 10:00 open + side x the LIN forecast (FC-1 features and labels, walk-forward) of the excursion
in the trade's direction (MFE when the break is in the opening-range direction s0, MAE when against it), in ATR20 units.
When that target is not at least one tick beyond the entry, or s0 = 0, the frozen 10x target is kept. Variant "OT" keeps
the frozen target everywhere (parity control). diag holds the paired day-level difference vs the frozen ORB-T module.
"""
from __future__ import annotations

def _deps():
    """Imported at call time: in the cloud bundle fc2b rides in amd_model.py and fc2c in amd_v2.py, which imports amd_model."""
    try:
        from .ext import _Sim, _mod
        from .unified import _sgn
        from .fc import labels, _fit
        from .fc2c import _walk, _t, _fin, MIN_TRAIN3, STORE3
    except ImportError:
        from .core import _Sim, _mod
        from .model import _sgn
        from .v2 import labels, _fit, _walk, _t, _fin, MIN_TRAIN3, STORE3
    return _Sim, _mod, _sgn, labels, _fit, _walk, _t, _fin, MIN_TRAIN3, STORE3


def run_fc2b(bars, ex, lo, hi, var):
    """ORB-T (frozen rules) with the forecast target (var "OTF") or the frozen target (var "OT", parity)."""
    if var not in ("OT", "OTF"):
        raise ValueError(var)
    _Sim, _mod, _sgn, fc_labels, fc_fit, _walk, _t, _fin, MIN_TRAIN3, STORE3 = _deps()
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    st = STORE3.setdefault(f"B{var}|{ex.name}", {"rec": {}, "X": [], "Y": {"MFE": [], "MAE": []}, "D": []})
    sim, tick = _Sim(ex), ex.tick
    cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
    dg = {"days": 0, "pred_days": 0, "tgt_f": 0, "tgt_keep": 0, "tp_hit": 0}
    fits, yd = None, 0
    for d, a, b, ctx, nets, past, x in _walk(bars, ex, hi, st["rec"]):
        yd0, yd = yd, (C[b] > O[a]) - (C[b] < O[a])
        e = a
        while e <= b and _mod(T[e]) < 9 * 60 + 30 + 30:
            e += 1
        if e > b:
            continue
        rh, rl = max(H[a:e]), min(L[a:e])
        if a < lo:
            continue
        dg["days"] += 1
        if fits is None:                                 # LIN excursion forecasts, refit once per segment
            fits = {}
            if len(st["D"]) >= MIN_TRAIN3:
                for lab in ("MFE", "MAE"):
                    rows = [(xx, yy) for xx, yy in zip(st["X"], st["Y"][lab]) if yy is not None]
                    if len(rows) >= 50:
                        fits[lab] = fc_fit("LIN", lab, [r[0] for r in rows], [r[1] for r in rows], [])
        atr = sum(r["rng"] for r in past[-20:]) / 20 if len(past) >= 20 else None
        fc_ = {lab: f(x) for lab, f in fits.items()} if x is not None and atr else {}
        if fc_:
            dg["pred_days"] += 1
        s0 = _sgn(C[a + 29] - O[a])
        n_before = len(sim.closed)
        start, side = None, 0
        for k in range(e, b + 1):
            if H[k] >= rh + tick:
                side, px = 1, max(O[k], rh + tick)
            elif L[k] <= rl - tick:
                side, px = -1, min(O[k], rl - tick)
            if side and side == yd0:
                break
            if side:
                rng = rh - rl
                if rng < 2 * cost_pts:
                    side = 0
                    break
                stop = round((rl if side > 0 else rh) / tick) * tick
                tp = px + side * 10.0 * rng
                if var == "OTF" and fc_ and s0:
                    lab = "MFE" if side == s0 else "MAE"
                    tf = O[e] + side * max(fc_.get(lab, 0.0), 0.0) * atr
                    if lab in fc_ and side * (tf - px) >= tick:
                        tp, _ = tf, dg.__setitem__("tgt_f", dg["tgt_f"] + 1)
                    else:
                        dg["tgt_keep"] += 1
                sim.enter(k, T[k], side, px, stop, tp)
                start = k
                break
        if start is not None:
            for k in range(start, b + 1):
                if sim.pos is None:
                    break
                sim.bar(k, T[k], sim.pos.entry if k == start else O[k], H[k], L[k], C[k], first=(k == start))
                if sim.pos is not None and k == b:
                    sim.market_exit(k, T[k], C[k], "EOD")
        if fc_:                                          # paired day-level difference vs frozen ORB-T (shadow module)
            dn = sum(z.net for z in sim.closed[n_before:]) - nets["OT"]
            _t(dg, "pd_s", dn); _t(dg, "pd_ss", dn * dn)
            dg["tp_hit"] += sum(1 for z in sim.closed[n_before:] if z.reason == "TP")
        if x is not None and atr:
            y0 = fc_labels(bars, a, b, ex, atr, 0.0, 0.0, False, False)
            st["X"].append(x); st["D"].append(d)
            for lab in ("MFE", "MAE"):
                st["Y"][lab].append(y0[lab])
    return sim.closed, _fin(dg)
