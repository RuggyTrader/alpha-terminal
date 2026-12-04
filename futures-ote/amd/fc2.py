"""FC-2A cross-asset information study (pre-registered: research/prereg/FC-2A-CROSS-ASSET.md).

Runs INSIDE QuantConnect; features, labels and predictions never leave the cloud (summable statistics only). Same unit
of decision and walk-forward as FC-1 (amd/fc.py): one decision per RTH day at 10:00 New York, models refit at each
contract-segment start on days of EARLIER segments only (>= MIN_TRAIN days).

Two feature sets are fitted side by side on identical days and labels, so every comparison is paired:
  M  the 16 FC-1 MNQ-only features (amd/fc.py features, unchanged)
  X  M plus 25 cross-asset features (amd/xa.py store; 9 roots x {overnight, opening} + 7 relationship features)
Directional trades (10:00 open -> 15:59 close, 1 MNQ, market in and out, cost of the job's execution): the X model's
RET forecast decides; the job's trades are these. The M model's trade, always-long and the 30-minute variants are
reported as summable day-level statistics only.
"""
from __future__ import annotations

import math
from typing import Dict

try:
    from .ext import _Sim, _days, _mod
    from .unified import _day, LOOK, _sgn
    from .fc import features as fc_features, labels as fc_labels, _lr
    from .xa import xa_root, xa_cov
except ImportError:                                      # cloud bundle: ext in amd_core, unified + xa in amd_model, fc in amd_v2
    from .core import _Sim, _days, _mod
    from .model import _day, LOOK, _sgn, xa_root, xa_cov
    from .v2 import features as fc_features, labels as fc_labels, _lr

XROOTS = ("ES", "RTY", "YM", "ZN", "VX", "6E", "GC", "CL", "VIX")
EQ = ("ES", "RTY", "YM")
LAB2 = ("RNG", "MFE", "MAE", "MOVE", "TRD", "RET", "R30", "PER", "BRK", "UPX")
CLF2 = ("PER", "BRK", "UPX")
MIN_TRAIN, BETA_N, BETA_MIN = 250, 60, 30
STORE2: Dict[str, dict] = {}
NAN = float("nan")
_ZK = {k: 0 for k in ("nb_rev_ot", "ot_rev_nb", "nb_take", "ot_take", "nb_busy", "ot_busy", "c_block")}


def _nz(v):
    return NAN if v is None else float(v)


def _mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def xfeat(day, mo, mp, pairs):
    """25 cross-asset features for session `day` (ISO string) at 10:00. mo: MNQ's normalised opening-range return,
    mp: MNQ's normalised previous-day return, pairs: earlier days' (mo, ES opening) pairs, oldest first."""
    R = {r: xa_root(r, day) for r in XROOTS}
    f = []
    for r in XROOTS:
        f += [R[r][0], R[r][1]]
    es = R["ES"]
    div_es = mo - es[1] if mo is not None and es[1] is not None else None
    pp = [(x, y) for x, y in pairs if x is not None and y is not None][-BETA_N:]
    sxx = sum(y * y for x, y in pp)
    res = None
    if len(pp) >= BETA_MIN and sxx > 0 and div_es is not None:
        res = mo - sum(x * y for x, y in pp) / sxx * es[1]
    eq_or = [R[r][1] for r in EQ if R[r][1] is not None]
    conf = _sgn(mo) * sum(_sgn(x) for x in eq_or) if mo is not None and eq_or else None
    div_rty = R["RTY"][1] - es[1] if R["RTY"][1] is not None and es[1] is not None else None
    lead = mp - es[3] if mp is not None and es[3] is not None else None
    a1, a0 = _mean([R[r][1] for r in EQ]), _mean([R[r][0] for r in EQ])
    acc = a1 - a0 if a1 is not None and a0 is not None else None
    xl = _mean([R[r][2] for r in EQ])
    f += [div_es, res, conf, div_rty, lead, acc, None if xl is None else xl - 0.5]
    return [_nz(v) for v in f], es[1]


