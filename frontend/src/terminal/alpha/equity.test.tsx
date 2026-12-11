// Recorded equity history on Home (equity.ts, HomeV2.tsx, PortfolioChart.tsx) and the multi-account calendar filter.
// Every number below is TEST input.
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { VerifiedTrade } from "../types";
import { buildAccount, type AlphaAccount } from "./data";
import { EQ_FLAG, equityChange, equitySeries, equityWindow, type EqPoint, type EquityHistory } from "./equity";
import { equityView, homeModel, PortfolioHeader } from "./HomeV2";
import { CHART_RANGES, rangeStart } from "./model";
import { chartGeometry, chartPath, domainOf, segmentsOf } from "./PortfolioChart";
import { CalendarTab } from "./ResultsV2";

const NOW = Date.parse("2026-12-07T15:00:00Z"), MIN = 60_000;
const P = (m: number, equity: number | null, ext: number | null, nav: number | null, status: EqPoint["status"] = "OK", flags = 0, epoch = 1): EqPoint => ({ t: NOW - (60 - m) * MIN, equity, ext, nav, status, epoch, flags });
const hist = (points: EqPoint[], extra: Partial<EquityHistory> = {}): EquityHistory => ({
  scope: "PORTFOLIO", currency: "USD", resolution: "minute", recording: true, started_at: new Date(NOW - 30 * 86_400_000).toISOString(),
  baseline: P(0, 1000, 1000, 1), points, summary: null, ...extra,
});
const acctOf = (equity: number | null, funded: number | null): AlphaAccount => buildAccount({
  portfolio: { active: true, totals: { equity_usd: equity, net_funding_usd: funded ?? 0, realized_pnl_usd: 0, unrealized_pnl_usd: 0 } },
  verified: { status: "ok", error: null, data: { verification: "t", trades: [], truncated: false, excluded_closed_trades: 0 } }, legacyOpen: [], bots: [], loading: false, stale: false, now: NOW,
});
// 1000 → market +50 → deposit 500 (no return) → market −31 → unknown price → recovered
const H = hist([P(1, 1050, 1000, 1.05), P(2, 1550, 1500, 1.05, "OK", EQ_FLAG.FLOW_APPROX), P(3, 1519, 1500, 1.029), P(4, null, 1500, null, "UNKNOWN"), P(5, 1530, 1500, 1.0365, "OK", EQ_FLAG.SPANS_GAP)]);

