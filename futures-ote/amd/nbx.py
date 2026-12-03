"""ALPHA TERMINAL — NB-1 research jobs (2026-12-02). SIMULATED only. NB-1 itself (amd/ext.py run_noise, item X:NOISE@B)
is FROZEN and is only called, never modified, here.

Jobs (mode=amd items):
  N:FEAT:<x>         per-trade features at the signal bar for external strategy item <x> (default X:NOISE), outcome by
                     train-period tercile of each feature in train and validation (predictive-value check before any rule)
  N:SIZE:<x>         evaluation replay of <x> under fixed and risk-constrained dynamic sizing, identical weekly start dates,
                     60-day research horizon and a 365-day horizon (MFFU evaluations have no fixed time limit)
  N:PAIR:<x>+<y>     overlap of two strategies and ONE chronological combined account (both may hold a position at once)

All features use only information available at the signal bar (entry is the next bar's open).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

TARGET, MLL, LOCK, DLL = 1500.0, 1000.0, 100.0, 600.0
MAX_MICROS = {"builder": 20, "rapid": 30}


# ------------------------------------------------------------------------------------------------------------ features
def features(bars, trades, look=14):
    """Attach x.feat (dict) to every trade whose entry falls in an RTH session with >= look prior sessions in `bars`."""
    try:
        from .ext import _days, _mod
    except ImportError:                              # cloud bundle: amd/ext.py is merged into amd_core.py
        from .core import _days, _mod
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    days = _days(T, 0, len(T))
    by_bar = {x.entry_bar: x for x in trades}
    hist: List[Dict[int, float]] = []
    rng_hist: List[float] = []
    hist_open: List[float] = []
    prev_close = None
    for d, a, b in days:
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if len(hist) >= look and prev_close is not None:
            sig = {mm: sum(hh.get(mm, 0.0) for hh in hist[-look:]) / look for mm in moves}
            e30 = a
            while e30 <= b and _mod(T[e30]) < 10 * 60:
                e30 += 1
            orb_dir = (1 if C[e30 - 1] > op else -1 if C[e30 - 1] < op else 0) if e30 > a else 0
            pv = vol = 0.0
            for k in range(a, b + 1):
                pv += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol += V[k] or 0.0
                x = by_bar.get(k + 1)
                if x is None or k + 1 > b:
                    continue
                mm = _mod(T[k]) + 1
                s = sig.get(mm, 0.0)
                ub, lb = max(op, prev_close) * (1 + s), min(op, prev_close) * (1 - s)
                vwap = pv / vol if vol > 0 else C[k]
                r = x.side
                edge = ub if r > 0 else lb
                x.feat = {
                    "band_pct": round(100 * s, 4),                                     # noise width at that minute, %
                    "disp_sig": round(r * (C[k] - edge) / (op * s), 3) if s > 0 else 0.0,  # breakout beyond band, in sigma
                    "vwap_bp": round(1e4 * r * (C[k] - vwap) / C[k], 2),               # distance from VWAP, bp (signed)
                    "minute": mm,                                                        # time of day (close of signal bar)
                    "orb_agree": int(orb_dir == r),                                    # first 30-min direction agrees
                    "gap_bp": round(1e4 * r * (op / prev_close - 1.0), 2),             # overnight gap in trade direction
                    "vol_rank": None,                                                    # filled below (range regime)
                    "trend_prev": int((prev_close - hist_open[-1]) * r > 0) if hist_open else 0,  # prior session agrees
                    "move_bp": round(1e4 * r * (C[k] / op - 1.0), 2),                  # move from the open so far
                }
                x.feat["_rng"] = (sum(rng_hist[-20:]) / min(20, len(rng_hist))) if rng_hist else None
        hist.append(moves)
        rng_hist.append((max(H[a:b + 1]) - min(L[a:b + 1])) / op)
        hist_open.append(op)
        prev_close = C[b]
    return trades



def feature_table(trades, cut):
    """Outcome by train-period tercile of each feature: {feature: [[lo, hi, n_tr, avg_tr, n_va, avg_va] x 3]} plus
    MFE / MAE (in units of the initial band-based risk) for winners vs losers."""
    import pandas as pd
    tr = [x for x in trades if getattr(x, "feat", None)]
    for x in tr:                                     # volatility regime: 20-session mean range, ranked within train
        x.feat["vol20_pct"] = round(100 * x.feat.pop("_rng"), 4) if x.feat.get("_rng") is not None else None
        x.feat.pop("vol_rank", None)
    c = pd.Timestamp(cut)
    is_tr = lambda x: pd.Timestamp(x.entry_time).tz_localize(None) < c
    out = {}
    for f in ("band_pct", "disp_sig", "vwap_bp", "minute", "gap_bp", "vol20_pct", "move_bp"):
        vals = sorted(x.feat[f] for x in tr if is_tr(x) and x.feat.get(f) is not None)
        if len(vals) < 30:
            continue
        q1, q2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
        rows = []
        for lo, hi in ((-math.inf, q1), (q1, q2), (q2, math.inf)):
            sel = [x for x in tr if x.feat.get(f) is not None and lo <= x.feat[f] < hi]
            a = [x.net for x in sel if is_tr(x)]
            b = [x.net for x in sel if not is_tr(x)]
            rows.append([None if lo == -math.inf else round(lo, 3), None if hi == math.inf else round(hi, 3),
                         len(a), round(sum(a) / len(a), 2) if a else None, len(b), round(sum(b) / len(b), 2) if b else None])
        out[f] = rows
    for f in ("orb_agree", "trend_prev"):
        rows = []
        for v in (0, 1):
            sel = [x for x in tr if x.feat.get(f) == v]
            a = [x.net for x in sel if is_tr(x)]
            b = [x.net for x in sel if not is_tr(x)]
            rows.append([v, v, len(a), round(sum(a) / len(a), 2) if a else None, len(b), round(sum(b) / len(b), 2) if b else None])
        out[f] = rows
    return out


def noise_ctx(bars, look=14):
    """Per-bar noise-area context for the AMD models (H1-H5), causal: value at index k uses bars <= k only.
    Returns arrays ub, lb, vw (session VWAP from 09:30) and sg (sigma move in points = open x sigma(minute)),
    None outside RTH or before `look` complete prior sessions."""
    try:
        from .ext import _days, _mod
    except ImportError:
        from .core import _days, _mod
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v") or [1.0] * len(C)
    n = len(C)
    ub, lb, vw, sg = [None] * n, [None] * n, [None] * n, [None] * n
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in _days(T, 0, n):
        op = O[a]
        if len(hist) >= look and prev_close is not None:
            pv = vol = 0.0
            for k in range(a, b + 1):
                pv += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol += V[k] or 0.0
                mm = _mod(T[k]) + 1
                s = sum(hh.get(mm, 0.0) for hh in hist[-look:]) / look
                ub[k], lb[k] = max(op, prev_close) * (1 + s), min(op, prev_close) * (1 - s)
                vw[k], sg[k] = (pv / vol if vol > 0 else C[k]), op * s
        hist.append({_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)})
        prev_close = C[b]
    return {"ub": ub, "lb": lb, "vw": vw, "sg": sg}


def nb_state(ctx, k, r, c):
    """Band state of a trade in direction r at close c of bar k: 'with' (outside the band on the trade's side),
    'against' (outside on the other side), 'in', or 'na' (overnight / no history). Also VWAP alignment and the
    signed displacement beyond the trade-side band edge in sigma units."""
    if ctx is None or ctx["ub"][k] is None:
        return "na", None, None
    ub, lb, vw, sg = ctx["ub"][k], ctx["lb"][k], ctx["vw"][k], ctx["sg"][k]
    st = "in" if lb <= c <= ub else ("with" if (c > ub) == (r > 0) else "against")
    edge = ub if r > 0 else lb
    disp = round(r * (c - edge) / sg, 2) if sg else None
    return st, int(r * (c - vw) > 0), disp


def excursions(trades):
    """MFE / MAE in points for winners and losers, and how often losers had first been >= 1 'risk' in profit."""
    w = [x for x in trades if x.net > 0]
    l = [x for x in trades if x.net <= 0]
    avg = lambda v: round(sum(v) / len(v), 2) if v else None
    rk = lambda x: abs(x.entry - x.init_stop) or 1.0
    return {"mfe_w": avg([x.mfe_points for x in w]), "mae_w": avg([x.mae_points for x in w]),
            "mfe_l": avg([x.mfe_points for x in l]), "mae_l": avg([x.mae_points for x in l]),
            "losers_up_1risk": round(100 * sum(1 for x in l if x.mfe_points >= rk(x)) / len(l), 1) if l else None,
            "risk_pts": avg([rk(x) for x in trades])}


# ------------------------------------------------------------------------------------------------------------ sizing
def eval_sized(trades, times, policy, horizon_days=60, plan="builder_strict", sigma=None):
    """Replay MFFU 25k evaluations started every Monday with contracts chosen per trade by `policy`:
       ("F", k)          fixed k contracts (capped by the plan's micro limit)
       ("D", f)          k = floor(f x available loss allowance / per-contract initial risk); k = 0 -> no trade
       ("DP", f1, f2)    as D with f1, switching to f2 once profit >= 50% of the target
       ("DV", f)         as D but per-contract risk = max(stop distance, observed MAE-p75 of the strategy) (volatility guard)
    Available allowance = balance - floor (the floor trails as in v2.eval_sim). Returns pass / breach / open %, median days,
    average contracts, skipped trades %."""
    import pandas as pd
    if not trades:
        return None
    rows = []
    for x in sorted(trades, key=lambda x: str(x.exit_time)):
        et = pd.Timestamp(x.exit_time).tz_localize(None)
        rows.append((pd.Timestamp(x.entry_time).tz_localize(None), (et + pd.Timedelta(hours=6)).normalize(), x.net,
                     abs(x.mae_points) * 2.0, abs(x.mfe_points) * 2.0 - (x.commission or 0.0),
                     abs(x.entry - x.init_stop) * 2.0 + (x.commission or 0.0)))
    p75 = sorted(r[3] for r in rows)[int(0.75 * (len(rows) - 1))]
    t0, t1 = pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None)
    starts = pd.date_range(t0.normalize() + pd.Timedelta(days=(7 - t0.weekday()) % 7), t1 - pd.Timedelta(days=horizon_days), freq="7D")
    cap = MAX_MICROS["rapid" if plan == "rapid" else "builder"]
    res = {"pass": 0, "breach": 0, "open": 0}
    days, ks, skipped, taken = [], [], 0, 0
    i0 = 0
    for st in starts:
        while i0 < len(rows) and rows[i0][0] < st:
            i0 += 1
        end = st + pd.Timedelta(days=horizon_days)
        bal = hi = peak = 0.0
        floor = -MLL
        daily: Dict[Any, float] = {}
        cur, dll_hit, status = None, False, "open"
        for i in range(i0, len(rows) + 1):
            et, day, net, mae, mfe, risk1 = rows[i] if i < len(rows) else (end, None, 0, 0, 0, 1)
            if et >= end or day != cur:
                if cur is not None:
                    if plan == "builder_eod" and bal < floor:
                        status = "breach"; break
                    if plan != "rapid":
                        hi = max(hi, bal); floor = max(floor, min(hi - MLL, LOCK))
                    if bal >= TARGET and (plan != "rapid" or max(daily.values()) <= 0.5 * bal):
                        status = "pass"; break
                if et >= end:
                    break
                cur, dll_hit = day, False
            if dll_hit and plan != "rapid":
                continue
            allow = bal - floor
            kind = policy[0]
            if kind == "F":
                k = min(policy[1], cap)
            else:
                f = policy[1] if (kind != "DP" or bal < 0.5 * TARGET) else policy[2]
                r1 = max(risk1, p75) if kind == "DV" else risk1
                k = min(cap, int(f * allow // r1)) if r1 > 0 else 0
            if k <= 0:
                skipped += 1
                continue
            taken += 1
            ks.append(k)
            if plan == "rapid":
                peak = max(peak, bal + k * mfe); floor = max(floor, min(peak - MLL, LOCK))
            if plan != "builder_eod" and bal - k * mae < floor:
                status = "breach"; break
            bal += k * net
            daily[day] = daily.get(day, 0.0) + k * net
            if plan == "rapid" and bal < floor:
                status = "breach"; break
            if plan != "rapid" and daily[day] <= -DLL:
                dll_hit = True
        res[status] += 1
        if status == "pass":
            days.append((cur - st).days)
    n = max(1, len(starts))
    out = {k: round(100 * v / n, 1) for k, v in res.items()}
    out.update(days_med=float(pd.Series(days).median()) if days else None, k_avg=round(sum(ks) / len(ks), 2) if ks else 0,
               skip_pct=round(100 * skipped / max(1, skipped + taken), 1), starts=len(starts))
    return out


POLICIES = [("F", 1), ("F", 2), ("F", 3), ("F", 5), ("D", 0.10), ("D", 0.20), ("D", 0.33), ("DP", 0.15, 0.30), ("DV", 0.20)]


def scaled_stats(trades, k):
    """Fixed-k statistics derived exactly from 1-contract trades (costs scale per contract)."""
    nets = [k * x.net for x in sorted(trades, key=lambda x: str(x.exit_time))]
    peak = cum = dd = 0.0
    streak = worst = 0
    for v in nets:
        cum += v; peak = max(peak, cum); dd = max(dd, peak - cum)
        streak = streak + 1 if v <= 0 else 0
        worst = max(worst, streak)
    ddi = max((k * abs(x.mae_points) * 2.0 for x in trades), default=0.0)
    return {"dd": round(dd, 2), "worst_streak": worst, "worst_trade_mae": round(ddi, 2),
            "w": {str(t): sum(1 for v in nets if v >= t) for t in (500, 1000, 2000, 3000)}}


# ------------------------------------------------------------------------------------------------------------ pair
def pair_stats(ta, tb, times):
    import pandas as pd
    day = lambda x: (pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).normalize()
    da: Dict[Any, float] = {}
    db: Dict[Any, float] = {}
    for x in ta:
        da[day(x)] = da.get(day(x), 0.0) + x.net
    for x in tb:
        db[day(x)] = db.get(day(x), 0.0) + x.net
    alld = sorted(set(da) | set(db))
    a = [da.get(d, 0.0) for d in alld]
    b = [db.get(d, 0.0) for d in alld]
    n = len(alld)
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va = math.sqrt(sum((x - ma) ** 2 for x in a)); vb = math.sqrt(sum((y - mb) ** 2 for y in b))
    both = [d for d in alld if d in da and d in db]
    # same-direction overlap: trades of A whose holding interval intersects a B trade in the same direction
    same = 0
    for x in ta:
        for y in tb:
            if x.side == y.side and str(x.entry_time) < str(y.exit_time) and str(y.entry_time) < str(x.exit_time):
                same += 1
                break
    comb = sorted(list(ta) + list(tb), key=lambda x: str(x.exit_time))
    peak = cum = dd = 0.0
    for x in comb:
        cum += x.net; peak = max(peak, cum); dd = max(dd, peak - cum)
    from .v2 import eval_sim
    return {"days_a": len(da), "days_b": len(db), "days_both": len(both), "corr_daily": round(cov / (va * vb), 3) if va and vb else None,
            "both_lose_days": sum(1 for d in both if da[d] < 0 and db[d] < 0),
            "only_a_win_days": sum(1 for d in alld if da.get(d, 0) > 0 and d not in db),
            "only_b_win_days": sum(1 for d in alld if db.get(d, 0) > 0 and d not in da),
            "a_trades_overlapping_b_same_dir_pct": round(100 * same / max(1, len(ta)), 1),
            "net_a": round(sum(a), 2), "net_b": round(sum(b), 2), "combined_dd": round(dd, 2),
            "combined_exp": round(cum / max(1, len(comb)), 2),
            "combined_eval": eval_sim(comb, times)}


# ------------------------------------------------------------------------------------------------------------ job
def news_adjust(bars, trades, ex, events=None):
    """MFFU Rapid / Rapid EOD sim-funded news rule (S7/S13): no position or order from 2 minutes before to 2 minutes after
    a T1 release (FOMC statement and minutes, CPI, Employment Report; primary-source calendar mffu/t1_calendar.py).
    A position open into a window is closed at the open of the bar starting 3 minutes before the release (flat before
    T-2); a trade whose entry falls inside a window is dropped; no re-entry later that day (conservative)."""
    import copy
    import pandas as pd
    if events is None:
        try:
            from mffu.t1_calendar import events as _ev
        except ImportError:                              # cloud bundle
            from mffu_t1_calendar import events as _ev
        events = [t for t, _ in _ev("union")]
    T, O = bars["t"], bars["o"]
    nv = lambda t: pd.Timestamp(t).tz_convert("America/New_York").tz_localize(None) if pd.Timestamp(t).tzinfo else pd.Timestamp(t)
    ev = sorted(nv(t) for t in events)
    w2 = pd.Timedelta(minutes=2)
    out, nc, nd = [], 0, 0
    for x in trades:
        a, b = nv(x.entry_time), nv(x.exit_time)
        hit = next((e for e in ev if a <= e + w2 and b >= e - w2), None)
        if hit is None:
            out.append(x)
            continue
        if a >= hit - w2:
            nd += 1
            continue
        kb = next((k for k in range(x.entry_bar, x.exit_bar + 1) if nv(T[k]) >= hit - pd.Timedelta(minutes=3)), None)
        if kb is None or kb <= x.entry_bar:
            nd += 1
            continue
        y = copy.copy(x)
        px = O[kb] - x.side * ex.stop_slip_ticks * ex.tick
        y.exit_bar, y.exit_time, y.exit, y.reason = kb, T[kb], px, "NEWS"
        y.gross = x.side * (px - x.entry) * ex.point_value * abs(x.qty)
        y.net = y.gross - x.commission
        out.append(y)
        nc += 1
    return out, nc, nd


def dump(trades, part=0, parts=1, pv=2.0):
    """Compact trade list for local account simulations, optionally one of `parts` consecutive slices: first exit day,
    then per trade 'days since the previous exit day,net $,adverse excursion $' (1 contract)."""
    import pandas as pd
    tr = sorted(trades, key=lambda x: str(x.exit_time))
    m = -(-len(tr) // parts)
    tr = tr[part * m:(part + 1) * m]
    days = [(pd.Timestamp(x.exit_time).tz_localize(None) + pd.Timedelta(hours=6)).normalize() for x in tr]
    rows = [f"{(d - (days[i - 1] if i else d)).days},{round(x.net, 1):g},{round(abs(x.mae_points) * pv * abs(x.qty)):g}"
            for i, (x, d) in enumerate(zip(tr, days))]
    return {"d0": str(days[0].date()) if days else None, "t": ";".join(rows)}


class NJob:
    """'N:FEAT:<item>', 'N:SIZE:<item>', 'N:PAIR:<item>+<item>' (items are external strategy items, e.g. X:NOISE@B)."""

    def __init__(self, item: str):
        from ote_engine.replay import PeriodAccumulator
        try:
            from .ext2 import parse_x as parse
            from .ext import execution_x
        except ImportError:                          # cloud: ext2 rides in amd_v2, ext in amd_core
            from .v2 import parse_x as parse
            from .core import execution_x
        self.name = item
        _, kind, rest = item.split(":", 2)
        self.kind = kind
        specs = rest.split("+") if kind == "PAIR" else [rest]
        self.legs = []
        for sp in specs:
            sp = sp if sp.startswith("X:") else "X:" + sp
            spec, _, sc = sp.partition("@")
            self.legs.append((sp, parse(spec), execution_x(sc or "B"), PeriodAccumulator()))

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_engine.replay import window
        try:
            from .ext2 import run_x as run
        except ImportError:
            from .v2 import run_x as run
        w = window(seg, lo, hi)
        if w is None:
            return
        for sp, cfg, ex, acc in self.legs:
            r = run(bars, ex, w, cfg)
            if self.kind.startswith("DUMPN"):
                r["trades"], c1, c2 = news_adjust(bars, r["trades"], ex)
                r["diag"] = dict(r.get("diag") or {}, news_cut=c1, news_drop=c2)
            if self.kind in ("FEAT", "DIAG"):
                features(bars, r["trades"])
            if self.kind == "DAYF" or self.kind.startswith("DAYX"):
                try:
                    from .nbdiag import day_rows
                except ImportError:                      # cloud bundle: amd/nbdiag.py rides in amd_study.py
                    from .study import day_rows
                T = bars["t"]                            # window() gives times; day_rows wants bar indices
                i0 = next((k for k, t in enumerate(T) if t >= w[0]), len(T))
                i1 = next((k for k, t in enumerate(T) if t >= w[1]), len(T))
                self.rows = getattr(self, "rows", []) + day_rows(bars, i0, i1)
            if self.kind == "DIAG":
                try:
                    from .nbdiag import annotate, missed
                except ImportError:                      # cloud bundle: amd/nbdiag.py rides in amd_study.py
                    from .study import annotate, missed
                annotate(bars, r["trades"])
                self.miss = getattr(self, "miss", []) + missed(bars, r["trades"])
            acc.add(r, bars["t"], w[0], w[1], seg["symbol"])

    def result(self, hold_start):
        from .model import summary, SPLIT
        res = [acc.result() for _, _, _, acc in self.legs]
        (r0, times) = res[0]
        tr = r0["trades"]
        out = {"base": {k: v for k, v in summary(r0, times).items() if k in ("n", "wk_avg", "wk_med", "pf", "ddi", "win", "tpw")}}
        if self.kind == "FEAT":
            out["feat"] = feature_table(tr, SPLIT)
            out["exc"] = excursions(tr)
        elif self.kind == "SIZE":
            out["cols"] = "pass%, breach%, open%, median days to pass, avg contracts, skipped trades %"
            for hz in (60, 365):
                for plan in ("builder_strict", "builder_eod", "rapid"):
                    m = {}
                    for pol in POLICIES:
                        e = eval_sized(tr, times, pol, hz, plan)
                        if e:
                            m["_".join(str(p) for p in pol)] = [e["pass"], e["breach"], e["open"], e["days_med"], e["k_avg"], e["skip_pct"]]
                    out[f"{hz}|{plan}"] = m
            out["fixed"] = {str(k): dict(scaled_stats(tr, k), wk_avg=round(k * out["base"]["wk_avg"], 2)) for k in (1, 2, 3, 5)}
        elif self.kind == "DIAG":
            try:
                from .nbdiag import report
            except ImportError:
                from .study import report
            out["diag"] = report(tr, getattr(self, "miss", []), SPLIT)
        elif self.kind == "DAYF":                        # day-level predictability summary (fits the log budget)
            try:
                from .nbdiag import day_summary
            except ImportError:
                from .study import day_summary
            out["days"] = day_summary(getattr(self, "rows", []), tr, SPLIT)
        elif self.kind.startswith("DAYX"):               # compact per-day export for cross-market joins: part i of n
            q = self.kind.split("_")
            rows = getattr(self, "rows", [])
            m = -(-len(rows) // int(q[2]))
            rows = rows[int(q[1]) * m:(int(q[1]) + 1) * m]
            import datetime as _dt                       # rows: days since previous row, 10:30 close bp, RTH close bp, sigma 15:30 (bp x10)
            ds = [_dt.date.fromisoformat(r.split(",")[0]) for r in rows]
            out = {"n": out["base"]["n"], "d0": str(ds[0]) if ds else None,
                   "dx": ";".join(",".join([str((d - (ds[i - 1] if i else d)).days)] + [r.split(",")[k] for k in (4, 7, 17)])
                                  for i, (r, d) in enumerate(zip(rows, ds)))}
        elif self.kind.startswith("DUMP"):
            q = self.kind.split("_")
            out = {"n": out["base"]["n"], "dump": dump(tr, int(q[1]), int(q[2]), self.legs[0][2].point_value) if len(q) == 3 else dump(tr, pv=self.legs[0][2].point_value), "diag": r0.get("diag")}
        elif self.kind == "PLAN":
            try:
                from .plans import plan_sim
            except ImportError:                          # cloud bundle: amd/plans.py rides in amd_model.py
                from .model import plan_sim
            out["cols"] = "eval pass/breach/open %, median days to pass, funded breach/live/open % of passes, median days pass->1st payout, % passes with >=1 payout, payouts per pass, trader $ per eval start, trader $ per pass"
            for k in (1, 2):
                for pl in ("M", "Bs", "Be", "Rs", "Re"):
                    e = plan_sim(tr, times, pl, k)
                    if e:
                        out[f"{pl}{k}"] = [*e["ev"], e["d_pass"], *e["fu"], e["d_pay1"], e["paid_1"], e["n_pay"], e["usd_per_start"], e["usd_per_pass"]]
            out["starts"] = e["starts"] if e else 0
        else:
            out["pair"] = pair_stats(tr, res[1][0]["trades"], times)
            out["b"] = {k: v for k, v in summary(res[1][0], res[1][1]).items() if k in ("n", "wk_avg", "wk_med", "pf", "ddi")}
        return out
