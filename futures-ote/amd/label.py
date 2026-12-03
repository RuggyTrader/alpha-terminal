"""ALPHA TERMINAL — discretionary setup labelling study (AMD + STDV + CVD + PD arrays). SIMULATED research only.

Builds candidate setups from 1-minute MNQ bars with the same causal definitions as amd/core.py and amd/v2.py, freezes
each at a DECISION TIME, and draws a chart that shows only information available at that moment. The outcome is
computed separately and is never drawn on the decision chart.

Decision time: the first 1-minute bar after the projection is usable (5m / 15m leg confirmed) whose wick reaches STDV
-2 of the manipulation leg, while the leg is still valid (origin not retaken, inside the projection's life, outside the
16:10-18:00 New York flat window). The proposed order is a limit at STDV -2.5 (the user's entry level).

Proposals shown to the labeller (the algorithm's own take / skip and scalp / extended calls are hidden from the chart):
  entry      limit at STDV -2.5
  stop       structural: beyond the nearest confirmed 1m / 5m / 15m swing lying 0.25-1.5 legs beyond the entry, else
             0.5 x leg beyond the entry; 0.1 x ATR(1m) buffer
  targets    internal: nearest untaken confirmed 1m swing in the trade direction >= 1R; external: nearest untaken HTF swing /
             session / previous-day pool >= 2R; plus STDV 0 and 1 of the leg
Algorithm decision (hidden, compared with the labels later):
  take       if the leg swept an accumulation range (strict AMD rule), otherwise skip ("no range sweep")
  class      extended if the leg is 15m and an external target >= 3R exists, otherwise scalp
"""
from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional

from .core import LEVELS, fib, htf, fractals, pools, setups, PDArrays, session_of
from .v2 import tv_cvd
from ote_engine.indicators import atr, round_to_mintick

TICK = 0.25
LIFE = {5: 390, 15: 1380}


def _flat(t) -> bool:
    m = t.hour * 60 + t.minute
    return 969 <= m < 1080


