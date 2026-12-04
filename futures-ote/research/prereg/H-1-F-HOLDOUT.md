# Pre-registration: H-1 one-time holdout test of U-1 finalist F (2026-12-03)

**Owner approval.** The owner approved this one-time holdout test on 2026-12-03 after an independent review of the
U-1 report (`8c8043d`). Written and committed **before** the holdout gate is opened and before any holdout run.

## What is tested (frozen; nothing may change after the holdout is seen)

| Id | Definition |
|---|---|
| **FH** = F frozen | U-1 policy F with its development estimates as constants: low HAR-forecast days → NB-1, mid and high → ORB-T; cut-offs −9.4901 and −8.7987 (log RTH realised variance); at most 1 MNQ; HAR in logs refit at each contract segment on all earlier days (≥ 250) — the frozen VF-1 methodology |
| E | U-1 policy E (NB-1 + opening-range stop) |
| NB-1 | frozen, module NB of the unified engine (parity exact) |
| ORB-T | frozen, module OT of the unified engine (parity exact) |

- **Costs:** B ($0.74/side + 1 tick) and stress S ($1.50/side + 2 ticks).
- **Window:** 2025-09-01 → 2026-09-01, the sealed holdout (`HOLDOUT_START`, `DATA_END` in `qc/at_config.py`).
  It was used in earlier ALPHA research (OTE / AMD era), so it is not perfectly clean. No U-1 or F work has seen it.

**History for the forecast.** Holdout runs normally skip every segment before the window. A new `warm()` hook passes
earlier segments, without trading, to the frozen-F job only, so its HAR history is rebuilt exactly as in the
development run (`qc/at_stream.py`, `amd/ext2.py` `XJob2.warm`; test `test_frozen_fh_reproduces_f_and_warm_path`).

## Gates, in order

1. **FH parity on development (before unsealing).** A development run of `X:U:FH@B` must reproduce F's validation
   result: 433 trades and $14,013.16 net, within $1. The cut-offs are rounded to 4 decimals, so a day exactly at a
   cut-off could flip. A mismatch stops H-1.
2. **Seal.** Set `AMD_DEV_SHA256` = SHA-256 of `results/u1/verdict.json` and
   `AMD_FINALISTS = ("X:U:FH", "X:U:E", "X:U:NB", "X:U:OT")`. The holdout refuses any other job id (`qc/main.py` now
   compares full job ids for mode `amd`).
3. **One holdout run per cost scenario** (B, S), each with the four jobs. No re-run, except an infrastructure failure
   that produced no result. Such a failure is recorded as failed and re-run unchanged.

## Acceptance (holdout, F = FH)

| Code | Criterion |
|---|---|
| H1 | FH weekly mean > 0 at B **and** at S |
| H2 | FH profit / DD (52 × weekly ÷ max closed-trade drawdown, both within the holdout) **>** the higher of NB-1 and ORB-T on the same holdout, at B |
| H3 | FH weekly mean > 0 at B after removing its single largest winning trade |

**Verdict:**
- **CONFIRMED:** H1, H2 and H3 all pass.
- **POSITIVE, SELECTION NOT CONFIRMED:** H1 and H3 pass, H2 fails.
- **FAILED:** H1 or H3 fails.

A t-statistic is reported but not gated, because 52 weeks are too few.

**Always reported, for all four systems:**
- weekly mean, median, worst week and % positive weeks;
- PF, max DD, profit / DD, trades per week;
- results with and without the largest winning trade;
- gross, costs and net;
- in-cloud evaluation pass / breach.

**Dev-period selection controls (diagnostic, not candidates; development data only).** Run with FH:
- F0: ORB-T on mid / high days only;
- FI: the inverted map;
- FR: a date-hashed random module, NB-1 on 1 day in 3.

These give the drawdowns that `research/f_analysis.py` cannot compute from tercile sums.

## After H-1

**The holdout is spent for F-family candidates.** Later development (forecast features, regime strategies, larger
selectors) uses the development period only. New candidates need prospective validation on data after 2026-09-01,
which QuantConnect is still accumulating. That validation needs its own pre-registration and config, and no holdout
result may inform it.
