// ALPHA TERMINAL redesign: pure view-model functions (no React, no fetching).
// Every number here is derived from records the backend already reports: the funded PAPER portfolio totals, the verified
// closed-trade set (legacy ALPHA PAPER ledger + bot ledger, each trade once) and open PAPER positions. Nothing is
// estimated or invented: a value the records cannot support is null and shown as N/A.

import type { VerifiedTrade } from "../types";

// ---------------------------------------------------------------- motion constants (approved spec)
export const MOTION = {
  /** Rolling digits of the whole-dollar part of the portfolio value. */
  dollarsMs: 320,
  /** Rolling digits of the cents part of the portfolio value. */
  centsMs: 95,
  /** Rolling digits of P&L figures. */
  pnlMs: 260,
  /** Green/red flash of the portfolio value when Home opens. */
  openFlashMs: 950,
} as const;

// ---------------------------------------------------------------- time helpers
export const toMs = (iso: string | null | undefined): number => {
  if (!iso) return NaN;
  const v = /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(iso) ? `${iso.replace(" ", "T")}Z` : iso;
  return Date.parse(v);
};
/** Local calendar day key (YYYY-MM-DD) of a timestamp. */
export function dayKey(t: number): string {
  const d = new Date(t);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
export function startOfLocalDay(t: number): number {
  const d = new Date(t);
  d.setHours(0, 0, 0, 0);
  return d.getTime();
}

// ---------------------------------------------------------------- money split for rolling digits
export interface MoneyParts { sign: "" | "+" | "−"; dollars: string; cents: string }
const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
/** Splits a USD amount into sign, grouped whole dollars and two cents digits (rounded half away from zero). */
export function splitMoney(v: number, signed = false): MoneyParts {
  const cents = Math.round(Math.abs(v) * 100);
  const sign: MoneyParts["sign"] = cents === 0 ? "" : v < 0 ? "−" : signed ? "+" : "";
  return { sign, dollars: int.format(Math.floor(cents / 100)), cents: String(cents % 100).padStart(2, "0") };
}

// ---------------------------------------------------------------- asset classes
export type AssetClass = "crypto" | "stocks" | "futures";
export const ASSET_CLASSES: { id: AssetClass; label: string }[] = [
  { id: "crypto", label: "Crypto" },
  { id: "stocks", label: "Stocks" },
  { id: "futures", label: "Futures" },
];
const CRYPTO = /^(BTC|XBT|ETH|SOL|DOGE|ADA|XRP|AVAX|LINK|DOT|LTC|BCH|MATIC|POL|SHIB|PEPE|BONK|WIF|JUP|ATOM|NEAR|ARB|OP|SUI|APT|TRX|TON|UNI|AAVE)$/;
const FUTURES_ROOT = /^(MNQ|NQ|MES|ES|M2K|RTY|MYM|YM|CL|MCL|GC|MGC|SI|SIL|HG|NG|ZB|ZN|ZF|ZT|6E|6J|6B|M6E)([FGHJKMNQUVXZ]\d{1,2}|1!|!)?$/;
/** Classifies a symbol. Crypto pairs (SOLUSD, BTC/USD, ETHUSDT), CME futures roots and contracts (MNQ, MNQZ6, NQ1!), else stocks. */
export function assetClassOf(symbol: string | null | undefined): AssetClass {
  const s = String(symbol ?? "").toUpperCase().replace(/^[A-Z]+:/, "").trim();
  if (FUTURES_ROOT.test(s)) return "futures";
  if (s.includes("/") || (s.length > 4 && /(USD|USDT|USDC|PERP)$/.test(s)) || CRYPTO.test(s)) return "crypto";
  return "stocks";
}

// ---------------------------------------------------------------- portfolio series
export interface SeriesPoint { t: number; v: number; tradeId: number | null }
export type ChartRange = "1D" | "1W" | "1M" | "3M" | "1Y" | "ALL";
export const CHART_RANGES: ChartRange[] = ["1D", "1W", "1M", "3M", "1Y", "ALL"];
const RANGE_MS: Record<ChartRange, number | null> = { "1D": 86_400_000, "1W": 7 * 86_400_000, "1M": 30 * 86_400_000, "3M": 91 * 86_400_000, "1Y": 365 * 86_400_000, ALL: null };

const closedOk = (t: VerifiedTrade) => Number.isFinite(toMs(t.closed_at)) && Number.isFinite(Number(t.realized_pnl));

/**
 * Portfolio value over time: funded PAPER capital plus the cumulative realized (ledger net) P&L of each closed trade,
 * stepping only at real closes, ending at `now` with the reported current equity (which also carries open P&L).
 * Returns [] when the current equity is unknown.
 */
export function portfolioSeries(trades: VerifiedTrade[], funded: number, currentEquity: number | null, now: number): SeriesPoint[] {
  if (currentEquity === null || !Number.isFinite(currentEquity)) return [];
  const closed = trades.filter(closedOk).sort((a, b) => toMs(a.closed_at) - toMs(b.closed_at) || a.id - b.id);
  const pts: SeriesPoint[] = [];
  let v = funded;
  if (closed.length) pts.push({ t: Math.min(toMs(closed[0].opened_at) || toMs(closed[0].closed_at), toMs(closed[0].closed_at)), v: round2(v), tradeId: null });
  for (const t of closed) {
    v += Number(t.realized_pnl);
    pts.push({ t: toMs(t.closed_at), v: round2(v), tradeId: t.id });
  }
  const last = pts[pts.length - 1];
  if (!last || last.t < now) pts.push({ t: now, v: round2(currentEquity), tradeId: null });
  else last.v = round2(currentEquity);
  return pts;
}

/** Value of the series at time t (the last step at or before t; the first value before the series starts). */
export function valueAt(series: SeriesPoint[], t: number): number | null {
  if (!series.length) return null;
  let v = series[0].v;
  for (const p of series) { if (p.t <= t) v = p.v; else break; }
  return v;
}

/** The part of the series inside a range, starting with a synthetic point carrying the value at the range start. */
export function rangeSeries(series: SeriesPoint[], range: ChartRange, now: number): SeriesPoint[] {
  const span = RANGE_MS[range];
  if (span === null || !series.length) return series;
  const from = now - span;
  const inside = series.filter((p) => p.t > from);
  const start = valueAt(series, from);
  return start === null ? inside : [{ t: Math.max(from, series[0].t), v: start, tradeId: null }, ...inside];
}

export interface Change { abs: number; pct: number | null }
export function changeOf(points: SeriesPoint[], endIndex = points.length - 1): Change | null {
  if (points.length < 1 || endIndex < 0) return null;
  const a = points[0].v, b = points[Math.min(endIndex, points.length - 1)].v;
  return { abs: round2(b - a), pct: a > 0 ? ((b - a) / a) * 100 : null };
}

/** Today's change: current equity minus the value at the start of the local day. */
export function todayChange(series: SeriesPoint[], now: number): Change | null {
  if (!series.length) return null;
  const start = valueAt(series, startOfLocalDay(now));
  const cur = series[series.length - 1].v;
  if (start === null) return null;
  return { abs: round2(cur - start), pct: start > 0 ? ((cur - start) / start) * 100 : null };
}

/** Index of the point nearest an x fraction (0..1) across the series' time span. */
export function nearestIndex(points: SeriesPoint[], frac: number): number {
  if (points.length <= 1) return 0;
  const t0 = points[0].t, t1 = points[points.length - 1].t;
  const t = t0 + Math.min(1, Math.max(0, frac)) * (t1 - t0);
  let best = 0, bestD = Infinity;
  for (let i = 0; i < points.length; i++) {
    const d = Math.abs(points[i].t - t);
    if (d < bestD) { best = i; bestD = d; }
  }
  return best;
}

// ---------------------------------------------------------------- unified trade rows
export interface TradeItem {
  key: string;
  symbol: string;
  side: "LONG" | "SHORT";
  status: "OPEN" | "CLOSED";
  asset: AssetClass;
  /** Ledger net realized P&L (closed) or recorded unrealized P&L (open); null when unknown. */
  pnl: number | null;
  pnlPct: number | null;
  qty: number | null;
  entry: number | null;
  mark: number | null;
  stop: number | null;
  tp: number | null;
  openedAt: number;
  closedAt: number | null;
  /** Bot id or strategy name when the ledger records one. */
  source: string | null;
  proofUrl: string | null;
}

export const sideOf = (s: string | null | undefined): "LONG" | "SHORT" => (/short|sell/i.test(String(s ?? "")) ? "SHORT" : "LONG");

export function closedItem(t: VerifiedTrade): TradeItem {
  return {
    key: `c:${t.id}`, symbol: t.symbol, side: sideOf(t.direction), status: "CLOSED", asset: assetClassOf(t.symbol),
    pnl: Number.isFinite(Number(t.realized_pnl)) ? Number(t.realized_pnl) : null, pnlPct: t.return_pct ?? null, qty: null,
    entry: null, mark: null, stop: null, tp: null, openedAt: toMs(t.opened_at), closedAt: toMs(t.closed_at), source: t.strategy,
    proofUrl: t.proof_url ?? (t.id > 0 ? `/trades/${t.id}` : null),
  };
}

export type StatusFilter = "ALL" | "OPEN" | "CLOSED";
export type OutcomeFilter = "ALL" | "WIN" | "LOSS";
export interface TradeFilter { status: StatusFilter; asset: AssetClass | "ALL"; side: "ALL" | "LONG" | "SHORT"; outcome: OutcomeFilter; query: string }
export const EMPTY_FILTER: TradeFilter = { status: "ALL", asset: "ALL", side: "ALL", outcome: "ALL", query: "" };

export function filterTrades(items: TradeItem[], f: TradeFilter): TradeItem[] {
  const q = f.query.trim().toUpperCase();
  return items.filter((x) =>
    (f.status === "ALL" || x.status === f.status) &&
    (f.asset === "ALL" || x.asset === f.asset) &&
    (f.side === "ALL" || x.side === f.side) &&
    (f.outcome === "ALL" || (x.pnl !== null && (f.outcome === "WIN" ? x.pnl > 0 : x.pnl < 0))) &&
    (!q || x.symbol.toUpperCase().includes(q) || String(x.source ?? "").toUpperCase().includes(q)));
}

/** The one sorting button cycles through these, in this order. */
export const SORTS = [
  { id: "newest", label: "Newest" },
  { id: "oldest", label: "Oldest" },
  { id: "pnl_desc", label: "P&L high → low" },
  { id: "pnl_asc", label: "P&L low → high" },
  { id: "symbol", label: "Symbol A → Z" },
] as const;
export type SortId = (typeof SORTS)[number]["id"];
export function nextSort(s: SortId): SortId {
  const i = SORTS.findIndex((x) => x.id === s);
  return SORTS[(i + 1) % SORTS.length].id;
}
const when = (x: TradeItem) => x.closedAt ?? x.openedAt;
export function sortTrades(items: TradeItem[], s: SortId): TradeItem[] {
  const a = items.slice();
  const pnl = (x: TradeItem, missing: number) => (x.pnl === null ? missing : x.pnl);
  const tie = (x: TradeItem, y: TradeItem) => when(y) - when(x) || x.key.localeCompare(y.key);
  switch (s) {
    case "newest": return a.sort(tie);
    case "oldest": return a.sort((x, y) => when(x) - when(y) || x.key.localeCompare(y.key));
    case "pnl_desc": return a.sort((x, y) => pnl(y, -Infinity) - pnl(x, -Infinity) || tie(x, y));
    case "pnl_asc": return a.sort((x, y) => pnl(x, Infinity) - pnl(y, Infinity) || tie(x, y));
    case "symbol": return a.sort((x, y) => x.symbol.localeCompare(y.symbol) || tie(x, y));
  }
}

// ---------------------------------------------------------------- calendar
export interface DayCell { key: string; day: number; inMonth: boolean; pnl: number | null; trades: number }
export function dailyPnl(trades: VerifiedTrade[]): Map<string, { pnl: number; trades: number }> {
  const m = new Map<string, { pnl: number; trades: number }>();
  for (const t of trades.filter(closedOk)) {
    const k = dayKey(toMs(t.closed_at));
    const cur = m.get(k) ?? { pnl: 0, trades: 0 };
    cur.pnl = round2(cur.pnl + Number(t.realized_pnl));
    cur.trades += 1;
    m.set(k, cur);
  }
  return m;
}
/** Six-week (Sunday-first) grid for a month (0-based month). */
export function monthGrid(year: number, month: number, daily: Map<string, { pnl: number; trades: number }>): DayCell[] {
  const first = new Date(year, month, 1);
  const start = new Date(year, month, 1 - first.getDay());
  const cells: DayCell[] = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
    const key = dayKey(d.getTime());
    const rec = daily.get(key);
    cells.push({ key, day: d.getDate(), inMonth: d.getMonth() === month, pnl: rec ? rec.pnl : null, trades: rec?.trades ?? 0 });
  }
  return cells;
}
export function monthTotal(cells: DayCell[]): { pnl: number; trades: number; green: number; red: number } {
  const inm = cells.filter((c) => c.inMonth && c.trades > 0);
  return {
    pnl: round2(inm.reduce((a, c) => a + (c.pnl ?? 0), 0)), trades: inm.reduce((a, c) => a + c.trades, 0),
    green: inm.filter((c) => (c.pnl ?? 0) > 0).length, red: inm.filter((c) => (c.pnl ?? 0) < 0).length,
  };
}

