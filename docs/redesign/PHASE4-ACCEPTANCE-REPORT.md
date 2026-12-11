# Alpha Terminal — Phase 4: Final Acceptance and Deployment Preparation

Status: **ready for a production decision.** Nothing was deployed to production, the production database was not
migrated, and production equity recording is still off. Additional spending: **$0** (Free plan only; the staging
Worker and staging D1 database are Free-plan resources on the same account).

## 1. Branch

| | |
|---|---|
| Branch | `integration/alpha-equity` — https://github.com/RuggyTrader/alpha-terminal/tree/integration/alpha-equity |
| Phase 3 head (pushed first) | `ef81c2b` (was `12d7c55` locally; amended before its first push to remove a local Windows path with a username from the report) |
| Phase 4 commits | `8277b7e` acceptance fixes; the commit adding this report, the screenshots, the staging config and the dedicated trigger (see `git log`) |
| `main` | untouched (`0cd6c45`); nothing merged |
| Other branches | all preserved; `lab/*` and `backup/*` not pushed |

Before every push the new commits were scanned for keys, tokens, passwords and personal paths. The only match is the
test-only literal `ADMIN_SECRET: "local-profile-only"` in `worker/scripts/equity-profile.mjs`.

## 2. Production compatibility (read-only checks, 2026-12-11)

| Check | Finding |
|---|---|
| Production version | Still `637e9f32` (deployed 2026-11-21 22:56 UTC) = commit `4e26fe3`; live assets `index-D5HxIk4I.js` / `index-XEvZ0hvb.css` match that build. No deployment since. |
| Production code changes since 4e26fe3 | None. The branch's Worker diff against `4e26fe3` is only: the equity route (after the existing dashboard auth guard), the scheduled hook, portfolio valuation reading `paper_positions.mark_at`, and the new config. |
| Migrations | Remote `d1_migrations` ends at `0010_s3_shadow`; only `0012_equity_history` is pending. 0012 only **creates** 3 tables and indexes; it does not alter or rewrite existing tables. `paper_positions.mark_at` (used by the valuation) already exists in production. |
| Authentication | `/api/dashboard` and `/api/dashboard/equity` answer 401 unauthenticated in production; the guard code is unchanged. |
| Notifications | Web Push code untouched; the only change in this area is the approved test-isolation fix. Isolation suite 13/13. |
| Account separation | 10 wallets; equity API refuses unknown or malformed scopes (404/400); UI and Worker tests assert no cross-account values. |
| Scheduled jobs | Trial, S3 shadow and outage jobs unchanged; with `EQUITY_CRON` set they never run the recorder (tested in `scheduled routing`). |
| Bots | ALPHA-01/02/03/04 all ACTIVE, `ledger_api = 'bot'`; not changed. 2 bot positions are open (SOLUSD, ALPHA-04 BTCUSD); 0 open manual paper positions. |
| Production load (7 days) | ~9–11k Worker requests/day; D1 1.16–1.42M rows read/day (of 5M) and 5–8k rows written/day (of 100k). |

## 3. Cron triggers

- Account usage: **1 of 5** (`alpha-terminal-api` `* * * * *`; `alpha-trader` and `orbit-dashboard` have none).
- The branch now adds a **second, dedicated trigger** `*/1 * * * *` and `EQUITY_CRON = "*/1 * * * *"` to
  `worker/wrangler.jsonc` → 2 of 5 used after deployment. Cloudflare accepts two triggers that fire every minute when
  the strings differ (verified on staging: both fired every minute, each its own invocation).
