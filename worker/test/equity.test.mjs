// Verified equity history (src/equity.ts, src/equity_math.ts, migration 0012). Isolated in-memory SQLite with every
// migration applied; no network (prices come from an injected Kraken-shaped fetcher), no broker, no orders.
//   node --test test/equity.test.mjs
import { describe, it, before, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { loadHandlers, makeD1 } from "../scripts/dashboard-profile.mjs";

let E, M, P;
before(async () => {
  E = await loadHandlers("./src/equity", ["recordEquity", "handleEquityApi", "equityLatest", "housekeep", "valuationPolicy", "krakenLastTrades", "_resetEquityMemory", "EQUITY_LIMITS", "PORTFOLIO"]);
  M = await loadHandlers("./src/equity_math", ["Q", "dietzStep", "seqDrawdown", "composeDrawdown", "rangeChange", "rollupMinutes", "rollupBuckets"]);
  P = await loadHandlers("./src/portfolio", ["portfolioSection"]);
  globalThis.fetch = async () => { throw new Error("network disabled in tests"); };
});
beforeEach(() => E._resetEquityMemory());

const MIN = 60_000;
const T0 = Date.parse("2026-12-07T10:10:00Z");
const ON = { EQUITY_RECORDING: "on" };
const µ = (usd) => Math.round(usd * 1e6);
const KEY = { SOLUSD: "SOLUSD", XBTUSD: "XXBTZUSD", ETHUSD: "XETHZUSD" };

/** In-memory D1 with D1-shaped metadata (rows_read/rows_written), transactional batches and injectable failures. */
function d1({ noMeta = false } = {}) {
  const raw = makeD1().raw;
  const ctl = { fail: false, statements: 0, log: [] };
  const exec = (sql, args) => {
    if (ctl.fail) throw new Error("D1_ERROR: simulated database outage");
    ctl.statements++; ctl.log.push(sql.trim().slice(0, 40));
    const st = raw.prepare(sql);
    if (/^\s*(SELECT|WITH)/i.test(sql) || /\bRETURNING\b/i.test(sql)) {
      const r = st.all(...args).map((x) => ({ ...x }));
      return { results: r, meta: noMeta ? {} : { rows_read: Math.max(1, r.length), rows_written: /\bRETURNING\b/i.test(sql) ? r.length : 0 } };
    }
    const m = st.run(...args);
    return { results: [], meta: noMeta ? {} : { rows_read: 1, rows_written: Number(m.changes) } };
  };
  const stmt = (sql, args = []) => ({ sql, args, bind: (...a) => stmt(sql, a.map((v) => (v === undefined ? null : v))),
    all: async () => exec(sql, args), run: async () => exec(sql, args),
    first: async (col) => { const r = exec(sql, args).results[0] ?? null; return col && r ? r[col] : r; } });
  return { raw, ctl, prepare: (sql) => stmt(sql),
    batch: async (list) => {
      if (ctl.fail) throw new Error("D1_ERROR: simulated database outage");
      raw.exec("BEGIN");
      try { const out = list.map((s) => exec(s.sql, s.args)); raw.exec("COMMIT"); return out; } catch (e) { raw.exec("ROLLBACK"); throw e; }
    } };
}

// ---- PAPER ledger operations, exactly as the ledger books them (entries + wallet columns) ----
let K = 0;
const at = (ms) => new Date(ms).toISOString();
function entry(db, kind, wallet, avail, reserved, ms) {
  db.raw.prepare(`INSERT INTO portfolio_entries (entry_key, group_key, created_at, kind, wallet, available_change_micro, reserved_change_micro) VALUES (?, ?, ?, ?, ?, ?, ?)`)
    .run(`t${++K}`, `g${K}`, at(ms), kind, wallet, avail, reserved);
}
function deposit(db, wallet, usd, ms) {
  entry(db, usd >= 0 ? "DEPOSIT" : "WITHDRAW", wallet, µ(usd), 0, ms);
  db.raw.prepare(`UPDATE portfolio_wallets SET available_micro = available_micro + ?, net_funding_micro = net_funding_micro + ? WHERE wallet = ?`).run(µ(usd), µ(usd), wallet);
}
function transfer(db, from, to, usd, ms) {
  entry(db, "TRANSFER_OUT", from, -µ(usd), 0, ms); entry(db, "TRANSFER_IN", to, µ(usd), 0, ms);
  db.raw.prepare(`UPDATE portfolio_wallets SET available_micro = available_micro - ?, net_funding_micro = net_funding_micro - ? WHERE wallet = ?`).run(µ(usd), µ(usd), from);
  db.raw.prepare(`UPDATE portfolio_wallets SET available_micro = available_micro + ?, net_funding_micro = net_funding_micro + ? WHERE wallet = ?`).run(µ(usd), µ(usd), to);
}
function openBot(db, { id, bot = "ALPHA-01", wallet = "ALPHA-01", symbol = "SOLUSD", qty, price, ms }) {
  const c = µ(qty * price);
  db.raw.prepare(`INSERT INTO bot_positions (trade_id, bot_id, symbol, side, status, qty, entry_price, entry_fee_micro, collateral_micro, risk_usd, fee_model, opened_at, mark_price, mark_at)
    VALUES (?, ?, ?, 'LONG', 'OPEN', ?, ?, 0, ?, 10, 'none', ?, ?, ?)`).run(id, bot, symbol, qty, price, c, at(ms), price, at(ms));
  entry(db, "RESERVE", wallet, -c, c, ms);
  db.raw.prepare(`UPDATE portfolio_wallets SET available_micro = available_micro - ?, reserved_micro = reserved_micro + ? WHERE wallet = ?`).run(c, c, wallet);
}
function closeBot(db, { id, wallet = "ALPHA-01", exit, ms }) {
  const p = db.raw.prepare(`SELECT * FROM bot_positions WHERE trade_id = ?`).get(id);
  const pnl = µ((exit - p.entry_price) * p.qty), c = Number(p.collateral_micro);
  db.raw.prepare(`UPDATE bot_positions SET status = 'CLOSED', exit_price = ?, exit_fee_micro = 0, closed_at = ?, gross_pnl_micro = ?, net_pnl_micro = ? WHERE trade_id = ?`).run(exit, at(ms), pnl, pnl, id);
  entry(db, "RELEASE", wallet, c, -c, ms); entry(db, "REALIZED_PNL", wallet, pnl, 0, ms);
  db.raw.prepare(`UPDATE portfolio_wallets SET available_micro = available_micro + ? + ?, reserved_micro = reserved_micro - ?, realized_pnl_micro = realized_pnl_micro + ? WHERE wallet = ?`).run(c, pnl, c, pnl, wallet);
}

/** Kraken /0/public/Trades stand-in: the last trade is `prices[pair]`, traded `ageS` seconds before `clock`. */
function kraken(prices, { ageS = 1, fail = false, onCall } = {}) {
  const f = async (url) => {
    f.calls++;
    if (onCall) await onCall(url);
    if (fail === "timeout") { const e = new Error("timed out"); e.name = "TimeoutError"; throw e; }
    if (fail) return new Response("{}", { status: 503 });
    const pair = new URL(url).searchParams.get("pair");
    const t = (f.clock - ageS * 1000) / 1000;
    return Response.json({ error: [], result: prices[pair] ? { [KEY[pair]]: [[String(prices[pair]), "0.1", t, "b", "m", "", 1]], last: "1" } : {} });
  };
  f.calls = 0; f.clock = 0;
  return f;
}
async function rec(db, minute, { fetcher = kraken({}), env = ON, offsetMs = 2000 } = {}) {
  const sched = T0 + minute * MIN, now = sched + offsetMs;
  fetcher.clock = now;
  return E.recordEquity({ DB: db, ...env }, sched, { now, fetcher });
}
const snap = (db, scope, minute) => db.raw.prepare(`SELECT * FROM equity_snapshots WHERE scope = ? AND bucket_min = ?`).get(scope, Math.floor((T0 + minute * MIN) / MIN));
const count = (db, t = "equity_snapshots") => db.raw.prepare(`SELECT COUNT(*) AS n FROM ${t}`).get().n;
async function api(db, q, nowMs) { const r = await E.handleEquityApi({ DB: db, EQUITY_RECORDING: "on" }, new URLSearchParams(q), nowMs); return { status: r.status, body: await r.json() }; }

describe("recording switch and installation", () => {
  it("is OFF by default: no rows, no price requests, nothing read", async () => {
    const db = d1(), f = kraken({ SOLUSD: 50 });
    for (const env of [{}, { EQUITY_RECORDING: "off" }, { EQUITY_RECORDING: "true" }]) {
      assert.deepEqual(await rec(db, 0, { fetcher: f, env }), { recorded: false, reason: "disabled" });
    }
    assert.equal(count(db), 0); assert.equal(f.calls, 0); assert.equal(db.ctl.statements, 0);
  });
  it("before migration 0012 it does nothing and never throws", async () => {
    const db = d1();
    db.raw.exec("DROP TABLE equity_snapshots; DROP TABLE equity_prices; DROP TABLE equity_rollups");
    assert.equal((await rec(db, 0)).reason, "not_installed");
    const r = await api(db, `scope=PORTFOLIO&from=${T0 - MIN}&to=${T0}`, T0);
    assert.equal(r.status, 200); assert.equal(r.body.data.installed, false); assert.deepEqual(r.body.data.points, []);
  });
});

describe("accounting", () => {
  it("inception, then a duplicate invocation of the same minute changes nothing", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    const r = await rec(db, 0);
    assert.equal(r.recorded, true); assert.equal(r.status, "OK");
    const p = snap(db, "PORTFOLIO", 0);
    assert.equal(p.equity_micro, µ(100)); assert.equal(p.nav, 1); assert.equal(p.price_source, "NONE_NEEDED"); assert.equal(p.ext_cum_micro, µ(100));
    assert.ok(p.ret_flags & M.Q.EPOCH_START);
    const wallets = db.raw.prepare(`SELECT COUNT(*) AS n FROM portfolio_wallets`).get().n;
    assert.equal(count(db), 1 + wallets, "first minute: PORTFOLIO + every wallet");
    const before = count(db), f = kraken({ SOLUSD: 50 });
    const d = await rec(db, 0, { fetcher: f, offsetMs: 9000 });
    assert.equal(d.reason, "duplicate"); assert.equal(count(db), before); assert.equal(f.calls, 0);
    assert.equal(db.raw.prepare(`SELECT value FROM app_meta WHERE key = 'equity:started_at'`).get().value, at(T0));
  });

  it("deposits and withdrawals between snapshots are not returns; the unit value carries only the market move", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    await rec(db, 0);
    transfer(db, "MAIN", "ALPHA-01", 100, T0 + 20_000);
    openBot(db, { id: "B1", qty: 1, price: 50, ms: T0 + 30_000 });
    await rec(db, 1, { fetcher: kraken({ SOLUSD: 55 }) });
    let p = snap(db, "PORTFOLIO", 1);
    assert.equal(p.equity_micro, µ(105)); assert.ok(Math.abs(p.nav - 1.05) < 1e-12);
    assert.equal(p.flow_count, 0, "an internal transfer is not an external flow of the portfolio");
    assert.equal(p.ret_flags & M.Q.FLOW_APPROX, 0);

    deposit(db, "MAIN", 50, T0 + 90_000); // money in, price unchanged: no return
    await rec(db, 2, { fetcher: kraken({ SOLUSD: 55 }) });
    p = snap(db, "PORTFOLIO", 2);
    assert.equal(p.equity_micro, µ(155)); assert.ok(Math.abs(p.nav - 1.05) < 1e-12, `nav ${p.nav}`);
    assert.equal(p.flow_in_micro, µ(50)); assert.equal(p.flow_count, 1); assert.ok(p.ret_flags & M.Q.FLOW_APPROX, "a flow inside the interval is flagged approximate");

    deposit(db, "MAIN", -30, T0 + 150_000); // money out while the price rises 5
    await rec(db, 3, { fetcher: kraken({ SOLUSD: 60 }) });
    p = snap(db, "PORTFOLIO", 3);
    assert.equal(p.equity_micro, µ(130)); assert.equal(p.flow_out_micro, µ(30));
    const r = (130 - 155 + 30) / (155 - 30 * ((T0 + 3 * MIN - (T0 + 150_000)) / MIN));
    assert.ok(Math.abs(p.nav - 1.05 * (1 + r)) < 1e-9);

    const a = await api(db, `scope=PORTFOLIO&from=${T0 + MIN}&to=${T0 + 3 * MIN + 5000}`, T0 + 3 * MIN + 5000);
    assert.equal(a.status, 200);
    assert.equal(a.body.data.summary.pnl_usd, 5, "$ P&L = Δequity − Δexternal flows, exactly");
    assert.ok(a.body.data.summary.flags & M.Q.FLOW_APPROX, "the range is reported as approximate");
  });

  it("the ALPHA-01 wallet sees its transfer as a flow; the portfolio does not", async () => {
    const db = d1();
    deposit(db, "MAIN", 200, T0 - 5 * MIN);
    transfer(db, "MAIN", "ALPHA-01", 100, T0 - 4 * MIN);
    await rec(db, 0);
    transfer(db, "MAIN", "ALPHA-01", 50, T0 + 30_000);
    await rec(db, 1);
    const w = snap(db, "ALPHA-01", 1), m = snap(db, "MAIN", 1), p = snap(db, "PORTFOLIO", 1);
    assert.equal(w.flow_in_micro, µ(50)); assert.equal(m.flow_out_micro, µ(50)); assert.equal(p.flow_count, 0);
    assert.equal(w.nav, 1); assert.equal(m.nav, 1); assert.equal(p.nav, 1);
    assert.equal(w.equity_micro + m.equity_micro, p.equity_micro);
  });

  it("a trade that commits while prices are being fetched is entirely in the next snapshot, never half-counted", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    transfer(db, "MAIN", "ALPHA-01", 100, T0 - 4 * MIN);
    openBot(db, { id: "B1", qty: 1, price: 50, ms: T0 - 3 * MIN });
    await rec(db, 0, { fetcher: kraken({ SOLUSD: 50 }) });
    const statementsBefore = db.ctl.statements;
    const f = kraken({ SOLUSD: 54 }, { onCall: async () => { const prefix = db.ctl.log.slice(statementsBefore); assert.equal(prefix.length, 2); assert.match(prefix[0], /^WITH k AS/); assert.match(prefix[1], /^INSERT INTO app_meta/); closeBot(db, { id: "B1", exit: 54, ms: T0 + MIN + 1000 }); } });
    await rec(db, 1, { fetcher: f });
    const s1 = snap(db, "PORTFOLIO", 1);
    assert.equal(s1.open_positions, 1, "the snapshot is the state before the trade");
    assert.equal(s1.equity_micro, µ(104)); // book 100 + unrealized 4 at the fetched price
    await rec(db, 2, { fetcher: kraken({ SOLUSD: 70 }) });
    const s2 = snap(db, "PORTFOLIO", 2);
    assert.equal(s2.open_positions, 0); assert.equal(s2.realized_micro, µ(4)); assert.equal(s2.equity_micro, µ(104), "realized once, no unrealized left");
    assert.ok(s2.journal_max_id > s1.journal_max_id);
  });

  it("matches the dashboard's own valuation when both use the same price", async () => {
    const db = d1();
    deposit(db, "MAIN", 300, T0 - 5 * MIN);
    transfer(db, "MAIN", "ALPHA-01", 100, T0 - 4 * MIN); transfer(db, "MAIN", "ALPHA-03", 150, T0 - 4 * MIN);
    openBot(db, { id: "B1", qty: 1.5, price: 50, ms: T0 - 3 * MIN });
    openBot(db, { id: "B3", bot: "ALPHA-03", wallet: "ALPHA-03", symbol: "BTCUSD", qty: 0.001, price: 100000, ms: T0 - 3 * MIN });
    db.raw.prepare(`UPDATE bot_positions SET mark_price = CASE symbol WHEN 'SOLUSD' THEN 52.37 ELSE 101234.5 END`).run();
    await rec(db, 0, { fetcher: kraken({ SOLUSD: 52.37, XBTUSD: 101234.5 }) });
    const dash = await P.portfolioSection(db, {});
    assert.equal(snap(db, "PORTFOLIO", 0).equity_micro, µ(dash.totals.equity_usd));
    for (const w of dash.wallets) assert.equal(snap(db, w.wallet, 0).equity_micro, µ(w.equity_usd), w.wallet);
    assert.ok(dash.valuation && dash.valuation.open_positions === 2 && dash.valuation.unmarked_positions === 0);
  });
});

