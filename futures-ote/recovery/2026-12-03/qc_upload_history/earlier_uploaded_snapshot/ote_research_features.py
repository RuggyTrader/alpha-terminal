"""Causal feature functions for the pre-registered OTE research variants (ote_engine/research.py).

Every function looks only at bars at or before the decision bar k (swing pivots count once confirmed). Feature
definitions and the labelling of estimated versus tick-derived order flow are documented in ote_engine/research.py.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple


def _in_rth(ts) -> bool:
    h, m = ts.hour, ts.minute
    return (h, m) >= (9, 30) and h < 16


def sweep(x, look: int) -> bool:
    d, sb, k, sw = x["d"], x["legStartBar"], x["k"], x["swing_len"]
    L, H, C = x["L"], x["H"], x["C"]
    piv = x["PL"] if d == 1 else x["PH"]
    origin = L[sb] if d == 1 else H[sb]
    for m in range(max(0, sb - look + sw), sb + 1):      # confirmation bars no later than the origin bar
        v = piv[m]
        if v is None or m - sw >= sb:
            continue
        if (origin < v) if d == 1 else (origin > v):     # the origin traded through that resting swing
            for j in range(sb, min(sb + 3, k) + 1):
                if (C[j] > v) if d == 1 else (C[j] < v):
                    return True
    return False


def mss(x, look: int) -> bool:
    d, sb, eb, sw = x["d"], x["legStartBar"], x["legEndBar"], x["swing_len"]
    C = x["C"]
    piv = x["PH"] if d == 1 else x["PL"]
    ref = None
    for m in range(sb, max(0, sb - look) - 1, -1):        # last opposing swing confirmed by the origin bar
        if piv[m] is not None and m - sw < sb:
            ref = piv[m]
            break
    if ref is None:
        return False
    hi = min(eb, x["k"])
    return any(((C[j] > ref) if d == 1 else (C[j] < ref)) for j in range(sb, hi + 1))


def displacement(x, mult: float) -> bool:
    O, C, A = x["O"], x["C"], x["A"]
    for j in range(x["legStartBar"], min(x["legEndBar"], x["k"]) + 1):
        a = A[j]
        if a and abs(C[j] - O[j]) >= mult * a and ((C[j] > O[j]) if x["d"] == 1 else (C[j] < O[j])):
            return True
    return False


def leg_fvg(x, min_atr: float = 0.1) -> bool:
    H, L, A, d = x["H"], x["L"], x["A"], x["d"]
    for j in range(x["legStartBar"] + 2, min(x["legEndBar"], x["k"]) + 1):
        a = A[j] or 0.0
        if d == 1 and L[j] > H[j - 2] and (L[j] - H[j - 2]) >= a * min_atr:
            return True
        if d == -1 and H[j] < L[j - 2] and (L[j - 2] - H[j]) >= a * min_atr:
            return True
    return False


def pd_covers(x) -> bool:
    ep, d, sb = x["ep"], x["d"], x["legStartBar"]
    return any(z["side"] == d and z["idx"] >= sb and z["bot"] <= ep <= z["top"] for z in x["zones"])


# ------------------------------------------------------------------------------------------- round 3 indicators (causal)
_CACHE: Dict[int, Tuple[Any, Dict[str, list]]] = {}


def feats(x) -> Dict[str, list]:
    """Per-bar indicators for the bars of one run, computed once and cached. Every value at bar k uses bars <= k only.
      sd60   population stdev of close over the last 60 bars (None before 60 bars)
      mean60 mean of close over the last 60 bars
      vwap / vsd  session VWAP of (h+l+c)/3 and its volume-weighted stdev; session = CME day starting 18:00 New York
      ed     ESTIMATED delta of the bar from the candle alone: volume * (2c - h - l) / (h - l)  (0 if h == l).
             This is a close-location approximation, NOT exchange aggressor data and NOT order flow.
      cvd    session cumulative sum of ed (ESTIMATED);  vavg20 mean volume of the previous 20 bars."""
    C = x["C"]
    hit = _CACHE.get(id(C))
    if hit is not None and hit[0] is C:
        return hit[1]
    H, L, V, T = x["H"], x["L"], x.get("V"), x["t"]
    n = len(C)
    sd60, mean60, vwap, vsd, ed, cvd, vavg = [None] * n, [None] * n, [None] * n, [None] * n, [0.0] * n, [0.0] * n, [None] * n
    s1 = s2 = 0.0
    cpv = cv = cp2v = 0.0
    sess = None
    run = 0.0
    vs = 0.0
    for k in range(n):
        c = C[k]
        s1 += c; s2 += c * c
        if k >= 60:
            o = C[k - 60]; s1 -= o; s2 -= o * o
        if k >= 59:
            m = s1 / 60.0
            mean60[k] = m
            sd60[k] = math.sqrt(max(0.0, s2 / 60.0 - m * m))
        if V is None:
            continue
        v = V[k] or 0.0
        ts = T[k]
        key = ts.date() if ts.hour < 18 else (ts + pd_day()).date()
        if key != sess:
            sess, cpv, cv, cp2v, run = key, 0.0, 0.0, 0.0, 0.0
        tp = (H[k] + L[k] + c) / 3.0
        cpv += tp * v; cv += v; cp2v += tp * tp * v
        if cv > 0:
            w = cpv / cv
            vwap[k] = w
            vsd[k] = math.sqrt(max(0.0, cp2v / cv - w * w))
        rng = H[k] - L[k]
        ed[k] = v * (2 * c - H[k] - L[k]) / rng if rng > 0 else 0.0
        run += ed[k]
        cvd[k] = run
        if k >= 20:
            vavg[k] = vs / 20.0
            vs -= V[k - 20] or 0.0
        vs += v
    out = {"sd60": sd60, "mean60": mean60, "vwap": vwap, "vsd": vsd, "ed": ed, "cvd": cvd, "vavg20": vavg}
    _CACHE.clear()
    _CACHE[id(C)] = (C, out)
    return out


def pd_day():
    import datetime as _d
    return _d.timedelta(days=1)


def _prior_swing(x, look: int):
    """(prior opposing swing extreme, its bar, the swing before it, its bar) for the setup, confirmed by the origin bar."""
    d, sb, sw = x["d"], x["legStartBar"], x["swing_len"]
    piv_o = x["PH"] if d == 1 else x["PL"]          # opposing swing (a high before a long's origin)
    piv_s = x["PL"] if d == 1 else x["PH"]          # same-side swing before that
    ref = refb = None
    for m in range(sb, max(0, sb - look) - 1, -1):
        if piv_o[m] is not None and m - sw < sb:
            ref, refb = piv_o[m], m - sw
            break
    if ref is None:
        return None
    for m in range(refb + sw, max(0, refb - look) - 1, -1):
        if piv_s[m] is not None and m - sw < refb:
            return ref, refb, piv_s[m], m - sw
    return None


def ict_exhaustion(x, k: float, look: int) -> bool:
    """ICT-style STDV: project the prior swing's range R = |opposing extreme - swing before it| beyond that earlier swing;
    the origin must have reached the -k STDV level (long: origin low <= earlier low - k * R)."""
    p = _prior_swing(x, look)
    if p is None:
        return False
    ref, _, prev, _ = p
    r = abs(ref - prev)
    if r <= 0:
        return False
    origin = x["L"][x["legStartBar"]] if x["d"] == 1 else x["H"][x["legStartBar"]]
    return origin <= prev - k * r if x["d"] == 1 else origin >= prev + k * r


def vwap_discount(x, z: float) -> bool:
    f = feats(x)
    w, s = f["vwap"][x["k"]], f["vsd"][x["k"]]
    if w is None or not s:
        return False
    return (x["ep"] <= w - z * s) if x["d"] == 1 else (x["ep"] >= w + z * s)


def band_discount(x, z: float) -> bool:
    f = feats(x)
    m, s = f["mean60"][x["k"]], f["sd60"][x["k"]]
    if m is None or not s:
        return False
    return (x["ep"] <= m - z * s) if x["d"] == 1 else (x["ep"] >= m + z * s)


def of_impulse(x, frac: float) -> bool:
    if x.get("V") is None:
        return False
    f = feats(x)
    a, b = x["legStartBar"], min(x["legEndBar"], x["k"])
    vol = sum((x["V"][j] or 0.0) for j in range(a, b + 1))
    dl = sum(f["ed"][j] for j in range(a, b + 1))
    return vol > 0 and x["d"] * dl >= frac * vol


def of_pullback(x, frac: float) -> bool:
    if x.get("V") is None:
        return False
    f = feats(x)
    a, e, k = x["legStartBar"], x["legEndBar"], x["k"]
    imp = sum(f["ed"][j] for j in range(a, min(e, k) + 1))
    pb = sum(f["ed"][j] for j in range(e + 1, k + 1)) if k > e else 0.0
    return x["d"] * imp > 0 and abs(pb) <= frac * abs(imp)


def of_divergence(x, look: int) -> bool:
    """Long: the origin low undercut the earlier swing low while ESTIMATED CVD at the origin bar is higher than at that
    earlier low (same session only, as CVD resets each session). Shorts mirror."""
    if x.get("V") is None:
        return False
    p = _prior_swing(x, look)
    if p is None:
        return False
    _, _, prev, prevb = p
    sb, d, T = x["legStartBar"], x["d"], x["t"]
    same = (T[sb].date() if T[sb].hour < 18 else (T[sb] + pd_day()).date()) == (T[prevb].date() if T[prevb].hour < 18 else (T[prevb] + pd_day()).date())
    if not same:
        return False
    f = feats(x)
    origin = x["L"][sb] if d == 1 else x["H"][sb]
    took = origin < prev if d == 1 else origin > prev
    return took and ((f["cvd"][sb] > f["cvd"][prevb]) if d == 1 else (f["cvd"][sb] < f["cvd"][prevb]))


def of_absorption(x) -> bool:
    """High volume at the origin that failed to continue: the origin bar (or the next bar, if already closed) has
    volume >= 2x the previous 20-bar mean and closes in the upper half of its range (long; lower half for shorts)."""
    if x.get("V") is None:
        return False
    f = feats(x)
    H, L, C, V, d = x["H"], x["L"], x["C"], x["V"], x["d"]
    for j in (x["legStartBar"], x["legStartBar"] + 1):
        if j > x["k"] or f["vavg20"][j] in (None, 0):
            continue
        rng = H[j] - L[j]
        if rng <= 0:
            continue
        pos = (C[j] - L[j]) / rng
        if (V[j] or 0) >= 2 * f["vavg20"][j] and ((pos >= 0.5) if d == 1 else (pos <= 0.5)):
            return True
    return False


# ------------------------------------------------------------------------------- round 4: GENUINE tick order flow (causal)
# Fields per 1-minute bar, built inside QuantConnect from exchange trade and quote ticks (qc/main.py, data=tick):
#   bv / sv  volume of trades classified as buyer- / seller-initiated by the QUOTE RULE (trade at/above the prevailing ask =
#            buy, at/below the bid = sell; inside the spread the tick test). An inference from exchange quotes, not an
#            exchange-supplied aggressor flag (QuantConnect's MNQ trade ticks carry none; probe 2026-11-30: 99.5% of trades
#            print exactly at the bid or the ask, so the quote rule is unambiguous for almost all volume).
#   uv       volume before any quote was seen (unclassified);  qb / qa  top-of-book bid / ask size at the minute's last quote.
_TCACHE: Dict[int, Tuple[Any, Dict[str, list]]] = {}


def tfeats(x) -> Optional[Dict[str, list]]:
    B = x.get("B") or {}
    if "bv" not in B:
        return None
    C = x["C"]
    hit = _TCACHE.get(id(C))
    if hit is not None and hit[0] is C:
        return hit[1]
    T, BV, SV, QB, QA, V = x["t"], B["bv"], B["sv"], B["qb"], B["qa"], B["v"]
    n = len(C)
    dl, cvd, book, vavg = [0.0] * n, [0.0] * n, [None] * n, [None] * n
    sess, run, vs = None, 0.0, 0.0
    for k in range(n):
        if k >= 20:
            vavg[k] = vs / 20.0          # mean volume of the 20 bars BEFORE k
            vs -= V[k - 20] or 0.0
        vs += V[k] or 0.0
        ts = T[k]
        key = ts.date() if ts.hour < 18 else (ts + pd_day()).date()
        if key != sess:
            sess, run = key, 0.0
        dl[k] = (BV[k] or 0.0) - (SV[k] or 0.0)
        run += dl[k]
        cvd[k] = run
        tot = (QB[k] or 0.0) + (QA[k] or 0.0)
        book[k] = (QB[k] / tot) if tot > 0 else None
    out = {"dl": dl, "cvd": cvd, "book": book, "vavg20": vavg}
    _TCACHE.clear()
    _TCACHE[id(C)] = (C, out)
    return out


def tf_impulse(x, frac: float) -> bool:
    f = tfeats(x)
    if f is None:
        return False
    a, b = x["legStartBar"], min(x["legEndBar"], x["k"])
    vol = sum((x["V"][j] or 0.0) for j in range(a, b + 1))
    return vol > 0 and x["d"] * sum(f["dl"][j] for j in range(a, b + 1)) >= frac * vol


def tf_divergence(x, look: int) -> bool:
    f = tfeats(x)
    p = _prior_swing(x, look) if f is not None else None
    if p is None:
        return False
    _, _, prev, prevb = p
    sb, d, T = x["legStartBar"], x["d"], x["t"]
    sk = lambda ts: ts.date() if ts.hour < 18 else (ts + pd_day()).date()
    if sk(T[sb]) != sk(T[prevb]):
        return False
    origin = x["L"][sb] if d == 1 else x["H"][sb]
    took = origin < prev if d == 1 else origin > prev
    return took and ((f["cvd"][sb] > f["cvd"][prevb]) if d == 1 else (f["cvd"][sb] < f["cvd"][prevb]))


def tf_absorption(x) -> bool:
    f = tfeats(x)
    if f is None:
        return False
    H, L, C, V, d = x["H"], x["L"], x["C"], x["V"], x["d"]
    for j in (x["legStartBar"], x["legStartBar"] + 1):
        if j > x["k"] or not V[j]:
            continue
        rng = H[j] - L[j]
        if rng <= 0:
            continue
        pos = (C[j] - L[j]) / rng
        if -d * f["dl"][j] >= 0.2 * V[j] and ((pos >= 0.5) if d == 1 else (pos <= 0.5)):
            return True
    return False


def tf_book(x, share: float) -> bool:
    f = tfeats(x)
    if f is None:
        return False
    vals = [f["book"][j] for j in range(max(0, x["k"] - 4), x["k"] + 1) if f["book"][j] is not None]
    if not vals:
        return False
    m = sum(vals) / len(vals)
    return m >= share if x["d"] == 1 else m <= 1.0 - share


def tf_pressure(x) -> bool:
    f = tfeats(x)
    if f is None:
        return False
    return x["d"] * sum(f["dl"][j] for j in range(max(0, x["k"] - 4), x["k"] + 1)) > 0


# ------------------------------------------------------------------------------- round 5: more GENUINE tick order flow
def tf_sweep_div(x, look: int) -> bool:
    """CVD divergence AT a liquidity sweep: the origin swept a resting swing and reclaimed it (sweep), and the origin
    undercut the prior same-side swing while tick CVD was higher than there (tf_divergence)."""
    return sweep(x, look) and tf_divergence(x, look)


def tf_imbalance(x, ratio: float, bars: int = 3) -> bool:
    """Bid/ask DELTA imbalance at the decision bar: (buy - sell aggressor volume) / volume over the last `bars` bars is at
    least `ratio` in the trade's direction."""
    f = tfeats(x)
    if f is None:
        return False
    k, V = x["k"], x["V"]
    vol = sum((V[j] or 0.0) for j in range(max(0, k - bars + 1), k + 1))
    return vol > 0 and x["d"] * sum(f["dl"][j] for j in range(max(0, k - bars + 1), k + 1)) >= ratio * vol