def candidates(bars: Dict[str, list], lo: int = 0, hi: Optional[int] = None) -> List[Dict[str, Any]]:
    """Every 5m / 15m manipulation leg whose decision bar falls in [lo, hi). Causal: only data up to the decision bar
    is used for every field except those under 'out' (filled by outcome())."""
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    n = len(C)
    hi = n if hi is None else hi
    A = atr(H, L, C, 14)
    S, hsw, ext = [], {5: None, 15: None}, {}
    for tf in (5, 15):
        X = htf(T, O, H, L, C, tf)
        sh, sl_ = fractals(X["h"], X["l"], 2)
        P = pools(T, H, L, X, sh, sl_)
        ext[tf] = P
        hsw[tf] = {"h": [(X["av"][cj], p, X["s"][m]) for m, p, cj in sh if cj < len(X["av"])],
                   "l": [(X["av"][cj], p, X["s"][m]) for m, p, cj in sl_ if cj < len(X["av"])]}
        for s in setups(T, O, H, L, C, X, tf, P, False):
            S.append(s)
    fh, fl = fractals(H, L, 3)
    sw1 = {1: sorted((cj, p, m) for m, p, cj in fh), -1: sorted((cj, p, m) for m, p, cj in fl)}
    out = []
    for s in S:
        r, k0, tf = s["r"], s["k0"], s["tf"]
        if k0 >= n:
            continue
        leg = abs(s["p1"] - s["p2"])
        p2l, p25 = fib(s["p1"], s["p2"], -2.0), fib(s["p1"], s["p2"], -2.5)
        seen = min(L[s["ext"]:k0 + 1]) if r > 0 else max(H[s["ext"]:k0 + 1])
        if r * (seen - p2l) <= 0:                       # -2 already reached before the leg was confirmable
            continue
        d = None
        for k in range(k0, min(n, k0 + LIFE[tf])):
            if r * ((H[k] if r > 0 else L[k]) - s["p1"]) >= 0:
                break                                   # leg origin retaken: projection invalid
            if r * ((L[k] if r > 0 else H[k]) - p2l) <= 0:
                d = k
                break
        if d is None or not (lo <= d < hi) or _flat(T[d]) or A[d] is None:
            continue
        a = A[d]
        entry = round_to_mintick(p25, TICK)
        key = "l" if r > 0 else "h"
        st = [p for cj, p, m in sw1[-r] if cj <= d] + [p for av, p, m in hsw[5][key] + hsw[15][key] if av <= d]
        st = [p for p in st if 0.25 * leg <= r * (entry - p) <= 1.5 * leg]
        stop_s = (max(st) if r > 0 else min(st)) if st else None          # nearest structure 0.25-1.5 legs beyond the entry
        stop = round_to_mintick((stop_s if stop_s is not None else entry - r * 0.5 * leg) - r * 0.1 * a, TICK)
        risk = r * (entry - stop)
        if risk < 2 * TICK:
            continue
        ins = [p for cj, p, m in sw1[r] if cj <= d and r * (p - entry) >= risk                       # untaken 1m swings
               and (max(H[m + 1:d + 1]) < p if r > 0 else min(L[m + 1:d + 1]) > p)]
        t_int = (min(ins) if r > 0 else max(ins)) if ins else None
        exs = [q["p"] for q in ext[15] + ext[5] if q["side"] == r and q["k0"] <= d and (q["kt"] is None or q["kt"] > d)
               and r * (q["p"] - entry) >= 2 * risk]
        t_ext = (min(exs) if r > 0 else max(exs)) if exs else None
        other = [{"tf": u["tf"], "r": u["r"], "p1": u["p1"], "p2": u["p2"]} for u in S          # every active projection
                 if u is not s and u["k0"] <= d < u["k0"] + LIFE[u["tf"]]]
        conf = [o for o in other if any(abs(entry - fib(o["p1"], o["p2"], x)) <= 0.1 * min(leg, abs(o["p1"] - o["p2"]))
                                        for x in LEVELS if x <= 0)]
        alg_take = bool(s["box"])
        alg_cls = "extended" if tf == 15 and t_ext is not None and r * (t_ext - entry) >= 3 * risk else "scalp"
        out.append({
            "id": f"{tf}:{r}:{s['ext']}", "d": d, "t": str(T[d])[:16], "session": session_of(T[d])[0], "dir": "long" if r > 0 else "short",
            "r": r, "tf": tf, "p1": s["p1"], "p2": s["p2"], "org": s["org"], "ext": s["ext"], "k0": k0, "leg": leg, "leg_atr": round(leg / a, 2),
            "swept": s["kinds"], "box": list(s["box"][:2]) if s["box"] else None, "box_k": s["box"][2] if s["box"] else None,
            "entry": entry, "stop": stop, "stop_kind": "structure" if stop_s is not None else "0.5 leg",
            "risk_pts": risk, "t_int": t_int, "t_ext": t_ext, "L0": s["p2"], "L1": s["p1"],
            "rr_int": round(r * (t_int - entry) / risk, 2) if t_int is not None else None,
            "rr_ext": round(r * (t_ext - entry) / risk, 2) if t_ext is not None else None,
            "n_other": len(other), "confluence": len(conf), "other": other[:12],
            "alg_take": alg_take, "alg_reason": "range swept (strict AMD)" if alg_take else "no accumulation-range sweep",
            "alg_class": alg_cls,
        })
    out.sort(key=lambda c: c["d"])
    return out


