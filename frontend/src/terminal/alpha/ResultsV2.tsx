// Redesigned Results with three separate tabs (Overview, Calendar, Statistics) and the P&L share editor.
// Lifetime headline figures come from the backend's authoritative lifetime aggregate (never inferred from a bounded list);
// calendar and statistics use the closed trades returned, and say so when that list is not the complete history.

import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { money, NA, pct, signedMoney } from "../fmt";
import { computeMetrics, lifetimeMetrics } from "../performance";
import { EquityCurve } from "../pages/Performance";
import { useAlphaAccount, type AlphaAccount } from "./data";
import { cellMoney, computeStats, dailyPnl, holdText, monthGrid, monthTotal } from "./model";
import { RollingPnl } from "./Rolling";
import { ShareEditor } from "./ShareEditor";

export type ResultsTab = "overview" | "calendar" | "statistics";
const TABS: { id: ResultsTab; label: string }[] = [
  { id: "overview", label: "Overview" }, { id: "calendar", label: "Calendar" }, { id: "statistics", label: "Statistics" },
];
const isTab = (v: string | null): v is ResultsTab => v === "overview" || v === "calendar" || v === "statistics";

function Tile({ k, v, t, note }: { k: string; v: string; t?: "pos" | "neg" | "flat"; note?: string }) {
  return (
    <div className="ax-tile">
      <span>{k}</span>
      <b className={`${t ? `t-${t}` : ""} ${v === NA ? "na" : ""}`}>{v}</b>
      {note ? <i>{note}</i> : null}
    </div>
  );
}
const toneOf = (v: number | null | undefined) => (v === null || v === undefined || v === 0 ? "flat" : v > 0 ? "pos" : "neg");

function Coverage({ acct }: { acct: AlphaAccount }) {
  if (acct.completeHistory || !acct.closed.length) return null;
  const lt = acct.verified.data?.lifetime;
  return <p className="ax-note">Based on the {acct.closed.length} closed trades returned{lt ? ` of ${lt.closed_trades} lifetime` : ""}. Lifetime totals on Overview are complete.</p>;
}

