"""ALPHA TERMINAL AMD strategy, v2 — rebuilt from the user's reference screenshots (Nov 25 / 30, Dec 1 2026) and the
user's corrections of 2026-12-01 12:41. Independent of OTE. SIMULATED research only.

Every rule below is a CANDIDATE to be compared, not a hard-coded truth:
  anchors   manipulation legs (amd/core.setups) on 5m, 15m or both at once; every active projection is kept, so
            several projections from separate 5m and 15m legs coexist; cf = the entry level lies within
            0.1 x the smaller leg of an enabled level of another active projection (STDV confluence)
  entry     imm  limit at the entry level as soon as the projection is usable
            div  after the level is touched, a confirmed 1m swing (3 bars each side) with CVD divergence:
                 reg  price lower low + CVD higher low (long; mirrored for shorts)
                 hid  price higher/equal low + CVD lower low (the user's Nov 25 pattern; also called absorption)
                 any  either      -> limit at the confirming close, 5-bar life
  CVD       tick  genuine tick data, buyer / seller INFERRED from bid / ask per trade (primary)
            tv    replica of TradingView's Cumulative Volume Delta (ESTIMATE): on minute charts TradingView uses
                  1-minute intrabars; an intrabar's whole volume is positive if close > open, negative if close < open;
                  if close = open it compares with the previous intrabar's close, and if that is equal too it keeps
                  the previous intrabar's sign; the sum resets at the start of each anchor period (1 day here,
                  Globex day from 18:00 New York — ASSUMPTION: the user's anchor setting is not visible)
  stop      leg50 / leg25  entry level -/+ 0.5 / 0.25 x the manipulation leg
            int   beyond the latest confirmed 1m swing beyond the entry (internal structure)
            ext   beyond the latest confirmed HTF swing beyond the entry (external structure)
            man   imm: the next enabled STDV level beyond the entry; div: the post-touch (manipulation) extreme
            pd    beyond the nearest alive 1m FVG / IFVG / OB / RB of trade polarity at or beyond the entry
            all with a 0.1 x ATR(1m) buffer; a stop is never moved further away
  target    L0 / L05 / L1  STDV 0 / 0.5 / 1 of the anchor leg;  int nearest 1m swing >= 1R;  ext nearest untaken
            external liquidity (HTF swing, session, previous day) >= 2R;  pd nearest opposing alive 1m PD array >= 1R;
            cf nearest enabled level of ANOTHER active projection >= 1R
  break-even none | b50 the user's rule, 50% of the way to the target | bL0 when STDV 0 trades |
            bst structural: a new 1m swing forms beyond the entry in the trade's favour; never loosened
  trail     trA  dynamic AMD trailing: each later same-direction manipulation leg (5m or 15m) that completes after the
                 entry moves the stop to just beyond that leg's extreme (only ever tightens)
  noise     nbO / nbI keep only setups outside / inside the noise band (H1); nbV keep only setups on the VWAP side of the
            trade (H2); tsg1 / tsg2 target = entry +/- 1 / 2 x the sigma move (H4); trN Chuk-style resting stop, every
            5 minutes to the band edge or VWAP (whichever is tighter), only tightens and only below / above price (H5).
            Band state, VWAP alignment and displacement are recorded for every trade (H1-H3 splits); overnight setups
            have no band and are tagged 'na' (filters skip them, counted in diag nb_skip).
  target+   sx   STDV extension of the distribution: one leg beyond the leg origin (level 1) in the trade direction
            none no fixed target (exit by stop / break-even / trailing / the 16:10 flat)
  TV anchor aD 18:00 NY daily (default), aS each session open (Asia, London, NY AM, NY PM), aW weekly (Sunday 18:00), aN never
  MFFU      every position is flattened at 16:10 New York and no orders are placed 16:10-18:00 (MFFU S17); 1 contract only
Scalp (S) and extended (X) are presets: S = tgt int, be none; X = tgt ext, be bst (both overridable).
"""
from __future__ import annotations

from typing import Any, Dict, List

from ote_engine.indicators import atr, round_to_mintick
from .core import LEVELS, fib, htf, fractals, pools, setups, cvd_series, PDArrays, session_of

