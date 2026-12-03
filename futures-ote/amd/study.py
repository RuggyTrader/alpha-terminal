"""ALPHA TERMINAL AMD strategy — fundamental diagnosis tools (SIMULATED research; no decisions are made here).

ES (entry-quality event study): every detected event is followed for 5 / 15 / 30 / 60 one-minute bars and compared with
MATCHED CONTROL entries — bars from the same contract segment, same session, ATR within +-20%, the same prior 60-minute
trend sign relative to the trade direction, at least two hours away, never overlapping the event. All moves are signed
in the trade direction and measured in units of the 1-minute ATR at the event, from the event bar's CLOSE (the earliest
causal decision price). Event detection is causal; forward moves are labels only.

Event types (r = trade direction):
  amd5 / amd15     a strict AMD manipulation setup becomes usable (5m / 15m), r = reversal direction
  L<level>         first touch of each of the user's STDV levels (-1 ... -4.75, and 0) of a strict 5m setup, r = reversal
  Pc               the C trigger: after the -2..-2.5 touch, the first new 1m FVG/IFVG/OB/RB of reversal polarity (<= 30 bars)
  Prj              after the -2..-2.5 touch, the first 1m close back through -2 (rejection) within 30 bars
  Pcv / Pcv_<m>    the -2..-2.5 touch where tick CVD diverged from the manipulation extreme (tick data only; methods ses/swg/rol/nrm)
  sweep            any known, untaken liquidity pool raided by a 1m bar that closes back (no AMD, no STDV), r = reversal
  F / I / O / R    creation of a 1m PD array alone (sampled 1 in 8), r = the array's polarity (continuation)

AU (visual accuracy audit): a predefined, non-cherry-picked sample of strict-AMD setups — 15 winners, 15 losers and
20 rejected setups, each chosen at evenly spaced positions in time order within its group — with every element the
strategy used, so the user can overlay them on a TradingView chart at the same New York times. Price bars are not
exported (QuantConnect data terms); STDV prices follow from p1 / p2 with price(L) = p2 + (p1 - p2) * L.
"""
from __future__ import annotations

import math
from typing import Dict, List

from ote_engine.indicators import atr
from .core import ZONES, fib, htf, fractals, pools, setups, PDArrays, cvd_series, divergence, session_of

HOR = (5, 15, 30, 60)
LVLS = (0.0, -1.0, -1.5, -2.0, -2.25, -2.5, -3.5, -4.0, -4.25, -4.5, -4.75)
CUT = "2023-01-01"


class Acc:
    """Running sums for one event type and period: n; per horizon sum of event move, sum / sum of squares of
    (event - mean of its controls), event hits > 0, control hits; MFE / MAE sums for events and controls."""

    def __init__(self):
        self.n, self.nc = 0, 0
        self.f = [0.0] * 4; self.d = [0.0] * 4; self.d2 = [0.0] * 4; self.hit = [0] * 4; self.hitc = [0.0] * 4; self.fc = [0.0] * 4
        self.mfe = self.mae = self.mfec = self.maec = 0.0
        self.r2 = 0                                   # events reaching +2 ATR before -1 ATR within 60 bars
        self.r2c = 0.0

    def add(self, ev, ctr):
        if not ctr:
            return
        self.n += 1
        self.nc += len(ctr)
        m = len(ctr)
        for i in range(4):
            cm = sum(c[0][i] for c in ctr) / m
            d = ev[0][i] - cm
            self.f[i] += ev[0][i]; self.fc[i] += cm; self.d[i] += d; self.d2[i] += d * d
            self.hit[i] += ev[0][i] > 0
            self.hitc[i] += sum(1 for c in ctr if c[0][i] > 0) / m
        self.mfe += ev[1]; self.mae += ev[2]
        self.mfec += sum(c[1] for c in ctr) / m; self.maec += sum(c[2] for c in ctr) / m
        self.r2 += ev[3]; self.r2c += sum(c[3] for c in ctr) / m

    def out(self):
        n = self.n or 1
        t = []
        for i in range(4):
            mu = self.d[i] / n
            var = (self.d2[i] / n - mu * mu) * n / max(1, n - 1)
            t.append(round(mu / math.sqrt(var / n), 2) if var > 0 and self.n > 1 else None)
        r = lambda v: round(v, 2)
        return [self.n] + [r(x / n) for x in self.f] + [r(x / n) for x in self.fc] + t + \
            [r(self.mfe / n), r(self.mfec / n), r(self.mae / n), r(self.maec / n), r(self.r2 / n), r(self.r2c / n)]


