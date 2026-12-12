# ALPHA TERMINAL — Phase 3 implementation report (verified equity history)

**Status:** implemented and tested in isolation, with recording **OFF**. Nothing has been deployed. No production database was touched, nothing was merged into `main` and nothing was pushed. No orders were sent and no broker was contacted.

## 1. Branch and hashes

- Worktree: a local integration worktree (path omitted from the public repository)
- Branch: `integration/alpha-equity`, created from verified production `4e26fe3`.

| Commit | Phase | Content |
|---|---|---|
| `b529a3b` | A | Merges redesign `010c7ce` into production `4e26fe3` |
| `e9c3715` | B | Migration 0012, recorder, accounting, valuation, API (recording off) |
| `cdd5857` | C | Bounded reads, measured resource use, optional dedicated cron |
| `ab58b7f` | D | Home chart connected to recorded history, scrubbing, unavailable states |
| *(this commit)* | E | Web Push isolation exemption (D6) and D5 stale-exclusion conformance |

All other branches and uncommitted work were left alone, including `feature/alpha-redesign`, `research/*`, `shadow/phase3`, `lab/stage-0`, `backup/*` and the command-center worktree deletions.

## 2. Reconciliation report (Phase A)

Each conflict was resolved by hand. Neither side was accepted wholesale.

**Kept from production `4e26fe3`**
- Auth, notifications and Web Push.
- Trading, the S3 shadow and bot phases.
- The `/research/trial` route, now routed through `Terminal.tsx`.
- WalletOverview, now on the Settings page.
- Assistant answers.
- Migrations 0009 and 0010, byte-for-byte unchanged.

**Kept from the redesign `010c7ce`**
- The five destinations: Home, Trades, ALPHA, Results and Settings.
- The black/orange identity and the portfolio Home.

**Kept from the research lineage**
- The MFFU page, its route and its importer.

**Other resolutions**
- Old deep links redirect to their new pages: `/trades?view=performance|activity|records` and the bot and signal links.
- There is one motion preference. It carries over the legacy "reduced" setting, and it is now applied at startup. Not applying it at startup was a redesign bug.
- There is a single `openAssistant`; the duplicate listener was removed.
- The talking-globe toggle was dropped, because its HomeHero is not routed anywhere.
- `docs/research/FAILED-CANDIDATES.md` keeps both rounds.

**Tests on the merged tree:** Worker 405/405, frontend 342/342 (including the new `reconcile.test.tsx`), engine 448/448 (TradingView parity). `tsc` and the build were clean.

## 3. D1–D6 as implemented

| | Approved | Implemented | Notes |
|---|---|---|---|
| **D1** | Production = `4e26fe3`; migration `0012` | As approved | `0011` belongs to the unmerged `shadow/phase3` |
| **D2** | Read-only cron valuation: reuse dashboard marks no older than 20 s, otherwise one batched Kraken Ticker GET; no writes to trading rows | **Read-only. Uses Kraken's public last trade** (`/0/public/Trades?pair&count=1`), one request per symbol, at most 5 per run | **Deviation.** Ticker has no trade time, so it cannot separate market time from retrieval time. Reusing dashboard marks has the same problem. Kraken spot prices are used only for Kraken-priced crypto. MES, MNQ and GOLD have no approved valuation policy, so they record `UNKNOWN_PRICE` (`price_source = NO_POLICY`) and are never valued with spot. Nothing writes to position rows. |
| **D3** | Record forward only | As approved | The `LEDGER_BACKFILL` source value exists in the schema, but nothing writes it. Reconstruction stays disabled. |
| **D4** | Minute rows 35 days, hourly 3 years, daily indefinitely | As approved | Pruning is bounded per hour, so catch-up after a long outage takes several hours |
| **D5** | Over 120 s → `STALE` (shown, excluded from returns); unavailable → `UNKNOWN_PRICE` | As approved | A STALE minute keeps its equity and label but gets no unit value. The next fresh value's return spans it and is flagged `SPANS_GAP`. When you scrub to a STALE minute, the chart shows its $ change but no %. |
| **D6** | Narrow Web Push isolation exemption | As approved | Applies only to `worker/src/webpush.ts`: exactly one non-GET method, which must be POST, after `allowedEndpoint`; no broker hosts |

