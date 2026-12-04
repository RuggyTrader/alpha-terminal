"""FC-1 predictive opportunity study (pre-registered: research/prereg/FC-1-PREDICTIVE-OPPORTUNITY.md).

Runs INSIDE QuantConnect; features, labels and predictions never leave the cloud (summable statistics only). One
decision per RTH day at 10:00 New York, after the 09:59 bar closes and before NB-1 or ORB-T can enter. Walk-forward:
models are refit at each contract-segment start on days of EARLIER segments only (>= MIN_TRAIN days); every label ends
by 15:59 the same day, and features use that day's bars up to 09:59 plus earlier days only.

Selector (economic test of the strategy-performance forecasts): each day the unified engine may trade the module with
the higher predicted day net (NB-1 or ORB-T) if that prediction is > 0, else nothing. One simulator, 1 MNQ maximum.
"""
from __future__ import annotations

import math
from typing import Dict

try:
    from .ext import _Sim, _days, _mod
    from .unified import _day, LOOK, _sgn, _ols
except ImportError:                                      # cloud bundle: ext in amd_core.py, unified in amd_model.py
    from .core import _Sim, _days, _mod
    from .model import _day, LOOK, _sgn, _ols

LABELS = ("RNG", "EXP", "TRD", "PER", "BRK", "MFE", "MAE", "MOVE", "NB", "OT", "NBP", "OTP", "NONE")
CLF = ("PER", "BRK", "NBP", "OTP", "NONE")
SIMPLE_F = {"RNG": 1, "MFE": 1, "MAE": 1, "MOVE": 1}    # univariate OLS on the 5-day HAR term; other labels: trailing mean
MODELS = ("BASE", "SIMPLE", "LIN", "GBM")
MIN_TRAIN, TRAIL = 250, 20
STORE: Dict[str, dict] = {}


def _lr(c, j):
    return math.log(c[j] / c[j - 1]) if c[j] > 0 and c[j - 1] > 0 else 0.0


def _phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def features(bars, a, pb, rec):
    """16 causal features at the 09:59 close of the session starting at bar a. pb: index of the previous session's last
    bar in bars (or None); rec: records of earlier days, oldest first (>= 22)."""
    O, H, L, C = bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    k = a + 29
    atr = sum(r["rng"] for r in rec[-20:]) / 20 or 1e-9
    m = lambda w: math.log(sum(math.exp(r["lv"]) for r in rec[-w:]) / w)
    pc = rec[-1]
    orh, orl = max(H[a:k + 1]), min(L[a:k + 1])
    ov = sum(V[a:k + 1])
    pv = [r["orv"] for r in rec[-10:]]
    s1 = math.sqrt(sum(_lr(C, j) ** 2 for j in range(a + 1, k + 1)) / 29) or 1e-9
    bvc = sum(V[j] * (2 * _phi(_lr(C, j) / s1) - 1) for j in range(a + 1, k + 1)) / ov if ov > 0 else 0.0
    on = (max(H[pb + 1:a]) - min(L[pb + 1:a])) / atr if pb is not None and a - pb > 1 else 0.0
    return [pc["lv"], m(5), m(22), (O[a] - pc["c"]) / atr, on, (orh - orl) / atr, (C[k] - O[a]) / atr,
            ov / (sum(pv) / len(pv)) if sum(pv) > 0 else 1.0, bvc, pc["ret"] / atr, pc["cl"],
            float(bars["t"][a].weekday()), (C[k] - orl) / (orh - orl) if orh > orl else 0.5,
            sum(r["nb"] for r in rec[-10:]) / 10, sum(r["ot"] for r in rec[-10:]) / 10, atr / C[k]]


