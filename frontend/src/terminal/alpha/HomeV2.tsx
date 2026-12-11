// Redesigned Home, in the approved order: header, large centred portfolio value, centred P&L and percentage, wide
// borderless chart, period filters, Crypto / Stocks / Futures shortcuts, compact expandable open positions.
// There is deliberately no Available Cash section (or any substitute). Everything is PAPER: no real money.
//
// Financial integrity: the value is the backend-reported equity now. When the Worker records equity history
// (equity.ts), the chart plots the recorded total equity and scrubbing shows the recorded balance, the $ P&L (Δequity −
// net deposits) and the time-weighted % at that minute; release restores the current figures. Before recording began,
// or where it is not recorded, the chart falls back to cumulative realized P&L and says so. Nothing is ever invented:
// gaps stay gaps and unknown values are shown as N/A.

import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AssetLogo } from "../components/AssetLogo";
import { money, NA, price, stamp } from "../fmt";
import { useAlphaAccount, type AlphaAccount } from "./data";
import { equityChange, equitySeries, isValued, useEquityHistory, type EquityHistory, type EquityState } from "./equity";
import { MarketIcon } from "./glyphs";
import { ASSET_CLASSES, assetName, changeOf, MOTION, rangeSeries, rangeStart, type ChartRange, type Change, type SeriesPoint, type TradeItem } from "./model";
import { PortfolioChart } from "./PortfolioChart";
import { RollingMoney, RollingPnl } from "./Rolling";
import { onOpeningFlash, takeOpeningFlash } from "./session";

export const RANGE_TEXT: Record<ChartRange, string> = {
  "1D": "Today", "1W": "Past week", "1M": "Past month", "3M": "Past 3 months", YTD: "Year to date", "1Y": "Past year", ALL: "All time",
};

/**
 * The opening flash: green or red once (950 ms) when the app opens on Home and the account's trading result moved since
 * the previous session (session.ts). Never on polling, page switches, remounts or scrubbing.
 */
export function useOpeningFlash(): "" | "pf-flash-up" | "pf-flash-down" {
  const [cls, setCls] = useState<"" | "pf-flash-up" | "pf-flash-down">("");
  useEffect(() => {
    const pull = () => { const d = takeOpeningFlash(); if (d) setCls(d > 0 ? "pf-flash-up" : "pf-flash-down"); };
    pull();
    return onOpeningFlash(pull);
  }, []);
  useEffect(() => {
    if (!cls) return;
    const t = window.setTimeout(() => setCls(""), MOTION.openFlashMs);
    return () => window.clearTimeout(t);
  }, [cls]);
  return cls;
}

export function ShortcutTiles() {
  return (
    <nav className="ax-shortcuts" aria-label="Markets">
      {ASSET_CLASSES.map((a) => (
        <Link key={a.id} to={`/markets/${a.id}`} className={`ax-short ax-short-${a.id} m-press`}>
          <span className="ax-short-ic" aria-hidden><MarketIcon kind={a.id} /></span>
          <b>{a.label}</b>
        </Link>
      ))}
    </nav>
  );
}

export const toneOf = (v: number | null | undefined): "pos" | "neg" | "flat" => (v === null || v === undefined || Math.round(v * 100) === 0 ? "flat" : v > 0 ? "pos" : "neg");