export function OverviewTab({ acct }: { acct: AlphaAccount }) {
  const m = lifetimeMetrics(acct.verified.data, acct.funded);
  const curve = useMemo(() => computeMetrics(acct.closed, "ALL", Date.now(), acct.funded), [acct.closed, acct.funded]);
  return (
    <section aria-label="Overview" className="ax-tabpanel">
      <div className="ax-res-hero">
        <span className="ax-pf-k">Verified net P&amp;L · lifetime</span>
        {m ? <div className="ax-res-v"><RollingPnl value={m.totalPnl} pct={m.returnPct} /></div> : <div className="ax-res-v na">{acct.loading ? "Loading…" : NA}</div>}
        {!m && !acct.loading ? <p className="ax-note">{acct.verified.status === "unsupported" ? "Verified history is not provided by this backend yet." : acct.verified.error ?? "Complete funded PAPER totals unavailable."}</p> : null}
      </div>
      <div className="ax-tiles">
        <Tile k="Closed trades" v={m ? String(m.trades) : NA} />
        <Tile k="Win rate" v={m && m.winRate !== null ? `${m.winRate.toFixed(1)}%` : NA} note={m ? `${m.wins} won · ${m.losses} lost` : undefined} />
        <Tile k="Profit factor" v={m && m.profitFactor !== null ? m.profitFactor.toFixed(2) : NA} note={m && m.profitFactor === null && m.trades ? "no losing trade yet" : undefined} />
        <Tile k="Expectancy" v={m && m.expectancy !== null ? signedMoney(m.expectancy) : NA} t={toneOf(m?.expectancy)} note="per closed trade" />
        <Tile k="Max drawdown" v={m && m.maxDrawdown !== null ? signedMoney(-m.maxDrawdown) : NA} t={m?.maxDrawdown ? "neg" : undefined} />
        <Tile k="Return" v={m && m.returnPct !== null ? pct(m.returnPct) : NA} t={toneOf(m?.returnPct)} note={acct.funded ? `of ${money(acct.funded)} funded` : "no PAPER capital funded"} />
      </div>
      {curve.curve.length >= 2 ? (
        <div className="ax-card"><header className="ax-card-h"><h2>Cumulative P&amp;L</h2></header><EquityCurve points={curve.curve} /></div>
      ) : <p className="ax-empty">The P&amp;L curve appears after two closed trades.</p>}
      <Coverage acct={acct} />
      <Link to="/performance" className="ax-row-link">Full verified report <span>proofs, ranges and per-bot results →</span></Link>
    </section>
  );
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DOW = ["S", "M", "T", "W", "T", "F", "S"];

export function CalendarTab({ acct, now = Date.now() }: { acct: AlphaAccount; now?: number }) {
  const d0 = new Date(now);
  const [ym, setYm] = useState({ y: d0.getFullYear(), m: d0.getMonth() });
  const daily = useMemo(() => dailyPnl(acct.closed), [acct.closed]);
  const cells = monthGrid(ym.y, ym.m, daily);
  const tot = monthTotal(cells);
  const max = Math.max(1, ...cells.filter((c) => c.inMonth).map((c) => Math.abs(c.pnl ?? 0)));
  const step = (k: number) => setYm(({ y, m }) => { const d = new Date(y, m + k, 1); return { y: d.getFullYear(), m: d.getMonth() }; });
  return (
    <section aria-label="Calendar" className="ax-tabpanel">
      <header className="ax-cal-h">
        <button type="button" className="ax-icon-btn" onClick={() => step(-1)} aria-label="Previous month">‹</button>
        <div><b>{MONTHS[ym.m]} {ym.y}</b><span className={`t-${toneOf(tot.pnl)}`}>{tot.trades ? signedMoney(tot.pnl) : "No trades"}</span></div>
        <button type="button" className="ax-icon-btn" onClick={() => step(1)} aria-label="Next month">›</button>
      </header>
      <div className="ax-cal" role="grid" aria-label={`${MONTHS[ym.m]} ${ym.y} daily P&L`}>
        {DOW.map((d, i) => <span key={i} className="ax-cal-dow" role="columnheader">{d}</span>)}
        {cells.map((c) => (
          <div key={c.key} role="gridcell" className={`ax-cal-c ${c.inMonth ? "" : "is-out"} ${c.trades ? `has t-${toneOf(c.pnl)}` : ""}`}
            style={c.trades && c.inMonth ? { ["--a" as string]: String(0.18 + 0.6 * (Math.abs(c.pnl ?? 0) / max)) } : undefined}
            aria-label={c.trades ? `${c.key}: ${signedMoney(c.pnl)} over ${c.trades} trade${c.trades > 1 ? "s" : ""}` : c.key}>
            <span className="ax-cal-d">{c.day}</span>
            {c.trades && c.inMonth ? <b>{cellMoney(c.pnl ?? 0)}</b> : null}
            {c.trades && c.inMonth ? <i>{c.trades}t</i> : null}
          </div>
        ))}
      </div>
      <div className="ax-tiles ax-tiles-3">
        <Tile k="Month P&L" v={tot.trades ? signedMoney(tot.pnl) : NA} t={toneOf(tot.pnl)} />
        <Tile k="Green days" v={String(tot.green)} t={tot.green ? "pos" : undefined} />
        <Tile k="Red days" v={String(tot.red)} t={tot.red ? "neg" : undefined} />
      </div>
      <p className="ax-note">Days use this device's time zone; each trade counts on the day it closed.</p>
      <Coverage acct={acct} />
    </section>
  );
}

export function StatisticsTab({ acct }: { acct: AlphaAccount }) {
  const s = useMemo(() => computeStats(acct.closed), [acct.closed]);
  const f2 = (v: number | null) => (v === null ? NA : v.toFixed(2));
  return (
    <section aria-label="Statistics" className="ax-tabpanel">
      {!s.trades ? <p className="ax-empty">Statistics appear after the first closed PAPER trade.</p> : null}
      <h3 className="ax-h3">Performance</h3>
      <div className="ax-tiles">
        <Tile k="Net P&L" v={s.trades ? signedMoney(s.netPnl) : NA} t={toneOf(s.netPnl)} />
        <Tile k="Gross profit" v={s.trades ? signedMoney(s.grossProfit) : NA} t={s.grossProfit ? "pos" : undefined} />
        <Tile k="Gross loss" v={s.trades ? signedMoney(-s.grossLoss) : NA} t={s.grossLoss ? "neg" : undefined} />
        <Tile k="Fees" v={s.fees === null ? NA : signedMoney(-s.fees)} note={s.fees === null ? (s.trades ? "not recorded on every trade" : undefined) : "included in net"} />
        <Tile k="Profit factor" v={f2(s.profitFactor)} />
        <Tile k="Expectancy" v={s.expectancy === null ? NA : signedMoney(s.expectancy)} t={toneOf(s.expectancy)} />
      </div>
      <h3 className="ax-h3">Wins &amp; losses</h3>
      <div className="ax-tiles">
        <Tile k="Win rate" v={s.winRate === null ? NA : `${s.winRate.toFixed(1)}%`} note={`${s.wins} W · ${s.losses} L${s.breakEven ? ` · ${s.breakEven} flat` : ""}`} />
        <Tile k="Average win" v={s.avgWin === null ? NA : signedMoney(s.avgWin)} t={s.avgWin ? "pos" : undefined} />
        <Tile k="Average loss" v={s.avgLoss === null ? NA : signedMoney(s.avgLoss)} t={s.avgLoss ? "neg" : undefined} />
        <Tile k="Payoff ratio" v={f2(s.payoff)} note="avg win ÷ avg loss" />
        <Tile k="Largest win" v={s.largestWin === null ? NA : signedMoney(s.largestWin)} t={s.largestWin ? "pos" : undefined} />
        <Tile k="Largest loss" v={s.largestLoss === null ? NA : signedMoney(s.largestLoss)} t={s.largestLoss ? "neg" : undefined} />
        <Tile k="Longest win streak" v={String(s.maxWinStreak)} />
        <Tile k="Longest loss streak" v={String(s.maxLossStreak)} />
        <Tile k="Max drawdown" v={s.maxDrawdown === null ? NA : signedMoney(-s.maxDrawdown)} t={s.maxDrawdown ? "neg" : undefined} note="closed-trade basis" />
        <Tile k="Average hold" v={holdText(s.avgHoldMs)} />
        <Tile k="Best day" v={s.bestDay ? signedMoney(s.bestDay.pnl) : NA} note={s.bestDay?.key} t={toneOf(s.bestDay?.pnl)} />
        <Tile k="Worst day" v={s.worstDay ? signedMoney(s.worstDay.pnl) : NA} note={s.worstDay?.key} t={toneOf(s.worstDay?.pnl)} />
      </div>
      <h3 className="ax-h3">Long vs short</h3>
      <div className="ax-tiles ax-tiles-2">
        <Tile k={`Long · ${s.long.trades} trades`} v={s.long.trades ? signedMoney(s.long.net) : NA} t={toneOf(s.long.net)} note={s.long.winRate === null ? undefined : `${s.long.winRate.toFixed(1)}% win rate`} />
        <Tile k={`Short · ${s.short.trades} trades`} v={s.short.trades ? signedMoney(s.short.net) : NA} t={toneOf(s.short.net)} note={s.short.winRate === null ? undefined : `${s.short.winRate.toFixed(1)}% win rate`} />
      </div>
      {s.bySymbol.length ? (
        <>
          <h3 className="ax-h3">By symbol</h3>
          <table className="ax-table">
            <thead><tr><th>Symbol</th><th>Trades</th><th>Win rate</th><th>Net</th></tr></thead>
            <tbody>{s.bySymbol.map((r) => (
              <tr key={r.symbol}><td>{r.symbol}</td><td>{r.trades}</td><td>{r.winRate === null ? NA : `${r.winRate.toFixed(0)}%`}</td><td className={`t-${toneOf(r.net)}`}>{signedMoney(r.net)}</td></tr>
            ))}</tbody>
          </table>
        </>
      ) : null}
      <Coverage acct={acct} />
    </section>
  );
}

export function ResultsV2Page() {
  const acct = useAlphaAccount();
  const [params, setParams] = useSearchParams();
  const tab: ResultsTab = isTab(params.get("tab")) ? (params.get("tab") as ResultsTab) : "overview";
  const [sharing, setSharing] = useState(false);
  const idx = TABS.findIndex((t) => t.id === tab);
  return (
    <div className="ax-page">
      <header className="ax-page-h">
        <h1>Results</h1>
        <button type="button" className="ax-btn ax-btn-accent m-press" onClick={() => setSharing(true)} disabled={!acct.closed.length}>Share P&amp;L</button>
      </header>
      <div className="ax-seg" role="tablist" aria-label="Results views" style={{ ["--i" as string]: idx, ["--n" as string]: TABS.length }}>
        <span className="ax-seg-pill" aria-hidden />
        {TABS.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={t.id === tab} className={t.id === tab ? "on" : ""}
            onClick={() => { const p = new URLSearchParams(params); p.set("tab", t.id); setParams(p, { replace: true }); }}>{t.label}</button>
        ))}
      </div>
      {tab === "overview" ? <OverviewTab acct={acct} /> : tab === "calendar" ? <CalendarTab acct={acct} /> : <StatisticsTab acct={acct} />}
      {sharing ? <ShareEditor trades={acct.closed} funded={acct.funded} onClose={() => setSharing(false)} /> : null}
    </div>
  );
}
