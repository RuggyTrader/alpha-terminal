// Verified equity history (migration 0012; docs/redesign/PHASE3-EQUITY-ARCHITECTURE.md rev. 2).
//
//   recordEquity      one snapshot per minute from the existing cron; OFF unless EQUITY_RECORDING = "on".
//   handleEquityApi   GET /api/dashboard/equity (session-protected by the dashboard router), read-only.
//   equityLatest      the latest recorded point for the dashboard payload (one primary-key read).
//
// Guarantees:
//   * Read-only towards trading: it reads the ledger in ONE D1 batch (a consistent view, even while trades or
//     transfers commit) and writes only equity_snapshots, equity_prices, equity_rollups and its own app_meta rows.
//     It never updates positions, marks, wallets, orders, settings or activity.
//   * Never fabricates: an open position without a verified price makes equity NULL (UNKNOWN_PRICE); unrealized P&L
//     is never assumed to be zero; missing minutes are simply absent (gaps); nothing is backfilled.
//   * Trading first: conservative daily row budgets, per-run statement caps, bounded network timeouts, provider
//     backoff, automatic suspension when its own resource use cannot be measured, and complete failure isolation
//     (every error is caught here; the cron's other jobs never see it).

import { meterD1, type D1Meter } from "./d1meter";
import { composeDrawdown, dietzStep, Q, rangeChange, rollupBuckets, rollupMinutes, seqDrawdown, type DDBucket, type Flow, type MinutePoint, type Rollup } from "./equity_math";
import { getInstrument, krakenBase } from "./instruments";
import { valueWallets, type OpenLeg, type WalletBalances } from "./valuation";

export interface EquityEnv {
  DB: D1Database;
  EQUITY_RECORDING?: string;
  KRAKEN_API_BASE?: string;
  EQUITY_MAX_ROWS_WRITTEN_PER_DAY?: string;
  EQUITY_MAX_ROWS_READ_PER_DAY?: string;
}

const MIN = 60_000, HOUR = 3_600_000, DAY = 86_400_000;
export const EQUITY_LIMITS = Object.freeze({
  rowsWrittenPerDay: 15_000,   // 15 % of the Free plan's 100,000/day (production used ~5.5k on 2026-12-07)
  rowsReadPerDay: 150_000,     // 3 % of 5,000,000/day (production used ~1.12M)
  statementsPerRun: 12,        // includes the durable claim and release; Free plan: 50 per invocation
  rowsReadPerRun: 2_500,       // normal minute: tens; pruning scans up to ~300; the flow window is bounded at 500 ids
  rowsWrittenPerRun: 400,      // a normal minute writes ~5–15; hourly pruning deletes up to 240 expired minute rows
  priceRequestsPerRun: 5,      // one per open Kraken-valued symbol
  priceTimeoutMs: 3_000,
  staleAfterS: 120,
  minuteRetentionDays: 35,
  hourlyRetentionDays: 3 * 365,
  flowWindow: 500,           // journal ids scanned for cash flows per run, at most
});
const KINDS_EXTERNAL = ["DEPOSIT", "WITHDRAW"];
const KINDS_WALLET = ["DEPOSIT", "WITHDRAW", "TRANSFER_IN", "TRANSFER_OUT"];
export const PORTFOLIO = "PORTFOLIO";
const iso = (ms: number) => new Date(ms).toISOString();
const utcDay = (ms: number) => iso(ms).slice(0, 10);
const missingTable = (e: unknown) => /no such table: (equity_|app_meta|portfolio_)/i.test(String(e instanceof Error ? e.message : e));

/**
 * Valuation policy: which price may value an open position. Spot crypto held in the PAPER ledger is valued at the last
 * Kraken SPOT trade of the same pair the ledger's own fills and marks use (instruments.ts). Instruments without an
 * established valuation source (MES, MNQ, GOLD: no licensed or verified source) are NOT valued: equity is unknown.
 * No spot price is ever substituted for a futures or other instrument-specific mark.
 */
export function valuationPolicy(symbol: string): { kind: "kraken_spot_last_trade"; pair: string; key: string } | { kind: "none"; reason: string } {
  const i = getInstrument(symbol);
  if (!i) return { kind: "none", reason: `unknown instrument ${symbol}` };
  if (i.assetClass === "crypto" && i.price.source === "kraken") return { kind: "kraken_spot_last_trade", pair: i.price.pair, key: i.price.key };
  return { kind: "none", reason: i.price.source === "none" ? i.price.reason : `no valuation policy for ${symbol}` };
}

export interface PriceObs { symbol: string; price: number | null; source: string; marketAtMs: number | null; retrievedAtMs: number | null; error: string | null }

/** Last Kraken spot trade per symbol: public Trades endpoint (count=1), one bounded GET per symbol, in parallel. */
export async function krakenLastTrades(symbols: string[], env: EquityEnv, fetcher: typeof fetch = fetch, clock: () => number = Date.now): Promise<PriceObs[]> {
  return Promise.all(symbols.map(async (symbol): Promise<PriceObs> => {
    const p = valuationPolicy(symbol);
    if (p.kind !== "kraken_spot_last_trade") return { symbol, price: null, source: "NO_POLICY", marketAtMs: null, retrievedAtMs: null, error: p.reason.slice(0, 200) };
    try {
      const r = await fetcher(`${krakenBase(env.KRAKEN_API_BASE)}/0/public/Trades?pair=${encodeURIComponent(p.pair)}&count=1`, {
        method: "GET", headers: { Accept: "application/json" }, signal: AbortSignal.timeout(EQUITY_LIMITS.priceTimeoutMs),
      });
      const got = clock();
      if (!r.ok) return { symbol, price: null, source: "kraken:trades", marketAtMs: null, retrievedAtMs: got, error: `HTTP ${r.status}` };
      const body = await r.json() as { error?: unknown[]; result?: Record<string, unknown> };
      const rows = (body.result?.[p.key] ?? Object.entries(body.result ?? {}).find(([k, v]) => k !== "last" && Array.isArray(v))?.[1]) as unknown[][] | undefined;
      const last = Array.isArray(rows) ? rows[rows.length - 1] : undefined;
      const price = Number(last?.[0]), tradeSec = Number(last?.[2]);
      if ((body.error?.length ?? 0) > 0 || !(price > 0) || !(tradeSec > 0)) return { symbol, price: null, source: "kraken:trades", marketAtMs: null, retrievedAtMs: got, error: "Kraken returned no trade" };
      return { symbol, price, source: "kraken:trades", marketAtMs: Math.round(tradeSec * 1000), retrievedAtMs: got, error: null };
    } catch (e) {
      return { symbol, price: null, source: "kraken:trades", marketAtMs: null, retrievedAtMs: null, error: (e instanceof Error ? e.name === "TimeoutError" ? "timeout" : e.message : String(e)).slice(0, 200) };
    }
  }));
}

// ------------------------------------------------------------------------------------------------ recording