def tf_absorb_swing(x) -> bool:
    """Absorption at the swing extreme (origin): over origin-1 .. origin+1, aggressive volume AGAINST the coming trade is
    >= 25% of volume, volume is >= 1.5x its prior 20-bar mean, and the origin bar closes in the half nearer the trade."""
    f = tfeats(x)
    if f is None:
        return False
    sb, k, d, V, H, L, C = x["legStartBar"], x["k"], x["d"], x["V"], x["H"], x["L"], x["C"]
    js = [j for j in (sb - 1, sb, sb + 1) if 0 <= j <= k]
    vol = sum((V[j] or 0.0) for j in js)
    va = f["vavg20"][sb]
    rng = H[sb] - L[sb]
    if not vol or not va or rng <= 0:
        return False
    pos = (C[sb] - L[sb]) / rng
    against = -d * sum(f["dl"][j] for j in js)
    return against >= 0.25 * vol and vol / len(js) >= 1.5 * va and ((pos >= 0.5) if d == 1 else (pos <= 0.5))


def tf_failed_aggr(x) -> bool:
    """Failed aggressive selling (long; buying for shorts): a bar within origin-2 .. origin+2 with aggressive volume
    against the trade >= 40% of its volume and volume >= 1.5x its prior 20-bar mean, after which a close beyond that
    bar's opposite extreme happened by origin+5 (trapped aggressors)."""
    f = tfeats(x)
    if f is None:
        return False
    sb, k, d, V, H, L, C = x["legStartBar"], x["k"], x["d"], x["V"], x["H"], x["L"], x["C"]
    for j in range(max(0, sb - 2), min(sb + 2, k) + 1):
        va = f["vavg20"][j]
        if not V[j] or not va:
            continue
        if -d * f["dl"][j] >= 0.4 * V[j] and V[j] >= 1.5 * va:
            lvl = H[j] if d == 1 else L[j]
            for m in range(j + 1, min(sb + 5, k) + 1):
                if (C[m] > lvl) if d == 1 else (C[m] < lvl):
                    return True
    return False