def _fit2(model, clf, X, Y):
    mu = sum(Y) / len(Y)
    if model == "BASE" or (clf and len(set(Y)) < 2):
        return lambda x: mu
    import numpy as np
    from sklearn.preprocessing import StandardScaler
    A = np.asarray(X, dtype=float)
    keep = ~np.all(np.isnan(A), axis=0)                  # a feature never observed in training is left out
    A = A[:, keep]
    sc = StandardScaler().fit(A)                         # NaN-aware: missing values are ignored in fit, kept in transform
    Z = sc.transform(A)
    if model == "LIN":
        from sklearn.linear_model import LogisticRegression, Ridge
        Z = np.nan_to_num(Z, nan=0.0)                    # a missing feature sits at its training mean
        m = LogisticRegression(C=1.0, max_iter=1000).fit(Z, Y) if clf else Ridge(alpha=1.0).fit(Z, Y)
        tf = lambda x: np.nan_to_num(sc.transform(np.asarray([x], dtype=float)[:, keep]), nan=0.0)
    else:
        from sklearn.ensemble import HistGradientBoostingClassifier as G1, HistGradientBoostingRegressor as G2
        kw = dict(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0)
        m = (G1 if clf else G2)(**kw).fit(Z, Y)          # missing values handled natively
        tf = lambda x: sc.transform(np.asarray([x], dtype=float)[:, keep])
    if clf:
        return lambda x: float(m.predict_proba(tf(x))[0][1])
    return lambda x: float(m.predict(tf(x))[0])


def _acc2(dg, st, lab, pm, px, y, mu):
    def g(k, v):
        dg[f"{lab}_{k}"] = dg.get(f"{lab}_{k}", 0.0) + v
    g("n", 1)
    if lab in CLF2:
        qb = min(max(mu, 1e-6), 1 - 1e-6)
        g("pos", y)
        g("llb", -(y * math.log(qb) + (1 - y) * math.log(1 - qb)))
        ll = {}
        for v, p in (("M", pm), ("X", px)):
            q = min(max(p, 1e-6), 1 - 1e-6)
            ll[v] = -(y * math.log(q) + (1 - y) * math.log(1 - q))
            g(v + "ll", ll[v])
            prev = st["oos"].setdefault(lab + v, [])     # exact Mann-Whitney U, counted once per pair as it arrives
            g(v + "U", sum((1.0 if (p > pp if y else pp > p) else 0.5 if p == pp else 0.0) for pp, yy in prev if yy != y))
            prev.append((p, y))
        d = ll["M"] - ll["X"]
    else:
        for k, v in (("sy", y), ("syy", y * y), ("sseb", (y - mu) ** 2)):
            g(k, v)
        for v, p in (("M", pm), ("X", px)):
            for k, w in (("sp", p), ("spp", p * p), ("spy", p * y), ("sse", (y - p) ** 2)):
                g(v + k, w)
        d = (y - pm) ** 2 - (y - px) ** 2
    g("sd", d)
    g("sdd", d * d)


def _day_net(ex, s, e, x):
    """1 MNQ market in at e, market out at x (1 tick slippage each), round-trip commission."""
    return (s * (x - e) - 2 * ex.stop_slip_ticks * ex.tick) * ex.point_value - 2 * ex.commission_per_side


def _tally(dg, k, net):
    dg[k + "_n"] = dg.get(k + "_n", 0) + 1
    dg[k + "_s"] = dg.get(k + "_s", 0.0) + net
    dg[k + "_ss"] = dg.get(k + "_ss", 0.0) + net * net