**Left disabled because they need further authorization**
1. **`EQUITY_RECORDING` in production.** It stays `"off"` in `wrangler.jsonc`. Turning it on is a deploy decision, and Workers CPU time can only be estimated locally (section 7).
2. **`EQUITY_CRON`, the dedicated trigger.** It is implemented but not configured. It would give the recorder its own invocation, with its own 10 ms CPU and 50-query budget. That needs a free cron slot on the account (5 on Free; current use unverified) and a change to the deploy config.
3. **Ledger reconstruction (D3).** Disabled.

## 4. Migration and rollback

- `worker/migrations/0012_equity_history.sql` is additive only. It creates `equity_snapshots`, `equity_prices` and `equity_rollups`, all `WITHOUT ROWID`.
- A test asserts that the file contains no `DROP`, `DELETE`, `UPDATE` or `ALTER`.
- A Worker without 0012 treats the tables as absent and does nothing.
- **Rollback:** `DROP TABLE equity_snapshots; DROP TABLE equity_prices; DROP TABLE equity_rollups;` The test `migrations.test.mjs` checks that this restores the exact prior schema.
- Migrations 0001–0010 apply unchanged. `deploy_config.test.mjs` checks that `EQUITY_RECORDING` defaults to `"off"`.

## 5. Changed files (Phase B–E, relative to the merge)

**Worker**
- New:
  - `migrations/0012_equity_history.sql`
  - `src/equity.ts` (recorder, rollups, API)
  - `src/equity_math.ts` (Modified Dietz, unit value, drawdown)
  - `src/valuation.ts`
  - `scripts/equity-profile.mjs`
  - `test/equity.test.mjs`
  - `test/equity_integration.test.mjs`
- Changed:
  - `src/index.ts` (cron hook and `EQUITY_CRON` routing)
  - `src/dashboard_api.ts` (`GET /api/dashboard/equity`, login required)
  - `src/portfolio.ts` (valuation block)
  - `wrangler.jsonc` (`EQUITY_RECORDING: "off"`)
  - `test/lib/kraken-stub.mjs` (Trades endpoint)
  - `test/migrations.test.mjs`
  - `test/deploy_config.test.mjs`

**Frontend**
- New: `terminal/alpha/equity.ts`, `terminal/alpha/equity.test.tsx`
- Changed:
  - `HomeV2.tsx`
  - `PortfolioChart.tsx` (gap-aware segments, `empty` state)
  - `model.ts` (`SeriesPoint.gap`)
  - `ResultsV2.tsx` (calendar deep-link props)

**Tools**
- `tools/redesign-fixture/server.mjs`: equity route with a deposit, a gap, a stale minute and `baseline_kind`.
- `tools/demo-replay/test/isolation.test.mjs`: the D6 exemption.

**Docs**
- This report.
- `docs/redesign/phase3-screens/*.jpg`.

## 6. Accounting tests (`worker/test/equity.test.mjs`, 23 tests)

**Unit value and returns**
- The unit value starts at 1 at the first verified point and chains across minutes.
- A deposit or withdrawal does not change the unit value or show up as P&L. Modified Dietz weighting is applied, and `FLOW_APPROX` is set whenever flows occur.
- Transfers between wallets are internal at portfolio level and external at wallet level.
- A `NO_CAPITAL` or `CAPITAL_EXHAUSTED` state makes no return claim.

**Drawdown**
- Drawdown comes from the unit-value peak, so a withdrawal is not a drawdown.
- Drawdown composes exactly from minute rows to hourly and daily rollups.
- The peak resets at an epoch start or a segment start.

