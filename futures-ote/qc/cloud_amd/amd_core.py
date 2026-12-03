from __future__ import annotations
import math
from typing import Dict, List, Optional
from ote_indicators import atr, round_to_mintick
LEVELS = (1.0, 0.5, 0.0, -1.0, -1.5, -2.0, -2.25, -2.5, -3.5, -4.0, -4.25, -4.5, -4.75)
ZONES = {'E': (-1.0, -1.5), 'P': (-2.0, -2.5), 'I': (-3.5, -3.5), 'D': (-4.0, -4.75)}
NEXT_STOP = {'E': -1.75, 'P': -2.75, 'I': -3.75, 'D': -5.0}
BOX_N = (8, 12, 16, 24, 36, 48)

def fib(p1: float, p2: float, level: float) -> float:
    return p2 + (p1 - p2) * level

def htf(T, O, H, L, C, tf: int) -> Dict[str, list]:
    mins = [t.value // 60000000000 for t in T]
    out = {'o': [], 'h': [], 'l': [], 'c': [], 's': [], 'e': [], 'av': []}
    n, k = (len(C), 0)
    while k < n:
        b = mins[k] // tf
        s = k
        h, l = (H[k], L[k])
        while k + 1 < n and mins[k + 1] // tf == b:
            k += 1
            h, l = (max(h, H[k]), min(l, L[k]))
        out['o'].append(O[s])
        out['h'].append(h)
        out['l'].append(l)
        out['c'].append(C[k])
        out['s'].append(s)
        out['e'].append(k)
        out['av'].append(k if (mins[k] + 1) % tf == 0 else k + 1)
        k += 1
    out['atr'] = atr(out['h'], out['l'], out['c'], 14)
    return out

def fractals(H, L, w: int):
    hs, ls = ([], [])
    for m in range(w, len(H) - w):
        if all((H[m] >= H[m - i] for i in range(1, w + 1))) and all((H[m] > H[m + i] for i in range(1, w + 1))):
            hs.append((m, H[m], m + w))
        if all((L[m] <= L[m - i] for i in range(1, w + 1))) and all((L[m] < L[m + i] for i in range(1, w + 1))):
            ls.append((m, L[m], m + w))
    return (hs, ls)

def box_at(X, j: int) -> Optional[tuple]:
    a = X['atr'][j]
    if a is None:
        return None
    Hh, Ll, Cc = (X['h'], X['l'], X['c'])
    best = None
    for N in BOX_N:
        i0 = j - N + 1
        if i0 < 1:
            break
        hi, lo = (max(Hh[i0:j + 1]), min(Ll[i0:j + 1]))
        ht = hi - lo
        if ht <= 0 or ht > 0.9 * a * math.sqrt(N):
            continue
        ov = sum((1 for i in range(i0 + 1, j + 1) if min(Hh[i], Hh[i - 1]) > max(Ll[i], Ll[i - 1])))
        if ov < 0.6 * (N - 1):
            continue
        path = sum((abs(Cc[i] - Cc[i - 1]) for i in range(i0, j + 1)))
        if path <= 0 or abs(Cc[j] - Cc[i0 - 1]) > 0.35 * path:
            continue
        top = sum((1 for i in range(i0, j + 1) if Hh[i] >= hi - 0.2 * ht))
        bot = sum((1 for i in range(i0, j + 1) if Ll[i] <= lo + 0.2 * ht))
        if top >= 2 and bot >= 2:
            best = (lo, hi, i0, N)
    return best
_LON: Dict[object, int] = {}

def session_of(ts) -> tuple:
    m = ts.hour * 60 + ts.minute
    if m >= 1200:
        return ('ASIA', m < 1260)
    if 570 <= m < 720:
        return ('NYAM', m < 630)
    if 810 <= m < 960:
        return ('NYPM', m < 870)
    d = ts.date()
    off = _LON.get(d)
    if off is None:
        lon = ts.tz_convert('Europe/London')
        off = _LON[d] = (lon.hour * 60 + lon.minute - m) % 1440
    lm = (m + off) % 1440
    if 480 <= lm < 720:
        return ('LON', lm < 540)
    return ('OTHER', False)

def pools(T, H, L, X, sw_h, sw_l):
    import heapq
    out = []
    for lst, side in ((sw_h, 1), (sw_l, -1)):
        for m, p, cj in lst:
            if cj < len(X['av']):
                out.append({'p': p, 'side': side, 'kind': 'sw', 'k0': X['av'][cj], 'src': X['e'][m]})
    cur, dh = ({}, None)
    for k in range(len(T)):
        s = session_of(T[k])[0]
        for name in list(cur):
            if name != s:
                hi, lo, kh, kl = cur.pop(name)
                out.append({'p': hi, 'side': 1, 'kind': 'ses', 'k0': k, 'src': kh})
                out.append({'p': lo, 'side': -1, 'kind': 'ses', 'k0': k, 'src': kl})
        if s != 'OTHER':
            c = cur.get(s)
            if c is None:
                cur[s] = [H[k], L[k], k, k]
            else:
                if H[k] > c[0]:
                    c[0], c[2] = (H[k], k)
                if L[k] < c[1]:
                    c[1], c[3] = (L[k], k)
        if T[k].hour >= 18 and (k == 0 or T[k - 1].hour < 18 or (T[k] - T[k - 1]).total_seconds() > 3600):
            if dh is not None:
                out.append({'p': dh[0], 'side': 1, 'kind': 'pd', 'k0': k, 'src': dh[2]})
                out.append({'p': dh[1], 'side': -1, 'kind': 'pd', 'k0': k, 'src': dh[3]})
            dh = [H[k], L[k], k, k]
        elif dh is not None:
            if H[k] > dh[0]:
                dh[0], dh[2] = (H[k], k)
            if L[k] < dh[1]:
                dh[1], dh[3] = (L[k], k)
    out.sort(key=lambda q: q['k0'])
    for q in out:
        q['kt'] = None
    hh, lh, i = ([], [], 0)
    for k in range(len(T)):
        while i < len(out) and out[i]['k0'] <= k:
            q = out[i]
            heapq.heappush(hh, (q['p'], i)) if q['side'] > 0 else heapq.heappush(lh, (-q['p'], i))
            i += 1
        while hh and hh[0][0] < H[k]:
            out[heapq.heappop(hh)[1]]['kt'] = k
        while lh and -lh[0][0] > L[k]:
            out[heapq.heappop(lh)[1]]['kt'] = k
    return out

def setups(T, O, H, L, C, X, tf: int, plist, strict_box: bool=True) -> List[dict]:
    import bisect
    sw_h, sw_l = fractals(X['h'], X['l'], 2)
    by_side = {1: [q for q in plist if q['side'] > 0], -1: [q for q in plist if q['side'] < 0]}
    k0s = {sd: [q['k0'] for q in v] for sd, v in by_side.items()}
    boxes = []
    for j in range(len(X['c'])):
        b = box_at(X, j)
        if b is not None:
            boxes.append((X['av'][j], b[0], b[1], j, b[3]))
    out = []
    for r, lows, highs in ((1, sw_l, sw_h), (-1, sw_h, sw_l)):
        hi_idx = 0
        for m, p2, cj in lows:
            if cj >= len(X['av']):
                continue
            while hi_idx < len(highs) and highs[hi_idx][0] < m:
                hi_idx += 1
            if hi_idx == 0:
                continue
            m1, p1, _ = highs[hi_idx - 1]
            a = X['atr'][m]
            if a is None or not 0.75 * a <= abs(p1 - p2) <= 8 * a or r * (p1 - p2) <= 0:
                continue
            k0 = X['av'][cj]
            ext_bar = min(range(X['s'][m], X['e'][m] + 1), key=lambda i: L[i] if r > 0 else -H[i])
            org_bar = max(range(X['s'][m1], X['e'][m1] + 1), key=lambda i: H[i] if r > 0 else -L[i])
            closes = X['c'][m:cj + 1]
            swept = []
            cand = by_side[-r]
            for qi in range(bisect.bisect_left(k0s[-r], org_bar - 2880), bisect.bisect_right(k0s[-r], org_bar)):
                q = cand[qi]
                if q['kt'] is not None and q['kt'] < org_bar:
                    continue
                if r * (p2 - q['p']) < 0 and any((r * (c - q['p']) > 0 for c in closes)):
                    swept.append(q)
            box = None
            for bk, blo, bhi, bj, bn in reversed(boxes):
                if bk <= org_bar:
                    box = (blo, bhi, bk, bn)
                    break
            box_swept = box is not None and r * (p2 - (box[0] if r > 0 else box[1])) < 0 and any((r * (c - (box[0] if r > 0 else box[1])) > 0 for c in closes)) and (r * (p1 - (box[0] if r > 0 else box[1])) >= 0)
            if strict_box and (not box_swept):
                continue
            if not strict_box and (not swept) and (not box_swept):
                continue
            kinds = sorted({q['kind'] for q in swept} | ({'box'} if box_swept else set()))
            out.append({'r': r, 'p1': p1, 'p2': p2, 'org': org_bar, 'ext': ext_bar, 'k0': k0, 'tf': tf, 'kinds': kinds, 'box': box if box_swept else None, 'a_htf': a, 'id': f'{tf}:{r}:{ext_bar}'})
    out.sort(key=lambda s: (s['k0'], s['ext']))
    return out

class PDArrays:

    def __init__(self, O, H, L, C, A, piv_w: int=3):
        self.O, self.H, self.L, self.C, self.A, self.w = (O, H, L, C, A, piv_w)
        self.arr: List[dict] = []

    def _add(self, kind, pol, lo, hi, k, disp):
        if hi > lo:
            self.arr.append({'kind': kind, 'pol': pol, 'lo': lo, 'hi': hi, 'k': k, 'dead': False, 'ret': 0, 'disp': disp})

    def step(self, k):
        O, H, L, C, a, w = (self.O, self.H, self.L, self.C, self.A[k], self.w)
        flips = []
        for z in self.arr:
            if z['dead']:
                continue
            p = z['pol']
            if C[k] < z['lo'] if p > 0 else C[k] > z['hi']:
                z['dead'] = True
                if z['kind'] == 'F':
                    flips.append((-p, z['lo'], z['hi']))
            elif k > z['k'] and (L[k] <= z['hi'] if p > 0 else H[k] >= z['lo']):
                z['ret'] += 1
        for p, lo, hi in flips:
            self._add('I', p, lo, hi, k, 0.0)
        if a is None or k < 2 * w + 1:
            return
        for p, lo, hi in ((1, H[k - 2], L[k]), (-1, H[k], L[k - 2])):
            if hi - lo >= 0.1 * a:
                self._add('F', p, lo, hi, k, abs(C[k - 1] - O[k - 1]) / a)
        body = C[k] - O[k]
        if abs(body) >= 1.2 * a:
            r = 1 if body > 0 else -1
            for j in (k - 1, k - 2, k - 3):
                if r * (C[j] - O[j]) < 0:
                    if r * (C[k] - (H[j] if r > 0 else L[j])) > 0:
                        self._add('O', r, L[j], H[j], k, abs(body) / a)
                    break
        p = k - w
        if all((L[p] < L[p + i] for i in range(1, w + 1))) and all((L[p] <= L[p - i] for i in range(1, w + 1))):
            rg = H[p] - L[p]
            if rg > 0 and min(O[p], C[p]) - L[p] >= 0.5 * rg:
                self._add('R', 1, L[p], min(O[p], C[p]), k, 0.0)
        if all((H[p] > H[p + i] for i in range(1, w + 1))) and all((H[p] >= H[p - i] for i in range(1, w + 1))):
            rg = H[p] - L[p]
            if rg > 0 and H[p] - max(O[p], C[p]) >= 0.5 * rg:
                self._add('R', -1, max(O[p], C[p]), H[p], k, 0.0)
        if len(self.arr) > 120:
            self.arr = [z for z in self.arr if not z['dead'] and k - z['k'] < 1380][-80:]

    def newest(self, pol, kinds, since):
        for z in reversed(self.arr):
            if z['k'] < since:
                return None
            if not z['dead'] and z['pol'] == pol and (z['kind'] in kinds):
                return z
        return None

    def overlapping(self, pol, lo, hi, kinds):
        for z in reversed(self.arr):
            if not z['dead'] and z['pol'] == pol and (z['kind'] in kinds) and (z['lo'] <= hi) and (lo <= z['hi']):
                return z
        return None

def cvd_series(T, bars) -> Optional[Dict[str, list]]:
    if 'bv' not in bars:
        return None
    BV, SV, V = (bars['bv'], bars['sv'], bars['v'])
    BT, ST = (bars.get('bt'), bars.get('st'))
    n = len(T)
    ses, cc, rol, cvol, cct, sid = ([0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n, [0] * n)
    s = c = vol = ct = 0.0
    sd = 0
    for k in range(n):
        d = (BV[k] or 0.0) - (SV[k] or 0.0)
        if k and (T[k].hour >= 18 and T[k - 1].hour < 18 or (T[k] - T[k - 1]).total_seconds() > 3600):
            s, sd = (0.0, sd + 1)
        s += d
        c += d
        vol += V[k] or 0.0
        if BT is not None:
            ct += (BT[k] or 0.0) - (ST[k] or 0.0)
        ses[k], cc[k], cvol[k], cct[k], sid[k] = (s, c, vol, ct, sd)
        rol[k] = c - (cc[k - 60] if k >= 60 else 0.0)
    return {'ses': ses, 'cc': cc, 'rol': rol, 'cvol': cvol, 'cct': cct, 'sid': sid, 'has_tick_rule': BT is not None}

def divergence(F, r: int, x: int, e: int, method: str='swg') -> bool:
    if F is None or e < 0 or x <= e:
        return False
    if method == 'ses':
        return F['sid'][x] == F['sid'][e] and r * (F['ses'][x] - F['ses'][e]) > 0
    if method == 'rol':
        return r * (F['rol'][x] - F['rol'][e]) > 0
    if method == 'nrm':
        v = F['cvol'][x] - F['cvol'][e]
        return v > 0 and r * (F['cc'][x] - F['cc'][e]) / v >= 0.05
    if method == 'tk':
        return F['has_tick_rule'] and r * (F['cct'][x] - F['cct'][e]) > 0
    return r * (F['cc'][x] - F['cc'][e]) > 0

def hidden_divergence(F, r: int, x: int, e: int) -> bool:
    return F is not None and 0 <= e < x and (r * (F['cc'][x] - F['cc'][e]) < 0)


# merged from amd/ext.py
import math
from typing import Any, Dict, List, Optional
from ote_strategy import Trade
RTH_OPEN, LAST = (9 * 60 + 30, 15 * 60 + 59)

def _mod(t) -> int:
    return t.hour * 60 + t.minute

class _Sim:

    def __init__(self, ex):
        self.ex, self.pos, self.closed = (ex, None, [])

    def enter(self, k, t, side, px, stop, tp):
        tick = self.ex.tick
        self.pos = Trade(side=side, qty=1.0, entry_bar=k, entry_time=t, entry=px + side * tick * self.ex.stop_slip_ticks, init_stop=stop if stop is not None else px, tp2=tp if tp is not None else math.nan)
        self.pos._stop, self.pos._tp = (stop, tp)

    def bar(self, k, t, o, h, l, c, first=False):
        p = self.pos
        if p is None:
            return
        tick, slip = (self.ex.tick, self.ex.stop_slip_ticks * self.ex.tick)
        thr = self.ex.limit_through_ticks * tick
        s, tp = (p._stop, p._tp)
        p.mae_points = max(p.mae_points, p.entry - l if p.side > 0 else h - p.entry)
        if s is not None:
            if p.side > 0 and l <= s:
                return self._close(k, t, (min(o, s) if not first else s) - slip, 'STOP', slip)
            if p.side < 0 and h >= s:
                return self._close(k, t, (max(o, s) if not first else s) + slip, 'STOP', slip)
        p.mfe_points = max(p.mfe_points, h - p.entry if p.side > 0 else p.entry - l)
        if tp is not None:
            if p.side > 0 and h >= tp + thr:
                return self._close(k, t, max(tp, o) if not first else tp, 'TP', 0.0)
            if p.side < 0 and l <= tp - thr:
                return self._close(k, t, min(tp, o) if not first else tp, 'TP', 0.0)

    def market_exit(self, k, t, px, kind):
        if self.pos is not None:
            slip = self.ex.stop_slip_ticks * self.ex.tick
            self._close(k, t, px - self.pos.side * slip, kind, slip)

    def _close(self, k, t, px, kind, slip):
        p = self.pos
        p.exit_bar, p.exit_time, p.exit, p.reason = (k, t, px, kind)
        pv = self.ex.point_value
        p.gross = p.side * (px - p.entry) * pv
        p.commission = 2 * self.ex.commission_per_side
        p.slippage_usd = slip * pv
        p.net = p.gross - p.commission
        risk = abs(p.entry - p.init_stop)
        p.risk_usd = risk * pv
        p.r_multiple = p.side * (px - p.entry) / risk if risk > 0 else 0.0
        p.meta = getattr(p, 'meta', {})
        self.closed.append(p)
        self.pos = None

def _days(T, lo, hi):
    out, cur = ([], None)
    for k in range(lo, hi):
        m = _mod(T[k])
        if RTH_OPEN <= m <= LAST:
            d = T[k].date()
            if cur is None or cur[0] != d:
                if cur is not None:
                    out.append(cur)
                cur = [d, k, k]
            else:
                cur[2] = k
    if cur is not None:
        out.append(cur)
    return [c for c in out if _mod(T[c[1]]) == RTH_OPEN and _mod(T[c[2]]) >= LAST - 1]

def run_orb(bars, ex, lo, hi, m=5, brk=False, k_tp=10.0):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    sim, tick = (_Sim(ex), ex.tick)
    diag = {'days': 0, 'doji': 0, 'no_break': 0, 'tiny': 0}
    for d, a, b in _days(T, lo, hi):
        diag['days'] += 1
        e = a
        while e <= b and _mod(T[e]) < RTH_OPEN + m:
            e += 1
        if e > b:
            continue
        ro, rh, rl, rc = (O[a], max(H[a:e]), min(L[a:e]), C[e - 1])
        cost_pts = 2 * ex.commission_per_side / ex.point_value + 2 * ex.stop_slip_ticks * tick
        if not brk:
            side = 1 if rc > ro else -1 if rc < ro else 0
            if side == 0:
                diag['doji'] += 1
                continue
            stop = rl if side > 0 else rh
            risk = side * (O[e] - stop)
            if risk < 2 * cost_pts:
                diag['tiny'] += 1
                continue
            sim.enter(e, T[e], side, O[e], stop, O[e] + side * k_tp * risk)
            start = e
        else:
            start, side = (None, 0)
            for k in range(e, b + 1):
                if H[k] >= rh + tick:
                    side, px = (1, max(O[k], rh + tick))
                elif L[k] <= rl - tick:
                    side, px = (-1, min(O[k], rl - tick))
                if side:
                    rng = rh - rl
                    if rng < 2 * cost_pts:
                        diag['tiny'] += 1
                        side = 0
                        break
                    sim.enter(k, T[k], side, px, rl if side > 0 else rh, px + side * k_tp * rng)
                    start = k
                    break
            if start is None:
                diag['no_break'] += 1 if not side else 0
                continue
        for k in range(start, b + 1):
            if sim.pos is None:
                break
            if k == start and (not brk):
                sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
            elif k == start:
                p = sim.pos
                sim.bar(k, T[k], p.entry, H[k], L[k], C[k], first=True)
            else:
                sim.bar(k, T[k], O[k], H[k], L[k], C[k])
            if sim.pos is not None and k == b:
                sim.market_exit(k, T[k], C[k], 'EOD')
    return (sim.closed, diag)

def run_noise(bars, ex, lo, hi, protective=False, look=14):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {'days': 0, 'signals': 0, 'reversals': 0}
    days = _days(T, 0, hi)
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in days:
        op = O[a]
        moves = {}
        for k in range(a, b + 1):
            moves[_mod(T[k]) + 1] = abs(C[k] / op - 1.0)
        trade = a >= lo and len(hist) >= look and (prev_close is not None)
        if trade:
            diag['days'] += 1
            sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-look:])) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending = None
            for k in range(a, b + 1):
                if pending is not None:
                    side = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], 'REV' if side else 'TRAIL')
                    if side and sim.pos is None:
                        ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                        sim.enter(k, T[k], side, O[k], (ub if side > 0 else lb) if protective else None, None)
                        sim.pos.init_stop = ub if side > 0 else lb
                    pending = None
                    if sim.pos is not None:
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                elif sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                tp_ = (H[k] + L[k] + C[k]) / 3.0
                pv_cum += tp_ * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                mm = _mod(T[k]) + 1
                if k == b:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], C[k], 'EOD')
                    break
                if mm % 30 == 0 and 10 * 60 <= mm <= 15 * 60 + 30:
                    s_now = sig.get(mm, 0.0)
                    ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                    c = C[k]
                    want = 1 if c > ub else -1 if c < lb else 0
                    if sim.pos is not None:
                        p = sim.pos
                        trail = max(ub, vwap) if p.side > 0 else min(lb, vwap)
                        if protective:
                            p._stop = max(p._stop, trail) if p.side > 0 else min(p._stop, trail)
                        if want == -p.side:
                            pending = want
                            diag['reversals'] += 1
                        elif p.side * (c - trail) < 0:
                            pending = 0
                    elif want:
                        pending = want
                        diag['signals'] += 1
        hist.append(moves)
        prev_close = C[b]
    return (sim.closed, diag)

