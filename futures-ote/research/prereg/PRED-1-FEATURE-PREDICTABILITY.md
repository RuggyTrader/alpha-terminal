# Pre-registration: PRED-1 feature predictability on MNQ (2026-12-03)

**Timing.** Written and committed before PRED-1 code exists and before any PRED-1 run.

## Question

Do causal intraday features carry **out-of-sample predictive information** about MNQ's next-60-minute direction? If
they do, can a model's predictions be traded profitably after costs? Answer the first before the second.

**Expectation, stated in advance.** The prior is low. Intraday index-futures returns are close to unpredictable at this
horizon, and earlier fixed rules (AMD, ES1/ES2, R1, D2) found nothing. A negative answer is an informative result.

## Samples and label (all inside QuantConnect; MNQ 1-minute bars; 2019-05-07 → 2025-08-31, `period=dev`)

**Checkpoints:** every 30 minutes, from the 10:00 to the 15:00 bar close (New York), RTH days only. That gives up to 11
per day.

**Label `y`:** 1 if the close 60 minutes later (or the 15:59 close, if earlier) is above the **next bar's open**
(the entry price), else 0.

**Horizon.** Every label ends within its own session. Training samples come only from earlier contract segments, with
a 1-day embargo before the segment start, so no label overlaps a test sample.

## Features (computed from bars at or before the checkpoint)

| # | Feature |
|---|---|
| 1–4 | Log returns over the last 5, 15, 30 and 60 minutes |
| 5 | Return since the 09:30 open |
| 6 | Overnight gap (open ÷ previous RTH close − 1) |
| 7 | Realised volatility of 1-minute returns over the last 30 minutes |
| 8 | Realised volatility since the open |
| 9 | Mean daily realised volatility of the previous 5 sessions (HAR-style) |
| 10 | Volume of the last 30 minutes ÷ the mean volume of the same 30 minutes over the previous 10 sessions (volume anomaly) |
| 11 | Bulk-volume-classification order flow over the last 30 minutes: Σ v·(2Φ(r ÷ σ) − 1) ÷ Σ v (Easley et al. 2012) |
| 12 | Close minus session VWAP, divided by the price × feature 8 |
| 13 | Position within the session's high-low range (0–1) |
| 14 | Volume ÷ range over the last 30 minutes, normalised by its 10-session median (absorption proxy) |
| 15 | Checkpoint index (time of day) |

**Missing values.** Features that need history (9, 10, 14) are missing until 10 sessions exist in the segment's
warm-up, and those samples are skipped.

## Models (fixed; **no tuning**)

| Id | Model |
|---|---|
| **BASE** | Constant: the training positive rate |
| **MOM** | Logistic regression on feature 3 only (the momentum baseline) |
| **LOGIT** | L2 logistic regression on all 15 standardised features, C = 1.0 |
| **GBM** | `HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, random_state=0)` |

**Walk-forward:**
- refit at the start of each contract segment on all earlier samples, minus a 1-day embargo;
- predictions start once ≥ 2,000 training samples exist (about 1 year).

**Each model is one job:** `X:PRED:BASE`, `X:PRED:MOM`, `X:PRED:LOGIT`, `X:PRED:GBM`.

## Reported (summable, inside the payload)

- Out-of-sample count, positive rate and mean log-loss and Brier score.
- Twenty-bin calibration counts, from which the AUC is computed with its Hanley–McNeil standard error.
- The correlation between p − 0.5 and the forward return.

**Trading rule:**
- long if p ≥ 0.55, short if p ≤ 0.45;
- enter at the next bar's open, exit by time at the label horizon;
- 1 MNQ, cost B (and S in a separate run).
- Standard weekly statistics, train (< 2023) and validation (≥ 2023) halves of the out-of-sample period.

## Acceptance

**A. Information (LOGIT or GBM; 2 tests).** All three must hold:
1. AUC − 2 × SE > 0.500.
2. Log-loss is lower than BASE.
3. AUC ≥ MOM's AUC + 0.005.

**B. Economic (only for a model that passes A).** All must hold:
1. Weekly net > 0 in both halves.
2. Full out-of-sample weekly t ≥ 3.0.
3. 52 × weekly ÷ max DD ≥ 2.0. That is higher than NB-1's 1.71; the reason is to find something better.
4. Stress S weekly > 0.

**Outcomes:**
- **A fails:** minute-bar features carry no usable information at this horizon. PRED-2 (tick flow) is then not
  started on this label.
- **A passes, B fails:** the information exists but is too small to trade after costs.
- **No re-tuning** of thresholds, features or hyperparameters after results.

**Ledger:** +2 trials (LOGIT, GBM). BASE and MOM are baselines.