def _fwd(H, L, C, A, k, r, n):
    """Signed forward moves at 5/15/30/60 bars, MFE / MAE over 60 bars (ATR units), +2 ATR before -1 ATR flag."""
    a = A[k]
    if a is None or a <= 0 or k + 60 >= n:
        return None
    c0 = C[k]
    f = [r * (C[k + h] - c0) / a for h in HOR]
    mfe = mae = 0.0
    flag = 0
    for j in range(k + 1, k + 61):
        up, dn = (H[j] - c0) / a, (c0 - L[j]) / a
        fav, adv = (up, dn) if r > 0 else (dn, up)
        mfe, mae = max(mfe, fav), max(mae, adv)
        if flag == 0:
            if adv >= 1.0:
                flag = -1
            elif fav >= 2.0:
                flag = 1
    return f, mfe, mae, int(flag == 1)


def event_study(bars, window, cut, sample_pd: int = 8):
    """One roll segment -> {type: {period: Acc}}."""
    import pandas as pd
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    n = len(C)
    A = atr(H, L, C, 14)
    F = cvd_series(T, bars)
    ses = [session_of(t)[0] for t in T]
    live = [window[0] <= T[k] < window[1] for k in range(n)]
    trend = [0] * n
    for k in range(60, n):
        trend[k] = 1 if C[k] > C[k - 60] else (-1 if C[k] < C[k - 60] else 0)
    out: Dict[str, Dict[str, Acc]] = {}
    cutk = pd.Timestamp(cut).tz_localize("America/New_York") if cut else None

    def ctrl(k, r):
        a = A[k]
        res, seed, tries = [], (k * 2654435761) % 4294967296, 0
        while len(res) < 5 and tries < 300:
            tries += 1
            seed = (seed * 1103515245 + 12345) % 2147483648
            j = 60 + seed % max(1, n - 121)
            if abs(j - k) < 120 or not live[j] or A[j] is None or ses[j] != ses[k] or abs(A[j] / a - 1) > 0.2 or r * trend[j] != r * trend[k]:
                continue
            fw = _fwd(H, L, C, A, j, r, n)
            if fw:
                res.append(fw)
        return res

    def rec(name, k, r):
        if not live[k] or k < 60:
            return
        ev = _fwd(H, L, C, A, k, r, n)
        if ev is None:
            return
        per = "tr" if cutk is None or T[k] < cutk else "va"
        out.setdefault(name, {}).setdefault(per, Acc()).add(ev, ctrl(k, r))

    # --- AMD setups (strict) and the user's STDV levels, C trigger, rejection, CVD at the P zone
    for tf in (5, 15):
        X = htf(T, O, H, L, C, tf)
        sh, sl = fractals(X["h"], X["l"], 2)
        PL = pools(T, H, L, X, sh, sl)
        S = setups(T, O, H, L, C, X, tf, PL, True)
        if tf == 5:
            sweeps_from = PL
        pdt = None
        if tf == 5:
            pdt = PDArrays(O, H, L, C, A)
            created: Dict[int, list] = {}
            for k in range(n):
                pdt.step(k)
                for z in pdt.arr[-6:]:
                    if z["k"] == k:
                        created.setdefault(k, []).append((z["kind"], z["pol"]))
        for s in S:
            r, k0 = s["r"], s["k0"]
            if k0 >= n:
                continue
            rec(f"amd{tf}", k0, r)
            if tf != 5:
                continue
            life = min(n - 1, k0 + 390)
            todo = {L_: fib(s["p1"], s["p2"], L_) for L_ in LVLS}
            seen = min(L[s["ext"]:k0 + 1]) if r > 0 else max(H[s["ext"]:k0 + 1])
            todo = {L_: p for L_, p in todo.items() if r * (seen - p) > 0 or L_ == 0.0}
            near = fib(s["p1"], s["p2"], ZONES["P"][0])
            zt = None
            x = xb = None
            for k in range(k0 + 1, life + 1):
                px = L[k] if r > 0 else H[k]
                for L_ in list(todo):
                    if r * (px - todo[L_]) <= 0:
                        if L_ != 0.0 or r * (C[k0] - todo[L_]) > 0:
                            rec(f"L{L_}", k, r)
                        del todo[L_]
                if r * (C[k] - fib(s["p1"], s["p2"], -5.25)) < 0 or r * ((H[k] if r > 0 else L[k]) - s["p1"]) >= 0:
                    break
                if zt is None and r * (px - near) <= 0:
                    zt, x, xb = k, px, k
                    if F is not None:
                        if divergence(F, r, k, s["ext"], "swg"):
                            rec("Pcv", k, r)
                        for m in ("ses", "rol", "nrm"):
                            if divergence(F, r, k, s["ext"], m):
                                rec("Pcv_" + m, k, r)
                    got_c = got_rj = False
                    for j in range(k, min(n - 1, k + 31)):
                        if r * ((L[j] if r > 0 else H[j]) - x) < 0:
                            x, xb = (L[j] if r > 0 else H[j]), j
                        if not got_rj and r * (C[j] - near) > 0:
                            rec("Prj", j, r); got_rj = True
                        if not got_c and j > k and any(p == r for kd, p in created.get(j, ())):
                            rec("Pc", j, r); got_c = True
                        if got_c and got_rj:
                            break
                if zt is not None and not todo:
                    break
        if tf == 5:
            # --- liquidity sweeps alone (no AMD, no STDV): a known untaken pool raided and closed back on the same bar
            for q in sweeps_from:
                k = q["kt"]
                if k is not None and ((C[k] < q["p"]) if q["side"] > 0 else (C[k] > q["p"])):
                    rec("sweep", k, -q["side"])
            # --- PD arrays alone (sampled)
            cnt = 0
            for k in sorted(created):
                for kd, p in created[k]:
                    cnt += 1
                    if cnt % sample_pd == 0:
                        rec(kd, k, p)
    return out


