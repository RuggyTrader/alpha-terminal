"""FC-2C calibrated no-trade ranking (pre-registered: research/prereg/FC-2C-CALIBRATED-NO-TRADE.md).

Runs INSIDE QuantConnect; summable statistics only. The FC-1 "neither module profitable" (NONE) classifier (GBM on the 16
FC-1 features, 10:00 decision) is refit at each contract-segment start on EARLIER segments' days only: the older 70% fit
the classifier, the newer 30% fit a Platt calibration (logistic regression on the classifier's log-odds). The traded
system is frozen NB-1 (unified engine, policy NB); a skipped day simply makes NB-1 ineligible for that day.
Variants (one backtest each; the job's trades are NB-1 under that variant):
  BASE  never skip (NB-1 parity control)
  CA    cost-aware abstention: skip when (1 - p) mu0 + p mu1 < 0, i.e. p > mu0 / (mu0 - mu1); p = calibrated P(NONE),
        mu1 / mu0 = training-days mean NB-1 day net when NONE = 1 / 0 (costs included)
  RAND  skip when a date hash < q, q = CA's skip rate on the calibration days (same frequency, no information)
  VOL   skip the quietest days at the same frequency: opening-range / ATR20 below its training q-quantile
"""
from __future__ import annotations

import hashlib
import math
from typing import Dict

try:
    from .ext import _Sim, _days, _mod
    from .unified import _day, LOOK, _sgn
    from .fc import features as fc_features
except ImportError:                                      # cloud bundle: ext in amd_core, unified in amd_model, fc in amd_v2
    from .core import _Sim, _days, _mod
    from .model import _day, LOOK, _sgn
    from .v2 import features as fc_features

VARIANTS = ("BASE", "CA", "RAND", "VOL")
MIN_TRAIN3, CAL_FRAC = 250, 0.3
STORE3: Dict[str, dict] = {}
_ZK3 = ("nb_rev_ot", "ot_rev_nb", "nb_take", "ot_take", "nb_busy", "ot_busy", "c_block")


def h01(d):
    return int(hashlib.sha256(("FC2C|" + str(d)).encode()).hexdigest()[:8], 16) / 2 ** 32