def outcome(bars: Dict[str, list], c: Dict[str, Any]) -> Dict[str, Any]:
    """What happened after the decision (never shown before labelling). Limit at entry needs a 1-tick trade-through;
    exits: stop / internal / external target, adverse first inside a bar, otherwise flat at 16:10 New York."""
    T, H, L, C = bars["t"], bars["h"], bars["l"], bars["c"]
    r, e, s, n = c["r"], c["entry"], c["stop"], len(C)
    fill = None
    for k in range(c["d"], min(n, c["d"] + LIFE[c["tf"]])):
        if _flat(T[k]):
            break
        if r * ((H[k] if r > 0 else L[k]) - c["L1"]) >= 0:
            break
        if r * ((L[k] if r > 0 else H[k]) - (e - r * TICK)) <= 0:
            fill = k
            break
    res = {"filled": fill is not None, "fill_t": str(T[fill])[:16] if fill is not None else None}
    if fill is None:
        return res
    risk = r * (e - s)
    mfe = mae = 0.0
    first = {"int": None, "ext": None, "stop": None}
    for k in range(fill, n):
        if k > fill and _flat(T[k]):
            res["flat_t"] = str(T[k])[:16]
            break
        lo_, hi_ = (L[k], H[k]) if r > 0 else (H[k], L[k])
        if first["stop"] is None and r * (lo_ - s) <= 0:
            first["stop"] = k
        mae = max(mae, r * (e - lo_))
        if first["stop"] is not None and first["stop"] == k:
            break
        mfe = max(mfe, r * (hi_ - e))
        for nm, tp in (("int", c["t_int"]), ("ext", c["t_ext"])):
            if tp is not None and first[nm] is None and r * (hi_ - tp) >= 0:
                first[nm] = k
    res.update(mfe_r=round(mfe / risk, 2), mae_r=round(mae / risk, 2),
               int_before_stop=first["int"] is not None and (first["stop"] is None or first["int"] < first["stop"]),
               ext_before_stop=first["ext"] is not None and (first["stop"] is None or first["ext"] < first["stop"]),
               stopped=first["stop"] is not None, minutes_held=(first["stop"] or k) - fill)
    return res


def sample(weeks_by_year: Dict[int, List[Any]], k_per_year: int, seed: int = 20261202) -> List[Any]:
    """Objective sample: k weeks per year drawn with a fixed seed (no reference to outcomes)."""
    rnd = random.Random(seed)
    out = []
    for y in sorted(weeks_by_year):
        w = list(weeks_by_year[y])
        rnd.shuffle(w)
        out.extend(w[:k_per_year])
    return out


def pick(cands: List[Dict[str, Any]], want_take: bool, seed: int) -> Optional[Dict[str, Any]]:
    """One candidate from a week: prefer the requested algorithm stratum (take / skip), chosen at random (fixed seed)."""
    if not cands:
        return None
    rnd = random.Random(seed)
    pool = [c for c in cands if c["alg_take"] == want_take] or cands
    return pool[rnd.randrange(len(pool))]


# ---------------------------------------------------------------------------------------------------- chart
def _candles(ax, xs, O, H, L, C, w=0.6):
    for x, o, h, l, c in zip(xs, O, H, L, C):
        col = "#26a69a" if c >= o else "#ef5350"
        ax.vlines(x, l, h, color=col, linewidth=0.8)
        ax.add_patch(__import__("matplotlib.patches").patches.Rectangle((x - w / 2, min(o, c)), w, max(abs(c - o), TICK / 4), color=col))


def _agg(T, O, H, L, C, V, tf, lo, d):
    """tf-minute candles from bars lo..d (the last candle may be incomplete: drawn as it stood at the decision bar)."""
    out = []
    for k in range(lo, d + 1):
        b = T[k].tz_localize(None).floor(f"{tf}min")
        if not out or out[-1][0] != b:
            out.append([b, O[k], H[k], L[k], C[k]])
        else:
            z = out[-1]; z[2] = max(z[2], H[k]); z[3] = min(z[3], L[k]); z[4] = C[k]
    return out