describe("prices: missing, stale, no policy, provider outage", () => {
  const setup = () => { const db = d1(); deposit(db, "MAIN", 100, T0 - 5 * MIN); transfer(db, "MAIN", "ALPHA-01", 100, T0 - 4 * MIN); openBot(db, { id: "B1", qty: 1, price: 50, ms: T0 - 3 * MIN }); return db; };

  it("a failed price makes equity UNKNOWN (never zero P&L), backs off, and resumes with the gap flagged", async () => {
    const db = setup();
    await rec(db, 0, { fetcher: kraken({ SOLUSD: 50 }) });
    const bad = kraken({}, { fail: true });
    await rec(db, 1, { fetcher: bad });
    const u = snap(db, "PORTFOLIO", 1);
    assert.equal(u.status, "UNKNOWN_PRICE"); assert.equal(u.equity_micro, null); assert.equal(u.unrealized_micro, null); assert.equal(u.nav, null);
    const pr = db.raw.prepare(`SELECT * FROM equity_prices WHERE bucket_min = ?`).get(u.bucket_min);
    assert.equal(pr.price, null); assert.match(pr.error, /HTTP 503/);
    const later = kraken({ SOLUSD: 51 });
    await rec(db, 2, { fetcher: later });
    assert.equal(later.calls, 0, "inside the provider backoff no request is made");
    assert.equal(snap(db, "PORTFOLIO", 2).price_source, "PROVIDER_BACKOFF");
    await rec(db, 4, { fetcher: later });
    const ok = snap(db, "PORTFOLIO", 4);
    assert.equal(later.calls, 1); assert.equal(ok.status, "OK"); assert.equal(ok.equity_micro, µ(101));
    assert.ok(ok.ret_flags & M.Q.SPANS_GAP, "the return spans unverified minutes");
    assert.ok(Math.abs(ok.nav - 1.01) < 1e-12);
    const timeout = kraken({}, { fail: "timeout" });
    await rec(db, 5, { fetcher: timeout });
    assert.equal(db.raw.prepare(`SELECT error FROM equity_prices WHERE bucket_min = ?`).get(snap(db, "PORTFOLIO", 5).bucket_min).error, "timeout");
  });

  it("a stale trade is marked STALE, with market time and retrieval time kept apart", async () => {
    const db = setup();
    await rec(db, 0, { fetcher: kraken({ SOLUSD: 50 }, { ageS: 300 }) });
    const s = snap(db, "PORTFOLIO", 0);
    assert.equal(s.status, "STALE"); assert.ok(s.ret_flags & M.Q.STALE_PRICE); assert.equal(s.price_age_s, 300);
    assert.equal(s.equity_micro, µ(100)); assert.equal(s.nav, null, "D5: shown, but excluded from returns");
    const pr = db.raw.prepare(`SELECT * FROM equity_prices`).get();
    assert.equal(Date.parse(pr.retrieved_at) - Date.parse(pr.market_at), 300_000);
    assert.equal(snap(db, "MAIN", 0).status, "OK", "a wallet without open positions is not stale");
    await rec(db, 1, { fetcher: kraken({ SOLUSD: 51 }) });
    await rec(db, 2, { fetcher: kraken({ SOLUSD: 52 }, { ageS: 400 }) });
    await rec(db, 3, { fetcher: kraken({ SOLUSD: 53 }) });
    const f = snap(db, "PORTFOLIO", 3);
    assert.equal(f.status, "OK"); assert.ok(f.ret_flags & M.Q.SPANS_GAP, "the return spans the stale minute");
    assert.ok(Math.abs(f.nav - 103 / 101) < 1e-12, "from the last fresh value (101) to 103");
    // A range that starts right after a stale minute is measured from the last VERIFIED value, never from the stale one.
    const r = (await api(db, `scope=PORTFOLIO&from=${T0 + 2 * MIN}&to=${T0 + 3 * MIN}`, T0 + 3 * MIN + 5000)).body.data;
    assert.equal(r.baseline.t, T0 + MIN, "baseline: minute 1 (verified), not minute 2 (stale)");
    assert.equal(r.baseline.status, "OK"); assert.ok(r.baseline.nav !== null);
    assert.ok(Math.abs(r.summary.return_pct / 100 - (103 / 101 - 1)) < 1e-9, `return ${r.summary.return_pct}`);
    // Over the whole span, the stale values (100 and 102) are shown but never enter the unit value or the drawdown.
    const all = (await api(db, `scope=PORTFOLIO&from=${T0 - MIN}&to=${T0 + 3 * MIN}`, T0 + 3 * MIN + 5000)).body.data;
    const stalePts = all.points.filter((p) => p.status === "STALE");
    assert.equal(stalePts.length, 2); assert.ok(stalePts.every((p) => p.equity !== null && p.nav === null));
    assert.equal(all.summary.max_drawdown_pct, 0, "only verified values 101 → 103: no drawdown");
  });

  it("instruments without a valuation policy are never priced from spot", async () => {
    assert.equal(E.valuationPolicy("MES").kind, "none"); assert.equal(E.valuationPolicy("MNQ").kind, "none"); assert.equal(E.valuationPolicy("GOLD").kind, "none");
    assert.deepEqual(E.valuationPolicy("BTCUSD"), { kind: "kraken_spot_last_trade", pair: "XBTUSD", key: "XXBTZUSD" });
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN); transfer(db, "MAIN", "ALPHA-03", 100, T0 - 4 * MIN);
    openBot(db, { id: "F1", bot: "ALPHA-03", wallet: "ALPHA-03", symbol: "MES", qty: 1, price: 50, ms: T0 - 3 * MIN });
    const f = kraken({ SOLUSD: 50 });
    await rec(db, 0, { fetcher: f });
    assert.equal(f.calls, 0);
    assert.equal(snap(db, "PORTFOLIO", 0).status, "UNKNOWN_PRICE"); assert.equal(snap(db, "MAIN", 0).status, "OK");
    assert.equal(db.raw.prepare(`SELECT source FROM equity_prices`).get().source, "NO_POLICY");
  });
});