interface LastRow {
  scope: string; bucket_min: number; epoch: number; status: string; equity_micro: number | null; nav: number | null;
  available_micro: number; reserved_micro: number; shortfall_micro: number; realized_micro: number; fees_micro: number; ext_cum_micro: number;
  base_bucket_min: number | null; base_equity_micro: number | null; base_nav: number | null; base_journal_id: number | null; peak_nav: number | null;
  journal_max_id: number; open_positions: number;
}
interface Usage { day: string; runs: number; read: number; written: number; price_requests: number; suspended: string | null }
interface Provider { failures: number; until: number; last_error: string | null }
type Deps = { now?: number; fetcher?: typeof fetch; version?: string };

export type RecordResult =
  | { recorded: false; reason: "disabled" | "not_installed" | "duplicate" | "busy" | "suspended" | "budget" | "backoff" | "error"; detail?: string; meter?: D1Meter }
  | { recorded: true; bucket: number; scopes: number; status: string; prices: number; meter: D1Meter; housekeeping: string | null };

let memoryBackoffUntil = 0, memoryFailures = 0; // D1 failures: cannot be persisted, so the isolate remembers them

/** The scheduled entry point. Never throws. */
export async function recordEquity(env: EquityEnv, scheduledTime: number, deps: Deps = {}): Promise<RecordResult> {
  if (env.EQUITY_RECORDING !== "on") return { recorded: false, reason: "disabled" };
  const now = deps.now ?? Date.now();
  if (now < memoryBackoffUntil) return { recorded: false, reason: "backoff", detail: "database errors" };
  const { db, meter } = meterD1(env.DB);
  try {
    const r = await recordOnce(env, db, meter, scheduledTime, now, deps);
    memoryFailures = 0;
    return r;
  } catch (e) {
    if (missingTable(e)) return { recorded: false, reason: "not_installed" };
    memoryFailures += 1;
    memoryBackoffUntil = now + Math.min(30, 2 ** Math.min(memoryFailures, 5)) * MIN;
    return { recorded: false, reason: "error", detail: String(e instanceof Error ? e.message : e).slice(0, 200), meter };
  }
}
/** Tests only: forget the in-isolate backoff. */
export const _resetEquityMemory = () => { memoryBackoffUntil = 0; memoryFailures = 0; };

function budgets(env: EquityEnv) {
  const n = (v: string | undefined, d: number) => (v !== undefined && Number(v) > 0 ? Math.min(Number(v), d) : d); // may only be lowered
  return { written: n(env.EQUITY_MAX_ROWS_WRITTEN_PER_DAY, EQUITY_LIMITS.rowsWrittenPerDay), read: n(env.EQUITY_MAX_ROWS_READ_PER_DAY, EQUITY_LIMITS.rowsReadPerDay) };
}

// One shared claim, not isolate memory. An unfinished claim fails closed for its UTC day: a crash
// might have consumed provider/D1 budget that was never settled. Recover on a later day only after
// the preceding Worker cannot still be running (Cloudflare Cron wall duration: at most 15 minutes).
const CLAIM_KEY = "equity:recorder_claim";
const CLAIM_LEASE = 16 * MIN;

