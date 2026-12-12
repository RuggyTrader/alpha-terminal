// One read-only view of the funded PAPER account for the redesigned pages. It only combines what the existing stores
// already fetch (dashboard feed, fleet snapshot, verified performance + bot-ledger closes); it adds no requests that
// change anything and never touches orders, strategies, bots or risk settings.

import { useMemo } from "react";
import { engineStatus, type Bot, type OpenPosition } from "../bots";
import { useFleet } from "../fleetStore";
import { useFundedVerified } from "../fundedTrades";
import { useDash } from "../store";
import type { AlphaPaperPosition, VerifiedTrade } from "../types";
import { useVerified, type VerifiedState } from "../useVerified";
import { assetClassOf, closedItem, contractMultiplier, realizedSeries, sideOf, toMs, type SeriesPoint, type TradeItem } from "./model";

export function legacyOpenItem(p: AlphaPaperPosition): TradeItem {
  return {
    key: `l:${p.id}`, symbol: p.symbol, side: sideOf(p.side), status: "OPEN", asset: assetClassOf(p.symbol),
    pnl: p.unrealized_pnl, pnlPct: p.unrealized_pct, qty: p.qty, entry: p.avg_entry_price, mark: p.mark_price, stop: null, tp: null,
    openedAt: toMs(p.opened_at), closedAt: null, fees: null, source: p.strategy ?? "ALPHA PAPER", proofUrl: null,
  };
}

/**
 * Open P&L of a bot-ledger position at its last mark (gross, before the exit fee); null without a mark. Futures use the
 * contract multiplier (dollars per point, e.g. $2 for MNQ); an unknown contract gives null (N/A), never a guess.
 */
export function markPnl(op: OpenPosition): number | null {
  if (op.mark_price === null || !Number.isFinite(op.mark_price)) return null;
  const isFut = assetClassOf(op.symbol) === "futures";
  const mult = isFut ? contractMultiplier(op.symbol) : 1;
  if (mult === null) return null;
  const dir = op.side === "SHORT" ? -1 : 1;
  return Math.round((op.mark_price - op.entry_price) * op.qty * mult * dir * 100) / 100;
}

export function botOpenItem(b: Bot, op: OpenPosition): TradeItem {
  const pnl = markPnl(op);
  // Percentage on the collateral the bot wallet reserved (what was actually committed); N/A without it.
  const basis = Number(op.collateral_usd) > 0 ? Number(op.collateral_usd) : assetClassOf(op.symbol) === "futures" ? 0 : op.entry_price * op.qty;
  return {
    key: `b:${op.trade_id}`, symbol: op.symbol, side: op.side, status: "OPEN", asset: assetClassOf(op.symbol),
    pnl, pnlPct: pnl !== null && basis > 0 ? (pnl / basis) * 100 : null, qty: op.qty, entry: op.entry_price, mark: op.mark_price,
    stop: op.stop, tp: op.tp, openedAt: toMs(op.opened_at), closedAt: null,
    fees: typeof op.entry_fee_usd === "number" && Number.isFinite(op.entry_fee_usd) ? op.entry_fee_usd : null,
    source: b.bot_id, proofUrl: `/bots/trade/${encodeURIComponent(op.trade_id)}`,
  };
}

export interface AlphaAccount {
  loading: boolean;
  /** Reported PAPER account equity (cash + collateral + recorded open P&L − shortfall); null when unavailable. */
  equity: number | null;
  /** Net deposits − withdrawals of PAPER capital (never P&L). */
  funded: number | null;
  /** Ledger net realized P&L (after fees), all time. */
  realized: number | null;
  unrealized: number | null;
  active: boolean;
  closed: VerifiedTrade[];
  open: TradeItem[];
  items: TradeItem[];
  /** Cumulative realized P&L of the returned closed trades (not account equity: equity history is not recorded). */
  series: SeriesPoint[];
  verified: VerifiedState;
  stale: boolean;
  /** True when the closed-trade history covers every closed trade (the chart and calendar are complete). */
  completeHistory: boolean;
}

export function buildAccount(args: {
  portfolio: { active: boolean; totals: { equity_usd?: number | null; net_funding_usd: number; net_realized_pnl_usd?: number; realized_pnl_usd: number; unrealized_pnl_usd: number | null } } | null | undefined;
  legacyOpen: AlphaPaperPosition[];
  bots: Bot[];
  verified: VerifiedState;
  loading: boolean;
  stale: boolean;
  now: number;
}): AlphaAccount {
  const { portfolio, legacyOpen, bots, verified, loading, stale, now } = args;
  const equity = portfolio?.active && typeof portfolio.totals.equity_usd === "number" ? portfolio.totals.equity_usd : null;
  const funded = portfolio?.active ? portfolio.totals.net_funding_usd : null;
  const closed = verified.data?.trades ?? [];
  const open = [
    ...legacyOpen.map(legacyOpenItem),
    ...bots.filter((b) => b.ledger_api === "bot").flatMap((b) => b.open_positions.map((op) => botOpenItem(b, op))),
  ];
  const items = [...open, ...closed.map(closedItem)];
  const lt = verified.data?.lifetime;
  return {
    loading, equity, funded, active: !!portfolio?.active,
    realized: portfolio?.active ? portfolio.totals.net_realized_pnl_usd ?? portfolio.totals.realized_pnl_usd : null,
    unrealized: portfolio?.active ? portfolio.totals.unrealized_pnl_usd : null,
    closed, open, items,
    series: realizedSeries(closed, now),
    verified, stale,
    completeHistory: !!lt?.complete && !verified.data?.truncated && closed.length >= lt.closed_trades,
  };
}

/** The account for the redesigned pages, from the shared stores. `now` is rounded to the minute so memoised views stay stable. */
export function useAlphaAccount(): AlphaAccount {
  const { state } = useDash();
  const { fleet } = useFleet();
  const verified = useFundedVerified(useVerified());
  const d = state.data;
  const minute = Math.floor((state.lastSuccessAt ?? Date.now()) / 60_000) * 60_000 + 59_999;
  return useMemo(() => buildAccount({
    portfolio: d?.portfolio ?? null,
    legacyOpen: d?.paper?.positions ?? [],
    bots: fleet?.available ? fleet.bots : [],
    verified,
    loading: (state.status === "loading" && !d) || verified.status === "loading",
    stale: state.status === "stale" || state.status === "error" || !!verified.stale,
    now: Math.max(minute, Date.now() - 60_000),
  }), [d, fleet, verified, state.status, minute]);
}

/** "SOLUSD · 5m": the Worker already sends the timeframe with its unit ("5m"). */
export const botMarket = (b: { symbol: string; timeframe: string }) => `${b.symbol} · ${b.timeframe}`;
/** The bot's real state from its own engine report (Paused, Engine offline…), never its registry status: ACTIVE only means registered. */
export const botStateText = (b: Bot, nowMs = Date.now()) => engineStatus(b, nowMs).label;