describe("recorded equity: series, figures, honesty", () => {
  it("draws valued points only and never bridges unknown time", () => {
    const s = equitySeries(H);
    expect(s.map((p) => p.v)).toEqual([1050, 1550, 1519, 1530]);
    expect(s.map((p) => !!p.gap)).toEqual([false, false, false, true]);
    const dom = domainOf(s);
    const g = chartGeometry(s, dom);
    expect(g.gaps).toBe(1);
    expect((g.d.match(/M/g) ?? []).length).toBe(2);
    expect(segmentsOf(s).map((x) => x.length)).toEqual([3, 1]);
    const noGap = s.slice(0, 3);
    expect(chartGeometry(noGap, domainOf(noGap)).d).toBe(chartPath(noGap, domainOf(noGap)).d); // unchanged design without gaps
  });
  it("scrubbing gives the recorded balance, $ P&L net of deposits, the time-weighted % and the time", () => {
    const at1 = equityChange(H, 1)!; // after the $500 deposit
    expect(at1.abs).toBe(50); expect(at1.pct).toBeCloseTo(5, 10); expect(at1.approx).toBe(true);
    const at2 = equityChange(H, 2)!;
    expect(at2.abs).toBe(19); expect(at2.pct).toBeCloseTo(2.9, 10);
    const v = equityView(acctOf(1530, 1500), H, "1D", 2, NOW);
    expect(v.value).toBe(1519);
    expect(v.change).toEqual({ abs: 19, pct: at2.pct });
    expect(v.when).toMatch(/Dec 7, 2026/);
    expect(v.basis).toMatch(/Time-weighted/);
  });
  it("release restores the current figures (live equity, live net deposits)", () => {
    const v = equityView(acctOf(1545, 1500), H, "1D", null, NOW);
    expect(v.value).toBe(1545);
    expect(v.change!.abs).toBe(45); // 1545 − 1000 − (1500 − 1000)
    expect(v.change!.pct).toBeCloseTo((1.0365 * (1545 / 1530) - 1) * 100, 9);
  });
  it("money moved since the last recorded minute: $ stays exact, % is the recorded one, as of its time", () => {
    const c = equityChange(H, null, { equity: 1745, funded: 1700 })!;
    expect(c.abs).toBe(45); expect(c.pct).toBeCloseTo(3.65, 9); expect(c.asOf).toBe(H.points[4].t);
    expect(equityView(acctOf(1745, 1700), H, "1D", null, NOW).notes.join(" ")).toMatch(/as of/);
  });
  it("no % across a ledger reset or exhausted capital; no figures at all across epochs", () => {
    const reset = hist([P(1, 1050, 1000, 1.05), P(2, 300, 300, 1, "OK", EQ_FLAG.EPOCH_START, 2)]);
    expect(equityChange(reset, 1)).toBeNull();
    expect(equityChange(reset, null, { equity: 300, funded: 300 })).toBeNull();
    const wiped = hist([P(1, 0, 1000, 0, "OK", EQ_FLAG.CAPITAL_EXHAUSTED), P(2, 500, 1500, 1, "OK", EQ_FLAG.SEGMENT_START)]);
    expect(equityChange(wiped, 1)!.pct).toBeNull();
  });
  it("a stale valuation is labelled while scrubbing", () => {
    const h = hist([P(1, 1050, 1000, 1.05), P(2, 1051, 1000, null, "STALE", EQ_FLAG.STALE_PRICE), P(3, 1052, 1000, 1.052)]);
    expect(equitySeries(h)).toHaveLength(3); // shown
    const v = equityView(acctOf(1052, 1000), h, "1D", 1, NOW);
    expect(v.notes.join(" ")).toMatch(/older than two minutes/);
    expect(v.value).toBe(1051); expect(v.change).toEqual({ abs: 51, pct: null }); // $ only: excluded from returns
    expect(equityChange(h, 2)!.pct).toBeCloseTo(5.2, 9);
    expect(v.notes.join(" ")).not.toMatch(/ledger reset/); // the missing % is explained by staleness, not a reset
    expect(v.basis).toBe("Recorded value"); // no "time-weighted" label without a %
    // an hour or day that closed on a verified value but contains stale minutes keeps its % and says so
    const hr = hist([P(1, 1050, 1000, 1.05), P(2, 1060, 1000, 1.06, "STALE", EQ_FLAG.STALE_PRICE)]);
    const vh = equityView(acctOf(1060, 1000), hr, "1M", 1, NOW);
    expect(vh.notes.join(" ")).toMatch(/Some minutes in this period/);
    expect(vh.change!.pct).not.toBeNull();
  });
  it("header: scrubbing shows the recorded value without the opening flash; release shows the current value", () => {
    const acct = acctOf(1545, 1500);
    const r = (scrub: number | null) => renderToStaticMarkup(<MemoryRouter><PortfolioHeader acct={acct} range="1D" pts={[]} scrub={scrub} view={equityView(acct, H, "1D", scrub, NOW)} /></MemoryRouter>);
    const s = r(2);
    expect(s).toContain('data-value="$1,519.00"'); expect(s).toContain("Recorded portfolio value"); expect(s).not.toContain("pf-flash");
    expect(s).not.toContain("Past total equity is not recorded");
    const l = r(null);
    expect(l).toContain('data-value="$1,545.00"'); expect(l).not.toContain("data-scrub");
  });
});