// ---------------------------------------------------------------- statistics
export interface Stats {
  trades: number; wins: number; losses: number; breakEven: number;
  netPnl: number; grossProfit: number; grossLoss: number;
  winRate: number | null; profitFactor: number | null; expectancy: number | null;
  avgWin: number | null; avgLoss: number | null; payoff: number | null;
  largestWin: number | null; largestLoss: number | null;
  maxWinStreak: number; maxLossStreak: number;
  maxDrawdown: number | null; avgHoldMs: number | null;
  fees: number | null;
  long: { trades: number; net: number; winRate: number | null };
  short: { trades: number; net: number; winRate: number | null };
  bySymbol: { symbol: string; trades: number; net: number; winRate: number | null }[];
  greenDays: number; redDays: number; bestDay: { key: string; pnl: number } | null; worstDay: { key: string; pnl: number } | null;
}

export function computeStats(all: VerifiedTrade[]): Stats {
  const tr = all.filter(closedOk).sort((a, b) => toMs(a.closed_at) - toMs(b.closed_at) || a.id - b.id);
  const p = tr.map((t) => Number(t.realized_pnl));
  const wins = p.filter((x) => x > 0), losses = p.filter((x) => x < 0);
  const gp = wins.reduce((a, b) => a + b, 0), gl = -losses.reduce((a, b) => a + b, 0);
  let ws = 0, ls = 0, mws = 0, mls = 0, eq = 0, peak = 0, dd = 0;
  for (const x of p) {
    if (x > 0) { ws++; ls = 0; } else if (x < 0) { ls++; ws = 0; } else { ws = 0; ls = 0; }
    mws = Math.max(mws, ws); mls = Math.max(mls, ls);
    eq += x; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq);
  }
  const holds = tr.map((t) => toMs(t.closed_at) - toMs(t.opened_at)).filter((x) => Number.isFinite(x) && x >= 0);
  const feeVals = tr.map((t) => t.fees_usd).filter((x): x is number => typeof x === "number" && Number.isFinite(x));
  const sideStats = (side: "LONG" | "SHORT") => {
    const s = tr.filter((t) => sideOf(t.direction) === side).map((t) => Number(t.realized_pnl));
    return { trades: s.length, net: round2(s.reduce((a, b) => a + b, 0)), winRate: s.length ? (s.filter((x) => x > 0).length / s.length) * 100 : null };
  };
  const sym = new Map<string, number[]>();
  for (const t of tr) sym.set(t.symbol, [...(sym.get(t.symbol) ?? []), Number(t.realized_pnl)]);
  const days = [...dailyPnl(tr).entries()].map(([key, v]) => ({ key, pnl: v.pnl }));
  const n = tr.length;
  return {
    trades: n, wins: wins.length, losses: losses.length, breakEven: n - wins.length - losses.length,
    netPnl: round2(gp - gl), grossProfit: round2(gp), grossLoss: round2(gl),
    winRate: n ? (wins.length / n) * 100 : null,
    profitFactor: gl > 0 ? gp / gl : null,
    expectancy: n ? round2((gp - gl) / n) : null,
    avgWin: wins.length ? round2(gp / wins.length) : null,
    avgLoss: losses.length ? round2(-gl / losses.length) : null,
    payoff: wins.length && losses.length ? (gp / wins.length) / (gl / losses.length) : null,
    largestWin: wins.length ? round2(Math.max(...wins)) : null,
    largestLoss: losses.length ? round2(Math.min(...losses)) : null,
    maxWinStreak: mws, maxLossStreak: mls,
    maxDrawdown: n ? round2(dd) : null,
    avgHoldMs: holds.length ? holds.reduce((a, b) => a + b, 0) / holds.length : null,
    fees: feeVals.length === n && n ? round2(feeVals.reduce((a, b) => a + b, 0)) : null,
    long: sideStats("LONG"), short: sideStats("SHORT"),
    bySymbol: [...sym.entries()].map(([symbol, xs]) => ({ symbol, trades: xs.length, net: round2(xs.reduce((a, b) => a + b, 0)), winRate: (xs.filter((x) => x > 0).length / xs.length) * 100 }))
      .sort((a, b) => b.net - a.net || a.symbol.localeCompare(b.symbol)),
    greenDays: days.filter((d) => d.pnl > 0).length, redDays: days.filter((d) => d.pnl < 0).length,
    bestDay: days.length ? days.reduce((a, b) => (b.pnl > a.pnl ? b : a)) : null,
    worstDay: days.length ? days.reduce((a, b) => (b.pnl < a.pnl ? b : a)) : null,
  };
}

/** Compact signed dollars for calendar cells: +$57, −$1.2k (exact figures are in the cell's label). */
export function cellMoney(v: number): string {
  const a = Math.abs(v), sign = v > 0 ? "+" : v < 0 ? "−" : "";
  const body = a >= 10_000 ? `${Math.round(a / 1000)}k` : a >= 1000 ? `${(a / 1000).toFixed(1)}k` : a >= 10 ? String(Math.round(a)) : a.toFixed(2);
  return `${sign}$${body}`;
}

export function holdText(ms: number | null): string {
  if (ms === null) return "N/A";
  const m = Math.round(ms / 60_000);
  if (m < 60) return `${m}m`;
  const h = Math.floor(m / 60);
  if (h < 48) return `${h}h ${m % 60}m`;
  return `${Math.floor(h / 24)}d ${h % 24}h`;
}

/** Rounds to cents, half away from zero (so −12.125 is −12.13, matching +12.125 → +12.13). */
function round2(v: number): number { return (Math.sign(v) * Math.round(Math.abs(v) * 100)) / 100 || 0; }