def labels(bars, a, b, ex, atr, nb, ot, nb_tr, ot_tr):
    """Outcomes from the 10:00 open to the 15:59 close; None where a label is undefined that day."""
    O, H, L, C = bars["o"], bars["h"], bars["l"], bars["c"]
    k0 = a + 30
    e = O[k0]
    rh, rl = max(H[k0:b + 1]), min(L[k0:b + 1])
    rng = rh - rl
    orh, orl = max(H[a:k0]), min(L[a:k0])
    s0 = _sgn(C[k0 - 1] - O[a])
    rv_or = math.sqrt(sum(_lr(C, j) ** 2 for j in range(a + 1, k0)) / 29)
    rv_r = math.sqrt(sum(_lr(C, j) ** 2 for j in range(k0 + 1, b + 1)) / max(1, b - k0))
    y = {"RNG": math.log(rng / atr) if rng > 0 else None,
         "EXP": math.log(rv_r / rv_or) if rv_or > 0 and rv_r > 0 else None,
         "TRD": abs(C[b] - e) / rng if rng > 0 else None,
         "PER": (1 if _sgn(C[b] - e) == s0 else 0) if s0 and C[b] != e else None,
         "BRK": None, "MFE": None, "MAE": None,
         "MOVE": max(rh - e, e - rl) * ex.point_value - 2 * ex.commission_per_side - 2 * ex.stop_slip_ticks * ex.tick * ex.point_value,
         "NB": nb, "OT": ot, "NBP": (1 if nb > 0 else 0) if nb_tr else None, "OTP": (1 if ot > 0 else 0) if ot_tr else None,
         "NONE": 1 if max(nb, ot) <= 0 else 0}
    if s0:
        y["MFE"] = ((rh - e) if s0 > 0 else (e - rl)) / atr
        y["MAE"] = ((e - rl) if s0 > 0 else (rh - e)) / atr
    for j in range(k0, b + 1):
        up, dn = H[j] > orh, L[j] < orl
        if up or dn:
            if not (up and dn):
                lvl, s = (orh, 1) if up else (orl, -1)
                y["BRK"] = 1 if s * (C[b] - lvl) > 0 else 0
            break
    return y


def _fit(model, lab, X, Y, hist):
    """Predictor for one label from training rows (X, Y); hist: trailing label values for SIMPLE's naive mean."""
    clf = lab in CLF
    mu = sum(Y) / len(Y)
    if model == "BASE" or (clf and len(set(Y)) < 2):
        return lambda x: mu
    if model == "SIMPLE":
        if lab in SIMPLE_F:
            i = SIMPLE_F[lab]
            c = _ols([[1.0, r[i]] for r in X], Y) or [mu, 0.0]
            return lambda x: c[0] + c[1] * x[i]
        def naive(x):
            v = [h for h in hist[-3 * TRAIL:] if h is not None][-TRAIL:]
            m_ = sum(v) / len(v) if v else mu
            return min(max(m_, 0.01), 0.99) if clf else m_
        return naive
    from sklearn.preprocessing import StandardScaler
    sc = StandardScaler().fit(X)
    Z = sc.transform(X)
    if model == "LIN":
        from sklearn.linear_model import LogisticRegression, Ridge
        m = LogisticRegression(C=1.0, max_iter=1000).fit(Z, Y) if clf else Ridge(alpha=1.0).fit(Z, Y)
    else:
        from sklearn.ensemble import HistGradientBoostingClassifier as G1, HistGradientBoostingRegressor as G2
        kw = dict(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0)
        m = (G1 if clf else G2)(**kw).fit(Z, Y)
    if clf:
        return lambda x: float(m.predict_proba(sc.transform([x]))[0][1])
    return lambda x: float(m.predict(sc.transform([x]))[0])


def _acc(dg, st, lab, p, y, mu):
    g = lambda k, v: dg.__setitem__(f"{lab}_{k}", dg.get(f"{lab}_{k}", 0.0) + v)
    g("n", 1)
    if lab in CLF:
        q, qb = min(max(p, 1e-6), 1 - 1e-6), min(max(mu, 1e-6), 1 - 1e-6)
        g("pos", y)
        g("ll", -(y * math.log(q) + (1 - y) * math.log(1 - q)))
        g("llb", -(y * math.log(qb) + (1 - y) * math.log(1 - qb)))
        prev = st["oos"].setdefault(lab, [])           # exact Mann-Whitney U, counted once per pair as it arrives
        g("U", sum((1.0 if (p > pp if y else pp > p) else 0.5 if p == pp else 0.0) for pp, yy in prev if yy != y))
        prev.append((p, y))
    else:
        for k, v in (("sp", p), ("sy", y), ("spp", p * p), ("syy", y * y), ("spy", p * y), ("sse", (y - p) ** 2), ("sseb", (y - mu) ** 2)):
            g(k, v)