async function recordOnce(env: EquityEnv, db: D1Database, meter: D1Meter, scheduledTime: number, now: number, deps: Deps): Promise<RecordResult> {
  const bucket = Math.floor(scheduledTime / MIN), day = utcDay(bucket * MIN);
  const usageKey = `equity:usage:${day}`, providerKey = "equity:provider";
  const lastCols = ["scope", "bucket_min", "epoch", "status", "equity_micro", "nav", "available_micro", "reserved_micro", "shortfall_micro", "realized_micro",
    "fees_micro", "ext_cum_micro", "base_bucket_min", "base_equity_micro", "base_nav", "base_journal_id", "peak_nav", "journal_max_id", "open_positions"];
  const obj = (alias: string, cols: string[]) => `json_object(${cols.map((c) => `'${c}', ${alias}.${c}`).join(", ")})`;
  // ONE statement = one consistent snapshot of the ledger (SQLite reads a single statement from one database state), so
  // a trade or transfer committing meanwhile is either entirely included or entirely excluded. Also only one of the
  // Free plan's 50 queries per invocation, which the trial, S3 and outage jobs share. The latest row of each scope is a
  // primary-key seek (ORDER BY bucket_min DESC LIMIT 1), materialized once: reads do not grow with the history.
  const one = await db.prepare(`WITH k AS (SELECT '${PORTFOLIO}' AS scope UNION ALL SELECT wallet FROM portfolio_wallets),
      l AS MATERIALIZED (SELECT (SELECT ${obj("s", lastCols)} FROM equity_snapshots s WHERE s.scope = k.scope ORDER BY s.bucket_min DESC LIMIT 1) AS j FROM k),
      m AS MATERIALIZED (SELECT COALESCE(MAX(id), 0) AS mx FROM portfolio_entries),
      lo AS (SELECT MAX(COALESCE((SELECT MIN(COALESCE(json_extract(j, '$.base_journal_id'), json_extract(j, '$.journal_max_id'))) FROM l WHERE j IS NOT NULL), m.mx),
        m.mx - ${EQUITY_LIMITS.flowWindow}) AS lo FROM m)
    SELECT
      (SELECT json_group_array(json_object('key', key, 'value', value)) FROM app_meta WHERE key IN (?, ?)) AS meta,
      (SELECT json_group_array(${obj("w", ["wallet", "available_micro", "reserved_micro", "realized_pnl_micro", "net_funding_micro", "fees_micro", "shortfall_micro"])}) FROM portfolio_wallets w) AS wallets,
      (SELECT json_group_array(${obj("p", ["wallet", "symbol", "qty", "avg_entry_price", "multiplier"])}) FROM paper_positions p WHERE p.status = 'OPEN' AND p.wallet IS NOT NULL) AS paper,
      (SELECT json_group_array(json_object('wallet', b.wallet, 'symbol', p.symbol, 'qty', p.qty, 'avg_entry_price', p.entry_price,
        'multiplier', CASE WHEN p.side = 'SHORT' THEN -1 ELSE 1 END)) FROM bot_positions p JOIN bots b ON b.bot_id = p.bot_id WHERE p.status = 'OPEN') AS bot,
      (SELECT mx FROM m) AS journal_max,
      (SELECT json_group_array(json(j)) FROM l WHERE j IS NOT NULL) AS last,
      -- Cash flows after the oldest base still in use, never more than the last flowWindow journal ids (bounded read).
      -- A scope whose base is older than that window is marked FLOWS_INCOMPLETE instead of guessing.
      (SELECT json_group_array(json_object('id', e.id, 'created_at', e.created_at, 'kind', e.kind, 'wallet', e.wallet, 'amt', e.available_change_micro))
        FROM (SELECT e.* FROM portfolio_entries e WHERE e.id > (SELECT lo FROM lo) AND e.id <= (SELECT mx FROM m)
          AND e.kind IN ('DEPOSIT', 'WITHDRAW', 'TRANSFER_IN', 'TRANSFER_OUT') ORDER BY e.id) e) AS flows`)
    .bind(usageKey, providerKey).all<Record<string, string | number>>();
  const row = one.results?.[0] ?? {};
  const arr = <T>(k: string): T[] => JSON.parse(String(row[k] ?? "[]")) as T[];
  const metaR = { results: arr<{ key: string; value: string }>("meta") };
  const walletsR = { results: arr<WalletBalances>("wallets") };
  const paperR = { results: arr<OpenLeg>("paper") };
  const botR = { results: arr<OpenLeg>("bot") };
  const journalR = { results: [{ max_id: Number(row.journal_max ?? 0) }] };
  const lastR = { results: arr<LastRow>("last") };
  const flowsR = { results: arr<{ id: number; created_at: string; kind: string; wallet: string; amt: number }>("flows") };
  const meta = new Map((metaR.results as { key: string; value: string }[]).map((r) => [r.key, r.value]));
  const last = new Map((lastR.results as unknown as LastRow[]).map((r) => [r.scope, r]));

  // Duplicate invocation of the same minute: nothing fetched, nothing written.
  if ((last.get(PORTFOLIO)?.bucket_min ?? -1) >= bucket) return { recorded: false, reason: "duplicate", meter };

  // Own resource accounting: today's usage, measured from D1's own result metadata.
  let usage: Usage = { day, runs: 0, read: 0, written: 0, price_requests: 0, suspended: null };
  if (meta.has(usageKey)) {
    try { usage = { ...usage, ...JSON.parse(meta.get(usageKey) as string) }; } catch { return { recorded: false, reason: "suspended", detail: "usage record unreadable", meter }; }
  }
  if (usage.suspended) return { recorded: false, reason: "suspended", detail: usage.suspended, meter };
  const b = budgets(env);
  const ledgerRowsRead = meter.rows_read;
  // The usage value is a compare-and-swap token. A preceding run may have settled after the initial
  // ledger read; if so, skip rather than use stale budgets or overwrite that run's usage.
  const claim = JSON.stringify({ bucket, day, until: now + CLAIM_LEASE });
  const claimed = await db.prepare(`INSERT INTO app_meta (key, value)
      SELECT ?1, ?2 WHERE (SELECT value FROM app_meta WHERE key = ?3) IS ?4
      ON CONFLICT(key) DO UPDATE SET value = excluded.value
      WHERE json_extract(app_meta.value, '$.bucket') < ?5
        AND (json_extract(app_meta.value, '$.until') = 0
          OR (json_extract(app_meta.value, '$.day') < ?6 AND json_extract(app_meta.value, '$.until') <= ?7))
      RETURNING key`)
    .bind(CLAIM_KEY, claim, usageKey, meta.get(usageKey) ?? null, bucket, day, now).all<{ key: string }>();
  if (claimed.results?.length !== 1) return { recorded: false, reason: "busy", detail: "recorder claim busy, minute already attempted, or usage changed", meter };
  const release = db.prepare(`UPDATE app_meta SET value = ? WHERE key = ? AND value = ?`)
    .bind(JSON.stringify({ bucket, day, until: 0 }), CLAIM_KEY, claim);

  // Headroom must be measurable: D1 reports rows read for every statement; zero rows read after reading rows means
  // the metadata is missing, so usage cannot be established and recording suspends itself for the day.
  if (ledgerRowsRead === 0 && (walletsR.results?.length ?? 0) > 0) return suspend(db, usageKey, usage, "D1 usage metadata unavailable", meter, release);
  if (usage.read + EQUITY_LIMITS.rowsReadPerRun > b.read || usage.written + EQUITY_LIMITS.rowsWrittenPerRun > b.written) {
    return suspend(db, usageKey, usage, `daily budget reached (read ${usage.read}/${b.read}, written ${usage.written}/${b.written})`, meter, release, "budget");
  }

  const wallets = walletsR.results as unknown as WalletBalances[];
  const legs = [...paperR.results, ...botR.results] as (OpenLeg & { symbol: string })[];
  const journalMax = Number((journalR.results?.[0] as { max_id?: number } | undefined)?.max_id ?? 0);
  const flows = flowsR.results as { id: number; created_at: string; kind: string; wallet: string; amt: number }[];
  // Flows after `cutoff` were all read; a base at or after it has its complete flow list.
  const minBase = [...last.values()].reduce((m, r) => Math.min(m, Number(r.base_journal_id ?? r.journal_max_id)), Infinity);
  const cutoff = Math.max(Number.isFinite(minBase) ? minBase : journalMax, journalMax - EQUITY_LIMITS.flowWindow);
  const complete = (fromId: number | null | undefined) => fromId === null || fromId === undefined || fromId >= cutoff;

  // ---- valuation prices (read-only, bounded, with provider backoff) ----
  let provider: Provider = { failures: 0, until: 0, last_error: null };
  try { if (meta.has(providerKey)) provider = { ...provider, ...JSON.parse(meta.get(providerKey) as string) }; } catch { /* treated as no backoff */ }
  const symbols = [...new Set(legs.map((l) => l.symbol))].slice(0, EQUITY_LIMITS.priceRequestsPerRun + 50);
  let prices: PriceObs[] = [];
  let providerChanged = false;
  if (symbols.length) {
    const fetchable = symbols.filter((s) => valuationPolicy(s).kind === "kraken_spot_last_trade");
    const noPolicy = symbols.filter((s) => !fetchable.includes(s)).map((s) => ({ symbol: s, price: null, source: "NO_POLICY", marketAtMs: null, retrievedAtMs: null, error: (valuationPolicy(s) as { reason: string }).reason.slice(0, 200) }));
    if (fetchable.length > EQUITY_LIMITS.priceRequestsPerRun) {
      prices = [...noPolicy, ...fetchable.map((s) => ({ symbol: s, price: null, source: "NOT_REQUESTED", marketAtMs: null, retrievedAtMs: null, error: "more open symbols than the per-run request cap" }))];
    } else if (now < provider.until) {
      prices = [...noPolicy, ...fetchable.map((s) => ({ symbol: s, price: null, source: "PROVIDER_BACKOFF", marketAtMs: null, retrievedAtMs: null, error: `provider backoff until ${iso(provider.until)}` }))];
    } else {
      const got = fetchable.length ? await krakenLastTrades(fetchable, env, deps.fetcher ?? fetch, deps.now !== undefined ? () => now : Date.now) : [];
      usage.price_requests += fetchable.length;
      prices = [...noPolicy, ...got];
      const failed = got.some((p) => p.price === null);
      if (failed) { provider = { failures: provider.failures + 1, until: now + Math.min(30, 2 ** Math.min(provider.failures + 1, 5)) * MIN, last_error: got.find((p) => p.error)?.error ?? null }; providerChanged = true; }
      else if (provider.failures) { provider = { failures: 0, until: 0, last_error: null }; providerChanged = true; }
    }
  }
  const priceOf = new Map(prices.map((p) => [p.symbol, p]));
  const marks = new Map<string, number | null>(symbols.map((s) => [s, priceOf.get(s)?.price ?? null]));
  const val = valueWallets(wallets, legs, (l) => marks.get(l.symbol ?? "") ?? null);
  const retrievedAll = prices.map((p) => p.retrievedAtMs).filter((x): x is number => x !== null);
  const marketAll = prices.map((p) => p.marketAtMs).filter((x): x is number => x !== null);
  const oldestMarket = marketAll.length ? Math.min(...marketAll) : null;
  const retrievedAt = retrievedAll.length ? Math.max(...retrievedAll) : null;
  const priceAge = oldestMarket !== null && retrievedAt !== null ? Math.max(0, Math.round((retrievedAt - oldestMarket) / 1000)) : null;
  const stale = priceAge !== null && priceAge > EQUITY_LIMITS.staleAfterS;
  const priceSource = !symbols.length ? "NONE_NEEDED" : new Set(prices.map((p) => p.source)).size === 1 ? prices[0].source : "MIXED";

  // ---- one row per scope ----
  const scopes: { scope: string; v: typeof val.totals; ext: number; flowsFor: (f: { kind: string; wallet: string }) => boolean; symbols: string[] }[] = [
    { scope: PORTFOLIO, v: val.totals, ext: val.totals.net_funding, flowsFor: (f) => KINDS_EXTERNAL.includes(f.kind), symbols },
    ...val.wallets.map((w) => ({ scope: w.wallet, v: w, ext: w.net_funding, flowsFor: (f: { kind: string; wallet: string }) => f.wallet === w.wallet && KINDS_WALLET.includes(f.kind), symbols: [...new Set(legs.filter((l) => l.wallet === w.wallet).map((l) => l.symbol))] })),
  ];
  const rows: Record<string, unknown>[] = [];
  const observedAt = iso(now);
  for (const s of scopes) {
    const prev = last.get(s.scope);
    const ownStale = s.symbols.some((sym) => { const p = priceOf.get(sym); return p?.marketAtMs != null && p.retrievedAtMs != null && (p.retrievedAtMs - p.marketAtMs) / 1000 > EQUITY_LIMITS.staleAfterS; });
    const status = s.v.equity === null ? "UNKNOWN_PRICE" : ownStale ? "STALE" : "OK";
    const sinceRow = flows.filter((f) => s.flowsFor(f) && f.id > (prev?.journal_max_id ?? journalMax));
    const changed = !prev || s.v.open_positions > 0 || prev.open_positions > 0 || sinceRow.length > 0
      || prev.available_micro !== s.v.available || prev.reserved_micro !== s.v.reserved || prev.realized_micro !== s.v.realized
      || prev.fees_micro !== s.v.fees || prev.shortfall_micro !== s.v.shortfall || prev.ext_cum_micro !== s.ext || prev.status !== status;
    if (s.scope !== PORTFOLIO && !changed && bucket - prev!.bucket_min < 60) continue; // change-driven wallets, hourly heartbeat

    // Epoch: the journal never shrinks unless the ledger was reset or restored.
    let epoch = prev?.epoch ?? 1, flags = 0;
    if (prev && journalMax < prev.journal_max_id) { epoch += 1; flags |= Q.EPOCH_START; }
    const fresh = !prev || (flags & Q.EPOCH_START) !== 0;
    let nav: number | null = null, ret: number | null = null, peak = fresh ? null : prev!.peak_nav;
    let base = fresh ? null : { t: (prev!.base_bucket_min ?? 0) * MIN, equity: prev!.base_equity_micro, nav: prev!.base_nav, journal: prev!.base_journal_id, bucket: prev!.base_bucket_min };
    // D5: a STALE value is recorded and shown, but excluded from returns: it carries no unit value and does not move
    // the base; the next fresh value's return spans it (SPANS_GAP).
    const verified = status === "OK" && s.v.equity !== null;
    if (status === "STALE") flags |= Q.STALE_PRICE;
    if (verified) {
      const e1 = s.v.equity as number;
      if (!base || base.nav === null || base.equity === null) {
        if (e1 > 0) { nav = 1; flags |= Q.EPOCH_START; } // inception of the unit series at the first verified point
        else flags |= Q.NO_CAPITAL;
      } else {
        // A gap: the base is older than the previous minute AND either the recorder did not run then, or this scope's
        // rows after the base were not verified (unknown prices). An unchanged wallet that simply wrote no row is no gap.
        const inGap = (bucket - (base.bucket ?? bucket)) > 1 && (last.get(PORTFOLIO)?.bucket_min !== bucket - 1 || prev!.bucket_min !== base.bucket);
        const fl: Flow[] = flows.filter((f) => s.flowsFor(f) && f.id > (base!.journal ?? journalMax)).map((f) => ({ t: Date.parse(f.created_at), amount: Number(f.amt) }));
        if (!complete(base.journal)) { nav = base.nav; flags |= Q.FLOWS_INCOMPLETE; }
        else {
          const st = dietzStep(base.t, base.equity, base.nav, bucket * MIN, e1, fl);
          nav = st.nav; ret = st.r; flags |= st.flags;
          if (inGap) flags |= Q.SPANS_GAP;
          if (st.flags & Q.SEGMENT_START) peak = null;
        }
      }
      if (nav !== null) peak = Math.max(peak ?? 0, nav);
      base = { t: bucket * MIN, equity: e1, nav, journal: journalMax, bucket };
    }
    if (prev && !complete(prev.journal_max_id)) flags |= Q.FLOWS_INCOMPLETE; // flow_in/out below cannot be complete
    const inF = sinceRow.filter((f) => Number(f.amt) > 0).reduce((a, f) => a + Number(f.amt), 0);
    const outF = sinceRow.filter((f) => Number(f.amt) < 0).reduce((a, f) => a - Number(f.amt), 0);
    rows.push({
      scope: s.scope, bucket_min: bucket, observed_at: observedAt, epoch, status,
      equity_micro: s.v.equity, unrealized_micro: s.v.unrealized,
      available_micro: s.v.available, reserved_micro: s.v.reserved, shortfall_micro: s.v.shortfall, realized_micro: s.v.realized, fees_micro: s.v.fees,
      ext_cum_micro: s.ext, flow_in_micro: inF, flow_out_micro: outF, flow_count: sinceRow.length,
      nav, units: nav && s.v.equity !== null && nav > 0 ? s.v.equity / nav : null, ret, ret_flags: flags,
      base_bucket_min: base?.bucket ?? null, base_equity_micro: base?.equity ?? null, base_nav: base?.nav ?? null, base_journal_id: base?.journal ?? null, peak_nav: peak,
      open_positions: s.v.open_positions, price_source: s.symbols.length ? priceSource : "NONE_NEEDED",
      price_retrieved_at: s.symbols.length && retrievedAt !== null ? iso(retrievedAt) : null,
      oldest_market_at: s.symbols.length && oldestMarket !== null ? iso(oldestMarket) : null,
      price_age_s: s.symbols.length ? priceAge : null, journal_max_id: journalMax, worker_version: deps.version ?? null,
    });
  }

  const cols = Object.keys(rows[0]);
  const writes: D1PreparedStatement[] = [
    db.prepare(`INSERT INTO equity_snapshots (${cols.join(", ")}) SELECT ${cols.map((c) => `json_extract(value, '$.${c}')`).join(", ")} FROM json_each(?) WHERE true
      ON CONFLICT(scope, bucket_min) DO NOTHING`).bind(JSON.stringify(rows)),
  ];
  if (prices.length) {
    writes.push(db.prepare(`INSERT INTO equity_prices (bucket_min, symbol, price, source, market_at, retrieved_at, error)
      SELECT ?, json_extract(value, '$.symbol'), json_extract(value, '$.price'), json_extract(value, '$.source'), json_extract(value, '$.market_at'),
        json_extract(value, '$.retrieved_at'), json_extract(value, '$.error') FROM json_each(?) WHERE true ON CONFLICT(bucket_min, symbol) DO NOTHING`)
      .bind(bucket, JSON.stringify(prices.map((p) => ({ symbol: p.symbol, price: p.price, source: p.source, market_at: p.marketAtMs === null ? null : iso(p.marketAtMs), retrieved_at: p.retrievedAtMs === null ? null : iso(p.retrievedAtMs), error: p.error })))));
  }
  // Housekeeping (rollups, pruning) in its own bounded slot; its usage is measured with the rest.
  let housekeeping: string | null = null;
  try {
    const hk = await housekeep(db, bucket, val.wallets.map((w) => w.wallet), now);
    if (hk) { housekeeping = hk.label; writes.push(...hk.writes); }
  } catch (e) { housekeeping = `error: ${String(e instanceof Error ? e.message : e).slice(0, 120)}`; }

  // equity:started_at is written once (first recorded minute) and never moved; the provider row only when it changed.
  const metaRows = [{ key: "equity:started_at", value: iso(bucket * MIN) }];
  if (providerChanged) metaRows.push({ key: providerKey, value: JSON.stringify(provider) });
  writes.push(db.prepare(`INSERT INTO app_meta (key, value) SELECT json_extract(value, '$.key'), json_extract(value, '$.value') FROM json_each(?) WHERE true
    ON CONFLICT(key) DO UPDATE SET value = excluded.value WHERE app_meta.key <> 'equity:started_at'`).bind(JSON.stringify(metaRows)));
  await db.batch(writes);

  // Count measured work plus a conservative allowance for the final two metadata writes. Commit
  // usage and release in the same D1 transaction so no other run can proceed with stale counters.
  const statements = meter.statements + 2, written = meter.rows_written + 4, read = meter.rows_read + 2;
  usage.runs += 1; usage.read += read; usage.written += written;
  if (statements > EQUITY_LIMITS.statementsPerRun || read > EQUITY_LIMITS.rowsReadPerRun || written > EQUITY_LIMITS.rowsWrittenPerRun) {
    usage.suspended = `per-run limit exceeded (statements ${statements}, read ${meter.rows_read}, written ${written})`;
  }
  await db.batch([db.prepare(`INSERT INTO app_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value`).bind(usageKey, JSON.stringify(usage)), release]);
  return { recorded: true, bucket, scopes: rows.length, status: String(rows[0].status), prices: prices.length, meter, housekeeping };
}

