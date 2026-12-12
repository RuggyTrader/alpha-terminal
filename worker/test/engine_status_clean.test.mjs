// The engine heartbeat is cleaned before storage: only known fields survive. The engine's own entry pause
// (ENGINE_PAUSED_BOTS) is kept so the dashboard can show a paused bot; nothing else from the engine leaks through.
import { createRequire } from "node:module";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const esbuild = createRequire(import.meta.url)(join(ROOT, "node_modules", "esbuild"));
const work = mkdtempSync(join(tmpdir(), "alpha-clean-")); after(() => rmSync(work, { recursive: true, force: true }));
let M;
before(async () => {
  const out = join(work, "es.mjs");
  await esbuild.build({ stdin: { contents: `export { clean, engineStatusForDashboard } from "./src/engine_status";`, resolveDir: ROOT, loader: "ts" }, bundle: true, format: "esm", platform: "neutral", outfile: out, logLevel: "silent" });
  M = await import(pathToFileURL(out).href);
});
describe("engine heartbeat cleaning", () => {
  const base = { engine: "alpha-engine", symbol: "SOLUSD", timeframe: "1m", bot_id: "ALPHA-01" };
  it("keeps the engine's entries_paused flag only when it is exactly true", () => {
    assert.equal(M.clean({ ...base, ledger_check: { status: "OK", issues: [], entries_paused: true } }).ledger_check.entries_paused, true);
    assert.equal(M.clean({ ...base, ledger_check: { status: "OK", issues: [] } }).ledger_check.entries_paused, undefined);
    assert.equal(M.clean({ ...base, ledger_check: { status: "OK", issues: [], entries_paused: "yes" } }).ledger_check.entries_paused, undefined);
  });
  it("still drops unknown fields and invalid statuses", () => {
    const c = M.clean({ ...base, ledger_check: { status: "OK", issues: [], secret: "x", blocking: true } });
    assert.deepEqual(Object.keys(c.ledger_check).sort(), ["at", "issues", "status"]);
    assert.equal(M.clean({ ...base, ledger_check: { status: "WEIRD" } }).ledger_check, null);
  });
});
describe("engine status for the dashboard (2026-12-12: the Engine page said OFFLINE while the engine ran)", () => {
  const ago = (s) => new Date(Date.now() - s * 1000).toISOString();
  const read = async (rows) => {
    const raw = new DatabaseSync(":memory:"); raw.exec("CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)");
    for (const [k, v] of Object.entries(rows)) raw.prepare("INSERT INTO app_meta VALUES (?, ?)").run(k, typeof v === "string" ? v : JSON.stringify(v));
    let reads = 0;
    const DB = { prepare: (sql) => ({ bind: (...a) => ({ all: async () => { reads++; return { results: raw.prepare(sql).all(...a) }; } }) }) };
    const out = await M.engineStatusForDashboard({ DB }); assert.equal(reads, 1, "one read, as before");
    return out;
  };
  const single = { bot_id: "ALPHA-02", symbol: "SOLUSD", timeframe: "5m", status_text: "old", received_at: ago(27 * 86400) };
  it("uses the bot's own current report once the single-engine record stops being written", async () => {
    const r = await read({ engine_status: single, "engine_status:ALPHA-02": { ...single, status_text: "Waiting for a swing", received_at: ago(20) }, "engine_status:ALPHA-01": { bot_id: "ALPHA-01", timeframe: "1m", received_at: ago(1) }, engine_statusX: "x" });
    assert.equal(r.state, "ONLINE"); assert.equal(r.status.bot_id, "ALPHA-02"); assert.equal(r.status.status_text, "Waiting for a swing");
  });
  it("still says STALE or OFFLINE when that bot really stopped; another bot's report never hides it", async () => {
    const other = { "engine_status:ALPHA-01": { bot_id: "ALPHA-01", timeframe: "1m", received_at: ago(1) } };
    assert.equal((await read({ engine_status: single, "engine_status:ALPHA-02": { ...single, received_at: ago(1500) }, ...other })).state, "STALE");
    assert.equal((await read({ engine_status: single, "engine_status:ALPHA-02": { ...single, received_at: ago(7200) }, ...other })).state, "OFFLINE");
  });
  it("keeps the single-engine record when it is newer, alone, or the bot's own record is unreadable; none = NOT_RUNNING", async () => {
    const fresh = { ...single, status_text: "single", received_at: ago(10) };
    for (const rows of [{ engine_status: fresh }, { engine_status: fresh, "engine_status:ALPHA-02": single }, { engine_status: fresh, "engine_status:ALPHA-02": "{not json" }]) {
      const r = await read(rows); assert.equal(r.state, "ONLINE"); assert.equal(r.status.status_text, "single");
    }
    for (const rows of [{}, { engine_status: "{not json" }]) assert.deepEqual(await read(rows), { state: "NOT_RUNNING", age_seconds: null, status: null });
  });
});