def render(bars: Dict[str, list], c: Dict[str, Any], path: str, title: str = "") -> None:
    """Decision-time chart: 15m structure, 5m AMD + STDV, 1m entry context with PD arrays and proposed orders, TV-style CVD.
    Nothing after the decision bar is drawn; the right margin is shaded as hidden."""
    import matplotlib
    import matplotlib.patches  # noqa: F401
    from matplotlib.figure import Figure                  # no pyplot: works the same in scripts and notebooks
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [0.0] * len(C)
    d, r = c["d"], c["r"]
    fig = Figure(figsize=(15, 15), dpi=72)
    FigureCanvasAgg(fig)
    gs = fig.add_gridspec(4, 1, height_ratios=[2.2, 3, 3, 1.2], hspace=0.35)
    axes = [fig.add_subplot(gs[i]) for i in range(4)]
    lv = {x: fib(c["p1"], c["p2"], x) for x in LEVELS}

    def panel(ax, tf, lo, ttl, show_lv):
        cs = _agg(T, O, H, L, C, V, tf, lo, d)
        xs = list(range(len(cs)))
        _candles(ax, xs, [z[1] for z in cs], [z[2] for z in cs], [z[3] for z in cs], [z[4] for z in cs])
        idx = {z[0]: i for i, z in enumerate(cs)}
        ax.axvspan(len(cs) - 0.5, len(cs) + max(3, len(cs) * 0.12), color="#bbbbbb", alpha=0.35)
        ax.text(len(cs) + 0.5, max(z[2] for z in cs), "hidden\n(after decision)", fontsize=8, va="top", color="#555")
        ax.set_xlim(-1, len(cs) + max(3, len(cs) * 0.12))
        step = max(1, len(cs) // 8)
        ax.set_xticks(xs[::step]); ax.set_xticklabels([z[0].strftime("%m-%d %H:%M") for z in cs[::step]], fontsize=7)
        ax.set_title(ttl, fontsize=10, loc="left")
        ys = [z[3] for z in cs] + [z[2] for z in cs]
        if show_lv:
            ys += [lv[1.0], lv[-3.5]]
        y0, y1 = min(ys) - 0.05 * (max(ys) - min(ys)), max(ys) + 0.05 * (max(ys) - min(ys))
        ax.set_ylim(y0, y1)
        if show_lv:
            for x, p in lv.items():
                ax.axhline(p, color="#1565c0" if x <= 0 else "#6a1b9a", linewidth=1.1 if x in (0, 1, -2.5) else 0.6,
                           linestyle="-" if x in (0, 1, -2.5) else ":")
                if y0 <= p <= y1:
                    ax.text(len(cs) - 0.5, p, f" {x:g}", fontsize=7, color="#1565c0", va="center")
        return idx, cs

    def xof(idx, cs, k, tf):
        b = T[k].tz_localize(None).floor(f"{tf}min")
        return idx.get(b)

    # 15m structure (about 3 days)
    lo15 = max(0, d - 3 * 1380)
    idx15, cs15 = panel(axes[0], 15, lo15, f"15m structure  —  {c['t']} New York  —  confirmed swings to the decision bar", False)
    X = htf(T, O, H, L, C, 15)
    sh, sl_ = fractals(X["h"], X["l"], 2)
    for m, p, cj in sh + sl_:
        if cj < len(X["av"]) and X["av"][cj] <= d and X["s"][m] >= lo15:
            x = xof(idx15, cs15, X["s"][m], 15)
            if x is not None:
                axes[0].plot(x, p, marker="v" if (m, p, cj) in sh else "^", color="#333", markersize=5)
    # 5m AMD + STDV (about 10 hours)
    lo5 = max(0, min(d - 600, c["org"] - 60))
    idx5, cs5 = panel(axes[1], 5, lo5, f"5m AMD and STDV  —  {c['tf']}m manipulation leg (wick to wick), levels 1 … -4.75", True)
    x1, x2 = xof(idx5, cs5, c["org"], 5), xof(idx5, cs5, c["ext"], 5)
    if x1 is not None and x2 is not None:
        axes[1].plot([x1, x2], [c["p1"], c["p2"]], color="#1565c0", linewidth=2.2)
        axes[1].text(x2, c["p2"], "  manipulation extreme (0)", fontsize=8, color="#1565c0")
    if c["box"] and c["box_k"] is not None:
        xb = xof(idx5, cs5, c["box_k"], 5)
        if xb is not None:
            axes[1].add_patch(matplotlib.patches.Rectangle((max(0, xb - 24), c["box"][0]), 24, c["box"][1] - c["box"][0], color="#ffb300", alpha=0.18))
            axes[1].text(max(0, xb - 24), c["box"][1], " accumulation range", fontsize=8, color="#e65100")
    for o in c.get("other", [])[:6]:
        for x in (-1.0, -1.5, -2.0, -2.5, -3.5, -4.0):
            p = fib(o["p1"], o["p2"], x)
            yl = axes[1].get_ylim()
            if yl[0] <= p <= yl[1]:
                axes[1].axhline(p, color="#9e9e9e", linewidth=0.6, linestyle="--")
    axes[1].text(0, axes[1].get_ylim()[0], f"  swept: {', '.join(c['swept']) or '-'}   other active projections (grey dashed): {c['n_other']}"
                 f"   levels overlapping the entry: {c['confluence']}", fontsize=8, va="bottom")
    # 1m entry context
    lo1 = max(0, d - 180)
    idx1, cs1 = panel(axes[2], 1, lo1, "1m entry context  —  PD arrays alive at the decision bar, proposed orders", False)
    A = atr(H, L, C, 14)
    pdt = PDArrays(O, H, L, C, A)
    for k in range(max(0, d - 1500), d + 1):
        pdt.step(k)
    cols = {"F": "#42a5f5", "I": "#ab47bc", "O": "#ffa726", "R": "#66bb6a"}
    names = {"F": "FVG", "I": "IFVG", "O": "OB", "R": "RB"}
    for z in pdt.arr:
        if z["dead"] or z["k"] < lo1:
            continue
        x = xof(idx1, cs1, z["k"], 1)
        if x is None:
            continue
        axes[2].add_patch(matplotlib.patches.Rectangle((x, z["lo"]), len(cs1) - x, z["hi"] - z["lo"], color=cols[z["kind"]], alpha=0.18))
        axes[2].text(x, z["hi"], f"{names[z['kind']]}{'+' if z['pol'] > 0 else '-'}", fontsize=6, color=cols[z["kind"]])
    lines = [("entry -2.5", c["entry"], "#1565c0", "-"), ("stop", c["stop"], "#c62828", "-"), ("STDV 0", c["L0"], "#6a1b9a", ":"),
             ("STDV 1", c["L1"], "#6a1b9a", ":")]
    if c["t_int"] is not None:
        lines.append(("internal target", c["t_int"], "#2e7d32", "--"))
    if c["t_ext"] is not None:
        lines.append(("external target", c["t_ext"], "#1b5e20", "-"))
    ys = [z[3] for z in cs1] + [z[2] for z in cs1] + [c["entry"], c["stop"]]
    for nm, p, col, ls in lines:
        if abs(p - c["entry"]) <= 4 * (max(ys) - min(ys)) + 1e-9:
            axes[2].axhline(p, color=col, linestyle=ls, linewidth=1.2)
            axes[2].text(0, p, f" {nm} {p:.2f}", fontsize=8, color=col, va="bottom")
            ys.append(p)
    axes[2].set_ylim(min(ys) - 0.04 * (max(ys) - min(ys)), max(ys) + 0.04 * (max(ys) - min(ys)))
    # CVD (TradingView-style estimate, daily 18:00 anchor)
    cv = tv_cvd(T, O, C, V, "D")
    xs = list(range(len(cs1)))
    axes[3].plot(xs, [cv[k] for k in range(lo1, d + 1)][:len(xs)], color="#37474f", linewidth=1)
    axes[3].axvspan(len(cs1) - 0.5, len(cs1) + max(3, len(cs1) * 0.12), color="#bbbbbb", alpha=0.35)
    axes[3].set_xlim(axes[2].get_xlim())
    axes[3].set_title("CVD (TradingView-style estimate from 1m bars, resets 18:00 New York)", fontsize=9, loc="left")
    axes[3].set_xticks([])
    rr = lambda v: f"{v:.1f}R" if v is not None else "none ≥ threshold"
    fig.suptitle(title or f"Setup — {c['t']} ({c['session']}) — {c['tf']}m leg, algorithm reads {c['dir'].upper()}", fontsize=13)
    fig.text(0.01, 0.005, f"Proposed: limit {c['entry']:.2f} | stop {c['stop']:.2f} ({c['risk_pts']:.2f} pts, {c['stop_kind']}) | "
             f"internal target {rr(c['rr_int'])} | external target {rr(c['rr_ext'])} | leg {c['leg']:.2f} pts = {c['leg_atr']} ATR(1m)",
             fontsize=9)
    fig.savefig(path, bbox_inches="tight")
