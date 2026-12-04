"""PRED-1 feature predictability (pre-registered: research/prereg/PRED-1-FEATURE-PREDICTABILITY.md @ e63a830).

Runs INSIDE QuantConnect: features, labels and models never leave the cloud; only summable statistics are returned in
diag. Walk-forward: each contract segment is predicted by a model fitted on samples from EARLIER segments only (minus a
1-session embargo), refit at every segment start; segments arrive in chronological order.
"""
from __future__ import annotations

import math
from typing import Dict, List

try:
    from .ext import _Sim, _days, _mod
except ImportError:                                      # cloud bundle: amd/ext.py is merged into amd_core.py
    from .core import _Sim, _days, _mod

CHECKS = [600 + 30 * i for i in range(11)]              # 10:00 .. 15:00 bar CLOSE (minute of day)
H, MIN_TRAIN, NBINS = 60, 2000, 20
PSTORE: Dict[str, dict] = {}                            # (own name: shares amd_model.py with unified.STORE) model id -> {"X": [...], "y": [...], "d": [...]} across segments


def _phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _lr(c, j):
    return math.log(c[j] / c[j - 1]) if c[j] > 0 and c[j - 1] > 0 else 0.0


def samples(bars, lo, hi):
    """Causal features at every checkpoint of sessions starting at or after lo. Returns rows of
    (day, k, x[15], y, entry_bar, exit_bar, fwd_ret)."""
    T, O, Hh, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    days = _days(T, 0, hi)
    hist = []                                            # per session: {"rv": daily RV, "v30": {ci: vol}, "ab": {ci: absorb}}
    out, prev_close = [], None
    for d, a, b in days:
        sess = {"rv": math.sqrt(sum(_lr(C, j) ** 2 for j in range(a + 1, b + 1))), "v30": {}, "ab": {}}
        cum_pv = cum_v = 0.0
        vw_upto = {}
        for j in range(a, b + 1):
            cum_pv += (Hh[j] + L[j] + C[j]) / 3.0 * V[j]; cum_v += V[j]
            vw_upto[j] = cum_pv / cum_v if cum_v > 0 else C[j]
        for ci, cm in enumerate(CHECKS):
            k = a + (cm - 570) - 1
            if k + 1 > b or _mod(T[k]) != cm - 1 or k - 60 < 0:
                continue
            v30 = sum(V[k - 29:k + 1]); rng30 = max(Hh[k - 29:k + 1]) - min(L[k - 29:k + 1])
            ab = v30 / rng30 if rng30 > 0 else None
            sess["v30"][ci], sess["ab"][ci] = v30, ab
            if a < lo or len(hist) < 10 or prev_close is None:
                continue
            pv = [h["v30"].get(ci) for h in hist[-10:]]
            pa = sorted(x for x in (h["ab"].get(ci) for h in hist[-10:]) if x)
            if None in pv or not pa or ab is None:
                continue
            r1 = [_lr(C, j) for j in range(k - 29, k + 1)]
            rv30 = math.sqrt(sum(x * x for x in r1)); s1 = rv30 / math.sqrt(30) or 1e-9
            bvc = sum(V[j] * (2 * _phi(_lr(C, j) / s1) - 1) for j in range(k - 29, k + 1)) / v30 if v30 > 0 else 0.0
            rvday = math.sqrt(sum(_lr(C, j) ** 2 for j in range(a + 1, k + 1))) or 1e-9
            hi_s, lo_s = max(Hh[a:k + 1]), min(L[a:k + 1])
            x = [math.log(C[k] / C[k - 5]), math.log(C[k] / C[k - 15]), math.log(C[k] / C[k - 30]), math.log(C[k] / C[k - 60]),
                 math.log(C[k] / O[a]), math.log(O[a] / prev_close), rv30, rvday, sum(h["rv"] for h in hist[-5:]) / 5,
                 v30 / (sum(pv) / 10) if sum(pv) > 0 else 1.0, bvc, (C[k] - vw_upto[k]) / (C[k] * rvday),
                 (C[k] - lo_s) / (hi_s - lo_s) if hi_s > lo_s else 0.5, ab / pa[len(pa) // 2], float(ci)]
            e = min(k + H, b)
            entry = O[k + 1]
            out.append((d, k, x, 1 if C[e] > entry else 0, k + 1, e, C[e] / entry - 1.0))
        hist.append(sess)
        prev_close = C[b]
    return out


def _fit(model, X, y):
    if model == "BASE":
        p = sum(y) / len(y)
        return lambda Z: [p] * len(Z)
    from sklearn.preprocessing import StandardScaler
    if model == "MOM":
        X = [[r[2]] for r in X]
    sc = StandardScaler().fit(X)
    if model in ("MOM", "LOGIT"):
        from sklearn.linear_model import LogisticRegression
        m = LogisticRegression(C=1.0, max_iter=1000).fit(sc.transform(X), y)
    else:
        from sklearn.ensemble import HistGradientBoostingClassifier
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0).fit(sc.transform(X), y)
    sel = (lambda Z: [[r[2]] for r in Z]) if model == "MOM" else (lambda Z: Z)
    return lambda Z: [float(p[1]) for p in m.predict_proba(sc.transform(sel(Z)))]


def run_pred(bars, ex, lo, hi, model):
    st = PSTORE.setdefault(f"{model}|{ex.name}", {"X": [], "y": [], "d": []})   # one store per job (model x cost model)
    rows = samples(bars, lo, hi)
    diag = {"oos_n": 0, "oos_pos": 0, "ll_sum": 0.0, "br_sum": 0.0, "sx": 0.0, "sy": 0.0, "sxx": 0.0, "syy": 0.0, "sxy": 0.0, "segments_predicted": 0,
            "train_n_last": 0}
    for i in range(NBINS):
        diag[f"b{i:02d}n"] = 0; diag[f"b{i:02d}p"] = 0
    sim = _Sim(ex)
    if rows:
        d_first = rows[0][0]
        prior_days = sorted(set(dd for dd in st["d"] if dd < d_first))
        cut = prior_days[-1] if prior_days else None      # 1-session embargo: drop the last session before the segment
        idx = [i for i, dd in enumerate(st["d"]) if dd < d_first and dd != cut]
        if len(idx) >= MIN_TRAIN and len(set(st["y"][i] for i in idx)) == 2:
            f = _fit(model, [st["X"][i] for i in idx], [st["y"][i] for i in idx])
            ps = f([r[2] for r in rows])
            diag["segments_predicted"] = 1; diag["train_n_last"] = len(idx)
            busy_until = -1
            for (d, k, x, y, en, e, fr), p in zip(rows, ps):
                q = min(max(p, 1e-6), 1 - 1e-6)
                diag["oos_n"] += 1; diag["oos_pos"] += y
                diag["ll_sum"] -= y * math.log(q) + (1 - y) * math.log(1 - q); diag["br_sum"] += (p - y) ** 2
                bi = min(NBINS - 1, int(p * NBINS)); diag[f"b{bi:02d}n"] += 1; diag[f"b{bi:02d}p"] += y
                xv = p - 0.5
                diag["sx"] += xv; diag["sy"] += fr; diag["sxx"] += xv * xv; diag["syy"] += fr * fr; diag["sxy"] += xv * fr
                side = 1 if p >= 0.55 else -1 if p <= 0.45 else 0
                if side and en > busy_until:
                    sim.enter(en, bars["t"][en], side, bars["o"][en], None, None)
                    for j in range(en, e + 1):
                        sim.bar(j, bars["t"][j], bars["o"][j], bars["h"][j], bars["l"][j], bars["c"][j], first=(j == en))
                    sim.market_exit(e, bars["t"][e], bars["c"][e], "TIME")
                    busy_until = e
    for d, k, x, y, en, e, fr in rows:
        st["X"].append(x); st["y"].append(y); st["d"].append(d)
    return sim.closed, diag


def auc_from_bins(diag):
    """AUC from binned (n, positives) counts, ties within a bin counted half; Hanley-McNeil standard error."""
    bins = [(diag[f"b{i:02d}n"], diag[f"b{i:02d}p"]) for i in range(NBINS)]
    P = sum(p for _, p in bins); N = sum(n - p for n, p in bins)
    if not P or not N:
        return None, None
    neg_below = 0.0; s = 0.0
    for n, p in bins:
        neg = n - p
        s += p * (neg_below + 0.5 * neg)
        neg_below += neg
    auc = s / (P * N)
    q1, q2 = auc / (2 - auc), 2 * auc * auc / (1 + auc)
    se = math.sqrt((auc * (1 - auc) + (P - 1) * (q1 - auc * auc) + (N - 1) * (q2 - auc * auc)) / (P * N))
    return auc, se
