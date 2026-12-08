// Redesigned Trades: every funded PAPER trade (open positions + closed trades, each once). Outcome filter All / Wins /
// Losses, market and status filters, and ONE sorting button that cycles exactly Recent → Highest P&L % → Lowest P&L %
// → Highest $ profit → Recent. Each row expands; its evidence page holds the verified fills, fees and proof. The trophy
// opens the P&L card editor. Per-bot records (orders, rejections, signals, risk) stay under "Bot & engine records".

import { useMemo, useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { AssetLogo } from "../components/AssetLogo";
import { money, NA, stamp } from "../fmt";
import { useAlphaAccount } from "./data";
import { SortIcon, TrophyIcon } from "./glyphs";
import { ASSET_CLASSES, assetName, EMPTY_FILTER, filterTrades, nextSort, SORTS, sortTrades, type AssetClass, type SortId, type TradeFilter, type TradeItem } from "./model";
import { RollingPnl } from "./Rolling";
import { ShareEditor } from "./ShareEditor";

function Chips<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: { id: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="ax-chips" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.id} type="button" role="radio" aria-checked={value === o.id} className={value === o.id ? "on" : ""} onClick={() => onChange(o.id)}>{o.label}</button>
      ))}
    </div>
  );
}

export function TradeRowV2({ x, open, onToggle }: { x: TradeItem; open?: boolean; onToggle?: () => void }) {
  const t = x.closedAt ?? x.openedAt;
  const id = `tr-${x.key.replace(/[^a-z0-9]/gi, "-")}`;
  const name = assetName(x.symbol);
  return (
    <li className={`ax-tr ax-tr-${x.status.toLowerCase()} ${open ? "is-open" : ""}`}>
      <button type="button" className="ax-tr-in" aria-expanded={!!open} aria-controls={id} onClick={onToggle}>
        <AssetLogo of={x.symbol} size={28} className="ax-pos-logo" />
        <span className="ax-tr-sym">
          <b>{name ?? x.symbol} <span className={`ax-dir ax-dir-${x.side.toLowerCase()}`}>{x.side === "LONG" ? "Long" : "Short"}</span></b>
          <i>{x.status === "OPEN" ? "Open" : "Closed"} · {Number.isFinite(t) ? stamp(new Date(t).toISOString()) : NA}{x.source ? ` · ${x.source}` : ""}</i>
        </span>
        <span className="ax-tr-pnl">{x.pnl === null ? <span className="na">{NA}</span> : <RollingPnl value={x.pnl} pct={x.pnlPct} stacked />}</span>
      </button>
      <div id={id} className="ax-tr-body" hidden={!open}>
        <dl>
          <div><dt>Symbol</dt><dd>{x.symbol}</dd></div>
          <div><dt>Opened</dt><dd>{Number.isFinite(x.openedAt) ? stamp(new Date(x.openedAt).toISOString()) : NA}</dd></div>
          <div><dt>Closed</dt><dd>{x.closedAt !== null && Number.isFinite(x.closedAt) ? stamp(new Date(x.closedAt).toISOString()) : x.status === "OPEN" ? "Open" : NA}</dd></div>
          <div><dt>Fees</dt><dd>{x.fees === null ? NA : money(x.fees)}</dd></div>
          <div><dt>Account / strategy</dt><dd>{x.source ?? NA}</dd></div>
          <div><dt>P&amp;L basis</dt><dd>{x.status === "OPEN" ? "Open, at last mark" : "Ledger net, after fees"}</dd></div>
        </dl>
        {x.proofUrl ? <Link className="ax-link" to={x.proofUrl}>Fills, entries, exits, fees and proof →</Link> : <p className="ax-note">No evidence page for this record.</p>}
      </div>
    </li>
  );
}

const isAsset = (v: string | null): v is AssetClass => v === "crypto" || v === "stocks" || v === "futures";

/** Links from the earlier Trades hub (?view=…, ?bot=, ?signal=; Home, Bots, bot charts, trade proofs, notifications)
 * open the page that now holds that view, with their bot or signal filter. Null: this page. */