BASE = dict(tf="15", strict=0, lvl=-2.5, entry="imm", div="hid", cvd="tick", stop="leg50", tgt="L1", be="bL0", cf=0, tol=0.02, tr="", anc="D", nb="", sgk=0.0)
NEG = [x for x in LEVELS if x <= 0]
DG_KEEP = ("mfe_R_hist(<.5,<1,<2,<3,<5,5+)", "losers_reached_1R", "losers_reached_2R", "n_losers", "be_exits", "hold_win", "hold_loss",
           "max_win", "max_loss", "loss_streak", "wins_at_least")


def parse(spec: str) -> dict:
    base, *mods = spec.split("+")
    if base != "V":
        raise ValueError(f"unknown v2 config {spec}")
    c = dict(BASE)
    for m in mods:
        if m in ("tf5", "tf15", "tfB"):
            c["tf"] = {"tf5": "5", "tf15": "15", "tfB": "B"}[m]
        elif m == "strict":
            c["strict"] = 1
        elif m in ("L-1.5", "L-2", "L-2.5", "L-3.5", "L-4"):
            c["lvl"] = float(m[1:])
        elif m in ("imm", "div"):
            c["entry"] = m
        elif m in ("reg", "hid", "abs", "any"):
            c["div"] = "hid" if m == "abs" else m
        elif m in ("tick", "tv"):
            c["cvd"] = m
        elif m in ("leg50", "leg25", "int", "ext", "man", "pd"):
            c["stop"] = m
        elif m[:1] == "t" and m[1:] in ("L0", "L05", "L1", "int", "ext", "pd", "cf", "sx", "none"):
            c["tgt"] = m[1:]
        elif m in ("bnone", "b50", "bL0", "bst"):
            c["be"] = m
        elif m == "cf":
            c["cf"] = 1
        elif m == "trA":
            c["tr"] = "A"
        elif m == "trN":
            c["tr"] = "N"
        elif m in ("nbO", "nbI", "nbV"):
            c["nb"] = m[2]
        elif m in ("tsg1", "tsg2"):
            c["tgt"], c["sgk"] = "sg", float(m[3])
        elif m in ("aD", "aS", "aW", "aN"):
            c["anc"] = m[1]
        elif m == "S":
            c.update(tgt="int", be="bnone")
        elif m == "X":
            c.update(tgt="ext", be="bst")
        else:
            raise ValueError(f"unknown v2 modifier {m}")
    return c


def tv_cvd(T, O, C, V, anchor: str = "D") -> List[float]:
    """TradingView Cumulative Volume Delta replica on 1-minute intrabars (ESTIMATE; see module docstring).
    anchor D daily 18:00 NY, S each session open, W weekly, N never (data gaps > 1 h always reset)."""
    out, c, prev, sign, ses = [], 0.0, None, 0, None
    for k in range(len(C)):
        new_day = k and T[k].hour >= 18 and T[k - 1].hour < 18
        reset = k and (T[k] - T[k - 1]).total_seconds() > 3600
        if anchor == "D":
            reset = reset or new_day
        elif anchor == "W":
            reset = reset or (new_day and T[k].weekday() == 6)
        elif anchor == "S":
            sn = session_of(T[k])[0]
            reset = reset or (sn != ses and sn != "OTHER")
            ses = sn
        if reset:
            c = 0.0
        if C[k] != O[k]:
            sign = 1 if C[k] > O[k] else -1
        elif prev is not None and C[k] != prev:
            sign = 1 if C[k] > prev else -1
        c += sign * (V[k] or 0.0)
        prev = C[k]
        out.append(c)
    return out