describe("resource protection", () => {
  it("a database failure is caught, backs off, and never reaches the other scheduled jobs", async () => {
    const db = d1();
    db.ctl.fail = true;
    const r = await rec(db, 0);
    assert.equal(r.recorded, false); assert.equal(r.reason, "error");
    db.ctl.fail = false;
    assert.equal((await rec(db, 1)).reason, "backoff");
    assert.equal(db.ctl.statements, 0, "no query during the backoff");
  });

  it("daily budget exhaustion suspends recording for the rest of the UTC day", async () => {
    const db = d1();
    const day = at(T0).slice(0, 10);
    db.raw.prepare(`INSERT INTO app_meta (key, value) VALUES (?, ?)`).run(`equity:usage:${day}`, JSON.stringify({ day, runs: 999, read: 1000, written: E.EQUITY_LIMITS.rowsWrittenPerDay - 10, price_requests: 0, suspended: null }));
    const r = await rec(db, 0);
    assert.equal(r.reason, "budget"); assert.equal(count(db), 0);
    assert.match(JSON.parse(db.raw.prepare(`SELECT value FROM app_meta WHERE key = ?`).get(`equity:usage:${day}`).value).suspended, /daily budget/);
    assert.equal((await rec(db, 1)).reason, "suspended");
    // a budget can only be lowered by configuration, never raised
    const db2 = d1();
    assert.equal((await rec(db2, 0, { env: { ...ON, EQUITY_MAX_ROWS_WRITTEN_PER_DAY: "10" } })).reason, "budget");
    const db3 = d1();
    assert.equal((await rec(db3, 0, { env: { ...ON, EQUITY_MAX_ROWS_WRITTEN_PER_DAY: "999999999" } })).recorded, true);
  });

  it("suspends when its own resource use cannot be measured", async () => {
    const db = d1({ noMeta: true });
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    const r = await rec(db, 0);
    assert.equal(r.recorded, false); assert.equal(r.reason, "suspended"); assert.match(r.detail, /metadata unavailable/);
    assert.equal(count(db), 0);
  });

  it("an unreadable usage record suspends instead of guessing", async () => {
    const db = d1();
    db.raw.prepare(`INSERT INTO app_meta (key, value) VALUES (?, 'not json')`).run(`equity:usage:${at(T0).slice(0, 10)}`);
    assert.equal((await rec(db, 0)).reason, "suspended");
  });


  it("claims across simultaneous deliveries, counts the actual request, and permits the next minute after release", async () => {
    const db = d1();
    deposit(db, "ALPHA-01", 1000, T0 - 5 * MIN);
    openBot(db, { id: "OVERLAP", qty: 1, price: 50, ms: T0 - 3 * MIN });
    const started = Promise.withResolvers(), release = Promise.withResolvers();
    const f = kraken({ SOLUSD: 50 }, { onCall: async () => { started.resolve(); await release.promise; } });
    const first = rec(db, 0, { fetcher: f });
    await Promise.race([started.promise, first.then((r) => { throw new Error(JSON.stringify(r)); })]);
    const stray = kraken({ SOLUSD: 51 });
    try {
      assert.equal((await rec(db, 0, { fetcher: stray })).reason, "busy");
      assert.equal((await rec(db, 1, { fetcher: stray })).reason, "busy");
    } finally { release.resolve(); }
    assert.equal((await first).recorded, true);
    assert.equal(f.calls, 1); assert.equal(stray.calls, 0);
    const usageKey = `equity:usage:${at(T0).slice(0, 10)}`;
    const usage = () => JSON.parse(db.raw.prepare("SELECT value FROM app_meta WHERE key = ?").get(usageKey).value);
    assert.equal(usage().runs, 1); assert.equal(usage().price_requests, 1);
    assert.equal((await rec(db, 0, { fetcher: stray })).reason, "duplicate");
    assert.equal((await rec(db, 1, { fetcher: stray })).recorded, true);
    assert.equal(stray.calls, 1); assert.equal(usage().price_requests, 2);
    assert.equal(db.raw.prepare("SELECT COUNT(*) AS n FROM equity_snapshots WHERE scope='PORTFOLIO'").get().n, 2);
  });

  it("does not trust a stale usage read after another run has settled", async () => {
    const db = d1();
    const selectReady = Promise.withResolvers(), continueSelect = Promise.withResolvers();
    const delayed = { ...db, prepare(sql) {
      const stmt = db.prepare(sql);
      if (!sql.startsWith("WITH k AS")) return stmt;
      return { ...stmt, bind(...args) {
        const bound = stmt.bind(...args);
        return { ...bound, async all() {
          const old = await bound.all();
          selectReady.resolve();
          await continueSelect.promise;
          return old;
        } };
      } };
    } };
    const later = rec(delayed, 1);
    await Promise.race([selectReady.promise, later.then((r) => { throw new Error(JSON.stringify(r)); })]);
    try { assert.equal((await rec(db, 0)).recorded, true); }
    finally { continueSelect.resolve(); }
    assert.equal((await later).reason, "busy");
    assert.equal((await rec(db, 1)).recorded, true);
  });

  it("an abandoned claim fails closed until a later UTC day and lease expiry", async () => {
    const db = d1();
    const midnight = Date.parse("2026-12-08T00:00:00Z");
    const bucket = Math.floor((midnight - MIN) / MIN);
    db.raw.prepare("INSERT INTO app_meta(key,value) VALUES (?,?)").run("equity:recorder_claim",
      JSON.stringify({ bucket, day: "2026-12-07", until: midnight + 15 * MIN }));
    const run = (t) => E.recordEquity({ DB: db, ...ON }, t, { now: t + 1000, fetcher: kraken({}) });
    assert.equal((await run(midnight - MIN)).reason, "busy");
    assert.equal((await run(midnight + MIN)).reason, "busy");
    assert.equal((await run(midnight + 16 * MIN)).recorded, true);
    assert.equal((await run(midnight + 15 * MIN)).reason, "duplicate");
    const noon = Date.parse("2026-12-08T12:00:00Z");
    db.raw.prepare("UPDATE app_meta SET value=? WHERE key=?").run(
      JSON.stringify({ bucket: noon / MIN, day: "2026-12-08", until: noon + 16 * MIN }), "equity:recorder_claim");
    assert.equal((await run(noon + 30 * MIN)).reason, "busy", "same-day recovery could undercount an abandoned job");
  });

  it("per run: at most 12 statements and 5 price requests, measured, including hourly housekeeping", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN); transfer(db, "MAIN", "ALPHA-01", 100, T0 - 4 * MIN);
    openBot(db, { id: "B1", qty: 1, price: 50, ms: T0 - 3 * MIN });
    const f = kraken({ SOLUSD: 50 });
    let max = 0;
    for (let m = 0; m < 70; m++) { const r = await rec(db, m, { fetcher: f }); assert.equal(r.recorded, true, `minute ${m}: ${r.reason} ${r.detail ?? ""}`); max = Math.max(max, r.meter.statements); }
    assert.ok(max <= E.EQUITY_LIMITS.statementsPerRun, `max statements ${max}`);
    assert.equal(f.calls, 70, "one request per open symbol per minute");
    const usage = JSON.parse(db.raw.prepare(`SELECT value FROM app_meta WHERE key LIKE 'equity:usage:%'`).get().value);
    assert.equal(usage.runs, 70); assert.equal(usage.price_requests, 70); assert.ok(usage.written > 0 && usage.read > 0);
  });

  it("expired minute rows are pruned in bounded steps", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    const old = Math.floor(T0 / MIN) - 40 * 1440;
    const ins = db.raw.prepare(`INSERT INTO equity_snapshots (scope, bucket_min, observed_at, status, equity_micro, available_micro, reserved_micro, shortfall_micro, realized_micro, fees_micro, ext_cum_micro, open_positions, price_source, journal_max_id)
      VALUES ('PORTFOLIO', ?, 'x', 'OK', 1, 1, 0, 0, 0, 0, 1, 0, 'NONE_NEEDED', 0)`);
    for (let i = 0; i < 300; i++) ins.run(old + i);
    const hk = Date.parse("2026-12-07T11:03:00Z"); // minute 3: PORTFOLIO's hourly pass
    await E.recordEquity({ DB: db, ...ON }, hk, { now: hk + 1000, fetcher: kraken({}) });
    assert.equal(db.raw.prepare(`SELECT COUNT(*) AS n FROM equity_snapshots WHERE bucket_min < ?`).get(old + 1000).n, 60, "240 removed, the rest next hour");
  });
});

