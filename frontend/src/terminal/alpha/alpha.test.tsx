// ALPHA TERMINAL redesign: view-model, motion, session flash, notifications, share card and page tests.
// Fixture trades are test input only.

import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import { activeIndex, NAV } from "../AppShell";
import type { ActivityItem } from "../activity";
import { initialFeedState, type FeedState } from "../poller";
import { idleSignOut } from "../signOut";
import { DashboardContext } from "../store";
import { TerminalRoutes } from "../Terminal";
import type { DashboardData, PaperPortfolio, VerifiedTrade } from "../types";
import type { VerifiedState } from "../useVerified";
import { botMarket, buildAccount, markPnl } from "./data";
import {
  assetClassOf, assetName, cellMoney, changeOf, closedItem, computeStats, contractMultiplier, dailyPnl, EMPTY_FILTER, filterTrades, flashDirection,
  monthGrid, monthTotal, MOTION, nearestIndex, nextSort, rangeSeries, rangeStart, realizedSeries, SORTS, sortTrades, splitMoney, valueAt,
  type SessionRef, type SortId, type TradeItem,
} from "./model";
import { buildNotices, unreadCount, visibleNotices, DEFAULT_NOTIFY } from "./notify";
import { chartPath, domainOf } from "./PortfolioChart";
import { KEYS, memoryKV } from "./prefs";
import { CalendarTab, StatisticsTab } from "./ResultsV2";
import { RollingMoney, RollingPnl } from "./Rolling";
import { FLASH_MAX_AGE_MS, noteSnapshot, noteVisibility, REOPEN_AFTER_MS, resetSessionForTests, sessionRefOf, takeOpeningFlash } from "./session";
import {
  cardModel, checkUpload, DEFAULT_SHARE, deletePreset, drawCard, duplicatePreset, fileName, isSafeDataUrl, loadDesign, loadPresets, MAX_PRESETS, PRESET_KEY,
  renamePreset, sanitizeConfig, saveDesign, savePresets, SHARE_FONTS, SHARE_LAYOUTS, shareFigures, upsertPreset, WATERMARK, type Box, type ShareConfig,
} from "./share";
import { ringOffset } from "./WinRateRing";

const T = (id: number, symbol: string, pnl: number, closed: string, opened?: string, direction = "long", fees: number | null = 0.1): VerifiedTrade => ({
  id, symbol, direction, strategy: id < 0 ? "ALPHA-01" : "ote", realized_pnl: pnl, return_pct: null, cost_basis: 100,
  opened_at: opened ?? new Date(Date.parse(closed) - 3_600_000).toISOString(), closed_at: closed, price_sources: "kraken", fees_usd: fees,
});
const TRADES: VerifiedTrade[] = [
  T(1, "SOLUSD", 12.5, "2026-11-02T15:00:00Z"),
  T(2, "SOLUSD", -4.25, "2026-11-02T18:00:00Z", undefined, "short"),
  T(3, "SPY", 7, "2026-11-10T16:00:00Z"),
  T(-1, "MNQZ6", -20, "2026-11-20T16:00:00Z", undefined, "short"),
  T(4, "BTC/USD", 30, "2026-12-01T16:00:00Z"),
];
const NOW = Date.parse("2026-12-06T20:00:00Z");

const readCss = async (name: string) => {
  const fs = (await import(/* @vite-ignore */ "node:fs" as string)) as { readFileSync: (u: URL, e: string) => string };
  return fs.readFileSync(new URL(name, import.meta.url), "utf8");
};