async function suspend(db: D1Database, key: string, usage: Usage, why: string, meter: D1Meter, release: D1PreparedStatement, reason: "suspended" | "budget" = "suspended"): Promise<RecordResult> {
  await db.batch([db.prepare(`INSERT INTO app_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value`)
    .bind(key, JSON.stringify({ ...usage, suspended: why })), release]);
  return { recorded: false, reason, detail: why, meter };
}

// ------------------------------------------------------------------------------------------------ housekeeping

const minuteCols = `bucket_min, status, equity_micro, nav, epoch, ext_cum_micro, flow_in_micro, flow_out_micro, ret_flags`;
type MinRow = { bucket_min: number; status: string; equity_micro: number | null; nav: number | null; epoch: number; ext_cum_micro: number; flow_in_micro: number; flow_out_micro: number; ret_flags: number };

/** Minutes of [from, to) for one scope, forward-filled while the recorder ran (a PORTFOLIO row exists that minute). */
export function expandMinutes(fromMin: number, toMin: number, rows: MinRow[], prior: MinRow | null, recorderRan: Set<number>): { points: MinutePoint[]; extClose: number | null } {
  const by = new Map(rows.map((r) => [r.bucket_min, r]));
  const points: MinutePoint[] = [];
  let cur = prior, ext: number | null = prior?.ext_cum_micro ?? null;
  for (let m = fromMin; m < toMin; m++) {
    const own = by.get(m);
    if (own) { cur = own; ext = own.ext_cum_micro; }
    const observed = recorderRan.has(m) && cur !== null;
    points.push({ t: m * MIN, observed, status: observed ? cur!.status : null, equity: observed ? cur!.equity_micro : null, nav: observed ? cur!.nav : null,
      epoch: cur?.epoch ?? 1, flowIn: own ? Number(own.flow_in_micro) : 0, flowOut: own ? Number(own.flow_out_micro) : 0,
      segmentStart: !!own && (Number(own.ret_flags) & (Q.SEGMENT_START | Q.EPOCH_START)) !== 0, restart: !!own && (Number(own.ret_flags) & Q.SEGMENT_START) !== 0 });
  }
  return { points, extClose: ext };
}

