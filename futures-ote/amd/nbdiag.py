"""ALPHA TERMINAL — NB-1 profitability diagnosis (research only; uses hindsight for ANALYSIS, never for trading rules).

job N:DIAG:X:NOISE@B. For every frozen NB-1 trade: entry context (nbx.features), path metrics (time to the best price,
first-30-minute adverse move, what an entry one check earlier would have paid), exit quality (unrealised profit surrendered,
what happened after the exit until the close) and, for days without a trade, how large the move was. Aggregated into
tables so the result fits one QuantConnect log.
"""
from __future__ import annotations

from typing import Dict, List

PV = 2.0


def annotate(bars, trades):
    """Attach x.dx (dict of path metrics, $ per contract) to each trade. Uses bars after the entry: analysis only."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    try:
        from .ext import _days
    except ImportError:
        from .core import _days
    ends = {}
    for d, a, b in _days(T, 0, len(T)):
        for k in range(a, b + 1):
            ends[k] = (a, b)
    for x in trades:
        if x.entry_bar not in ends:
            continue
        a, b = ends[x.entry_bar]
        r, e, q = x.side, x.entry_bar, x.exit_bar
        best, tb = -1e9, e
        for k in range(e, q + 1):
            fav = (H[k] - x.entry) if r > 0 else (x.entry - L[k])
            if fav > best:
                best, tb = fav, k
        adv30 = max(((x.entry - L[k]) if r > 0 else (H[k] - x.entry)) for k in range(e, min(q, e + 29) + 1))
        post_max = max([((H[k] - x.exit) if r > 0 else (x.exit - L[k])) for k in range(q + 1, b + 1)] or [0.0])
        k_prev = e - 31                                   # the previous :00/:30 check bar (one check earlier)
        early = r * (x.entry - C[k_prev]) * PV if k_prev >= a else None
        x.dx = {"t_mfe": tb - e, "hold": q - e, "adv30": round(adv30 * PV, 1), "giveback": round(best * PV - max(x.gross, 0.0), 1),
                "post_close": round(r * (C[b] - x.exit) * PV, 1), "post_max": round(post_max * PV, 1),
                "early": None if early is None else round(early, 1),
                "day_move": round(r * (C[b] - O[a]) * PV, 1)}
    return trades


def missed(bars, trades, look=14):
    """RTH days with no NB-1 trade: list of |close - open| in $ per contract and the move in units of the day's band."""
    T, O, C = bars["t"], bars["o"], bars["c"]
    try:
        from .ext import _days, _mod
    except ImportError:
        from .core import _days, _mod
    traded = {x.entry_bar for x in trades}
    hist: List[Dict[int, float]] = []
    out = []
    for d, a, b in _days(T, 0, len(T)):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if len(hist) >= look and not any(a <= k <= b for k in traded):
            s_close = sum(h.get(max(moves), 0.0) for h in hist[-look:]) / look
            mv = abs(C[b] - op)
            out.append((round(mv * PV, 1), round(mv / (op * s_close), 2) if s_close > 0 else None))
        hist.append(moves)
    return out


def _bucket(trades, key, edges):
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        v = [x.net for x in trades if key(x) is not None and lo <= key(x) < hi]
        out.append([lo, hi, len(v), round(sum(v), 1), round(sum(v) / len(v), 2) if v else None])
    return out