def run(bars, ex, window, cfg, notes=None):
    from ote_engine.strategy import Broker
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    n, tick, pv = len(C), ex.tick, ex.point_value
    A = atr(H, L, C, 14)
    tfs = (5, 15) if cfg["tf"] == "B" else (int(cfg["tf"]),)
    S, hsw, ext_pools = [], {1: [], -1: []}, []
    for tf in (5, 15):                                   # both timeframes are always tracked for confluence
        X = htf(T, O, H, L, C, tf)
        sh, sl_ = fractals(X["h"], X["l"], 2)
        P = pools(T, H, L, X, sh, sl_)
        for s in setups(T, O, H, L, C, X, tf, P, bool(cfg["strict"])):
            s["trade"] = tf in tfs
            S.append(s)
        if tf == tfs[-1]:
            ext_pools = [q for q in P]
            for m, p, cj in sh:
                if cj < len(X["av"]):
                    hsw[1].append((X["av"][cj], p))
            for m, p, cj in sl_:
                if cj < len(X["av"]):
                    hsw[-1].append((X["av"][cj], p))
    for v in hsw.values():
        v.sort()
    CV = None
    if cfg["entry"] == "div":
        if cfg["cvd"] == "tv":
            CV = tv_cvd(T, O, C, bars.get("v") or [0.0] * n, cfg["anc"])
        else:
            F = cvd_series(T, bars)
            CV = F["cc"] if F else None
    fh, fl = fractals(H, L, 3)
    piv: Dict[int, list] = {}
    for m, p, cj in fl:
        piv.setdefault(cj, []).append((-1, m, p))        # confirmed 1m swing low
    for m, p, cj in fh:
        piv.setdefault(cj, []).append((1, m, p))         # confirmed 1m swing high
    pdt = PDArrays(O, H, L, C, A)
    try:
        from .nbx import noise_ctx, nb_state
    except ImportError:                                  # cloud bundle: amd/nbx.py is merged into amd_study.py
        from .study import noise_ctx, nb_state
    ctx = noise_ctx(bars)                                # noise band / VWAP context (H1-H5), causal
    by_k0: Dict[int, list] = {}
    for s in S:
        by_k0.setdefault(s["k0"], []).append(s)
    br = Broker(ex)
    realized, eq_close, eq_low = 0.0, [], []
    diag = {"setups": 0, "pre_touched": 0, "touched": 0, "orders": 0, "expired": 0, "be": 0, "no_stop": 0, "no_tgt": 0, "cf_hits": 0,
            "no_cvd": int(cfg["entry"] == "div" and CV is None)}
    proj: List[dict] = []                                # every active projection (5m and 15m)
    act: List[dict] = []
    sw1 = {1: [], -1: []}                                # confirmed 1m swings: 1 highs, -1 lows (bar, price)
    plan, pend, meta = None, None, None
    for k in range(n):
        o, h, l, c, a = O[k], H[k], L[k], C[k], A[k]
        was = br.pos
        br.process_bar(k, T[k], o, h, l, c, plan or {"init_stop": None, "tp2": None})
        if br.pos is not None and was is None and pend is not None:
            meta, pend = dict(pend, be_done=False, best=br.pos.entry), None
        if br.closed and br.closed[-1].exit_bar == k and not getattr(br.closed[-1], "_b", False):
            tr = br.closed[-1]; tr._b = True; realized += tr.net
            if meta is None and pend is not None and tr.entry_bar == k:
                meta, pend = dict(pend, be_done=False), None
            tr.meta = meta or {}
            if notes is not None and tr.meta.get("note"):
                notes.append(dict(tr.meta["note"], exit=[str(T[k])[:16], tr.exit, tr.reason], net=round(tr.net, 2), mfe_pts=tr.mfe_points,
                                  be_at=tr.meta.get("be_at")))
            meta = None
        pdt.step(k)
        for sd, m, p in piv.get(k, ()):
            sw1[sd] = (sw1[sd] + [(m, p)])[-12:]
        last = window is not None and (k + 1 >= n or T[k + 1] >= window[1]) and T[k] < window[1]
        mod = T[k].hour * 60 + T[k].minute
        flat = 969 <= mod < 1080                         # bar ending 16:10 .. 18:00 New York: MFFU flat window (S17)
        live = (window is None or window[0] <= T[k] < window[1]) and not last and not flat
        if flat and not last:
            if br.pos is not None:
                br.close_market(k, T[k], c, "FLAT"); tr = br.closed[-1]; tr._b = True; realized += tr.net; tr.meta = meta or {}
                if notes is not None and tr.meta.get("note"):
                    notes.append(dict(tr.meta["note"], exit=[str(T[k])[:16], tr.exit, tr.reason], net=round(tr.net, 2), mfe_pts=tr.mfe_points,
                                      be_at=tr.meta.get("be_at")))
                meta = None
            if br.pending is not None:
                br.cancel_all(); pend = None
        if last:
            if br.pos is not None:
                br.close_market(k, T[k], c, "ROLL"); tr = br.closed[-1]; tr._b = True; realized += tr.net; tr.meta = meta or {}
                meta = None
            br.cancel_all(); pend = None
        ur = ul = 0.0
        if br.pos is not None:
            p = br.pos
            ur = p.side * (c - p.entry) * p.qty * pv
            ul = p.side * ((l if p.side > 0 else h) - p.entry) * p.qty * pv
        eq_close.append(realized + ur); eq_low.append(realized + ul)
        # ---- break-even (applied from the next bar; never loosens)
        if br.pos is not None and meta is not None and not meta["be_done"] and cfg["be"] != "bnone":
            r, e = meta["r"], br.pos.entry
            meta["best"] = max(meta["best"], h) if r > 0 else min(meta["best"], l)
            hit = False
            if cfg["be"] == "b50":
                hit = r * (meta["best"] - e) >= 0.5 * r * (br.bracket["tp"] - e)
            elif cfg["be"] == "bL0":
                hit = r * (meta["best"] - meta["L0"]) >= 0 and r * (meta["L0"] - e) > 0
            elif cfg["be"] == "bst":
                src = sw1[-r]
                hit = bool(src) and src[-1][0] > br.pos.entry_bar and r * (src[-1][1] - e) > 0
            if hit and r * (c - e) > 0:
                if r * (e - br.bracket["stop"]) > 0:
                    br.bracket["stop"] = e
                meta["be_done"], meta["be_at"] = True, str(T[k])[:16]
                diag["be"] += 1
        # ---- dynamic AMD trailing: a later same-direction manipulation leg completes -> stop beyond its extreme
        if cfg["tr"] == "A" and br.pos is not None and meta is not None and a is not None:
            r = meta["r"]
            for s in by_k0.get(k, ()):
                if s["r"] == r and s["ext"] > br.pos.entry_bar:
                    ns = round_to_mintick(s["p2"] - r * 0.1 * a, tick)
                    if r * (ns - br.bracket["stop"]) > 0 and r * (c - ns) > 0:
                        br.bracket["stop"] = ns
                        meta["trails"] = meta.get("trails", 0) + 1
                        diag["trail"] = diag.get("trail", 0) + 1
        # ---- H5: Chuk-style resting stop every 5 minutes at the band edge or VWAP (tighter one), only tightens
        if cfg["tr"] == "N" and br.pos is not None and ctx["ub"][k] is not None and (T[k].minute + 1) % 5 == 0:
            r = br.pos.side
            ns = max(ctx["ub"][k], ctx["vw"][k]) if r > 0 else min(ctx["lb"][k], ctx["vw"][k])
            if r * (c - ns) <= 0:
                ns = ctx["vw"][k]
            ns = round_to_mintick(ns, tick)
            if r * (ns - br.bracket["stop"]) > 0 and r * (c - ns) > 0:
                br.bracket["stop"] = ns
                diag["trail"] = diag.get("trail", 0) + 1
        if br.pending is not None and br.pos is None and pend is not None:
            r = pend["r"]
            if k - pend["k"] > pend["ttl"] or r * ((l if r > 0 else h) - plan["init_stop"]) <= 0 or r * ((h if r > 0 else l) - pend["p1"]) >= 0:
                br.cancel_all(); pend = None; diag["expired"] += 1
        # ---- projections: add new, drop expired / invalidated
        for s in by_k0.get(k, ()):
            s["lv"] = [fib(s["p1"], s["p2"], x) for x in NEG]
            s["leg"] = abs(s["p1"] - s["p2"])
            proj.append(s)
        proj = [s for s in proj if k - s["k0"] <= (390 if s["tf"] == 5 else 1380) and s["r"] * (c - fib(s["p1"], s["p2"], -5.0)) > 0]
        if not live or a is None or (cfg["entry"] == "div" and CV is None):
            continue
        for s in by_k0.get(k, ()):
            if not s["trade"]:
                continue
            diag["setups"] += 1
            r = s["r"]
            px = fib(s["p1"], s["p2"], cfg["lvl"])
            seen = min(L[s["ext"]:k + 1]) if r > 0 else max(H[s["ext"]:k + 1])
            if r * (seen - px) <= 0:
                diag["pre_touched"] += 1
                continue
            cfx = [u for u in proj if u is not s and any(abs(px - q) <= 0.1 * min(s["leg"], u["leg"]) for q in u["lv"])]
            if cfx:
                diag["cf_hits"] += 1
            if cfg["cf"] and not cfx:
                continue
            act.append({"s": s, "px": px, "zt": None, "x": None, "xb": None, "used": False, "cf": bool(cfx)})
        keep = []
        for st in act:
            s, r = st["s"], st["s"]["r"]
            if st["used"] or k - s["k0"] > (390 if s["tf"] == 5 else 1380) or r * (c - (st["px"] - r * s["leg"])) < 0 \
                    or (st["zt"] is None and r * ((h if r > 0 else l) - s["p1"]) >= 0):
                continue
            keep.append(st)
            pe = l if r > 0 else h
            if st["zt"] is None and r * (pe - st["px"]) <= 0:
                st["zt"], st["x"], st["xb"] = k, pe, k
                diag["touched"] += 1
            elif st["zt"] is not None and r * (pe - st["x"]) < 0:
                st["x"], st["xb"] = pe, k
        act = keep
        if br.pos is not None or br.pending is not None:
            continue
        for st in act:
            s, r = st["s"], st["s"]["r"]
            order, divk = None, None
            if cfg["entry"] == "imm" and st["zt"] is None:
                order = (st["px"], 30 + (390 if s["tf"] == 5 else 1380))
            elif cfg["entry"] == "div" and st["zt"] is not None and k - st["zt"] <= 60:
                for sd, m, p in piv.get(k, ()):
                    if sd != -r or m <= st["zt"]:
                        continue
                    rng = range(st["zt"], m)
                    b1 = min(rng, key=lambda i: L[i]) if r > 0 else max(rng, key=lambda i: H[i])
                    dp = r * (p - (L[b1] if r > 0 else H[b1]))   # >= 0: higher / equal low for longs
                    dc = r * (CV[m] - CV[b1])                    # < 0: CVD lower low for longs
                    ok = {"hid": dp >= -cfg["tol"] * s["leg"] and dc < 0, "reg": dp < 0 and dc > 0}
                    ok["any"] = ok["hid"] or ok["reg"]
                    if ok[cfg["div"]]:
                        order, divk = (c, 5), ("hid" if ok["hid"] else "reg")
                        break
            if order is None:
                continue
            nbs, vwa, nbd = nb_state(ctx, k, r, c)
            if (cfg["nb"] == "O" and nbs not in ("with", "against")) or (cfg["nb"] == "I" and nbs != "in") or (cfg["nb"] == "V" and vwa != 1):
                diag["nb_skip"] = diag.get("nb_skip", 0) + 1
                st["used"] = True
                continue
            lim = round_to_mintick(order[0], tick)
            stop = _stop(cfg, s, st, r, lim, a, k, sw1, hsw, pdt)
            if stop is None:
                diag["no_stop"] += 1
                st["used"] = True
                continue
            stop = round_to_mintick(stop, tick)
            risk = r * (lim - stop)
            if risk < 2 * tick:
                st["used"] = True
                continue
            if cfg["tgt"] == "sg":                       # H4: volatility-scaled target, k x sigma move
                tp = lim + r * cfg["sgk"] * ctx["sg"][k] if ctx["sg"][k] and cfg["sgk"] * ctx["sg"][k] >= 2 * tick else None
            else:
                tp = _target(cfg, s, r, lim, risk, k, sw1, ext_pools, pdt, proj)
            if tp is None:
                diag["no_tgt"] += 1
                st["used"] = True
                continue
            tp = round_to_mintick(tp, tick)
            br.place_entry(r, 1.0, lim)
            br.set_exit(tp, stop)
            plan = {"init_stop": stop, "tp2": tp}
            pend = {"r": r, "k": k, "ttl": order[1], "p1": s["p1"], "L0": s["p2"], "tf": s["tf"], "cf": st["cf"], "div": divk,
                    "rr0": round(r * (tp - lim) / risk, 2) if cfg["tgt"] != "none" else None, "risk": risk, "ses": session_of(T[k])[0],
                    "nb": nbs, "vwa": vwa, "nbd": nbd}
            if notes is not None:
                f = lambda i: str(T[i])[:16] if i is not None else None
                pend["note"] = {"dir": "long" if r > 0 else "short", "tf": s["tf"], "swept": s["kinds"], "box": s["box"][:2] if s["box"] else None,
                                "p1": [f(s["org"]), s["p1"]], "p2": [f(s["ext"]), s["p2"]], "usable": f(s["k0"]), "entry_level": cfg["lvl"],
                                "cf": st["cf"], "touch": f(st["zt"]), "div": divk, "order": [f(k), lim], "stop": stop, "target": tp}
            st["used"] = True
            diag["orders"] += 1
            break
    return {"trades": br.closed, "open": br.pos, "eq_close": eq_close, "eq_low": eq_low, "diag": diag, "settings": {}, "execution": {"name": ex.name}}


