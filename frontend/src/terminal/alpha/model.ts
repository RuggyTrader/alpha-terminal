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

const NAMES: Record<string, string> = {
  SOL: "Solana", BTC: "Bitcoin", XBT: "Bitcoin", ETH: "Ethereum", DOGE: "Dogecoin", XRP: "XRP", ADA: "Cardano", AVAX: "Avalanche", LINK: "Chainlink",
  SPY: "SPDR S&P 500 ETF", QQQ: "Invesco QQQ Trust", IWM: "iShares Russell 2000 ETF",
  MNQ: "Micro E-mini Nasdaq-100", NQ: "E-mini Nasdaq-100", MES: "Micro E-mini S&P 500", ES: "E-mini S&P 500",
  M2K: "Micro E-mini Russell 2000", RTY: "E-mini Russell 2000", MYM: "Micro E-mini Dow", YM: "E-mini Dow",
  MCL: "Micro WTI Crude Oil", CL: "WTI Crude Oil", MGC: "Micro Gold", GC: "Gold",
};
/** Display name of an asset (Solana for SOLUSD, Micro E-mini Nasdaq-100 for MNQZ6); null when not known. */
export function assetName(symbol: string | null | undefined): string | null {
  const s = String(symbol ?? "").toUpperCase().replace(/^[A-Z]+:/, "").trim();
  const fut = FUTURES_ROOT.exec(s);
  if (fut) return NAMES[fut[1]] ?? null;
  const base = s.replace(/[/-]?(USDT|USDC|USD|PERP)$/, "");
  return NAMES[base] ?? NAMES[s] ?? null;
}

// ---------------------------------------------------------------- futures contract multipliers
/** Dollars per one point of price for CME contracts the terminal can meet. Anything not listed is unknown (N/A). */
export const CONTRACT_MULTIPLIER: Record<string, number> = {
  MNQ: 2, NQ: 20, MES: 5, ES: 50, M2K: 5, RTY: 50, MYM: 0.5, YM: 5, MCL: 100, CL: 1000, MGC: 10, GC: 100,
};
/** Multiplier for a futures symbol (MNQZ6, NQ1!, CME:MES), or null when the root is not known. */
export function contractMultiplier(symbol: string | null | undefined): number | null {
  const s = String(symbol ?? "").toUpperCase().replace(/^[A-Z]+:/, "").trim();
  const m = FUTURES_ROOT.exec(s);
  return m ? CONTRACT_MULTIPLIER[m[1]] ?? null : null;
}

// ---------------------------------------------------------------- realized P&L series
// The backend keeps no history of total account equity (only current totals and the latest ledger entries), so the
// chart never pretends to show past equity. It plots what the verified records do support: cumulative realized
// (ledger net, after fees) P&L of closed PAPER trades, stepping at each close.
export interface SeriesPoint { t: number; v: number; tradeId: number | null; /** a gap (unrecorded or unvalued time) precedes this point */ gap?: boolean }
export type ChartRange = "1D" | "1W" | "1M" | "3M" | "YTD" | "1Y" | "ALL";
export const CHART_RANGES: ChartRange[] = ["1D", "1W", "1M", "3M", "YTD", "1Y", "ALL"];
const RANGE_MS: Partial<Record<ChartRange, number>> = { "1W": 7 * 86_400_000, "1M": 30 * 86_400_000, "3M": 91 * 86_400_000, "1Y": 365 * 86_400_000 };
/** Start of a range ending at now: 1D is the local calendar day, YTD the local 1 January, ALL has no start. */
export function rangeStart(range: ChartRange, now: number): number | null {
  if (range === "ALL") return null;
  if (range === "1D") return startOfLocalDay(now);
  if (range === "YTD") return new Date(new Date(now).getFullYear(), 0, 1).getTime();
  return now - (RANGE_MS[range] as number);
}

const closedOk = (t: VerifiedTrade) => Number.isFinite(toMs(t.closed_at)) && Number.isFinite(Number(t.realized_pnl));

/** Cumulative realized P&L at each close, starting from 0 just before the first close and ending at now. */
export function realizedSeries(trades: VerifiedTrade[], now: number): SeriesPoint[] {
  const closed = trades.filter(closedOk).filter((t) => toMs(t.closed_at) <= now).sort((a, b) => toMs(a.closed_at) - toMs(b.closed_at) || a.id - b.id);
  if (!closed.length) return [];
  const first = toMs(closed[0].closed_at);
  const opened = toMs(closed[0].opened_at);
  const pts: SeriesPoint[] = [{ t: Number.isFinite(opened) && opened < first ? opened : first - 60_000, v: 0, tradeId: null }];
  let v = 0;
  for (const t of closed) { v += Number(t.realized_pnl); pts.push({ t: toMs(t.closed_at), v: round2(v), tradeId: t.id }); }
  if (pts[pts.length - 1].t < now) pts.push({ t: now, v: round2(v), tradeId: null });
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
  const from = rangeStart(range, now);
  if (from === null || !series.length) return series;
  const inside = series.filter((p) => p.t > from);
  const start = valueAt(series, from);
  return start === null ? inside : [{ t: Math.max(from, series[0].t), v: start, tradeId: null }, ...inside];
}