**Gaps, epochs and prices**
- When the recorder misses minutes, it writes no rows for them. The next return is flagged `SPANS_GAP`. The API reports the gap and the chart breaks the line there.
- A ledger reset or restore (the journal shrinking) starts a new epoch. $ P&L across epochs is shown as unavailable, never as 0.
- A Kraken outage or a symbol without a valuation policy gives `UNKNOWN_PRICE` with NULL equity, never 0.
- A stale price is marked `STALE`, and its market time and retrieval time are both kept. It is shown but excluded from returns, and the next fresh return spans it.

**Concurrency and limits**
- A snapshot is consistent with concurrent trades and transfers, because the ledger is read in one statement.
- A duplicate minute writes nothing and makes no price request.
- Provider backoff is 2^(failures+1) minutes, capped at 30.
- Recording suspends when usage headroom cannot be established: usage metadata missing, or the usage row unreadable.
- Daily budgets of 15k rows written and 500k rows read can only be lowered by configuration. (The read budget was 150k until
  2026-12-12: at the 133 rows per run measured on staging, recording would have stopped itself every evening.)

**API**
- `GET /api/dashboard/equity` returns 401 without a session.
- Accounts stay separate; a trial or shadow scope returns 404.
- Points are strictly after `from`.
- The baseline is the last point at or before `from`. When the range starts before recording began, the baseline is the first recorded value (`baseline_kind: "first_recorded"`).

**Results**

| Suite | Result |
|---|---|
| `equity.test.mjs` | 23/23 |
| `equity_integration.test.mjs` | 4/4 (timing-independent range, section 9) |
| Migrations and deploy config | 19/19 |
| Frontend `equity.test.tsx` | 11/11 |

## 7. Measured resource use and headroom

All figures come from local runs: real local D1 (SQLite) under `wrangler dev` and `getPlatformProxy`.

### Real local D1

40 scheduled runs with recording on. The trial, S3 shadow and outage jobs were active.

| Metric | Per run | Projection per day (1,440 runs) | Free limit | Headroom |
|---|---|---|---|---|
| Rows read | 82.6 on a normal minute, ~114 on a housekeeping minute | ~126k | 5M/day (production already uses ~1.12M) | ~3.75M |
| Rows written | 5.5 measured; ~4.2 in the per-statement profile | ~6.5k | 100k/day (production already uses ~5.5k) | ~88k |
| D1 statements | 5 normal, ≤ 9 on housekeeping minutes | — | 50 per invocation | Shared with the main cron unless `EQUITY_CRON` is set |
| Kraken requests | 1 per open Kraken symbol, ≤ 5 | — | Public endpoint | Backoff on failure |

- Reads stay flat as history grows. At 5× history a run still reads about 73–83 rows, because each scope's latest row is found with a primary-key seek.
- An earlier version used a join with a correlated `MAX`. Its reads grew every minute, from 31 to 210. The measurement caught this and it was fixed.
- Index overhead is zero: the tables are `WITHOUT ROWID` with clustered primary keys and no secondary indexes.

### Storage (steady state)

| Data | Size |
|---|---|
| Minute snapshots (~247 bytes per row) | ~25.7 MB |
| Prices | ~4.9 MB |
| Rollups | ~39.2 MB |
| **Total** | **~70 MB** of the 500 MB per-database limit |

### CPU

Measured locally as JavaScript time, excluding SQL and network.

| Case | p50 | p95 | Max |
|---|---|---|---|
| Normal minute | 0.19–0.32 ms | 0.43–0.80 ms | 4.5–6 ms (first, cold run) |
| Housekeeping minute | — | 0.75–1.4 ms | — |

- With recording on, the trial, S3 shadow and outage jobs on an idle minute took 0.023 ms p50.
- **Workers CPU cannot be measured locally.** The local numbers suggest the recorder fits within 10 ms. But on the shared main cron it adds to the existing jobs, and a cold start comes close to 6 ms. So recording is **left off**, as the authorization requires when the limit cannot be shown to hold reliably.
- The proposed free alternative is the dedicated `EQUITY_CRON` trigger. It isolates the recorder's CPU and query budget from trading, and it is already implemented.