export function PositionRow({ x, open, onToggle }: { x: TradeItem; open: boolean; onToggle: () => void }) {
  const id = `pos-${x.key.replace(/[^a-z0-9]/gi, "-")}`;
  const name = assetName(x.symbol);
  const value = x.qty !== null && x.mark !== null && x.asset !== "futures" ? x.qty * x.mark : null;
  return (
    <li className={`ax-pos ${open ? "is-open" : ""}`}>
      <button type="button" className="ax-pos-head" aria-expanded={open} aria-controls={id} onClick={onToggle}>
        <AssetLogo of={x.symbol} size={30} className="ax-pos-logo" />
        <span className="ax-pos-sym"><b>{name ?? x.symbol}</b><i>{name ? `${x.symbol} · ` : ""}<span className={`ax-dir ax-dir-${x.side.toLowerCase()}`}>{x.side === "LONG" ? "Long" : "Short"}</span></i></span>
        <span className="ax-pos-pnl">
          {x.pnl === null ? <span className="na">{NA}</span> : <RollingPnl value={x.pnl} stacked pct={x.pnlPct} />}
        </span>
        <span className="ax-chev" aria-hidden>›</span>
      </button>
      <div id={id} className="ax-pos-body" hidden={!open}>
        <dl>
          <div><dt>Position value</dt><dd>{value === null ? NA : money(value)}</dd></div>
          <div><dt>Entry price</dt><dd>{x.entry === null ? NA : price(x.entry)}</dd></div>
          <div><dt>Current price</dt><dd>{x.mark === null ? NA : price(x.mark)}</dd></div>
          <div><dt>Size</dt><dd>{x.qty === null ? NA : `${x.qty}${x.asset === "futures" ? " contracts" : ""}`}</dd></div>
          <div><dt>Direction</dt><dd>{x.side === "LONG" ? "Long" : "Short"}</dd></div>
          <div><dt>Fees</dt><dd>{x.fees === null ? NA : money(x.fees)}</dd></div>
          <div><dt>Stop loss</dt><dd>{x.stop === null ? NA : price(x.stop)}</dd></div>
          <div><dt>Take profit</dt><dd>{x.tp === null ? NA : price(x.tp)}</dd></div>
          <div><dt>Account / strategy</dt><dd>{x.source ?? NA}</dd></div>
          <div><dt>Opened</dt><dd>{Number.isFinite(x.openedAt) ? stamp(new Date(x.openedAt).toISOString()) : NA}</dd></div>
        </dl>
        <p className="ax-note">
          {!x.key.startsWith("b:") ? "Recorded open P&L from the ALPHA PAPER ledger." : x.pnl === null ? (x.asset === "futures" ? "Open P&L N/A: this contract's multiplier is not known to the terminal." : "No mark yet, so no open P&L.") : `Open P&L at the last mark, before the exit fee${x.asset === "futures" ? ", using the exchange contract multiplier; % of the collateral reserved" : ""}.`}
          {" "}Leverage is not recorded. Simulated PAPER position, not a broker position.
        </p>
        {x.proofUrl ? <Link className="ax-link" to={x.proofUrl}>Verified trade evidence →</Link> : null}
      </div>
    </li>
  );
}

export function OpenPositions({ items }: { items: TradeItem[] }) {
  const [openKey, setOpenKey] = useState<string | null>(null);
  return (
    <section className="ax-positions" aria-label="Open positions">
      <header className="ax-card-h"><h2>Open positions</h2><span className="ax-count">{items.length}</span></header>
      {items.length === 0 ? (
        <p className="ax-empty">No open PAPER positions.</p>
      ) : (
        <ul className="ax-pos-list">
          {items.map((x) => <PositionRow key={x.key} x={x} open={openKey === x.key} onToggle={() => setOpenKey(openKey === x.key ? null : x.key)} />)}
        </ul>
      )}
    </section>
  );
}

/** The P&L for the selected period: all time is equity − net deposits (includes open P&L); other periods are realized. */
export function periodChange(acct: AlphaAccount, range: ChartRange, pts: AlphaAccount["series"], scrub: number | null): { change: Change | null; basis: string } {
  if (scrub !== null) return { change: changeOf(pts, scrub, acct.funded), basis: "Realized" };
  if (range === "ALL") {
    if (acct.equity === null || acct.funded === null) return { change: null, basis: "" };
    const abs = Math.round((acct.equity - acct.funded) * 100) / 100;
    return { change: { abs, pct: acct.funded > 0 ? (abs / acct.funded) * 100 : null }, basis: "Equity − net deposits" };
  }
  if (pts.length) return { change: changeOf(pts, pts.length - 1, acct.funded), basis: "Realized" };
  return { change: acct.equity !== null ? { abs: 0, pct: acct.funded ? 0 : null } : null, basis: "Realized" };
}

