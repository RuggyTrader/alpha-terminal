// Redesigned Home: the funded PAPER portfolio, Robinhood-style. Value header with rolling digits, an interactive chart with
// history scrubbing, Crypto / Stocks / Futures shortcuts and expandable open positions. There is deliberately no
// "Available cash" section (removed by the approved redesign). Everything is PAPER: no real money, no broker orders.

import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { NA, price, signedMoney, stamp } from "../fmt";
import { useAlphaAccount, type AlphaAccount } from "./data";
import { ASSET_CLASSES, changeOf, MOTION, rangeSeries, todayChange, type AssetClass, type ChartRange, type TradeItem } from "./model";
import { PortfolioChart } from "./PortfolioChart";
import { RollingMoney, RollingPnl } from "./Rolling";

const RANGE_TEXT: Record<ChartRange, string> = { "1D": "Today", "1W": "Past week", "1M": "Past month", "3M": "Past 3 months", "1Y": "Past year", ALL: "All time" };

/** Green/red flash of the portfolio value when Home opens (once per mount, 950 ms), by today's direction. */
export function useOpeningFlash(ready: boolean, direction: number | null): "" | "pf-flash-up" | "pf-flash-down" {
  const [cls, setCls] = useState<"" | "pf-flash-up" | "pf-flash-down">("");
  const done = useRef(false);
  useEffect(() => {
    if (!ready || done.current || direction === null || direction === 0) return;
    done.current = true;
    setCls(direction > 0 ? "pf-flash-up" : "pf-flash-down");
  }, [ready, direction]);
  // The flash ends after 950 ms. Keyed on the class (not on the data) so a data refresh or a re-run of effects can
  // never cancel the timer and leave the value coloured.
  useEffect(() => {
    if (!cls) return;
    const t = window.setTimeout(() => setCls(""), MOTION.openFlashMs);
    return () => window.clearTimeout(t);
  }, [cls]);
  return cls;
}

export function ShortcutTiles({ acct }: { acct: AlphaAccount }) {
  const by = (a: AssetClass) => {
    const open = acct.open.filter((x) => x.asset === a);
    const closed = acct.items.filter((x) => x.asset === a && x.status === "CLOSED");
    const net = closed.reduce((s, x) => s + (x.pnl ?? 0), 0);
    return { open: open.length, closed: closed.length, net };
  };
  return (
    <nav className="ax-shortcuts" aria-label="Markets">
      {ASSET_CLASSES.map((a) => {
        const s = by(a.id);
        return (
          <Link key={a.id} to={`/trades?asset=${a.id}`} className={`ax-short ax-short-${a.id} m-press`}>
            <span className="ax-short-ic" aria-hidden>{a.id === "crypto" ? "₿" : a.id === "stocks" ? "▲" : "◆"}</span>
            <b>{a.label}</b>
            <span className="ax-short-sub">{s.open} open · {s.closed} closed</span>
            {s.closed ? <span className={`ax-short-pnl t-${s.net > 0 ? "pos" : s.net < 0 ? "neg" : "flat"}`}>{signedMoney(s.net)}</span> : <span className="ax-short-pnl muted">No trades yet</span>}
          </Link>
        );
      })}
    </nav>
  );
}

export function PositionRow({ x, open, onToggle }: { x: TradeItem; open: boolean; onToggle: () => void }) {
  const id = `pos-${x.key.replace(/[^a-z0-9]/gi, "-")}`;
  return (
    <li className={`ax-pos ${open ? "is-open" : ""}`}>
      <button type="button" className="ax-pos-head" aria-expanded={open} aria-controls={id} onClick={onToggle}>
        <span className={`ax-side ax-side-${x.side.toLowerCase()}`}>{x.side}</span>
        <span className="ax-pos-sym"><b>{x.symbol}</b><i>{x.qty === null ? x.source ?? "" : `${x.qty} · ${x.source ?? ""}`}</i></span>
        <span className="ax-pos-pnl">{x.pnl === null ? <span className="na">{NA}</span> : <RollingPnl value={x.pnl} pct={x.pnlPct} />}</span>
        <span className="ax-chev" aria-hidden>›</span>
      </button>
      <div id={id} className="ax-pos-body" hidden={!open}>
        <dl>
          <div><dt>Entry</dt><dd>{x.entry === null ? NA : price(x.entry)}</dd></div>
          <div><dt>Mark</dt><dd>{x.mark === null ? NA : price(x.mark)}</dd></div>
          <div><dt>Stop</dt><dd>{x.stop === null ? NA : price(x.stop)}</dd></div>
          <div><dt>Target</dt><dd>{x.tp === null ? NA : price(x.tp)}</dd></div>
          <div><dt>Opened</dt><dd>{Number.isFinite(x.openedAt) ? stamp(new Date(x.openedAt).toISOString()) : NA}</dd></div>
          <div><dt>Market</dt><dd>{ASSET_CLASSES.find((a) => a.id === x.asset)?.label}</dd></div>
        </dl>
        <p className="ax-note">{!x.key.startsWith("b:") ? "Recorded open P&L from the ALPHA PAPER ledger." : x.pnl === null ? (x.asset === "futures" ? "Open P&L not shown: the bot record has no contract multiplier." : "No mark yet, so no open P&L.") : "Open P&L at the last mark, before the exit fee."} Simulated PAPER position, not a broker position.</p>
        {x.proofUrl ? <Link className="ax-link" to={x.proofUrl}>Trade details →</Link> : null}
      </div>
    </li>
  );
}