const ROLLUP_COLS = ["eq_open", "eq_open_t", "eq_close", "eq_close_t", "eq_high", "eq_high_t", "eq_low", "eq_low_t", "nav_open", "nav_close", "nav_high", "nav_high_t", "nav_low", "nav_low_t", "max_dd_intra"] as const;
function upsertRollup(db: D1Database, scope: string, period: "H" | "D", bucket: number, r: Rollup, ext: number | null, now: number) {
  return db.prepare(`INSERT INTO equity_rollups (scope, period, bucket, epoch, ${ROLLUP_COLS.join(", ")}, ext_close_micro, flow_net_micro, flow_in_micro, flow_out_micro, flow_count,
      min_expected, min_ok, min_stale, min_unknown, min_missing, quality_flags, computed_at)
    VALUES (?, ?, ?, ?, ${ROLLUP_COLS.map(() => "?").join(", ")}, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(scope, period, bucket) DO UPDATE SET epoch = excluded.epoch, ${ROLLUP_COLS.map((c) => `${c} = excluded.${c}`).join(", ")}, ext_close_micro = excluded.ext_close_micro,
      flow_net_micro = excluded.flow_net_micro, flow_in_micro = excluded.flow_in_micro, flow_out_micro = excluded.flow_out_micro, flow_count = excluded.flow_count,
      min_expected = excluded.min_expected, min_ok = excluded.min_ok, min_stale = excluded.min_stale, min_unknown = excluded.min_unknown, min_missing = excluded.min_missing,
      quality_flags = excluded.quality_flags, computed_at = excluded.computed_at`)
    .bind(scope, period, bucket, r.epoch, ...ROLLUP_COLS.map((c) => r[c]), ext, r.flow_net, r.flow_in, r.flow_out, r.flow_count,
      r.min_expected, r.min_ok, r.min_stale, r.min_unknown, r.min_missing, r.quality, iso(now));
}