describe("periods and unavailable states", () => {
  it("all seven periods query a valid window ending now (ALL within the API's span limit)", () => {
    expect(CHART_RANGES).toEqual(["1D", "1W", "1M", "3M", "YTD", "1Y", "ALL"]);
    for (const r of CHART_RANGES) {
      const w = equityWindow(r, NOW);
      expect(w.to).toBe(NOW); expect(w.from).toBeLessThan(NOW);
      if (r !== "ALL") expect(w.from).toBe(rangeStart(r, NOW));
      else expect(NOW - w.from).toBeLessThan(20 * 365 * 86_400_000);
    }
  });
  it("recording began inside the period: the change is since recording began, never before", () => {
    const started = NOW - 10 * 86_400_000;
    const h = hist([P(1, 1000, 1000, 1), P(2, 1010, 1000, 1.01)], { baseline: null, started_at: new Date(started).toISOString(), resolution: "hour" });
    const v = equityView(acctOf(1010, 1000), h, "1M", null, NOW);
    expect(v.when).toMatch(/^Since recording began/);
    expect(v.change!.abs).toBe(10);
    // hourly/daily ranges: the API supplies the first recorded value as the baseline
    const h2 = hist([P(2, 1010, 1000, 1.01)], { baseline: P(1, 1000, 1000, 1), baseline_kind: "first_recorded", started_at: new Date(started).toISOString(), resolution: "day" });
    const v2 = equityView(acctOf(1010, 1000), h2, "1Y", null, NOW);
    expect(v2.when).toMatch(/^Since recording began/); expect(v2.change!.abs).toBe(10);
  });
  it("falls back to realized P&L, saying why, when equity is not recorded", () => {
    const acct = acctOf(1000, 1000);
    expect(homeModel(acct, { status: "unsupported", data: null }, "1M", null, NOW).note).toMatch(/not recorded by this Worker/);
    expect(homeModel(acct, { status: "ok", data: hist([], { recording: false, started_at: null, baseline: null }) }, "1M", null, NOW).note).toMatch(/recording is off/);
    expect(homeModel(acct, { status: "ok", data: hist([], { recording: true, started_at: null, baseline: null }) }, "1M", null, NOW).note).toMatch(/first minute has not been recorded/);
    expect(homeModel(acct, { status: "ok", data: hist([P(1, 1000, 1000, 1)], { baseline: null }) }, "1D", null, NOW).note).toMatch(/fewer than two recorded values/);
    const m = homeModel(acct, { status: "ok", data: H }, "1D", null, NOW);
    expect(m.mode).toBe("equity"); expect(m.points).toHaveLength(4);
  });
});

describe("Results calendar: multi-account filtering", () => {
  const T = (id: number, strategy: string, pnl: number, closed: string): VerifiedTrade => ({ id, symbol: "SOLUSD", direction: "long", strategy, realized_pnl: pnl, return_pct: null, cost_basis: 100, opened_at: new Date(Date.parse(closed) - 3_600_000).toISOString(), closed_at: closed, price_sources: "kraken", fees_usd: 0 });
  const trades = [T(1, "ALPHA-01", 10, "2026-11-03T15:00:00Z"), T(2, "ALPHA-03", -4, "2026-11-03T16:00:00Z"), T(3, "ALPHA-01", 2.5, "2026-11-05T15:00:00Z")];
  const acct = buildAccount({ portfolio: { active: true, totals: { equity_usd: 1008.5, net_funding_usd: 1000, realized_pnl_usd: 8.5, unrealized_pnl_usd: 0 } }, verified: { status: "ok", error: null, data: { verification: "t", trades, truncated: false, excluded_closed_trades: 0 } }, legacyOpen: [], bots: [], loading: false, stale: false, now: NOW });
  const cal = (a: string) => renderToStaticMarkup(<MemoryRouter><CalendarTab acct={acct} now={Date.parse("2026-11-20T12:00:00Z")} initialAccount={a} /></MemoryRouter>);
  it("all accounts combined, and each account alone", () => {
    expect(cal("ALL")).toContain('data-value="+$8.50"');
    expect(cal("ALL")).toContain("All accounts");
    expect(cal("ALPHA-01")).toContain('data-value="+$12.50"');
    expect(cal("ALPHA-03")).toContain('data-value="−$4.00"');
    // one account's % is of the WHOLE portfolio's net deposits, and the label says so
    expect(cal("ALL")).toContain("% of net deposits"); expect(cal("ALL")).not.toContain("total portfolio");
    expect(cal("ALPHA-01")).toContain("% of total portfolio net deposits");
    // no trade of another account leaks into a filtered day
    expect(cal("ALPHA-03")).not.toMatch(/\+\$10|\+\$2\.5/);
  });
});