export function OpenPositions({ items }: { items: TradeItem[] }) {
  const [openKey, setOpenKey] = useState<string | null>(null);
  return (
    <section className="ax-card" aria-label="Open positions">
      <header className="ax-card-h"><h2>Open positions</h2><span className="ax-count">{items.length}</span></header>
      {items.length === 0 ? (
        <p className="ax-empty">No open PAPER positions. A filled LONG or SHORT order appears here.</p>
      ) : (
        <ul className="ax-pos-list">
          {items.map((x) => <PositionRow key={x.key} x={x} open={openKey === x.key} onToggle={() => setOpenKey(openKey === x.key ? null : x.key)} />)}
        </ul>
      )}
    </section>
  );
}

export function PortfolioHeader({ acct, range, scrub }: { acct: AlphaAccount; range: ChartRange; scrub: number | null }) {
  const pts = useMemo(() => rangeSeries(acct.series, range, acct.series[acct.series.length - 1]?.t ?? Date.now()), [acct.series, range]);
  const today = todayChange(acct.series, acct.series[acct.series.length - 1]?.t ?? Date.now());
  const ch = range === "1D" ? today : changeOf(pts, scrub ?? pts.length - 1);
  const scrubCh = scrub !== null ? changeOf(pts, scrub) : null;
  const shown = scrub !== null && pts[scrub] ? pts[scrub].v : acct.equity;
  const flash = useOpeningFlash(acct.equity !== null && !acct.loading, today?.abs ?? null);
  const label = scrub !== null && pts[scrub] ? new Date(pts[scrub].t).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" }) : RANGE_TEXT[range];
  const c = scrubCh ?? ch;
  return (
    <header className="ax-pf">
      <div className="ax-pf-k">Portfolio <span className="ax-paper">PAPER</span></div>
      {acct.loading && acct.equity === null ? (
        <div className="ax-skel" aria-label="Loading portfolio" />
      ) : shown === null ? (
        <div className="ax-pf-v na">{NA}</div>
      ) : (
        <div className={`ax-pf-v ${flash}`} data-flash={flash || undefined}><RollingMoney value={shown} label="Portfolio value" /></div>
      )}
      <div className="ax-pf-ch">
        {c ? <RollingPnl value={c.abs} pct={c.pct} /> : <span className="na">{NA}</span>}
        <span className="ax-pf-when">{label}</span>
      </div>
      {acct.equity === null && !acct.loading ? <p className="ax-note">{acct.active ? "This Worker does not report PAPER account equity." : "No PAPER capital is funded yet."}</p> : null}
      {acct.stale ? <p className="ax-note ax-warn" role="status">Showing the last figures received; refreshing automatically.</p> : null}
    </header>
  );
}

export function HomeV2Page() {
  const acct = useAlphaAccount();
  const [range, setRange] = useState<ChartRange>("1M");
  const [scrub, setScrub] = useState<number | null>(null);
  const end = acct.series[acct.series.length - 1]?.t ?? Date.now();
  const pts = useMemo(() => rangeSeries(acct.series, range, end), [acct.series, range, end]);
  const ch = changeOf(pts);
  const tone = !ch || ch.abs === 0 ? "flat" : ch.abs > 0 ? "pos" : "neg";
  return (
    <div className="ax-home">
      <div className="ax-home-main">
        <PortfolioHeader acct={acct} range={range} scrub={scrub} />
        <PortfolioChart points={pts} range={range} onRange={(r) => { setRange(r); setScrub(null); }} onScrub={setScrub} tone={tone} />
        {!acct.completeHistory && acct.closed.length ? <p className="ax-note">The chart uses the {acct.closed.length} most recent closed trades the backend returned; earlier history is summarised in Results.</p> : null}
        <ShortcutTiles acct={acct} />
      </div>
      <div className="ax-home-side">
        <OpenPositions items={acct.open} />
      </div>
    </div>
  );
}
