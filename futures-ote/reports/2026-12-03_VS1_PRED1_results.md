# VS-1 volatility sizing and PRED-1 feature predictability (2026-12-03)

**Scope.** Historical simulation only. Both studies were pre-registered and pushed before their runs:
- VS-1 in `9c74e84`;
- PRED-1 in `e63a830`, with the code in `7ed5ec3`.

## 1. VS-1: volatility-scaled sizing (final NB-1 / ORB-T optimisation study)

**Method.** Integer 0–3 contracts per trade, scaled by inverse risk. Risk is estimated from the last 20 trades of
earlier days, as either the standard deviation of net (SD) or the mean adverse excursion (MAE). R is calibrated on
train to a mean of 1.00 contract.

**Data and output.** Run locally on the verified exports; `results/vs1/vs1.json`.

| Strategy · rule | Val weekly | Val t | Val max DD | Val 52×wk/DD | Baseline val 52×wk/DD | Train 52×wk/DD (baseline) | Full 52×wk/DD (baseline) | Pre-registered verdict |
|---|---|---|---|---|---|---|---|---|
| NB-1 · VS-SD | $64.37 | 3.52 | $830 | **4.03** | 2.27 | **0.79** (1.45) | 1.21 (1.59) | passes all 4 validation criteria |
| NB-1 · VS-MAE | $52.64 | 3.14 | $1,001 | 2.74 | 2.27 | 0.44 (1.45) | 1.01 (1.59) | passes all 4 validation criteria |
| ORB-T · VS-SD | $49.15 | 2.01 | $1,572 | 1.63 | 1.94 | 0.68 (0.79) | 0.81 (0.81) | **FAILED** (c1) |
| ORB-T · VS-MAE | $58.89 | 2.07 | $1,887 | 1.62 | 1.94 | 1.01 (0.79) | 1.17 (0.81) | **FAILED** (c1) |

**What the NB-1 "pass" really is:**
- **It is a filter, not sizing.** It never sized above 1 contract; it skipped about 22% of trades after volatile
  spells.
- **It helped only in 2023–2025.** It **hurt** the train half (1.45 → 0.79) and the full period (1.59 → 1.21).
- **Inconsistent across halves, so weak evidence.** The pre-registration did not require train consistency, and that
  rule is not changed after the fact.

**Status:** recorded as a weak SIZING CANDIDATE. It is valid only if confirmed on NB-1's unused year
(`VS1-NB1-SD-HOLDOUT`, queued). That year is locked behind the holdout seal in `qc/at_config.py`, and opening the seal
needs its own pre-registration.

**Per the owner's instruction, NB-1 / ORB-T optimisation ends here.** Both remain frozen controls.

## 2. Data feasibility for new approaches

See `reports/2026-12-03_new_direction_data_feasibility.md`. The short version:
- **No L2 depth** on the free tier, so true order-book imbalance is not researchable.
- Tick trades and level-1 quotes exist but are compute-limited.
- All modelling must run inside QuantConnect (licence).

## 3. PRED-1: does intraday information predict MNQ's next 60 minutes?

**Setup.** Runs inside QuantConnect, bundle `d2d7530b`, 2019-05 → 2025-08:
- **Checkpoints:** every 30 minutes from 10:00 to 15:00.
- **Features:** 15 causal minute features covering returns, volatility (HAR-style), volume anomaly, BVC order flow,
  VWAP and range position, and an absorption proxy.
- **Walk-forward:** expanding window, refit at each of 21 out-of-sample contract segments (2020-05 → 2025-08), with a
  1-session embargo.

**Backtests and outputs:**
- LOGIT + GBM: `a6db7de5…`;
- BASE + MOM: `44766d98…`;
- verified payloads in `results/pred1/`; verdict in `results/pred1/verdict.json`.

| Model | Out-of-sample samples | AUC (binned) | AUC − 2 SE | Log-loss (BASE 0.69111) | Corr(p − 0.5, forward return) | Trades | Weekly net (B) | Train / val weekly | Max DD |
|---|---|---|---|---|---|---|---|---|---|
| BASE (constant) | 12,982 | 0.500 | — | 0.69111 | — | 0 | — | — | — |
| MOM (30-minute return) | 12,982 | 0.4996 | 0.489 | 0.69109 | +0.006 | 463 | −$1.32 | −15.92 / +18.72 | $5,503 |
| **LOGIT** | 12,982 | **0.5245** | **0.514** | **0.68981** | +0.013 | 3,284 | **−$4.94** | +4.20 / −17.49 | $8,930 |
| GBM | 12,982 | 0.5253 | 0.515 | 0.69453 (worse than BASE) | −0.005 | 3,777 | −$10.81 | −32.55 / +19.05 | $7,984 |

**Gross vs net:**
- LOGIT: gross +$3,232, commission $4,860.
- GBM: gross +$2,022, commission $5,590.

**Costs exceed the entire gross edge of both models.**

**Verdict: INFORMATION ONLY, not tradeable.**
- **LOGIT passes the information gate.** AUC 0.5245 is about 5 standard errors above 0.5, its log-loss is below the
  constant model's, and it beats MOM.
- **LOGIT fails every economic criterion.** It loses in validation, t is −0.23, and profit per drawdown is negative.
- **GBM has the same ranking power but is miscalibrated.** Its log-loss is worse than the constant model's, so it fails
  the information gate.

**Measurement note.** The AUC is computed from 20 probability bins, and most predictions fall into 2–3 bins. Ties
within a bin count as half, so all AUCs are **understated**. The MOM comparison is coarse. This does not change the
economic result.

**Interpretation:**
- **There is a real but tiny directional signal** in these features at 60 minutes: about 2.5 AUC points.
- **It is unrelated to the size of the move:** the correlation with the forward return is about 0.01.
- **It cannot pay MNQ's ~1.25-point round-trip cost.** Fixed rules and ML agree: the next-hour direction of MNQ is
  nearly unpredictable from price/volume features.

## 4. What this means for the objective

**No new tradeable edge, and no improvement in profit per drawdown.** The pre-registered PRED-1 path allows PRED-2,
exact tick order flow plus level-1 quote imbalance, because the information gate passed. But the economic gap is
large, and tick data is compute-limited.

**Labels with a better economic link than direction** are the better next test, each needing its own pre-registration:
- predicting **volatility / range expansion** (HAR features are known to work), to choose *when* to run NB-1;
- predicting **target-before-stop** for NB-1's own entries: meta-labelling the frozen signal, out-of-time.

**$2,000/week remains unsupported** by any verified evidence.
