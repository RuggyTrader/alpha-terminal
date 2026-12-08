// Pure accounting for verified equity history (docs/redesign/PHASE3-EQUITY-ARCHITECTURE.md §5–§6). No I/O, no clock.
// Money is integer micro-USD; NAV is a unit value (1 at inception). Nothing here estimates a missing value: unknown
// inputs produce null results and quality flags, never zeros.

/** Quality flags carried by snapshots, rollups and range summaries (bitmask). */
export const Q = {
  SPANS_GAP: 1,          // the return interval crosses unverified minutes (drawdown inside it is a lower bound)
  NO_CAPITAL: 2,         // no capital at risk (denominator <= 0): no return for the interval, NAV held
  CAPITAL_EXHAUSTED: 4,  // equity fell to or below zero: NAV 0, the unit series ends
  FLOWS_INCOMPLETE: 8,   // cash flows for the interval could not all be read: no return claimed
  EPOCH_START: 16,       // first point of a new ledger epoch (inception or reset)
  STALE_PRICE: 32,       // valued with a price older than the staleness limit
  SEGMENT_START: 64,     // a new unit series after capital was exhausted
  FLOW_APPROX: 128,      // a cash flow fell inside the interval: no valuation exists at the flow's own time, so the
                         //   return is a Modified Dietz approximation (exact flow times), not an exact TWR
} as const;

export interface Flow { t: number; amount: number } // ms; + money in, − money out (micro-USD)

export interface NavStep { nav: number | null; r: number | null; flags: number }

/**
 * One Modified Dietz step from the last verified point (t0, e0, nav0) to (t1, e1), flows inside (t0, t1] weighted by
 * the time they remained invested: r = (E1 − E0 − ΣF) / (E0 + Σ w·F), w = (t1 − τ) / (t1 − t0).
 */
export function dietzStep(t0: number, e0: number, nav0: number, t1: number, e1: number, flows: Flow[]): NavStep {
  const span = t1 - t0;
  let sum = 0, weighted = 0;
  for (const f of flows) {
    const tau = Math.min(Math.max(f.t, t0), t1);
    sum += f.amount;
    weighted += span > 0 ? f.amount * ((t1 - tau) / span) : 0;
  }
  if (nav0 <= 0) {
    // The previous unit series ended (capital exhausted): a new one starts once there is capital again.
    return e1 > 0 ? { nav: 1, r: null, flags: Q.SEGMENT_START } : { nav: 0, r: null, flags: Q.NO_CAPITAL };
  }
  const den = e0 + weighted;
  if (!(den > 0)) return { nav: nav0, r: null, flags: Q.NO_CAPITAL };
  const r = (e1 - e0 - sum) / den;
  const approx = flows.some((f) => f.amount !== 0) ? Q.FLOW_APPROX : 0;
  if (r <= -1) return { nav: 0, r: -1, flags: Q.CAPITAL_EXHAUSTED | approx };
  return { nav: nav0 * (1 + r), r, flags: approx };
}

/** Exact maximum drawdown of a NAV sequence (as a positive fraction), starting from an optional prior running peak. */
export function seqDrawdown(navs: number[], priorPeak = 0): { mdd: number; peak: number } {
  let peak = priorPeak, mdd = 0;
  for (const v of navs) {
    if (v > peak) peak = v;
    if (peak > 0) mdd = Math.max(mdd, 1 - v / peak);
  }
  return { mdd, peak };
}

/** A completed bucket's NAV extremes and its exact intra-bucket drawdown. */
export interface DDBucket { high: number; low: number; dd: number; reset?: boolean }

/**
 * Exact composition (§6.3): MDD = max over buckets of max(D_h, 1 − L_h / P_{h−1}), P_h = max(P_{h−1}, H_h).
 * P_{h−1} precedes every point of bucket h, so the cross term is always a realised drawdown, and every drawdown either
 * lies inside one bucket (D_h) or starts at an earlier peak. A bucket marked reset starts a new series (peak cleared).
 */
