// Recorded PAPER portfolio equity history (GET /api/dashboard/equity; Worker src/equity.ts, migration 0012).
// Only minutes the Worker actually observed exist: nothing before recording began is drawn or estimated, gaps stay
// gaps, and a value whose price was unknown is never shown as a number.
//
// $ P&L between two points = Δequity − Δexternal flows (deposits/withdrawals): exact.
// % return = the ratio of the time-weighted unit values (Modified Dietz per recorded minute with exact flow times).
// It is null across a ledger reset, after the capital was exhausted, or when the flows could not all be read, and is
// flagged approximate ("≈") when money moved inside an interval or the range spans unrecorded minutes.

import { useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { rangeStart, round2, type ChartRange, type SeriesPoint } from "./model";

export const EQ_FLAG = { SPANS_GAP: 1, NO_CAPITAL: 2, CAPITAL_EXHAUSTED: 4, FLOWS_INCOMPLETE: 8, EPOCH_START: 16, STALE_PRICE: 32, SEGMENT_START: 64, FLOW_APPROX: 128 } as const;
const BROKEN = EQ_FLAG.CAPITAL_EXHAUSTED | EQ_FLAG.SEGMENT_START | EQ_FLAG.FLOWS_INCOMPLETE;
const APPROX = EQ_FLAG.FLOW_APPROX | EQ_FLAG.SPANS_GAP;

export type EqStatus = "OK" | "STALE" | "UNKNOWN" | "GAP" | "PARTIAL";
export interface EqPoint { t: number; equity: number | null; ext: number | null; nav: number | null; status: EqStatus; epoch: number; flags: number }
export interface EquityHistory {
  scope: string; currency: string; resolution?: "minute" | "hour" | "day"; from?: number; to?: number;
  installed?: boolean; recording: boolean; started_at: string | null;
  baseline: EqPoint | null; points: EqPoint[];
  /** before_range: the last value before the range; first_recorded: recording began inside the range (its first value). */
  baseline_kind?: "before_range" | "first_recorded" | "first_in_range" | null;
  summary: { pnl_usd: number | null; return_pct: number | null; max_drawdown_pct: number | null; drawdown_is_lower_bound: boolean; flags: number } | null;
}
export interface EquityState { status: "loading" | "ok" | "unsupported" | "error"; data: EquityHistory | null }

export const isValued = (p: EqPoint | null | undefined): p is EqPoint & { equity: number; ext: number; nav: number } =>
  !!p && p.equity !== null && p.ext !== null && p.nav !== null && (p.status === "OK" || p.status === "STALE" || p.status === "PARTIAL");

/** The chart series: valued points only; a point after unrecorded/unknown time starts a new segment (gap). */
export function equitySeries(h: EquityHistory | null): (SeriesPoint & { eq: EqPoint })[] {
  if (!h) return [];
  const out: (SeriesPoint & { eq: EqPoint })[] = [];
  let broken = false;
  for (const p of h.points) {
    // STALE minutes are shown (their value, labelled) but carry no unit value: they are excluded from returns.
    const shown = isValued(p) || (p.status === "STALE" && p.equity !== null && p.ext !== null);
    if (!shown) { broken = out.length > 0; continue; }
    out.push({ t: p.t, v: p.equity as number, tradeId: null, gap: out.length > 0 && (broken || (p.flags & EQ_FLAG.SPANS_GAP) !== 0), eq: p });
    broken = false;
  }
  return out;
}

export interface EqChange { abs: number; pct: number | null; approx: boolean; asOf: number | null }
/**
 * Change from the range's baseline to `end` (a recorded point, or the live account when `live` is given).
 * Live: $ uses the live equity and live net funding (exact); % extends the last unit value only when no money moved
 * since the last recorded minute, otherwise the % is the last recorded one, "as of" its time.
 */
export function equityChange(h: EquityHistory, endIndex: number | null, live?: { equity: number | null; funded: number | null }): EqChange | null {
  const pts = equitySeries(h);
  const base = isValued(h.baseline) ? h.baseline : pts.find((p) => isValued(p.eq))?.eq;
  if (!isValued(base)) return null;
  // Live figures extend the last value with a unit value; a scrubbed STALE minute gets $ only (no %).
  const end = endIndex === null ? [...pts].reverse().find((p) => isValued(p.eq))?.eq : pts[Math.max(0, Math.min(endIndex, pts.length - 1))]?.eq;
  if (!end || end.equity === null || end.ext === null) return null;
  if (!isValued(end)) {
    if (end.epoch !== base.epoch) return null;
    return { abs: round2(end.equity - base.equity - (end.ext - base.ext)), pct: null, approx: true, asOf: null };
  }
  let flags = 0;
  for (const p of h.points) if (p.t > base.t && p.t <= end.t) flags |= p.flags | (p.status === "GAP" || p.status === "UNKNOWN" || p.status === "PARTIAL" ? EQ_FLAG.SPANS_GAP : 0);
  if (end.epoch !== base.epoch) return null; // across a ledger reset neither $ nor % means anything
  const sameSeries = !(flags & BROKEN) && base.nav > 0;
  if (endIndex === null && live && live.equity !== null && live.funded !== null) {
    const abs = round2(live.equity - base.equity - (live.funded - base.ext));
    const noFlowSince = Math.abs(live.funded - end.ext) < 0.005;
    const navNow = noFlowSince && end.equity > 0 ? end.nav * (live.equity / end.equity) : null;
    const pct = !sameSeries ? null : navNow !== null ? (navNow / base.nav - 1) * 100 : (end.nav / base.nav - 1) * 100;
    return { abs, pct, approx: (flags & APPROX) !== 0 || (navNow === null && pct !== null), asOf: navNow === null && pct !== null ? end.t : null };
  }
  const abs = round2(end.equity - base.equity - (end.ext - base.ext));
  return { abs, pct: sameSeries ? (end.nav / base.nav - 1) * 100 : null, approx: (flags & APPROX) !== 0, asOf: null };
}

/** Query window for a chart range: from the range start (ALL: as far back as the API allows) to now. */
export function equityWindow(range: ChartRange, now: number): { from: number; to: number } {
  const start = rangeStart(range, now);
  return { from: start ?? now - 19 * 365 * 86_400_000, to: now };
}

export async function fetchEquity(range: ChartRange, now: number, scope = "PORTFOLIO"): Promise<EquityHistory> {
  const { from, to } = equityWindow(range, now);
  const env = await api.get<{ ok: boolean; data?: EquityHistory; code?: string; message?: string }>(`/api/dashboard/equity?scope=${encodeURIComponent(scope)}&from=${from}&to=${to}`);
  if (!env?.ok || !env.data) throw new ApiError(502, env?.code ?? "BAD_RESPONSE", env?.message ?? "Unexpected equity response");
  return env.data;
}

const cache = new Map<ChartRange, { at: number; data: EquityHistory }>();
/** Recorded equity for the range; refreshed every minute (the recording resolution). A missing endpoint is "unsupported". */
export function useEquityHistory(range: ChartRange): EquityState {
  const [s, setS] = useState<EquityState>(() => { const c = cache.get(range); return c ? { status: "ok", data: c.data } : { status: "loading", data: null }; });
  useEffect(() => {
    let live = true;
    const load = () => fetchEquity(range, Date.now()).then((data) => {
      if (!live) return;
      cache.set(range, { at: Date.now(), data }); setS({ status: "ok", data });
    }).catch((e: unknown) => {
      if (!live) return;
      setS((old) => ({ status: e instanceof ApiError && e.status === 404 ? "unsupported" : old.data ? "ok" : "error", data: old.data }));
    });
    const c = cache.get(range);
    if (c) setS({ status: "ok", data: c.data });
    if (!c || Date.now() - c.at > 30_000) load();
    const id = window.setInterval(load, 60_000);
    return () => { live = false; window.clearInterval(id); };
  }, [range]);
  return s;
}