def run_chuk(bars, ex, lo, hi, look=14, flat_at=15 * 60 + 55):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {'days': 0, 'signals': 0, 'stop_moves': 0}
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and (prev_close is not None):
            diag['days'] += 1
            sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-look:])) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending, next_stop = (None, None)
            for k in range(a, b + 1):
                mm_open = _mod(T[k])
                if mm_open >= flat_at:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], O[k], 'EOD')
                    break
                if pending is not None:
                    side, st0 = pending
                    if sim.pos is not None and sim.pos.side != side:
                        sim.market_exit(k, T[k], O[k], 'REV')
                    if sim.pos is None:
                        sim.enter(k, T[k], side, O[k], st0, None)
                        sim.pos.init_stop = st0
                        sim.bar(k, T[k], O[k], H[k], L[k], C[k], first=True)
                    pending = None
                elif sim.pos is not None:
                    if next_stop is not None:
                        p = sim.pos
                        if p.side * (next_stop - p._stop) > 0:
                            p._stop = next_stop
                            diag['stop_moves'] += 1
                        next_stop = None
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                mm = mm_open + 1
                s_now = sig.get(mm, 0.0)
                ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                if sim.pos is not None and mm % 5 == 0:
                    next_stop = max(ub, vwap) if sim.pos.side > 0 else min(lb, vwap)
                if mm % 30 == 0 and 10 * 60 <= mm <= 15 * 60 + 30:
                    c = C[k]
                    want = 1 if c > ub and c > vwap else -1 if c < lb and c < vwap else 0
                    if want and (sim.pos is None or sim.pos.side != want):
                        pending = (want, max(ub, vwap) if want > 0 else min(lb, vwap))
                        diag['signals'] += 1
        hist.append(moves)
        prev_close = C[b]
    return (sim.closed, diag)