- `EQUITY_RECORDING` stays `"off"`; `deploy_config.test.mjs` enforces the pairing (recorder trigger second, main
  trigger unchanged and first, `EQUITY_CRON` never equal to the main trigger's string).
- Why it matters (production baseline, 7 days, 10,064 scheduled invocations, all success): CPU p50 3.32 ms, p95
  6.18 ms, p99 8.41 ms, max 58.55 ms; **36 runs (0.36%) already exceed 10 ms** and the daily median is creeping up
  (2.78 → 4.54 ms). Adding the recorder to the same invocation would push it over the Free-plan limit regularly
  (see Phase 1 below).
- Staging used one extra trigger temporarily; it is removed at the end of the test (section 4).

## 4. Staging verification (actual Cloudflare measurements)

Infrastructure: Worker `alpha-terminal-staging` + D1 `alpha-terminal-staging-db` (Free plan, all migrations 0001–0012
applied on real D1), `worker/wrangler.staging.jsonc` (never references the production database). No Alpaca keys, no
VAPID keys, `ENABLE_TRADING` false. Data: $1,000 deposit, the same 4 bots and trial/S3 jobs as production. A loop
sent paper `OPEN_LONG`/`CLOSE` orders for ALPHA-01 every ~90 s and a ±$25 deposit/withdrawal every 7 iterations,
throughout all phases: 55 orders `DRY_RUN_ACCEPTED`, 10 cash movements, 13 `MARKET_DATA_UNAVAILABLE` (the phase 3
outage) and 6 `POSITION_ALREADY_OPEN` (caused by the test position inserted by hand in the staging database for phase
3, later closed through the normal paper CLOSE). No other outcome.

CPU figures are per invocation from Cloudflare's `workersInvocationsScheduled` analytics; D1 figures from
`d1AnalyticsAdaptiveGroups` for the staging database (they include the trading jobs and the test loop).

| Phase (UTC, 2026-12-11) | What | Result |
|---|---|---|
| 1. 01:52–02:22 | Recording **inside the main trigger** | 30/30 minutes recorded OK, 19 Kraken requests, 0 errors, max price age 15 s. CPU p50 **7.4 ms**, p90 13.0, p95 15.7, max 22.6 ms; **6 of 29 runs over 10 ms**. First (cold) run after deploy 22.6 ms. D1: 10,311 rows read / 586 written in 29 min. → **not acceptable on the Free plan.** |
| 2. 02:28–02:55 | **Dedicated trigger** (production design) | Both triggers every minute, all success; 27/27 minutes OK, 15 Kraken requests, 0 errors, max age 17 s. Recorder CPU p50 **3.6 ms**, p90 7.2, p95 7.8, **max 9.2 ms**, 0 over 10 ms; first (cold) recorder run 4.4 ms; with a Kraken fetch mean 4.6 ms, without 3.9 ms. Main trigger p50 3.1 ms, max 5.0 ms (same as without recording). D1: 10,748 rows read / 500 written in 27 min. |
| 3. 02:55–03:14 | **Kraken unreachable** (`KRAKEN_API_BASE` pointed at a closed local port; Cloudflare returned HTTP 403) with an open SOL position | Minutes with no price recorded as `UNKNOWN_PRICE` with **no equity value** (nothing estimated); provider backoff 2 min, then 5 min (`PROVIDER_BACKOFF`), retried on schedule. Minutes needing no price stayed OK. Trading jobs and cash movements kept working; paper opens correctly refused with `MARKET_DATA_UNAVAILABLE` (no price to fill at — existing behaviour). |
| 4. 03:14–03:24 | Kraken restored; daily read budget lowered to 11,200 | Recorder **suspended itself for the rest of the UTC day** before a run could exceed the budget (reserve of one worst-case run), recorded the reason in `equity:usage:<day>`; recorder CPU then p50 1.4 ms. Paper orders and the main trigger kept working; one main-trigger run took 10.98 ms while the recorder was suspended, the same occasional overrun production already has. |
| 5. 03:26–03:36 | `EQUITY_RECORDING` off | No-op: recorder CPU p50 0.12 ms, max 0.25 ms; no rows written. Main trigger max 6.6 ms. Paper orders kept working. |

Production projection (measured ledger read cost of the recorder's single statement on the production database: about
270 rows; staging measured about 130–135 rows read and 5 rows written per recorded minute):
about 0.2–0.4M extra rows read/day (production today 1.2–1.4M of 5M) and about 7–15k extra rows written/day
(production today 5–8k of 100k). The recorder's own daily budgets (`EQUITY_LIMITS`) cap it regardless, and it suspends
before reaching them.

Recording failures cannot interrupt trading: with the dedicated trigger the recorder runs in a separate invocation;
in the shared mode it is the last job and wrapped so an exception is returned, not thrown (unit-tested); a failing
provider, an exhausted budget, a missing table (`not_installed`) and database errors (in-isolate backoff) all end as a
returned reason.

Limits of this test: each phase was 10–30 minutes, so multi-day reliability, the daily rollup at real scale and rare
CPU outliers were not measured. Cloudflare analytics returned slightly fewer runs than minutes (for example 26
recorder runs for 27 recorded minutes).

## 5. UI acceptance (local fixture data, `docs/redesign/phase4-screens/`)

| Requirement | Result | Screens |
|---|---|---|
| Scrubbing updates historical values; release restores current | Pass | m01, m02, d01, d02 |
| All 7 periods (1D, 1W, 1M, 3M, YTD, 1Y, ALL) | Pass; % identical across resolutions after fixing the fixture (the real Worker was already consistent — now tested) | m01, d01 |
| Missing information honest | Gaps drawn as breaks; "Part of this period was not recorded"; no % across a reset | m03 |
| Stale prices identified | Stale minute: "Recorded value", no %, explanation; a period containing stale minutes keeps its verified % and says so | m03 |
| Animations intact | alpha.css, Rolling and MOTION constants identical to `010c7ce` | — |
| Multi-account calendar filtering | ALL +$10.28 = ALPHA-01 −$41.50 + ALPHA-03 −$55.89 + ALPHA-FUT +$107.67; filtered % labelled "% of total portfolio net deposits" | m04, d03 |
| P&L image download | PNG 2160×2160, `alpha-terminal-paper-pnl-month-square-2026-12-10.png` | m05 |
| Available Cash absent from Home | Pass | m01, d01 |
| MFFU preserved | Page and importer identical to `research/futures`; futures-ote pytest 51 passed | d04 |
| No cross-account data | Tested in Worker and UI | — |
| Recording off | "Equity history recording is off, so past total equity is not available." | m06 |

## 6. Security and financial integrity

- **Fixed in this phase (real Worker bug):** a minute range could take a STALE minute as its baseline, so a return could
  be measured from an unverified value. The baseline is now the last verified (OK) minute; the regression test fails
  against the old query.
- Auth: equity route sits after the unchanged dashboard guard (session or admin secret); scope `^[A-Z0-9-]{1,24}$`
  and must exist; ranges validated and bounded (≤ 20 years; resolution by span).
- SQL: every variable value is bound; interpolations are only constants and column lists. Recorder writes only
  `equity_snapshots`, `equity_prices`, `equity_rollups` and `app_meta` keys `equity:*`.
- Scheduled tasks: routing tested; recorder never runs twice for the same minute (duplicate guard).
- Kraken: pairs and result keys verified live for BTC, ETH, SOL, HYPE, KAITO; last-trade time is seconds ×1000; prices
  older than 2 minutes → STALE (excluded from returns and drawdown); requests are built from the instrument map with
  encodeURIComponent and a timeout; the base URL can only be overridden to localhost.
- **Limitation:** KAITOUSD's last trade was ~4,000 s old at the time of checking (thin market). While a KAITO position
  is open, portfolio minutes will often be STALE (recorded but excluded from returns). Honest, not a defect.
- **Minor:** a negative price age (Kraken clock ahead of the Worker's) is not clamped; it can only make a price look
  fresher by the clock skew (seconds). Recommend clamping at 0 in a later change.
- **Rollback hazard found:** `wrangler rollback` alone would leave two triggers on code that ignores which one fired,
  running the trial, S3 and outage jobs twice a minute. Section 9 step 10 avoids this.
- MES, MNQ and GOLD have no price source (`none` with a reason) → positions in them make the minute UNKNOWN_PRICE; no
  history is fabricated anywhere.

## 7. Tests (branch head)

| Suite | Result |
|---|---|
| Worker (`node --test test/*.test.mjs`) | **435/435** after the test fix below. Correction: 433/433 was measured at `8277b7e`, before the dedicated trigger was added. At `9c83299` the suite gave 431/434: three checks in `equity_integration.test.mjs` fired only the main trigger, which no longer records. The test now fires both triggers and checks that each runs only its own jobs. No application code changed. |
| Deploy config guard | 5/5 (includes the new trigger assertions) |
| Frontend (vitest) | **353/353** (alpha folder 79/79, equity 11/11) |
| Web Push isolation | 13/13 |
| TypeScript (`tsc`) | clean |
| Production build (vite) | clean |
| futures-ote pytest (MFFU) | 51 passed |

## 8. Remaining blockers / decisions

1. **Your approval** for each production step below (deploy, migrate, enable recording).
2. Staging resources: the staging cron was removed after testing (Worker redeployed with no trigger), so production
   will use 2 of 5. The staging Worker and database still exist (no cost); delete them when you no longer need them:
   `npx wrangler delete alpha-terminal-staging` and `npx wrangler d1 delete alpha-terminal-staging-db`.
3. Branch is not merged into `main` (by instruction).

## 9. Deployment procedure (do not run without approval)

All commands from `worker/` on the `integration/alpha-equity` checkout, signed in with `npx wrangler login`.

1. **Backup**
   - `npx wrangler d1 time-travel info alpha-terminal-db` — save the bookmark it prints.
   - `npx wrangler d1 export alpha-terminal-db --remote --output ../backups/alpha-terminal-db-<date>-pre0012.sql`
   - `npx wrangler deployments list` — note the current version id (`637e9f32…`).
   - Confirm 0 open manual paper positions and note open bot positions.
2. **Migration 0012** — `npx wrangler d1 migrations apply alpha-terminal-db --remote` (applies only 0012; creates
   tables, touches nothing existing). Check: `npx wrangler d1 migrations list alpha-terminal-db --remote` shows none pending.
3. **Frontend and Worker** — `cd ../frontend && npm ci && npx vite build && cd ../worker && npx wrangler deploy`
   (uses `wrangler.jsonc`: `EQUITY_RECORDING` "off", triggers `* * * * *` and `*/1 * * * *`).
4. **Recording initially disabled** — confirm in the deploy output: `EQUITY_RECORDING ("off")` and both schedules.
5. **Smoke tests**
   - `GET /health` 200 with `enable_trading: false`.
   - `GET /api/dashboard` and `/api/dashboard/equity?scope=PORTFOLIO` → 401 without a session.
   - Sign in on the site: Home, Results, Calendar, MFFU load; Home shows "Equity history recording is off…".
   - New asset hashes are served.
6. **Trading operations** — over 15 minutes: scheduled invocations of the main trigger all success (Cloudflare dashboard
   → Workers → alpha-terminal-api → Logs/Metrics, or the analytics query used in this report), trial/S3 events still
   written, the next bot webhook processed as before; `/webhook/bot-order` paper path unchanged.
7. **Controlled activation** (separate approval) — set `"EQUITY_RECORDING": "on"` in `wrangler.jsonc`, `npx wrangler
   deploy`. Within 2–3 minutes `equity_snapshots` gets one PORTFOLIO row per minute:
   `npx wrangler d1 execute alpha-terminal-db --remote --command "SELECT bucket_min, status FROM equity_snapshots WHERE scope='PORTFOLIO' ORDER BY bucket_min DESC LIMIT 5"`.
8. **Monitoring** (first hour, then daily for a week)
   - Recorder trigger (`*/1 * * * *`) CPU p99 below 10 ms and status success.
   - Main trigger CPU unchanged from the baseline.
   - `SELECT value FROM app_meta WHERE key = 'equity:usage:' || date('now')` — runs, rows, `suspended` null.
   - D1 daily rows read/written well under 5M/100k.
   - Count of UNKNOWN_PRICE/STALE minutes.
9. **Emergency disable** — set `"EQUITY_RECORDING": "off"` and `npx wrangler deploy` (or in the Cloudflare dashboard set
   the variable to `off` and deploy). Recording stops at the next minute; trading is unaffected; the history already
   recorded stays and is displayed.
10. **Rollback**
    - Code **and triggers**: deploy the previous release from its own commit, so its single-trigger config comes back
      with it: `git worktree add ../rollback-4e26fe3 4e26fe3`, then in `../rollback-4e26fe3/frontend`
      `npm ci && npx vite build`, then in `../rollback-4e26fe3/worker` `npx wrangler deploy`. Check the output lists
      only `schedule: * * * * *`.
    - **Do not use `wrangler rollback` alone.** It restores the code but keeps the current triggers, and the
      `4e26fe3` scheduled handler ignores which trigger fired, so with two triggers it would run the trial, S3 and
      outage jobs twice a minute. If `wrangler rollback <version id from step 1>` was already used in an emergency,
      run `npx wrangler triggers deploy` from the `4e26fe3` worktree immediately afterwards.
    - The old version simply ignores the equity tables.
    - Data (only if wanted): `DROP TABLE equity_rollups; DROP TABLE equity_prices; DROP TABLE equity_snapshots;`,
      `DELETE FROM app_meta WHERE key LIKE 'equity:%'`, `DELETE FROM d1_migrations WHERE name = '0012_equity_history.sql'`
      (run each with `npx wrangler d1 execute alpha-terminal-db --remote --command "…"`).
    - Last resort for data damage: `npx wrangler d1 time-travel restore alpha-terminal-db --bookmark <bookmark from step 1>`
      (rewinds **all** tables, including trades made since — avoid unless needed).
