# Pre-registration: FC-2C calibrated no-trade ranking (2026-12-04)

**Owner direction.** FC-2 directive (2026-12-04), item 5: calibrate the FC-1 NONE signal on earlier data only; compare
against the frozen baseline, random skipping at identical frequency, simple volatility filters and cost-aware
abstention; measure weekly net, drawdown and account survival; account for inactivity restrictions.

**Timing.** Committed with its code (`amd/fc2c.py`), tests (`tests/test_fc2bc.py`) and evaluator
(`research/fc2bc_eval.py`) **before any FC-2C run**.

## Why

FC-1's GBM ranked "neither NB-1 nor ORB-T profitable today" (NONE) above chance at 10:00 (AUC 0.577 ± 0.016,
discrimination z ≈ 4.8) but its probabilities were miscalibrated (log-loss 0.683 > base 0.663), so it failed the
information gate. FC-2C asks whether a **calibrated** version of that ranking, used to abstain, beats skipping the same
number of days at random or by a simple volatility rule.

**Prior.** Low. H-1's random selector matched the FC-1 GBM selector's economics. Abstention removes trades, so it can
only help if the skipped days are worse than average after costs.

## System and variants (one backtest each, cost B)

The traded system is **frozen NB-1** (unified engine policy NB, which reproduces `X:NOISE@B` trade for trade). The
best development control: $54.51/week, DD $1,784, profit/DD 1.59. A skipped day makes NB-1 ineligible for that day.
Nothing else changes.

**Classifier and calibration** (identical in all variants; refit at each contract-segment start on earlier
segments' days only, ≥ 250 days):
- label NONE = 1 if neither standalone module's day net is > 0 (FC-1's definition);
- GBM exactly as FC-1 (HistGradientBoosting, max_depth 3, learning_rate 0.05, max_iter 200, l2 1.0,
  random_state 0) on FC-1's 16 features, fitted on the **older 70%** of the training days;
- Platt calibration: logistic regression (C = 10⁶) of NONE on the classifier's log-odds, fitted on the **newer 30%**;
- μ1 and μ0: mean NB-1 day net (costs included) on training days with NONE = 1 and NONE = 0;
- cost-aware threshold p\* = μ0 ÷ (μ0 − μ1) (skip all if μ0 ≤ 0; never skip if μ1 ≥ 0);
- q = the share of the calibration days on which p > p\* (the matched skip frequency).

| Job | Variant | Skip the day when |
|---|---|---|
| `X:FC2C:BASE@B` | frozen NB-1 (parity control) | never |
| `X:FC2C:CA@B` | **calibrated cost-aware abstention** (the tested rule) | calibrated P(NONE) > p\*, i.e. expected NB-1 day net < 0 |
| `X:FC2C:RAND@B` | random skip, same frequency | SHA-256 date hash < q |
| `X:FC2C:VOL@B` | simple volatility filter, same frequency | opening range ÷ ATR20 below its training q-quantile (quietest days) |

## Statistics

- From the in-cloud summary: weekly average, median, t, train / validation halves, PF, max closed-trade DD, the
  prop-account simulator (Builder EOD / strict, Rapid: pass / breach / open).
- Calibration (diag, out of sample): log-loss vs the base rate, Brier vs base, exact Mann–Whitney AUC, mean
  predicted vs observed rate.
- Paired day-level change vs never skipping, for NB-1 and (information) ORB-T.
- Inactivity: ISO weeks with at least one NB-1 entry vs weeks in the sample (per segment; a week split across two
  contract segments can count twice).

## Acceptance (CA only; +1 tradable trial; RAND and VOL are controls)

| Code | Criterion |
|---|---|
| C0 | Calibration: out-of-sample log-loss < base-rate log-loss |
| C1 | Profit / DD (52 × weekly ÷ max DD) of CA > that of BASE, RAND and VOL |
| C2 | Weekly net > 0 in the train half (< 2023) and the validation half (≥ 2023) |
| C3 | Paired day-level change vs BASE (NB-1) has t ≥ 2.0 |
| C4 | Active weeks not more than 10 percentage points below BASE's (inactivity rules) |
| C5 | Stress S weekly > 0, separate run, only if C0–C4 pass |

- **Pass:** a development rule only; it needs prospective data after 2026-09-01 under its own pre-registration.
- **Fail:** reported; nothing is re-tuned (classifier, calibration split, threshold, features).
- BASE must reproduce frozen NB-1 (1,193 trades, $54.51/week); a mismatch invalidates the batch.