def run_noise_v(bars, ex, lo, hi, look=14):
    T, O, H, L, C = (bars['t'], bars['o'], bars['h'], bars['l'], bars['c'])
    V = bars.get('v') or [1.0] * len(C)
    sim = _Sim(ex)
    diag = {'days': 0, 'signals': 0}
    hist: List[Dict[int, float]] = []
    prev_close = None
    for d, a, b in _days(T, 0, hi):
        op = O[a]
        moves = {_mod(T[k]) + 1: abs(C[k] / op - 1.0) for k in range(a, b + 1)}
        if a >= lo and len(hist) >= look and (prev_close is not None):
            diag['days'] += 1
            sig = {mm: sum((hh.get(mm, 0.0) for hh in hist[-look:])) / look for mm in moves}
            pv_cum = vol_cum = 0.0
            pending = None
            for k in range(a, b + 1):
                if pending is not None:
                    want = pending
                    if sim.pos is not None and sim.pos.side != want:
                        sim.market_exit(k, T[k], O[k], 'SIG')
                    if want and sim.pos is None:
                        sim.enter(k, T[k], want, O[k], None, None)
                        sim.pos.init_stop = O[k] - want * max(1.0, abs(O[k] - op))
                    pending = None
                if sim.pos is not None:
                    sim.bar(k, T[k], O[k], H[k], L[k], C[k])
                pv_cum += (H[k] + L[k] + C[k]) / 3.0 * (V[k] or 0.0)
                vol_cum += V[k] or 0.0
                vwap = pv_cum / vol_cum if vol_cum > 0 else C[k]
                if k == b:
                    if sim.pos is not None:
                        sim.market_exit(k, T[k], C[k], 'EOD')
                    break
                mm = _mod(T[k]) + 1
                if mm % 30 == 0 and 10 * 60 <= mm:
                    s_now = sig.get(mm, 0.0)
                    ub, lb = (max(op, prev_close) * (1 + s_now), min(op, prev_close) * (1 - s_now))
                    c = C[k]
                    want = 1 if c > ub and c > vwap else -1 if c < lb and c < vwap else 0
                    cur = sim.pos.side if sim.pos is not None else 0
                    if want != cur:
                        pending = want
                        diag['signals'] += int(want != 0)
        hist.append(moves)
        prev_close = C[b]
    return (sim.closed, diag)