def report(trades, miss, cut):
    import pandas as pd
    tr = [x for x in trades if getattr(x, "dx", None) and getattr(x, "feat", None)]
    c = pd.Timestamp(cut)
    isv = lambda x: pd.Timestamp(x.entry_time).tz_localize(None) >= c
    w = [x for x in tr if x.net > 0]
    lo = [x for x in tr if x.net <= 0]
    s = lambda v: round(sum(v), 1)
    m = lambda v: round(sum(v) / len(v), 1) if v else None
    out = {"n": len(tr), "net": s(x.net for x in tr), "gross": s(x.gross for x in tr), "costs": s(x.gross - x.net for x in tr),
           "wins": [len(w), s(x.net for x in w)], "losses": [len(lo), s(x.net for x in lo)]}
    # exit quality
    out["giveback"] = {"all": s(x.dx["giveback"] for x in tr), "winners": s(x.dx["giveback"] for x in w),
                       "losers_once_up": s(x.dx["giveback"] for x in lo if x.mfe_points * PV >= 50),
                       "capture_winners_pct": round(100 * sum(max(x.gross, 0) for x in w) / max(1e-9, sum(x.mfe_points * PV for x in w)), 1)}
    out["post_exit"] = {}
    for rs in sorted({x.reason for x in tr}):
        g = [x for x in tr if x.reason == rs]
        out["post_exit"][rs] = [len(g), m([x.dx["post_close"] for x in g]), m([x.dx["post_max"] for x in g]), s(x.net for x in g)]
    # entry timing
    e = [x for x in tr if x.dx["early"] is not None]
    out["entry_one_check_earlier"] = {"n": len(e), "avg_$": m([x.dx["early"] for x in e]),
                                      "share_positive_pct": round(100 * sum(x.dx["early"] > 0 for x in e) / max(1, len(e)), 1)}
    out["adv_first30_$"] = {"winners": m([x.dx["adv30"] for x in w]), "losers": m([x.dx["adv30"] for x in lo])}
    out["t_mfe_min"] = {"winners": m([x.dx["t_mfe"] for x in w]), "losers": m([x.dx["t_mfe"] for x in lo])}
    out["hold_min"] = {"winners": m([x.dx["hold"] for x in w]), "losers": m([x.dx["hold"] for x in lo])}
    # conditions (train | validation avg net per trade)
    def both(key, edges):
        return {"train": _bucket([x for x in tr if not isv(x)], key, edges), "val": _bucket([x for x in tr if isv(x)], key, edges)}
    f = lambda k: (lambda x: x.feat.get(k))
    out["by_move_from_open_bp"] = both(f("move_bp"), [-1e9, 40, 70, 100, 150, 1e9])
    out["by_disp_sigma"] = both(f("disp_sig"), [-1e9, 0.1, 0.3, 0.6, 1.0, 1e9])
    out["by_band_pct"] = both(f("band_pct"), [0, 0.35, 0.5, 0.7, 1.0, 9])
    out["by_minute"] = both(f("minute"), [600, 630, 690, 780, 870, 960])
    out["by_prev_day_with"] = both(f("trend_prev"), [0, 1, 2])
    out["by_orb_agree"] = both(f("orb_agree"), [0, 1, 2])
    out["by_vwap_bp"] = both(f("vwap_bp"), [-1e9, 20, 40, 70, 1e9])
    out["by_weekday"] = both(lambda x: pd.Timestamp(x.entry_time).weekday(), [0, 1, 2, 3, 4, 5])
    out["by_day_move_$"] = both(lambda x: x.dx["day_move"], [-1e9, -200, 0, 200, 600, 1e9])
    # extremes: feature means of the 50 best and 50 worst trades vs all
    keys = ("move_bp", "disp_sig", "band_pct", "minute", "vwap_bp", "gap_bp", "trend_prev")
    srt = sorted(tr, key=lambda x: x.net)
    for name, g in (("worst50", srt[:50]), ("best50", srt[-50:]), ("all", tr)):
        out.setdefault("extremes", {})[name] = {k: m([x.feat[k] for x in g if x.feat.get(k) is not None]) for k in keys}
        out["extremes"][name]["hold"] = m([x.dx["hold"] for x in g])
    # missed opportunities
    big = [mv for mv, u in miss if u is not None and u >= 2.0]
    out["no_trade_days"] = {"n": len(miss), "move_ge_2_bands": len(big), "avg_abs_move_$": m([mv for mv, _ in miss]),
                            "avg_abs_move_big_$": m(big)}
    return out


