// CPU proxy for the equity recorder's scheduled run (src/equity.ts): JavaScript time per run EXCLUDING SQL execution and
// the price request (Workers bill CPU, not I/O wait). In-memory SQLite with every migration, production-shaped ledger,
// TEST prices; no network. Workers' 10 ms CPU limit per invocation is shared with the trial, S3 and outage jobs.
//   node scripts/equity-profile.mjs [--runs 300] [--open 2] [--json]
import { DatabaseSync } from "node:sqlite";
import { readdirSync, readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { loadHandlers } from "./dashboard-profile.mjs";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i === -1 ? d : process.argv[i + 1]; };
const RUNS = Number(arg("runs", "300")), OPEN = Number(arg("open", "2"));
const MIN = 60_000;

function d1() {
  const raw = new DatabaseSync(":memory:");
  for (const f of readdirSync(join(ROOT, "migrations")).filter((f) => /^\d{4}_.*\.sql$/.test(f)).sort()) raw.exec(readFileSync(join(ROOT, "migrations", f), "utf8"));
  const t = { sql: 0 };
  const exec = (sql, args) => {
    const s = performance.now();
    try {
      const st = raw.prepare(sql);
      if (/^\s*(SELECT|WITH)/i.test(sql)) { const r = st.all(...args).map((x) => ({ ...x })); return { results: r, meta: { rows_read: Math.max(1, r.length), rows_written: 0 } }; }
      const m = st.run(...args); return { results: [], meta: { rows_read: 1, rows_written: Number(m.changes) } };
    } finally { t.sql += performance.now() - s; }
  };
  const stmt = (sql, args = []) => ({ sql, args, bind: (...a) => stmt(sql, a), all: async () => exec(sql, args), run: async () => exec(sql, args), first: async () => exec(sql, args).results[0] ?? null });
  return { raw, t, prepare: (sql) => stmt(sql), batch: async (l) => l.map((s) => exec(s.sql, s.args)) };
}

const E = await loadHandlers("./src/equity", ["recordEquity", "_resetEquityMemory"]);
const WITH_CRON = process.argv.includes("--with-cron"); // also time the jobs that share the invocation (idle minutes)
const T = WITH_CRON ? await loadHandlers("./src/trial/trial", ["runTrial"]) : null;
const S = WITH_CRON ? await loadHandlers("./src/trial/s3_runner", ["runS3Shadow"]) : null;
const O = WITH_CRON ? await loadHandlers("./src/outage", ["checkEngineOutages"]) : null;
const db = d1(), x = (q, ...a) => db.raw.prepare(q).run(...a);
const ts = "2026-12-01T00:00:00Z";
x(`INSERT INTO portfolio_entries (entry_key, group_key, created_at, kind, wallet, available_change_micro) VALUES ('d', 'd', ?, 'DEPOSIT', 'MAIN', 1000000000)`, ts);
x(`UPDATE portfolio_wallets SET available_micro = 1000000000, net_funding_micro = 1000000000 WHERE wallet = 'MAIN'`);
const bots = [["ALPHA-01", "SOLUSD", 50], ["ALPHA-03", "BTCUSD", 100000], ["ALPHA-04", "BTCUSD", 100000], ["ALPHA-02", "SOLUSD", 50]].slice(0, OPEN);
for (const [b, sym, px] of bots) {
  const w = b === "ALPHA-02" ? "SOLUSD" : b, c = Math.round(px * 0.001 * 1e6);
  x(`INSERT INTO bot_positions (trade_id, bot_id, symbol, side, status, qty, entry_price, entry_fee_micro, collateral_micro, risk_usd, fee_model, opened_at) VALUES (?, ?, ?, 'LONG', 'OPEN', 0.001, ?, 0, ?, 10, 'none', ?)`, `P-${b}`, b, sym, px, c, ts);
  x(`UPDATE portfolio_wallets SET available_micro = available_micro - ?, net_funding_micro = net_funding_micro - ? WHERE wallet = 'MAIN'`, c, c); // transfer, then reserve
  x(`UPDATE portfolio_wallets SET reserved_micro = reserved_micro + ?, net_funding_micro = net_funding_micro + ? WHERE wallet = ?`, c, c, w);
}
for (let i = 0; i < 2000; i++) x(`INSERT INTO portfolio_entries (entry_key, group_key, created_at, kind, wallet, available_change_micro) VALUES (?, ?, ?, 'RELEASE', 'MAIN', 0)`, `h${i}`, `h${i}`, ts);

