// ALPHA TERMINAL redesign: view-model, motion, share editor and page tests. Fixture trades are test input only.

import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { activeIndex, NAV } from "../AppShell";
import { initialFeedState, type FeedState } from "../poller";
import { idleSignOut } from "../signOut";
import { DashboardContext } from "../store";
import { TerminalRoutes } from "../Terminal";
import type { DashboardData, PaperPortfolio, VerifiedTrade } from "../types";
import { buildAccount, markPnl } from "./data";
import {
  assetClassOf, cellMoney, changeOf, closedItem, computeStats, dailyPnl, EMPTY_FILTER, filterTrades, holdText, monthGrid, monthTotal, MOTION, nearestIndex,
  nextSort, portfolioSeries, type SortId, rangeSeries, SORTS, sortTrades, splitMoney, todayChange, valueAt, type TradeItem,
} from "./model";
import { RollingMoney, RollingPnl } from "./Rolling";
import { cardModel, DEFAULT_SHARE, loadPresets, MAX_PRESETS, PRESET_KEY, sanitizeConfig, savePresets, shareFigures, upsertPreset, WATERMARK } from "./share";
import { CalendarTab, StatisticsTab } from "./ResultsV2";
import { chartPath } from "./PortfolioChart";
import type { VerifiedState } from "../useVerified";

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