/**
 * One bounded task per minute, merged into the recorder's own write batch: at minute 2 prune old prices; at minutes 3..
 * of each hour roll up the previous hour for one scope each and prune that scope's expired minute and hourly rows; at
 * 00:30.. UTC roll up the previous UTC day for one scope each from its hourly rows. At most one read statement and three
 * writes; every prune is bounded (LIMIT) and catches up gradually after a long pause.
 */
export async function housekeep(db: D1Database, bucket: number, wallets: string[], now: number): Promise<{ label: string; writes: D1PreparedStatement[] } | null> {
  const scopes = [PORTFOLIO, ...[...wallets].sort()];
  const mOfH = bucket % 60, hOfD = Math.floor(bucket / 60) % 24;
  const minuteCut = bucket - EQUITY_LIMITS.minuteRetentionDays * 1440;
  if (mOfH === 2) {
    return { label: "pruned prices", writes: [db.prepare(`DELETE FROM equity_prices WHERE (bucket_min, symbol) IN
      (SELECT bucket_min, symbol FROM equity_prices WHERE bucket_min < ? ORDER BY bucket_min LIMIT 400)`).bind(minuteCut)] };
  }
  if (mOfH >= 3 && mOfH < 3 + scopes.length) {
    const scope = scopes[mOfH - 3];
    const hour = Math.floor(bucket / 60) - 1, from = hour * 60, to = from + 60;
    const cols = minuteCols.split(", ");
    const o = (a: string) => `json_object(${cols.map((c) => `'${c}', ${a}.${c}`).join(", ")})`;
    const r = await db.prepare(`SELECT
        (SELECT json_group_array(${o("s")}) FROM (SELECT * FROM equity_snapshots WHERE scope = ?1 AND bucket_min >= ?2 AND bucket_min < ?3 ORDER BY bucket_min) s) AS rows,
        (SELECT ${o("s")} FROM equity_snapshots s WHERE s.scope = ?1 AND s.bucket_min < ?2 ORDER BY s.bucket_min DESC LIMIT 1) AS prior,
        (SELECT json_group_array(bucket_min) FROM equity_snapshots WHERE scope = '${PORTFOLIO}' AND bucket_min >= ?2 AND bucket_min < ?3) AS ran`)
      .bind(scope, from, to).all<{ rows: string; prior: string | null; ran: string }>();
    const x = r.results?.[0];
    const rows = JSON.parse(x?.rows ?? "[]") as MinRow[], prior = x?.prior ? (JSON.parse(x.prior) as MinRow) : null;
    const ran = new Set(JSON.parse(x?.ran ?? "[]") as number[]);
    const { points, extClose } = expandMinutes(from, to, rows, prior, ran);
    const hourCut = Math.floor((now - EQUITY_LIMITS.hourlyRetentionDays * DAY) / HOUR);
    return { label: `hourly ${scope} ${iso(from * MIN)}`, writes: [
      upsertRollup(db, scope, "H", hour, rollupMinutes(points, 60), extClose, now),
      db.prepare(`DELETE FROM equity_snapshots WHERE scope = ?1 AND bucket_min IN
        (SELECT bucket_min FROM equity_snapshots WHERE scope = ?1 AND bucket_min < ?2 ORDER BY bucket_min LIMIT 240)`).bind(scope, minuteCut),
      db.prepare(`DELETE FROM equity_rollups WHERE scope = ?1 AND period = 'H' AND bucket IN
        (SELECT bucket FROM equity_rollups WHERE scope = ?1 AND period = 'H' AND bucket < ?2 ORDER BY bucket LIMIT 48)`).bind(scope, hourCut),
    ] };
  }
  if (hOfD === 0 && mOfH >= 30 && mOfH < 30 + scopes.length) {
    const scope = scopes[mOfH - 30];
    const dayB = Math.floor(bucket / 1440) - 1;
    const hrs = (await db.prepare(`SELECT * FROM equity_rollups WHERE scope = ? AND period = 'H' AND bucket >= ? AND bucket < ? ORDER BY bucket`).bind(scope, dayB * 24, dayB * 24 + 24).all()).results as Record<string, number>[];
    const children: Rollup[] = hrs.map(rollupFromRow);
    const ext = hrs.length ? (hrs[hrs.length - 1].ext_close_micro ?? null) : null;
    return { label: `daily ${scope} ${iso(dayB * DAY).slice(0, 10)}`, writes: [upsertRollup(db, scope, "D", dayB, rollupBuckets(children, 1440), ext, now)] };
  }
  return null;
}

function rollupFromRow(h: Record<string, number>): Rollup {
  return {
    eq_open: h.eq_open, eq_open_t: h.eq_open_t, eq_close: h.eq_close, eq_close_t: h.eq_close_t, eq_high: h.eq_high, eq_high_t: h.eq_high_t,
    eq_low: h.eq_low, eq_low_t: h.eq_low_t, nav_open: h.nav_open, nav_close: h.nav_close, nav_high: h.nav_high, nav_high_t: h.nav_high_t,
    nav_low: h.nav_low, nav_low_t: h.nav_low_t, max_dd_intra: h.max_dd_intra, flow_net: h.flow_net_micro, flow_in: h.flow_in_micro, flow_out: h.flow_out_micro,
    flow_count: h.flow_count, min_expected: h.min_expected, min_ok: h.min_ok, min_stale: h.min_stale, min_unknown: h.min_unknown, min_missing: h.min_missing,
    quality: h.quality_flags, epoch: h.epoch,
  };
}

// ------------------------------------------------------------------------------------------------ read API

export interface EquityPoint { t: number; equity: number | null; ext: number | null; nav: number | null; status: "OK" | "STALE" | "UNKNOWN" | "GAP" | "PARTIAL"; epoch: number; flags: number }
const usd = (m: number | null | undefined) => (m === null || m === undefined ? null : Math.round(Number(m)) / 1e6);
const json = (data: unknown, status = 200) => Response.json(data, { status, headers: { "Cache-Control": "no-store" } });