export function legacyTradesTarget(params: URLSearchParams): string | null {
  const view = params.get("view");
  const q = new URLSearchParams();
  for (const k of ["bot", "signal"]) { const v = params.get(k); if (v) q.set(k, v); }
  const qs = q.toString() ? `?${q.toString()}` : "";
  if (view === "performance") return `/performance${qs}`;
  if (view === "activity") return "/activity";
  if (view === "records" || (!view && qs)) return `/trades/records${qs}`;
  return null;
}

export function TradesV2Page() {
  const [params] = useSearchParams();
  const legacy = legacyTradesTarget(params);
  return legacy ? <Navigate to={legacy} replace /> : <TradesList />;
}

function TradesList() {
  const acct = useAlphaAccount();
  const [params, setParams] = useSearchParams();
  const asset = params.get("asset");
  const [f, setF] = useState<TradeFilter>({ ...EMPTY_FILTER, asset: isAsset(asset) ? asset : "ALL" });
  const [sort, setSort] = useState<SortId>("recent");
  const [openKey, setOpenKey] = useState<string | null>(null);
  const [sharing, setSharing] = useState(false);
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
  const cur = SORTS.find((s) => s.id === sort)!;

  return (
    <div className="ax-page">
      <header className="ax-page-h">
        <h1>Trades</h1>
        <div className="ax-page-actions">
          <button type="button" className={`ax-sort t-${cur.tone} m-press`} onClick={() => setSort(nextSort(sort))} aria-label={`Sort: ${cur.label}. Tap for the next order.`} data-sort={sort}>
            <SortIcon /> {cur.label}
          </button>
          <button type="button" className="ax-trophy m-press" onClick={() => setSharing(true)} disabled={!acct.closed.length} aria-label="Share P&L card" title="Share P&L card"><TrophyIcon /></button>
        </div>
      </header>
      <Chips label="Outcome" value={f.outcome} onChange={(v) => set({ outcome: v })} options={[{ id: "ALL", label: "All" }, { id: "WIN", label: "Wins" }, { id: "LOSS", label: "Losses" }]} />
      <details className="ax-more-filters" open={f.status !== "ALL" || f.asset !== "ALL" || f.side !== "ALL" || !!f.query}>
        <summary>More filters</summary>
        <div className="ax-filters">
          <input className="ax-search" type="search" placeholder="Search symbol or bot" value={f.query} onChange={(e) => set({ query: e.target.value })} aria-label="Search trades" />
          <Chips label="Market" value={f.asset} onChange={(v) => set({ asset: v })} options={[{ id: "ALL" as const, label: "All markets" }, ...ASSET_CLASSES]} />
          <Chips label="Status" value={f.status} onChange={(v) => set({ status: v })} options={[{ id: "ALL", label: "Open & closed" }, { id: "OPEN", label: "Open" }, { id: "CLOSED", label: "Closed" }]} />
          <Chips label="Direction" value={f.side} onChange={(v) => set({ side: v })} options={[{ id: "ALL", label: "Long & short" }, { id: "LONG", label: "Long" }, { id: "SHORT", label: "Short" }]} />
        </div>
      </details>
      {active ? <button type="button" className="ax-clear" onClick={() => { setF(EMPTY_FILTER); setParams(new URLSearchParams(), { replace: true }); }}>Clear {active} filter{active > 1 ? "s" : ""}</button> : null}
      <p className="ax-meta">{rows.length} of {acct.items.length} trades · funded PAPER ledger only (Strategy Mirror hypotheticals are never listed)</p>
      {acct.loading && !acct.items.length ? <div className="ax-skel ax-skel-list" aria-label="Loading trades" />
        : rows.length === 0 ? <p className="ax-empty">{acct.items.length ? "No trades match these filters." : "No funded PAPER trades yet."}</p>
        : <ul className="ax-tr-list">{rows.map((x) => <TradeRowV2 key={x.key} x={x} open={openKey === x.key} onToggle={() => setOpenKey(openKey === x.key ? null : x.key)} />)}</ul>}
      {acct.verified.data?.truncated ? <p className="ax-note">The backend returned the most recent closed trades only; lifetime totals are in Results.</p> : null}
      <Link to="/trades/records" className="ax-row-link">Bot &amp; engine records <span>pending orders, rejections, signals, risk decisions →</span></Link>
      {sharing ? <ShareEditor trades={acct.closed} funded={acct.funded} onClose={() => setSharing(false)} /> : null}
    </div>
  );
}