def _beyond(lst, r, lim, k):
    """Latest confirmed swing (bar/time index <= k) on the loss side of the entry."""
    for t, p in reversed(lst):
        if t <= k and r * (lim - p) > 0:
            return p
    return None


def _stop(cfg, s, st, r, lim, a, k, sw1, hsw, pdt):
    m, buf = cfg["stop"], 0.1 * a
    if m in ("leg50", "leg25"):
        v = st["px"] - r * (0.5 if m == "leg50" else 0.25) * s["leg"]
        if st["x"] is not None:
            v = min(v, st["x"] - buf) if r > 0 else max(v, st["x"] + buf)
        return v - (0 if st["x"] is not None else r * buf)
    if m == "int":
        p = _beyond([(b, q) for b, q in sw1[-r]], r, lim, k)
        if st["x"] is not None and (p is None or r * (st["x"] - p) < 0):
            p = st["x"]
        return None if p is None else p - r * buf
    if m == "ext":
        p = _beyond(hsw[-r], r, lim, k)
        return None if p is None else p - r * buf
    if m == "man":
        if st["x"] is not None:
            return st["x"] - r * buf
        nxt = [x for x in NEG if x < cfg["lvl"]]
        return fib(s["p1"], s["p2"], nxt[0]) - r * buf if nxt else None
    if m == "pd":
        best = None
        for z in reversed(pdt.arr):
            if z["dead"] or z["pol"] != r:
                continue
            far = z["lo"] if r > 0 else z["hi"]
            if r * (lim - far) > 0 and (best is None or r * (far - best) > 0):
                best = far
        return None if best is None else best - r * buf
    return None