def execution_x(sc: str):
    from ote_strategy import Execution
    if sc in ('C', 'P'):
        return Execution(name=f'EXT_{sc}', path='conservative', sizing='fixed1', tick=0.25, point_value=2.0, commission_per_side=1.0, stop_slip_ticks=0 if sc == 'C' else 4, limit_through_ticks=0)
    from amd_model import execution
    return execution(sc)

def parse(item: str) -> Dict[str, Any]:
    body = item[2:] if item.startswith('X:') else item
    parts = body.split(':')
    name = parts[0]
    if name.startswith('ORBB'):
        return {'kind': 'orb', 'm': int(name[4:]), 'brk': True, 'k': float(parts[1]) if len(parts) > 1 else 10.0}
    if name.startswith('ORB'):
        return {'kind': 'orb', 'm': int(name[3:]), 'brk': False, 'k': 10.0}
    if name == 'NOISE':
        if len(parts) > 1 and parts[1] == 'V':
            return {'kind': 'noise_v'}
        return {'kind': 'noise', 'prot': len(parts) > 1 and parts[1] == 'S'}
    if name == 'CHUK':
        return {'kind': 'chuk'}
    raise ValueError(f'unknown external strategy {item}')

def run(bars, ex, window, cfg):
    T = bars['t']
    lo = 0
    hi = len(T)
    if window is not None:
        lo = next((k for k, t in enumerate(T) if t >= window[0]), len(T))
        hi = next((k for k, t in enumerate(T) if t >= window[1]), len(T))
    if cfg['kind'] == 'orb':
        tr, dg = run_orb(bars, ex, lo, hi, cfg['m'], cfg['brk'], cfg['k'])
    elif cfg['kind'] == 'chuk':
        tr, dg = run_chuk(bars, ex, lo, hi)
    elif cfg['kind'] == 'noise_v':
        tr, dg = run_noise_v(bars, ex, lo, hi)
    else:
        tr, dg = run_noise(bars, ex, lo, hi, cfg['prot'])
    eq_c, eq_l, realized, j = ([], [], 0.0, 0)
    tr_sorted = sorted(tr, key=lambda x: x.exit_bar)
    for k in range(len(T)):
        while j < len(tr_sorted) and tr_sorted[j].exit_bar <= k:
            realized += tr_sorted[j].net
            j += 1
        eq_c.append(realized)
        eq_l.append(realized)
    return {'trades': tr, 'open': None, 'eq_close': eq_c, 'eq_low': eq_l, 'diag': dg, 'settings': {}, 'execution': {'name': ex.name}}