/** The latest recorded PORTFOLIO point for the dashboard payload (one primary-key read). */
export async function equityLatest(db: D1Database, recording: string | undefined) {
  try {
    const [r, started] = await db.batch([
      db.prepare(`SELECT bucket_min, observed_at, status, equity_micro, ext_cum_micro, nav, epoch, ret_flags, price_source, price_retrieved_at, oldest_market_at, price_age_s
        FROM equity_snapshots WHERE scope = '${PORTFOLIO}' ORDER BY bucket_min DESC LIMIT 1`),
      db.prepare(`SELECT value FROM app_meta WHERE key = 'equity:started_at'`),
    ]);
    const x = r.results?.[0] as Record<string, number | string | null> | undefined;
    return {
      installed: true, recording: recording === "on", started_at: (started.results?.[0] as { value?: string } | undefined)?.value ?? null,
      latest: x ? { t: Number(x.bucket_min) * MIN, observed_at: x.observed_at, status: x.status, equity: usd(x.equity_micro as number | null), ext: usd(x.ext_cum_micro as number),
        nav: x.nav, epoch: x.epoch, flags: x.ret_flags, price_source: x.price_source, price_retrieved_at: x.price_retrieved_at, oldest_market_at: x.oldest_market_at, price_age_s: x.price_age_s } : null,
    };
  } catch (e) {
    if (missingTable(e)) return { installed: false, recording: recording === "on", started_at: null, latest: null };
    throw e;
  }
}

/**
 * GET /api/dashboard/equity?scope=PORTFOLIO&from=<ms>&to=<ms>[&since=<ms>]. Minute points for spans up to 2 days (within
 * the minute retention), hourly summaries up to 45 days, daily beyond; the open hour/day is appended from finer data.
 * Scope must be PORTFOLIO or one funded PAPER wallet: no other account is reachable.
 */