def merge(acc, part):
    for name, ps in part.items():
        for per, a in ps.items():
            b = acc.setdefault(name, {}).setdefault(per, Acc())
            b.n += a.n; b.nc += a.nc
            for i in range(4):
                b.f[i] += a.f[i]; b.fc[i] += a.fc[i]; b.d[i] += a.d[i]; b.d2[i] += a.d2[i]; b.hit[i] += a.hit[i]; b.hitc[i] += a.hitc[i]
            b.mfe += a.mfe; b.mae += a.mae; b.mfec += a.mfec; b.maec += a.maec; b.r2 += a.r2; b.r2c += a.r2c
    return acc


# ------------------------------------------------------------------------------------------------ visual audit sample
def audit(bars, window, cfg, sink):
    """Collect every strict-AMD setup of the configuration with its fate (traded -> trade record; or the rejection
    reason) and what price did afterwards. Sampling happens once over the whole period (AuditJob.result)."""
    from .model import run, execution
    T, O, H, L, C = bars["t"], bars["o"], bars["h"], bars["l"], bars["c"]
    n = len(C)
    notes: List[dict] = []
    res = run(bars, execution("B"), window, cfg, notes)
    A = atr(H, L, C, 14)
    F = cvd_series(T, bars)
    f = lambda i: str(T[i])[:16] if i is not None and 0 <= i < n else None
    traded = {}
    for nt, x in zip(notes, [t for t in res["trades"] if (getattr(t, "meta", {}) or {}).get("note")]):
        traded[nt["leg_p2"][0]] = (nt, x)
    X = htf(T, O, H, L, C, cfg["tf"])
    sh, sl = fractals(X["h"], X["l"], 2)
    S = setups(T, O, H, L, C, X, cfg["tf"], pools(T, H, L, X, sh, sl), bool(cfg["strict"]))
    pdt = PDArrays(O, H, L, C, A)
    created: Dict[int, list] = {}
    for k in range(n):
        pdt.step(k)
        for z in pdt.arr[-6:]:
            if z["k"] == k:
                created.setdefault(k, []).append(z)
    zn, zf = ZONES[cfg["zone"]]
    for s in S:
        k0, r = s["k0"], s["r"]
        if k0 >= n or not (window[0] <= T[k0] < window[1]):
            continue
        base = {"dir": "long" if r > 0 else "short", "tf": s["tf"], "swept": s["kinds"], "box": [s["box"][0], s["box"][1], f(s["box"][2])] if s["box"] else None,
                "p1": [f(s["org"]), s["p1"]], "p2": [f(s["ext"]), s["p2"]], "usable": f(k0)}
        hit = traded.get(f(s["ext"]))
        if hit is not None:
            nt, x = hit
            post = x.exit_bar
            hi = max(H[post + 1:min(n, post + 61)] or [x.exit]); lo = min(L[post + 1:min(n, post + 61)] or [x.exit])
            e = dict(base, status="win" if x.net > 0 else "loss", touch=nt["touch"], extreme=nt["extreme"], pd=nt["pd"], entry=[f(x.entry_bar), x.entry],
                     stop=nt["stop"], target=nt["target"], exit=[f(x.exit_bar), x.exit, x.reason], net=round(x.net, 2),
                     mfe_R=round(x.mfe_r, 2), mae_pts=round(x.mae_points, 2), after_60m_hi_lo=[hi, lo], div=nt.get("div"))
            sink.append(e)
            continue
        near = fib(s["p1"], s["p2"], zn)
        reason, zt, xpx = "zone -2 never reached before expiry / invalidation", None, None
        seen = min(L[s["ext"]:k0 + 1]) if r > 0 else max(H[s["ext"]:k0 + 1])
        if r * (seen - near) <= 0:
            reason = "zone already traded before the anchor was usable"
        else:
            for k in range(k0 + 1, min(n, k0 + 391)):
                if r * ((H[k] if r > 0 else L[k]) - s["p1"]) >= 0:
                    reason = "price returned to level 1 (leg origin) before reaching -2"
                    break
                if r * ((L[k] if r > 0 else H[k]) - near) <= 0:
                    zt, xpx = k, (L[k] if r > 0 else H[k])
                    break
            if zt is not None:
                reason = "touched -2, no new reversal PD array within 30 bars"
                for j in range(zt + 1, min(n, zt + 31)):
                    if any(z["pol"] == r for z in created.get(j, ())):
                        reason = "PD array formed but no order/fill (target, R:R, position busy, expiry or price never returned)"
                        break
        fw = _fwd(H, L, C, A, zt, r, n) if zt is not None else None
        e = dict(base, status="rejected", reason=reason, touch=f(zt), touch_px=xpx,
                 after_touch_60m={"mfe_atr": round(fw[1], 2), "mae_atr": round(fw[2], 2), "fwd30_atr": round(fw[0][2], 2)} if fw else None)
        if F is not None and zt is not None:
            e["cvd_div_swg"] = divergence(F, r, zt, s["ext"], "swg")
        sink.append(e)


