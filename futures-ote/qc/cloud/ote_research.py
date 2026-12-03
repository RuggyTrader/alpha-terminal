"""Pre-registered OTE improvement research (MNQ, 1-minute). Registered 2026-11-30 BEFORE any multi-year result was seen.

Every variant is Configuration A plus ONE documented change (or a combination fixed in advance), so each improvement is
measured against the locked baseline on the same data. Configuration A itself is never edited: variants are built from
Settings() defaults (checked by ote_engine.locked) with explicit overrides, and from an optional Ext passed to run().

Feature definitions (long setup shown; shorts mirror). Only bars at or before the decision bar are used, and a swing
pivot counts only after it is confirmed (swing_len bars later), so nothing looks ahead.
  sweep   liquidity sweep: the leg origin traded through a confirmed swing low that was already known before the origin bar
          (pivot confirmed no later than the origin bar, within `look` bars), and a close back above that low came within
          3 bars of the origin (wick through, then reclaim).
  mss     market-structure shift: some close inside the leg (origin .. leg end) is above the last confirmed swing high that
          preceded the origin (within `look` bars).
  disp    displacement: a candle inside the leg has a body >= x * ATR(14).
  legfvg  the leg itself left a fair-value gap (low[j] > high[j-2]) of >= 0.1 ATR (displacement with imbalance).
  fvgote  an FVG of the setup's side overlaps the OTE zone (0.618 .. 0.786); stricter than "any PD array".
  pdcover a PD array of the setup's side covers the limit-entry price itself.
  min_rr  reward-to-risk to TP2 at placement >= x (prices before tick rounding). Not used by any variant: with
          Configuration A's TP2 (0.25) and stop (origin + 0.1 ATR) reward:risk is always ~1.4-1.54, so a minimum of 1.5
          or 2.0 removed (almost) every order on synthetic data. Reward:risk is studied through TP and stop placement
          instead (RR1-RR4). This change was made on synthetic data only, before any market data was run.
  rth     orders are only placed (kept live) while it is 09:30-15:59 New York time; open positions are not flattened.

Order flow labelling: 1-minute trade bars have no aggressor side. Round-3 "OE" variants use a candle close-location
ESTIMATE of delta (volume * (2c - h - l) / (h - l)); they are not order flow and are reported as estimates. Genuine
order flow needs tick trades classified against the prevailing exchange quote (quote rule), itself an estimate of
the aggressor unless the exchange supplies an aggressor flag.

Selection rule (fixed now; applied to development results only, then a short list goes ONCE to the sealed holdout):
  a variant qualifies if, in the development period under C2_base, net profit > 0, profit factor >= 1.05, the weekly
  t-statistic >= 2.0, at least 60% of calendar years are positive, and it is still net-positive under C3_conservative.
  At most 3 qualifiers (highest weekly t first) go to the holdout. If none qualifies, the 2 highest weekly t-statistics go
  to the holdout for information only and are labelled as having failed the rule.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from ote_research_features import (_in_rth, sweep, mss, displacement, leg_fvg, pd_covers, feats, pd_day, _prior_swing, ict_exhaustion, vwap_discount, band_discount, of_impulse, of_pullback, of_divergence, of_absorption, tfeats, tf_impulse, tf_divergence, tf_absorption, tf_book, tf_pressure,
                                tf_sweep_div, tf_imbalance, tf_absorb_swing, tf_failed_aggr, tf_exhaust_disp, standalone_run)  # noqa: F401

@dataclass(frozen=True)
class Ext:
    entry_ratio: float = 0.705
    tp_r: Optional[float] = None
    sweep: bool = False
    mss: bool = False
    disp: Optional[float] = None
    legfvg: bool = False
    fvgote: bool = False
    pdcover: bool = False
    min_rr: Optional[float] = None
    rth: bool = False
    look: int = 120
    # ---- round 3: STDV (standard deviation) --------------------------------------------------------------------
    ict_exh: Optional[float] = None    # origin reached the -k STDV projection of the prior opposing swing
    vwap_z: Optional[float] = None     # limit entry at least k session-VWAP standard deviations on the discount side
    band_z: Optional[float] = None     # limit entry beyond the 60-bar mean -/+ k * stdev(close, 60)
    tp_vwap: bool = False              # TP2 at the session VWAP (mean reversion)
    sl_sd: Optional[float] = None      # stop = entry -/+ k * stdev(close, 60)          (dynamic STDV stop)
    tp_sd: Optional[float] = None      # TP2  = entry +/- k * stdev(close, 60)          (dynamic STDV target)
    # ---- round 3: order flow ESTIMATED from 1-minute candles (NOT exchange aggressor data; see module docstring) --
    of_impulse: Optional[float] = None  # est. delta over the impulse leg >= x * leg volume, in the leg's direction
    of_div: bool = False               # est. CVD divergence at the origin versus the prior swing (same session)
    of_absorb: bool = False            # absorption at the origin: volume >= 2x its 20-bar mean and close back in the upper half
    of_div_or_absorb: bool = False     # either of the two above
    of_pullback: Optional[float] = None  # |est. delta of the pullback| <= x * |est. delta of the impulse|
    # ---- round 4: GENUINE order flow from exchange ticks (qc/main.py data=tick; quote-rule classified aggressor) --
    tf_impulse: Optional[float] = None  # tick delta over the impulse leg >= x * leg volume, in the leg's direction
    tf_div: bool = False               # tick CVD divergence at the origin versus the prior swing (same session)
    tf_absorb: bool = False            # origin bar(s): aggressive selling >= 20% of volume (long) yet close in the upper half
    tf_div_or_absorb: bool = False
    tf_book: Optional[float] = None    # mean top-of-book bid share qb/(qb+qa) over the last 5 bars >= x (long; <= 1-x short)
    tf_press: bool = False             # tick delta of the last 5 bars is in the trade's direction
    # ---- round 5: more GENUINE tick order flow, and standalone order-flow entries (control, no OTE) ---------------
    tf_sweep_div: bool = False         # CVD divergence at a liquidity sweep
    tf_imb: Optional[float] = None     # bid/ask delta imbalance of the last 3 bars >= x of volume, in the trade's direction
    tf_absorb_swing: bool = False      # absorption at the swing extreme (origin +-1 bar)
    tf_failed: bool = False            # failed aggressive selling (long) / buying (short) around the origin
    tf_exh_disp: bool = False          # order-flow exhaustion into the origin, then a displacement candle in the leg
    standalone: Optional[str] = None   # "ofx_sweep" | "ofx_failed" | "ofx_absorb": order-flow entries WITHOUT OTE
    sa_r: float = 1.5                  # standalone target in R

    def levels(self, x: Dict[str, Any], sl: float, tp: float) -> Tuple[float, float]:
        d, ep = x["d"], x["ep"]
        if self.sl_sd is not None or self.tp_sd is not None or self.tp_vwap:
            f = feats(x)
            sd = f["sd60"][x["k"]]
            if self.sl_sd is not None and sd:
                sl = ep - d * self.sl_sd * sd
            if self.tp_sd is not None and sd:
                tp = ep + d * self.tp_sd * sd
            if self.tp_vwap and f["vwap"][x["k"]] is not None:
                tp = f["vwap"][x["k"]]
        if self.tp_r:
            tp = ep + d * self.tp_r * abs(ep - sl)
        return sl, tp

    def admit(self, x: Dict[str, Any]) -> bool:
        if self.min_rr is not None:
            risk = abs(x["ep"] - x["sl"])
            if risk <= 0 or abs(x["tp"] - x["ep"]) / risk < self.min_rr:
                return False
        if self.rth and not _in_rth(x["t"][x["k"]]):
            return False
        if self.fvgote and not x["fvg"]:
            return False
        if self.pdcover and not pd_covers(x):
            return False
        if self.disp is not None and not displacement(x, self.disp):
            return False
        if self.legfvg and not leg_fvg(x):
            return False
        if self.mss and not mss(x, self.look):
            return False
        if self.sweep and not sweep(x, self.look):
            return False
        if self.ict_exh is not None and not ict_exhaustion(x, self.ict_exh, self.look):
            return False
        if self.vwap_z is not None and not vwap_discount(x, self.vwap_z):
            return False
        if self.band_z is not None and not band_discount(x, self.band_z):
            return False
        if self.of_impulse is not None and not of_impulse(x, self.of_impulse):
            return False
        if self.of_div and not of_divergence(x, self.look):
            return False
        if self.of_absorb and not of_absorption(x):
            return False
        if self.of_div_or_absorb and not (of_divergence(x, self.look) or of_absorption(x)):
            return False
        if self.of_pullback is not None and not of_pullback(x, self.of_pullback):
            return False
        if self.tf_impulse is not None and not tf_impulse(x, self.tf_impulse):
            return False
        if self.tf_div and not tf_divergence(x, self.look):
            return False
        if self.tf_absorb and not tf_absorption(x):
            return False
        if self.tf_div_or_absorb and not (tf_divergence(x, self.look) or tf_absorption(x)):
            return False
        if self.tf_book is not None and not tf_book(x, self.tf_book):
            return False
        if self.tf_press and not tf_pressure(x):
            return False
        if self.tf_sweep_div and not tf_sweep_div(x, self.look):
            return False
        if self.tf_imb is not None and not tf_imbalance(x, self.tf_imb):
            return False
        if self.tf_absorb_swing and not tf_absorb_swing(x):
            return False
        if self.tf_failed and not tf_failed_aggr(x):
            return False
        if self.tf_exh_disp and not tf_exhaust_disp(x):
            return False
        return True


# ---------------------------------------------------------------------------------------------------- pre-registered variants
# id: (group, description, Settings overrides, Ext kwargs or None). "A" is Configuration A (no overrides, no Ext).
VARIANTS: List[Tuple[str, str, str, Dict[str, Any], Optional[Dict[str, Any]]]] = [
    ("A", "baseline", "Configuration A (locked)", {}, None),
    ("EQ1", "entry", "limit entry at 0.618", {}, dict(entry_ratio=0.618)),
    ("EQ2", "entry", "limit entry at 0.786", {}, dict(entry_ratio=0.786)),
    ("EQ3", "entry", "setup expires after 16 bars (A: 32)", {"max_age": 16}, None),
    ("LS1", "sweep", "leg origin swept a prior swing (120-bar look-back)", {}, dict(sweep=True)),
    ("LS2", "sweep", "leg origin swept a prior swing (480-bar look-back)", {}, dict(sweep=True, look=480)),
    ("MS1", "structure", "market-structure shift: close beyond the last opposing swing", {}, dict(mss=True)),
    ("MS2", "structure", "sweep + market-structure shift", {}, dict(sweep=True, mss=True)),
    ("DP1", "displacement", "leg has a candle body >= 1.5 ATR", {}, dict(disp=1.5)),
    ("DP2", "displacement", "leg left a fair-value gap", {}, dict(legfvg=True)),
    ("DP3", "displacement", "minimum leg 5.0 ATR (A: 3.5)", {"min_leg_atr": 5.0}, None),
    ("PD1", "pd_quality", "minimum confluence 2 (A: 1)", {"min_score": 2}, None),
    ("PD2", "pd_quality", "an FVG must overlap the OTE zone", {}, dict(fvgote=True)),
    ("PD3", "pd_quality", "a PD array must cover the entry price", {}, dict(pdcover=True)),
    ("RR1", "reward_risk", "TP2 at the -0.27 extension (A: 0.25 retracement)", {"tp2_ext": -0.27}, None),
    ("RR2", "reward_risk", "stop beyond 0.786 instead of the swing origin", {"sl_mode": "Beyond 0.786"}, None),
    ("RR3", "reward_risk", "TP2 at the swing extreme (tp2_ext 0.0)", {"tp2_ext": 0.0}, None),
    ("RR4", "reward_risk", "TP2 at a fixed 2R", {}, dict(tp_r=2.0)),
    ("MG1", "management", "no trailing stop (break-even only)", {"use_trail": False}, None),
    ("MG2", "management", "trailing starts at 0.5 of the way to TP2 (A: 0.05)", {"trail_frac": 0.5}, None),
    ("MG3", "management", "no break-even, no trailing (pure bracket)", {"use_be": False, "use_trail": False}, None),
    ("SE1", "session", "orders only 09:30-15:59 New York", {}, dict(rth=True)),
    ("SE2", "session", "orders only 09:30-15:59 New York, longs only", {"allow_short": False}, dict(rth=True)),
    ("CB1", "combination", "sweep + MSS + leg FVG", {}, dict(sweep=True, mss=True, legfvg=True)),
    ("CB2", "combination", "CB1 + orders only 09:30-15:59 New York", {}, dict(sweep=True, mss=True, legfvg=True, rth=True)),
    ("CB3", "combination", "sweep + MSS + leg FVG, no trailing", {"use_trail": False}, dict(sweep=True, mss=True, legfvg=True)),
]
# Round 2 (registered 2026-11-30 after the round-1 DEVELOPMENT results only; the holdout was still sealed and unseen).
# Round 1 showed ~zero pre-commission edge for every single change; the least-bad changes were: orders only 09:30-15:59
# NY (SE1), longs only (SE2), sweep + MSS (MS2/CB1), no break-even/trailing (MG3: highest PF) and wider targets (RR1).
# Round 2 stacks them. Extra rule for round 2 (it is chosen on development data): a candidate must be net-positive in BOTH
# development halves (2019-2022 and 2023-2025-08) under C2_base, as well as meet the round-1 rule, before the holdout.
VARIANTS += [
    ("P2A", "round2", "RTH + longs only + no BE/trail (SE2 + MG3)", {"allow_short": False, "use_be": False, "use_trail": False}, dict(rth=True)),
    ("P2B", "round2", "RTH + longs only + sweep + MSS (SE2 + MS2)", {"allow_short": False}, dict(rth=True, sweep=True, mss=True)),
    ("P2C", "round2", "RTH + longs only + sweep + MSS + no BE/trail", {"allow_short": False, "use_be": False, "use_trail": False}, dict(rth=True, sweep=True, mss=True)),
    ("P2D", "round2", "RTH + sweep + MSS + leg FVG + no BE/trail, both sides", {"use_be": False, "use_trail": False}, dict(rth=True, sweep=True, mss=True, legfvg=True)),
    ("P2E", "round2", "RTH + longs only + no BE/trail + TP2 at -0.27", {"allow_short": False, "use_be": False, "use_trail": False, "tp2_ext": -0.27}, dict(rth=True)),
    ("P2F", "round2", "RTH + longs only + sweep + MSS + no BE/trail + TP2 at the swing extreme", {"allow_short": False, "use_be": False, "use_trail": False, "tp2_ext": 0.0}, dict(rth=True, sweep=True, mss=True)),
]
# Round 3 (registered 2026-11-30, before any round-3 result): STDV and ESTIMATED order flow, each component alone, then four
# fixed models. Chronological validation inside the development period: train = 2019-05 .. 2022-12, validate = 2023-01 ..
# 2025-08 (summary "split"); the 2025-09 .. 2026-09 holdout was already used once (A, P2E, P2F) and is reported as such.
# Candle-estimated order flow ("OE*") is labelled an ESTIMATE everywhere: 1-minute candles carry no aggressor side.
NOBT = {"use_be": False, "use_trail": False}
VARIANTS += [
    ("SD1", "stdv", "entry confirmation: origin reached the -1 STDV projection of the prior swing (ICT)", {}, dict(ict_exh=1.0)),
    ("SD2", "stdv", "entry confirmation: origin reached the -2 STDV projection of the prior swing (ICT exhaustion)", {}, dict(ict_exh=2.0)),
    ("SD3", "stdv", "entry >= 1 session-VWAP stdev on the discount side (statistical band)", {}, dict(vwap_z=1.0)),
    ("SD4", "stdv", "entry beyond mean60 -/+ 1.5 stdev60 (statistical band)", {}, dict(band_z=1.5)),
    ("SD5", "stdv", "TP2 at the leg's -1 STDV extension, no BE/trail", {**NOBT, "tp2_ext": -1.0}, None),
    ("SD6", "stdv", "TP2 at the leg's -2 STDV extension (exhaustion target), no BE/trail", {**NOBT, "tp2_ext": -2.0}, None),
    ("SD7", "stdv", "dynamic: stop 2 stdev60, TP2 3 stdev60 from entry, no BE/trail", dict(NOBT), dict(sl_sd=2.0, tp_sd=3.0)),
    ("SD8", "stdv", "entry >= 1 VWAP stdev below VWAP, TP2 at the session VWAP, no BE/trail", dict(NOBT), dict(vwap_z=1.0, tp_vwap=True)),
    ("OE1", "orderflow_est", "EST: impulse leg est. delta >= 10% of leg volume in its direction", {}, dict(of_impulse=0.10)),
    ("OE2", "orderflow_est", "EST: CVD divergence at the origin vs the prior swing", {}, dict(of_div=True)),
    ("OE3", "orderflow_est", "EST: absorption at the origin (volume >= 2x, close back in range)", {}, dict(of_absorb=True)),
    ("OE4", "orderflow_est", "EST: pullback est. delta <= 50% of the impulse est. delta", {}, dict(of_pullback=0.5)),
    ("M1", "model", "MODEL 1: original OTE baseline (= Configuration A)", {}, None),
    ("M2", "model", "MODEL 2: OTE + STDV (VWAP 1-stdev discount entry + TP2 at -1 STDV leg extension, no BE/trail)", {**NOBT, "tp2_ext": -1.0}, dict(vwap_z=1.0)),
    ("M3E", "model", "MODEL 3 (EST): OTE + estimated order flow (impulse est. delta >= 10% + divergence or absorption at origin)", {}, dict(of_impulse=0.10, of_div_or_absorb=True)),
    ("M4E", "model", "MODEL 4 (EST): OTE + STDV + estimated order flow (M2 and M3E together)", {**NOBT, "tp2_ext": -1.0}, dict(vwap_z=1.0, of_impulse=0.10, of_div_or_absorb=True)),
]
# Round 4 (registered 2026-11-30, before any tick result): GENUINE order flow from exchange ticks (quote-rule
# classified). Run with qc/main.py data=tick on development-period samples only (tick volume makes the full period
# infeasible on the free tier); the four models are compared on the SAME sample, minute-based ones included.
VARIANTS += [
    ("TF1", "orderflow_tick", "TICK: impulse leg delta >= 10% of leg volume in its direction", {}, dict(tf_impulse=0.10)),
    ("TF2", "orderflow_tick", "TICK: CVD divergence at the origin vs the prior swing", {}, dict(tf_div=True)),
    ("TF3", "orderflow_tick", "TICK: absorption at the origin (aggressive opposite volume >= 20%, close back in range)", {}, dict(tf_absorb=True)),
    ("TF4", "orderflow_tick", "TICK: top-of-book bid share >= 55% over the last 5 bars (bid/ask imbalance)", {}, dict(tf_book=0.55)),
    ("TF5", "orderflow_tick", "TICK: aggressive pressure, last-5-bar delta in the trade's direction", {}, dict(tf_press=True)),
    ("M3T", "model", "MODEL 3 (TICK): OTE + genuine order flow (impulse delta >= 10% + divergence or absorption at origin)", {}, dict(tf_impulse=0.10, tf_div_or_absorb=True)),
    ("M4T", "model", "MODEL 4 (TICK): OTE + STDV + genuine order flow (M2 and M3T together)", {**NOBT, "tp2_ext": -1.0}, dict(vwap_z=1.0, tf_impulse=0.10, tf_div_or_absorb=True)),
]
# Round 5 (registered 2026-11-30, before any round-5 result): more GENUINE tick order flow as OTE confirmation, and
# order flow as a STANDALONE entry signal (control experiment, no OTE). Same tick samples as round 4.
VARIANTS += [
    ("TF7", "orderflow_tick", "TICK: CVD divergence at a liquidity sweep (sweep + reclaim + CVD divergence)", {}, dict(tf_sweep_div=True)),
    ("TF8", "orderflow_tick", "TICK: bid/ask delta imbalance, last 3 bars >= 20% of volume in the trade's direction", {}, dict(tf_imb=0.20)),
    ("TF9", "orderflow_tick", "TICK: absorption at the swing extreme (origin +-1 bar)", {}, dict(tf_absorb_swing=True)),
    ("TF10", "orderflow_tick", "TICK: failed aggressive selling/buying around the origin", {}, dict(tf_failed=True)),
    ("TF11", "orderflow_tick", "TICK: order-flow exhaustion into the origin, then displacement (body >= 1.5 ATR)", {}, dict(tf_exh_disp=True)),
    ("OFX1", "orderflow_only", "CONTROL (no OTE): sweep + tick CVD divergence reversal, 1.5R", {}, dict(standalone="ofx_sweep")),
    ("OFX2", "orderflow_only", "CONTROL (no OTE): failed aggressive selling/buying, 1.5R", {}, dict(standalone="ofx_failed")),
    ("OFX3", "orderflow_only", "CONTROL (no OTE): absorption reversal at a 20-bar extreme, 1.5R", {}, dict(standalone="ofx_absorb")),
    ("OFX1R", "orderflow_only", "CONTROL (no OTE): OFX1, orders only 09:30-15:59 New York", {}, dict(standalone="ofx_sweep", rth=True)),
]
IDS = [v[0] for v in VARIANTS]
# Frozen for the December 2026 Alpha Charts forward check (Pine settings, newest-30-days window).
FROZEN_DEC_2026 = {"A": "Configuration A", "R1": "RTH 09:30-16:00 NY + long-only (sleep 16:00->09:30, shorts off)", "E1": "OTE limit entry 0.618"}


def variant(vid: str):
    """(Settings, Ext or None) for a pre-registered id. Settings() defaults are Configuration A."""
    from ote_strategy import Settings
    for v in VARIANTS:
        if v[0] == vid:
            return Settings(**v[3]), (Ext(**v[4]) if v[4] is not None else None)
    raise ValueError(f"unknown research variant {vid}")


def summary(res: Dict[str, Any], times: List[Any]) -> Dict[str, Any]:
    """Compact research summary (fits many variants into one QuantConnect log). Weeks are Monday-Sunday New York weeks over
    the whole data span, including weeks without trades; t = mean / sd * sqrt(weeks) of those weekly net results."""
    import pandas as pd
    tr = res["trades"]
    r2 = lambda v: None if v is None else round(float(v), 2)
    nets = [x.net for x in tr]
    gw, gl = sum(v for v in nets if v > 0), -sum(v for v in nets if v <= 0)
    idx0, idx1 = pd.Timestamp(times[0]).tz_localize(None), pd.Timestamp(times[-1]).tz_localize(None)
    span = pd.period_range(idx0.to_period("W-SUN"), idx1.to_period("W-SUN"), freq="W-SUN")
    wk = pd.Series(0.0, index=span)
    yr: Dict[str, float] = {}
    for x in tr:
        et = pd.Timestamp(x.exit_time).tz_localize(None)
        wk[et.to_period("W-SUN")] += x.net
        yr[str(et.year)] = yr.get(str(et.year), 0.0) + x.net
    n_w = len(wk)
    sd = float(wk.std(ddof=1)) if n_w > 1 else 0.0
    t = (float(wk.mean()) / sd * math.sqrt(n_w)) if sd > 0 else None
    peak = cum = dd = 0.0
    for v in nets:
        cum += v; peak = max(peak, cum); dd = max(dd, peak - cum)
    ex: Dict[str, List[float]] = {}
    for x in tr:
        e = ex.setdefault(x.reason, [0, 0.0]); e[0] += 1; e[1] += x.net
    return {"n": len(tr), "net": r2(sum(nets)), "gross": r2(sum(x.gross for x in tr)), "comm": r2(sum(x.commission for x in tr)),
            "pf": r2(gw / gl) if gl > 0 else None, "win": r2(100 * sum(1 for v in nets if v > 0) / len(tr)) if tr else None,
            "avg": r2(sum(nets) / len(tr)) if tr else None, "ddi": r2(res.get("max_drawdown_intraday")), "ddr": r2(dd),
            "wk_avg": r2(wk.mean()), "wk_med": r2(wk.median()), "wk_pos": int((wk > 0).sum()), "weeks": n_w, "wk_t": r2(t),
            "tpw": r2(len(tr) / max(1, n_w)), "years": {k: r2(v) for k, v in sorted(yr.items())},
            "long": r2(sum(x.net for x in tr if x.side > 0)), "short": r2(sum(x.net for x in tr if x.side < 0)),
            "exits": {k: [v[0], r2(v[1])] for k, v in sorted(ex.items())}, "same_bar": sum(1 for x in tr if x.same_bar),
            "refused": res["diag"].get("ext_refused_bars", 0), "span": [str(times[0]), str(times[-1])],
            "split": _split(tr, wk, SPLIT)}


SPLIT = "2023-01-01"   # chronological validation inside the development period: train before, validate from


def _split(tr, wk, cut: str) -> Dict[str, Any]:
    import pandas as pd
    c = pd.Timestamp(cut)
    out = {}
    for name, sel in (("train", lambda ts: ts < c), ("val", lambda ts: ts >= c)):
        z = [x for x in tr if sel(pd.Timestamp(x.exit_time).tz_localize(None))]
        w = wk[[sel(p.start_time) for p in wk.index]]
        nets = [x.net for x in z]
        gw, gl = sum(v for v in nets if v > 0), -sum(v for v in nets if v <= 0)
        sd = float(w.std(ddof=1)) if len(w) > 1 else 0.0
        out[name] = {"n": len(z), "net": round(sum(nets), 2), "gross": round(sum(x.gross for x in z), 2), "pf": round(gw / gl, 2) if gl > 0 else None,
                     "wk_avg": round(float(w.mean()), 2) if len(w) else None, "wk_med": round(float(w.median()), 2) if len(w) else None,
                     "weeks": len(w), "wk_t": round(float(w.mean()) / sd * math.sqrt(len(w)), 2) if sd > 0 else None}
    return out