if (WITH_CRON) x(`UPDATE trial_accounts SET status = 'ACTIVE', activated_at = ?`, ts);
const others = [];
const start = Date.parse("2026-12-07T09:30:00Z");
let fetchMs = 0;
const js = [], hk = [];
for (let i = 0; i < RUNS; i++) {
  const sched = start + i * MIN, now = sched + 2000;
  const fetcher = async (u) => { const s = performance.now(); const pair = new URL(u).searchParams.get("pair"); const p = pair === "SOLUSD" ? 50 + Math.sin(i / 7) : 100000 + 500 * Math.sin(i / 9);
    const r = Response.json({ error: [], result: { [pair === "XBTUSD" ? "XXBTZUSD" : pair]: [[String(p), "0.1", (now - 1000) / 1000, "b", "m", "", 1]], last: "1" } }); fetchMs += performance.now() - s; return r; };
  db.t.sql = 0; fetchMs = 0;
  const t0 = performance.now();
  const r = await E.recordEquity({ DB: db, EQUITY_RECORDING: "on" }, sched, { now, fetcher });
  const ms = performance.now() - t0 - db.t.sql - fetchMs;
  if (!r.recorded) throw new Error(`run ${i}: ${r.reason} ${r.detail ?? ""}`);
  (r.housekeeping ? hk : js).push(ms);
  if (WITH_CRON && i > 0) { // the same minute's other jobs, idle (no daily close), timed the same way
    const noOhlc = async () => ({ ok: false, error: "network disabled in the profile" });
    db.t.sql = 0; const s0 = performance.now();
    await T.runTrial({ DB: db }, now, noOhlc); await S.runS3Shadow({ DB: db }, now, () => noOhlc); await O.checkEngineOutages({ DB: db }, { now, send: async () => ({ ok: true }) });
    others.push(performance.now() - s0 - db.t.sql);
  }
}
const q = (a, p) => { const s = [...a].sort((x, y) => x - y); return +s[Math.min(s.length - 1, Math.floor(s.length * p))].toFixed(3); };
const out = { runs: RUNS, open_positions: OPEN, ...(WITH_CRON ? { other_jobs_idle: { n: others.length, p50_ms: q(others, 0.5), p95_ms: q(others, 0.95), max_ms: q(others, 1) } } : {}), normal: { n: js.length, p50_ms: q(js, 0.5), p95_ms: q(js, 0.95), max_ms: q(js, 1) }, housekeeping: { n: hk.length, p50_ms: q(hk, 0.5), p95_ms: q(hk, 0.95), max_ms: q(hk, 1) } };
if (process.argv.includes("--json")) console.log(JSON.stringify(out));
else console.log(`equity recorder JS time per run (excl. SQL and network), ${RUNS} runs, ${OPEN} open positions:\n  normal minute  p50 ${out.normal.p50_ms} ms  p95 ${out.normal.p95_ms} ms  max ${out.normal.max_ms} ms\n  housekeeping   p50 ${out.housekeeping.p50_ms} ms  p95 ${out.housekeeping.p95_ms} ms  max ${out.housekeeping.max_ms} ms` +
  (WITH_CRON ? `
  trial + S3 + outage (idle minute, same proxy)  p50 ${out.other_jobs_idle.p50_ms} ms  p95 ${out.other_jobs_idle.p95_ms} ms  max ${out.other_jobs_idle.max_ms} ms` : ""));