describe("motion constants (approved spec)", () => {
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
  it("positions each digit strip on its value", () => {
    const html = renderToStaticMarkup(<RollingMoney value={7.09} />);
    expect(html).toContain("translateY(-70%)"); // 7
    expect(html).toContain("translateY(-90%)"); // 9
    expect(html).toContain("translateY(0%)");   // 0
  });
  it("opening flash is 950 ms in the stylesheet and reduced motion disables the roll", async () => {
    const fs = (await import(/* @vite-ignore */ "node:fs" as string)) as { readFileSync: (u: URL, e: string) => string };
    const css = fs.readFileSync(new URL("./alpha.css", import.meta.url), "utf8");
    expect(css).toMatch(/pf-flash-up 950ms/);
    expect(css).toMatch(/pf-flash-down 950ms/);
    expect(css).toMatch(/prefers-reduced-motion: reduce\) \{ \.rd-strip \{ transition: none/);
    expect(css).toMatch(/--bg: #000000/);
    expect(css).toMatch(/--orange: #ff7a00/);
  });
});

describe("money split", () => {
  it("splits sign, grouped dollars and cents", () => {
    expect(splitMoney(1234.5)).toEqual({ sign: "", dollars: "1,234", cents: "50" });
    expect(splitMoney(-0.005, true)).toEqual({ sign: "−", dollars: "0", cents: "01" });
    expect(splitMoney(0.004, true)).toEqual({ sign: "", dollars: "0", cents: "00" });
    expect(splitMoney(99.999)).toEqual({ sign: "", dollars: "100", cents: "00" });
  });
});

describe("asset classes", () => {
  it("classifies crypto, stocks and futures", () => {
    for (const s of ["SOLUSD", "BTC/USD", "ETHUSDT", "KRAKEN:SOLUSD", "SOL"]) expect(assetClassOf(s), s).toBe("crypto");
    for (const s of ["MNQ", "MNQZ6", "NQ1!", "ES", "MESH27", "CL"]) expect(assetClassOf(s), s).toBe("futures");
    for (const s of ["SPY", "AAPL", "QQQ", "OPEN", "DOTS", "TSLA"]) expect(assetClassOf(s), s).toBe("stocks");
  });
});

describe("portfolio series", () => {
  const series = portfolioSeries(TRADES, 1000, 1030, NOW);
  it("steps at real closes from funded capital and ends at the reported equity", () => {
    expect(series[0].v).toBe(1000);
    expect(series.map((p) => p.v)).toEqual([1000, 1012.5, 1008.25, 1015.25, 995.25, 1025.25, 1030]);
    expect(series[series.length - 1].t).toBe(NOW);
  });
  it("is empty without a reported equity: nothing is invented", () => {
    expect(portfolioSeries(TRADES, 1000, null, NOW)).toEqual([]);
  });
  it("ranges start with the value at the range start", () => {
    const w = rangeSeries(series, "1W", NOW);
    expect(w[0].v).toBe(995.25);
    expect(w[w.length - 1].v).toBe(1030);
    expect(changeOf(w)).toEqual({ abs: 34.75, pct: (34.75 / 995.25) * 100 });
    expect(rangeSeries(series, "ALL", NOW)).toBe(series);
  });
  it("valueAt, todayChange and nearestIndex", () => {
    expect(valueAt(series, Date.parse("2026-11-15T00:00:00Z"))).toBe(1015.25);
    expect(todayChange(series, NOW)?.abs).toBe(4.75);
    expect(nearestIndex(series, 0)).toBe(0);
    expect(nearestIndex(series, 1)).toBe(series.length - 1);
    expect(nearestIndex(series, 5)).toBe(series.length - 1);
  });
  it("chart path draws steps, not slopes", () => {
    const { d } = chartPath(series);
    expect(d.startsWith("M0.0,")).toBe(true);
    expect(d).toMatch(/ H[\d.]+ V[\d.]+/);
    expect(d).not.toMatch(/ L/);
  });
});

describe("trades: filters and the single cycling sort", () => {
  const items: TradeItem[] = TRADES.map(closedItem);
  it("cycles through every sort and back", () => {
    let s: SortId = SORTS[0].id;
    const seen: SortId[] = [s];
    for (let i = 0; i < SORTS.length; i++) { s = nextSort(s); seen.push(s); }
    expect(seen).toEqual(["newest", "oldest", "pnl_desc", "pnl_asc", "symbol", "newest"]);
  });
  it("sorts", () => {
    expect(sortTrades(items, "newest").map((x) => x.symbol)).toEqual(["BTC/USD", "MNQZ6", "SPY", "SOLUSD", "SOLUSD"]);
    expect(sortTrades(items, "oldest")[0].pnl).toBe(12.5);
    expect(sortTrades(items, "pnl_desc").map((x) => x.pnl)).toEqual([30, 12.5, 7, -4.25, -20]);
    expect(sortTrades(items, "pnl_asc").map((x) => x.pnl)).toEqual([-20, -4.25, 7, 12.5, 30]);
    expect(sortTrades(items, "symbol").map((x) => x.symbol)).toEqual(["BTC/USD", "MNQZ6", "SOLUSD", "SOLUSD", "SPY"]);
  });
  it("filters by market, direction, outcome, status and search", () => {
    expect(filterTrades(items, { ...EMPTY_FILTER, asset: "crypto" }).length).toBe(3);
    expect(filterTrades(items, { ...EMPTY_FILTER, asset: "futures" }).map((x) => x.symbol)).toEqual(["MNQZ6"]);
    expect(filterTrades(items, { ...EMPTY_FILTER, side: "SHORT" }).length).toBe(2);
    expect(filterTrades(items, { ...EMPTY_FILTER, outcome: "WIN" }).length).toBe(3);
    expect(filterTrades(items, { ...EMPTY_FILTER, outcome: "LOSS" }).length).toBe(2);
    expect(filterTrades(items, { ...EMPTY_FILTER, status: "OPEN" }).length).toBe(0);
    expect(filterTrades(items, { ...EMPTY_FILTER, query: "alpha-01" }).map((x) => x.symbol)).toEqual(["MNQZ6"]);
  });
  it("links legacy trades to their proof and bot-ledger trades to theirs", () => {
    expect(closedItem(TRADES[0]).proofUrl).toBe("/trades/1");
    expect(closedItem({ ...TRADES[3], proof_url: "/bots/trade/x" }).proofUrl).toBe("/bots/trade/x");
    expect(closedItem(TRADES[3]).proofUrl).toBeNull();
  });
});

describe("calendar and statistics", () => {
  it("compacts cell amounts", () => {
    expect([cellMoney(57.4), cellMoney(-1234), cellMoney(12500), cellMoney(-4.25), cellMoney(0)]).toEqual(["+$57", "−$1.2k", "+$13k", "−$4.25", "$0.00"]);
  });
  it("groups by local close day and builds a six-week grid", () => {
    const daily = dailyPnl(TRADES);
    const nov2 = [...daily.entries()].find(([, v]) => v.trades === 2);
    expect(nov2?.[1].pnl).toBe(8.25);
    const cells = monthGrid(2026, 10, daily);
    expect(cells.length).toBe(42);
    expect(cells.filter((c) => c.inMonth).length).toBe(30);
    const tot = monthTotal(cells);
    expect(tot.trades).toBe(4);
    expect(tot.pnl).toBe(-4.75);
    expect(tot.green).toBe(2);
    expect(tot.red).toBe(1);
  });
  it("computes statistics from the closed trades", () => {
    const s = computeStats(TRADES);
    expect(s).toMatchObject({ trades: 5, wins: 3, losses: 2, netPnl: 25.25, grossProfit: 49.5, grossLoss: 24.25, maxWinStreak: 1, maxLossStreak: 1, fees: 0.5 });
    expect(s.winRate).toBe(60);
    expect(s.profitFactor).toBeCloseTo(49.5 / 24.25);
    expect(s.avgWin).toBe(16.5);
    expect(s.avgLoss).toBe(-12.13);
    expect(s.largestWin).toBe(30);
    expect(s.largestLoss).toBe(-20);
    expect(s.maxDrawdown).toBe(20);
    expect(s.long).toMatchObject({ trades: 3, net: 49.5 });
    expect(s.short).toMatchObject({ trades: 2, net: -24.25 });
    expect(s.bySymbol[0].symbol).toBe("BTC/USD");
    expect(holdText(s.avgHoldMs)).toBe("1h 0m");
  });
  it("reports N/A instead of inventing figures", () => {
    const s = computeStats([]);
    expect(s.winRate).toBeNull();
    expect(s.profitFactor).toBeNull();
    expect(s.fees).toBeNull();
    expect(computeStats([T(9, "SPY", 5, "2026-11-01T00:00:00Z", undefined, "long", null)]).fees).toBeNull(); // fee not recorded on every trade
  });
});

describe("share editor", () => {
  const mem = () => { const m = new Map<string, string>(); return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), m }; };
  it("figures for a period and the card lines", () => {
    const f = shareFigures(TRADES, "7D", 1000, NOW);
    expect(f.trades).toBe(1);
    expect(f.net).toBe(30);
    expect(f.pct).toBe(3);
    const m = cardModel(DEFAULT_SHARE, f);
    expect(m.headline).toBe("+$30.00");
    expect(m.sub).toBe("+3.00%");
    expect(m.stats.map((x) => x.k)).toEqual(["Trades", "Win rate"]);
    const all = shareFigures(TRADES, "ALL", null, NOW);
    expect(all.pct).toBeNull();
    expect(all.best).toEqual({ symbol: "BTC/USD", pnl: 30 });
  });
  it("can hide dollar amounts", () => {
    const f = shareFigures(TRADES, "ALL", 1000, NOW);
    const m = cardModel({ ...DEFAULT_SHARE, showAmount: false, showBestTrade: true }, f);
    expect(m.headline).toBe("+2.53%");
    expect(JSON.stringify(m)).not.toContain("$");
  });
  it("always carries the PAPER watermark", () => {
    expect(WATERMARK).toMatch(/PAPER/);
    expect(WATERMARK).toMatch(/NOT REAL MONEY/);
  });
  it("saves, replaces, caps and sanitizes presets", () => {
    const kv = mem();
    let list = upsertPreset([], "Green", { ...DEFAULT_SHARE, accent: "#ffb000" }, new Date(NOW));
    list = upsertPreset(list, "green", { ...DEFAULT_SHARE, layout: "story" }, new Date(NOW + 1));
    expect(list.length).toBe(1);
    expect(list[0].config.layout).toBe("story");
    for (let i = 0; i < 20; i++) list = upsertPreset(list, `P${i}`, DEFAULT_SHARE);
    expect(list.length).toBe(MAX_PRESETS);
    savePresets(list, kv);
    expect(loadPresets(kv).length).toBe(MAX_PRESETS);
    kv.setItem(PRESET_KEY, JSON.stringify([{ id: "x", name: "bad", config: { period: "FOREVER", accent: "javascript:", title: 5, showAmount: "yes" } }]));
    const [p] = loadPresets(kv);
    expect(p.config).toEqual(DEFAULT_SHARE);
    kv.setItem(PRESET_KEY, "{not json");
    expect(loadPresets(kv)).toEqual([]);
    expect(sanitizeConfig(null)).toEqual(DEFAULT_SHARE);
  });
});

describe("account model", () => {
  const verified = (trades: VerifiedTrade[]): VerifiedState => ({ status: "ok", error: null, data: { verification: "t", trades, truncated: false, excluded_closed_trades: 0 } });
  const portfolio = { active: true, totals: { equity_usd: 1030, net_funding_usd: 1000, realized_pnl_usd: 25.25, unrealized_pnl_usd: 4.75 } };
  it("combines open legacy and bot positions with closed trades", () => {
    const a = buildAccount({
      portfolio, verified: verified(TRADES), loading: false, stale: false, now: NOW,
      legacyOpen: [{ id: 7, label: "ALPHA PAPER", symbol: "SOLUSD", side: "long", qty: 1, avg_entry_price: 150, multiplier: 1, cost_basis: 150, mark_price: 155, mark_at: null, mark_source: null, mark_age_seconds: null, mark_status: "FRESH", mark_error: null, market_value: 155, unrealized_pnl: 5, unrealized_pct: 3.33, realized_pnl: 0, strategy: "ote", opened_at: "2026-12-06T10:00:00Z", open_alert_id: "a", open_order_id: "o" }],
      bots: [{ bot_id: "ALPHA-03", ledger_api: "bot", open_positions: [{ trade_id: "t1", symbol: "SOLUSD", side: "SHORT", qty: 2, entry_price: 150, stop: 155, tp: 140, collateral_usd: 300, opened_at: "2026-12-06T11:00:00Z", mark_price: 149, mark_at: null }] }] as never,
    });
    expect(a.equity).toBe(1030);
    expect(a.open.map((x) => [x.key, x.pnl])).toEqual([["l:7", 5], ["b:t1", 2]]);
    expect(a.items.length).toBe(7);
    expect(a.series[a.series.length - 1].v).toBe(1030);
  });
  it("shows no equity when the portfolio is not funded", () => {
    const a = buildAccount({ portfolio: { ...portfolio, active: false }, verified: verified([]), legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
    expect(a.equity).toBeNull();
    expect(a.series).toEqual([]);
  });
  it("futures bot positions show no mark P&L without a contract multiplier", () => {
    const a = buildAccount({ portfolio, verified: verified([]), legacyOpen: [], loading: false, stale: false, now: NOW,
      bots: [{ bot_id: "ALPHA-01", ledger_api: "bot", open_positions: [{ trade_id: "f1", symbol: "MNQZ6", side: "SHORT", qty: 2, entry_price: 21480, stop: null, tp: null, collateral_usd: 300, opened_at: "2026-12-06T11:00:00Z", mark_price: 21460, mark_at: null }] }] as never });
    expect(a.open[0].pnl).toBeNull();
    expect(a.open[0].mark).toBe(21460);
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
    expect(tab("/trades/records")).toBe("Trades");
    expect(tab("/trades/12")).toBe("Trades");
    for (const p of ["/alpha", "/bots", "/bots/ALPHA-01/chart", "/activity", "/engine", "/mirror", "/research/mffu"]) expect(tab(p), p).toBe("ALPHA");
    expect(tab("/results")).toBe("Results");
    expect(tab("/performance")).toBe("Results");
    expect(tab("/portfolio")).toBe("Settings");
  });
});

describe("pages", () => {
  it("Home: portfolio value, chart, Crypto/Stocks/Futures shortcuts, positions, no Available Cash", () => {
    const html = render("/", ok(dash()));
    expect(html).toContain('data-value="$1,234.56"');
    expect(html).toContain("Portfolio history");
    for (const s of ["/trades?asset=crypto", "/trades?asset=stocks", "/trades?asset=futures"]) expect(html).toContain(`href="${s}"`);
    expect(html).toContain("Open positions");
    expect(html).not.toMatch(/Available cash|MAIN available|Capital overview/i);
    expect(html).toContain("PAPER");
  });
  it("Trades: filters and one sort button", () => {
    const html = render("/trades?asset=futures", ok(dash()));
    expect(html.match(/class="ax-sort/g)?.length).toBe(1);
    expect(html).toContain('data-sort="newest"');
    expect(html).toMatch(/aria-checked="true"[^>]*>Futures</);
    expect(html).toContain('href="/trades/records"');
  });
  it("the legacy trade records stay reachable", () => {
    expect(render("/trades/records", ok(dash()))).toContain("Signals");
  });
  it("ALPHA hub links every advanced page, MFFU research included", () => {
    const html = render("/alpha", ok(dash()));
    for (const l of ["/bots", "/activity", "/engine", "/mirror", "/research/mffu", "/performance"]) expect(html).toContain(`href="${l}"`);
    expect(html).toContain("Ask ALPHA");
  });
  it("Results: three separate tabs", () => {
    const html = render("/results", ok(dash()));
    for (const t of ["Overview", "Calendar", "Statistics"]) expect(html).toContain(`>${t}</button>`);
    expect(html).toContain("Share P&amp;L");
    expect(render("/results?tab=calendar", ok(dash()))).toContain('role="grid"');
    expect(render("/results?tab=statistics", ok(dash()))).toContain("Long vs short");
  });
  it("Calendar and Statistics render the trades they are given", () => {
    const acct = buildAccount({ portfolio: null, verified: { status: "ok", error: null, data: { verification: "t", trades: TRADES, truncated: false, excluded_closed_trades: 0 } }, legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
    const cal = withDash(<CalendarTab acct={acct} now={Date.parse("2026-11-15T12:00:00Z")} />);
    expect(cal).toContain("November 2026");
    expect(cal).toContain("−$4.75"); // month total (exact)
    expect(cal).toContain("+$8.25"); // a cell under $10 keeps cents
    const st = withDash(<StatisticsTab acct={acct} />);
    for (const v of ["60.0%", "+$49.50", "−$24.25", "BTC/USD", "1h 0m"]) expect(st).toContain(v);
  });
  it("the MFFU research page is still routed", () => {
    expect(render("/research/mffu", ok(dash()))).toMatch(/MFFU/);
  });
});
