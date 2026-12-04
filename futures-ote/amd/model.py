"""ALPHA TERMINAL AMD + STDV + CVD + PD-array strategy: entry models, structural stops / targets, break-even, recursive
AMD trailing, sessions, discipline rules and QuantConnect jobs. Independent of OTE (see amd/core.py and AMD.md).

Sequence (bullish; bearish mirrors): HTF accumulation -> liquidity-sweeping manipulation leg (5m or 15m, wick to wick)
-> STDV projection of that leg -> price extends into a zone (E -1..-1.5, P -2..-2.5, I -3.5, D -4..-4.75) -> 1-minute
entry by model A (immediate limit at the zone), B (reaction: confirmations observed, limit at the confirming close),
C (a NEW 1-minute PD array forms after the touch, limit at its boundary) or D (adaptive rule fixed in advance) ->
structural stop and target fixed BEFORE the order -> optional break-even at 50% of the way to target and trailing.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List

from ote_engine.indicators import atr, round_to_mintick
from .core import (ZONES, NEXT_STOP, fib, htf, fractals, pools, setups, PDArrays, cvd_series, divergence,
                   hidden_divergence, session_of)

BASE = dict(tf=5, zone="P", entry="C", conf=(), cvd=None, pd="FIOR", stop="ext", tgt="S0", rr=0.0, be=0, tr=None,
            ses=None, cb=0, strict=1, x15=0, buf=0.1, win=30, risk=None, dm=None, be_S=0, tr_S=None, be_X=1, tr_X="RX",
            x_rr=3.0, x_leg=1.5, s_rr=1.5)
ACCOUNT = 25_000.0     # reference account (user, 2026-12-01). Sizing `rk*` risks a fixed % of it per trade (no compounding)
MAX_CONTRACTS = 30     # cap for risk-based sizing (whole MNQ contracts only)
CONFIGS = {   # pre-registered 2026-11-30 before any AMD result (AMD.md section 6)
    "C01": dict(entry="B", conf=("rj",)),                       # AMD + STDV (reaction = rejection close)
    "C02": dict(entry="B", conf=("rj",), cvd="swg"),            # AMD + STDV + CVD
    "C03": dict(entry="C"),                                     # AMD + STDV + PD arrays (additional-array entry)
    "C04": dict(entry="C", cvd="swg"),                          # AMD + STDV + CVD + PD arrays
    "C05": dict(entry="C", cvd="swg", be=1),                    # complete + break-even
    "C06": dict(entry="C", cvd="swg", tr="R"),                  # complete + recursive AMD trailing
    "C07": dict(entry="A"),                                     # immediate entry
    "C08": dict(entry="B", conf=("rj", "mss")),                 # reaction: rejection + early distribution (1m MSS)
    "C10": dict(entry="C", tf=15),                              # 15-minute anchoring
    "C11": dict(entry="C", x15=1),                              # 5-minute setups inside a 15-minute zone
    "C0D": dict(entry="D"),                                     # adaptive: immediate if external liquidity sits in the zone
}
SPLIT = "2023-01-01"   # chronological split of the development period: train before, validation from


def _wstats(nets, wk):
    gw, gl = sum(v for v in nets if v > 0), -sum(v for v in nets if v <= 0)
    sd = float(wk.std(ddof=1)) if len(wk) > 1 else 0.0
    return {"n": len(nets), "net": round(sum(nets), 2), "pf": round(gw / gl, 2) if gl > 0 else None,
            "wk_avg": round(float(wk.mean()), 2) if len(wk) else None, "wk_med": round(float(wk.median()), 2) if len(wk) else None,
            "weeks": len(wk), "wk_pos": int((wk > 0).sum()), "wk_t": round(float(wk.mean()) / sd * math.sqrt(len(wk)), 2) if sd > 0 else None}


def summary(res, times):
    """Weekly statistics over EVERY Monday-Sunday New York week of the span (no-trade weeks count as 0), drawdowns,
    years, long / short, exit reasons, and the chronological train / validation split."""
    import pandas as pd
    tr = res["trades"]
    i0, i1 = pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None)
    wk = pd.Series(0.0, index=pd.period_range(i0.to_period("W-SUN"), i1.to_period("W-SUN"), freq="W-SUN"))
    yr: Dict[str, float] = {}
    ex: Dict[str, list] = {}
    peak = cum = dd = 0.0
    for x in tr:
        et = pd.Timestamp(x.exit_time).tz_localize(None)
        wk[et.to_period("W-SUN")] += x.net
        yr[str(et.year)] = round(yr.get(str(et.year), 0.0) + x.net, 2)
        e = ex.setdefault(x.reason, [0, 0.0]); e[0] += 1; e[1] = round(e[1] + x.net, 2)
        cum += x.net; peak = max(peak, cum); dd = max(dd, peak - cum)
    nets = [x.net for x in tr]
    out = _wstats(nets, wk)
    c = pd.Timestamp(SPLIT)
    split = {}
    for name, sel in (("train", lambda t: t < c), ("val", lambda t: t >= c)):
        z = [x for x in tr if sel(pd.Timestamp(x.exit_time).tz_localize(None))]
        split[name] = dict(_wstats([x.net for x in z], wk[[sel(p.start_time) for p in wk.index]]), gross=round(sum(x.gross for x in z), 2))
    out.update(gross=round(sum(x.gross for x in tr), 2), comm=round(sum(x.commission for x in tr), 2),
               win=round(100 * sum(1 for v in nets if v > 0) / len(nets), 2) if nets else None, avg=round(sum(nets) / len(nets), 2) if nets else None,
               ddi=round(res.get("max_drawdown_intraday") or 0.0, 2), ddr=round(dd, 2), tpw=round(len(tr) / max(1, len(wk)), 2), years=yr,
               long=round(sum(x.net for x in tr if x.side > 0), 2), short=round(sum(x.net for x in tr if x.side < 0), 2), exits=ex, split=split,
               span=[str(times[0])[:16], str(times[-1])[:16]])
    return out


def parse(spec: str) -> Dict[str, Any]:
    """'C03' or 'C03+be+tf15+zD+tI+rr2+trSI+ow+cb+liq+cvses+bB+rj+mss+disp+stpd+pdF+buf05' (stop buffer in 1m ATR)."""
    base, *mods = spec.split("+")
    if base not in CONFIGS:
        raise ValueError(f"unknown AMD config {base}")
    c = dict(BASE, **CONFIGS[base])
    for m in mods:
        if m in ("be", "bec"):
            c["be"] = 2 if m == "bec" else 1
        elif m in ("tf15", "tf5"):
            c["tf"] = int(m[2:])
        elif m == "x15":
            c["x15"] = 1
        elif m[0] == "z" and m[1:] in ZONES:
            c["zone"] = m[1:]
        elif m in ("tS0", "tS05", "tS1", "tI", "tE", "tP"):
            c["tgt"] = m[1:]
        elif m in ("rr15", "rr2", "rr3"):
            c["rr"] = {"rr15": 1.5, "rr2": 2.0, "rr3": 3.0}[m]
        elif m in ("trR", "trRX", "trSI", "trSE", "trSP"):
            c["tr"] = m[2:]
        elif m in ("ow", "ss"):
            c["ses"] = m
        elif m == "cb":
            c["cb"] = 1
        elif m == "liq":
            c["strict"] = 0
        elif m[:2] == "cv" and m[2:] in ("ses", "swg", "rol", "nrm", "tk"):
            c["cvd"] = m[2:]
        elif m in ("bA", "bB", "bC", "bD"):
            c["entry"] = m[1]
        elif m in ("rj", "mss", "disp"):
            c["conf"] = tuple(sorted(set(c["conf"]) | {m}))
        elif m in ("dmS", "dmX", "dmSX"):           # dual model: scalp only, extended only, or one shared account (X first)
            c["dm"] = m[2:]
        elif m in ("beS", "noBeX"):
            c["be_S" if m == "beS" else "be_X"] = 1 if m == "beS" else 0
        elif m in ("trXR", "trXSE", "trXno", "trSSI"):
            if m == "trSSI":
                c["tr_S"] = "SI"
            else:
                c["tr_X"] = {"trXR": "R", "trXSE": "SE", "trXno": None}[m]
        elif m in ("xrr2", "xrr4", "srr1", "srr2"):
            c[{"xrr2": "x_rr", "xrr4": "x_rr", "srr1": "s_rr", "srr2": "s_rr"}[m]] = {"xrr2": 2.0, "xrr4": 4.0, "srr1": 1.0, "srr2": 2.0}[m]
        elif m in ("rk05", "rk1", "rk2"):
            c["risk"] = {"rk05": 0.005, "rk1": 0.01, "rk2": 0.02}[m]
        elif m in ("buf03", "buf05", "buf1"):
            c["buf"] = {"buf03": 0.3, "buf05": 0.5, "buf1": 1.0}[m]
        elif m in ("stpd", "stint"):
            c["stop"] = m[2:]
        elif m[:2] == "pd" and m[2:] and set(m[2:]) <= set("FIOR"):
            c["pd"] = m[2:]
        else:
            raise ValueError(f"unknown AMD modifier {m}")
    return c


def run(bars, ex, window, cfg, notes=None):
    """One roll segment. Returns the replay result dict (trades carry .meta) plus diagnostics."""
    from ote_engine.strategy import Broker
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    n, tick, pv, r_ = len(C), ex.tick, ex.point_value, round_to_mintick
    A1 = atr(H, L, C, 14)
    X = htf(T, O, H, L, C, cfg["tf"])
    swh, swl = fractals(X["h"], X["l"], 2)
    PL = pools(T, H, L, X, swh, swl)
    S = setups(T, O, H, L, C, X, cfg["tf"], PL, bool(cfg["strict"]))
    S15 = []
    if cfg["x15"]:
        X15 = htf(T, O, H, L, C, 15)
        h15, l15 = fractals(X15["h"], X15["l"], 2)
        S15 = setups(T, O, H, L, C, X15, 15, pools(T, H, L, X15, h15, l15), True)
    xsw = {1: sorted((X["av"][cj], p) for m, p, cj in swh if cj < len(X["av"])),
           -1: sorted((X["av"][cj], p) for m, p, cj in swl if cj < len(X["av"]))}
    F = cvd_series(T, bars)
    need_f = bool(cfg["cvd"])
    pdt = PDArrays(O, H, L, C, A1)
    fh, fl = fractals(H, L, 3)
    piv1 = {}
    for m, p, cj in fh:
        piv1.setdefault(cj, []).append((1, m, p))
    for m, p, cj in fl:
        piv1.setdefault(cj, []).append((-1, m, p))
    ext_pools = [q for q in PL if q["kind"] != "box"]
    by_k0: Dict[int, list] = {}
    for s in S:
        by_k0.setdefault(s["k0"], []).append(s)
    br = Broker(ex)
    realized, eq_close, eq_low = 0.0, [], []
    diag = {"setups": 0, "skipped_pre_touched": 0, "touched": 0, "orders": 0, "expired_orders": 0, "no_target": 0, "rr_filtered": 0,
            "be_moves": 0, "trail_moves": 0, "cb_blocks": 0, "no_tick": int(need_f and F is None)}
    act: List[dict] = []
    hi1: List[tuple] = []                      # confirmed 1m swing highs (bar, price)
    lo1: List[tuple] = []
    plan, pend, pos_meta = None, None, None
    ses_loss: Dict[str, int] = {}
    life = 390 if cfg["tf"] == 5 else 1380
    zn, zf = ZONES[cfg["zone"]]
    xi = {1: 0, -1: 0}
    for k in range(n):
        o, h, l, c, a = O[k], H[k], L[k], C[k], A1[k]
        was_pos = br.pos
        br.process_bar(k, T[k], o, h, l, c, plan or {"init_stop": None, "tp2": None})
        if br.pos is not None and was_pos is None and pend is not None:
            pos_meta, pend = dict(pend, k_fill=k, best=br.pos.entry, be_done=False, ms=[]), None
            pos_meta["session"], pos_meta["open_win"] = session_of(T[k])
        if br.closed and br.closed[-1].exit_bar == k and not getattr(br.closed[-1], "_b", False):
            tr = br.closed[-1]; tr._b = True; realized += tr.net
            if pos_meta is None and pend is not None and tr.entry_bar == k:     # filled and closed inside one bar
                pos_meta, pend = dict(pend, k_fill=k, best=tr.entry, be_done=False, ms=[]), None
                pos_meta["session"], pos_meta["open_win"] = session_of(T[k])
            tr.meta = pos_meta or {}
            if notes is not None and tr.meta.get("note"):
                notes.append(dict(tr.meta["note"], fill=[str(tr.entry_time)[:16], tr.entry, str(tr.exit_time)[:16], tr.exit, tr.reason,
                                                         round(tr.net, 2), str(T[tr.meta["k_be"]])[:16] if tr.meta.get("k_be") else None]))
            sk = tr.meta.get("sk")
            if sk and tr.r_multiple <= -0.9:
                ses_loss[sk] = ses_loss.get(sk, 0) + 1
            pos_meta = None
        pdt.step(k)
        for sd, m, p in piv1.get(k, ()):
            (hi1 if sd > 0 else lo1).append((m, p))
            del (hi1 if sd > 0 else lo1)[:-20]
        last = window is not None and (k + 1 >= n or T[k + 1] >= window[1]) and T[k] < window[1]
        live = (window is None or window[0] <= T[k] < window[1]) and not last
        if last:
            if br.pos is not None:
                br.close_market(k, T[k], c, "ROLL"); tr = br.closed[-1]; tr._b = True; realized += tr.net
                tr.meta = pos_meta or {}
                pos_meta = None
            br.cancel_all(); pend = None
        ur = ul = 0.0
        if br.pos is not None:
            p = br.pos
            ur = p.side * (c - p.entry) * p.qty * pv
            ul = p.side * ((l if p.side > 0 else h) - p.entry) * p.qty * pv
        eq_close.append(realized + ur); eq_low.append(realized + ul)
        # ---------------------------------------------------------------- open-position management (from the next bar)
        if br.pos is not None and pos_meta is not None and a is not None:
            p, rr_ = br.pos, pos_meta["r"]
            pos_meta["best"] = max(pos_meta["best"], h) if rr_ > 0 else min(pos_meta["best"], l)
            st0 = br.bracket["stop"]
            cand = []
            cl = pos_meta.get("cls", "-")
            be_on = cfg["be"] if cl == "-" else cfg["be_" + cl]
            if be_on and not pos_meta["be_done"] and rr_ * (pos_meta["best"] - p.entry) >= 0.5 * rr_ * (br.bracket["tp"] - p.entry):
                adj = 0.0 if be_on == 1 else math.ceil((2 * ex.commission_per_side / pv) / tick + ex.stop_slip_ticks) * tick
                cand.append(p.entry + rr_ * adj)
                pos_meta["be_done"], pos_meta["k_be"] = True, k
                diag["be_moves"] += 1
            t_ = cfg["tr"] if cl == "-" else cfg["tr_" + cl]
            if t_ == "SI":
                src = lo1 if rr_ > 0 else hi1
                if src and src[-1][0] > p.entry_bar:
                    cand.append(src[-1][1] - rr_ * cfg["buf"] * a)
            elif t_ == "SE":
                lst = xsw[-rr_]
                while xi[-rr_] < len(lst) and lst[xi[-rr_]][0] <= k:
                    if lst[xi[-rr_]][0] > p.entry_bar:
                        cand.append(lst[xi[-rr_]][1] - rr_ * cfg["buf"] * a)
                    xi[-rr_] += 1
            elif t_ == "SP":
                z = pdt.newest(rr_, cfg["pd"], k)
                if z is not None:
                    cand.append((z["lo"] if rr_ > 0 else z["hi"]) - rr_ * cfg["buf"] * a)
            elif t_ in ("R", "RX"):
                for s in by_k0.get(k, ()):
                    if s["r"] == rr_ and s["ext"] > p.entry_bar:
                        cand.append(s["p2"] - rr_ * cfg["buf"] * a)        # new manipulation extreme = structural stop
                        lv = [fib(s["p2"], s["p1"], x) for x in (0.0, -1.0, -1.5, -2.0, -2.5, -3.5, -4.0, -4.5)]
                        pos_meta["ms"] = lv                                  # profit milestones of the new cycle
                        if t_ == "RX" and rr_ * (lv[4] - br.bracket["tp"]) > 0:
                            br.bracket["tp"] = r_(lv[4], tick)
                ms = pos_meta["ms"]
                for i in range(1, len(ms)):
                    if rr_ * (pos_meta["best"] - ms[i]) >= 0:
                        cand.append(ms[i - 1])                               # trail to the previously crossed level
            for v in cand:
                v = r_(v, tick)
                if rr_ * (v - br.bracket["stop"]) > 0 and rr_ * (c - v) > 0:   # tighten only, never past price
                    br.bracket["stop"] = v
            if br.bracket["stop"] != st0 and t_:
                diag["trail_moves"] += 1
        # ---------------------------------------------------------------- pending-order expiry
        if br.pending is not None and br.pos is None and pend is not None:
            s = pend["setup"]
            if k - pend["k_ord"] > pend["ttl"] or pend["r"] * ((l if pend["r"] > 0 else h) - plan["init_stop"]) <= 0 \
                    or pend["r"] * (c - fib(s["p1"], s["p2"], 1.0)) >= 0:
                br.cancel_all(); pend = None; diag["expired_orders"] += 1
        if not live or a is None or (need_f and F is None):
            act = [x for x in act if k - x["s"]["k0"] <= life]
            continue
        # ---------------------------------------------------------------- new setups
        for s in by_k0.get(k, ()):
            diag["setups"] += 1
            near = fib(s["p1"], s["p2"], zn)
            seen = min(L[s["ext"]:k + 1]) if s["r"] > 0 else max(H[s["ext"]:k + 1])
            if s["r"] * (seen - near) <= 0:
                diag["skipped_pre_touched"] += 1
                continue
            st = {"s": s, "near": near, "far": fib(s["p1"], s["p2"], zf), "zt": None, "x": None, "xb": None, "used": False}
            st["mode"] = cfg["entry"]
            if cfg["entry"] == "D":
                lo_, hi_ = sorted((fib(s["p1"], s["p2"], zn + 0.25), fib(s["p1"], s["p2"], zf - 0.25)))
                st["mode"] = "A" if any(q["side"] == -s["r"] and q["k0"] <= k and (q["kt"] is None or q["kt"] > k) and lo_ <= q["p"] <= hi_
                                        for q in ext_pools) else "C"
            act.append(st)
        keep = []
        for st in act:
            s = st["s"]
            r = s["r"]
            if st["used"] or k - s["k0"] > life or r * (c - fib(s["p1"], s["p2"], NEXT_STOP[cfg["zone"]] - 0.25)) < 0 \
                    or (st["zt"] is None and r * (h if r > 0 else l) >= r * s["p1"]):
                continue
            keep.append(st)
            if st["zt"] is None and r * ((l if r > 0 else h) - st["near"]) <= 0:
                ok15 = True
                if cfg["x15"]:
                    px = l if r > 0 else h
                    ok15 = any(u["r"] == r and u["k0"] <= k and k - u["k0"] <= 1380 and
                               min(fib(u["p1"], u["p2"], -1.0), fib(u["p1"], u["p2"], -4.75)) <= px <= max(fib(u["p1"], u["p2"], -1.0), fib(u["p1"], u["p2"], -4.75))
                               for u in S15)
                if not ok15:
                    st["used"] = True
                    continue
                st["zt"], st["x"], st["xb"] = k, (l if r > 0 else h), k
                diag["touched"] += 1
            elif st["zt"] is not None and r * ((l if r > 0 else h) - st["x"]) < 0:
                st["x"], st["xb"] = (l if r > 0 else h), k
        act = keep
        if br.pos is not None or br.pending is not None:
            continue
        sname, openw = session_of(T[k])
        if (cfg["ses"] == "ow" and not openw) or (cfg["ses"] == "ss" and sname == "OTHER"):
            continue
        sk = f"{T[k].date()}:{sname}"
        if cfg["cb"] and ses_loss.get(sk, 0) >= 2:
            diag["cb_blocks"] += 1
            continue
        for st in act:
            s, r = st["s"], st["s"]["r"]
            mode, order = st["mode"], None
            if mode == "A" and st["zt"] is None:
                lim, stop = st["near"], fib(s["p1"], s["p2"], NEXT_STOP[cfg["zone"]]) - r * cfg["buf"] * a
                order = (lim, stop, "A", None, 30 + life)
            elif mode in ("B", "C") and st["zt"] is not None and k > st["zt"] - (1 if mode == "B" else 0):
                if k - st["zt"] > cfg["win"]:
                    st["used"] = True
                    continue
                if need_f and not divergence(F, r, st["xb"], s["ext"], cfg["cvd"]):
                    continue
                okc = True
                for cf in cfg["conf"]:
                    if cf == "rj":
                        okc &= r * (c - st["near"]) > 0
                    elif cf == "disp":
                        okc &= r * (c - o) >= 1.2 * a
                    elif cf == "mss":
                        src = hi1 if r > 0 else lo1
                        prior = [x for x in src if x[0] < st["xb"]]
                        okc &= bool(prior) and r * (c - prior[-1][1]) > 0
                if not okc:
                    continue
                stop = st["x"] - r * cfg["buf"] * a
                if mode == "B":
                    order = (c, stop, "B", None, 5)
                else:
                    z = pdt.newest(r, cfg["pd"], st["zt"])
                    if z is None:
                        continue
                    lim = z["hi"] if r > 0 else z["lo"]
                    if r * (c - lim) < 0:
                        continue
                    if cfg["stop"] == "pd":
                        stop = (z["lo"] if r > 0 else z["hi"]) - r * cfg["buf"] * a
                    order = (lim, stop, "C", z, 30)
            if order is None:
                continue
            lim, stop, mname, z, ttl = order
            lim, stop = r_(lim, tick), r_(stop, tick)
            risk = r * (lim - stop)
            if risk < 2 * tick:
                st["used"] = True
                continue
            cls = None
            if cfg["dm"]:
                tx = _target(dict(cfg, tgt="E"), s, r, lim, 3 * risk if cfg["x_rr"] >= 3 else cfg["x_rr"] * risk, k, hi1, lo1, ext_pools, pdt)
                ts = _target(dict(cfg, tgt="I"), s, r, lim, cfg["s_rr"] * risk, k, hi1, lo1, ext_pools, pdt) or \
                    _target(dict(cfg, tgt="P"), s, r, lim, cfg["s_rr"] * risk, k, hi1, lo1, ext_pools, pdt)
                x_ok = tx is not None and r * (tx - lim) >= cfg["x_rr"] * risk and abs(s["p1"] - s["p2"]) >= cfg["x_leg"] * s["a_htf"]
                if x_ok and cfg["dm"] in ("X", "SX"):
                    cls, tp = "X", tx
                elif ts is not None and cfg["dm"] in ("S", "SX"):
                    cls, tp = "S", ts
                else:
                    tp = None
            else:
                tp = _target(cfg, s, r, lim, risk, k, hi1, lo1, ext_pools, pdt)
            if tp is None:
                diag["no_target"] += 1
                st["used"] = True
                continue
            tp = r_(tp, tick)
            if r * (tp - lim) / risk < max(cfg["rr"], 0.5):
                diag["rr_filtered"] += 1
                st["used"] = True
                continue
            qty = 1.0
            if cfg["risk"]:
                qty = float(min(MAX_CONTRACTS, math.floor(cfg["risk"] * ACCOUNT / (risk * pv) + 1e-9)))
                if qty < 1:
                    diag["too_wide"] = diag.get("too_wide", 0) + 1
                    st["used"] = True
                    continue
            br.place_entry(r, qty, lim)
            br.set_exit(tp, stop)
            plan = {"init_stop": stop, "tp2": tp}
            divs = {m: divergence(F, r, st["xb"] if st["xb"] is not None else k, s["ext"], m) for m in ("ses", "swg", "rol", "nrm", "tk")} if F else {}
            pend = {"setup": s, "r": r, "k_ord": k, "ttl": ttl, "model": mname, "cls": cls or "-", "leg_atr": round(abs(s["p1"] - s["p2"]) / s["a_htf"], 2), "pdk": z["kind"] if z else "-", "zone": cfg["zone"],
                    "kinds": s["kinds"], "tf": s["tf"], "sk": sk, "rr0": round(r * (tp - lim) / risk, 2), "divs": divs,
                    "hid": hidden_divergence(F, r, st["xb"], s["ext"]) if (F and st["xb"] is not None) else False}
            if notes is not None:
                pend["note"] = _note(T, s, st, z, k, lim, stop, tp, mname, F, divs)
            st["used"] = True
            diag["orders"] += 1
            break
    for x in br.closed:                       # DIAGNOSTIC labels only (after the fact, never used for decisions)
        rk = abs(x.entry - x.init_stop) or tick
        fav = 0.0
        for j in range(x.exit_bar + 1, min(n, x.exit_bar + 121)):
            fav = max(fav, (H[j] - x.exit) if x.side > 0 else (x.exit - L[j]))
        x.post_r, x.mfe_r, x.hold = fav / rk, x.mfe_points / rk, x.exit_bar - x.entry_bar
    return {"trades": br.closed, "open": br.pos, "eq_close": eq_close, "eq_low": eq_low, "diag": diag, "settings": {}, "execution": {"name": ex.name}}


def _diag(tr, tick):
    """Entry-quality vs exit-management diagnostics: MFE in R, losers that first reached 1R / 2R, target exits that ran
    on afterwards, break-even exits, hold times, streaks, largest trades, quarterly net."""
    if not tr:
        return {}
    import pandas as pd
    edges = (0.5, 1, 2, 3, 5)
    mfe = [0] * 6
    for x in tr:
        mfe[sum(1 for e in edges if x.mfe_r >= e)] += 1
    los = [x for x in tr if x.net <= 0]
    tps = [x for x in tr if x.reason == "TP"]
    be = [x for x in tr if x.reason == "STOP" and abs(x.exit - x.entry) <= 2 * tick]
    streak = cur = 0
    for x in tr:
        cur = cur + 1 if x.net <= 0 else 0
        streak = max(streak, cur)
    q: Dict[str, float] = {}
    for x in tr:
        kq = str(pd.Timestamp(x.exit_time).tz_localize(None).to_period("Q"))
        q[kq] = round(q.get(kq, 0.0) + x.net, 2)
    win = [x for x in tr if x.net > 0]
    cls: Dict[str, list] = {}
    for x in tr:
        c = (getattr(x, "meta", {}) or {}).get("cls", "-")
        e = cls.setdefault(c, [0, 0.0, 0]); e[0] += 1; e[1] = round(e[1] + x.net, 2); e[2] += int(x.net > 0)
    big = {str(b): sum(1 for x in tr if x.net >= b) for b in (250, 500, 1000, 2000, 3000)}
    return {"mfe_R_hist(<.5,<1,<2,<3,<5,5+)": mfe, "losers_reached_1R": sum(1 for x in los if x.mfe_r >= 1), "losers_reached_2R": sum(1 for x in los if x.mfe_r >= 2),
            "n_losers": len(los), "tp_exits": len(tps), "tp_then_ran_1R": sum(1 for x in tps if x.post_r >= 1), "tp_then_ran_3R": sum(1 for x in tps if x.post_r >= 3),
            "be_exits": len(be), "be_then_ran_1R": sum(1 for x in be if x.post_r >= 1), "hold_win": round(sum(x.hold for x in win) / len(win), 1) if win else None,
            "hold_loss": round(sum(x.hold for x in los) / len(los), 1) if los else None, "max_win": round(max(x.net for x in tr), 2),
            "max_loss": round(min(x.net for x in tr), 2), "loss_streak": streak, "risk_pts_avg": round(sum(abs(x.entry - x.init_stop) for x in tr) / len(tr), 2),
            "wins_at_least": big, "cls": cls, "quarters": q, "max_qty": max(x.qty for x in tr)}


def _target(cfg, s, r, lim, risk, k, hi1, lo1, ext_pools, pdt):
    """Initial target, fixed before the order: S0 / S05 / S1 = STDV level 0 (manipulation extreme), 0.5, 1 (leg origin);
    I = nearest confirmed 1m swing (internal liquidity) at least 1R away; E = nearest untaken external pool (HTF swing,
    session or previous-day high/low) at least 1R away; P = nearest opposing alive 1m PD array at least 1R away."""
    t = cfg["tgt"]
    if t in ("S0", "S05", "S1"):
        v = fib(s["p1"], s["p2"], {"S0": 0.0, "S05": 0.5, "S1": 1.0}[t])
        return v if r * (v - lim) > 0 else None
    cands = []
    if t == "I":
        cands = [p for m, p in (hi1 if r > 0 else lo1)]
    elif t == "E":
        cands = [q["p"] for q in ext_pools if q["side"] == r and q["k0"] <= k and (q["kt"] is None or q["kt"] > k)]
    elif t == "P":
        cands = [(z["lo"] if r > 0 else z["hi"]) for z in pdt.arr if not z["dead"] and z["pol"] == -r]
    cands = [v for v in cands if r * (v - lim) >= risk]
    return (min(cands) if r > 0 else max(cands)) if cands else None


def _note(T, s, st, z, k, lim, stop, tp, mname, F, divs):
    f = lambda i: str(T[i])[:16] if i is not None and 0 <= i < len(T) else None
    lv = {str(x): round(fib(s["p1"], s["p2"], x), 2) for x in (1.0, 0.5, 0.0, -1.0, -1.5, -2.0, -2.25, -2.5, -3.5, -4.0, -4.75)}
    out = {"dir": "long" if s["r"] > 0 else "short", "tf": s["tf"], "swept": s["kinds"], "box": [s["box"][0], s["box"][1], f(s["box"][2])] if s["box"] else None,
           "leg_p1": [f(s["org"]), s["p1"]], "leg_p2": [f(s["ext"]), s["p2"]], "anchor_usable": f(s["k0"]), "levels": lv,
           "touch": f(st["zt"]), "extreme": [f(st["xb"]), st["x"]], "pd": [z["kind"], z["lo"], z["hi"], f(z["k"])] if z else None,
           "model": mname, "order_at": f(k), "limit": lim, "stop": stop, "target": tp, "div": divs}
    if F is not None and st["xb"] is not None:
        out["cvd_cc"] = [round(F["cc"][s["ext"]]), round(F["cc"][st["xb"]])]
    return out


# ------------------------------------------------------------------------------------------------ QuantConnect jobs
def execution(scenario: str):
    """AMD baseline (the user's spec): $0.74/side, 1 tick on stops / forced exits, limits need a 1-tick trade-through
    (a mere touch does not fill), adverse-first intrabar path. Stress: $1.50 / 2 ticks; $2.00 / 4 ticks."""
    from ote_engine.strategy import Execution
    c = {"B": (0.74, 1), "S": (1.50, 2), "X": (2.00, 4)}[scenario]
    return Execution(name=f"AMD_{scenario}", path="conservative", sizing="fixed1", tick=0.25, point_value=2.0,
                     commission_per_side=c[0], stop_slip_ticks=c[1], limit_through_ticks=1)


# Cross-market (2026-12-02): tick, $/point and a commission factor = MFFU micro round trip / MNQ's $1.90 (MFFU list:
# equity micros $1.90, MGC $2.20, MCL $1.16). Slippage stays in ticks of the traded instrument. NB-1 rule unchanged.
ROOTS = {"MNQ": (0.25, 2.0, 1.0), "MES": (0.25, 5.0, 1.0), "M2K": (0.1, 5.0, 1.0), "MYM": (1.0, 0.5, 1.0),
         "MGC": (0.1, 10.0, 2.20 / 1.90), "MCL": (0.01, 100.0, 1.16 / 1.90)}
INSTR = {"root": "MNQ", "tick": 0.25, "pv": 2.0, "cf": 1.0}
_execution_mnq = execution


def set_root(root: str):
    """Rebinds `execution` (NB-1's frozen function stays untouched and is the MNQ path) to the root's specification."""
    global execution
    t, pv, cf = ROOTS[root]
    INSTR.update(root=root, tick=t, pv=pv, cf=cf)
    if root == "MNQ":
        execution = _execution_mnq
        return
    from ote_engine.strategy import Execution

    def execution(scenario: str):
        c = {"B": (0.74, 1), "S": (1.50, 2), "X": (2.00, 4)}[scenario]
        return Execution(name=f"AMD_{scenario}_{root}", path="conservative", sizing="fixed1", tick=t, point_value=pv,
                         commission_per_side=round(c[0] * cf, 4), stop_slip_ticks=c[1], limit_through_ticks=1)


class AmdJob:
    """mode=amd job '<config>[+modifiers][@B|S|X]' (B base, S stress, X extreme stress); 'EX:<config>' = annotated examples."""

    def __init__(self, item: str):
        from ote_engine.replay import PeriodAccumulator
        self.examples = item.startswith("EX:")
        body = item[3:] if self.examples else item
        spec, _, sc = body.partition("@")
        self.cfg, self.sc = parse(spec), sc or "B"
        self.name = item if "@" in item else f"{item}@{self.sc}"
        self.ex, self.acc, self.notes = execution(self.sc), PeriodAccumulator(), [] if self.examples else None

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_engine.replay import window
        w = window(seg, lo, hi)
        if w is not None:
            self.acc.add(run(bars, self.ex, w, self.cfg, self.notes), bars["t"], w[0], w[1], seg["symbol"])

    def result(self, hold_start):
        import pandas as pd
        res, times = self.acc.result()
        tr = res["trades"]
        if self.examples:                              # 8 completed trades spread evenly over the period
            step = max(1, len(self.notes) // 8)
            return {"examples": self.notes[::step][:8], "n_trades": len(self.notes)}
        out = summary(res, times)
        wins = [x.net for x in tr if x.net > 0]
        loss = [x.net for x in tr if x.net <= 0]
        wk: Dict[str, float] = {}
        for x in tr:
            p = str(pd.Timestamp(x.exit_time).tz_localize(None).to_period("W-SUN"))
            wk[p] = wk.get(p, 0.0) + x.net
        nets = [x.net for x in tr]
        mu = sum(nets) / len(nets) if nets else 0.0
        sd = math.sqrt(sum((v - mu) ** 2 for v in nets) / (len(nets) - 1)) if len(nets) > 1 else 0.0
        grp: Dict[str, Dict[str, list]] = {}
        for x in tr:
            m = getattr(x, "meta", {}) or {}
            keys = {"ses": m.get("session", "?"), "model": m.get("model", "?"), "pd": m.get("pdk", "?"), "ow": str(bool(m.get("open_win"))),
                    "swept": "+".join(m.get("kinds", [])) or "?"}
            for d, v in (m.get("divs") or {}).items():
                keys["div_" + d] = str(bool(v))
            for g, v in keys.items():
                e = grp.setdefault(g, {}).setdefault(v, [0, 0.0])
                e[0] += 1; e[1] = round(e[1] + x.net, 2)
        out.update(aw=round(sum(wins) / len(wins), 2) if wins else None, al=round(sum(loss) / len(loss), 2) if loss else None,
                   bw=round(max(wk.values()), 2) if wk else None, ww=round(min(min(wk.values()), 0.0), 2) if wk else None,
                   slip=round(sum(x.slippage_usd for x in tr), 2), sd=round(sd, 2),
                   rr_real=round(sum(x.r_multiple for x in tr) / len(tr), 3) if tr else None, by=grp, diag=res["diag"],
                   acct=ACCOUNT, wk_pct=round(out["wk_avg"] / ACCOUNT * 100, 3) if out.get("wk_avg") is not None else None,
                   dd_pct=round(out["ddi"] / ACCOUNT * 100, 1), avg_qty=round(sum(x.qty for x in tr) / len(tr), 2) if tr else None,
                   dg=_diag(sorted(tr, key=lambda x: x.exit_bar if False else str(x.exit_time)), self.ex.tick), dd_weeks=_dd_weeks(tr))
        return out


def _dd_weeks(tr):
    """Longest stretch (weeks) without a new closed-trade equity high."""
    import pandas as pd
    peak, cum, since, best = 0.0, 0.0, None, 0.0
    for x in sorted(tr, key=lambda x: str(x.exit_time)):
        t = pd.Timestamp(x.exit_time)
        since = since or t
        cum += x.net
        if cum > peak:
            peak = cum
            best = max(best, (t - since).days / 7)
            since = t
    return round(best, 1)


def amd_jobs(items):
    from .v2 import job as V2Job
    out = []
    for it in items:
        if it.startswith("EV:"):                         # EV-1 event study (amd/ev.py; rides in ote_data.py in the cloud)
            try:
                from .ev import EVJob
            except ImportError:
                from ote_data import EVJob
            out.append(EVJob(it))
            continue
        if it.startswith(("V", "X:", "N:", "EXV:")):
            out.append(V2Job(it))
            continue
        if "AmdJob" not in globals():                  # cloud bundle built with ARCHIVE_AMD_V1 (see qc/build_bundle.py)
            raise ValueError(f"{it}: AMD v1 / event-study jobs are archived; rebuild with ARCHIVE_AMD_V1 = False")
        if it == "ES" or it.startswith("AU:"):
            from .study import StudyJob
            out.append(StudyJob(it))
        else:
            out.append(AmdJob(it))
    return out


# ---- cross-market auxiliary series (2026-12-03, R1 relative strength) ---------------------------------------------
# main.py (param aux=MES,M2K,MYM) feeds every genuine (non fill-forward) minute bar of the auxiliary roots' INDIVIDUAL
# contracts here. Per root, session day (ET date) and contract: the 09:30 bar open, the RTH volume and the close of the
# latest bar ending within 5 minutes up to each 30-minute check (10:00 .. 15:30), so a stale price (> 5 min old) is never
# used. The contract used for a day is the one with the largest RTH volume on the PREVIOUS session (causal roll).
AUX: dict = {}
AUX_ROOTS: list = []
AUX_CHECKS = tuple(range(600, 931, 30))
_AUX_SORTED: dict = {}


def aux_bar(root, expiry, t_end, o, c, v):
    """t_end: bar END time in New York time (a naive or aware datetime)."""
    mm = t_end.hour * 60 + t_end.minute
    if mm < 571 or mm > 960:
        return
    day = AUX.setdefault(root, {}).setdefault(str(t_end.date()), {})
    rec = day.setdefault(expiry, {"o": None, "c": {}, "v": 0.0})
    if mm == 571:
        rec["o"] = o
    rec["v"] += v or 0.0
    for chk in AUX_CHECKS:
        if chk - 5 <= mm <= chk:
            rec["c"][chk] = c
    _AUX_SORTED.pop(root, None)


def _aux_front(days, key):
    """Contract for session `key`: max RTH volume on the previous session that also has data today."""
    i = days[1].get(key)
    if i is None or i == 0:
        return None
    prev = days[2][days[0][i - 1]]
    today = days[2][key]
    cands = [e for e in sorted(prev, key=lambda e: -prev[e]["v"]) if e in today]
    return today[cands[0]] if cands else None


def aux_disp(root, day, mm, look=14, need=10):
    """Signed move from the 09:30 open at check `mm`, in units of the root's own noise sigma (mean |close/open - 1| at mm
    over the previous `look` sessions). None when data are missing or stale."""
    D = AUX.get(root)
    if not D:
        return None
    if root not in _AUX_SORTED:
        ks = sorted(D)
        _AUX_SORTED[root] = (ks, {k: n for n, k in enumerate(ks)}, D)
    days = _AUX_SORTED[root]
    cur = _aux_front(days, day)
    if cur is None or not cur["o"] or mm not in cur["c"]:
        return None
    i = days[1][day]
    hist = []
    for k in days[0][max(0, i - look):i]:
        r = _aux_front(days, k)
        if r is not None and r["o"] and mm in r["c"]:
            hist.append(abs(r["c"][mm] / r["o"] - 1.0))
    if len(hist) < need or sum(hist) <= 0:
        return None
    return (cur["c"][mm] / cur["o"] - 1.0) / (sum(hist) / len(hist))
