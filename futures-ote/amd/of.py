"""PRED-2: tick-level order-flow information study for MNQ (research/prereg/PRED-2-ORDER-FLOW.md).

Runs inside QuantConnect only. The algorithm feeds every regular-hours trade tick and level-1 quote tick of the front
contract during the pre-registered sample weeks; this module keeps per-second state for the current day, builds causal
features at each decision time at the end of the day, and accumulates summary statistics only (regression moments,
walk-forward out-of-sample errors and simulated trade results). No prices or volumes leave the module.

What is OBSERVED (level 1, from the exchange feed): best bid / ask price and size, every trade's price and size, and the
times of both. What is INFERRED (a model of behaviour, not an exchange fact): the aggressor side of each trade (quote
rule, tick test inside the spread), order-flow imbalance (Cont, Kukanov & Stoikov 2014: a change at the best quotes is
attributed to arriving or departing orders; a cancel and a trade of the same size look the same), persistence,
divergence and absorption. There is no depth beyond the best quotes and no order or queue identity.
"""
from __future__ import annotations

import datetime as _dt
import math

RTH0 = 34200                 # 09:30:00 New York, seconds after midnight
NSEC = 23400                 # 09:30:00 -> 16:00:00
TICK, PV, COMM = 0.25, 2.0, 1.48          # MNQ tick, $ per point, round-turn commission (cost B: $0.74 / side)
K0, K1 = 1800, 21600         # decisions 10:00:00 -> 15:30:00 (boundary index = seconds after 09:30)
KEOD = 23340                 # 15:59:00, the end-of-day target
KEODD = 9000                 # 12:00:00, the one daily end-of-day trading decision
HOR = (("H10", 10), ("H60", 60), ("H300", 300), ("H1800", 1800), ("EOD", None))
TRADE_H = ("H60", "H300", "H1800", "EOD")   # H60 is information only (microstructure horizon); see the pre-registration
FEAT = ("RET60", "RET300", "RETD", "QI", "MPD", "SPR", "DSPR", "INT",
        "OFI10", "OFI60", "OFI300", "TI60", "TI300", "CVD", "PERS", "DIV", "ABS")
NF = len(FEAT)
GROUPS = {"P": (0, 1, 2), "PO": (0, 1, 2, 3, 4, 5, 6, 7), "PF": (0, 1, 2, 8, 9, 10, 11, 12, 13, 14, 15, 16),
          "ALL": tuple(range(NF))}
OBSERVED = ("QI", "MPD", "SPR", "DSPR", "INT")
INFERRED = ("OFI10", "OFI60", "OFI300", "TI60", "TI300", "CVD", "PERS", "DIV", "ABS")
MIN_TRAIN = 4                # weeks before the first out-of-sample week
RIDGE = 0.001                # ridge lambda per training sample, on standardised features
CLIP = 10.0
LAT = (1, 5)                 # execution delay, seconds after the decision (entry) and after the horizon (exit)
SLIP = (1, 2)                # ticks per side beyond the quoted price: B and stress S


def of_weeks(spec="ALL"):
    """Sample weeks fixed BEFORE any result: Monday-Friday of the week holding the 2nd Wednesday of the 2nd month of each
    quarter, 2019-Q3 -> 2025-Q2 (Aug, Nov, Feb, May: always well before the quarterly roll). HALF keeps every second week,
    FIRSTn the first n (data probe)."""
    out = []
    for y in range(2019, 2026):
        for m in (2, 5, 8, 11):
            if (y == 2019 and m < 8) or (y == 2025 and m > 5):
                continue
            d1 = _dt.date(y, m, 1)
            wed = d1 + _dt.timedelta(days=(2 - d1.weekday()) % 7 + 7)
            out.append((wed - _dt.timedelta(days=2), wed + _dt.timedelta(days=2)))
    if spec == "HALF":
        return out[::2]
    if spec.startswith("FIRST"):
        return out[:int(spec[5:])]
    return out


def _ntri(k):
    return k * (k + 1) // 2