export interface Change { abs: number; pct: number | null }
/**
 * Realized P&L between the first point and endIndex. The percentage is relative to the funded PAPER capital (net
 * deposits), the only reliable base: past equity is not recorded. null when nothing is funded.
 */
export function changeOf(points: SeriesPoint[], endIndex = points.length - 1, base: number | null = null): Change | null {
  if (points.length < 1 || endIndex < 0) return null;
  const a = points[0].v, b = points[Math.min(endIndex, points.length - 1)].v;
  const abs = round2(b - a);
  return { abs, pct: base !== null && base > 0 ? (abs / base) * 100 : null };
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
  /** Fees the ledger recorded for this trade (closed: total; open: entry fee); null when not recorded. */
  fees: number | null;
  /** Bot id or strategy name when the ledger records one. */
  source: string | null;
  proofUrl: string | null;
}

export const sideOf = (s: string | null | undefined): "LONG" | "SHORT" => (/short|sell/i.test(String(s ?? "")) ? "SHORT" : "LONG");

export function closedItem(t: VerifiedTrade): TradeItem {
  const pnl = Number.isFinite(Number(t.realized_pnl)) ? Number(t.realized_pnl) : null;
  // Return on the trade's recorded cost basis when the ledger does not carry return_pct itself.
  const pnlPct = typeof t.return_pct === "number" && Number.isFinite(t.return_pct) ? t.return_pct
    : pnl !== null && Number(t.cost_basis) > 0 ? (pnl / Number(t.cost_basis)) * 100 : null;
  return {
    key: `c:${t.id}`, symbol: t.symbol, side: sideOf(t.direction), status: "CLOSED", asset: assetClassOf(t.symbol),
    pnl, pnlPct, qty: null, entry: null, mark: null, stop: null, tp: null, openedAt: toMs(t.opened_at), closedAt: toMs(t.closed_at),
    fees: typeof t.fees_usd === "number" && Number.isFinite(t.fees_usd) ? t.fees_usd : null, source: t.strategy,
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
    // A win or loss is a realized result: open positions (unrealized marks) are never counted as either.
    (f.outcome === "ALL" || (x.status === "CLOSED" && x.pnl !== null && (f.outcome === "WIN" ? x.pnl > 0 : x.pnl < 0))) &&
    (!q || x.symbol.toUpperCase().includes(q) || String(x.source ?? "").toUpperCase().includes(q)));
}

/** The one sorting button cycles through exactly these four, in this order, then back to Recent. */
export const SORTS = [
  { id: "recent", label: "Recent", tone: "flat" },
  { id: "pct_desc", label: "Highest P&L %", tone: "pos" },
  { id: "pct_asc", label: "Lowest P&L %", tone: "neg" },
  { id: "usd_desc", label: "Highest $ profit", tone: "pos" },
] as const;
export type SortId = (typeof SORTS)[number]["id"];
export function nextSort(s: SortId): SortId {
  const i = SORTS.findIndex((x) => x.id === s);
  return SORTS[(i + 1) % SORTS.length].id;
}
const when = (x: TradeItem) => x.closedAt ?? x.openedAt;
/** Trades without a known value (P&L % or $) sort after every known one, newest first among themselves. */
export function sortTrades(items: TradeItem[], s: SortId): TradeItem[] {
  const a = items.slice();
  const recent = (x: TradeItem, y: TradeItem) => when(y) - when(x) || x.key.localeCompare(y.key);
  const by = (f: (x: TradeItem) => number | null, dir: 1 | -1) => (x: TradeItem, y: TradeItem) => {
    const fx = f(x), fy = f(y);
    if (fx === null && fy === null) return recent(x, y);
    if (fx === null) return 1;
    if (fy === null) return -1;
    return dir * (fx - fy) || recent(x, y);
  };
  switch (s) {
    case "recent": return a.sort(recent);
    case "pct_desc": return a.sort(by((x) => x.pnlPct, -1));
    case "pct_asc": return a.sort(by((x) => x.pnlPct, 1));
    case "usd_desc": return a.sort(by((x) => x.pnl, -1));
  }
}

// ---------------------------------------------------------------- calendar
/**
 * trade: at least one verified close that day. none: a verified day with no closed trade. nodata: before the start of
 * the closed-trade history the backend returned, so a quiet day cannot be told from a missing one. future: not yet
 * traded. today: in progress without a close yet (neither a quiet day nor a future one).
 */
export type DayStatus = "trade" | "none" | "nodata" | "today" | "future";
export interface DayCell { key: string; day: number; inMonth: boolean; pnl: number | null; trades: number; status: DayStatus }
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
/**
 * Six-week (Sunday-first) grid for a month (0-based month). `now` marks later days as future; `coverageFrom` (a local
 * day start) marks earlier days as having no data. Without them every day without a close is "none".
 */
