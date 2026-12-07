// Redesigned Trades: every funded PAPER trade (open positions + closed trades, each once) with filters and ONE sorting
// button that cycles Newest → Oldest → P&L high→low → P&L low→high → Symbol A→Z. The detailed per-bot records (pending
// orders, rejections, legacy signals / risk / intents) stay available unchanged under "Bot & engine records".

import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { NA, stamp } from "../fmt";
import { useAlphaAccount } from "./data";
import { ASSET_CLASSES, EMPTY_FILTER, filterTrades, nextSort, SORTS, sortTrades, type AssetClass, type SortId, type TradeFilter, type TradeItem } from "./model";
import { RollingPnl } from "./Rolling";

function Chips<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: { id: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="ax-chips" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.id} type="button" role="radio" aria-checked={value === o.id} className={value === o.id ? "on" : ""} onClick={() => onChange(o.id)}>{o.label}</button>
      ))}
    </div>
  );
}

export function TradeRowV2({ x }: { x: TradeItem }) {
  const t = x.closedAt ?? x.openedAt;
  const body = (
    <>
      <span className={`ax-side ax-side-${x.side.toLowerCase()}`}>{x.side}</span>
      <span className="ax-tr-sym"><b>{x.symbol}</b><i>{x.status === "OPEN" ? "Open" : "Closed"} · {Number.isFinite(t) ? stamp(new Date(t).toISOString()) : NA}{x.source ? ` · ${x.source}` : ""}</i></span>
      <span className="ax-tr-pnl">{x.pnl === null ? <span className="na">{NA}</span> : <RollingPnl value={x.pnl} pct={x.pnlPct} />}</span>
    </>
  );
  return <li className={`ax-tr ax-tr-${x.status.toLowerCase()}`}>{x.proofUrl ? <Link to={x.proofUrl} className="ax-tr-in">{body}</Link> : <div className="ax-tr-in">{body}</div>}</li>;
}

const isAsset = (v: string | null): v is AssetClass => v === "crypto" || v === "stocks" || v === "futures";

export function TradesV2Page() {
  const acct = useAlphaAccount();
  const [params, setParams] = useSearchParams();
  const asset = params.get("asset");
  const [f, setF] = useState<TradeFilter>({ ...EMPTY_FILTER, asset: isAsset(asset) ? asset : "ALL" });
  const [sort, setSort] = useState<SortId>("newest");
  const set = (patch: Partial<TradeFilter>) => {
    const next = { ...f, ...patch };
    setF(next);
    if ("asset" in patch) {
      const p = new URLSearchParams(params);
      if (next.asset === "ALL") p.delete("asset"); else p.set("asset", next.asset);
      setParams(p, { replace: true });
    }
  };
  const rows = useMemo(() => sortTrades(filterTrades(acct.items, f), sort), [acct.items, f, sort]);
  const active = (f.status !== "ALL" ? 1 : 0) + (f.asset !== "ALL" ? 1 : 0) + (f.side !== "ALL" ? 1 : 0) + (f.outcome !== "ALL" ? 1 : 0) + (f.query ? 1 : 0);
  const sortLabel = SORTS.find((s) => s.id === sort)!.label;

  return (
    <div className="ax-page">
      <header className="ax-page-h">
        <h1>Trades</h1>
        <button type="button" className="ax-sort m-press" onClick={() => setSort(nextSort(sort))} aria-label={`Sort: ${sortLabel}. Tap for the next order.`} data-sort={sort}>
          <span aria-hidden>⇅</span> {sortLabel}
        </button>
      </header>
      <div className="ax-filters">
        <input className="ax-search" type="search" placeholder="Search symbol or bot" value={f.query} onChange={(e) => set({ query: e.target.value })} aria-label="Search trades" />
        <Chips label="Status" value={f.status} onChange={(v) => set({ status: v })} options={[{ id: "ALL", label: "All" }, { id: "OPEN", label: "Open" }, { id: "CLOSED", label: "Closed" }]} />
        <Chips label="Market" value={f.asset} onChange={(v) => set({ asset: v })} options={[{ id: "ALL" as const, label: "All markets" }, ...ASSET_CLASSES]} />
        <Chips label="Direction" value={f.side} onChange={(v) => set({ side: v })} options={[{ id: "ALL", label: "Long & short" }, { id: "LONG", label: "Long" }, { id: "SHORT", label: "Short" }]} />
        <Chips label="Outcome" value={f.outcome} onChange={(v) => set({ outcome: v })} options={[{ id: "ALL", label: "Any result" }, { id: "WIN", label: "Winners" }, { id: "LOSS", label: "Losers" }]} />
        {active ? <button type="button" className="ax-clear" onClick={() => { setF(EMPTY_FILTER); setParams(new URLSearchParams(), { replace: true }); }}>Clear {active} filter{active > 1 ? "s" : ""}</button> : null}
      </div>
      <p className="ax-meta">{rows.length} of {acct.items.length} trades · funded PAPER ledger only (Strategy Mirror hypotheticals are never listed)</p>
      {acct.loading && !acct.items.length ? <div className="ax-skel ax-skel-list" aria-label="Loading trades" />
        : rows.length === 0 ? <p className="ax-empty">{acct.items.length ? "No trades match these filters." : "No funded PAPER trades yet."}</p>
        : <ul className="ax-tr-list">{rows.map((x) => <TradeRowV2 key={x.key} x={x} />)}</ul>}
      {acct.verified.data?.truncated ? <p className="ax-note">The backend returned the most recent closed trades only; lifetime totals are in Results.</p> : null}
      <Link to="/trades/records" className="ax-row-link">Bot &amp; engine records <span>pending orders, rejections, signals, risk decisions →</span></Link>
    </div>
  );
}