def _target(cfg, s, r, lim, risk, k, sw1, ext_pools, pdt, proj):
    t = cfg["tgt"]
    if t == "none":
        return lim + r * 50 * risk                       # effectively no target (50R)
    if t == "sx":
        v = fib(s["p2"], s["p1"], -1.0)                  # one leg beyond the leg origin
        return v if r * (v - lim) >= risk else None
    if t in ("L0", "L05", "L1"):
        v = fib(s["p1"], s["p2"], {"L0": 0.0, "L05": 0.5, "L1": 1.0}[t])
        return v if r * (v - lim) > 0 else None
    if t == "int":
        c, mn = [p for b, p in sw1[r]], 1.0
    elif t == "ext":
        c, mn = [q["p"] for q in ext_pools if q["side"] == r and q["k0"] <= k and (q["kt"] is None or q["kt"] > k)], 2.0
    elif t == "pd":
        c, mn = [(z["lo"] if r > 0 else z["hi"]) for z in pdt.arr if not z["dead"] and z["pol"] == -r], 1.0
    else:                                               # cf: enabled levels of other active projections
        c, mn = [q for u in proj if u is not s for q in u["lv"]], 1.0
    c = [v for v in c if r * (v - lim) >= mn * risk]
    return (min(c) if r > 0 else max(c)) if c else None