def calib(X, Y, NB):
    """Classifier + Platt calibration + cost-aware threshold + matched skip rate, from training rows in date order."""
    import numpy as np
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    k = int(len(Y) * (1 - CAL_FRAC))
    if len(set(Y[:k])) < 2 or len(set(Y[k:])) < 2:
        return None
    g = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                       random_state=0).fit(np.asarray(X[:k]), Y[:k])
    lo_ = lambda P: np.log(np.clip(P, 1e-6, 1 - 1e-6) / (1 - np.clip(P, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    pl = LogisticRegression(C=1e6, max_iter=1000).fit(lo_(g.predict_proba(np.asarray(X[k:]))[:, 1]), Y[k:])
    f = lambda x: float(pl.predict_proba(lo_(g.predict_proba(np.asarray([x]))[:, 1]))[0][1])
    n1 = [v for v, y in zip(NB, Y) if y]
    n0 = [v for v, y in zip(NB, Y) if not y]
    mu1, mu0 = (sum(n1) / len(n1) if n1 else 0.0), (sum(n0) / len(n0) if n0 else 0.0)
    ps = 1.0 if mu1 >= 0 else (0.0 if mu0 <= 0 else mu0 / (mu0 - mu1))
    q = sum(1 for x in X[k:] if f(x) > ps) / (len(Y) - k)
    vs = sorted(x[5] for x in X)
    vcut = vs[min(int(q * len(vs)), len(vs) - 1)] if q > 0 else -math.inf
    return {"f": f, "ps": ps, "q": q, "vcut": vcut, "base": sum(Y) / len(Y)}


def _t(dg, k, v):
    dg[k] = dg.get(k, 0.0) + v


def _walk(bars, ex, hi, rec):
    """FC-1's daily loop: yields (d, a, b, ctx, nets, past, x) per RTH session, x = FC-1 features at 10:00 (or None);
    standalone frozen NB-1 / ORB-T day nets (labels only, never traded); the day's record is stored after the yield."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    sh = {"NB": _Sim(ex), "OT": _Sim(ex)}
    hist, prev_close, yd, pb = [], None, 0, None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        yd0, yd = yd, _sgn(C[b] - O[a])
        sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-LOOK:]) / LOOK for mm in moves} \
            if len(hist) >= LOOK and prev_close is not None else None
        ctx = {"op": op, "pc": prev_close, "sig": sig, "yd0": yd0}
        nets = {}
        for m, s0 in sh.items():
            n0 = len(s0.closed)
            _day(bars, ex, s0, a, b, ctx, m, {m}, {k: 0 for k in _ZK3})
            nets[m] = round(sum(x.net for x in s0.closed[n0:]), 2)
        past = [rec[x] for x in sorted(rec) if x < d]
        x = fc_features(bars, a, pb, past) if len(past) >= 22 and b - a > 60 else None
        yield d, a, b, ctx, nets, past, x
        if d not in rec:
            rv2 = sum((math.log(C[j] / C[j - 1]) if C[j] > 0 and C[j - 1] > 0 else 0.0) ** 2 for j in range(a + 1, b + 1))
            rec[d] = {"d": d, "rng": max(H[a:b + 1]) - min(L[a:b + 1]), "lv": math.log(rv2) if rv2 > 0 else -20.0,
                      "orv": sum(V[a:a + 30]), "c": C[b], "ret": C[b] - O[a], "nb": nets["NB"], "ot": nets["OT"],
                      "cl": (C[b] - min(L[a:b + 1])) / (max(H[a:b + 1]) - min(L[a:b + 1])) if max(H[a:b + 1]) > min(L[a:b + 1]) else 0.5}
        hist.append(moves)
        prev_close, pb = C[b], b


def _fin(dg):
    for k in list(dg):
        if isinstance(dg[k], float):
            dg[k] = round(dg[k], 4)
    return dg


def run_fc2c(bars, ex, lo, hi, var):
    if var not in VARIANTS:
        raise ValueError(var)
    T = bars["t"]
    st = STORE3.setdefault(f"{var}|{ex.name}", {"rec": {}, "X": [], "Y": [], "NB": [], "D": [], "oos": []})
    sim = _Sim(ex)
    dg = {"days": 0, "pred_days": 0, "skip": 0, "skip_ca": 0}
    fit, wk_d = False, set()
    for d, a, b, ctx, nets, past, x in _walk(bars, ex, hi, st["rec"]):
        if a < lo:
            continue
        skip = False
        dg["days"] += 1
        wk_d.add(tuple(T[a].isocalendar())[:2])
        if fit is False:                                 # refit once per segment, on earlier segments' days only
            fit = calib(st["X"], st["Y"], st["NB"]) if len(st["D"]) >= MIN_TRAIN3 else None
        if x is not None:
            y = 1 if max(nets["NB"], nets["OT"]) <= 0 else 0
            if fit:
                p = fit["f"](x)
                ca = p > fit["ps"]
                skip = {"BASE": False, "CA": ca, "RAND": h01(d) < fit["q"], "VOL": x[5] < fit["vcut"]}[var]
                dg["pred_days"] += 1; dg["skip"] += int(skip); dg["skip_ca"] += int(ca)
                qb = min(max(fit["base"], 1e-6), 1 - 1e-6); qq = min(max(p, 1e-6), 1 - 1e-6)
                _t(dg, "n", 1); _t(dg, "pos", y); _t(dg, "sp", p)
                _t(dg, "ll", -(y * math.log(qq) + (1 - y) * math.log(1 - qq)))
                _t(dg, "llb", -(y * math.log(qb) + (1 - y) * math.log(1 - qb)))
                _t(dg, "br", (p - y) ** 2); _t(dg, "brb", (fit["base"] - y) ** 2)
                _t(dg, "U", sum((1.0 if (p > pp if y else pp > p) else 0.5 if p == pp else 0.0) for pp, yy in st["oos"] if yy != y))
                st["oos"].append((p, y))
                for m, k in (("NB", "nbd"), ("OT", "otd")):  # paired day-level change vs never skipping
                    dlt = -nets[m] if skip else 0.0
                    _t(dg, k + "_s", dlt); _t(dg, k + "_ss", dlt * dlt)
            st["X"].append(x); st["Y"].append(y); st["NB"].append(nets["NB"]); st["D"].append(d)
        _day(bars, ex, sim, a, b, ctx, "B", set() if skip else {"NB"}, {k: 0 for k in _ZK3})
    dg["wk_seg"] = len(wk_d)
    dg["wk_act"] = len({tuple(z.entry_time.isocalendar())[:2] for z in sim.closed} & wk_d)
    return sim.closed, _fin(dg)