def run_fc(bars, ex, lo, hi, model):
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    st = STORE.setdefault(f"{model}|{ex.name}", {"rec": {}, "X": [], "Y": {k: [] for k in LABELS}, "D": [], "oos": {}})
    rec = st["rec"]
    sim, sh = _Sim(ex), {"NB": _Sim(ex), "OT": _Sim(ex)}
    dg = {"days": 0, "oos_days": 0, "sel_NB": 0, "sel_OT": 0, "sel_none": 0, "per_n": 0, "per_s": 0.0, "per_ss": 0.0}
    hist, prev_close, yd, pb, fits = [], None, 0, None, None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = yd, _sgn(C[b] - O[a])
        sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-LOOK:]) / LOOK for mm in moves} \
            if len(hist) >= LOOK and prev_close is not None else None
        ctx = {"op": op, "pc": prev_close, "sig": sig, "yd0": yd0}
        nets, ntr = {}, {}
        for m, s0 in sh.items():                         # standalone modules on this day (labels; never traded)
            n0 = len(s0.closed)
            _day(bars, ex, s0, a, b, ctx, m, {m}, {k: 0 for k in ("nb_rev_ot", "ot_rev_nb", "nb_take", "ot_take", "nb_busy", "ot_busy", "c_block")})
            nets[m], ntr[m] = round(sum(x.net for x in s0.closed[n0:]), 2), len(s0.closed) > n0
        past = [rec[x] for x in sorted(rec) if x < d]
        x = features(bars, a, pb, past) if len(past) >= 22 and b - a > 60 else None
        elig = set()
        if a >= lo:
            dg["days"] += 1
            if fits is None:                             # refit once per segment, on earlier segments' days only
                ok = [i for i, dd in enumerate(st["D"]) if dd < d]
                fits = {}
                if len(ok) >= MIN_TRAIN:
                    for lab in LABELS:
                        rows = [(st["X"][i], st["Y"][lab][i]) for i in ok if st["Y"][lab][i] is not None]
                        if len(rows) >= 50:
                            Y = [r[1] for r in rows]
                            fits[lab] = (_fit(model, lab, [r[0] for r in rows], Y, st["Y"][lab]), sum(Y) / len(Y))
            if x is not None:
                atr = sum(r["rng"] for r in past[-20:]) / 20
                y = labels(bars, a, b, ex, atr, nets["NB"], nets["OT"], ntr["NB"], ntr["OT"])
                if fits:
                    dg["oos_days"] += 1
                    pr = {lab: f(x) for lab, (f, mu) in fits.items()}
                    for lab, (f, mu) in fits.items():
                        if y[lab] is not None:
                            _acc(dg, st, lab, pr[lab], y[lab], mu)
                    if "NB" in pr and "OT" in pr:
                        best = "NB" if pr["NB"] >= pr["OT"] else "OT"
                        elig = {best} if pr[best] > 0 else set()
                        dg["sel_" + (best if elig else "none")] += 1
                    if "PER" in pr and y["PER"] is not None:  # persistence trade 10:00 -> 15:59, gross minus round-trip cost
                        s = _sgn(C[a + 29] - O[a]) * (1 if pr["PER"] >= 0.5 else -1)
                        net = (s * (C[b] - O[a + 30]) - 2 * ex.stop_slip_ticks * ex.tick) * ex.point_value - 2 * ex.commission_per_side
                        dg["per_n"] += 1; dg["per_s"] += net; dg["per_ss"] += net * net
                st["X"].append(x); st["D"].append(d)
                for lab in LABELS:
                    st["Y"][lab].append(y[lab])
            _day(bars, ex, sim, a, b, ctx, "B", elig, {k: 0 for k in ("nb_rev_ot", "ot_rev_nb", "nb_take", "ot_take", "nb_busy", "ot_busy", "c_block")})
        if d not in rec:
            rv2 = sum(_lr(C, j) ** 2 for j in range(a + 1, b + 1))
            rec[d] = {"d": d, "rng": max(H[a:b + 1]) - min(L[a:b + 1]), "lv": math.log(rv2) if rv2 > 0 else -20.0,
                      "orv": sum(V[a:a + 30]), "c": C[b], "ret": C[b] - O[a], "nb": nets["NB"], "ot": nets["OT"],
                      "cl": (C[b] - min(L[a:b + 1])) / (max(H[a:b + 1]) - min(L[a:b + 1])) if max(H[a:b + 1]) > min(L[a:b + 1]) else 0.5}
        hist.append(moves)
        prev_close, pb = C[b], b
    for k in list(dg):
        if isinstance(dg[k], float):
            dg[k] = round(dg[k], 4)
    return sim.closed, dg


def exact_auc(n, pos, U):
    """AUC = U / (P N) with the Hanley-McNeil standard error."""
    P, N = pos, n - pos
    if not P or not N:
        return None, None
    auc = U / (P * N)
    q1, q2 = auc / (2 - auc), 2 * auc * auc / (1 + auc)
    return auc, math.sqrt((auc * (1 - auc) + (P - 1) * (q1 - auc * auc) + (N - 1) * (q2 - auc * auc)) / (P * N))