class V2Job:
    """mode=amd job 'V+<modifiers>[@B|S|X]' (v2), or 'EXV:V+<modifiers>' (8 annotated trades, evenly spaced in time)."""

    def __init__(self, item: str):
        from ote_engine.replay import PeriodAccumulator
        from .model import execution
        self.examples = item.startswith("EXV:")
        body = item[4:] if self.examples else item
        spec, _, sc = body.partition("@")
        self.cfg, self.sc = parse(spec), sc or "B"
        self.name = item if "@" in item else f"{item}@{self.sc}"
        self.ex, self.acc, self.notes = execution(self.sc), PeriodAccumulator(), ([] if self.examples else None)

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_engine.replay import window
        w = window(seg, lo, hi)
        if w is not None:
            self.acc.add(run(bars, self.ex, w, self.cfg, self.notes), bars["t"], w[0], w[1], seg["symbol"])

    def result(self, hold_start):
        from .model import summary, _diag, ACCOUNT
        from .study import pick
        res, times = self.acc.result()
        tr = res["trades"]
        if self.examples:
            return {"examples": pick(self.notes, 8), "n_trades": len(self.notes)}
        out = summary(res, times)
        for x in tr:
            rk = abs(x.entry - x.init_stop) or 0.25
            x.mfe_r, x.post_r, x.hold = x.mfe_points / rk, 0.0, x.exit_bar - x.entry_bar
        grp: Dict[str, list] = {}
        for x in tr:
            m = getattr(x, "meta", {}) or {}
            d = m.get("nbd")
            db = "na" if d is None else ("<-1" if d < -1 else "<0" if d < 0 else "<0.5" if d < 0.5 else "<1" if d < 1 else "1+")
            for g in (f"tf{m.get('tf')}", f"cf{int(bool(m.get('cf')))}", f"div_{m.get('div')}", f"ses_{m.get('ses')}", f"ex_{x.reason}",
                      f"dir_{'L' if x.side > 0 else 'S'}", f"nb_{m.get('nb')}", f"vw{m.get('vwa')}", f"nbd{db}"):
                e = grp.setdefault(g, [0, 0.0, 0, 0]); e[0] += 1; e[1] = round(e[1] + x.net, 2); e[2] += int(x.net > 0)
                e[3] += int(x.mfe_r >= 3)                # H3: extended-type outcome (MFE >= 3R)
        wins = [x.net for x in tr if x.net > 0]
        loss = [x.net for x in tr if x.net <= 0]
        rr0 = [(getattr(x, "meta", {}) or {}).get("rr0") for x in tr]
        rr0 = [v for v in rr0 if v is not None]
        top = sorted(tr, key=lambda x: -x.net)[:5]
        out.update(aw=round(sum(wins) / len(wins), 2) if wins else None, al=round(sum(loss) / len(loss), 2) if loss else None,
                   rr_real=round(sum(x.r_multiple for x in tr) / len(tr), 3) if tr else None, diag=res["diag"], by=grp,
                   wk_pct=round(out["wk_avg"] / ACCOUNT * 100, 3) if out.get("wk_avg") is not None else None,
                   stop_pts=round(sum(abs(x.entry - x.init_stop) for x in tr) / len(tr), 2) if tr else None,
                   rr_plan=round(sum(rr0) / len(rr0), 2) if rr0 else None,
                   top=[[str(x.entry_time)[:16].replace(" ", "T"), "L" if x.side > 0 else "S", round(x.net, 2), round(x.r_multiple, 1), x.reason] for x in top],
                   ev=eval_sim(tr, times),
                   dg={k: v for k, v in _diag(sorted(tr, key=lambda x: str(x.exit_time)), self.ex.tick).items() if k in DG_KEEP})
        for k in ("exits", "span"):
            out.pop(k, None)
        return out