### Scheduled jobs with recording on

All three were verified with recording on:
- The trial ran.
- The S3 shadow ran.
- The outage handling ran.

A duplicate invocation of the same minute wrote nothing and requested no price.

### Resource protection

- Each run has caps: 10 statements, 2,500 rows read, 400 rows written, 5 price requests and a 500-id flow window.
- There are daily budgets, provider and database backoff, and timeouts.
- Failures are isolated: the recorder's errors are caught and never fail the trading cron.
- `EQUITY_RECORDING=off` is the kill switch.

## 8. Frontend screenshots

`docs/redesign/phase3-screens/`. All four were taken against the fixture server, not production data.

| File | Shows |
|---|---|
| `1-home-1M-current.jpg` | 1M view with current values: +$1,280.25 since recording began, with the $500 deposit excluded |
| `2-home-1M-scrubbing.jpg` | Scrubbing: the recorded balance, $ P&L, % and timestamp of the point under the cursor |
| `3-home-1D-gap.jpg` | 1D view; the gap appears as a break in the line |
| `4-home-recording-off.jpg` | The honest state when recording is off |

- All seven periods agree with each other.
- Releasing the scrub restores the current values, with no opening flash.
- The design and animation timings are unchanged.

## 9. Full regression

| Suite | Result |
|---|---|
| Worker (all `test/*.test.mjs`, concurrency 2) | 433/433 |
| Frontend (vitest) | 353/353, `tsc` clean, build clean |
| Engine (TradingView parity) | 448/448 |
| Isolation | 13/13, with the D6 exemption |

One failure turned up during the full run, and it was in the test, not the Worker. The integration test placed its timeline 40 minutes before it loaded. Under parallel load the wall clock reached a minute the recorder had never run, and the API correctly reported a `GAP` there instead of the expected `UNKNOWN`. The test's query range now ends at the last recorded minute, so the result no longer depends on timing. The test was rerun twice in isolation and once in the full suite.

The isolation exemption was mutation-tested. Removing the `allowedEndpoint` guard fails the test, and so does adding a DELETE.

## 10. Known limitations

- **CPU.** Measured locally only (section 7). The cold-start maximum is about 6 ms.
- **Returns with flows.** Returns over intervals that contain cash flows use Modified Dietz, which is an approximation. They are flagged `FLOW_APPROX` and labelled in the UI. The exact cash-flow-adjusted return would need a valuation at the moment of the flow, which is not available.
- **Wallet rows.** Wallets with no change are written only on an hourly heartbeat; the portfolio scope is written every minute.
- **Retention.** Minute detail is kept for 35 days. Older ranges come from the hourly and daily rollups.
- **Non-crypto instruments.** MES, MNQ and GOLD positions make equity `UNKNOWN_PRICE` until a valuation policy for them is approved.
- **Cron slots.** The number of free cron slots on the account is unverified.
- **No backfill.** History starts when recording is enabled, by design.

## 11. Production deploy and rollback plan (requires separate authorization)

**Deploy**
1. Back up D1 with a Time Travel bookmark (`wrangler d1 time-travel info`) and record it.
2. Apply 0012 (`wrangler d1 migrations apply --remote`). It is additive only.
3. Deploy the Worker with `EQUITY_RECORDING` still `"off"`, then confirm that trading, notifications and the trial are unchanged.
4. Optionally, add `EQUITY_CRON` as a dedicated trigger if a slot is free.
5. Turn on `EQUITY_RECORDING`. Then watch the D1 usage metrics, Worker CPU in the dashboard, and the `equity:usage` row for 24 h.

**Rollback (least to most invasive)**
1. Set `EQUITY_RECORDING="off"` and redeploy.
2. Redeploy the previous Worker version. It ignores the new tables.
3. Drop the three tables.
