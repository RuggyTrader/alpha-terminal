// Redesigned Results: three separate tabs (Overview, Calendar, Statistics); the last tab is remembered. The trophy opens
// the P&L card editor. Lifetime headline figures come from the backend's authoritative lifetime aggregate; the chart,
// calendar and statistics use the closed trades returned and say so when that list is not the complete history.
// Every amount is realized (ledger net, after fees) unless labelled otherwise.

import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { money, NA, pct, signedMoney } from "../fmt";
import { lifetimeMetrics } from "../performance";
import { useAlphaAccount, type AlphaAccount } from "./data";
import { TrophyIcon } from "./glyphs";
import { RANGE_TEXT, toneOf } from "./HomeV2";
import {
  ASSET_CLASSES, assetClassOf, cellMoney, changeOf, computeStats, dailyPnl, dayKey, monthGrid, monthTotal, rangeSeries, startOfLocalDay, toMs,
  type AssetClass, type ChartRange,
} from "./model";
import { PortfolioChart } from "./PortfolioChart";
import { readPref, writePref } from "./prefs";
import { RollingPnl } from "./Rolling";
import { ShareEditor } from "./ShareEditor";
import { WinRateRing } from "./WinRateRing";

export type ResultsTab = "overview" | "calendar" | "statistics";
const TABS: { id: ResultsTab; label: string }[] = [
  { id: "overview", label: "Overview" }, { id: "calendar", label: "Calendar" }, { id: "statistics", label: "Statistics" },
];
const isTab = (v: string | null): v is ResultsTab => v === "overview" || v === "calendar" || v === "statistics";

function Tile({ k, v, t, note, big }: { k: string; v: string; t?: "pos" | "neg" | "flat"; note?: string; big?: boolean }) {
  return (
    <div className={`ax-tile ${big ? "ax-tile-big" : ""}`}>
      <span>{k}</span>
      <b className={`${t ? `t-${t}` : ""} ${v === NA ? "na" : ""}`}>{v}</b>
      {note ? <i>{note}</i> : null}
    </div>
  );
}

function Coverage({ acct }: { acct: AlphaAccount }) {
  if (acct.completeHistory || !acct.closed.length) return null;
  const lt = acct.verified.data?.lifetime;
  return <p className="ax-note">Based on the {acct.closed.length} closed trades returned{lt ? ` of ${lt.closed_trades} lifetime` : ""}. Lifetime totals on Overview are complete.</p>;
}