export function composeDrawdown(buckets: DDBucket[], priorPeak = 0): { mdd: number; peak: number } {
  let peak = priorPeak, mdd = 0;
  for (const b of buckets) {
    if (b.reset) peak = 0;
    mdd = Math.max(mdd, b.dd, peak > 0 ? 1 - b.low / peak : 0);
    peak = Math.max(peak, b.high);
  }
  return { mdd, peak };
}

/** One minute of a scope after forward fill (a scope's value persists until its next row while the recorder runs). */
export interface MinutePoint {
  t: number;              // bucket start, ms
  observed: boolean;      // the recorder ran this minute (a PORTFOLIO row exists)
  status: string | null;  // OK | STALE | UNKNOWN_PRICE | … (null when not observed)
  equity: number | null;
  nav: number | null;
  epoch: number;
  flowIn: number;         // external flows recorded on this row (0 on forward-filled minutes)
  flowOut: number;
  segmentStart: boolean;  // a unit series starts here (inception, ledger reset or restart): the drawdown peak resets
  restart?: boolean;      // ...because capital was exhausted (SEGMENT_START): a % across it is not meaningful
}

export interface Rollup {
  eq_open: number | null; eq_open_t: number | null; eq_close: number | null; eq_close_t: number | null;
  eq_high: number | null; eq_high_t: number | null; eq_low: number | null; eq_low_t: number | null;
  nav_open: number | null; nav_close: number | null; nav_high: number | null; nav_high_t: number | null;
  nav_low: number | null; nav_low_t: number | null; max_dd_intra: number | null;
  flow_net: number; flow_in: number; flow_out: number; flow_count: number;
  min_expected: number; min_ok: number; min_stale: number; min_unknown: number; min_missing: number;
  quality: number; epoch: number;
}

/** Aggregates the minutes of one bucket. Only verified values (OK or STALE with a value) enter the extremes. */
export function rollupMinutes(points: MinutePoint[], expected: number): Rollup {
  const r: Rollup = {
    eq_open: null, eq_open_t: null, eq_close: null, eq_close_t: null, eq_high: null, eq_high_t: null, eq_low: null, eq_low_t: null,
    nav_open: null, nav_close: null, nav_high: null, nav_high_t: null, nav_low: null, nav_low_t: null, max_dd_intra: null,
    flow_net: 0, flow_in: 0, flow_out: 0, flow_count: 0,
    min_expected: expected, min_ok: 0, min_stale: 0, min_unknown: 0, min_missing: 0, quality: 0, epoch: points.at(-1)?.epoch ?? 1,
  };
  let peak = 0, dd = 0, sawGap = false, valued = 0;
  const epochs = new Set<number>();
  for (const p of points) {
    r.flow_in += p.flowIn; r.flow_out += p.flowOut; r.flow_net += p.flowIn - p.flowOut;
    if (p.flowIn || p.flowOut) r.flow_count += 1;
    if (!p.observed) { r.min_missing += 1; sawGap = true; continue; }
    if (p.status === "OK") r.min_ok += 1;
    else if (p.status === "STALE") { r.min_stale += 1; r.quality |= Q.STALE_PRICE; }
    else { r.min_unknown += 1; sawGap = true; }
    if (p.equity === null || p.nav === null || (p.status !== "OK" && p.status !== "STALE")) continue;
    epochs.add(p.epoch);
    if (p.segmentStart) { peak = 0; r.quality |= p.restart ? Q.SEGMENT_START : Q.EPOCH_START; }
    valued += 1;
    if (r.eq_open === null) { r.eq_open = p.equity; r.eq_open_t = p.t; r.nav_open = p.nav; }
    r.eq_close = p.equity; r.eq_close_t = p.t; r.nav_close = p.nav;
    if (r.eq_high === null || p.equity > r.eq_high) { r.eq_high = p.equity; r.eq_high_t = p.t; }
    if (r.eq_low === null || p.equity < r.eq_low) { r.eq_low = p.equity; r.eq_low_t = p.t; }
    if (r.nav_high === null || p.nav > r.nav_high) { r.nav_high = p.nav; r.nav_high_t = p.t; }
    if (r.nav_low === null || p.nav < r.nav_low) { r.nav_low = p.nav; r.nav_low_t = p.t; }
    if (p.nav > peak) peak = p.nav;
    if (peak > 0) dd = Math.max(dd, 1 - p.nav / peak);
  }
  r.min_missing += Math.max(0, expected - points.length);
  if (r.min_missing > 0 || sawGap) r.quality |= Q.SPANS_GAP;
  if (epochs.size > 1) r.quality |= Q.EPOCH_START;
  r.max_dd_intra = valued ? dd : null;
  return r;
}