const fmtWhen = (t: number) => new Date(t).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
const fmtDay = (t: number) => new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });

/** What the header shows: current or (while scrubbing) recorded figures. */
export interface HeaderView { value: number | null; change: Change | null; when: string; basis: string; notes: string[] }

/** Header figures from recorded equity history: scrub index → that minute's recorded balance; null → live account. */
export function equityView(acct: AlphaAccount, h: EquityHistory, range: ChartRange, scrub: number | null, now = Date.now()): HeaderView {
  const pts = equitySeries(h);
  const notes: string[] = [];
  if (scrub !== null && pts[scrub]) {
    const p = pts[scrub].eq, c = equityChange(h, scrub);
    // A STALE minute has no unit value (D5); a STALE hour or day closed on a verified value but contains stale minutes.
    const staleMinute = p.status === "STALE" && p.nav === null;
    if (staleMinute) notes.push("Valued with a price older than two minutes at this time; excluded from returns, so no %.");
    else if (p.status === "STALE") notes.push("Some minutes in this period were valued with prices older than two minutes; they are excluded from returns.");
    if (p.status === "PARTIAL") notes.push("Part of this period was not recorded.");
    if (c && c.pct === null && !staleMinute) notes.push("No % across a ledger reset or exhausted capital.");
    return { value: p.equity, change: c ? { abs: c.abs, pct: c.pct } : null, when: fmtWhen(p.t), basis: !c || c.pct === null ? "Recorded value" : c.approx ? "Time-weighted ≈" : "Time-weighted", notes };
  }
  const c = equityChange(h, null, { equity: acct.equity, funded: acct.funded });
  const from = rangeStart(range, now);
  const started = h.started_at ? Date.parse(h.started_at) : null;
  const sinceStart = started !== null && (h.baseline_kind === "first_recorded" || (!isValued(h.baseline) && (from === null || started > from)));
  if (c?.asOf) notes.push(`% as of ${new Date(c.asOf).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })}: money moved since the last recorded minute.`);
  if (c && c.pct === null) notes.push("No % across a ledger reset or exhausted capital.");
  return {
    value: acct.equity, change: c ? { abs: c.abs, pct: c.pct } : null,
    when: sinceStart && started !== null ? `Since recording began · ${fmtDay(started)}` : RANGE_TEXT[range],
    basis: c?.approx ? "Time-weighted ≈" : "Time-weighted", notes,
  };
}

export function PortfolioHeader({ acct, range, pts, scrub, view }: { acct: AlphaAccount; range: ChartRange; pts: AlphaAccount["series"]; scrub: number | null; view?: HeaderView | null }) {
  const flash = useOpeningFlash();
  const legacy = periodChange(acct, range, pts, scrub);
  const change = view ? view.change : legacy.change, basis = view ? view.basis : legacy.basis;
  const value = view ? view.value : acct.equity;
  const when = view ? view.when : scrub !== null && pts[scrub] ? fmtWhen(pts[scrub].t) : RANGE_TEXT[range];
  return (
    <header className="ax-pf">
      <div className="ax-pf-k">Total portfolio value <span className="ax-paper">PAPER</span></div>
      {acct.loading && acct.equity === null ? (
        <div className="ax-skel ax-skel-v" aria-label="Loading portfolio" />
      ) : value === null ? (
        <div className="ax-pf-v na">{NA}</div>
      ) : (
        <div className={`ax-pf-v ${flash}`} data-flash={flash || undefined} data-scrub={scrub !== null || undefined}><RollingMoney value={value} label={scrub !== null && view ? "Recorded portfolio value" : "Total portfolio value"} /></div>
      )}
      <div className="ax-pf-ch">
        {change ? <RollingPnl value={change.abs} pct={change.pct} /> : <span className="na">{NA}</span>}
      </div>
      <div className="ax-pf-when">{basis ? `${basis} · ` : ""}{when}</div>
      {view ? view.notes.map((n) => <p key={n} className="ax-note ax-pf-hint">{n}</p>) : null}
      {!view && scrub !== null ? <p className="ax-note ax-pf-hint">The value above is current equity. Past total equity is not recorded.</p> : null}
      {acct.equity === null && !acct.loading ? <p className="ax-note">{acct.active ? "This Worker does not report PAPER account equity." : "No PAPER capital is funded yet."}</p> : null}
      {acct.stale ? <p className="ax-note ax-warn" role="status">Showing the last figures received; refreshing automatically.</p> : null}
    </header>
  );
}