export async function handleEquityApi(env: { DB: D1Database; EQUITY_RECORDING?: string }, params: URLSearchParams, nowMs = Date.now()): Promise<Response> {
  const scope = params.get("scope") ?? PORTFOLIO;
  if (!/^[A-Z0-9-]{1,24}$/.test(scope)) return json({ ok: false, code: "INVALID_SCOPE" }, 400);
  const to = Math.min(Number(params.get("to") ?? nowMs), nowMs);
  const from = Number(params.get("from") ?? to - DAY);
  if (!Number.isFinite(from) || !Number.isFinite(to) || from >= to || to - from > 20 * 365 * DAY) return json({ ok: false, code: "INVALID_RANGE" }, 400);
  const since = params.get("since") === null ? null : Number(params.get("since"));
  const db = env.DB;
  try {
    if (scope !== PORTFOLIO && !(await db.prepare(`SELECT 1 AS x FROM portfolio_wallets WHERE wallet = ?`).bind(scope).first())) return json({ ok: false, code: "UNKNOWN_SCOPE" }, 404);
    const span = to - from;
    const retentionStart = nowMs - EQUITY_LIMITS.minuteRetentionDays * DAY;
    const resolution: "minute" | "hour" | "day" = span <= 2 * DAY && from >= retentionStart ? "minute" : span <= 45 * DAY ? "hour" : "day";
    const fromMin = Math.floor(from / MIN), toMin = Math.floor(to / MIN) + 1;
    const startedR = await db.prepare(`SELECT value FROM app_meta WHERE key = 'equity:started_at'`).first<{ value: string }>();
    let points: EquityPoint[] = [];
    let buckets: DDBucket[] = [];
    let baseline: EquityPoint | null = null, baselineFirst = false;
    const minutePoints = async (a: number, b: number) => {
      const [rowsR, priorR, ranR] = await db.batch([
        db.prepare(`SELECT ${minuteCols} FROM equity_snapshots WHERE scope = ? AND bucket_min >= ? AND bucket_min < ? ORDER BY bucket_min`).bind(scope, a, b),
        // The range baseline is the last VERIFIED minute before it (D5: a STALE value is never a base for returns).
        db.prepare(`SELECT ${minuteCols} FROM equity_snapshots WHERE scope = ? AND bucket_min < ? AND status = 'OK' AND equity_micro IS NOT NULL ORDER BY bucket_min DESC LIMIT 1`).bind(scope, a),
        db.prepare(`SELECT bucket_min FROM equity_snapshots WHERE scope = '${PORTFOLIO}' AND bucket_min >= ? AND bucket_min < ?`).bind(a, b),
      ]);
      const prior = (priorR.results?.[0] as MinRow | undefined) ?? null;
      const ran = new Set((ranR.results as { bucket_min: number }[]).map((r) => r.bucket_min));
      const { points: mp } = expandMinutes(a, Math.min(b, Math.floor(nowMs / MIN) + 1), rowsR.results as MinRow[], prior, ran);
      const ext = new Map((rowsR.results as MinRow[]).map((r) => [r.bucket_min, Number(r.ext_cum_micro)]));
      const fl = new Map((rowsR.results as MinRow[]).map((r) => [r.bucket_min, Number(r.ret_flags)]));
      let extCur: number | null = prior ? Number(prior.ext_cum_micro) : null;
      const out: EquityPoint[] = [];
      for (const p of mp) {
        const m = p.t / MIN;
        if (ext.has(m)) extCur = ext.get(m) as number;
        if (!ran.has(m) && !(rowsR.results as MinRow[]).some((r) => r.bucket_min === m)) { out.push({ t: p.t, equity: null, ext: null, nav: null, status: "GAP", epoch: p.epoch, flags: Q.SPANS_GAP }); continue; }
        const st = p.status === "OK" ? "OK" : p.status === "STALE" ? "STALE" : "UNKNOWN";
        out.push({ t: p.t, equity: p.equity, ext: extCur, nav: p.nav, status: st, epoch: p.epoch, flags: fl.get(m) ?? 0 });
      }
      return { out, prior };
    };
    if (resolution === "minute") {
      // Points strictly after `from`; the baseline is the last verified point at or before it.
      const a = since !== null && Number.isFinite(since) ? Math.max(fromMin + 1, Math.floor(since / MIN) + 1) : fromMin + 1;
      const { out, prior } = await minutePoints(a, toMin);
      points = trimLeadingGaps(out);
      if (prior && since === null) baseline = { t: prior.bucket_min * MIN, equity: prior.equity_micro, ext: Number(prior.ext_cum_micro), nav: prior.nav, status: "OK", epoch: prior.epoch, flags: 0 };
      buckets = points.filter((p) => p.nav !== null && (p.status === "OK" || p.status === "STALE")).map((p) => ({ high: p.nav as number, low: p.nav as number, dd: 0, reset: (p.flags & (Q.SEGMENT_START | Q.EPOCH_START)) !== 0 }));
    } else {
      const period = resolution === "hour" ? "H" : "D", size = resolution === "hour" ? HOUR : DAY;
      const bFrom = Math.floor(from / size), bTo = Math.floor(to / size);
      const [rowsR, priorR] = await db.batch([
        db.prepare(`SELECT * FROM equity_rollups WHERE scope = ? AND period = ? AND bucket >= ? AND bucket <= ? ORDER BY bucket LIMIT 4000`).bind(scope, period, bFrom, bTo),
        db.prepare(`SELECT * FROM equity_rollups WHERE scope = ? AND period = ? AND bucket < ? AND eq_close IS NOT NULL ORDER BY bucket DESC LIMIT 1`).bind(scope, period, bFrom),
      ]);
      const rows = rowsR.results as Record<string, number>[];
      const prior = priorR.results?.[0] as Record<string, number> | undefined;
      if (prior) baseline = { t: prior.eq_close_t, equity: prior.eq_close, ext: prior.ext_close_micro, nav: prior.nav_close, status: "OK", epoch: prior.epoch, flags: 0 };
      // Recording began inside the range: the baseline is the first recorded value (the first bucket's open), so
      // "since recording began" really starts there and not at the first bucket's close. Its external flows are the
      // bucket's closing figure minus the flows booked inside it.
      else if (rows[0] && rows[0].eq_open !== null && rows[0].nav_open !== null && rows[0].ext_close_micro !== null) {
        const r0 = rows[0];
        baseline = { t: r0.eq_open_t, equity: r0.eq_open, ext: r0.ext_close_micro - r0.flow_net_micro, nav: r0.nav_open, status: "OK", epoch: r0.epoch, flags: 0 };
        baselineFirst = true;
      }
      for (const r of rows) {
        const ok = r.eq_close !== null && r.nav_close !== null;
        points.push({ t: ok ? r.eq_close_t : (r.bucket + 1) * size - MIN, equity: ok ? r.eq_close : null, ext: r.ext_close_micro, nav: ok ? r.nav_close : null,
          status: !ok ? "GAP" : r.min_missing > 0 || r.min_unknown > 0 ? "PARTIAL" : r.min_stale > 0 ? "STALE" : "OK", epoch: r.epoch, flags: r.quality_flags });
        if (ok) buckets.push({ high: r.nav_high, low: r.nav_low, dd: r.max_dd_intra, reset: (r.quality_flags & (Q.SEGMENT_START | Q.EPOCH_START)) !== 0 });
      }
      // The open bucket: from the last completed rollup to now, at minute resolution (bounded: ≤ 1 hour of minutes;
      // a day bucket is completed from its hourly rollups first).
      const lastEnd = rows.length ? (rows[rows.length - 1].bucket + 1) * size : bFrom * size;
      if (resolution === "day" && lastEnd < to) {
        const hrs = (await db.prepare(`SELECT * FROM equity_rollups WHERE scope = ? AND period = 'H' AND bucket >= ? ORDER BY bucket LIMIT 48`).bind(scope, Math.floor(lastEnd / HOUR)).all()).results as Record<string, number>[];
        for (const r of hrs) if (r.eq_close !== null && r.nav_close !== null) {
          points.push({ t: r.eq_close_t, equity: r.eq_close, ext: r.ext_close_micro, nav: r.nav_close, status: r.min_missing > 0 || r.min_unknown > 0 ? "PARTIAL" : "OK", epoch: r.epoch, flags: r.quality_flags });
          buckets.push({ high: r.nav_high, low: r.nav_low, dd: r.max_dd_intra, reset: (r.quality_flags & (Q.SEGMENT_START | Q.EPOCH_START)) !== 0 });
        }
      }
      const tailFrom = Math.max(Math.floor(Math.max(lastEnd, Math.floor(nowMs / HOUR) * HOUR - (resolution === "day" ? 0 : 0)) / MIN), Math.floor(nowMs / HOUR) * 60 - 60);
      if (tailFrom < toMin && (nowMs - tailFrom * MIN) <= 2 * HOUR) {
        const { out } = await minutePoints(tailFrom, toMin);
        for (const p of out) if (p.status !== "GAP" && p.t > (points.at(-1)?.t ?? 0)) {
          points.push(p);
          if (p.nav !== null && (p.status === "OK" || p.status === "STALE")) buckets.push({ high: p.nav, low: p.nav, dd: 0, reset: (p.flags & (Q.SEGMENT_START | Q.EPOCH_START)) !== 0 });
        }
      }
      points = trimLeadingGaps(points);
    }
    const valid = points.filter((p) => p.equity !== null && p.nav !== null && p.ext !== null && (p.status === "OK" || p.status === "STALE" || p.status === "PARTIAL"));
    const a = baseline ?? valid[0] ?? null, b = valid.at(-1) ?? null;
    let flagsBetween = 0;
    for (const p of points) flagsBetween |= p.flags | (p.status === "GAP" || p.status === "PARTIAL" || p.status === "UNKNOWN" ? Q.SPANS_GAP : 0);
    const change = a && b && a !== b ? rangeChange({ equity: a.equity as number, ext: a.ext as number, nav: a.nav as number, epoch: a.epoch }, { equity: b.equity as number, ext: b.ext as number, nav: b.nav as number, epoch: b.epoch }, flagsBetween) : null;
    const dd = composeDrawdown(baseline?.nav ? [{ high: baseline.nav, low: baseline.nav, dd: 0 }, ...buckets] : buckets);
    const peak = valid.reduce((m, p) => Math.max(m, p.equity as number), -Infinity);
    return json({ ok: true, data: {
      scope, currency: "USD", resolution, from, to, recording: env.EQUITY_RECORDING === "on", started_at: startedR?.value ?? null,
      baseline: baseline ? fmtPoint(baseline) : null,
      baseline_kind: baselineFirst ? "first_recorded" : baseline ? "before_range" : a ? "first_in_range" : null,
      points: points.map(fmtPoint),
      summary: {
        pnl_usd: change ? usd(change.pnl) : null,
        return_pct: change && change.pct !== null ? change.pct * 100 : null,
        max_drawdown_pct: valid.length ? dd.mdd * 100 : null,
        drawdown_is_lower_bound: (flagsBetween & Q.SPANS_GAP) !== 0,
        peak_equity_usd: valid.length ? usd(peak) : null,
        flags: flagsBetween,
        method: "Time-weighted (Modified Dietz per recorded minute, exact journal flow times); $ P&L = Δequity − Δexternal flows",
      },
    } });
  } catch (e) {
    if (missingTable(e)) return json({ ok: true, data: { scope, currency: "USD", installed: false, recording: false, points: [], baseline: null, summary: null } });
    throw e;
  }
}

function trimLeadingGaps(p: EquityPoint[]): EquityPoint[] {
  const i = p.findIndex((x) => x.status !== "GAP");
  return i < 0 ? [] : p.slice(i);
}
function fmtPoint(p: EquityPoint) {
  return { t: p.t, equity: usd(p.equity), ext: usd(p.ext), nav: p.nav, status: p.status, epoch: p.epoch, flags: p.flags };
}
// Pure helpers re-exported for tests.
export { seqDrawdown };