class XJob:

    def __init__(self, item: str):
        from ote_replay import PeriodAccumulator
        spec, _, sc = item.partition('@')
        self.cfg, self.sc = (parse(spec), sc or 'B')
        self.name = item if '@' in item else f'{item}@{self.sc}'
        self.ex, self.acc = (execution_x(self.sc), PeriodAccumulator())

    def segment(self, bars, seg, lo, hi, st, bar_at):
        from ote_replay import window
        w = window(seg, lo, hi)
        if w is not None:
            self.acc.add(run(bars, self.ex, w, self.cfg), bars['t'], w[0], w[1], seg['symbol'])

    def result(self, hold_start):
        from amd_model import summary, _diag, ACCOUNT
        from amd_v2 import eval_sim, DG_KEEP
        res, times = self.acc.result()
        tr = res['trades']
        out = summary(res, times)
        for x in tr:
            rk = abs(x.entry - x.init_stop) or 0.25
            x.mfe_r, x.post_r, x.hold = (x.mfe_points / rk, 0.0, x.exit_bar - x.entry_bar)
        grp: Dict[str, list] = {}
        for x in tr:
            for g in (f'ex_{x.reason}', f"dir_{('L' if x.side > 0 else 'S')}"):
                e = grp.setdefault(g, [0, 0.0, 0])
                e[0] += 1
                e[1] = round(e[1] + x.net, 2)
                e[2] += int(x.net > 0)
        wins = [x.net for x in tr if x.net > 0]
        loss = [x.net for x in tr if x.net <= 0]
        top = sorted(tr, key=lambda x: -x.net)[:5]
        out.update(aw=round(sum(wins) / len(wins), 2) if wins else None, al=round(sum(loss) / len(loss), 2) if loss else None, rr_real=round(sum((x.r_multiple for x in tr)) / len(tr), 3) if tr else None, diag=res['diag'], by=grp, wk_pct=round(out['wk_avg'] / ACCOUNT * 100, 3) if out.get('wk_avg') is not None else None, stop_pts=round(sum((abs(x.entry - x.init_stop) for x in tr)) / len(tr), 2) if tr else None, gexp=round(sum((x.gross for x in tr)) / len(tr), 2) if tr else None, top=[[str(x.entry_time)[:16].replace(' ', 'T'), 'L' if x.side > 0 else 'S', round(x.net, 2), round(x.r_multiple, 1), x.reason] for x in top], ev=eval_sim(tr, times), dg={k: v for k, v in _diag(sorted(tr, key=lambda x: str(x.exit_time)), self.ex.tick).items() if k in DG_KEEP})
        out['evk'] = {k: {pl: [e[pl]['pass'], e[pl]['breach']] for pl in ('builder_strict', 'builder_eod', 'rapid')} for k, e in ((k, eval_sim(tr, times, scale=k)) for k in (2, 3, 5)) if e}
        nd = res['diag'].get('days') if isinstance(res.get('diag'), dict) else None
        if nd:
            out['per_day'] = round(sum((x.net for x in tr)) / nd, 2)
        for k in ('exits', 'span'):
            out.pop(k, None)
        return out