def run_fc2(bars, ex, lo, hi, model):
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    if model == "COV":                                   # data-availability probe: counts only, no models, no trades
        return [], xa_cov([str(d) for d, a, b in _days(T, 0, hi) if a >= lo])
    st = STORE2.setdefault(f"{model}|{ex.name}", {"rec": {}, "XM": [], "XX": [], "Y": {k: [] for k in LAB2}, "D": [], "oos": {},
                                                  "pairs": []})
    rec = st["rec"]
    sim, sh = _Sim(ex), {"NB": _Sim(ex), "OT": _Sim(ex)}
    cost = 2 * ex.commission_per_side + 2 * ex.stop_slip_ticks * ex.tick * ex.point_value
    dg = {"days": 0, "oos_days": 0}
    hist, prev_close, yd, pb, fits, segd = [], None, 0, None, None, []
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = yd, _sgn(C[b] - O[a])
        sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-LOOK:]) / LOOK for mm in moves} \
            if len(hist) >= LOOK and prev_close is not None else None
        ctx = {"op": op, "pc": prev_close, "sig": sig, "yd0": yd0}
        nets, ntr = {}, {}
        for m, s0 in sh.items():                         # standalone modules (features 14-15, as in FC-1; never traded)
            n0 = len(s0.closed)
            _day(bars, ex, s0, a, b, ctx, m, {m}, dict(_ZK))
            nets[m], ntr[m] = round(sum(x.net for x in s0.closed[n0:]), 2), len(s0.closed) > n0
        past = [rec[x] for x in sorted(rec) if x < d]
        ok_day = len(past) >= 22 and b - a > 60
        orl = math.log(C[a + 29] / O[a]) if ok_day else None
        if ok_day:
            so = _mean([abs(r["orl"]) for r in past[-20:] if r.get("orl") is not None])
            sr = _mean([abs(r["rdl"]) for r in past[-20:]])
            mo = orl / so if so else None
            mp = past[-1]["rdl"] / sr if sr else None
            xm = fc_features(bars, a, pb, past)
            xf, es_or = xfeat(str(d), mo, mp, st["pairs"])
            xx = xm + xf
        if a >= lo:
            dg["days"] += 1
            segd.append(str(d))
            if fits is None:                             # refit once per segment, on earlier segments' days only
                ok = [i for i, dd in enumerate(st["D"]) if dd < d]
                fits = {}
                if len(ok) >= MIN_TRAIN:
                    for lab in LAB2:
                        rows = [i for i in ok if st["Y"][lab][i] is not None]
                        if len(rows) >= 50:
                            Y = [st["Y"][lab][i] for i in rows]
                            fits[lab] = (_fit2(model, lab in CLF2, [st["XM"][i] for i in rows], Y),
                                         _fit2(model, lab in CLF2, [st["XX"][i] for i in rows], Y), sum(Y) / len(Y))
            if ok_day:
                atr = sum(r["rng"] for r in past[-20:]) / 20
                y0 = fc_labels(bars, a, b, ex, atr, nets["NB"], nets["OT"], ntr["NB"], ntr["OT"])
                e = O[a + 30]
                y = {k: y0[k] for k in ("RNG", "MFE", "MAE", "MOVE", "TRD", "PER", "BRK")}
                y["RET"], y["R30"] = (C[b] - e) / atr, (C[a + 59] - e) / atr
                y["UPX"] = 1 if _day_net(ex, 1, e, C[b]) > 0 else 0
                if fits:
                    dg["oos_days"] += 1
                    pr = {lab: (fm(xm), fx(xx), mu) for lab, (fm, fx, mu) in fits.items()}
                    for lab, (pm, px, mu) in pr.items():
                        if y[lab] is not None:
                            _acc2(dg, st, lab, pm, px, y[lab], mu)
                    _tally(dg, "tl", _day_net(ex, 1, e, C[b]))
                    for lab, k, xe in (("RET", "t", C[b]), ("R30", "t3", C[a + 59])):
                        if lab not in pr:
                            continue
                        for v, p in (("m", pr[lab][0]), ("x", pr[lab][1])):
                            if abs(p) * atr * ex.point_value > cost:
                                s = 1 if p > 0 else -1
                                _tally(dg, k + v, _day_net(ex, s, e, xe))
                                if k == "t" and v == "x":    # the job's trades: X-model RET direction, 10:00 -> 15:59
                                    sim.enter(a + 30, T[a + 30], s, e, None, None)
                                    for j in range(a + 30, b + 1):
                                        sim.bar(j, T[j], O[j], H[j], L[j], C[j], first=(j == a + 30))
                                    sim.market_exit(b, T[b], C[b], "EOD")
                st["XM"].append(xm); st["XX"].append(xx); st["D"].append(d)
                for lab in LAB2:
                    st["Y"][lab].append(y[lab])
        if d not in rec:
            rv2 = sum(_lr(C, j) ** 2 for j in range(a + 1, b + 1))
            rec[d] = {"d": d, "rng": max(H[a:b + 1]) - min(L[a:b + 1]), "lv": math.log(rv2) if rv2 > 0 else -20.0,
                      "orv": sum(V[a:a + 30]), "c": C[b], "ret": C[b] - O[a], "nb": nets["NB"], "ot": nets["OT"],
                      "cl": (C[b] - min(L[a:b + 1])) / (max(H[a:b + 1]) - min(L[a:b + 1])) if max(H[a:b + 1]) > min(L[a:b + 1]) else 0.5,
                      "orl": math.log(C[a + 29] / O[a]) if b - a > 30 else None, "rdl": math.log(C[b] / O[a])}
            if ok_day:
                st["pairs"].append((mo, es_or))
        hist.append(moves)
        prev_close, pb = C[b], b
    dg.update(xa_cov(segd))
    for k in list(dg):
        if isinstance(dg[k], float):
            dg[k] = round(dg[k], 4)
    return sim.closed, dg

