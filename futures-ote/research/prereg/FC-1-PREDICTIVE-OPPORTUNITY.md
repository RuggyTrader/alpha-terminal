# Pre-registration: FC-1 predictive opportunity study (2026-12-04)

**Owner approval.** FC-1 was approved by the owner on 2026-12-04 ("Approve FC-1. Continue autonomously.").

**Timing.** This document is committed together with the FC-1 code and its tests, **before any FC-1 run**.

## Why

F failed its holdout (H-1, `reports/2026-12-04_H1_F_holdout.md`). The HAR forecast predicted volatility well
(validation correlation 0.75), but the volatility tercile did not say which strategy would make money.

FC-1 changes the question from "what will the market do?" to "what is that knowledge worth after costs?". It is an
**information study first**: no trading rule is promoted unless the information exists out of sample and survives the
multiple-testing correction.

**Prior, stated in advance.** Range and volatility labels are expected to be predictable, as the VF-1 result shows.
Direction-type labels (persistence, breakout continuation) and strategy-profit labels are expected to be weak or
absent: PRED-1 found AUC 0.52 at a 60-minute horizon. A negative result is informative.

## Data and split

- QuantConnect project 40263902, `mode=amd`, `period=dev`.
- MNQ 1-minute trade bars, 2019-05-07 → 2025-08-31, cost B. Stress S is run only if the economic gate passes.
- **The 2025-09 → 2026-08 holdout is spent (H-1) and is not used.**
- The development data was used heavily in earlier work (≈ 164 trials), so every pass here is a development result
  only. Qualification needs data after 2026-09-01 (prospective shadow record or QuantConnect's later data), under its
  own pre-registration.

## Unit of decision

- **One decision per RTH day at 10:00 New York.** The 09:59 bar has closed; NB-1 and ORB-T cannot have entered yet.
- **Features** use that day's bars up to 09:59 and earlier days only.
- **Labels** run from the 10:00 open to the 15:59 close, so every label ends the same day.
- **Walk-forward:** every model is refit at the start of each contract segment, using only days from earlier segments.
  - Predictions start once ≥ 250 training days exist (≈ 2020-05).
  - No sample's label overlaps a later sample's features beyond the causal daily records.

## Features (16; `amd/fc.py` `features`)

ATR20 below means the mean RTH range of the previous 20 days.

| # | Feature |
|---|---|
| 1–3 | HAR terms: previous day's log RTH variance; log of the 5-day mean variance; log of the 22-day mean variance |
| 4 | Gap: (09:30 open − previous RTH close) ÷ ATR20 |
| 5 | Overnight Globex range ÷ ATR20 |
| 6 | Opening-range (09:30–09:59) range ÷ ATR20 |
| 7 | Opening-range return ÷ ATR20 |
| 8 | Opening-range volume ÷ its mean over the previous 10 days |
| 9 | Opening-range bulk-volume order flow (Easley et al. 2012) |
| 10 | Previous day's RTH return ÷ ATR20 |
| 11 | Previous day's close location in its range |
| 12 | Weekday |
| 13 | 09:59 close location in the opening range |
| 14 | NB-1's mean day net over the previous 10 days |
| 15 | ORB-T's mean day net over the previous 10 days |
| 16 | ATR20 ÷ price |

## Labels (13; `amd/fc.py` `labels`)

**Market characteristics** (8). In the table:
- e = 10:00 open;
- H, L = high and low from 10:00 to 15:59;
- s0 = sign of the opening-range return.

| Id | Label | Type |
|---|---|---|
| RNG | log((H − L) ÷ ATR20): intraday range | regression |
| EXP | log(per-minute RV after 10:00 ÷ per-minute RV of the opening range): volatility expansion | regression |
| TRD | \|close − e\| ÷ (H − L): trend (→ 1) vs range (→ 0) | regression |
| PER | 1 if sign(close − e) = s0: directional persistence | classification |
| BRK | On days whose first post-10:00 bar breaks the opening range on one side: 1 if the close is beyond the broken level (continuation), 0 if back inside or beyond the other side (false breakout) | classification |
| MFE | Maximum favourable excursion from e in direction s0, ÷ ATR20 | regression |
| MAE | Maximum adverse excursion from e against s0, ÷ ATR20 | regression |
| MOVE | max(H − e, e − L) × $2 − round-trip cost: the available movement after costs, in $ | regression |

**Strategy performance** (5), from the frozen modules run standalone through the unified engine's `_day`:

| Id | Label | Type |
|---|---|---|
| NB | NB-1 day net, $ (0 on a no-trade day) | regression |
| OT | ORB-T day net, $ | regression |
| NBP | NB-1 day net > 0, on days NB-1 trades | classification |
| OTP | ORB-T day net > 0, on days ORB-T trades | classification |
| NONE | Neither module's day net > 0 | classification |

## Models (fixed; **no tuning** after any result)

| Id | Model |
|---|---|
| BASE | Training mean (regression) or positive rate (classification) |
| SIMPLE | RNG, MFE, MAE, MOVE: univariate OLS on feature 2 (5-day HAR term). Other labels: trailing mean of the last 20 observed labels (persistence baseline) |
| LIN | Ridge(α = 1) / LogisticRegression(C = 1) on standardised features |
| GBM | HistGradientBoosting{Regressor, Classifier}(max_depth 3, learning_rate 0.05, max_iter 200, l2 1.0, random_state 0) |

**Jobs:** `X:FC:BASE@B`, `X:FC:SIMPLE@B`, `X:FC:LIN@B`, `X:FC:GBM@B`, run as four backtests of one job each, so each payload keeps its statistics within the 9,000-character log budget (otherwise `diag` is dropped).

## Statistics (summable, inside the payload)

- **Regression:** n and the sums needed for Pearson r; SSE of the model and SSE of BASE.
  Out-of-sample R² = 1 − SSE ÷ SSE_BASE.
- **Classification:** n, positives, log-loss of the model and of BASE, and the **exact** Mann–Whitney U.
  - U is counted pair by pair as predictions arrive, which replaces PRED-1's binned AUC.
  - AUC = U ÷ (P·N), with the Hanley–McNeil standard error.

## Acceptance

### A. Information

- **Scope:** each label × {LIN, GBM}, that is 26 tests.
- **Bonferroni:** one-sided α = 0.05 ÷ 26, z* = 2.89.

**A regression label passes for a model when both hold:**
- R²_oos > 0;
- Fisher z = atanh(r)·√(n − 3) > 2.89.

**A classification label passes when both hold:**
- AUC − 2.89·SE > 0.5;
- log-loss < BASE.

**Reported alongside:**
- whether the model also beats SIMPLE ("advanced adds value": R² or AUC higher than SIMPLE's);
- the same statistics for SIMPLE itself.

**Economically useful information** (the efficiency rule: stop what cannot plausibly cover costs) needs the
information gate **and**:
- OOS R² ≥ 0.05 (regression); or
- AUC ≥ 0.55 (classification).

Only such labels may seed FC-2 strategy modules. Each FC-2 module is pre-registered separately:
- RNG / EXP → range expansion;
- BRK → breakout continuation vs failed-breakout fade;
- PER / TRD → persistence vs reversal;
- MFE / MAE → stop and target placement.

### B. Economic: conditional-expectancy selector

**The rule.** Each day the unified engine (one simulator, 1 MNQ maximum) may trade:
- the module with the higher predicted day net (label NB vs OT), if that prediction is > 0;
- otherwise nothing.

**Controls:**
- BASE: the walk-forward "best module so far", a fixed choice per segment;
- SIMPLE: the trailing 20-day mean.

**Trials:** LIN and GBM are the 2 trials (ledger +2).

**The selector is assessed only for a model whose NB or OT label passes A.** Otherwise its numbers are information
only.

All must hold. Weekly figures are the in-cloud summary's: all 330 calendar weeks, with zero weeks before predictions
start (≈ 2020-05). That is conservative for t, and identical for the controls.

| Code | Criterion |
|---|---|
| E1 | Weekly net > 0 in the summary's train half (< 2023) and validation half (≥ 2023) |
| E2 | 52 × weekly ÷ max closed-trade DD > that of BASE and of SIMPLE |
| E3 | Weekly t (all 330 weeks) ≥ 3.0 |
| E4 | Stress S weekly > 0, in a separate run made only if E1–E3 pass |

- **If all pass:** development candidate only. It needs prospective validation (post-2026-09 data) before any claim.
- **If none pass:** reported as a failure. No selector settings are changed afterwards.

### Persistence trade (information only)

The day-level net of a 10:00 → 15:59 trade is reported:
- direction = s0 if P(PER) ≥ 0.5, else −s0;
- 1 MNQ, round-trip cost B.

It is **not** a candidate in FC-1. If PER passes A and the mean net is > 0 with day-level t ≥ 3, FC-2 may
pre-register it as a module.

## Also reported

For each selector job, over all weeks (zero before trading starts) and over out-of-sample weeks:
- average and median weekly net, expectancy per trade, PF, max DD, weekly t;
- the in-cloud evaluation simulator (pass / breach).

**Limits of this data:**
- 1-minute trade bars only: no quotes, no exact order flow.
- QuantConnect's tick and quote data for futures (PRED-2) remain possible on the free tier, but only in small windows.