/** Aggregates consecutive child buckets (hours → day) with the exact composition rule. */
export function rollupBuckets(children: Rollup[], expected: number): Rollup {
  const r = rollupMinutes([], expected);
  r.min_missing = 0;
  let peak = 0, dd = 0, any = false;
  let covered = 0;
  for (const c of children) {
    covered += c.min_expected;
    r.min_ok += c.min_ok; r.min_stale += c.min_stale; r.min_unknown += c.min_unknown; r.min_missing += c.min_missing;
    r.flow_in += c.flow_in; r.flow_out += c.flow_out; r.flow_net += c.flow_net; r.flow_count += c.flow_count;
    r.quality |= c.quality; r.epoch = c.epoch;
    if (c.nav_open === null || c.nav_high === null || c.nav_low === null || c.max_dd_intra === null) continue;
    if (c.quality & (Q.SEGMENT_START | Q.EPOCH_START)) peak = 0;
    if (!any) { r.eq_open = c.eq_open; r.eq_open_t = c.eq_open_t; r.nav_open = c.nav_open; any = true; }
    r.eq_close = c.eq_close; r.eq_close_t = c.eq_close_t; r.nav_close = c.nav_close;
    if (r.eq_high === null || (c.eq_high as number) > r.eq_high) { r.eq_high = c.eq_high; r.eq_high_t = c.eq_high_t; }
    if (r.eq_low === null || (c.eq_low as number) < r.eq_low) { r.eq_low = c.eq_low; r.eq_low_t = c.eq_low_t; }
    if (r.nav_high === null || c.nav_high > r.nav_high) { r.nav_high = c.nav_high; r.nav_high_t = c.nav_high_t; }
    if (r.nav_low === null || c.nav_low < r.nav_low) { r.nav_low = c.nav_low; r.nav_low_t = c.nav_low_t; }
    dd = Math.max(dd, c.max_dd_intra, peak > 0 ? 1 - c.nav_low / peak : 0);
    peak = Math.max(peak, c.nav_high);
  }
  r.min_missing += Math.max(0, expected - covered);
  if (r.min_missing > 0) r.quality |= Q.SPANS_GAP;
  r.max_dd_intra = any ? dd : null;
  return r;
}

/** Range figures between a verified baseline a and a verified end b (same unit series): $ P&L and time-weighted %. */
export function rangeChange(a: { equity: number; ext: number; nav: number; epoch: number },
  b: { equity: number; ext: number; nav: number; epoch: number }, flagsBetween: number): { pnl: number | null; pct: number | null; flags: number } {
  if (a.epoch !== b.epoch) return { pnl: null, pct: null, flags: Q.EPOCH_START };
  const pnl = (b.equity - a.equity) - (b.ext - a.ext);
  const broken = flagsBetween & (Q.CAPITAL_EXHAUSTED | Q.SEGMENT_START | Q.FLOWS_INCOMPLETE);
  const pct = broken || !(a.nav > 0) ? null : b.nav / a.nav - 1;
  return { pnl, pct, flags: flagsBetween };
}