def eval_sim(tr, times, horizon_days: int = 60, scale: float = 1.0):
    """SIMULATED MFFU 25k evaluations started every Monday of the span, 1 MNQ contract, trades replayed in order.
    builder  Builder 25k (mffu/rules.py, S1/S26): target $1,500, max loss $1,000 trailing the end-of-day closed balance,
             locked at start + $100, soft daily loss $600 (rest of the day skipped), no consistency rule. Breach tested
             two ways because MFFU does not say whether an intraday open-equity dip breaches (X4): 'strict' = any trade's
             worst open equity (MAE) below the floor, 'eod' = closed balance at day end below the floor.
    rapid    Rapid 25k (S20): target $1,500, max loss $1,000 trailing intraday equity (trade MFE raises the peak), lock +$100,
             50% consistency (best day <= 50% of profit), intraday-equity breach.
    Result per plan: pass / breach / open (neither within the horizon) percentages and median calendar days to pass.
    scale: replay every trade at that many contracts (commission and slippage scale with contracts; fills unchanged)."""
    import pandas as pd
    if not tr:
        return None
    pv = 2.0
    rows = []
    for x in sorted(tr, key=lambda x: str(x.exit_time)):
        et = pd.Timestamp(x.exit_time).tz_localize(None)
        day = (et + pd.Timedelta(hours=6)).normalize()            # trading day starts 18:00 NY
        rows.append((pd.Timestamp(x.entry_time).tz_localize(None), day, scale * x.net, -scale * abs(x.mae_points) * pv * x.qty,
                     scale * (abs(x.mfe_points) * pv * x.qty - (x.commission or 0.0))))
    t0, t1 = pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None)
    starts = pd.date_range(t0.normalize() + pd.Timedelta(days=(7 - t0.weekday()) % 7), t1 - pd.Timedelta(days=horizon_days), freq="7D")
    out = {}
    for plan in ("builder_strict", "builder_eod", "rapid"):
        res = {"pass": 0, "breach": 0, "open": 0}
        days = []
        i0 = 0
        for st in starts:
            while i0 < len(rows) and rows[i0][0] < st:
                i0 += 1
            end = st + pd.Timedelta(days=horizon_days)
            bal, hi, floor, peak = 0.0, 0.0, -1000.0, 0.0
            daily: Dict[Any, float] = {}
            cur, dll_hit, status = None, False, "open"

            def day_end():
                nonlocal hi, floor
                if plan == "builder_eod" and bal < floor:
                    return "breach"
                if plan != "rapid":
                    hi = max(hi, bal); floor = max(floor, min(hi - 1000.0, 100.0))
                if bal >= 1500 and (plan != "rapid" or max(daily.values()) <= 0.5 * bal):
                    return "pass"
                return "open"
            for i in range(i0, len(rows) + 1):
                et, day, net, mae, mfe = rows[i] if i < len(rows) else (end, None, 0.0, 0.0, 0.0)
                if et >= end or day != cur:
                    if cur is not None:
                        status = day_end()
                        if status != "open":
                            break
                    if et >= end:
                        break
                    cur, dll_hit = day, False
                if dll_hit and plan != "rapid":
                    continue
                if plan == "rapid":
                    peak = max(peak, bal + mfe); floor = max(floor, min(peak - 1000.0, 100.0))
                if plan != "builder_eod" and bal + mae < floor:
                    status = "breach"; break
                bal += net
                daily[day] = daily.get(day, 0.0) + net
                if plan == "rapid" and bal < floor:
                    status = "breach"; break
                if plan != "rapid" and daily[day] <= -600:
                    dll_hit = True
            res[status] += 1
            if status == "pass":
                days.append((cur - st).days)
        n = max(1, len(starts))
        out[plan] = {k: round(100 * v / n, 1) for k, v in res.items()}
        out[plan]["days_med"] = float(pd.Series(days).median()) if days else None
    out["starts"] = len(starts)
    return out


def job(item: str):
    """Job factory: 'X:...' external public strategies (amd/ext.py; split into amd_core / amd_study in the cloud bundle), else v2."""
    if item.startswith("N:"):
        try:
            from .nbx import NJob
        except ImportError:                          # cloud bundle: amd/nbx.py is merged into amd_study.py
            from .study import NJob
        return NJob(item)
    if item.startswith("X:"):
        try:
            from .ext2 import XJob2
        except ImportError:                          # cloud bundle: amd/ext2.py rides in another merged file
            from .v2 import XJob2
        return XJob2(item)
    if "V2Job" not in globals():                         # cloud bundle built with ARCHIVE_AMD_V1 (AMD v2 archived too)
        raise ValueError(f"{item}: AMD v2 jobs are archived; rebuild with ARCHIVE_AMD_V1 = False")
    return V2Job(item)
