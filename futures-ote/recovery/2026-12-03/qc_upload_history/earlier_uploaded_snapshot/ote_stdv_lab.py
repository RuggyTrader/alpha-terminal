"""ALPHA TERMINAL STDV + CVD + PD-array research lab (MNQ, 1-minute, SIMULATED). Isolated from Configuration A.

STDV = the user's ICT-style LINEAR Fibonacci projections (TradingView Fib Retracement, Reverse off, log scale off), NOT
statistical standard deviations. TradingView puts level 1 at the first drawn point (p1) and level 0 at the second point
(p2); negative values are extensions beyond p2 in the direction p1 -> p2:   price(L) = p2 + (p1 - p2) * L.
Levels (exact): 1, 0.5, 0, -1, -1.5, -2, -2.25, -2.5, -3.5, -4, -4.25, -4.5, -4.75. Zones studied: E -1..-1.5,
P -2..-2.5, I -3.5, D -4..-4.75. CONTROL levels/zones (not in the user's set) measure the same statistics at other
extensions, so a level only "works" if it beats the controls. Colours are the user's grouping, not trading rules.

Causality: anchors exist only from the bar that completes them (pivots after confirmation, ranges after they close);
PD arrays from the close of the bar that completes them; tick CVD is the running sum up to the bar. Study outcomes are
labels measured AFTER the event (barrier first-passage from the event bar's close), never used to create events.

Anchor families: SW confirmed 5/5 swing leg (>= 1 ATR) | SWP SW whose end wick-swept the previous same-side swing and
closed back | DSP SW containing a body >= 1.5 ATR in its direction | MSS SW that closed beyond the previous opposite
structure swing | CONS 30-bar range <= 3 ATR broken by a close | OR 09:30-09:59 NY | ASIA 20:00-23:59 NY | CBDR
14:00-19:59 NY | PDR previous Globex day (18:00-17:00). Ranges project both ways (two legs).
PD arrays: F FVG (3-bar gap >= 0.1 ATR) | I IFVG (FVG closed through, polarity flipped) | O order block (last opposite
candle before a body >= 1.2 ATR closing beyond it) | B breaker (OB closed through, flipped) | R rejection block (wick >= 50%
of a confirmed pivot bar) | P balanced price range (overlap of a new FVG with an alive opposite FVG). Mitigation blocks
are not implemented (no objective definition agreed). Aggressor side for CVD is INFERRED (quote rule), see qc/main.py.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from ote_indicators import atr as _atr, pivot_high, pivot_low, round_to_mintick
from ote_research_features import tfeats

LEVELS = (1.0, 0.5, 0.0, -1.0, -1.5, -2.0, -2.25, -2.5, -3.5, -4.0, -4.25, -4.5, -4.75)
CONTROL = (0.75, 0.25, -0.5, -0.75, -1.25, -1.75, -2.75, -3.0, -3.25, -3.75, -5.0, -5.5)
ALL = tuple(sorted(set(LEVELS + CONTROL), reverse=True))
ZONES = (("E", -1.0, -1.5), ("P", -2.0, -2.5), ("I", -3.5, -3.5), ("D", -4.0, -4.75), ("X1", -0.5, -0.75), ("X2", -2.75, -3.25), ("X3", -5.0, -5.5))
ZNEAR = {z[1]: z[0] for z in ZONES}            # near-edge level -> zone
FLAGZ = ("E", "P", "I", "D", "X2")             # zones with condition breakdowns (X2 = control)
FLAGS = ("sw", "rj", "F", "I", "O", "B", "R", "P", "cv", "ab")
FAMS = ("SW", "SWP", "DSP", "MSS", "CONS", "OR", "ASIA", "CBDR", "PDR")
RANGES = {"OR": (570, 600, 360), "ASIA": (1200, 1440, 960), "CBDR": (840, 1200, 1200)}   # start, end (minutes ET), life (bars)
HZ = 120                                       # study horizon (bars)


def fib(p1: float, p2: float, level: float) -> float:
    """TradingView Fib Retracement price of a level (Reverse off, linear): 1 at p1, 0 at p2, negatives beyond p2."""
    return p2 + (p1 - p2) * level


def anchors(T, O, H, L, C, A, PH, PL, fams, MN) -> Dict[int, List[dict]]:
    """Causal anchors keyed by the bar that establishes them: {k: [dict(fam, p1, p2, e=end bar, life)]}."""
    out: Dict[int, List[dict]] = {}
    add = lambda k, **a: out.setdefault(k, []).append(a)
    n = len(C)
    hs, ls = [], []                            # recent confirmed pivots (price, bar)
    rng: Dict[str, list] = {}                  # family -> [hi, hi bar, lo, lo bar, open]
    pdr = None
    cons_cool = -1
    for k in range(n):
        a, m = A[k], MN[k]
        if PH[k] is not None:
            hs = (hs + [(PH[k], k - 5)])[-20:]
        if PL[k] is not None:
            ls = (ls + [(PL[k], k - 5)])[-20:]
        for pv, opp, same, d in ((PL[k], hs, ls, -1), (PH[k], ls, hs, 1)):
            if pv is None or not opp or a is None or opp[-1][1] >= k - 5:
                continue
            (p1, sb), p2, eb = opp[-1], pv, k - 5
            if abs(p2 - p1) < a:
                continue
            fk = ["SW"]
            prev = same[-2] if len(same) >= 2 else None
            if prev is not None and d * (p2 - prev[0]) > 0 and d * (prev[0] - C[eb]) >= 0:
                fk.append("SWP")
            if any(d * (C[j] - O[j]) >= 1.5 * (A[j] or 1e9) for j in range(sb, eb + 1)):
                fk.append("DSP")
            st = [x for x in same if x[1] < sb]
            if st and any(d * (C[j] - st[-1][0]) > 0 for j in range(sb, eb + 1)):
                fk.append("MSS")
            for f in fk:
                if f in fams:
                    add(k, fam=f, p1=p1, p2=p2, e=eb, life=390)
        if "CONS" in fams and k >= 31 and k > cons_cool and A[k - 1] is not None:
            hi, lo = max(H[k - 30:k]), min(L[k - 30:k])
            if hi - lo <= 3 * A[k - 1] and (C[k] > hi or C[k] < lo):
                up = C[k] > hi
                e = max(range(k - 30, k), key=lambda j: H[j]) if up else min(range(k - 30, k), key=lambda j: L[j])
                add(k, fam="CONS", p1=lo if up else hi, p2=hi if up else lo, e=e, life=240)
                cons_cool = k + 30
        for f, (s0, s1, life) in RANGES.items():
            if f not in fams:
                continue
            r = rng.get(f)
            if s0 <= m < s1:
                if r is None or not r[4]:
                    r = rng[f] = [H[k], k, L[k], k, True]
                if H[k] > r[0]:
                    r[0], r[1] = H[k], k
                if L[k] < r[2]:
                    r[2], r[3] = L[k], k
            elif r is not None and r[4]:
                r[4] = False
                if r[0] > r[2]:
                    add(k, fam=f, p1=r[2], p2=r[0], e=r[1], life=life)
                    add(k, fam=f, p1=r[0], p2=r[2], e=r[3], life=life)
        if "PDR" in fams:
            if m >= 1080 and (k == 0 or MN[k - 1] < 1080 or (T[k] - T[k - 1]).total_seconds() > 3600):
                if pdr is not None and pdr[0] > pdr[2]:
                    add(k, fam="PDR", p1=pdr[2], p2=pdr[0], e=pdr[1], life=1380)
                    add(k, fam="PDR", p1=pdr[0], p2=pdr[2], e=pdr[3], life=1380)
                pdr = [H[k], k, L[k], k]
            elif pdr is not None:
                if H[k] > pdr[0]:
                    pdr[0], pdr[1] = H[k], k
                if L[k] < pdr[2]:
                    pdr[2], pdr[3] = L[k], k
    return out


class PDT:
    """Causal PD-array tracker (confirmed at the close of the completing bar; invalidated by a close through)."""

    def __init__(self, O, H, L, C, A, PH, PL):
        self.O, self.H, self.L, self.C, self.A, self.PH, self.PL = O, H, L, C, A, PH, PL
        self.arr: List[dict] = []

    def _add(self, kind, pol, lo, hi, k):
        if hi > lo:
            self.arr.append({"kind": kind, "pol": pol, "lo": lo, "hi": hi, "k": k, "dead": False, "ret": 0})

    def step(self, k):
        O, H, L, C, a = self.O, self.H, self.L, self.C, self.A[k]
        new = []
        for z in self.arr:
            if z["dead"]:
                continue
            p = z["pol"]
            if (C[k] < z["lo"]) if p > 0 else (C[k] > z["hi"]):
                z["dead"] = True
                if z["kind"] in "FO":
                    new.append(("I" if z["kind"] == "F" else "B", -p, z["lo"], z["hi"]))
            elif k > z["k"] and ((L[k] <= z["hi"]) if p > 0 else (H[k] >= z["lo"])):
                z["ret"] += 1
        for kind, p, lo, hi in new:
            self._add(kind, p, lo, hi, k)
        if a is None or k < 3:
            return
        for p, lo, hi in ((1, H[k - 2], L[k]), (-1, H[k], L[k - 2])):
            if hi - lo >= 0.1 * a:
                for z in self.arr:
                    if z["kind"] == "F" and z["pol"] == -p and not z["dead"] and z["lo"] < hi and lo < z["hi"]:
                        self._add("P", p, max(lo, z["lo"]), min(hi, z["hi"]), k)
                        break
                self._add("F", p, lo, hi, k)
        body = C[k] - O[k]
        if abs(body) >= 1.2 * a:
            r = 1 if body > 0 else -1
            for j in (k - 1, k - 2, k - 3):
                if r * (C[j] - O[j]) < 0:
                    if r * (C[k] - (H[j] if r > 0 else L[j])) > 0:
                        self._add("O", r, L[j], H[j], k)
                    break
        for pv, r in ((self.PL[k], 1), (self.PH[k], -1)):
            if pv is not None:
                p = k - 5
                rg = H[p] - L[p]
                w = (min(O[p], C[p]) - L[p]) if r > 0 else (H[p] - max(O[p], C[p]))
                if rg > 0 and w >= 0.5 * rg:
                    self._add("R", r, L[p] if r > 0 else max(O[p], C[p]), min(O[p], C[p]) if r > 0 else H[p], k)
        if len(self.arr) > 80:
            self.arr = [z for z in self.arr if not z["dead"] and k - z["k"] < 1380][-60:]

    def find(self, pol, lo, hi, kinds, since=-1):
        for z in reversed(self.arr):
            if not z["dead"] and z["pol"] == pol and z["kind"] in kinds and z["k"] >= since and z["lo"] <= hi and lo <= z["hi"]:
                return z
        return None

    def newest(self, pol, kinds, since):
        for z in reversed(self.arr):
            if z["k"] < since:
                return None
            if not z["dead"] and z["pol"] == pol and z["kind"] in kinds:
                return z
        return None


class Proj:
    """Active STDV projections. step(k) returns first-touch events at bar k: (anchor, level, approach direction)."""

    def __init__(self, H, L, C, anc):
        self.H, self.L, self.C, self.anc = H, L, C, anc
        self.act: List[dict] = []

    def step(self, k):
        H, L, C = self.H, self.L, self.C
        ev = []
        keep = []
        for a in self.act:
            if k > a["exp"]:
                continue
            up, dn = a["up"], a["dn"]
            while up and H[k] >= up[-1][1]:
                ev.append((a, up.pop()[0], 1))
            while dn and L[k] <= dn[-1][1]:
                ev.append((a, dn.pop()[0], -1))
            d = a["d"]
            if d * (C[k] - a["p1"]) < 0 or not (up or dn):
                continue
            keep.append(a)
        for a in self.anc.get(k, ()):
            if a["fam"] in ("SW", "SWP", "DSP", "MSS", "CONS"):
                keep = [b for b in keep if not (b["fam"] == a["fam"] and b["d"] * (a["p2"] - a["p1"]) > 0)]
            d = 1 if a["p2"] > a["p1"] else -1
            lv = [(x, fib(a["p1"], a["p2"], x)) for x in ALL]
            b = dict(a, d=d, exp=k + a["life"], k=k,
                     up=sorted([v for v in lv if v[1] > C[k]], key=lambda v: -v[1]),
                     dn=sorted([v for v in lv if v[1] < C[k]], key=lambda v: v[1]))
            keep.append(b)
        self.act = keep
        return ev


def _outcome(H, L, C, A, k, a, n):
    """Barrier first-passage from the close of bar k: (rev1, cont1, rev2, cont2, max excursion in approach direction)."""
    ref, at = C[k], A[k]
    res = [0, 0, 0, 0]
    done = [False, False]
    mx = 0.0
    for j in range(k + 1, min(n, k + HZ + 1)):
        up, dn = H[j] - ref, ref - L[j]
        fav, adv = (up, dn) if a > 0 else (dn, up)
        mx = max(mx, fav)
        for i, m in enumerate((1.0, 2.0)):
            if done[i]:
                continue
            hc, hr = fav >= m * at, adv >= m * at
            if hc or hr:
                done[i] = True
                if hc != hr:
                    res[2 * i + (1 if hc else 0)] = 1
        if done[0] and done[1] and j - k >= HZ:
            break
    return res[0], res[1], res[2], res[3], mx


def _ctx(bars):
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    A = _atr(H, L, C, 14)
    MN = [t.hour * 60 + t.minute for t in T]
    SD, sid = [], 0                            # Globex session number (sessions start 18:00 ET), as tick CVD resets
    for k in range(len(T)):
        if k and ((MN[k] >= 1080 > MN[k - 1]) or (T[k] - T[k - 1]).total_seconds() > 3600):
            sid += 1
        SD.append(sid)
    return T, O, H, L, C, A, pivot_high(H, 5, 5), pivot_low(L, 5, 5), MN, SD


def _absorb(f, V, O, H, L, C, j, r):
    """Absorption at bar j for a reversal in direction r: aggressive volume against r >= 25% of volume, volume >= 1.5x
    its prior 20-bar mean, and the bar closes in the half nearer r."""
    va, rg = f["vavg20"][j], H[j] - L[j]
    if not V[j] or not va or rg <= 0:
        return False
    pos = (C[j] - L[j]) / rg
    return -r * f["dl"][j] >= 0.25 * V[j] and V[j] >= 1.5 * va and (pos >= 0.5 if r > 0 else pos <= 0.5)


def study(bars, window, fams, cut):
    """Event study of STDV level touches. Returns {fam: {period: {"lv": {level: [n,r1,c1,nx]}, "zn": {zone: [..]}}}}."""
    T, O, H, L, C, A, PH, PL, MN, SD = _ctx(bars)
    n = len(C)
    V = bars.get("v")
    f = tfeats({"C": C, "t": T, "B": bars})
    anc = anchors(T, O, H, L, C, A, PH, PL, fams, MN)
    pr, pdt = Proj(H, L, C, anc), PDT(O, H, L, C, A, PH, PL)
    lows = highs = None                          # latest confirmed pivot [price, bar, taken_bar]
    res: Dict[str, Any] = {}
    cache = {}
    for k in range(n):
        pdt.step(k)
        for p in ("PL", "PH"):
            src = PL if p == "PL" else PH
            if src[k] is not None:
                if p == "PL":
                    lows = [src[k], k - 5, None]
                else:
                    highs = [src[k], k - 5, None]
        if lows and lows[2] is None and L[k] < lows[0]:
            lows[2] = k
        if highs and highs[2] is None and H[k] > highs[0]:
            highs[2] = k
        ev = pr.step(k)
        if not ev or A[k] is None or not (window[0] <= T[k] < window[1]) or k + 1 >= n:
            continue
        per = "tr" if cut is None or T[k] < cut else "va"
        for a, lvl, ap in ev:
            key = (k, ap)
            o = cache.get(key)
            if o is None:
                o = cache[key] = _outcome(H, L, C, A, k, ap, n)
                if len(cache) > 4096:
                    cache.clear()
                    cache[key] = o
            r1, c1, r2, c2, mx = o
            S = res.setdefault(a["fam"], {}).setdefault(per, {"lv": {}, "zn": {}})
            nxt = [x for x in LEVELS if x < lvl]
            if lvl < 0 and ap == a["d"] and nxt:
                tgt = fib(a["p1"], a["p2"], nxt[0])
                nx = int(mx >= ap * (tgt - C[k]))
            else:
                nx = 0
            if lvl < 0 and ap != a["d"]:
                continue                             # extensions count only when reached in the projection direction
            cell = S["lv"].setdefault(str(lvl), [0, 0, 0, 0])
            cell[0] += 1; cell[1] += r1; cell[2] += c1; cell[3] += nx
            z = ZNEAR.get(lvl)
            if z is None:
                continue
            zc = S["zn"].setdefault(z, [0] * (6 + (3 * len(FLAGS) if z in FLAGZ else 0)))
            for i, v in enumerate((1, r1, c1, r2, c2, nx)):
                zc[i] += v
            if z not in FLAGZ:
                continue
            P, r = fib(a["p1"], a["p2"], lvl), -ap
            lo, hi = P - 0.5 * A[k], P + 0.5 * A[k]
            piv = lows if ap < 0 else highs
            fl = {"sw": bool(piv and piv[2] == k), "rj": ap * (C[k] - P) < 0}
            for kd in "FIOBRP":
                fl[kd] = pdt.find(r, lo, hi, kd) is not None
            if f is not None:
                e = a["e"]
                fl["cv"] = SD[e] == SD[k] and ap * (f["cvd"][k] - f["cvd"][e]) < 0
                fl["ab"] = any(_absorb(f, V, O, H, L, C, j, r) for j in (k - 1, k) if j >= 0)
            for i, g in enumerate(FLAGS):
                if fl.get(g):
                    zc[6 + 3 * i] += 1; zc[7 + 3 * i] += r1; zc[8 + 3 * i] += c1
    return res


def merge_study(acc, part):
    for fam, ps in part.items():
        for per, S in ps.items():
            D = acc.setdefault(fam, {}).setdefault(per, {"lv": {}, "zn": {}})
            for g in ("lv", "zn"):
                for key, v in S[g].items():
                    cur = D[g].setdefault(key, [0] * len(v))
                    for i, x in enumerate(v):
                        cur[i] += x
    return acc


# --------------------------------------------------------------------------------------------- strategy models
# Each model is a set of required components, pre-registered 2026-11-30 BEFORE any lab result. Reversal sequence (bull):
#   arm   stdv: first touch of the zone's near edge by a down-projection (d=-1) of the anchor family
#         (no stdv, cvd): a low below the latest confirmed swing low with session tick CVD above its value there
#   then within 30 bars, all required: sweep (latest confirmed swing low taken since arm) | cvd (regular divergence at the
#   arm extreme vs the anchor end / swing; abs: absorption at the extreme) | disp (body >= 1.2 ATR up) | mss (close above
#   the latest swing high confirmed before the extreme) | pd (alive bullish array of the given kinds created after arm)
#   entry: limit at the PD array's near boundary (mid: its midpoint; ote: 0.705 of extreme -> high, inside the array);
#          without pd: limit at the confirming close (stdv-only additionally needs a close back inside the zone's near edge)
#   stop: arm extreme -/+ 0.1 ATR; target: rr x risk (or the anchor's level 0 if tgt="L0"); unfilled orders expire after
#   30 bars or when the stop price trades. One position at a time, 1 MNQ contract, the shared Broker emulator and costs.
#   cont (L4): any new FVG/OB created by a displacement candle, limit at its near boundary, stop beyond the 3-bar origin.
#   ec (LC): E-zone touch, then a new continuation array -> limit at it, stop beyond the array, target the -2 level.
MODELS = {
    "L2": dict(stdv="P"), "L3": dict(cvd=1), "L4": dict(cont=1, pd="FO"), "L5": dict(stdv="P", cvd=1),
    "L6": dict(stdv="P", pd="FIO"), "L7": dict(cvd=1, pd="FIO"), "L8": dict(stdv="P", cvd=1, pd="FIO"),
    "L9": dict(stdv="P", cvd=1, pd="FIO", ote=1), "L10": dict(stdv="P", cvd=1, pd="FIO", sweep=1),
    "L11": dict(stdv="P", cvd=1, pd="FIO", mss=1), "L12": dict(stdv="P", cvd=1, pd="FIO", sweep=1, disp=1, mss=1),
    "L6S": dict(stdv="P", pd="FIO", sweep=1), "L6M": dict(stdv="P", pd="FIO", mss=1, disp=1),
    "L6C": dict(stdv="P", pd="FIO", sweep=1, disp=1, mss=1), "L6D": dict(stdv="D", pd="FIO"), "L6E": dict(stdv="E", pd="FIO"),
    "L6X": dict(stdv="X2", pd="FIO"), "L2X": dict(stdv="X2"),
    "H1": dict(stdv="P", cvd=1, pd="I"), "H2": dict(stdv="P", cvd="abs", pd="F"), "H3": dict(stdv="D", cvd=1, pd="FIO"),
    "LC": dict(ec="E", pd="FO"),
}
ZPAIR = {z[0]: (z[1], z[2]) for z in ZONES}


def model_run(bars, st, ex, window, spec):
    """spec: dict(model=id, fam=anchor family, rr=2.0, entry='bound'|'mid', tgt=None|'L0', rth=False)."""
    from ote_strategy import Broker
    cfg = dict(MODELS[spec["model"]], **{k: v for k, v in spec.items() if k != "model"})
    T, O, H, L, C, A, PH, PL, MN, SD = _ctx(bars)
    n, tick, pv = len(C), ex.tick, ex.point_value
    V = bars.get("v")
    f = tfeats({"C": C, "t": T, "B": bars})
    need_cvd = cfg.get("cvd")
    zone = cfg.get("stdv") or cfg.get("ec")
    anc = anchors(T, O, H, L, C, A, PH, PL, (cfg.get("fam", "SW"),), MN) if zone else {}
    pr, pdt = Proj(H, L, C, anc), PDT(O, H, L, C, A, PH, PL)
    br = Broker(ex)
    realized, eq_close, eq_low = 0.0, [], []
    diag = {"arms": 0, "orders": 0, "expired": 0, "no_tick": int(bool(need_cvd) and f is None)}
    lows = highs = None
    hl = {1: [], -1: []}                         # recent confirmed swing highs (1) / lows (-1): (price, bar)
    arm = {1: None, -1: None}
    plan, age, ordk = None, 0, None
    rr, kinds = cfg.get("rr", 2.0), cfg.get("pd") or ""
    for k in range(n):
        o, h, l, c, a = O[k], H[k], L[k], C[k], A[k]
        br.process_bar(k, T[k], o, h, l, c, plan or {"init_stop": None, "tp2": None})
        if br.closed and br.closed[-1].exit_bar == k and not getattr(br.closed[-1], "_b", False):
            tr = br.closed[-1]; tr._b = True; realized += tr.net
            tr.reason = "TP2" if tr.reason == "TP" else "SL"
        pdt.step(k)
        if PL[k] is not None:
            lows = [PL[k], k - 5, None]
            hl[-1] = (hl[-1] + [(PL[k], k - 5)])[-10:]
        if PH[k] is not None:
            highs = [PH[k], k - 5, None]
            hl[1] = (hl[1] + [(PH[k], k - 5)])[-10:]
        ev = pr.step(k)
        if br.pending is not None and br.pos is None:
            age += 1
            s = br.pending["side"]
            if age > 30 or s * (l if s > 0 else h) <= s * plan["init_stop"]:
                br.cancel_all(); diag["expired"] += 1
        last = window is not None and (k + 1 >= n or T[k + 1] >= window[1]) and T[k] < window[1]
        live = (window is None or window[0] <= T[k] < window[1]) and not last
        if last:
            if br.pos is not None:
                br.close_market(k, T[k], c, "ROLL"); tr = br.closed[-1]; tr._b = True; realized += tr.net
            br.cancel_all()
        if a is not None and live and not (need_cvd and f is None):
            ok_t = not cfg.get("rth") or 570 <= MN[k] < 960
            # ---- arming
            for e_a, lvl, ap in ev:
                z = ZNEAR.get(lvl)
                if z == zone and ap == e_a["d"]:
                    r = ap if cfg.get("ec") else -ap
                    arm[r] = {"k": k, "x": l if r > 0 else h, "xb": k, "anc": e_a, "sw": False, "disp": False}
                    diag["arms"] += 1
            if not zone and not cfg.get("cont"):
                for r, piv in ((1, lows), (-1, highs)):
                    if piv and piv[2] is None and ((l < piv[0]) if r > 0 else (h > piv[0])):
                        piv[2] = k
                        if f is not None and SD[piv[1]] == SD[k] and r * (f["cvd"][k] - f["cvd"][piv[1]]) > 0:
                            arm[r] = {"k": k, "x": l if r > 0 else h, "xb": k, "anc": None, "ref": piv[1], "sw": True, "disp": False}
                            diag["arms"] += 1
            for piv, s in ((lows, 1), (highs, -1)):
                if piv and piv[2] is None and ((l < piv[0]) if s > 0 else (h > piv[0])):
                    piv[2] = k
                    if arm[s] is not None:
                        arm[s]["sw"] = True
            if cfg.get("cont") and br.pos is None and br.pending is None and ok_t:
                z = pdt.newest(1 if c > o else -1, kinds, k)
                if z is not None and any(z["pol"] * (C[j] - O[j]) >= 1.2 * (A[j] or 1e9) for j in (k - 1, k)):
                    r = z["pol"]
                    lim = z["hi"] if r > 0 else z["lo"]
                    stop = (min(L[k - 3:k + 1]) if r > 0 else max(H[k - 3:k + 1])) - r * 0.1 * a
                    plan, age = _order(br, r, lim, stop, rr, tick, diag), 0
                continue
            for r in (1, -1):
                s = arm[r]
                if s is None:
                    continue
                if k - s["k"] > 30:
                    arm[r] = None
                    continue
                if (l < s["x"]) if r > 0 else (h > s["x"]):
                    s["x"], s["xb"] = (l if r > 0 else h), k
                if k > s["k"] and r * (c - o) >= 1.2 * a:
                    s["disp"] = True
                if br.pos is not None or br.pending is not None or not ok_t:
                    continue
                an = s["anc"]
                if cfg.get("ec"):
                    zz = pdt.newest(r, kinds, s["k"] + 1)
                    if zz is None:
                        continue
                    lim = zz["hi"] if r > 0 else zz["lo"]
                    stop = (zz["lo"] if r > 0 else zz["hi"]) - r * 0.1 * a
                    tgt = fib(an["p1"], an["p2"], -2.0)
                    plan, age = _order(br, r, lim, stop, None, tick, diag, tgt), 0
                    arm[r] = None
                    continue
                if need_cvd == "abs":
                    if not any(_absorb(f, V, O, H, L, C, j, r) for j in (s["xb"] - 1, s["xb"], s["xb"] + 1) if 0 <= j <= k):
                        continue
                elif need_cvd:
                    ref = an["e"] if an is not None else s["ref"]
                    if SD[ref] != SD[s["xb"]] or not r * (f["cvd"][s["xb"]] - f["cvd"][ref]) > 0:
                        continue
                if cfg.get("sweep") and not s["sw"]:
                    continue
                if cfg.get("disp") and not s["disp"]:
                    continue
                if cfg.get("mss"):
                    st = [x for x in hl[r] if x[1] < s["xb"]]
                    if not st or not r * (c - st[-1][0]) > 0:
                        continue
                stop = s["x"] - r * 0.1 * a
                if kinds:
                    zz = pdt.newest(r, kinds, s["k"])
                    if zz is None:
                        continue
                    lim = (zz["hi"] if r > 0 else zz["lo"]) if cfg.get("entry", "bound") == "bound" else (zz["lo"] + zz["hi"]) / 2
                    if cfg.get("ote"):
                        ext = max(H[s["xb"]:k + 1]) if r > 0 else min(L[s["xb"]:k + 1])
                        lim = ext - r * 0.705 * abs(ext - s["x"])
                        if not zz["lo"] <= lim <= zz["hi"]:
                            continue
                    if r * (c - lim) < 0:
                        continue
                else:
                    if zone:
                        P = fib(an["p1"], an["p2"], ZPAIR[zone][0])
                        if not r * (c - P) > 0:
                            continue
                    lim = c
                tgt = fib(an["p1"], an["p2"], 0.0) if (cfg.get("tgt") == "L0" and an is not None) else None
                plan, age = _order(br, r, lim, stop, rr, tick, diag, tgt), 0
                arm[r] = None
                arm[-r] = None
        ur = ul = 0.0
        if br.pos is not None:
            p = br.pos
            ur = p.side * (c - p.entry) * p.qty * pv
            ul = p.side * ((l if p.side > 0 else h) - p.entry) * p.qty * pv
        eq_close.append(realized + ur); eq_low.append(realized + ul)
    return {"trades": br.closed, "open": br.pos, "eq_close": eq_close, "eq_low": eq_low, "diag": diag, "settings": {}, "execution": {"name": ex.name}}


def _order(br, r, lim, stop, rr, tick, diag, tgt=None):
    lim, stop = round_to_mintick(lim, tick), round_to_mintick(stop, tick)
    risk = r * (lim - stop)
    if risk < 2 * tick:
        return None
    tp = round_to_mintick(tgt if tgt is not None else lim + r * rr * risk, tick)
    if r * (tp - lim) < risk * 0.5:
        return None
    br.place_entry(r, 1.0, lim)
    br.set_exit(tp, stop)
    diag["orders"] += 1
    return {"init_stop": stop, "tp2": tp}


# --------------------------------------------------------------------------------------------- QuantConnect jobs
class StudyJob:
    """mode=lab job 'STUDY' or 'STUDY=SW+SWP+...': event study of the anchor families, train / validation split."""

    def __init__(self, fams):
        self.name, self.fams, self.acc = "STUDY=" + "+".join(fams), tuple(fams), {}

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_replay import window
        import pandas as pd
        w = window(seg, lo, hi)
        if w is not None:
            merge_study(self.acc, study(bars, w, self.fams, pd.Timestamp(CUT).tz_localize("America/New_York")))

    def result(self, hold_start):
        return {"study": self.acc, "levels": [str(x) for x in ALL], "flags": FLAGS, "zone_cols": ["n", "r1", "c1", "r2", "c2", "nx"], "cut": CUT}


class ModelJob:
    """mode=lab job 'L6', 'L6@SWP' or 'L6@SWP:C3_conservative': one pre-registered model, 1 MNQ contract."""

    def __init__(self, item, spec):
        from mffu_experiments import execution_for
        from ote_replay import PeriodAccumulator
        body, _, sc = item.partition(":")
        mid, _, fam = body.partition("@")
        if mid not in MODELS or (fam and fam not in FAMS):
            raise ValueError(f"unknown lab model {item}")
        self.sc = sc or "C2_base"
        self.name, self.spec = f"{body}__{self.sc}", dict(model=mid, fam=fam or "SW")
        self.ex, self.acc = execution_for(self.sc, spec), PeriodAccumulator()

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_replay import window
        w = window(seg, lo, hi)
        if w is not None:
            self.acc.add(model_run(bars, st, self.ex, w, self.spec), bars["t"], w[0], w[1], seg["symbol"])

    def result(self, hold_start):
        import pandas as pd
        from ote_research import summary
        res, times = self.acc.result()
        out = summary(res, times)
        tr = res["trades"]
        w = [x.net for x in tr if x.net > 0]
        ls = [x.net for x in tr if x.net <= 0]
        wk: Dict[str, float] = {}
        for x in tr:
            p = str(pd.Timestamp(x.exit_time).tz_localize(None).to_period("W-SUN"))
            wk[p] = wk.get(p, 0.0) + x.net
        nets = [x.net for x in tr]
        mu = sum(nets) / len(nets) if nets else 0.0
        sd = math.sqrt(sum((v - mu) ** 2 for v in nets) / (len(nets) - 1)) if len(nets) > 1 else 0.0
        out.update(aw=round(sum(w) / len(w), 2) if w else None, al=round(sum(ls) / len(ls), 2) if ls else None,
                   bw=round(max(wk.values()), 2) if wk else None, ww=round(min(min(wk.values()), 0.0), 2) if wk else None,
                   slip=round(sum(x.slippage_usd for x in tr), 2), sd=round(sd, 2), diag=res["diag"])
        return out


CUT = "2023-01-01"     # chronological split inside the development period (same as ote_engine.research.SPLIT)


def lab_jobs(items, spec):
    jobs = []
    for it in items:
        if it.startswith("STUDY"):
            fams = it.partition("=")[2].split("+") if "=" in it else list(FAMS)
            if not fams or any(f not in FAMS for f in fams):
                raise ValueError(f"unknown study families {it}")
            jobs.append(StudyJob(fams))
        else:
            jobs.append(ModelJob(it, spec))
    return jobs