// ---------------------------------------------------------------- identity and motion
describe("identity and motion (approved spec)", () => {
  it("uses the approved durations", () => {
    expect(MOTION).toEqual({ dollarsMs: 320, centsMs: 95, pnlMs: 260, openFlashMs: 950 });
  });
  it("rolls dollars at 320 ms and cents at 95 ms, P&L at 260 ms", () => {
    const html = renderToStaticMarkup(<RollingMoney value={12345.67} />);
    expect(html).toContain('data-value="$12,345.67"');
    const dollars = html.slice(html.indexOf("rd-dollars"), html.indexOf("rd-cents"));
    const cents = html.slice(html.indexOf("rd-cents"));
    expect(dollars.match(/transition-duration:320ms/g)?.length).toBe(5);
    expect(cents.match(/transition-duration:95ms/g)?.length).toBe(2);
    expect(dollars).not.toContain("95ms");
    const pnl = renderToStaticMarkup(<RollingPnl value={-3.5} pct={-1.25} />);
    expect(pnl).toContain('aria-label="−$3.50 (−1.25%)"');
    expect(pnl).toContain("t-neg");
    expect(pnl).not.toMatch(/transition-duration:(320|95)ms/);
    expect(pnl.match(/transition-duration:260ms/g)?.length).toBeGreaterThan(4);
  });
  it("P&L colour: green profit, red loss, white neutral (rounding to a cent decides)", () => {
    expect(renderToStaticMarkup(<RollingPnl value={0.004} />)).toContain("t-flat");
    expect(renderToStaticMarkup(<RollingPnl value={0.01} />)).toContain("t-pos");
    const stacked = renderToStaticMarkup(<RollingPnl value={-2} pct={-0.5} stacked />);
    expect(stacked).toContain("rd-stacked");
    expect(stacked).toContain("rd-pct-under");
  });
  it("positions each digit strip on its value", () => {
    const html = renderToStaticMarkup(<RollingMoney value={7.09} />);
    expect(html).toContain("translateY(-70%)");
    expect(html).toContain("translateY(-90%)");
    expect(html).toContain("translateY(0%)");
  });
  it("stylesheet: exact colours, easing, the 950 ms flash curve, no glow, reduced motion", async () => {
    const css = await readCss("./alpha.css");
    for (const v of ["--bg: #000000", "--orange: #FF8B38", "--green: #35DF83", "--red: #FF535E", "--surface: #101010", "--line: #242424", "--ink: #FFFFFF"]) expect(css, v).toContain(v);
    expect(css).toContain("cubic-bezier(0.22, 1, 0.36, 1)");
    expect(css).toMatch(/pf-flash-up 950ms/);
    expect(css).toMatch(/pf-flash-down 950ms/);
    const up = css.slice(css.indexOf("@keyframes pf-flash-up"), css.indexOf("}", css.indexOf("100%", css.indexOf("@keyframes pf-flash-up"))));
    expect(up).toMatch(/0% \{ color: var\(--ink\)/);
    expect(up).toMatch(/12% \{ color: var\(--green\)/);
    expect(up).toMatch(/55% \{ color: var\(--green\)/);
    expect(up).toMatch(/100% \{ color: var\(--ink\)/);
    expect(up).not.toMatch(/text-shadow|scale/);
    expect(css).toMatch(/prefers-reduced-motion: reduce\) \{[^}]*\.rd-strip \{ transition: none/);
    expect(css).toContain(':root[data-motion="reduce"] .rd-strip');
    expect(css).toContain("font-variant-numeric: tabular-nums");
  });
  it("figures are never truncated: no ellipsis on tile values, P&L or prices", async () => {
    const css = await readCss("./alpha.css");
    const rules = css.split("}").filter((r) => /text-overflow:\s*ellipsis/.test(r)).map((r) => r.slice(0, r.indexOf("{")).trim());
    // Only names and meta lines may be shortened; anything showing money must not be.
    for (const sel of rules) expect(sel, sel).toMatch(/^\.ax-(pos|tr)-sym (b|i)$/);
    expect(css).toMatch(/\.ax-tile b \{[^}]*white-space: nowrap;[^}]*\}/);
  });
  it("the assistant launcher never covers mobile content under the ALPHA skin", async () => {
    const css = await readCss("./alpha.css");
    expect(css).toContain(':root[data-skin="alpha"] .asst-fab { display: none; }');
    expect(css).toMatch(/@media \(min-width: 1024px\) \{\s*:root\[data-skin="alpha"\] \.asst-fab \{\s*display: block;/);
  });
});

describe("money and assets", () => {
  it("splits sign, grouped dollars and cents", () => {
    expect(splitMoney(1234.5)).toEqual({ sign: "", dollars: "1,234", cents: "50" });
    expect(splitMoney(-0.005, true)).toEqual({ sign: "−", dollars: "0", cents: "01" });
    expect(splitMoney(0.004, true)).toEqual({ sign: "", dollars: "0", cents: "00" });
    expect(splitMoney(99.999)).toEqual({ sign: "", dollars: "100", cents: "00" });
  });
  it("classifies crypto, stocks and futures and names them", () => {
    for (const s of ["SOLUSD", "BTC/USD", "ETHUSDT", "KRAKEN:SOLUSD", "SOL"]) expect(assetClassOf(s), s).toBe("crypto");
    for (const s of ["MNQ", "MNQZ6", "NQ1!", "ES", "MESH27", "CL"]) expect(assetClassOf(s), s).toBe("futures");
    for (const s of ["SPY", "AAPL", "QQQ", "OPEN", "DOTS", "TSLA"]) expect(assetClassOf(s), s).toBe("stocks");
    expect(assetName("SOLUSD")).toBe("Solana");
    expect(assetName("BTC/USD")).toBe("Bitcoin");
    expect(assetName("MNQZ6")).toBe("Micro E-mini Nasdaq-100");
    expect(assetName("ZZZZ")).toBeNull();
  });
  it("uses exchange contract multipliers and N/A for unknown contracts", () => {
    expect(contractMultiplier("MNQZ6")).toBe(2);
    expect(contractMultiplier("NQ1!")).toBe(20);
    expect(contractMultiplier("CME:ES")).toBe(50);
    expect(contractMultiplier("ZN")).toBeNull();
    expect(contractMultiplier("SPY")).toBeNull();
  });
});

// ---------------------------------------------------------------- financial integrity: realized series
describe("realized P&L series (no invented equity history)", () => {
  const series = realizedSeries(TRADES, NOW);
  it("starts at zero before the first close and steps at each close", () => {
    expect(series.map((p) => p.v)).toEqual([0, 12.5, 8.25, 15.25, -4.75, 25.25, 25.25]);
    expect(series[series.length - 1].t).toBe(NOW);
    expect(series[0].t).toBeLessThan(Date.parse(TRADES[0].closed_at));
  });
  it("is empty without closed trades", () => {
    expect(realizedSeries([], NOW)).toEqual([]);
  });
  it("ranges: 1D is the local day, YTD is the local 1 January, ALL has no start", () => {
    expect(new Date(rangeStart("YTD", NOW)!).getMonth()).toBe(0);
    expect(new Date(rangeStart("YTD", NOW)!).getDate()).toBe(1);
    expect(new Date(rangeStart("1D", NOW)!).getHours()).toBe(0);
    expect(rangeStart("ALL", NOW)).toBeNull();
    expect(rangeStart("1W", NOW)).toBe(NOW - 7 * 86_400_000);
  });
  it("a range starts with the realized total at its start; the change is the realized P&L inside it", () => {
    const w = rangeSeries(series, "1W", NOW);
    expect(w[0].v).toBe(-4.75);
    expect(changeOf(w)).toEqual({ abs: 30, pct: null });
    expect(changeOf(w, w.length - 1, 1000)).toEqual({ abs: 30, pct: 3 });
    expect(rangeSeries(series, "ALL", NOW)).toBe(series);
  });
  it("valueAt and nearestIndex", () => {
    expect(valueAt(series, Date.parse("2026-11-15T00:00:00Z"))).toBe(15.25);
    expect(nearestIndex(series, 0)).toBe(0);
    expect(nearestIndex(series, 1)).toBe(series.length - 1);
    expect(nearestIndex(series, 5)).toBe(series.length - 1);
  });
  it("draws a smooth monotone line that never overshoots the recorded values", () => {
    const { d, y } = chartPath(series);
    expect(d.startsWith("M0.0,")).toBe(true);
    expect(d).toMatch(/ C/);
    const dom = domainOf(series);
    const ys = [...d.matchAll(/,(-?[\d.]+)/g)].map((m) => Number(m[1]));
    for (const v of ys) { expect(v).toBeGreaterThanOrEqual(y(dom.hi) - 0.11); expect(v).toBeLessThanOrEqual(y(dom.lo) + 0.11); }
  });
  it("the account carries reported equity and net deposits separately from the realized series", () => {
    const verified: VerifiedState = { status: "ok", error: null, data: { verification: "t", trades: TRADES, truncated: false, excluded_closed_trades: 0 } };
    const a = buildAccount({ portfolio: { active: true, totals: { equity_usd: 1030, net_funding_usd: 1000, realized_pnl_usd: 25.25, unrealized_pnl_usd: 4.75 } }, verified, legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
    expect(a.equity).toBe(1030);
    expect(a.funded).toBe(1000);
    expect(a.realized).toBe(25.25);
    expect(a.unrealized).toBe(4.75);
    expect(a.series[a.series.length - 1].v).toBe(25.25); // realized only, never the equity
    expect(a.series.some((p) => p.v === 1030)).toBe(false);
  });
});

// ---------------------------------------------------------------- trades
describe("trades: filters and the exact four-option cycling sort", () => {
  const items: TradeItem[] = TRADES.map(closedItem);
  it("has exactly Recent, Highest P&L %, Lowest P&L %, Highest $ profit, then Recent again", () => {
    expect(SORTS.map((s) => s.label)).toEqual(["Recent", "Highest P&L %", "Lowest P&L %", "Highest $ profit"]);
    let s: SortId = SORTS[0].id;
    const seen: SortId[] = [s];
    for (let i = 0; i < 4; i++) { s = nextSort(s); seen.push(s); }
    expect(seen).toEqual(["recent", "pct_desc", "pct_asc", "usd_desc", "recent"]);
    expect(SORTS.map((x) => x.tone)).toEqual(["flat", "pos", "neg", "pos"]);
  });
  it("sorts; unknown values go last", () => {
    expect(sortTrades(items, "recent").map((x) => x.symbol)).toEqual(["BTC/USD", "MNQZ6", "SPY", "SOLUSD", "SOLUSD"]);
    const r = (v: number | null) => (v === null ? null : Math.round(v * 100) / 100);
    expect(sortTrades(items, "pct_desc").map((x) => r(x.pnlPct))).toEqual([30, 12.5, 7, -4.25, -20]);
    expect(sortTrades(items, "pct_asc").map((x) => r(x.pnlPct))).toEqual([-20, -4.25, 7, 12.5, 30]);
    expect(sortTrades(items, "usd_desc").map((x) => x.pnl)).toEqual([30, 12.5, 7, -4.25, -20]);
    const withNull = [...items, { ...items[0], key: "c:99", pnl: null, pnlPct: null }];
    expect(sortTrades(withNull, "pct_desc").slice(-1)[0]?.key).toBe("c:99");
    expect(sortTrades(withNull, "pct_asc").slice(-1)[0]?.key).toBe("c:99");
  });
  it("percentage falls back to the recorded cost basis; fees come from the ledger", () => {
    expect(closedItem(TRADES[0]).pnlPct).toBe(12.5);
    expect(closedItem({ ...TRADES[0], return_pct: 4 }).pnlPct).toBe(4);
    expect(closedItem({ ...TRADES[0], cost_basis: 0 }).pnlPct).toBeNull();
    expect(closedItem(TRADES[0]).fees).toBe(0.1);
  });
  it("filters by outcome, market, direction, status and search", () => {
    expect(filterTrades(items, { ...EMPTY_FILTER, outcome: "WIN" }).length).toBe(3);
    expect(filterTrades(items, { ...EMPTY_FILTER, outcome: "LOSS" }).length).toBe(2);
    expect(filterTrades(items, { ...EMPTY_FILTER, asset: "crypto" }).length).toBe(3);
    expect(filterTrades(items, { ...EMPTY_FILTER, asset: "futures" }).map((x) => x.symbol)).toEqual(["MNQZ6"]);
    expect(filterTrades(items, { ...EMPTY_FILTER, side: "SHORT" }).length).toBe(2);
    expect(filterTrades(items, { ...EMPTY_FILTER, status: "OPEN" }).length).toBe(0);
    expect(filterTrades(items, { ...EMPTY_FILTER, query: "alpha-01" }).map((x) => x.symbol)).toEqual(["MNQZ6"]);
  });
  it("Wins and Losses are realized results: an open position with an unrealized gain or loss is neither", () => {
    // Browser check showed an open MNQ position (+$67.00 unrealized) listed under Wins.
    const open = [{ ...items[0], key: "o:1", status: "OPEN" as const, pnl: 67 }, { ...items[0], key: "o:2", status: "OPEN" as const, pnl: -3.12 }];
    const all = [...items, ...open];
    expect(filterTrades(all, { ...EMPTY_FILTER, outcome: "WIN" }).every((x) => x.status === "CLOSED")).toBe(true);
    expect(filterTrades(all, { ...EMPTY_FILTER, outcome: "LOSS" }).every((x) => x.status === "CLOSED")).toBe(true);
    expect(filterTrades(all, { ...EMPTY_FILTER, outcome: "WIN" }).length).toBe(3);
    expect(filterTrades(all, { ...EMPTY_FILTER }).length).toBe(items.length + 2); // All still lists open positions
  });
  it("links legacy trades to their proof and bot-ledger trades to theirs", () => {
    expect(closedItem(TRADES[0]).proofUrl).toBe("/trades/1");
    expect(closedItem({ ...TRADES[3], proof_url: "/bots/trade/x" }).proofUrl).toBe("/bots/trade/x");
    expect(closedItem(TRADES[3]).proofUrl).toBeNull();
  });
});

// ---------------------------------------------------------------- calendar and statistics
describe("calendar and statistics", () => {
  it("compacts cell amounts and always shows the dollar sign", () => {
    expect([cellMoney(57.4), cellMoney(-1234), cellMoney(12500), cellMoney(-4.25), cellMoney(0), cellMoney(125), cellMoney(-42)])
      .toEqual(["+$57", "−$1.2k", "+$13k", "−$4.25", "$0.00", "+$125", "−$42"]);
  });
  it("groups by local close day and builds a six-week grid", () => {
    const daily = dailyPnl(TRADES);
    expect([...daily.values()].find((v) => v.trades === 2)?.pnl).toBe(8.25);
    const cells = monthGrid(2026, 10, daily);
    expect(cells.length).toBe(42);
    expect(cells.filter((c) => c.inMonth).length).toBe(30);
    const tot = monthTotal(cells);
    expect(tot).toMatchObject({ trades: 4, pnl: -4.75, green: 2, red: 1 });
  });
  it("weekdays align (1 Nov 2026 is a Sunday) and future / missing days are told apart", () => {
    const daily = dailyPnl(TRADES);
    const cells = monthGrid(2026, 11, daily, { now: NOW, coverageFrom: new Date(2026, 11, 3).getTime() });
    const nov = monthGrid(2026, 10, daily);
    expect(nov[0].inMonth && nov[0].day).toBe(1);
    const dec = cells.filter((c) => c.inMonth);
    expect(dec.find((c) => c.day === 1)?.status).toBe("trade"); // a verified close always counts
    expect(dec.find((c) => c.day === 2)?.status).toBe("nodata"); // before the history returned
    expect(dec.find((c) => c.day === 3)?.status).toBe("none");
    expect(dec.find((c) => c.day === 6)?.status).toBe("today"); // in progress: neither quiet nor future
    expect(dec.find((c) => c.day === 7)?.status).toBe("future");
    const tot = monthTotal(cells);
    expect(tot).toMatchObject({ noTrade: 3, noData: 1, trades: 1 }); // 3–5 Dec are verified quiet days
  });
  it("computes statistics with honest denominators", () => {
    const s = computeStats(TRADES, 1000);
    expect(s).toMatchObject({ trades: 5, wins: 3, losses: 2, breakEven: 0, netPnl: 25.25, grossProfit: 49.5, grossLoss: 24.25, fees: 0.5, profitFactorInfinite: false });
    expect(s.winRate).toBe(60);
    expect(s.profitFactor).toBeCloseTo(49.5 / 24.25);
    expect(s.avgWin).toBe(16.5);
    expect(s.avgLoss).toBe(-12.13);
    expect(s.maxDrawdown).toBe(20);
    expect(s.returnPct).toBeCloseTo(2.525);
    expect(s.maxDrawdownPct).toBeCloseTo((20 / 1015.25) * 100);
    expect(computeStats(TRADES).maxDrawdownPct).toBeNull(); // no funded capital: no percentage
  });
  it("reports N/A or infinite instead of inventing figures", () => {
    const s = computeStats([]);
    expect([s.winRate, s.profitFactor, s.fees, s.returnPct, s.maxDrawdownPct]).toEqual([null, null, null, null, null]);
    const allWins = computeStats([T(9, "SPY", 5, "2026-11-01T00:00:00Z")]);
    expect(allWins.profitFactor).toBeNull();
    expect(allWins.profitFactorInfinite).toBe(true);
    expect(computeStats([T(9, "SPY", 5, "2026-11-01T00:00:00Z", undefined, "long", null)]).fees).toBeNull();
  });
  it("the win-rate ring arc matches the rate", () => {
    expect(ringOffset(null)).toBeCloseTo(2 * Math.PI * 52);
    expect(ringOffset(100)).toBe(0);
    expect(ringOffset(25)).toBeCloseTo(2 * Math.PI * 52 * 0.75);
  });
});

// ---------------------------------------------------------------- opening flash
describe("opening flash: account-scoped previous-session reference", () => {
  const ref = (equity: number, netFunding: number, account = "ALPHA PAPER", currency = "USD"): SessionRef => ({ account, currency, equity, netFunding, at: NOW });
  it("compares trading result (equity − net deposits), not raw equity", () => {
    expect(flashDirection(ref(1000, 1000), ref(1010, 1000))).toBe(1);
    expect(flashDirection(ref(1000, 1000), ref(990, 1000))).toBe(-1);
    expect(flashDirection(ref(1000, 1000), ref(1500, 1500))).toBe(0); // a deposit is not profit
    expect(flashDirection(ref(1000, 1000), ref(800, 800))).toBe(0); // a withdrawal is not a loss
    expect(flashDirection(ref(1000, 1000), ref(1000.004, 1000))).toBe(0);
  });
  it("has no reference across accounts, currencies or without a previous session", () => {
    expect(flashDirection(null, ref(1, 1))).toBeNull();
    expect(flashDirection(ref(1, 1, "OTHER"), ref(2, 1))).toBeNull();
    expect(flashDirection(ref(1, 1, "ALPHA PAPER", "EUR"), ref(2, 1))).toBeNull();
  });
  beforeEach(() => resetSessionForTests());
  it("flashes once per app open, never on later polls, and only if Home is showing", () => {
    const kv = memoryKV({ [KEYS.session]: JSON.stringify(ref(1000, 1000)) });
    noteSnapshot(ref(1012, 1000), NOW, kv);
    expect(takeOpeningFlash(NOW + 100)).toBe(1);
    expect(takeOpeningFlash(NOW + 200)).toBeNull(); // taken once
    noteSnapshot(ref(900, 1000), NOW + 7000, kv); // a later poll that fell: no flash
    expect(takeOpeningFlash(NOW + 7100)).toBeNull();
    expect(JSON.parse(kv.data[KEYS.session]).equity).toBe(900); // the reference stays current
    resetSessionForTests();
    noteSnapshot(ref(950, 1000), NOW, kv);
    expect(takeOpeningFlash(NOW + FLASH_MAX_AGE_MS + 1)).toBeNull(); // opened on another page, Home later: no flash
  });
  it("opening on another page and switching to Home quickly is still a page switch: no flash", () => {
    // Browser check found a 4 s window let Trades → Home at ~3.5 s flash; the window only covers render timing now.
    expect(FLASH_MAX_AGE_MS).toBeLessThanOrEqual(1000);
    const kv = memoryKV({ [KEYS.session]: JSON.stringify(ref(1000, 1000)) });
    noteSnapshot(ref(1012, 1000), NOW, kv);
    expect(takeOpeningFlash(NOW + 1500)).toBeNull();
  });
  it("a genuine reopen (hidden 30 min) compares with the value at hiding time", () => {
    const kv = memoryKV();
    noteSnapshot(ref(1000, 1000), NOW, kv);
    expect(takeOpeningFlash(NOW)).toBeNull(); // no previous session: white
    noteVisibility(false, NOW, kv);
    noteVisibility(true, NOW + 60_000, kv); // a short switch away is not a reopen
    noteSnapshot(ref(1100, 1000), NOW + 61_000, kv);
    expect(takeOpeningFlash(NOW + 61_100)).toBeNull();
    noteVisibility(false, NOW + 70_000, kv);
    noteVisibility(true, NOW + 70_000 + REOPEN_AFTER_MS, kv);
    noteSnapshot(ref(1050, 1000), NOW + 70_000 + REOPEN_AFTER_MS + 500, kv);
    expect(takeOpeningFlash(NOW + 70_000 + REOPEN_AFTER_MS + 600)).toBe(-1);
  });
  it("needs reported equity and net deposits", () => {
    expect(sessionRefOf({ active: true, totals: { equity_usd: null, net_funding_usd: 1 } }, NOW)).toBeNull();
    expect(sessionRefOf({ active: false, totals: { equity_usd: 5, net_funding_usd: 1 } }, NOW)).toBeNull();
    expect(sessionRefOf({ label: "ALPHA PAPER", active: true, totals: { equity_usd: 5, net_funding_usd: 1 } }, NOW)).toMatchObject({ account: "ALPHA PAPER", currency: "USD", equity: 5, netFunding: 1 });
  });
});

// ---------------------------------------------------------------- notifications
describe("notifications: real events only", () => {
  const act: ActivityItem[] = [
    { id: "F1", at: "2026-12-06T19:00:00Z", source: "funded", symbol: "SOLUSD", title: "PAPER exit", outcome: "+$4.00 after fees", tone: "ok", url: "/trades/1" },
    { id: "M1", at: "2026-12-06T18:00:00Z", source: "mirror", symbol: "SOLUSD", title: "Mirror entry", outcome: "hypothetical", tone: "info", url: null },
  ];
  const feed = { ...initialFeedState, status: "error" as const, error: { status: 0, code: "NETWORK", message: "offline" }, lastAttemptAt: NOW } as unknown as FeedState;
  it("maps events and current conditions to categories; nothing without a source", () => {
    const n = buildNotices({ feed: { ...initialFeedState, status: "ok" }, activity: [], bots: [], now: NOW });
    expect(n).toEqual([]);
    const all = buildNotices({ feed, activity: act, bots: [], now: NOW });
    expect(all.map((x) => x.category)).toEqual(["connection", "trades", "research"]);
    expect(all[0]).toMatchObject({ title: "Backend unreachable", active: true });
  });
  it("persisting conditions keep their first-seen time; read state and categories", () => {
    const seen = new Map<string, number>();
    const a = buildNotices({ feed, activity: act, bots: [], now: NOW, firstSeen: seen });
    const b = buildNotices({ feed: { ...feed, lastAttemptAt: NOW + 7000 } as FeedState, activity: act, bots: [], now: NOW + 7000, firstSeen: seen });
    expect(b[0].at).toBe(a[0].at);
    expect(unreadCount(b, DEFAULT_NOTIFY)).toBe(3);
    expect(unreadCount(b, { seenAt: NOW, off: [] })).toBe(0);
    expect(visibleNotices(b, { seenAt: 0, off: ["research", "connection"] }).map((x) => x.category)).toEqual(["trades"]);
  });
});

// ---------------------------------------------------------------- share card
describe("P&L card", () => {
  it("export file name carries the format, period and the local (not UTC) date", () => {
    const late = new Date(2026, 11, 6, 23, 30); // local evening; in UTC this can already be the 7th
    expect(fileName({ ...DEFAULT_SHARE, period: "MONTH", layout: "portrait" }, late)).toBe("alpha-terminal-paper-pnl-month-portrait-2026-12-06.png");
  });
  it("figures for a period and the card lines", () => {
    const f = shareFigures(TRADES, "WEEK", 1000, NOW);
    expect(f).toMatchObject({ trades: 1, net: 30, pct: 3 });
    const m = cardModel(DEFAULT_SHARE, f);
    expect(m.headline).toBe("+$30.00");
    expect(m.sub).toBe("+3.00%");
    expect(m.stats.map((x) => x.k)).toEqual(["Win rate", "Trades"]);
    expect(m.periodLine).toBe("Past 7 days · realized P&L");
    expect(shareFigures(TRADES, "ALL", null, NOW).pct).toBeNull();
    expect(shareFigures(TRADES, "DAY", 1000, NOW).trades).toBe(0);
  });
  it("independent visibility of dollars, percentage, chart and statistics", () => {
    const f = shareFigures(TRADES, "ALL", 1000, NOW);
    const noUsd = cardModel({ ...DEFAULT_SHARE, showAmount: false }, f);
    expect(noUsd.headline).toBe("+2.53%");
    expect(JSON.stringify({ ...noUsd, chart: null })).not.toContain("$");
    expect(cardModel({ ...DEFAULT_SHARE, showPercent: false }, f).sub).toBeNull();
    expect(cardModel({ ...DEFAULT_SHARE, showChart: false }, f).chart).toBeNull();
    expect(cardModel({ ...DEFAULT_SHARE, showStats: false }, f).stats).toEqual([]);
    expect(cardModel({ ...DEFAULT_SHARE, showProfitFactor: true }, shareFigures([T(9, "SPY", 5, "2026-12-06T10:00:00Z")], "ALL", 1000, NOW)).stats.slice(-1)[0]).toEqual({ k: "Profit factor", v: "No losses" });
  });
  it("always carries the PAPER watermark", () => {
    expect(WATERMARK).toMatch(/PAPER/);
    expect(WATERMARK).toMatch(/NOT REAL MONEY/);
  });
  it("presets: save, rename, load, duplicate, delete, restore defaults; remembered design", () => {
    const kv = memoryKV();
    let list = upsertPreset([], "Green", { ...DEFAULT_SHARE, accent: "#ffb14a" }, new Date(NOW));
    list = upsertPreset(list, "green", { ...DEFAULT_SHARE, layout: "portrait" }, new Date(NOW + 1));
    expect(list.length).toBe(1);
    expect(list[0].config.layout).toBe("portrait");
    list = upsertPreset(list, "Night", { ...DEFAULT_SHARE, background: "midnight" }, new Date(NOW + 2));
    list = renamePreset(list, list[0].id, "Midnight run");
    expect(list[0].name).toBe("Midnight run");
    expect(renamePreset(list, list[0].id, "GREEN")).toBe(list); // name taken
    list = duplicatePreset(list, list[0].id, new Date(NOW + 3));
    expect(list.map((p) => p.name)).toEqual(["Midnight run", "Midnight run copy", "green"]);
    list = duplicatePreset(list, list[0].id, new Date(NOW + 4));
    expect(list[1].name).toBe("Midnight run copy 2");
    list = deletePreset(list, list[1].id);
    expect(list.length).toBe(3);
    savePresets(list, kv);
    expect(loadPresets(kv).map((p) => p.config.background)).toEqual(["midnight", "midnight", "black"]);
    for (let i = 0; i < 20; i++) list = upsertPreset(list, `P${i}`, DEFAULT_SHARE);
    expect(list.length).toBe(MAX_PRESETS);
    expect(duplicatePreset(list, list[0].id)).toBe(list); // full
    saveDesign({ ...DEFAULT_SHARE, font: "mono", fontScale: 9 }, kv);
    expect(loadDesign(kv)).toMatchObject({ font: "mono", fontScale: 1.25 });
    expect(loadDesign(memoryKV())).toEqual(DEFAULT_SHARE); // restore defaults = DEFAULT_SHARE
  });
  it("sanitizes stored presets", () => {
    const kv = memoryKV({ [PRESET_KEY]: JSON.stringify([{ id: "x", name: "bad", config: { period: "FOREVER", accent: "javascript:", glow: "9", showAmount: "yes", logoSize: 99 } }]) });
    const [p] = loadPresets(kv);
    expect(p.config).toEqual({ ...DEFAULT_SHARE, logoSize: 1.5 });
    expect(loadPresets(memoryKV({ [PRESET_KEY]: "{not json" }))).toEqual([]);
    expect(sanitizeConfig(null)).toEqual(DEFAULT_SHARE);
  });
  it("uploads: PNG, JPEG or WebP up to 10 MB; stored images must be plain image data URLs", () => {
    expect(checkUpload({ type: "image/png", size: 1000 })).toBeNull();
    expect(checkUpload({ type: "image/webp", size: 1000 })).toBeNull();
    expect(checkUpload({ type: "image/svg+xml", size: 1000 })).toMatch(/PNG, JPEG or WebP/);
    expect(checkUpload({ type: "image/gif", size: 1000 })).toMatch(/PNG, JPEG or WebP/);
    expect(checkUpload({ type: "image/jpeg", size: 11 * 1024 * 1024 })).toMatch(/10 MB/);
    expect(isSafeDataUrl("data:image/png;base64,iVBORw0KGgo=")).toBe(true);
    expect(isSafeDataUrl("data:image/svg+xml;base64,PHN2Zz4=")).toBe(false);
    expect(isSafeDataUrl("javascript:alert(1)")).toBe(false);
  });

  // A recording 2D context: measures text as 0.6 × font size per character.
  function fakeCtx() {
    const ctx: Record<string, unknown> = { font: "10px x", fillStyle: "", strokeStyle: "", lineWidth: 1, textAlign: "left", textBaseline: "top", globalAlpha: 1, lineJoin: "round", filter: "none" };
    const grad = { addColorStop: () => {} };
    for (const k of ["save", "restore", "fillRect", "beginPath", "arc", "fill", "fillText", "moveTo", "lineTo", "stroke", "closePath", "rect", "clip", "drawImage"]) ctx[k] = () => {};
    ctx.createRadialGradient = () => grad;
    ctx.createLinearGradient = () => grad;
    ctx.measureText = (s: string) => ({ width: [...s].length * Number(/(\d+)px/.exec(String(ctx.font))?.[1] ?? 10) * 0.6 });
    return ctx as unknown as CanvasRenderingContext2D;
  }
  const overlap = (a: Box, b: Box) => a.x < b.x + b.w - 0.5 && b.x < a.x + a.w - 0.5 && a.y < b.y + b.h - 0.5 && b.y < a.y + a.h - 0.5;
  it("no clipping or overlap in any format with combined options", () => {
    const big = { ...shareFigures(TRADES, "ALL", 1000, NOW), net: 1234567.89, pct: 123456.78 };
    const img = { width: 400, height: 300 } as unknown as CanvasImageSource;
    let checked = 0;
    for (const L of SHARE_LAYOUTS) for (const align of ["left", "center", "right"] as const) for (const position of ["top", "center", "bottom"] as const)
      for (const font of SHARE_FONTS.map((f) => f.id)) for (const fontScale of [0.8, 1.25]) for (const logoSize of [0.7, 1.5]) for (const ident of [false, true])
        for (const stats of [false, true]) for (const chart of [false, true]) {
          const c: ShareConfig = { ...DEFAULT_SHARE, layout: L.id, align, position, font, fontScale, logoSize, username: ident ? "averyveryverylongusername" : "", signature: ident ? "Systematic PAPER research, not advice" : "", showAvatar: ident, showStats: stats, showProfitFactor: true, showChart: chart };
          for (const scale of [1, 2]) {
            const boxes = drawCard(fakeCtx(), c, cardModel(c, big), { avatar: ident ? img : null }, scale);
            for (const b of boxes) {
              expect(b.x >= -0.5 && b.y >= -0.5 && b.x + b.w <= L.w * scale + 0.5 && b.y + b.h <= L.h * scale + 0.5, `${b.label} inside ${L.id}`).toBe(true);
            }
            for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
              if (overlap(boxes[i], boxes[j])) throw new Error(`${boxes[i].label} overlaps ${boxes[j].label} (${L.id} ${align} ${position} ${font} fs${fontScale} logo${logoSize} ident${ident} stats${stats} chart${chart} ×${scale})`);
            }
            checked++;
          }
        }
    expect(checked).toBe(3 * 3 * 3 * 4 * 2 * 2 * 2 * 2 * 2 * 2);
  });
  it("export draws the same layout as the preview, scaled 2×", () => {
    const c = { ...DEFAULT_SHARE, layout: "landscape" as const, username: "alpha" };
    const m = cardModel(c, shareFigures(TRADES, "ALL", 1000, NOW));
    const a = drawCard(fakeCtx(), c, m, {}, 1), b = drawCard(fakeCtx(), c, m, {}, 2);
    expect(b.map((x) => x.label)).toEqual(a.map((x) => x.label));
    b.forEach((x, i) => { expect(x.x).toBeCloseTo(a[i].x * 2, -1); expect(x.y).toBeCloseTo(a[i].y * 2, -1); });
    expect(a.map((x) => x.label)).toEqual(expect.arrayContaining(["emblem", "wordmark", "subtitle", "badge", "watermark", "headline", "percent", "chart"]));
  });
});

// ---------------------------------------------------------------- account model
describe("account model", () => {
  const verified = (trades: VerifiedTrade[]): VerifiedState => ({ status: "ok", error: null, data: { verification: "t", trades, truncated: false, excluded_closed_trades: 0 } });
  const portfolio = { active: true, totals: { equity_usd: 1030, net_funding_usd: 1000, realized_pnl_usd: 25.25, unrealized_pnl_usd: 4.75 } };
  it("combines open legacy and bot positions with closed trades", () => {
    const a = buildAccount({
      portfolio, verified: verified(TRADES), loading: false, stale: false, now: NOW,
      legacyOpen: [{ id: 7, label: "ALPHA PAPER", symbol: "SOLUSD", side: "long", qty: 1, avg_entry_price: 150, multiplier: 1, cost_basis: 150, mark_price: 155, mark_at: null, mark_source: null, mark_age_seconds: null, mark_status: "FRESH", mark_error: null, market_value: 155, unrealized_pnl: 5, unrealized_pct: 3.33, realized_pnl: 0, strategy: "ote", opened_at: "2026-12-06T10:00:00Z", open_alert_id: "a", open_order_id: "o" }],
      bots: [{ bot_id: "ALPHA-03", ledger_api: "bot", open_positions: [{ trade_id: "t1", symbol: "SOLUSD", side: "SHORT", qty: 2, entry_price: 150, stop: 155, tp: 140, collateral_usd: 300, entry_fee_usd: 0.6, opened_at: "2026-12-06T11:00:00Z", mark_price: 149, mark_at: null }] }] as never,
    });
    expect(a.open.map((x) => [x.key, x.pnl])).toEqual([["l:7", 5], ["b:t1", 2]]);
    expect(a.open[1].fees).toBe(0.6);
    expect(a.items.length).toBe(7);
  });
  it("shows no equity when the portfolio is not funded", () => {
    const a = buildAccount({ portfolio: { ...portfolio, active: false }, verified: verified([]), legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
    expect(a.equity).toBeNull();
    expect(a.funded).toBeNull();
    expect(a.series).toEqual([]);
  });
  it("futures open P&L uses the contract multiplier; unknown contracts are N/A", () => {
    const pos = (symbol: string) => ({ bot_id: "ALPHA-01", ledger_api: "bot", open_positions: [{ trade_id: "f1", symbol, side: "SHORT", qty: 2, entry_price: 21480, stop: null, tp: null, collateral_usd: 300, opened_at: "2026-12-06T11:00:00Z", mark_price: 21460, mark_at: null }] });
    const a = buildAccount({ portfolio, verified: verified([]), legacyOpen: [], loading: false, stale: false, now: NOW, bots: [pos("MNQZ6")] as never });
    expect(a.open[0].pnl).toBe(80); // 20 points × 2 contracts × $2, short
    expect(a.open[0].pnlPct).toBeCloseTo((80 / 300) * 100);
    const b = buildAccount({ portfolio, verified: verified([]), legacyOpen: [], loading: false, stale: false, now: NOW, bots: [pos("ZNH7")] as never });
    expect(b.open[0].pnl).toBeNull();
    expect(b.open[0].mark).toBe(21460);
  });
  it("mark P&L needs a mark", () => {
    expect(markPnl({ trade_id: "x", symbol: "S", side: "LONG", qty: 1, entry_price: 10, stop: null, tp: null, collateral_usd: 10, opened_at: "", mark_price: null, mark_at: null })).toBeNull();
  });
});

// ---------------------------------------------------------------- pages
function dash(portfolioOver: Partial<PaperPortfolio> = {}): DashboardData {
  return {
    generated_at: "2026-12-06T20:00:00Z", mode: "PAPER", execution: "DRY_RUN_ONLY", broker_submission: false, enable_trading: false, engine: null,
    broker: { mode: "PAPER", read_only: true, errors: [], account: null, positions: [], clock: null },
    counts: { alerts: { total: 0, dry_run: 0, rejected: 0, processing: 0, duplicates: 0 }, risk: { total: 0, approved: 0, rejected: 0 }, orders: { total: 0, dry_run_accepted: 0, unknown: 0, failed: 0 }, trades: { total: 0, open: 0, closed: 0, realized_pnl: 0 } },
    recent: { alerts: [], risk: [], orders: [], trades: [], activity: [] },
    portfolio: {
      label: "ALPHA PAPER", simulated: true, active: true, wallets: [],
      totals: { equity_usd: 1234.56, book_balance_usd: 1234.56, unallocated_usd: 0, available_usd: 900, reserved_usd: 0, realized_pnl_usd: 0, net_funding_usd: 1000, unrealized_pnl_usd: 0 },
      consistency: { ok: true, issues: [] }, history: [], strategies: {}, validated_engines: [], limits: { max_order_notional_usd: null, max_position_exposure_usd: null, short_selling_enabled: false },
      ...portfolioOver,
    },
  } as unknown as DashboardData;
}
const ok = (d: DashboardData): FeedState => ({ ...initialFeedState, status: "ok", data: d, lastSuccessAt: NOW });
const render = (path: string, state: FeedState) => renderToStaticMarkup(
  <MemoryRouter initialEntries={[path]}>
    <DashboardContext.Provider value={{ state, refresh: () => {}, signOut: idleSignOut, doSignOut: () => {}, dismissSignOut: () => {}, reconnected: false }}>
      <TerminalRoutes />
    </DashboardContext.Provider>
  </MemoryRouter>,
);
const withDash = (node: ReactElement) => renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>);

describe("navigation", () => {
  it("has exactly five destinations in the approved order", () => {
    expect(NAV.map((n) => n.label)).toEqual(["Home", "Trades", "ALPHA", "Results", "Settings"]);
  });
  it("advanced pages highlight the tab they belong to", () => {
    const tab = (p: string) => NAV[activeIndex(p)].label;
    expect(tab("/")).toBe("Home");
    expect(tab("/markets/crypto")).toBe("Home");
    expect(tab("/trades/records")).toBe("Trades");
    expect(tab("/trades/12")).toBe("Trades");
    for (const p of ["/alpha", "/bots", "/bots/ALPHA-01/chart", "/activity", "/engine", "/mirror", "/research/mffu"]) expect(tab(p), p).toBe("ALPHA");
    expect(tab("/results")).toBe("Results");
    expect(tab("/performance")).toBe("Results");
    expect(tab("/portfolio")).toBe("Settings");
  });
  it("the centre ALPHA item is the orange α button; the header is sun · α ALPHA · bell", () => {
    const html = render("/", ok(dash()));
    expect(html).toContain("bnav-alpha-btn");
    expect(html).toMatch(/<circle cx="16" cy="16" r="16" fill="#FF8B38"/);
    const top = html.slice(html.indexOf("ax-top"), html.indexOf("</header>", html.indexOf("ax-top")));
    const sun = top.indexOf("Appearance settings"), word = top.indexOf("ax-wordmark"), bell = top.indexOf("ax-bell");
    expect(sun).toBeGreaterThan(-1);
    expect(sun < word && word < bell).toBe(true);
    expect(top).toContain(">ALPHA</b>");
  });
  it("every legacy route stays reachable", () => {
    for (const p of ["/trades/1", "/performance", "/engine", "/mirror", "/research", "/research/mffu", "/bots", "/bots/ALPHA-01/chart", "/bots/trade/x", "/mirror/trade/1", "/portfolio", "/portfolio/SOLUSD", "/activity", "/settings", "/trades/records"]) {
      const html = render(p, ok(dash()));
      expect(html, p).not.toContain("Total portfolio value"); // not redirected to Home
    }
  });
});

describe("Home feed states on the real / route (the classic-Home tests in terminal.test.tsx render the old page)", () => {
  const MONEY = /\$\d/;
  const main = (html: string) => html.slice(html.indexOf("<main"));
  it("while loading: skeleton, no numbers", () => {
    const html = render("/", initialFeedState);
    expect(html).toContain("Loading portfolio");
    expect(main(html)).not.toMatch(MONEY);
  });
  it("first load failed: no numbers, the header says the connection is down", () => {
    const html = render("/", { ...initialFeedState, status: "error", error: { status: 0, code: "OFFLINE", message: "Backend unreachable" } } as FeedState);
    expect(main(html)).not.toMatch(MONEY);
    expect(main(html)).not.toContain("$0.00");
    expect(html).toMatch(/OFFLINE|unreachable/i);
  });
  it("stale: keeps the last figures and says so", () => {
    const html = render("/", { ...ok(dash()), status: "stale", error: { status: 0, code: "OFFLINE", message: "Backend unreachable" } } as FeedState);
    expect(html).toContain("Total portfolio value $1,234.56");
    expect(html).toContain("Showing the last figures received");
  });
});

describe("pages", () => {
  it("Home: value, P&L, chart with seven periods, shortcuts, positions; no Available Cash or substitute", () => {
    const html = render("/", ok(dash()));
    expect(html).toContain('data-value="$1,234.56"');
    expect(html).toContain("Total portfolio value");
    for (const r of ["1D", "1W", "1M", "3M", "YTD", "1Y", "ALL"]) expect(html).toContain(`>${r}</button>`);
    for (const s of ["/markets/crypto", "/markets/stocks", "/markets/futures"]) expect(html).toContain(`href="${s}"`);
    expect(html).toContain("Open positions");
    expect(html).not.toMatch(/Available cash|Buying power|Free cash|Free margin|Cash balance|MAIN available|Capital overview/i);
    expect(html).not.toMatch(/hide balance|privacy/i);
    expect(html).toContain("cumulative realized P&amp;L");
  });
  it("Home order: value, P&L, chart, periods, shortcuts, positions", () => {
    const html = render("/", ok(dash()));
    const order = ["ax-pf-v", "ax-pf-ch", "pc-plot", "pc-ranges", "ax-shortcuts", "Open positions"].map((k) => html.indexOf(k));
    expect(order.every((v, i) => v > -1 && (i === 0 || v > order[i - 1]))).toBe(true);
  });
  it("Markets: crypto, stocks (honest empty state) and futures (research only)", () => {
    expect(render("/markets/crypto", ok(dash()))).toContain("Crypto research");
    expect(render("/markets/stocks", ok(dash()))).toContain("No stock broker account information is available");
    const fut = render("/markets/futures", ok(dash()));
    for (const t of ["MFFU simulation", "Backtests", "Risk metrics", "Simulated funded performance", "never part of the portfolio value"]) expect(fut).toContain(t);
  });
  it("Trades: All / Wins / Losses, one four-option sort button, trophy", () => {
    const html = render("/trades?asset=futures", ok(dash()));
    expect(html.match(/class="ax-sort/g)?.length).toBe(1);
    expect(html).toContain('data-sort="recent"');
    expect(html).toContain(" Recent</button>");
    expect(html).toMatch(/ax-sort t-flat/);
    for (const o of ["All", "Wins", "Losses"]) expect(html).toMatch(new RegExp(`role="radio"[^>]*>${o}</button>`));
    expect(html).toMatch(/aria-checked="true"[^>]*>Futures</);
    expect(html).toContain('aria-label="Share P&amp;L card"');
    expect(html).toContain('href="/trades/records"');
  });
  it("the legacy trade records stay reachable", () => {
    expect(render("/trades/records", ok(dash()))).toContain("Signals");
  });
  it("ALPHA command center: organized, read-only, MFFU research included", () => {
    const html = render("/alpha", ok(dash()));
    for (const t of ["Crypto research", "Futures research", "Funded futures research", "Bots", "Engine health", "Strategy performance", "Historical backtests", "Risk monitoring", "System status", "Research reports", "Trade evidence"]) expect(html, t).toContain(t);
    for (const l of ["/bots", "/activity", "/engine", "/mirror", "/research/mffu", "/performance", "/trades/records"]) expect(html).toContain(`href="${l}"`);
    expect(html).toContain("Ask ALPHA");
    expect(html).not.toMatch(/>(Start|Activate|Enable trading|Place order)</);
  });
  it("bot timeframes are shown as the Worker sends them: 5m, never 5mm", async () => {
    expect(botMarket({ symbol: "SOLUSD", timeframe: "5m" })).toBe("SOLUSD · 5m");
    for (const f of ["./AlphaHub.tsx", "./Markets.tsx"]) {
      const src = await readCss(f);
      expect(src, f).toContain("{botMarket(b)}");
      expect(src, f).not.toContain("{b.timeframe}m");
      expect(src, f).toContain("{botStateText(b)}"); // the engine's real state, never the registry's ACTIVE
      expect(src, f).not.toContain("{b.status}");
    }
  });
  it("Results: three separate tabs and the trophy", () => {
    const html = render("/results", ok(dash()));
    for (const t of ["Overview", "Calendar", "Statistics"]) expect(html).toContain(`>${t}</button>`);
    expect(html).toContain('aria-label="Share P&amp;L card"');
    expect(html).toContain("pc-ranges"); // interactive performance chart with period filters
    expect(render("/results?tab=calendar", ok(dash()))).toContain('role="grid"');
    expect(render("/results?tab=statistics", ok(dash()))).toContain("ax-ring");
  });
  it("Calendar and Statistics render the trades they are given", () => {
    const acct = buildAccount({ portfolio: { active: true, totals: { equity_usd: 1030, net_funding_usd: 1000, realized_pnl_usd: 25.25, unrealized_pnl_usd: 0 } }, verified: { status: "ok", error: null, data: { verification: "t", trades: TRADES, truncated: false, excluded_closed_trades: 0 } }, legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
    const cal = withDash(<CalendarTab acct={acct} now={Date.parse("2026-11-15T12:00:00Z")} />);
    expect(cal).toContain("November 2026");
    expect(cal).toContain('data-value="−$4.75"'); // month total
    expect(cal).toContain("+$8.25");
    for (const t of ["Winning days", "Losing days", "No-trade days", "Previous month", "Next month", "All markets"]) expect(cal).toContain(t);
    expect(cal).toMatch(/aria-checked="true"[^>]*>\$</);
    const st = withDash(<StatisticsTab acct={acct} />);
    for (const v of ["60.0%", "+$49.50", "−$24.25", "Profit factor", "Maximum drawdown %", "Trading fees", "Total trades", "Winning trades", "Losing trades", "Break-even trades", "Win rate 60.0%: 3 wins, 2 losses"]) expect(st, v).toContain(v);
  });
  it("Calendar never calls a day a verified quiet day before the first PAPER trade (or ever, with no trades)", () => {
    // Browser check on the empty fixture showed "5 no-trade days · verified quiet days" for an account that never traded.
    const empty = buildAccount({ portfolio: { active: false, totals: { equity_usd: null, net_funding_usd: 0, realized_pnl_usd: 0, unrealized_pnl_usd: 0 } }, verified: { status: "ok", error: null, data: { verification: "t", trades: [], truncated: false, excluded_closed_trades: 0 } }, legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
    const cal = withDash(<CalendarTab acct={empty} now={Date.parse("2026-12-06T12:00:00Z")} />);
    expect(cal).not.toContain("verified quiet days");
    expect(cal).toMatch(/\d+ without data/);
    const acct = buildAccount({ portfolio: { active: true, totals: { equity_usd: 1030, net_funding_usd: 1000, realized_pnl_usd: 25.25, unrealized_pnl_usd: 0 } }, verified: { status: "ok", error: null, data: { verification: "t", trades: TRADES, truncated: false, excluded_closed_trades: 0 } }, legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
    const first = Math.min(...acct.closed.map((t) => Date.parse(t.closed_at)));
    const before = new Date(first); before.setDate(0); // a month entirely before the first close
    const earlier = withDash(<CalendarTab acct={acct} now={before.getTime()} />);
    expect(earlier).not.toContain("verified quiet days");
  });
  it("Settings: appearance, P&L card, notification preferences, data connections, security", () => {
    const html = render("/settings", ok(dash()));
    const heads = Array.from(html.matchAll(/class="sg-n">(\d+)<\/span>([^<]+)</g), (m) => `${m[1]} ${m[2]}`);
    expect(heads).toEqual(["1 Account &amp; wallets", "2 Bots &amp; risk", "3 Notifications", "4 Appearance", "5 P&amp;L card", "6 Data connections", "7 Security", "8 Advanced"]);
    for (const t of ["Verified trade events", "System warnings", "Connection issues", "Research updates", "Risk and account alerts", "Reduced"]) expect(html).toContain(t);
  });
  it("the MFFU research page is still routed", () => {
    expect(render("/research/mffu", ok(dash()))).toMatch(/MFFU/);
  });
});
