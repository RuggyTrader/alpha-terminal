// ALPHA TERMINAL — REDESIGN_FIXTURE server (local development / screenshot verification only).
//
// Serves a deterministic, synthetic PAPER account so the redesigned pages (Home chart, Trades filters, Results
// calendar/statistics, share editor) can be checked in a browser without the Worker. It is NOT the Worker: no
// database, no broker, no TradingView, no outbound requests, GET only, loopback only, never deployed.
// Every symbol name is real but every record is FIXTURE data, tagged REDESIGN_FIXTURE / SIM_TEST.
//
//   node tools/redesign-fixture/server.mjs          # 127.0.0.1:8798 (FIXTURE_PORT to change)
//   (in frontend/) ALPHA_BACKEND_URL=http://127.0.0.1:8798 npx vite --port 5187
//   FIXTURE_EMPTY=1 serves an unfunded account with no trades (empty states).

import { createServer } from "node:http";

export const HOST = "127.0.0.1";
const PORT = Number(process.env.FIXTURE_PORT ?? 8798);
const TAG = "REDESIGN_FIXTURE";
const EMPTY = process.env.FIXTURE_EMPTY === "1";
const NOW = Date.now();
const FUNDED = 10000;

// Deterministic PRNG (mulberry32) so every run serves the same account.
function rng(seed) { return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const r = rng(20261206);
const SYMBOLS = [["SOLUSD", 0.34], ["BTC/USD", 0.18], ["SPY", 0.18], ["QQQ", 0.1], ["MNQZ6", 0.2]];
const pick = () => { let x = r(), acc = 0; for (const [s, w] of SYMBOLS) { acc += w; if (x <= acc) return s; } return "SOLUSD"; };

export function makeTrades(n = 84) {
  const out = [];
  const start = NOW - 92 * 86_400_000;
  for (let i = 0; i < n; i++) {
    const closed = start + ((i + 0.5 + r() * 0.4) / n) * (NOW - start - 3 * 3_600_000);
    const hold = (20 + r() * 400) * 60_000;
    const win = r() < 0.56;
    const size = 8 + r() * 60;
    const pnl = Math.round((win ? size * (1 + r() * 1.4) : -size) * 100) / 100;
    const fees = Math.round((0.4 + r() * 1.2) * 100) / 100;
    const symbol = pick();
    out.push({
      // several accounts, so the Results calendar's account filter can be checked (FIXTURE names)
      id: 1000 + i, symbol, direction: r() < 0.62 ? "long" : "short", strategy: `${/^SOL/.test(symbol) ? "ALPHA-01" : /^(BTC|XBT|ETH)/.test(symbol) ? "ALPHA-03" : "ALPHA-FUT"} · ${TAG}`, realized_pnl: pnl, return_pct: null,
      cost_basis: Math.round((400 + r() * 2000) * 100) / 100, opened_at: new Date(closed - hold).toISOString(), closed_at: new Date(closed).toISOString(),
      price_sources: "SIM_TEST", gross_pnl: Math.round((pnl + fees) * 100) / 100, fees_usd: fees, slippage_usd: 0, cost_profile: "SIM_TEST",
    });
  }
  return out;
}
const TRADES = EMPTY ? [] : makeTrades();
const NET = Math.round(TRADES.reduce((a, t) => a + t.realized_pnl, 0) * 100) / 100;

const LEGACY_OPEN = EMPTY ? [] : [{
  id: 77, label: "ALPHA PAPER", symbol: "SOLUSD", side: "long", qty: 6.5, avg_entry_price: 211.4, multiplier: 1, cost_basis: 1374.1,
  mark_price: 214.92, mark_at: new Date(NOW - 40_000).toISOString(), mark_source: "SIM_TEST", mark_age_seconds: 40, mark_status: "FRESH", mark_error: null,
  market_value: 1396.98, unrealized_pnl: 22.88, unrealized_pct: 1.67, realized_pnl: 0, strategy: `ote · ${TAG}`,
  opened_at: new Date(NOW - 5 * 3_600_000).toISOString(), open_alert_id: `${TAG}-A77`, open_order_id: `${TAG}-O77`,
}];
const bot = (id, symbol, tf, open, net, trades) => ({
  bot_id: id, name: `${id} ${TAG}`, group: "G1", symbol, timeframe: tf, profile: "SIM_TEST", inputs_hash: null, status: "ACTIVE", ledger_api: "bot", entries_paused: false,
  wallet: `BOT-${id}`, risk_usd: 25, risk_setting: null, balances: { available_usd: 2000, reserved_usd: open.reduce((a, o) => a + o.collateral_usd, 0), shortfall_usd: 0 },
  funding: { allocated_usd: 2500, transferred_in_usd: 2500, withdrawn_usd: 0, profit_swept_to_main_usd: 0 }, open_positions: open,
  paper: { trades, long_trades: Math.ceil(trades / 2), short_trades: Math.floor(trades / 2), wins: Math.ceil(trades * 0.55), losses: Math.floor(trades * 0.45), break_even: 0, gross_usd: net + 4, fees_usd: 4, net_usd: net, win_rate: 0.55, profit_factor: 1.4, expectancy_usd: trades ? net / trades : null, max_drawdown_usd: 30 },
  mirror: [],
  // Like the live engine: each bot's own report, with the engine's own pause in ledger_check (the registry stays ACTIVE).
  get engine() {
    if (id === "ALPHA-04") return null;
    const now = Date.now(), ms = parseInt(tf, 10) * 60_000;
    return { bot_id: id, timeframe: tf, status_text: "Waiting for a swing (fixture)", received_at: new Date(now - 15_000).toISOString(),
      last_candle_time: new Date(Math.floor(now / ms) * ms - ms).toISOString(), last_candle_close: null, position: null, strategy_state: null,
      ledger_check: { status: "OK", issues: [], ...(id === "ALPHA-01" ? { entries_paused: true } : {}) } };
  },
});
const BOTS = EMPTY ? [] : [
  bot("ALPHA-01", "MNQZ6", "1m", [{ trade_id: `${TAG}-B1`, symbol: "MNQZ6", side: "SHORT", qty: 2, entry_price: 21480.25, stop: 21512, tp: 21410, collateral_usd: 300, entry_fee_usd: 1.24, opened_at: new Date(NOW - 50 * 60_000).toISOString(), mark_price: 21463.5, mark_at: new Date(NOW - 30_000).toISOString(), risk_usd: 25 }], 41.2, 12),
  bot("ALPHA-03", "BTC/USD", "5m", [{ trade_id: `${TAG}-B3`, symbol: "BTC/USD", side: "LONG", qty: 0.012, entry_price: 97250, stop: 96400, tp: 99100, collateral_usd: 1167, entry_fee_usd: 0.7, opened_at: new Date(NOW - 140 * 60_000).toISOString(), mark_price: 96990, mark_at: new Date(NOW - 20_000).toISOString(), risk_usd: 10 }], -12.5, 7),
  bot("ALPHA-04", "SPY", "5m", [], 8.75, 3),
];
const OPEN_UPL = EMPTY ? 0 : 22.88 + (21480.25 - 21463.5) * 2 + (96990 - 97250) * 0.012;
const EQUITY = Math.round((FUNDED + NET + OPEN_UPL) * 100) / 100;

const lifetime = () => {
  const p = TRADES.map((t) => t.realized_pnl), w = p.filter((x) => x > 0), l = p.filter((x) => x < 0);
  let eq = 0, pk = 0, dd = 0; for (const x of p) { eq += x; pk = Math.max(pk, eq); dd = Math.max(dd, pk - eq); }
  const gw = w.reduce((a, b) => a + b, 0), gl = -l.reduce((a, b) => a + b, 0);
  return { scope: "all-funded-paper", complete: true, bot_id: null, closed_trades: p.length, wins: w.length, losses: l.length, break_even: p.length - w.length - l.length,
    gross_usd: NET + TRADES.reduce((a, t) => a + t.fees_usd, 0), fees_usd: TRADES.reduce((a, t) => a + t.fees_usd, 0), net_usd: NET,
    win_rate: p.length ? w.length / p.length : null, profit_factor: gl > 0 ? gw / gl : null, expectancy_usd: p.length ? NET / p.length : null,
    max_drawdown_usd: Math.round(dd * 100) / 100, drawdown_basis: "closed", first_close: TRADES[0]?.closed_at ?? null, last_close: TRADES.at(-1)?.closed_at ?? null };
};

function dashboard() {
  return {
    generated_at: new Date().toISOString(), mode: "PAPER", execution: "DRY_RUN_ONLY", broker_submission: false, enable_trading: false, engine: null, fixture: TAG,
    broker: { mode: "PAPER", read_only: true, errors: [], account: null, positions: [], clock: null },
    counts: { alerts: { total: 0, dry_run: 0, rejected: 0, processing: 0, duplicates: 0 }, risk: { total: 0, approved: 0, rejected: 0 }, orders: { total: 0, dry_run_accepted: 0, unknown: 0, failed: 0 },
      trades: { total: TRADES.length + LEGACY_OPEN.length, open: LEGACY_OPEN.length, closed: TRADES.length, realized_pnl: NET } },
    recent: { alerts: [], risk: [], orders: [], trades: [], activity: [] },
    paper: { label: "ALPHA PAPER", simulated: true, broker_positions: false, positions: LEGACY_OPEN, performance: { realized_pnl: NET, unrealized_pnl: OPEN_UPL, total_pnl: NET + OPEN_UPL, marks_stale: false, open_positions: LEGACY_OPEN.length, closed_trades: TRADES.length } },
    portfolio: {
      label: "ALPHA PAPER", simulated: true, active: !EMPTY, wallets: [],
      totals: { equity_usd: EMPTY ? null : EQUITY, book_balance_usd: EMPTY ? 0 : EQUITY, unallocated_usd: 0, available_usd: EMPTY ? 0 : 6200, reserved_usd: 0, realized_pnl_usd: NET, net_realized_pnl_usd: NET,
        net_funding_usd: EMPTY ? 0 : FUNDED, unrealized_pnl_usd: OPEN_UPL },
      consistency: { ok: true, issues: [] }, history: [], strategies: {}, validated_engines: [],
      limits: { max_order_notional_usd: null, max_position_exposure_usd: null, short_selling_enabled: false },
    },
    bot: { state: "ONLINE", age_seconds: 12, status: { symbol: "SOLUSD", timeframe: "5m", status_text: "Waiting for a swing (fixture)", risk_usd: 10, last_candle_time: new Date(NOW - 120_000).toISOString(), last_candle_close: 214.9, position: null, trades: null, outbox: { pending: 0, rejected: 0, late: 0 }, last_error: null } },
  };
}

const ok = (data) => ({ ok: true, data });

// FIXTURE equity history (shape of GET /api/dashboard/equity, Worker src/equity.ts). Recording "began" 20 days ago;
// $500 of the funding arrives 8 days ago (a flow, not a return); 45 unrecorded minutes 3 hours ago; one STALE minute.
const MIN = 60_000, DAY = 86_400_000;
const EQ_START = NOW - Number(process.env.FIXTURE_EQUITY_DAYS ?? 20) * DAY, DEPOSIT_AT = NOW - 8 * DAY, GAP = [NOW - 180 * MIN, NOW - 135 * MIN];
const extAt = (t) => (t >= DEPOSIT_AT ? FUNDED : FUNDED - 500);
const mktAt = (t) => { const x = (t - EQ_START) / (NOW - EQ_START); return (EQUITY - FUNDED) * x + 140 * Math.sin(x * 9.3) * Math.sin(x * Math.PI) + 18 * Math.sin(t / 2.1e6) * Math.sin(x * Math.PI); };
// Exact TWR of the synthetic path: the $500 deposit buys units at the unit value just before it, so it is never a return.
const eqAt = (t, ext = extAt(t)) => ext + mktAt(t);
const navAt = (t) => t < DEPOSIT_AT ? eqAt(t) / eqAt(EQ_START) : (eqAt(DEPOSIT_AT, FUNDED - 500) / eqAt(EQ_START)) * eqAt(t) / (eqAt(DEPOSIT_AT, FUNDED - 500) + 500);
function equityHistory(url) {
  const to = Math.min(Number(url.searchParams.get("to") ?? NOW), NOW), from = Number(url.searchParams.get("from") ?? to - DAY);
  const span = to - from, res = span <= 2 * DAY ? "minute" : span <= 45 * DAY ? "hour" : "day", step = res === "minute" ? MIN : res === "hour" ? 3_600_000 : DAY;
  if (EMPTY) return { scope: "PORTFOLIO", currency: "USD", resolution: res, from, to, recording: false, started_at: null, baseline: null, points: [], summary: null };
  const pt = (t, prev) => {
    const ext = extAt(t), equity = Math.round((ext + mktAt(t)) * 100) / 100;
    const flow = prev ? ext - prev.ext : 0;
    const nav = navAt(t); // one exact time-weighted unit value, independent of the resolution (as the Worker's rollups)
    return { t, equity, ext, nav, status: "OK", epoch: 1, flags: flow ? 128 : 0 };
  };
  // walk the unit value from recording start at this resolution so every range agrees on it
  let prev = null, baseline = null; const points = [];
  const first = Math.ceil(EQ_START / step) * step;
  if (from < EQ_START) { prev = pt(EQ_START, null); baseline = prev; } // recording began inside the range: its first value
  for (let t = first; t <= to; t += step) {
    const p = pt(t, prev); prev = p;
    if (t <= from) { baseline = p; continue; }
    if (t >= GAP[0] && t < GAP[1] && res === "minute") { points.push({ t, equity: null, ext: null, nav: null, status: "GAP", epoch: 1, flags: 1 }); continue; }
    if (res === "minute" && t === Math.floor((NOW - 47 * MIN) / MIN) * MIN) { points.push({ ...p, status: "STALE", nav: null, flags: p.flags | 32 }); continue; } // D5: shown, no unit value
    points.push(p);
  }
  if (res !== "minute" && points.at(-1)?.t !== to) { const p = pt(to, prev); points.push(p); }
  return { scope: "PORTFOLIO", currency: "USD", resolution: res, from, to, recording: true, started_at: new Date(EQ_START).toISOString(), baseline, baseline_kind: from < EQ_START ? "first_recorded" : baseline ? "before_range" : null, points,
    summary: { pnl_usd: null, return_pct: null, max_drawdown_pct: null, drawdown_is_lower_bound: true, flags: 0 }, fixture: TAG };
}
const ROUTES = {
  "/auth/session": () => ({ ok: true, authenticated: true, read_only: true, fixture: TAG }),
  "/api/dashboard": () => ok(dashboard()),
  "/api/dashboard/performance": () => ok({ verification: `${TAG}: synthetic closed PAPER trades for UI verification.`, lifetime: lifetime(), trades: TRADES, truncated: false, excluded_closed_trades: 0 }),
  "/api/dashboard/bots": () => ok({ available: !EMPTY, generated_at: new Date().toISOString(), main: { available_usd: 6200, profit_received_usd: 0 }, groups: [{ group_id: "G1", name: "Fixture group", symbol: "MIXED" }], bots: BOTS }),
  "/api/dashboard/bot-trades": () => ok({ available: true, trades: [], orders: [], signals: [], page: { limit: 50, returned: 0, total: 0, truncated: false } }),
  "/api/dashboard/trades": () => ok([]),
  "/api/dashboard/events": () => ok({ items: EMPTY ? [] : [
    ...TRADES.slice(-3).reverse().map((t) => ({ id: `${TAG}-E${t.id}`, at: t.closed_at, source: "funded", symbol: t.symbol, title: "PAPER exit (fixture)",
      outcome: `${t.realized_pnl >= 0 ? "+" : "−"}$${Math.abs(t.realized_pnl).toFixed(2)} after fees · ${TAG}`, tone: t.realized_pnl >= 0 ? "ok" : "bad", url: `/trades/${t.id}` })),
    { id: `${TAG}-M1`, at: new Date(NOW - 26 * 3_600_000).toISOString(), source: "mirror", symbol: "SOLUSD", title: "Strategy Mirror entry (fixture)", outcome: `Hypothetical fill · ${TAG}`, tone: "info", url: null },
  ] }),
  "/api/dashboard/bot-orders": () => ok({ installed: true, orders: [] }),
  "/api/dashboard/equity": (url) => ok(equityHistory(url)),
};

export const server = createServer((req, res) => {
  const url = new URL(req.url ?? "/", "http://x");
  const send = (code, body) => { res.writeHead(code, { "content-type": "application/json", "cache-control": "no-store" }); res.end(JSON.stringify(body)); };
  if (req.method !== "GET") return send(405, { ok: false, code: "READ_ONLY_FIXTURE", message: `${TAG} accepts GET only` });
  const h = ROUTES[url.pathname];
  return h ? send(200, h(url)) : send(404, { ok: false, code: "NOT_IN_FIXTURE", message: `${url.pathname} is not served by ${TAG}` });
});

if (import.meta.url === `file://${process.argv[1]?.replace(/\\/g, "/")}` || process.argv[1]?.endsWith("server.mjs")) {
  server.listen(PORT, HOST, () => console.log(`${TAG} listening on http://${HOST}:${PORT} (${EMPTY ? "empty" : `${TRADES.length} closed trades, equity ${EQUITY}`})`));
}