export function OverviewTab({ acct }: { acct: AlphaAccount }) {
  const m = lifetimeMetrics(acct.verified.data, acct.funded);
  const [range, setRange] = useState<ChartRange>("ALL");
  const [scrub, setScrub] = useState<number | null>(null);
  const end = acct.series[acct.series.length - 1]?.t ?? Date.now();
  const pts = useMemo(() => rangeSeries(acct.series, range, end), [acct.series, range, end]);
  // All time uses the authoritative lifetime aggregate; a period or a scrubbed point uses the returned closes.
  const head = scrub !== null ? changeOf(pts, scrub, acct.funded)
    : range === "ALL" && m ? { abs: m.totalPnl, pct: m.returnPct }
      : pts.length ? changeOf(pts, pts.length - 1, acct.funded) : m ? { abs: 0, pct: acct.funded ? 0 : null } : null;
  const when = scrub !== null && pts[scrub] ? new Date(pts[scrub].t).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" }) : RANGE_TEXT[range];
  return (
    <section aria-label="Overview" className="ax-tabpanel">
      <div className="ax-res-hero">
        <span className="ax-pf-k">Verified net P&amp;L <span className="ax-paper">PAPER</span></span>
        {head ? <div className="ax-res-v"><RollingPnl value={head.abs} pct={head.pct} stacked /></div> : <div className="ax-res-v na">{acct.loading ? "Loading…" : NA}</div>}
        <span className="ax-pf-when">Realized · {when}</span>
        {!m && !acct.loading ? <p className="ax-note">{acct.verified.status === "unsupported" ? "Verified history is not provided by this backend yet." : acct.verified.error ?? "Complete funded PAPER totals unavailable."}</p> : null}
      </div>
      <PortfolioChart points={pts} range={range} onRange={(r) => { setRange(r); setScrub(null); }} onScrub={setScrub} tone={toneOf(head?.abs)} label="Cumulative realized P&L" />
      <div className="ax-tiles">
        <Tile k="Closed trades" v={m ? String(m.trades) : NA} />
        <Tile k="Win rate" v={m && m.winRate !== null ? `${m.winRate.toFixed(1)}%` : NA} note={m ? `${m.wins} won · ${m.losses} lost` : undefined} />
        <Tile k="Profit factor" v={m && m.profitFactor !== null ? m.profitFactor.toFixed(2) : m && m.trades && m.losses === 0 && m.wins > 0 ? "No losses" : NA} />
        <Tile k="Expectancy" v={m && m.expectancy !== null ? signedMoney(m.expectancy) : NA} t={toneOf(m?.expectancy)} note="per closed trade" />
        <Tile k="Max drawdown" v={m && m.maxDrawdown !== null ? signedMoney(-m.maxDrawdown) : NA} t={m?.maxDrawdown ? "neg" : undefined} note="closed-trade basis" />
        <Tile k="Return" v={m && m.returnPct !== null ? pct(m.returnPct) : NA} t={toneOf(m?.returnPct)} note={acct.funded ? `of ${money(acct.funded)} net deposits` : "no PAPER capital funded"} />
      </div>
      <Coverage acct={acct} />
      <Link to="/performance" className="ax-row-link">Full verified report <span>proofs, ranges and per-bot results →</span></Link>
    </section>
  );
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DOW = ["S", "M", "T", "W", "T", "F", "S"];

export function CalendarTab({ acct, now = Date.now(), initialAccount = "ALL", initialMarket = "ALL" }: { acct: AlphaAccount; now?: number; initialAccount?: string; initialMarket?: AssetClass | "ALL" }) {
  const d0 = new Date(now);
  const [ym, setYm] = useState({ y: d0.getFullYear(), m: d0.getMonth() });
  const [market, setMarket] = useState<AssetClass | "ALL">(initialMarket);
  const [account, setAccount] = useState<string>(initialAccount);
  const [unit, setUnit] = useState<"usd" | "pct">("usd");
  const [picked, setPicked] = useState<string | null>(null);
  const accounts = useMemo(() => [...new Set(acct.closed.map((t) => t.strategy ?? "ALPHA PAPER"))].sort(), [acct.closed]);
  const trades = useMemo(() => acct.closed.filter((t) => (market === "ALL" || assetClassOf(t.symbol) === market) && (account === "ALL" || (t.strategy ?? "ALPHA PAPER") === account)), [acct.closed, market, account]);
  const daily = useMemo(() => dailyPnl(trades), [trades]);
  // Only days from the first PAPER close on are known quiet days. Before it the account was not trading yet (or, with a
  // truncated list, the history is unknown): those days are "no data". With no closed trades at all, no day is verified.
  const oldest = acct.closed.reduce((a, t) => Math.min(a, toMs(t.closed_at)), Infinity);
  const coverageFrom = Number.isFinite(oldest) ? startOfLocalDay(oldest) : Infinity;
  const cells = monthGrid(ym.y, ym.m, daily, { now, coverageFrom });
  const tot = monthTotal(cells);
  const base = acct.funded && acct.funded > 0 ? acct.funded : null;
  const fmtCell = (v: number) => (unit === "pct" && base ? `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs((v / base) * 100).toFixed(2)}%` : cellMoney(v));
  const max = Math.max(1, ...cells.filter((c) => c.inMonth).map((c) => Math.abs(c.pnl ?? 0)));
  const step = (k: number) => { setPicked(null); setYm(({ y, m }) => { const d = new Date(y, m + k, 1); return { y: d.getFullYear(), m: d.getMonth() }; }); };
  const dayTrades = picked ? trades.filter((t) => dayKey(toMs(t.closed_at)) === picked).sort((a, b) => toMs(b.closed_at) - toMs(a.closed_at)) : [];
  const pickedCell = cells.find((c) => c.key === picked);
  return (
    <section aria-label="Calendar" className="ax-tabpanel">
      <header className="ax-cal-h">
        <button type="button" className="ax-icon-btn" onClick={() => step(-1)} aria-label="Previous month">‹</button>
        <b>{MONTHS[ym.m]} {ym.y}</b>
        <button type="button" className="ax-icon-btn" onClick={() => step(1)} aria-label="Next month">›</button>
      </header>
      <div className="ax-cal-total">
        {tot.trades ? <RollingPnl value={tot.pnl} pct={base ? (tot.pnl / base) * 100 : null} stacked /> : <span className="na">{tot.noData && !tot.noTrade ? "No data" : "No trades"}</span>}
        {/* A filtered subset is still divided by the whole portfolio's net deposits: say so, so it never reads as that account's own return. */}
        <span className="ax-pf-when">Monthly net P&amp;L · after fees{base ? (account === "ALL" && market === "ALL" ? " · % of net deposits" : " · % of total portfolio net deposits") : ""}</span>
      </div>
      <div className="ax-cal-filters">
        <div className="ax-chips" role="radiogroup" aria-label="Market">
          {[{ id: "ALL" as const, label: "All markets" }, ...ASSET_CLASSES].map((o) => <button key={o.id} type="button" role="radio" aria-checked={market === o.id} className={market === o.id ? "on" : ""} onClick={() => setMarket(o.id)}>{o.label}</button>)}
        </div>
        <div className="ax-cal-row">
          {accounts.length > 1 ? (
            <select className="ax-select" aria-label="Account or strategy" value={account} onChange={(e) => setAccount(e.target.value)}>
              <option value="ALL">All accounts</option>
              {accounts.map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
          ) : <span />}
          <div className="ax-unit" role="radiogroup" aria-label="Show as">
            <button type="button" role="radio" aria-checked={unit === "usd"} className={unit === "usd" ? "on" : ""} onClick={() => setUnit("usd")}>$</button>
            <button type="button" role="radio" aria-checked={unit === "pct"} className={unit === "pct" ? "on" : ""} disabled={!base} onClick={() => setUnit("pct")} title={base ? undefined : "No funded capital to divide by"}>%</button>
          </div>
        </div>
      </div>
      <div className="ax-cal" role="grid" aria-label={`${MONTHS[ym.m]} ${ym.y} daily P&L`}>
        {DOW.map((d, i) => <span key={i} className="ax-cal-dow" role="columnheader">{d}</span>)}
        {cells.map((c) => {
          const cls = `ax-cal-c ${c.inMonth ? "" : "is-out"} is-${c.status} ${c.trades ? `has t-${toneOf(c.pnl)}` : ""} ${picked === c.key ? "is-picked" : ""}`;
          const label = c.trades ? `${c.key}: ${signedMoney(c.pnl)} over ${c.trades} trade${c.trades > 1 ? "s" : ""}` : `${c.key}: ${c.status === "future" ? "upcoming" : c.status === "nodata" ? "no data" : "no trades"}`;
          return (
            <button key={c.key} type="button" role="gridcell" className={cls} disabled={!c.inMonth || c.status === "future"} aria-label={label} aria-pressed={picked === c.key}
              style={c.trades && c.inMonth ? { ["--a" as string]: String(0.18 + 0.6 * (Math.abs(c.pnl ?? 0) / max)) } : undefined}
              onClick={() => setPicked(picked === c.key ? null : c.key)}>
              <span className="ax-cal-d">{c.day}</span>
              {c.trades && c.inMonth ? <b>{fmtCell(c.pnl ?? 0)}</b> : null}
              {c.trades && c.inMonth ? <i>{c.trades}t</i> : null}
            </button>
          );
        })}
      </div>
      <div className="ax-tiles ax-tiles-3">
        <Tile k="Winning days" v={String(tot.green)} t={tot.green ? "pos" : undefined} />
        <Tile k="Losing days" v={String(tot.red)} t={tot.red ? "neg" : undefined} />
        <Tile k="No-trade days" v={String(tot.noTrade)} note={tot.noData ? `${tot.noData} without data` : tot.flat ? `${tot.flat} break-even` : "verified quiet days"} />
      </div>
      {picked && pickedCell ? (
        <section className="ax-card ax-day" aria-label={`Trades on ${picked}`}>
          <header className="ax-card-h"><h2>{new Date(`${picked}T12:00:00`).toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" })}</h2>
            {pickedCell.trades ? <span className={`t-${toneOf(pickedCell.pnl)} ax-day-total`}>{signedMoney(pickedCell.pnl)}</span> : null}</header>
          {dayTrades.length ? (
            <ul className="ax-day-list">{dayTrades.map((t) => (
              <li key={t.id}><Link to={t.proof_url ?? `/trades/${t.id}`}><span><b>{t.symbol}</b><i>{/short|sell/i.test(t.direction) ? "Short" : "Long"} · {new Date(toMs(t.closed_at)).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })}{t.strategy ? ` · ${t.strategy}` : ""}</i></span>
                <b className={`t-${toneOf(t.realized_pnl)}`}>{signedMoney(t.realized_pnl)}</b></Link></li>
            ))}</ul>
          ) : <p className="ax-empty">{pickedCell.status === "nodata" ? "No data for this day: it is older than the closed-trade history returned." : "No closed trades on this day."}</p>}
        </section>
      ) : <p className="ax-note">Tap a day for its trades. Days use this device's time zone; each trade counts on the day it closed; amounts are net after fees. Future days are never shown as trading days.</p>}
      <Coverage acct={acct} />
    </section>
  );
}

export function StatisticsTab({ acct }: { acct: AlphaAccount }) {
  const s = useMemo(() => computeStats(acct.closed, acct.funded), [acct.closed, acct.funded]);
  const has = s.trades > 0;
  const money2 = (v: number | null) => (v === null ? NA : signedMoney(v));
  return (
    <section aria-label="Statistics" className="ax-tabpanel">
      {!has ? <p className="ax-empty">Statistics appear after the first closed PAPER trade.</p> : null}
      <div className="ax-stats-hero">
        <div className="ax-res-hero">
          <span className="ax-pf-k">Total net profit</span>
          {has ? <div className="ax-res-v"><RollingPnl value={s.netPnl} pct={s.returnPct} stacked /></div> : <div className="ax-res-v na">{NA}</div>}
          <span className="ax-pf-when">After fees{s.returnPct !== null ? " · % of net deposits" : ""}</span>
        </div>
        <WinRateRing rate={s.winRate} wins={s.wins} losses={s.losses} />
      </div>
      <h3 className="ax-h3">Gross and net</h3>
      <div className="ax-tiles">
        <Tile k="Gross profit" v={has ? signedMoney(s.grossProfit) : NA} t={s.grossProfit ? "pos" : undefined} note="sum of winning trades" />
        <Tile k="Gross loss" v={has ? signedMoney(-s.grossLoss) : NA} t={s.grossLoss ? "neg" : undefined} note="sum of losing trades" />
        <Tile k="Trading fees" v={s.fees === null ? NA : signedMoney(-s.fees)} note={s.fees === null ? (has ? "not recorded on every trade" : undefined) : "already inside net and gross"} />
        <Tile k="Net profit" v={has ? signedMoney(s.netPnl) : NA} t={toneOf(s.netPnl)} note="gross profit − gross loss" />
        <Tile k="Percentage return" v={s.returnPct === null ? NA : pct(s.returnPct)} t={toneOf(s.returnPct)} note={s.returnPct === null ? (has ? "no funded capital to divide by" : undefined) : "of net deposits"} />
        <Tile k="Profit factor" v={s.profitFactorInfinite ? "No losses" : s.profitFactor === null ? NA : s.profitFactor.toFixed(2)} note={s.profitFactorInfinite ? "infinite: no losing trade yet" : "gross profit ÷ gross loss"} />
      </div>
      <h3 className="ax-h3">Trades</h3>
      <div className="ax-tiles">
        <Tile k="Total trades" v={String(s.trades)} />
        <Tile k="Winning trades" v={String(s.wins)} t={s.wins ? "pos" : undefined} />
        <Tile k="Losing trades" v={String(s.losses)} t={s.losses ? "neg" : undefined} />
        <Tile k="Break-even trades" v={String(s.breakEven)} note="net P&L exactly $0.00" />
        <Tile k="Average winning trade" v={money2(s.avgWin)} t={s.avgWin ? "pos" : undefined} />
        <Tile k="Average losing trade" v={money2(s.avgLoss)} t={s.avgLoss ? "neg" : undefined} />
      </div>
      <h3 className="ax-h3">Drawdown</h3>
      <div className="ax-tiles ax-tiles-2">
        <Tile k="Maximum drawdown" v={s.maxDrawdown === null ? NA : signedMoney(-s.maxDrawdown)} t={s.maxDrawdown ? "neg" : undefined} note="closed-trade basis" />
        <Tile k="Maximum drawdown %" v={s.maxDrawdownPct === null ? NA : `−${s.maxDrawdownPct.toFixed(2)}%`} t={s.maxDrawdownPct ? "neg" : undefined} note={s.maxDrawdownPct === null ? (has ? "no funded capital to divide by" : undefined) : "of peak (net deposits + realized)"} />
      </div>
      <Coverage acct={acct} />
    </section>
  );
}

export function ResultsV2Page() {
  const acct = useAlphaAccount();
  const [params, setParams] = useSearchParams();
  const fromUrl = params.get("tab");
  const stored = readPref("resultsTab");
  const tab: ResultsTab = isTab(fromUrl) ? fromUrl : isTab(stored) ? stored : "overview";
  const [sharing, setSharing] = useState(false);
  const idx = TABS.findIndex((t) => t.id === tab);
  const choose = (t: ResultsTab) => { writePref("resultsTab", t); const p = new URLSearchParams(params); p.set("tab", t); setParams(p, { replace: true }); };
  return (
    <div className="ax-page">
      <header className="ax-page-h">
        <h1>Results</h1>
        <button type="button" className="ax-trophy m-press" onClick={() => setSharing(true)} disabled={!acct.closed.length} aria-label="Share P&L card" title="Share P&L card"><TrophyIcon /></button>
      </header>
      <div className="ax-seg" role="tablist" aria-label="Results views" style={{ ["--i" as string]: idx, ["--n" as string]: TABS.length }}>
        <span className="ax-seg-pill" aria-hidden />
        {TABS.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={t.id === tab} className={t.id === tab ? "on" : ""} onClick={() => choose(t.id)}>{t.label}</button>
        ))}
      </div>
      <div key={tab} className="ax-tabwrap">
        {tab === "overview" ? <OverviewTab acct={acct} /> : tab === "calendar" ? <CalendarTab acct={acct} /> : <StatisticsTab acct={acct} />}
      </div>
      {sharing ? <ShareEditor trades={acct.closed} funded={acct.funded} onClose={() => setSharing(false)} /> : null}
    </div>
  );
}
