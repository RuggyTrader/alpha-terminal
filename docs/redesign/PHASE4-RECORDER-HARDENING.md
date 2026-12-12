# Phase 4 recorder hardening (review candidate)

This change is based on Phase 4 integration including the updated split-trigger integration test.
It does not change the deployed Worker, trigger configuration, migration, trade paths or recording flag.
Keep recording off until the exact candidate is verified in hosted staging.

- The primary cron always runs the paper trial, S3 shadow and outage checks, even if the recorder's cron is misconfigured to match it. A collision skips equity.
- Overlapping deliveries share a D1 claim in the existing `app_meta` table. Only the winner may fetch prices or write snapshots. The claim requires both a newer minute and unchanged usage since the ledger read. Keep the claim until usage and release commit in one D1 transaction. Delayed older minutes are not backfilled.
- If an invocation dies after claiming but before settlement, skip the rest of that UTC day rather than guess how much budget it consumed. Later-day recovery also waits for the 16-minute lease; Cloudflare documents a 15-minute scheduled invocation wall limit. The claim is one row; no migration is needed. Incomplete coverage is intentional, not a zero valuation. Do not clear an unresolved claim to force more runs.
- The two added metadata statements raise the recorder's internal per-run statement limit from 10 to 12; the daily budgets, dedicated trigger, provider caps and trade protections are unchanged. The claim is measured, and settlement has a conservative metadata allowance. Additional writes can mean an earlier budget suspension. Cloudflare Free CPU and full-day retention/headroom have not been requalified for this build.

## Acceptance before activation

1. Run the complete Worker suite with Git history available and the frontend built. Run the equity unit and local Worker/D1 integration cases: normal and colliding cron, same-minute concurrent dispatch, next-minute overlap, delayed ledger read, abandoned claim across UTC rollover, provider outage, budget suspension, and no-credentials mode.
2. Redeploy only the authorized staging Worker and isolated staging D1; no production DB, broker credentials or push-notification credentials. Start recording off; exercise both real cron triggers and verify that main jobs continue with record off/on and with an invalid override. Then enable recording in staging only.
3. Compare actual CPU, cold starts, lag, D1 rows, and provider calls against the previous split-trigger run. Cover an hourly rollup, UTC rollover and a simulated exhausted budget. Overlapping delivery should yield one provider fetch and one recorded run, with matching usage; incomplete claims must fail closed. Confirm the free-tier headroom and retain exact-commit evidence. A local build or test pass is not a hosted acceptance pass.

Reference: https://developers.cloudflare.com/workers/platform/limits/