/** Why the recorded equity chart is not shown (the realized fallback is), in plain words. */
export function equityUnavailableNote(eq: EquityState): string {
  const h = eq.data;
  if (eq.status === "loading") return "";
  if (eq.status === "unsupported" || !h || h.installed === false) return "Equity history is not recorded by this Worker yet.";
  if (!h.started_at) return h.recording ? "Equity history recording is on; the first minute has not been recorded yet." : "Equity history recording is off, so past total equity is not available.";
  return `Equity history is recorded from ${fmtWhen(Date.parse(h.started_at))}; this period has fewer than two recorded values.`;
}

/** The chart and header model for Home: recorded equity when there are at least two recorded values, else realized P&L. */
export function homeModel(acct: AlphaAccount, eq: EquityState, range: ChartRange, scrub: number | null, now = Date.now()) {
  const eqPts: SeriesPoint[] = eq.data ? equitySeries(eq.data) : [];
  if (eq.data && eqPts.length >= 2) {
    const view = equityView(acct, eq.data, range, scrub, now);
    const tone = toneOf(equityChange(eq.data, null, { equity: acct.equity, funded: acct.funded })?.abs);
    return { mode: "equity" as const, points: eqPts, view, tone, label: "Recorded portfolio value", note: "" };
  }
  const end = acct.series[acct.series.length - 1]?.t ?? now;
  const pts = rangeSeries(acct.series, range, end);
  const { change } = periodChange(acct, range, pts, null);
  return { mode: "realized" as const, points: pts, view: null, tone: toneOf(change?.abs), label: "Realized P&L history", note: equityUnavailableNote(eq) };
}

export function HomeV2Page() {
  const acct = useAlphaAccount();
  const [range, setRange] = useState<ChartRange>("1M");
  const [scrub, setScrub] = useState<number | null>(null);
  const eq = useEquityHistory(range);
  const m = useMemo(() => homeModel(acct, eq, range, scrub), [acct, eq, range, scrub]);
  return (
    <div className="ax-home">
      <div className="ax-home-main">
        <PortfolioHeader acct={acct} range={range} pts={m.mode === "realized" ? m.points : []} scrub={scrub} view={m.view} />
        <PortfolioChart points={m.points} range={range} onRange={(r) => { setRange(r); setScrub(null); }} onScrub={setScrub} tone={m.tone} label={m.label}
          empty={m.mode === "realized" && m.note && m.points.length < 2 ? m.note : undefined} />
        {m.mode === "equity" ? (
          <p className="ax-note ax-chart-note">
            Chart: recorded total PAPER equity, one value per minute while recording (hourly and daily summaries for longer periods). % is time-weighted, so deposits and withdrawals are not returns. Gaps are unrecorded time; nothing before recording began is drawn.
          </p>
        ) : (
          <p className="ax-note ax-chart-note">
            Chart: cumulative realized P&amp;L of closed PAPER trades, after fees. {m.note || "Past total equity, open P&L and deposit timing are not drawn."}
            {!acct.completeHistory && acct.closed.length ? ` It covers the ${acct.closed.length} most recent closed trades returned.` : ""}
          </p>
        )}
        <ShortcutTiles />
      </div>
      <div className="ax-home-side">
        <OpenPositions items={acct.open} />
      </div>
    </div>
  );
}