class OFStudy:
    """variant COV: counts and the contemporaneous OFI check only. INFO: the full study."""

    def __init__(self, variant="INFO", weeks="ALL"):
        self.var, self.weeks = variant, of_weeks(weeks)
        self.wk = {}                 # week index -> accumulators
        self.day, self.wi = None, None
        self.cur = None              # current week index whose betas are loaded
        self.beta = {}
        self.c10 = [0.0] * 6         # n, sx, sy, sxx, sxy, syy: contemporaneous OFI10 vs mid change (ticks)
        self.cnt = {"days": 0, "trades": 0, "quotes": 0, "bad_days": 0}
        self._reset_day()

    # ------------------------------------------------------------------ feed (called by the algorithm, per tick)
    def week_of(self, d):
        for i, (a, b) in enumerate(self.weeks):
            if a <= d <= b:
                return i
        return None

    def _reset_day(self):
        n = NSEC
        self.k = 0
        self.b = self.a = self.bs = self.az = 0.0
        self.lpx, self.lside = 0.0, 0
        self.Sb, self.Sa, self.Sbs, self.Saz = [0.0] * (n + 1), [0.0] * (n + 1), [0.0] * (n + 1), [0.0] * (n + 1)
        self.ofi, self.sv, self.vol, self.nt = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n

    def _adv(self, i):
        while self.k < i:            # boundary k+1 holds the state after every tick of second k
            self.k += 1
            k = self.k
            self.Sb[k], self.Sa[k], self.Sbs[k], self.Saz[k] = self.b, self.a, self.bs, self.az

    def _day(self, d):
        if d != self.day:
            if self.day is not None and self.wi is not None:
                self._end_day()
            self.day, self.wi = d, self.week_of(d)
            self._reset_day()
        return self.wi is not None

    def quote(self, d, s, bp, bsz, ap, asz):
        if not self._day(d):
            return
        i = s - RTH0
        if i < 0 or i >= NSEC:
            return
        self._adv(i)
        self.cnt["quotes"] += 1
        e = 0.0
        if bp > 0:
            if self.b > 0:
                e += bsz if bp > self.b else (-self.bs if bp < self.b else bsz - self.bs)
            self.b, self.bs = bp, bsz
        if ap > 0:
            if self.a > 0:
                e += -asz if ap < self.a else (self.az if ap > self.a else -(asz - self.az))
            self.a, self.az = ap, asz
        self.ofi[i] += e

    def trade(self, d, s, px, qty):
        if not self._day(d):
            return
        i = s - RTH0
        if i < 0 or i >= NSEC:
            return
        self._adv(i)
        self.cnt["trades"] += 1
        if self.b > 0 and self.a > self.b and px >= self.a:
            side = 1
        elif self.b > 0 and self.a > self.b and px <= self.b:
            side = -1
        else:
            side = 1 if px > self.lpx > 0 else (-1 if 0 < px < self.lpx else self.lside)
        self.lpx, self.lside = px, side or self.lside
        self.sv[i] += side * qty
        self.vol[i] += qty
        self.nt[i] += 1

    def finish(self):
        if self.day is not None and self.wi is not None:
            self._end_day()
            self.day = None
        return self.result()

    # ------------------------------------------------------------------ end of day: features, moments, trades
    def _acc(self, wi):
        w = self.wk.get(wi)
        if w is None:
            m = NF + 1
            w = self.wk[wi] = {"days": 0, "M": {h: [0.0] * (_ntri(m) + m + 2) for h, _ in HOR}, "pnl": {}}
        return w

    def _end_day(self):
        self._adv(NSEC)
        Sb, Sa, Sbs, Saz = self.Sb, self.Sa, self.Sbs, self.Saz
        mid = [((Sb[k] + Sa[k]) / 2 if Sb[k] > 0 and Sa[k] > Sb[k] else None) for k in range(NSEC + 1)]
        ok = sum(1 for k in range(K0, NSEC + 1, 60) if mid[k] is not None)
        if ok < 0.9 * ((NSEC - K0) // 60 + 1):   # partial / holiday session: skipped and counted, never filled
            self.cnt["bad_days"] += 1
            return
        self.cnt["days"] += 1
        w = self._acc(self.wi)
        w["days"] += 1
        P = {}
        for nm, arr in (("ofi", self.ofi), ("sv", self.sv), ("vol", self.vol), ("nt", self.nt)):
            c = [0.0] * (NSEC + 1)
            for i in range(NSEC):
                c[i + 1] = c[i] + arr[i]
            P[nm] = c
        spr = [0.0] * (NSEC + 1)
        for k in range(1, NSEC + 1):
            spr[k] = spr[k - 1] + ((Sa[k] - Sb[k]) / TICK if mid[k] is not None else 1.0)
        rng = lambda nm, a, b: P[nm][b] - P[nm][a]
        # contemporaneous check (Cont et al.): OFI over a 10-second block vs the mid change over the same block, in ticks
        c10 = self.c10
        for k in range(K0, NSEC + 1, 10):
            if mid[k] is not None and mid[k - 10] is not None:
                x, y = rng("ofi", k - 10, k), (mid[k] - mid[k - 10]) / TICK
                for j, v in enumerate((1.0, x, y, x * x, x * y, y * y)):
                    c10[j] += v
        if self.var == "COV":
            return
        sc = {}                      # causal scales: mean absolute change on 10 / 60 / 300-second grids, day so far
        for g in (10, 60, 300):
            cum, n, pref = 0.0, 0, {}
            for k in range(g, NSEC + 1, g):
                pref[k] = (cum / n) if n else None
                if mid[k] is not None and mid[k - g] is not None:
                    cum, n = cum + abs(mid[k] - mid[k - g]), n + 1
            sc[g] = pref
        ab = {}
        cum, n = 0.0, 0
        for k in range(10, NSEC + 1, 10):
            ab[k] = (cum / n) if n else None
            cum, n = cum + abs(rng("ofi", k - 10, k)), n + 1
        m0 = next((mid[k] for k in range(0, 600) if mid[k] is not None), None)
        cl = lambda v: CLIP if v > CLIP else (-CLIP if v < -CLIP else v)

        def feats(k):
            md, s10, s60, s300, so = mid[k], sc[10].get(k), sc[60].get(k - k % 60), sc[300].get(k - k % 300), ab.get(k)
            if md is None or m0 is None or not (s10 and s60 and s300 and so) or mid[k - 60] is None or mid[k - 300] is None:
                return None
            r60, r300 = (md - mid[k - 60]) / s60, (md - mid[k - 300]) / s300
            bs, az, bp, ap = Sbs[k], Saz[k], Sb[k], Sa[k]
            qi = (bs - az) / (bs + az) if bs + az > 0 else 0.0
            mpd = ((bs * ap + az * bp) / (bs + az) - md) / TICK if bs + az > 0 else 0.0
            v60, v300, vd = rng("vol", k - 60, k), rng("vol", k - 300, k), rng("vol", 0, k)
            ti60 = rng("sv", k - 60, k) / v60 if v60 > 0 else 0.0
            ti300 = rng("sv", k - 300, k) / v300 if v300 > 0 else 0.0
            o10 = rng("ofi", k - 10, k)
            sg = (o10 > 0) - (o10 < 0)
            pers = sg * sum(1 for j in range(1, 7) if ((lambda z: (z > 0) - (z < 0))(rng("ofi", k - 10 * j, k - 10 * j + 10))) == sg) / 6.0 \
                if sg else 0.0
            x = (r60, r300, (md - m0) / (s300 * math.sqrt(k / 300.0)), qi, mpd, (ap - bp) / TICK - 1.0,
                 (spr[k] - spr[k - 60]) / 60.0 - (spr[k] - spr[k - 1800]) / 1800.0,
                 math.log((rng("nt", k - 60, k) + 1.0) / (rng("nt", k - 1800, k) / 30.0 + 1.0)),
                 o10 / so, rng("ofi", k - 60, k) / (so * math.sqrt(6)), rng("ofi", k - 300, k) / (so * math.sqrt(30)),
                 ti60, ti300, rng("sv", 0, k) / vd if vd > 0 else 0.0, pers, ti300 - math.tanh(r300), ti300 / (1.0 + abs(r300)))
            return [cl(v) for v in x], (s10, s60)

        test = self.wi in self.beta_w()
        for hn, h in HOR:
            Mh = w["M"][hn]
            step = 10 if hn == "H10" else 60
            for k in range(K0, K1 + 1, step):
                ke = KEOD if h is None else k + h
                if ke > NSEC or ke <= k or mid[ke] is None:
                    continue
                fx = feats(k)
                if fx is None:
                    continue
                x, (s10, s60) = fx
                sig = s10 if hn == "H10" else s60 * math.sqrt((ke - k) / 60.0)
                y = cl((mid[ke] - mid[k]) / sig)
                _moments(Mh, x, y)
            if test and hn in TRADE_H:
                self._trades(w, hn, h, mid, feats)

    def beta_w(self):
        return {i for i in range(len(self.weeks)) if len([j for j in self.wk if j < i]) >= MIN_TRAIN}

    def _trades(self, w, hn, h, mid, feats):
        Sb, Sa = self.Sb, self.Sa
        if self.cur != self.wi:      # coefficients from the earlier weeks only, fixed for the whole test week
            self.cur = self.wi
            self.beta = {}
            for hh, _ in HOR:
                tot = _sum_moments([self.wk[j]["M"][hh] for j in self.wk if j < self.wi])
                self.beta[hh] = {g: _fit(tot, GROUPS[g]) for g in ("P", "ALL")}
        ks = [KEODD] if h is None else list(range(K0, min(K1, NSEC - h - max(LAT)) + 1, h))
        for k in ks:
            fx = feats(k)
            if fx is None:
                continue
            x, (s10, s60) = fx
            ke = KEOD if h is None else k + h
            sig = s60 * math.sqrt((ke - k) / 60.0)
            for g in ("P", "ALL"):
                c = self.beta[hn][g]
                if c is None:
                    continue
                yh = (c[0] + sum(c[j + 1] * x[j] for j in range(NF))) * sig      # forecast in points
                cost = (Sa[k] - Sb[k]) + 2 * TICK + COMM / PV
                if abs(yh) <= cost:
                    continue
                side = 1 if yh > 0 else -1
                for lat in (LAT if g == "ALL" else LAT[:1]):          # the price-only control: base execution only
                    a, b = k + lat, ke + lat
                    if b > NSEC or mid[a] is None or mid[b] is None:
                        continue
                    for sl in (SLIP if g == "ALL" else SLIP[:1]):
                        en = (Sa[a] + sl * TICK) if side > 0 else (Sb[a] - sl * TICK)
                        ex = (Sb[b] - sl * TICK) if side > 0 else (Sa[b] + sl * TICK)
                        net = side * (ex - en) * PV - COMM
                        gross = side * (mid[b] - mid[a]) * PV
                        key = f"{hn}|{g}|{lat}|{sl}"
                        r = w["pnl"].get(key)
                        if r is None:
                            r = w["pnl"][key] = [0, 0.0, 0.0, 0.0, 0.0, 0.0]   # n, net, net^2, wins $, losses $, gross (mid)
                        r[0] += 1
                        r[1] += net
                        r[2] += net * net
                        if net > 0:
                            r[3] += net
                        else:
                            r[4] -= net
                        r[5] += gross

    # ------------------------------------------------------------------ summary
    def result(self):
        out = {"variant": self.var, "weeks_planned": len(self.weeks), "weeks_with_data": sorted(self.wk), "counts": dict(self.cnt)}
        n, sx, sy, sxx, sxy, syy = self.c10
        if n > 2:
            vx, vy, cxy = sxx - sx * sx / n, syy - sy * sy / n, sxy - sx * sy / n
            out["c10"] = {"n": int(n), "r2": round(cxy * cxy / (vx * vy), 4) if vx > 0 and vy > 0 else None,
                          "slope_ticks_per_lot": round(cxy / vx, 6) if vx > 0 else None}
        if self.var == "COV":
            out["week_days"] = {str(i): self.wk.get(i, {}).get("days", 0) for i in range(len(self.weeks))}
            return out
        weeks = sorted(self.wk)
        test = [i for i in weeks if len([j for j in weeks if j < i]) >= MIN_TRAIN]
        info = {}
        for hn, _ in HOR:
            sse = {g: [] for g in GROUPS}
            sse0, nn = [], []
            feat = [0.0] * NF
            for i in test:
                tot = _sum_moments([self.wk[j]["M"][hn] for j in weeks if j < i])
                Mt = self.wk[i]["M"][hn]
                base = _fit(tot, ())
                if base is None or Mt[-1] == 0:
                    continue
                sse0.append(_sse(Mt, base))
                nn.append(Mt[-1])
                for g, cols in GROUPS.items():
                    c = _fit(tot, cols)
                    sse[g].append(_sse(Mt, c) if c is not None else sse0[-1])
                for j in range(NF):
                    c = _fit(tot, (j,))
                    feat[j] += _sse(Mt, c) if c is not None else sse0[-1]
            S0 = sum(sse0)
            if not S0:
                continue
            r = {"n": int(sum(nn)), "weeks": len(sse0), "r2": {g: round(1 - sum(v) / S0, 5) for g, v in sse.items()},
                 "feat_r2": {FEAT[j]: round(1 - feat[j] / S0, 5) for j in range(NF)}}
            for g in ("PO", "PF", "ALL"):
                d = [(sse["P"][t] - sse[g][t]) / sse0[t] for t in range(len(sse0))]
                r[f"gain_{g}"] = _mt(d)
            r["wk_r2_ALL"] = _mt([1 - sse["ALL"][t] / sse0[t] for t in range(len(sse0))])
            tot = _sum_moments([self.wk[j]["M"][hn] for j in weeks])
            c = _fit(tot, GROUPS["ALL"])
            r["insample_r2_ALL"] = round(1 - _sse(tot, c) / _sse(tot, _fit(tot, ())), 5) if c else None
            info[hn] = r
        out["info"] = info
        econ = {}
        for key in sorted({k for i in test for k in self.wk[i]["pnl"]}):
            per = [self.wk[i]["pnl"].get(key, [0, 0.0, 0.0, 0.0, 0.0, 0.0]) for i in test]
            n_ = sum(p[0] for p in per)
            wk = [round(p[1], 2) for p in per]
            e = {"n": n_, "net": round(sum(p[1] for p in per), 2), "gross_mid": round(sum(p[5] for p in per), 2),
                 "pf": round(sum(p[3] for p in per) / sum(p[4] for p in per), 3) if sum(p[4] for p in per) > 0 else None,
                 "wk": _mt(wk), "wk_pos": round(sum(1 for p in per if p[1] > 0) / len(per), 3) if per else None,
                 "per_trade": round(sum(p[1] for p in per) / n_, 3) if n_ else None}
            if key.endswith("|ALL|1|1"):
                e["weekly"] = wk
                e["dd"] = _dd(wk)
            econ[key] = e
        out["econ"] = econ
        out["test_weeks"] = [str(self.weeks[i][0]) for i in test]
        return out


# ---------------------------------------------------------------------- linear algebra on summary moments
def _moments(M, x, y):
    m = NF + 1
    z = [1.0] + x
    p = 0
    for i in range(m):
        zi = z[i]
        for j in range(i, m):
            M[p] += zi * z[j]
            p += 1
    for i in range(m):
        M[p + i] += z[i] * y
    M[p + m] += y * y
    M[p + m + 1] += 1.0


def _sum_moments(Ms):
    if not Ms:
        return None
    out = [0.0] * len(Ms[0])
    for M in Ms:
        for i, v in enumerate(M):
            out[i] += v
    return out


def _unpack(M):
    m = NF + 1
    A = [[0.0] * m for _ in range(m)]
    p = 0
    for i in range(m):
        for j in range(i, m):
            A[i][j] = A[j][i] = M[p]
            p += 1
    return A, M[p:p + m], M[p + m], M[p + m + 1]


def _fit(M, cols):
    """Ridge (lambda = RIDGE x n, standardised features) on the selected columns; returns coefficients on the raw
    features [c0, c1..cNF] (zeros for unused columns), or None without data."""
    if M is None:
        return None
    A, v, yy, n = _unpack(M)
    if n < 30:
        return None
    mu = [A[0][j + 1] / n for j in range(NF)]
    my = v[0] / n
    cols = [j for j in cols if A[j + 1][j + 1] / n - mu[j] ** 2 > 1e-12]
    sd = {j: math.sqrt(A[j + 1][j + 1] / n - mu[j] ** 2) for j in cols}
    k = len(cols)
    C = [[(A[cols[a] + 1][cols[b] + 1] - n * mu[cols[a]] * mu[cols[b]]) / (sd[cols[a]] * sd[cols[b]]) + (RIDGE * n if a == b else 0.0)
          for b in range(k)] + [(v[cols[a] + 1] - n * mu[cols[a]] * my) / sd[cols[a]]] for a in range(k)]
    for i in range(k):               # Gauss-Jordan with partial pivoting
        p = max(range(i, k), key=lambda r: abs(C[r][i]))
        C[i], C[p] = C[p], C[i]
        if abs(C[i][i]) < 1e-12:
            return None
        piv = C[i][i]
        C[i] = [x / piv for x in C[i]]
        for r in range(k):
            if r != i and C[r][i]:
                f = C[r][i]
                C[r] = [x - f * y for x, y in zip(C[r], C[i])]
    c = [0.0] * (NF + 1)
    for a, j in enumerate(cols):
        c[j + 1] = C[a][k] / sd[j]
    c[0] = my - sum(c[j + 1] * mu[j] for j in cols)
    return c


def _sse(M, c):
    A, v, yy, n = _unpack(M)
    m = NF + 1
    q = sum(c[i] * A[i][j] * c[j] for i in range(m) if c[i] for j in range(m) if c[j])
    return yy - 2 * sum(c[i] * v[i] for i in range(m)) + q


def _mt(d):
    n = len(d)
    if n < 2:
        return {"n": n, "mean": round(d[0], 6) if d else None, "t": None}
    mu = sum(d) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in d) / (n - 1))
    return {"n": n, "mean": round(mu, 6), "t": round(mu / (sd / math.sqrt(n)), 3) if sd > 0 else None}


def _dd(xs):
    eq = pk = dd = 0.0
    for x in xs:
        eq += x
        pk = max(pk, eq)
        dd = max(dd, pk - eq)
    return round(dd, 2)