def day_rows(bars, lo, hi, look=14):
    """Cross-market / entry-quality research (2026-12-02): one compact row per RTH day in [lo, hi) with >= `look` days of
    history. Prices in basis points of the 09:30 open (ints); everything a row holds is known by the minute it names, except
    the 'cl', 'hi', 'lo', 'vd', 'scl' outcome fields. Fields: date, open, prev RTH close, close at 10:00, 10:30, 12:00, 15:30
    bar closes, RTH close, RTH high, RTH low, first-30-min high, low, overnight high, low (18:00 ET .. 09:29), first-30-min
    volume, RTH volume, NB-1 sigma at 10:00 and 15:30 (bp x10)."""
    try:
        from .ext import _days, _mod
    except ImportError:                                  # cloud bundle: amd/ext.py rides in amd_core.py
        from .core import _days, _mod
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [0.0] * len(C)
    hist, rows, prev = [], [], None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        at = {_mod(T[k]) + 1: k for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and prev is not None:
            bp = lambda x: round(1e4 * (x / op - 1.0))
            sg = lambda mm: round(1e5 * sum(h.get(mm, 0.0) for h in hist[-look:]) / look)
            cm = lambda mm: bp(C[at[mm]]) if mm in at else ""
            f30 = [k for k in range(a, b + 1) if _mod(T[k]) < 600]
            on = [k for k in range(prev[1] + 1, a)]
            rows.append(",".join(str(v) for v in (
                d, round(op, 4), bp(prev[0]), cm(600), cm(630), cm(720), cm(930), bp(C[b]),
                bp(max(H[a:b + 1])), bp(min(L[a:b + 1])), bp(max(H[k] for k in f30)), bp(min(L[k] for k in f30)),
                bp(max(H[k] for k in on)) if on else "", bp(min(L[k] for k in on)) if on else "",
                round(sum(V[k] or 0 for k in f30)), round(sum(V[k] or 0 for k in range(a, b + 1))), sg(600), sg(930))))
        hist.append(moves)
        prev = (C[b], b)
    return rows


def day_summary(rows, trades, cut, look=14):
    """Entry-quality / trend-day predictability (2026-12-03). Features known by 10:30 ET, quintile edges fitted on TRAIN
    days only (< cut), then applied to train and validation. Outcomes: 'cont' = close - 10:30 close in the direction of the
    10:30 displacement from the open (bp); 'trend' = % of days whose |close - open| exceeds 2x the 15:30 noise sigma;
    'nb' = frozen NB-1 net $ per day (all days, 0 when flat)."""
    import pandas as pd
    c = pd.Timestamp(cut).date()
    nb = {}
    for x in trades:
        d = (pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).date()
        nb[d] = nb.get(d, 0.0) + x.net
    D, v30h = [], []
    for r in rows:
        f = r.split(",")
        d = pd.Timestamp(f[0]).date()
        num = lambda i: float(f[i]) if f[i] != "" else None
        pc, c10, c1030, cl, s10, s930, v30 = num(2), num(3), num(4), num(7), num(16), num(17), num(14)
        onh, onl = num(12), num(13)
        if None in (c10, c1030, cl) or not s10 or not s930:
            v30h.append(v30 or 0.0)
            continue
        vr = v30 / (sum(v30h[-look:]) / look) if len(v30h) >= look and sum(v30h[-look:]) > 0 else None
        v30h.append(v30 or 0.0)
        dirn = 1 if c1030 > 0 else -1 if c1030 < 0 else 0
        s10b, s930b = s10 / 10.0, s930 / 10.0
        D.append({"d": d, "val": d >= c, "gap": -pc, "gap_with": (-pc) * dirn, "disp10": c10 / s10b, "disp1030": c1030 / s10b,
                  "persist": (1.0 if c10 * c1030 > 0 else 0.0), "onr": (onh - onl) / s10b if onh is not None and onl is not None else None,
                  "vr": vr, "s10": s10b, "cont": dirn * (cl - c1030), "trend": 100.0 * (abs(cl) > 2 * s930b), "nb": nb.get(d, 0.0)})
    out = {"days": [sum(not x["val"] for x in D), sum(x["val"] for x in D)]}
    for feat in ("gap", "gap_with", "disp10", "disp1030", "persist", "onr", "vr", "s10"):
        tr = sorted(abs(x[feat]) if feat in ("disp10", "disp1030") else x[feat] for x in D if not x["val"] and x[feat] is not None)
        if not tr:
            continue
        key = (lambda x: abs(x[feat])) if feat in ("disp10", "disp1030") else (lambda x: x[feat])
        edges = sorted(set([tr[int(q * (len(tr) - 1))] for q in (0.2, 0.4, 0.6, 0.8)])) if feat != "persist" else [0.5]
        res = {}
        for part in ("train", "val"):
            rowsb = []
            for b in range(len(edges) + 1):
                lo_, hi_ = (edges[b - 1] if b else -1e18), (edges[b] if b < len(edges) else 1e18)
                g = [x for x in D if x["val"] == (part == "val") and x[feat] is not None and lo_ <= key(x) < hi_]
                if g:
                    m = lambda k: round(sum(x[k] for x in g) / len(g), 1)
                    rowsb.append([len(g), m("cont"), m("trend"), m("nb")])
            res[part] = rowsb
        out[feat] = {"edges": [round(e, 2) for e in edges], **res}
    return out