export function monthGrid(year: number, month: number, daily: Map<string, { pnl: number; trades: number }>, opts: { now?: number; coverageFrom?: number | null } = {}): DayCell[] {
  const first = new Date(year, month, 1);
  const start = new Date(year, month, 1 - first.getDay());
  const today = opts.now === undefined ? null : startOfLocalDay(opts.now);
  const cells: DayCell[] = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
    const key = dayKey(d.getTime());
    const rec = daily.get(key);
    const status: DayStatus = rec ? "trade" : today !== null && d.getTime() > today ? "future" : today !== null && d.getTime() === today ? "today"
      : opts.coverageFrom != null && d.getTime() < opts.coverageFrom ? "nodata" : "none";
    cells.push({ key, day: d.getDate(), inMonth: d.getMonth() === month, pnl: rec ? rec.pnl : null, trades: rec?.trades ?? 0, status });
  }
  return cells;
}
export function monthTotal(cells: DayCell[]): { pnl: number; trades: number; green: number; red: number; flat: number; noTrade: number; noData: number } {
  const inm = cells.filter((c) => c.inMonth && c.trades > 0);
  return {
    pnl: round2(inm.reduce((a, c) => a + (c.pnl ?? 0), 0)), trades: inm.reduce((a, c) => a + c.trades, 0),
    green: inm.filter((c) => (c.pnl ?? 0) > 0).length, red: inm.filter((c) => (c.pnl ?? 0) < 0).length,
    flat: inm.filter((c) => (c.pnl ?? 0) === 0).length,
    noTrade: cells.filter((c) => c.inMonth && c.status === "none").length,
    noData: cells.filter((c) => c.inMonth && c.status === "nodata").length,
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
  /** Peak-to-trough fall of funded capital + cumulative realized P&L, as % of the peak; null without funded capital. */
  maxDrawdownPct: number | null;
  /** True when there are winning trades and no losing ones: the profit factor is infinite, not a number. */
  profitFactorInfinite: boolean;
  /** Net P&L as % of funded PAPER capital; null without funded capital. */
  returnPct: number | null;
  fees: number | null;
  long: { trades: number; net: number; winRate: number | null };
  short: { trades: number; net: number; winRate: number | null };
  bySymbol: { symbol: string; trades: number; net: number; winRate: number | null }[];
  greenDays: number; redDays: number; bestDay: { key: string; pnl: number } | null; worstDay: { key: string; pnl: number } | null;
}

export function computeStats(all: VerifiedTrade[], funded: number | null = null): Stats {
  const tr = all.filter(closedOk).sort((a, b) => toMs(a.closed_at) - toMs(b.closed_at) || a.id - b.id);
  const p = tr.map((t) => Number(t.realized_pnl));
  const wins = p.filter((x) => x > 0), losses = p.filter((x) => x < 0);
  const gp = wins.reduce((a, b) => a + b, 0), gl = -losses.reduce((a, b) => a + b, 0);
  let ws = 0, ls = 0, mws = 0, mls = 0, eq = 0, peak = 0, dd = 0, ddPct = 0;
  const base = funded !== null && funded > 0 ? funded : null;
  for (const x of p) {
    if (x > 0) { ws++; ls = 0; } else if (x < 0) { ls++; ws = 0; } else { ws = 0; ls = 0; }
    mws = Math.max(mws, ws); mls = Math.max(mls, ls);
    eq += x; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq);
    if (base !== null && base + peak > 0) ddPct = Math.max(ddPct, ((peak - eq) / (base + peak)) * 100);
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
    maxDrawdownPct: n && base !== null ? ddPct : null,
    profitFactorInfinite: gl === 0 && gp > 0,
    returnPct: n && base !== null ? ((gp - gl) / base) * 100 : null,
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

// ---------------------------------------------------------------- opening flash reference
/**
 * What the previous session saw, per account. Trading result = equity − net deposits, so a deposit or withdrawal between
 * sessions never shows as a gain or a loss.
 */
export interface SessionRef { account: string; currency: string; equity: number; netFunding: number; at: number }
/** +1 / −1 when the trading result moved since the previous session of the same account and currency; 0 unchanged; null when there is no reliable reference. */
export function flashDirection(prev: SessionRef | null, cur: SessionRef | null): -1 | 0 | 1 | null {
  if (!prev || !cur) return null;
  if (prev.account !== cur.account || prev.currency !== cur.currency) return null;
  if (![prev.equity, prev.netFunding, cur.equity, cur.netFunding].every(Number.isFinite)) return null;
  const d = Math.round((cur.equity - cur.netFunding - (prev.equity - prev.netFunding)) * 100);
  return d > 0 ? 1 : d < 0 ? -1 : 0;
}

/** Rounds to cents, half away from zero (so −12.125 is −12.13, matching +12.125 → +12.13). */
export function round2(v: number): number { return (Math.sign(v) * Math.round(Math.abs(v) * 100)) / 100 || 0; }
