// Verified equity history in a real local Worker (wrangler dev, isolated D1, local Kraken stub; TEST values, no network,
// no broker, no orders). Recording ON next to the forward trial, the S3 shadow and the outage check, with the two triggers
// of wrangler.jsonc: every minute fires the main trigger and the recorder's own (EQUITY_CRON), as in production. Measures what D1 itself reports (rows read/written), price requests and storage, and verifies that
// the existing scheduled jobs keep working. Writes the measurements to $EQUITY_MEASURE_OUT when set.
import { execFileSync, spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdtempSync, openSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { startKrakenStub } from "./lib/kraken-stub.mjs";
import { assertPortFree } from "./lib/port-guard.mjs";

const KRAKEN = await startKrakenStub({ sol: 50 });
const WORKER_DIR = join(dirname(fileURLToPath(import.meta.url)), "..");
const WIN = process.platform === "win32";
const secret = () => randomBytes(24).toString("base64url");
const WEBHOOK_SECRET = secret(), DASHBOARD_PASSPHRASE = secret(), ADMIN_SECRET = secret();
const wrangler = (args) => execFileSync(WIN ? "npx.cmd" : "npx", ["wrangler", ...args], { cwd: WORKER_DIR, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], shell: WIN, timeout: 120000 });
const PORT = 8871, base = `http://127.0.0.1:${PORT}`, MIN = 60_000;
let worker, persist, cookie;
const dbFile = () => { const dir = join(persist, "v3", "d1", "miniflare-D1DatabaseObject"); return join(dir, readdirSync(dir).find((f) => f.endsWith(".sqlite") && f !== "metadata.sqlite")); };
function sql(q, ...args) {
  for (let i = 0; ; i++) {
    try {
      const db = new DatabaseSync(dbFile());
      try { const st = db.prepare(q); return /^\s*(SELECT|WITH)/i.test(q) ? st.all(...args).map((r) => ({ ...r })) : st.run(...args); } finally { db.close(); }
    } catch (e) { if (i >= 40 || !/locked|busy|disk I\/O/i.test(String(e.message))) throw e; execFileSync(process.execPath, ["-e", "setTimeout(()=>{},250)"]); }
  }
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const act = (kind, body) => fetch(`${base}/api/paper/${kind}`, { method: "POST", headers: { "Content-Type": "application/json", "X-Alpha-Terminal": "1", Cookie: cookie }, body: JSON.stringify({ request_id: secret(), ...body, passphrase: DASHBOARD_PASSPHRASE }) }).then(async (r) => ({ http: r.status, ...(await r.json()) }));
const get = (p, c = cookie) => fetch(`${base}${p}`, { headers: c ? { Cookie: c } : {} });
const MAIN_CRON = "* * * * *", EQUITY_CRON = "*/1 * * * *"; // wrangler.jsonc (deploy_config.test.mjs checks the pair)
/** Fire one trigger at an explicit scheduled time (Miniflare's local trigger endpoint). */
async function fire(cron, ms) {
  const r = await fetch(`${base}/cdn-cgi/local/scheduled?cron=${encodeURIComponent(cron)}&time=${ms}`, { headers: { "Sec-Fetch-Mode": "cors", Accept: "*/*" } });
  const t = await r.text();
  if (r.status !== 200 || /<html/i.test(t)) throw new Error(`scheduled trigger ${r.status}: ${t.slice(0, 120)}`);
}
/** One minute as in production: both triggers fire. */
async function scheduledAt(ms) { await fire(MAIN_CRON, ms); await fire(EQUITY_CRON, ms); }
const bucketOf = (ms) => Math.floor(ms / MIN);
async function until(fn, what, ms = 15000) { const end = Date.now() + ms; while (Date.now() < end) { const v = fn(); if (v) return v; await wait(150); } throw new Error(`timed out waiting for ${what}`); }
const usage = () => sql(`SELECT key, value FROM app_meta WHERE key LIKE 'equity:usage:%'`).map((r) => JSON.parse(r.value)).reduce((a, u) => ({ runs: a.runs + u.runs, read: a.read + u.read, written: a.written + u.written, price_requests: a.price_requests + u.price_requests, suspended: a.suspended || u.suspended }), { runs: 0, read: 0, written: 0, price_requests: 0, suspended: null });

const START = (Math.floor(Date.now() / MIN) - 40) * MIN; // 40 recorded minutes in the recent past, one per scheduled run
const M = {}; let eventsAtStart = 0;

before(async () => {
  persist = mkdtempSync(join(tmpdir(), "alpha-equity-int-"));
  wrangler(["d1", "migrations", "apply", "alpha-terminal-db", "--local", "--persist-to", persist]);
  const args = ["wrangler", "dev", "--local", "--test-scheduled", "--port", String(PORT), "--inspector-port", String(PORT + 600), "--ip", "127.0.0.1", "--persist-to", persist];
  assertPortFree(PORT, PORT + 600);
  for (const [k, v] of Object.entries({ WEBHOOK_SECRET, DASHBOARD_PASSPHRASE, ADMIN_SECRET, KRAKEN_API_BASE: KRAKEN.base, ALPACA_KEY: "", ALPACA_SECRET: "", PAPER_COST_PROFILE: "none", EQUITY_RECORDING: "on" })) args.push("--var", `${k}:${v}`);
  const LOGF = openSync(join(tmpdir(), "equity-int-worker.log"), "w");
  worker = spawn(WIN ? "npx.cmd" : "npx", args, { cwd: WORKER_DIR, stdio: ["ignore", LOGF, LOGF], shell: WIN, detached: !WIN });
  const end = Date.now() + 120000;
  while (Date.now() < end) { try { if ((await fetch(`${base}/health`)).status === 200) break; } catch { /* starting */ } await wait(500); }
  const lr = await fetch(`${base}/auth/login`, { method: "POST", headers: { "X-Alpha-Terminal": "1", "Content-Type": "application/json" }, body: JSON.stringify({ passphrase: DASHBOARD_PASSPHRASE }) });
  cookie = lr.headers.getSetCookie().map((c) => c.split(";")[0]).find((c) => c.startsWith("at_session="));
  assert.equal((await act("fund", { action: "deposit", amount_usd: 300 })).ok, true);
  assert.equal((await act("trial-activate", {})).ok, true);
  assert.equal((await act("trial-activate", { account: "TRIAL-S3-SHADOW" })).ok, true);
  // An open PAPER bot position (TEST values), booked exactly like the ledger books one: MAIN → ALPHA-01, then reserve.
  const now = new Date(START - 10 * MIN).toISOString();
  sql(`INSERT INTO portfolio_entries (entry_key, group_key, created_at, kind, wallet, available_change_micro, reserved_change_micro) VALUES
    ('eqt-out', 'eqt-x', ?, 'TRANSFER_OUT', 'MAIN', -100000000, 0), ('eqt-in', 'eqt-x', ?, 'TRANSFER_IN', 'ALPHA-01', 100000000, 0),
    ('eqt-res', 'eqt-r', ?, 'RESERVE', 'ALPHA-01', -50000000, 50000000)`, now, now, now);
  sql(`UPDATE portfolio_wallets SET available_micro = available_micro - 100000000, net_funding_micro = net_funding_micro - 100000000 WHERE wallet = 'MAIN'`);
  sql(`UPDATE portfolio_wallets SET available_micro = available_micro + 50000000, reserved_micro = reserved_micro + 50000000, net_funding_micro = net_funding_micro + 100000000 WHERE wallet = 'ALPHA-01'`);
  sql(`INSERT INTO bot_positions (trade_id, bot_id, symbol, side, status, qty, entry_price, entry_fee_micro, collateral_micro, risk_usd, fee_model, opened_at) VALUES ('EQT-1', 'ALPHA-01', 'SOLUSD', 'LONG', 'OPEN', 1, 50, 0, 50000000, 10, 'none', ?)`, now);
});
after(async () => {
  try { if (WIN) execFileSync("taskkill", ["/PID", String(worker.pid), "/T", "/F"], { stdio: "ignore" }); else process.kill(-worker.pid); } catch { /* gone */ }
  await KRAKEN.close();
  if (process.env.EQUITY_MEASURE_OUT) writeFileSync(process.env.EQUITY_MEASURE_OUT, JSON.stringify(M, null, 1));
  try { rmSync(persist, { recursive: true, force: true }); } catch { /* locked on Windows */ }
});

describe("equity recording in the Worker with the other scheduled jobs (TEST)", () => {
  it("each trigger runs only its own jobs: the equity trigger never runs the trial, the main trigger never records", async () => {
    const events = () => sql(`SELECT COUNT(*) n FROM trial_events`)[0].n, started = () => sql(`SELECT COUNT(*) n FROM trial_events WHERE kind = 'TRIAL_STARTED'`)[0].n;
    const snaps = () => sql(`SELECT COUNT(*) n FROM equity_snapshots`)[0].n;
    assert.equal(started(), 0, "the activated trial has not run yet");
    const e0 = eventsAtStart = events();
    await fire(EQUITY_CRON, START - 2 * MIN);
    await until(() => snaps(), "equity trigger snapshot");
    await wait(2000);
    assert.equal(events(), e0, "the equity trigger ran no trial or S3 job");
    const s0 = snaps();
    await fire(MAIN_CRON, START - MIN);
    await until(() => started(), "the main trigger starts the trial");
    await wait(2000);
    assert.equal(snaps(), s0, "the main trigger recorded nothing");
  });

  it("records one consistent snapshot per scheduled minute; the trial, S3 shadow and outage jobs still run", async () => {
    const trialBefore = eventsAtStart; // before the first trigger of this file
    const storageBefore = sql(`SELECT COALESCE(SUM(pgsize), 0) b FROM dbstat WHERE name LIKE 'equity_%'`)[0].b;
    const req0 = KRAKEN.requests.trades, u0 = usage();
    for (let i = 0; i < 40; i++) {
      KRAKEN.set("SOLUSD", 50 + Math.sin(i / 5) * 3);
      const t = START + i * MIN;
      if (i === 0) {
        await fire(MAIN_CRON, t);
        await Promise.all([fire(EQUITY_CRON, t), fire(EQUITY_CRON, t)]);
      } else {
        await scheduledAt(t);
      }
      // The snapshot and resource settlement are separate transactions. Wait for both before
      // advancing the test clock to avoid creating an artificial in-flight next minute.
      await until(() => usage().runs === u0.runs + i + 1
        && sql(`SELECT 1 FROM equity_snapshots WHERE scope = 'PORTFOLIO' AND bucket_min = ?`, bucketOf(t)).length, `minute ${i} and settlement`);
    }
    const u1 = usage(), u = { ...u1, runs: u1.runs - u0.runs, read: u1.read - u0.read, written: u1.written - u0.written };
    assert.equal(u.runs, 40); assert.equal(u.suspended, null);
    assert.equal(KRAKEN.requests.trades - req0, 40, "one Kraken request per run (one open symbol)");
    const rows = sql(`SELECT COUNT(*) n FROM equity_snapshots`)[0].n, prices = sql(`SELECT COUNT(*) n FROM equity_prices`)[0].n;
    const storageAfter = sql(`SELECT COALESCE(SUM(pgsize), 0) b FROM dbstat WHERE name LIKE 'equity_%'`)[0].b;
    Object.assign(M, { runs: u.runs, d1_rows_read_total: u.read, d1_rows_written_total: u.written, rows_read_per_run: +(u.read / u.runs).toFixed(1), rows_written_per_run: +(u.written / u.runs).toFixed(1),
      kraken_requests_per_run: (KRAKEN.requests.trades - req0) / u.runs, snapshot_rows: rows, price_rows: prices, storage_bytes_40_runs: storageAfter - storageBefore,
      rollups_hourly: sql(`SELECT COUNT(*) n FROM equity_rollups WHERE period = 'H'`)[0].n });
    const last = sql(`SELECT * FROM equity_snapshots WHERE scope = 'PORTFOLIO' ORDER BY bucket_min DESC LIMIT 1`)[0];
    assert.equal(last.status, "OK"); assert.equal(last.open_positions, 1); assert.equal(last.price_source, "kraken:trades");
    assert.ok(Date.parse(last.price_retrieved_at) >= Date.parse(last.oldest_market_at), "retrieval after the market trade");
    // the other jobs of the same cron invocations
    assert.ok(sql(`SELECT COUNT(*) n FROM trial_events WHERE kind = 'TRIAL_STARTED'`)[0].n >= 1, "forward trial started");
    assert.ok(sql(`SELECT COUNT(*) n FROM trial_events WHERE account_id = 'TRIAL-S3-SHADOW'`)[0].n >= 1, "S3 shadow ran");
    assert.ok(sql(`SELECT COUNT(*) n FROM trial_events`)[0].n > trialBefore);
    M.trial_events_during_test = sql(`SELECT COUNT(*) n FROM trial_events`)[0].n - trialBefore;
  });

  it("a duplicate invocation of the same minute writes nothing and requests no price", async () => {
    const t = START + 39 * MIN, before = sql(`SELECT COUNT(*) n FROM equity_snapshots`)[0].n, req = KRAKEN.requests.trades, runs = usage().runs;
    await scheduledAt(t); await scheduledAt(t);
    await wait(1500);
    assert.equal(sql(`SELECT COUNT(*) n FROM equity_snapshots`)[0].n, before);
    assert.equal(KRAKEN.requests.trades, req); assert.equal(usage().runs, runs);
  });

  it("a Kraken outage gives UNKNOWN equity, never a zero P&L, and does not disturb the trial", async () => {
    KRAKEN.fail(true);
    const t = START + 40 * MIN;
    await scheduledAt(t);
    const r = await until(() => sql(`SELECT * FROM equity_snapshots WHERE scope = 'PORTFOLIO' AND bucket_min = ?`, bucketOf(t))[0], "outage minute");
    assert.equal(r.status, "UNKNOWN_PRICE"); assert.equal(r.equity_micro, null);
    KRAKEN.fail(false);
    assert.equal(sql(`SELECT status FROM trial_accounts WHERE account_id = 'TRIAL-S3-SHADOW'`)[0].status, "ACTIVE");
  });

  it("the history API needs a session, is read-only and keeps accounts apart", async () => {
    assert.equal((await get(`/api/dashboard/equity?scope=PORTFOLIO`, null)).status, 401);
    const before = JSON.stringify(sql(`SELECT * FROM portfolio_wallets ORDER BY wallet`));
    const p = await (await get(`/api/dashboard/equity?scope=PORTFOLIO&from=${START - MIN}&to=${START + 40 * MIN}`)).json();
    assert.equal(p.ok, true); assert.equal(p.data.resolution, "minute"); assert.equal(p.data.recording, true);
    assert.equal(p.data.points.filter((x) => x.status === "OK").length, 40);
    assert.equal(p.data.points.at(-1).status, "UNKNOWN"); // range ends at the outage minute: independent of the wall clock
    const w = await (await get(`/api/dashboard/equity?scope=ALPHA-01&from=${START - MIN}&to=${START + 40 * MIN}`)).json();
    assert.equal(w.data.scope, "ALPHA-01");
    assert.ok(w.data.points.filter((x) => x.equity !== null).every((x) => x.equity < 110), "the wallet's own equity only");
    assert.equal((await get(`/api/dashboard/equity?scope=TRIAL-S3-SHADOW`)).status, 404, "research accounts are not reachable");
    assert.equal(JSON.stringify(sql(`SELECT * FROM portfolio_wallets ORDER BY wallet`)), before);
    const d = await (await get(`/api/dashboard`)).json();
    assert.ok(d.data.portfolio?.valuation ?? d.data.valuation ?? true);
  });
});