def tf_exhaust_disp(x, mult: float = 1.5) -> bool:
    """Order-flow exhaustion followed by displacement: aggressive volume against the trade over the 5 bars up to the
    origin is smaller than over the 5 bars before those (the push into the origin was losing aggression), and the leg
    then contains a displacement candle (body >= mult * ATR)."""
    f = tfeats(x)
    sb = x["legStartBar"]
    if f is None or sb < 10:
        return False
    d = x["d"]
    late = -d * sum(f["dl"][j] for j in range(sb - 4, sb + 1))
    early = -d * sum(f["dl"][j] for j in range(sb - 9, sb - 4))
    return early > 0 and late < early and displacement(x, mult)


# ------------------------------------------------------------------- round 5 CONTROL: order-flow entries WITHOUT OTE
def standalone_run(bars, st, ex, window, ext):
    """Control experiment: entries from GENUINE tick order flow alone (no OTE leg, no fib, no PD arrays). Same broker
    emulator, costs, roll windows and 1-contract sizing as the OTE runs. One position at a time. At a signal bar's close a
    limit order is placed at that close (live from the next bar, cancelled after 3 bars if unfilled); stop beyond the
    signal extreme by 0.1 ATR, target at ext.sa_r times the risk, no break-even or trailing.
      ofx_sweep   price swept the last confirmed swing low (high) and closed back beyond it in the same bar, session tick
                  CVD is higher (lower) than at that swing, and the bar's own delta is in the trade's direction.
      ofx_failed  failed aggressive selling (buying): within the last 3 bars a bar had >= 40% aggressive volume against the
                  trade and >= 1.5x volume, and this bar closed beyond that bar's opposite extreme.
      ofx_absorb  absorption reversal: the previous bar made a new 20-bar low (high) with >= 30% aggressive volume against
                  the trade yet closed in its upper (lower) half, and this bar's delta is in the trade's direction."""
    from ote_strategy import Broker
    from ote_indicators import atr as _atr, pivot_high, pivot_low, round_to_mintick
    t, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    V = bars.get("v")
    n, tick, pv = len(C), ex.tick, ex.point_value
    A = _atr(H, L, C, 14)
    PH, PL = pivot_high(H, 5, 5), pivot_low(L, 5, 5)
    x0 = {"C": C, "t": t, "B": bars}
    f = tfeats(x0)
    br = Broker(ex)
    realized, eq_close, eq_low = 0.0, [], []
    diag = {"signals": 0, "orders_placed_bars": 0, "unfilled_cancelled": 0}
    sw_lo = sw_hi = None          # (price, bar) of the last confirmed swing low / high
    plan = None
    age = 0
    for k in range(n):
        o, h, l, c, a = O[k], H[k], L[k], C[k], A[k]
        br.process_bar(k, t[k], o, h, l, c, plan or {"init_stop": None, "tp2": None})
        if br.closed and br.closed[-1].exit_bar == k and not getattr(br.closed[-1], "_booked", False):
            tr = br.closed[-1]; tr._booked = True; realized += tr.net
            tr.reason = "TP2" if tr.reason == "TP" else "SL"
        if PL[k] is not None:
            sw_lo = (PL[k], k - 5)
        if PH[k] is not None:
            sw_hi = (PH[k], k - 5)
        if br.pending is not None and br.pos is None:
            age += 1
            if age > 3:
                br.cancel_all(); diag["unfilled_cancelled"] += 1
        last = window is not None and (k + 1 >= n or t[k + 1] >= window[1]) and t[k] < window[1]
        live = (window is None or window[0] <= t[k] < window[1]) and not last
        if last:
            if br.pos is not None:
                br.close_market(k, t[k], c, "ROLL"); tr = br.closed[-1]; tr._booked = True; realized += tr.net
            br.cancel_all()
        if live and f is not None and a is not None and br.pos is None and br.pending is None and k >= 21 and V is not None:
            sig = None
            if ext.standalone == "ofx_sweep":
                for d, sw in ((1, sw_lo), (-1, sw_hi)):
                    if sw is None or sig:
                        continue
                    lvl, sb = sw
                    swept = (l < lvl < c) if d == 1 else (h > lvl > c)
                    same = sb >= 0 and (t[sb].date() if t[sb].hour < 18 else (t[sb] + pd_day()).date()) == (t[k].date() if t[k].hour < 18 else (t[k] + pd_day()).date())
                    if swept and same and d * (f["cvd"][k] - f["cvd"][sb]) > 0 and d * f["dl"][k] > 0:
                        sig = (d, l if d == 1 else h)
            elif ext.standalone == "ofx_failed":
                for j in range(k - 3, k):
                    va = f["vavg20"][j]
                    if not V[j] or not va or V[j] < 1.5 * va:
                        continue
                    for d in (1, -1):
                        if -d * f["dl"][j] >= 0.4 * V[j] and ((c > H[j]) if d == 1 else (c < L[j])):
                            ext_px = min(L[j:k + 1]) if d == 1 else max(H[j:k + 1])
                            sig = (d, ext_px)
                    if sig:
                        break
            elif ext.standalone == "ofx_absorb":
                j = k - 1
                rng = H[j] - L[j]
                if V[j] and rng > 0:
                    pos = (C[j] - L[j]) / rng
                    if L[j] <= min(L[j - 20:j + 1]) and -f["dl"][j] >= 0.3 * V[j] and pos >= 0.5 and f["dl"][k] > 0:
                        sig = (1, L[j])
                    elif H[j] >= max(H[j - 20:j + 1]) and f["dl"][j] >= 0.3 * V[j] and pos <= 0.5 and f["dl"][k] < 0:
                        sig = (-1, H[j])
            if sig is not None and ext.rth and not _in_rth(t[k]):
                sig = None
            if sig is not None:
                diag["signals"] += 1
                d, xp = sig
                entry = round_to_mintick(c, tick)
                sl = round_to_mintick(xp - d * 0.1 * a, tick)
                risk = abs(entry - sl)
                if risk > 0 and (sl < entry if d == 1 else sl > entry):
                    tp = round_to_mintick(entry + d * ext.sa_r * risk, tick)
                    br.place_entry(d, 1.0, entry)
                    br.set_exit(tp, sl)
                    plan = {"init_stop": sl, "tp2": tp}
                    age = 0
                    diag["orders_placed_bars"] += 1
        ur = ul = 0.0
        if br.pos is not None:
            p = br.pos
            ur = p.side * (c - p.entry) * p.qty * pv
            ul = p.side * ((l if p.side > 0 else h) - p.entry) * p.qty * pv
        eq_close.append(realized + ur); eq_low.append(realized + ul)
    return {"trades": br.closed, "open": br.pos, "eq_close": eq_close, "eq_low": eq_low, "diag": diag, "settings": {}, "execution": {"name": ex.name}}