describe("summaries and drawdown", () => {
  it("hourly and daily rollups reproduce the exact minute drawdown; the API reports it at every resolution", async () => {
    const db = d1();
    deposit(db, "MAIN", 1000, T0 - 5 * MIN); transfer(db, "MAIN", "ALPHA-01", 1000, T0 - 4 * MIN);
    openBot(db, { id: "B1", qty: 10, price: 100, ms: T0 - 3 * MIN });
    // From 22:50 to 00:40 UTC: up, deep dip across the hour boundary, recovery, second dip.
    const start = Date.parse("2026-12-07T22:50:00Z"), base = (start - T0) / MIN;
    const path = (i) => 100 + 10 * Math.sin(i / 9) - (i > 50 && i < 75 ? 12 : 0);
    const navs = [];
    for (let i = 0; i < 111; i++) {
      if (i === 60) deposit(db, "MAIN", 500, start + i * MIN - 30_000); // a flow inside the range: % must still agree everywhere
      await rec(db, base + i, { fetcher: kraken({ SOLUSD: path(i) }) });
      navs.push(snap(db, "PORTFOLIO", base + i).nav);
    }
    const H = db.raw.prepare(`SELECT * FROM equity_rollups WHERE scope = 'PORTFOLIO' AND period = 'H' ORDER BY bucket`).all();
    assert.equal(H.length, 2, "23:00 hour rolled up at 00:03 and 22:00 at 23:03");
    const D = db.raw.prepare(`SELECT * FROM equity_rollups WHERE scope = 'PORTFOLIO' AND period = 'D'`).all();
    assert.equal(D.length, 1, "the UTC day of 2026-12-07 rolled up at 00:30");
    assert.equal(D[0].min_expected, 1440); assert.ok(D[0].min_missing > 1300, "minutes before recording began are missing, not invented");
    const exactAll = M.seqDrawdown(navs).mdd;
    const end = start + 110 * MIN + 5000;
    const minute = await api(db, `scope=PORTFOLIO&from=${start}&to=${end}`, end);
    assert.equal(minute.body.data.resolution, "minute");
    assert.ok(Math.abs(minute.body.data.summary.max_drawdown_pct / 100 - exactAll) < 1e-12);
    const hourly = await api(db, `scope=PORTFOLIO&from=${start - 3 * 86_400_000}&to=${end}`, end);
    assert.equal(hourly.body.data.resolution, "hour");
    assert.ok(Math.abs(hourly.body.data.summary.max_drawdown_pct / 100 - exactAll) < 1e-12, `hourly ${hourly.body.data.summary.max_drawdown_pct} vs ${exactAll * 100}`);
    const daily = await api(db, `scope=PORTFOLIO&from=${start - 90 * 86_400_000}&to=${end}`, end);
    assert.equal(daily.body.data.resolution, "day");
    assert.ok(Math.abs(daily.body.data.summary.max_drawdown_pct / 100 - exactAll) < 1e-12, `daily ${daily.body.data.summary.max_drawdown_pct} vs ${exactAll * 100}`);
    assert.equal(daily.body.data.summary.drawdown_is_lower_bound, true, "the day includes minutes before recording began");
    // recording began inside the range: every resolution measures from the first recorded value
    assert.equal(daily.body.data.baseline_kind, "first_recorded"); assert.equal(hourly.body.data.baseline_kind, "first_recorded");
    assert.equal(daily.body.data.baseline.t, start);
    assert.equal(daily.body.data.summary.pnl_usd, minute.body.data.summary.pnl_usd);
    assert.ok(Math.abs(daily.body.data.summary.return_pct - minute.body.data.summary.return_pct) < 1e-9);
    // the same span gives the same time-weighted % at every resolution (rollups carry the minute unit value, not their own)
    assert.equal(hourly.body.data.summary.pnl_usd, minute.body.data.summary.pnl_usd);
    assert.ok(Math.abs(hourly.body.data.summary.return_pct - minute.body.data.summary.return_pct) < 1e-9, `hourly ${hourly.body.data.summary.return_pct} vs minute ${minute.body.data.summary.return_pct}`);
    assert.ok(minute.body.data.summary.flags & M.Q.FLOW_APPROX, "the deposit is in range");
  });

  it("composeDrawdown is exact for any split of a sequence into buckets", () => {
    let seed = 7; const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
    for (let t = 0; t < 200; t++) {
      const n = 5 + Math.floor(rnd() * 80), navs = []; let v = 1;
      for (let i = 0; i < n; i++) { v *= 1 + (rnd() - 0.5) * 0.1; navs.push(v); }
      const buckets = []; let i = 0;
      while (i < n) { const k = 1 + Math.floor(rnd() * 10), part = navs.slice(i, i + k); buckets.push({ high: Math.max(...part), low: Math.min(...part), dd: M.seqDrawdown(part).mdd }); i += k; }
      assert.ok(Math.abs(M.composeDrawdown(buckets).mdd - M.seqDrawdown(navs).mdd) < 1e-12);
    }
  });
});

