"""ALPHA TERMINAL AMD + STDV + CVD + PD-array research strategy: core definitions (MNQ, 1-minute execution, SIMULATED).

Independent of the OTE strategy: no OTE levels, no Configuration A settings, no OTE logic. Only generic infrastructure is
shared (ATR, tick rounding, the broker emulator, the roll-safe replay and the cost model).

Everything here is causal. A 5- or 15-minute candle is used only once it is complete (from the 1-minute bar that closes
it, or the first bar after it if its last minute had no trades). Pivots count once confirmed. Liquidity pools exist from
the moment they are known and are "taken" from the first bar that trades through them. All assumptions are listed in AMD.md.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

from ote_engine.indicators import atr, round_to_mintick  # noqa: F401  (generic infrastructure)

LEVELS = (1.0, 0.5, 0.0, -1.0, -1.5, -2.0, -2.25, -2.5, -3.5, -4.0, -4.25, -4.5, -4.75)   # the user's exact levels
ZONES = {"E": (-1.0, -1.5), "P": (-2.0, -2.5), "I": (-3.5, -3.5), "D": (-4.0, -4.75)}
NEXT_STOP = {"E": -1.75, "P": -2.75, "I": -3.75, "D": -5.0}   # immediate-entry stop: a quarter leg beyond the zone's far edge
BOX_N = (8, 12, 16, 24, 36, 48)                                # candidate accumulation lengths (HTF bars), longest valid wins


def fib(p1: float, p2: float, level: float) -> float:
    """TradingView Fib Retracement (Reverse off, linear): level 1 at the first point p1, 0 at the second point p2."""
    return p2 + (p1 - p2) * level


# ------------------------------------------------------------------------------------------------ timeframes
def htf(T, O, H, L, C, tf: int) -> Dict[str, list]:
    """Aggregate 1-minute bars into clock-aligned tf-minute candles. av[j] = the 1-minute index from whose close on the
    candle is complete and usable (never earlier)."""
    mins = [t.value // 60_000_000_000 for t in T]
    out = {"o": [], "h": [], "l": [], "c": [], "s": [], "e": [], "av": []}
    n, k = len(C), 0
    while k < n:
        b = mins[k] // tf
        s = k
        h, l = H[k], L[k]
        while k + 1 < n and mins[k + 1] // tf == b:
            k += 1
            h, l = max(h, H[k]), min(l, L[k])
        out["o"].append(O[s]); out["h"].append(h); out["l"].append(l); out["c"].append(C[k])
        out["s"].append(s); out["e"].append(k)
        out["av"].append(k if (mins[k] + 1) % tf == 0 else k + 1)
        k += 1
    out["atr"] = atr(out["h"], out["l"], out["c"], 14)
    return out


def fractals(H, L, w: int):
    """Confirmed fractal pivots: [(bar, price, confirm bar)] for highs and lows (w bars each side, strict on the right)."""
    hs, ls = [], []
    for m in range(w, len(H) - w):
        if all(H[m] >= H[m - i] for i in range(1, w + 1)) and all(H[m] > H[m + i] for i in range(1, w + 1)):
            hs.append((m, H[m], m + w))
        if all(L[m] <= L[m - i] for i in range(1, w + 1)) and all(L[m] < L[m + i] for i in range(1, w + 1)):
            ls.append((m, L[m], m + w))
    return hs, ls


# ------------------------------------------------------------------------------------------------ accumulation
def box_at(X, j: int) -> Optional[tuple]:
    """Accumulation ending at HTF bar j: the LONGEST candidate length N whose window shows (all required)
      compression   height <= 0.9 * ATR14 * sqrt(N)            (range small for its duration)
      overlap       >= 60% of consecutive candles overlap      (overlapping candles)
      efficiency    |net change| / path length <= 0.35          (reduced directional movement)
      touches       >= 2 highs in the top 20% and >= 2 lows in the bottom 20% of the range (repeated boundary reactions)
    Returns (lo, hi, first bar, N) or None. Thresholds are documented assumptions, varied in stability tests."""
    a = X["atr"][j]
    if a is None:
        return None
    Hh, Ll, Cc = X["h"], X["l"], X["c"]
    best = None
    for N in BOX_N:
        i0 = j - N + 1
        if i0 < 1:
            break
        hi, lo = max(Hh[i0:j + 1]), min(Ll[i0:j + 1])
        ht = hi - lo
        if ht <= 0 or ht > 0.9 * a * math.sqrt(N):
            continue
        ov = sum(1 for i in range(i0 + 1, j + 1) if min(Hh[i], Hh[i - 1]) > max(Ll[i], Ll[i - 1]))
        if ov < 0.6 * (N - 1):
            continue
        path = sum(abs(Cc[i] - Cc[i - 1]) for i in range(i0, j + 1))
        if path <= 0 or abs(Cc[j] - Cc[i0 - 1]) > 0.35 * path:
            continue
        top = sum(1 for i in range(i0, j + 1) if Hh[i] >= hi - 0.2 * ht)
        bot = sum(1 for i in range(i0, j + 1) if Ll[i] <= lo + 0.2 * ht)
        if top >= 2 and bot >= 2:
            best = (lo, hi, i0, N)
    return best


# ------------------------------------------------------------------------------------------------ sessions (DST-aware)
_LON: Dict[object, int] = {}


def session_of(ts) -> tuple:
    """(session, opening window?) for a New York timestamp. Asia 20:00-23:59 NY; London 08:00-11:59 London local time
    (zoneinfo handles both DST calendars, including the weeks when they differ); NY AM 09:30-11:59 NY; NY PM 13:30-15:59
    NY; anything else 'OTHER'. Opening window = the first 60 minutes of each. ASSUMPTION: the user has not confirmed exact
    session times (LAB/AMD.md)."""
    m = ts.hour * 60 + ts.minute
    if m >= 1200:
        return "ASIA", m < 1260
    if 570 <= m < 720:
        return "NYAM", m < 630
    if 810 <= m < 960:
        return "NYPM", m < 870
    d = ts.date()
    off = _LON.get(d)
    if off is None:
        lon = ts.tz_convert("Europe/London")
        off = _LON[d] = ((lon.hour * 60 + lon.minute) - m) % 1440
    lm = (m + off) % 1440
    if 480 <= lm < 720:
        return "LON", lm < 540
    return "OTHER", False


# ------------------------------------------------------------------------------------------------ liquidity
def pools(T, H, L, X, sw_h, sw_l):
    """Liquidity pools with the 1-minute index from which they are known (k0) and first taken (kt):
       sw   confirmed HTF swing highs / lows (external structure)
       ses  completed session highs / lows (Asia, London, NY AM, NY PM)
       pd   previous Globex day high / low (day starts 18:00 NY)"""
    import heapq
    out = []
    for lst, side in ((sw_h, 1), (sw_l, -1)):
        for m, p, cj in lst:
            if cj < len(X["av"]):
                out.append({"p": p, "side": side, "kind": "sw", "k0": X["av"][cj], "src": X["e"][m]})
    cur, dh = {}, None
    for k in range(len(T)):
        s = session_of(T[k])[0]
        for name in list(cur):
            if name != s:
                hi, lo, kh, kl = cur.pop(name)
                out.append({"p": hi, "side": 1, "kind": "ses", "k0": k, "src": kh})
                out.append({"p": lo, "side": -1, "kind": "ses", "k0": k, "src": kl})
        if s != "OTHER":
            c = cur.get(s)
            if c is None:
                cur[s] = [H[k], L[k], k, k]
            else:
                if H[k] > c[0]:
                    c[0], c[2] = H[k], k
                if L[k] < c[1]:
                    c[1], c[3] = L[k], k
        if T[k].hour >= 18 and (k == 0 or T[k - 1].hour < 18 or (T[k] - T[k - 1]).total_seconds() > 3600):
            if dh is not None:
                out.append({"p": dh[0], "side": 1, "kind": "pd", "k0": k, "src": dh[2]})
                out.append({"p": dh[1], "side": -1, "kind": "pd", "k0": k, "src": dh[3]})
            dh = [H[k], L[k], k, k]
        elif dh is not None:
            if H[k] > dh[0]:
                dh[0], dh[2] = H[k], k
            if L[k] < dh[1]:
                dh[1], dh[3] = L[k], k
    out.sort(key=lambda q: q["k0"])
    for q in out:
        q["kt"] = None
    hh, lh, i = [], [], 0                           # first 1-minute bar at/after k0 that trades through the pool
    for k in range(len(T)):
        while i < len(out) and out[i]["k0"] <= k:
            q = out[i]
            heapq.heappush(hh, (q["p"], i)) if q["side"] > 0 else heapq.heappush(lh, (-q["p"], i))
            i += 1
        while hh and hh[0][0] < H[k]:
            out[heapq.heappop(hh)[1]]["kt"] = k
        while lh and -lh[0][0] > L[k]:
            out[heapq.heappop(lh)[1]]["kt"] = k
    return out


# ------------------------------------------------------------------------------------------------ manipulation
def setups(T, O, H, L, C, X, tf: int, plist, strict_box: bool = True) -> List[dict]:
    """Liquidity-sweeping manipulation legs on the tf-minute chart, wick to wick, oldest first.

    Bullish setup (r=+1; the manipulation is a DOWN leg): an HTF fractal low (2 bars each side) is confirmed; the leg runs
    from the latest HTF fractal high before it (p1, wick) to that low (p2, wick); the leg's low traded through at least one
    liquidity pool that was known and untaken when the leg began; an HTF candle closed back above that pool by the time
    the low was confirmed (failed breakout / raid, not a simple breakout); the leg is 0.75-8 ATR(HTF) long. With
    strict_box, an accumulation box (box_at) must have been complete before the leg began and its low must be among the
    swept pools (A -> M). The setup becomes usable at k0 = the 1-minute index at which the confirming HTF candle completes.
    Bearish setups mirror this. Pool kinds swept are recorded (box = internal range liquidity; sw / ses / pd = external)."""
    import bisect
    sw_h, sw_l = fractals(X["h"], X["l"], 2)
    by_side = {1: [q for q in plist if q["side"] > 0], -1: [q for q in plist if q["side"] < 0]}
    k0s = {sd: [q["k0"] for q in v] for sd, v in by_side.items()}
    boxes = []
    for j in range(len(X["c"])):
        b = box_at(X, j)
        if b is not None:
            boxes.append((X["av"][j], b[0], b[1], j, b[3]))
    out = []
    for r, lows, highs in ((1, sw_l, sw_h), (-1, sw_h, sw_l)):
        hi_idx = 0
        for m, p2, cj in lows:
            if cj >= len(X["av"]):
                continue
            while hi_idx < len(highs) and highs[hi_idx][0] < m:
                hi_idx += 1
            if hi_idx == 0:
                continue
            m1, p1, _ = highs[hi_idx - 1]
            a = X["atr"][m]
            if a is None or not (0.75 * a <= abs(p1 - p2) <= 8 * a) or r * (p1 - p2) <= 0:
                continue
            k0 = X["av"][cj]
            ext_bar = min(range(X["s"][m], X["e"][m] + 1), key=lambda i: L[i] if r > 0 else -H[i])
            org_bar = max(range(X["s"][m1], X["e"][m1] + 1), key=lambda i: H[i] if r > 0 else -L[i])
            closes = X["c"][m:cj + 1]
            swept = []
            cand = by_side[-r]
            for qi in range(bisect.bisect_left(k0s[-r], org_bar - 2880), bisect.bisect_right(k0s[-r], org_bar)):
                q = cand[qi]
                if q["kt"] is not None and q["kt"] < org_bar:
                    continue
                if r * (p2 - q["p"]) < 0 and any(r * (c - q["p"]) > 0 for c in closes):
                    swept.append(q)
            box = None
            for bk, blo, bhi, bj, bn in reversed(boxes):
                if bk <= org_bar:
                    box = (blo, bhi, bk, bn)
                    break
            box_swept = box is not None and r * (p2 - (box[0] if r > 0 else box[1])) < 0 and \
                any(r * (c - (box[0] if r > 0 else box[1])) > 0 for c in closes) and r * (p1 - (box[0] if r > 0 else box[1])) >= 0
            if strict_box and not box_swept:
                continue
            if not strict_box and not swept and not box_swept:
                continue
            kinds = sorted({q["kind"] for q in swept} | ({"box"} if box_swept else set()))
            out.append({"r": r, "p1": p1, "p2": p2, "org": org_bar, "ext": ext_bar, "k0": k0, "tf": tf, "kinds": kinds,
                        "box": box if box_swept else None, "a_htf": a, "id": f"{tf}:{r}:{ext_bar}"})
    out.sort(key=lambda s: (s["k0"], s["ext"]))
    return out


# ------------------------------------------------------------------------------------------------ PD arrays
class PDArrays:
    """FVG (F), IFVG (I), order block (O), rejection block (R): the user's primary arrays, confirmed at the close of the
    completing bar, invalidated by a close through (an invalidated FVG becomes an IFVG of the opposite polarity).
    F: 3-candle gap >= 0.1 ATR. O: last opposite candle before a displacement body >= 1.2 ATR that closes beyond it.
    R: wick >= 50% of the range of a confirmed 3/3 pivot candle (zone = the wick). Retests are counted."""

    def __init__(self, O, H, L, C, A, piv_w: int = 3):
        self.O, self.H, self.L, self.C, self.A, self.w = O, H, L, C, A, piv_w
        self.arr: List[dict] = []

    def _add(self, kind, pol, lo, hi, k, disp):
        if hi > lo:
            self.arr.append({"kind": kind, "pol": pol, "lo": lo, "hi": hi, "k": k, "dead": False, "ret": 0, "disp": disp})

    def step(self, k):
        O, H, L, C, a, w = self.O, self.H, self.L, self.C, self.A[k], self.w
        flips = []
        for z in self.arr:
            if z["dead"]:
                continue
            p = z["pol"]
            if (C[k] < z["lo"]) if p > 0 else (C[k] > z["hi"]):
                z["dead"] = True
                if z["kind"] == "F":
                    flips.append((-p, z["lo"], z["hi"]))
            elif k > z["k"] and ((L[k] <= z["hi"]) if p > 0 else (H[k] >= z["lo"])):
                z["ret"] += 1
        for p, lo, hi in flips:
            self._add("I", p, lo, hi, k, 0.0)
        if a is None or k < 2 * w + 1:
            return
        for p, lo, hi in ((1, H[k - 2], L[k]), (-1, H[k], L[k - 2])):
            if hi - lo >= 0.1 * a:
                self._add("F", p, lo, hi, k, abs(C[k - 1] - O[k - 1]) / a)
        body = C[k] - O[k]
        if abs(body) >= 1.2 * a:
            r = 1 if body > 0 else -1
            for j in (k - 1, k - 2, k - 3):
                if r * (C[j] - O[j]) < 0:
                    if r * (C[k] - (H[j] if r > 0 else L[j])) > 0:
                        self._add("O", r, L[j], H[j], k, abs(body) / a)
                    break
        p = k - w
        if all(L[p] < L[p + i] for i in range(1, w + 1)) and all(L[p] <= L[p - i] for i in range(1, w + 1)):
            rg = H[p] - L[p]
            if rg > 0 and min(O[p], C[p]) - L[p] >= 0.5 * rg:
                self._add("R", 1, L[p], min(O[p], C[p]), k, 0.0)
        if all(H[p] > H[p + i] for i in range(1, w + 1)) and all(H[p] >= H[p - i] for i in range(1, w + 1)):
            rg = H[p] - L[p]
            if rg > 0 and H[p] - max(O[p], C[p]) >= 0.5 * rg:
                self._add("R", -1, max(O[p], C[p]), H[p], k, 0.0)
        if len(self.arr) > 120:
            self.arr = [z for z in self.arr if not z["dead"] and k - z["k"] < 1380][-80:]

    def newest(self, pol, kinds, since):
        for z in reversed(self.arr):
            if z["k"] < since:
                return None
            if not z["dead"] and z["pol"] == pol and z["kind"] in kinds:
                return z
        return None

    def overlapping(self, pol, lo, hi, kinds):
        for z in reversed(self.arr):
            if not z["dead"] and z["pol"] == pol and z["kind"] in kinds and z["lo"] <= hi and lo <= z["hi"]:
                return z
        return None


# ------------------------------------------------------------------------------------------------ CVD (genuine ticks only)
def cvd_series(T, bars) -> Optional[Dict[str, list]]:
    """Tick-derived order flow per 1-minute bar (None without tick fields; candle estimates are never substituted).
    bv / sv = buyer / seller-initiated volume INFERRED by the quote rule (tick test inside the spread); bt / st = tick-test
    only (classification sensitivity, when present); uv = unclassified volume (no quote yet).
      ses   session-anchored CVD (resets 18:00 NY)        cc   continuous CVD within the contract segment (swing anchoring
      rol   rolling 60-minute delta                        uses differences of cc, so session resets do not matter)
      cvol  continuous volume (normalisation)              cct  continuous tick-test CVD (sensitivity)"""
    if "bv" not in bars:
        return None
    BV, SV, V = bars["bv"], bars["sv"], bars["v"]
    BT, ST = bars.get("bt"), bars.get("st")
    n = len(T)
    ses, cc, rol, cvol, cct, sid = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n, [0] * n
    s = c = vol = ct = 0.0
    sd = 0
    for k in range(n):
        d = (BV[k] or 0.0) - (SV[k] or 0.0)
        if k and ((T[k].hour >= 18 and T[k - 1].hour < 18) or (T[k] - T[k - 1]).total_seconds() > 3600):
            s, sd = 0.0, sd + 1
        s += d; c += d; vol += V[k] or 0.0
        if BT is not None:
            ct += (BT[k] or 0.0) - (ST[k] or 0.0)
        ses[k], cc[k], cvol[k], cct[k], sid[k] = s, c, vol, ct, sd
        rol[k] = c - (cc[k - 60] if k >= 60 else 0.0)
    return {"ses": ses, "cc": cc, "rol": rol, "cvol": cvol, "cct": cct, "sid": sid, "has_tick_rule": BT is not None}


def divergence(F, r: int, x: int, e: int, method: str = "swg") -> bool:
    """Regular divergence for a reversal in direction r between the reference extreme e and the new extreme x (price made
    a lower low for r=+1 / higher high for r=-1 there): CVD did NOT confirm it.
      ses  session CVD higher (lower) at x than at e, same session only
      swg  CVD anchored at the swing: cc[x] - cc[e] in direction r (continuous across session boundaries)
      rol  rolling 60-minute delta higher (lower) at x than at e
      nrm  (cc[x] - cc[e]) / volume traded between them >= 5% in direction r
      tk   swg with the tick-test classification (sensitivity)"""
    if F is None or e < 0 or x <= e:
        return False
    if method == "ses":
        return F["sid"][x] == F["sid"][e] and r * (F["ses"][x] - F["ses"][e]) > 0
    if method == "rol":
        return r * (F["rol"][x] - F["rol"][e]) > 0
    if method == "nrm":
        v = F["cvol"][x] - F["cvol"][e]
        return v > 0 and r * (F["cc"][x] - F["cc"][e]) / v >= 0.05
    if method == "tk":
        return F["has_tick_rule"] and r * (F["cct"][x] - F["cct"][e]) > 0
    return r * (F["cc"][x] - F["cc"][e]) > 0


def hidden_divergence(F, r: int, x: int, e: int) -> bool:
    """EXPERIMENTAL (continuation): price held a higher low (r=+1) at x vs e while CVD made a lower low."""
    return F is not None and 0 <= e < x and r * (F["cc"][x] - F["cc"][e]) < 0