def pick(items, k):
    """Evenly spaced positions in time order (predefined, not cherry-picked)."""
    if len(items) <= k:
        return items
    step = len(items) / k
    return [items[int(i * step + step / 2)] for i in range(k)]


class StudyJob:
    """mode=amd jobs 'ES' (event study, train / validation split) and 'AU:<config>#<part>' (audit sample, 10 per part 0-4)."""

    def __init__(self, item: str):
        from ote_engine.replay import PeriodAccumulator  # noqa: F401
        self.name, self.item = item, item
        self.acc: Dict[str, Dict[str, Acc]] = {}
        self.sink: List[dict] = []
        if item.startswith("AU:"):
            from .model import parse
            spec, _, part = item[3:].partition("#")
            self.cfg, self.part = parse(spec), int(part or 0)

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_engine.replay import window
        w = window(seg, lo, hi)
        if w is None:
            return
        if self.item == "ES":
            merge(self.acc, event_study(bars, w, CUT))
        else:
            audit(bars, w, self.cfg, self.sink)

    def result(self, hold_start):
        if self.item == "ES":
            return {"es": {k: {p: a.out() for p, a in v.items()} for k, v in sorted(self.acc.items())}, "cut": CUT,
                    "cols": "n, event fwd 5/15/30/60, control fwd 5/15/30/60, t(event-control) 5/15/30/60, MFE ev/ctl, MAE ev/ctl, "
                            "P(+2 before -1) ev/ctl; ATR(14,1m) units, signed in trade direction"}
        by = {"win": [], "loss": [], "rejected": []}
        for e in sorted(self.sink, key=lambda e: e["usable"]):
            by[e["status"]].append(e)
        sample = pick(by["win"], 15) + pick(by["loss"], 15) + pick(by["rejected"], 20)
        sample.sort(key=lambda e: e["usable"])
        reasons: Dict[str, int] = {}
        for e in by["rejected"]:
            reasons[e["reason"]] = reasons.get(e["reason"], 0) + 1
        return {"examples": sample[self.part * 10:self.part * 10 + 10], "counts": {k: len(v) for k, v in by.items()}, "reject_reasons": reasons}