describe("API: gaps, epochs, isolation", () => {
  it("before recording began there is nothing to show, and nothing is invented", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    const r = await api(db, `scope=PORTFOLIO&from=${T0 - 86_400_000}&to=${T0}`, T0);
    assert.equal(r.status, 200);
    assert.deepEqual(r.body.data.points, []); assert.equal(r.body.data.started_at, null);
    assert.equal(r.body.data.summary.pnl_usd, null); assert.equal(r.body.data.summary.return_pct, null); assert.equal(r.body.data.summary.max_drawdown_pct, null);
  });

  it("minutes the recorder did not run are GAP points and make the drawdown a lower bound", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    for (const m of [0, 1, 2, 6, 7]) await rec(db, m);
    const r = await api(db, `scope=PORTFOLIO&from=${T0}&to=${T0 + 7 * MIN + 5000}`, T0 + 7 * MIN + 5000);
    assert.deepEqual(r.body.data.points.map((p) => p.status), ["OK", "OK", "GAP", "GAP", "GAP", "OK", "OK"], "points after `from`; minute 0 is the baseline");
    assert.equal(r.body.data.baseline.t, T0);
    assert.equal(r.body.data.summary.drawdown_is_lower_bound, true);
    assert.equal(r.body.data.started_at, at(T0));
    assert.ok(snap(db, "PORTFOLIO", 6).ret_flags & M.Q.SPANS_GAP);
  });

  it("a ledger reset starts a new epoch; a range across epochs claims no return", async () => {
    const db = d1();
    deposit(db, "MAIN", 100, T0 - 5 * MIN);
    await rec(db, 0);
    db.raw.exec(`DELETE FROM portfolio_entries; UPDATE portfolio_wallets SET available_micro = 0, net_funding_micro = 0`);
    deposit(db, "MAIN", 40, T0 + 30_000);
    db.raw.exec(`DELETE FROM portfolio_entries WHERE id > 0; DELETE FROM sqlite_sequence WHERE name = 'portfolio_entries'`);
    await rec(db, 1);
    const s = snap(db, "PORTFOLIO", 1);
    assert.equal(s.epoch, 2); assert.ok(s.ret_flags & M.Q.EPOCH_START);
    const r = await api(db, `scope=PORTFOLIO&from=${T0}&to=${T0 + MIN + 5000}`, T0 + MIN + 5000);
    assert.equal(r.body.data.summary.return_pct, null); assert.equal(r.body.data.summary.pnl_usd, null);
  });

  it("each account is separate; unknown or malformed scopes are refused", async () => {
    const db = d1();
    deposit(db, "MAIN", 300, T0 - 5 * MIN); transfer(db, "MAIN", "ALPHA-01", 100, T0 - 4 * MIN);
    await rec(db, 0); await rec(db, 1);
    const w = await api(db, `scope=ALPHA-01&from=${T0}&to=${T0 + MIN + 5000}`, T0 + MIN + 5000);
    assert.equal(w.status, 200); assert.equal(w.body.data.scope, "ALPHA-01"); assert.equal(w.body.data.currency, "USD");
    assert.ok(w.body.data.points.every((p) => p.equity === 100));
    const p = await api(db, `scope=PORTFOLIO&from=${T0}&to=${T0 + MIN + 5000}`, T0 + MIN + 5000);
    assert.ok(p.body.data.points.every((x) => x.equity === 300));
    assert.equal((await api(db, `scope=ALPHA-99&from=${T0}&to=${T0 + MIN}`, T0 + MIN)).status, 404);
    assert.equal((await api(db, `scope=${encodeURIComponent("x' OR 1=1 --")}&from=${T0}&to=${T0 + MIN}`, T0 + MIN)).status, 400);
    assert.equal((await api(db, `scope=PORTFOLIO&from=${T0 + MIN}&to=${T0}`, T0 + MIN)).status, 400);
    assert.throws(() => db.raw.prepare(`INSERT INTO equity_snapshots (scope, bucket_min, observed_at, currency, status, available_micro, reserved_micro, shortfall_micro, realized_micro, fees_micro, ext_cum_micro, open_positions, price_source, journal_max_id) VALUES ('X', 1, 'x', 'EUR', 'OK', 0, 0, 0, 0, 0, 0, 0, 'x', 0)`).run(), /CHECK/);
  });
});

describe("scheduled routing (src/index.ts)", () => {
  it("shared trigger by default; with EQUITY_CRON the recorder runs only in its own trigger's invocation", async () => {
    const W = (await loadHandlers("./src/index", ["default"])).default;
    const fire = async (env, cron, minute) => { const ps = []; await W.scheduled({ cron, scheduledTime: T0 + minute * MIN }, env, { waitUntil: (p) => ps.push(p) }); await Promise.all(ps); };
    const db = d1(); deposit(db, "MAIN", 10, T0 - MIN);
    await fire({ DB: db, ...ON }, "* * * * *", 0);
    assert.ok(snap(db, "PORTFOLIO", 0), "no EQUITY_CRON: recorded in the main trigger");
    const db2 = d1(); deposit(db2, "MAIN", 10, T0 - MIN);
    const env2 = { DB: db2, ...ON, EQUITY_CRON: "*/1 * * * *" };
    await fire(env2, "* * * * *", 0);
    assert.equal(snap(db2, "PORTFOLIO", 0), undefined, "the main trigger no longer records");
    const before = db2.ctl.statements;
    await fire(env2, "*/1 * * * *", 1);
    assert.ok(snap(db2, "PORTFOLIO", 1), "its own trigger records");
    assert.ok(db2.ctl.log.slice(before).every((q) => !/trial|engine_outage|bots WHERE/i.test(q)), "and runs nothing else");
    const db3 = d1();
    await fire({ DB: db3, EQUITY_CRON: "*/1 * * * *" }, "*/1 * * * *", 0);
    assert.equal(count(db3), 0, "recording off: the dedicated trigger is a no-op");
  });
  it("keeps the three primary jobs and never records equity when the cron values collide", async () => {
    const W = (await loadHandlers("./src/index", ["default"])).default;
    for (const recording of ["off", "on"]) {
      const db = d1(); deposit(db, "MAIN", 10, T0 - MIN);
      const jobs = [];
      await W.scheduled({ cron: "* * * * *", scheduledTime: T0 },
        { DB: db, EQUITY_RECORDING: recording, EQUITY_CRON: "* * * * *" }, { waitUntil: (p) => jobs.push(p) });
      await Promise.all(jobs);
      assert.equal(jobs.length, 3);
      assert.equal(count(db), 0);
    }
  });
});
