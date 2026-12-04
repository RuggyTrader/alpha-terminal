# FC-1: predictive opportunity study (2026-12-04)

**Verdict.**
- **Magnitude is predictable; direction and strategy profit are not.** The day's remaining range, the available
  movement and volatility expansion can be forecast out of sample at 10:00. Persistence, breakout continuation,
  trend vs range, and NB-1 / ORB-T day profit fail the pre-registered information gate.
- **No conditional-expectancy selector qualifies.** The best one (GBM) shows strong economics: $58.07/week, t 4.03,
  DD $1,504. But its own NB-1 / ORB-T profit forecasts carry no measurable information (r = 0.02 and −0.03).
  By pre-registration it is information only, and its economics match H-1's random-selection control. It is not a
  candidate.

## Scope

- Historical simulation only, on development data (2019-05-07 → 2025-08-31). **The spent holdout was not used.**
- Pre-registered in `research/prereg/FC-1-PREDICTIVE-OPPORTUNITY.md`, with code, tests and evaluator, pushed as
  `dad2a02` before any run.
- QuantConnect project 40263902, bundle `9d499eb6…`, self-test `b37fb922…`. Four backtests, one job each.
- Every payload was verified in the page (SHA-256, bytes, bundle, `orders_placed 0`, sources VERIFIED) and again after
  transfer (length and checksum).

| Job | QC backtest | File |
|---|---|---|
| BASE | `91dd4450…` | `results/fc1/runs_BASE_B.json` |
| SIMPLE | `2289ab57…` | `results/fc1/runs_SIMPLE_B.json` |
| LIN | `e79abdba…` | `results/fc1/runs_LIN_B.json` |
| GBM | `2663b001…` | `results/fc1/runs_GBM_B.json` |

Verdict file: `results/fc1/verdict.json` (`research/fc1_eval.py`).

**Out-of-sample sample.**
- 1,299 decision days (≈ 2020-05 → 2025-08), each predicted by a model fitted only on earlier contract segments.
- One decision per day at 10:00, before NB-1 or ORB-T can enter.

## 1. Market characteristics (out of sample)

The gate uses a Bonferroni z* of 2.89 across 26 tests. "Useful" means it passes the gate and has R² ≥ 0.05
(regression) or AUC ≥ 0.55 (classification).

| Label | What it is | SIMPLE | LIN | GBM | Gate (LIN / GBM) | Useful |
|---|---|---|---|---|---|---|
| RNG | Range 10:00 → 15:59 ÷ ATR20 (log) | R² 0.002 | **R² 0.207**, z 17.7 | R² 0.147, z 15.7 | pass / pass | **yes** |
| MOVE | Largest move from 10:00 after costs, $ | R² 0.148 | **R² 0.167**, z 17.2 | R² 0.148, z 15.0 | pass / pass | **yes** |
| MFE | Favourable excursion in the opening direction ÷ ATR20 | R² 0.002 | **R² 0.064**, z 9.5 | R² −0.020 | pass / fail | **yes (LIN)** |
| EXP | Volatility after 10:00 ÷ opening-range volatility (log) | R² −0.001 | R² 0.034, z 7.5 | R² 0.020, z 8.6 | pass / pass | no (R² < 0.05) |
| MAE | Adverse excursion ÷ ATR20 | R² −0.004 | R² 0.012, z 5.8 | R² −0.053 | pass / fail | no |
| TRD | Trend (1) vs range (0) | R² −0.045 | R² −0.013 | R² −0.065 | fail / fail | no |
| PER | Close in the opening direction | AUC 0.492 | AUC 0.532 ± 0.016 | AUC 0.503 | fail / fail | no |
| BRK | Opening-range breakout holds to the close | AUC 0.460 | AUC 0.557 ± 0.016, log-loss > BASE | AUC 0.535, log-loss > BASE | fail / fail | no |

**How to read this:**
- **Range-type quantities are forecastable.** The advanced models add value over SIMPLE: RNG's R² is 0.21 with LIN
  vs 0.002 with SIMPLE. Normalising by ATR removes the easy volatility-level effect that VF-1 exploited; what remains
  is mostly the information in the opening range, the overnight range and the gap.
- **Direction is not forecastable from these features.**
  - Persistence is at chance (AUC 0.50–0.53), and so is trend vs range.
  - BRK under LIN ranks days above chance (z 3.6), but its probabilities are worse than the constant base rate, so it
    fails the pre-registered gate.
- **Linear beats boosted trees.** GBM overfits several labels: R² is negative for MFE, MAE and TRD.

## 2. Strategy performance (out of sample)

| Label | SIMPLE | LIN | GBM | Gate |
|---|---|---|---|---|
| NB-1 day net $ | r −0.063, R² −0.058 | r 0.032, R² −0.026 | r 0.019, R² −0.065 | fail |
| ORB-T day net $ | r 0.024, R² −0.044 | r −0.025, R² −0.020 | r −0.028, R² −0.055 | fail |
| NB-1 day profitable | AUC 0.492 | AUC 0.568 ± 0.022 | AUC 0.571 ± 0.022 | fail: log-loss > BASE |
| ORB-T day profitable | AUC 0.469 | AUC 0.549 ± 0.023 | AUC 0.549 ± 0.023 | fail |
| Neither profitable | AUC 0.452 | AUC 0.547 ± 0.016 | **AUC 0.577 ± 0.016** | fail: log-loss > BASE |

**The conditional-expectancy hypothesis fails at the information stage.**
- No model forecasts a module's day net. The correlations are within ±0.03.
- The classifiers *rank* days somewhat. "Neither profitable" under GBM has AUC 0.577, a discrimination z of 4.8. But
  their probabilities are miscalibrated: log-loss is above the constant base rate.
- This is the only lead worth a new test. It would be a pre-registered, calibrated no-trade ranking, judged on
  prospective data.

## 3. Selector economics (cost B, 1 MNQ maximum, unified engine)

Weekly figures are over all 330 calendar weeks, with zero weeks before predictions start.

| Selector | Trades | Weekly avg | Weekly median | t | PF | Avg trade | Max DD | Profit/DD | Train / val weekly | Days NB / OT / none | Builder EOD pass / breach |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BASE (best module so far) | 735 | $37.15 | $0 | 1.78 | 1.22 | $16.68 | $2,946 | 0.66 | 19.31 / 61.68 | 381 / 918 / 0 | 11.8 / 17.8 |
| SIMPLE (trailing 20-day mean) | 676 | $47.72 | $0 | 2.31 | 1.35 | $23.29 | $3,569 | 0.70 | 30.23 / 71.75 | 503 / 617 / 179 | 15.3 / 13.7 |
| LIN | 587 | $37.56 | $0 | 2.82 | 1.35 | $21.11 | $1,867 | 1.05 | 25.27 / 54.43 | 491 / 490 / 318 | 5.3 / 5.9 |
| **GBM** | 642 | **$58.07** | $0 | **4.03** | 1.53 | $29.85 | **$1,504** | **2.01** | 45.74 / 75.02 | 502 / 515 / 282 | 11.8 / 5.0 |
| NB-1 alone (U-1, all weeks) | 1,193 | $54.51 | $0 | 3.54 | 1.32 | $15.08 | $1,784 | 1.59 | 37.00 / 78.57 | — | 8.7 / 1.6 |

**The GBM selector meets E1–E3, but by the pre-registered rule it is information only.**
1. Its NB-1 and ORB-T forecasts fail the information gate (r 0.02 and −0.03). A selector cannot pick the better module
   from forecasts that carry no measurable information about either module, so its result is most plausibly chance.
2. Its validation weekly ($75.02) is close to H-1's **random** selector FR ($73.27, same validation weeks) and
   to NB-1 alone ($78.57).
3. It is the best of four selector variants on development data that has seen ≈ 166 trials.

It is **not** a candidate, and nothing about it is tuned. Freezing it for a prospective shadow record would need a
separate owner decision and pre-registration. It would be tested against an explicit random-selection control.

**Persistence trade** (information only; 10:00 → 15:59, in the predicted direction):

| Model | Mean net / day | t |
|---|---|---|
| BASE | $9.65 | 1.07 |
| SIMPLE | −$2.62 | −0.29 |
| LIN | $6.09 | 0.68 |
| GBM | −$5.99 | −0.66 |

None covers its costs with confidence. The persistence idea stops here.

## 4. What this means for weekly profit

- **The forecastable information is direction-free.** It describes how far the market will move today, not which way.
  - With 1 MNQ futures and no options, direction-free information can be monetised only through:
    - position sizing, already tested in VS-1: weak, and it worsened train;
    - stop and target placement: MFE forecast R² 0.06, MAE 0.01;
    - choosing between breakout and mean-reversion logic. That needs TRD or BRK, which are not forecastable here.
- **Nothing in FC-1 moves the $2,000/week target closer.** The best evidence-backed system is still NB-1 at
  ≈ $54/week (development); its holdout year made $17/week.
- **Lower costs:** limit-order entries are not modelled. MNQ's $0.74/side + 1 tick is already near the floor.

## 5. Data limits (what more data would be needed)

The minute-bar MNQ features in FC-1 carry no directional information at the daily decision horizon.

**Free on QuantConnect, not yet used:**
- Other markets as features: ES/MES, RTY/M2K, YM/MYM, ZN (rates), 6E/DX, and the VIX index (CBOE data). Cross-asset
  signals are the most credible new *directional* information source.
- Tick trades and level-1 quotes (PRED-2): exact order flow and quote imbalance. They are heavy to process on the free
  tier: short windows only, logs ≤ 10 KB.

**Not available without purchase (not pursued):** depth of book (MBP / MBO), and options implied volatility and
skew for NQ.

**Prospective data:** QuantConnect's MNQ data currently ends 2026-09-01. Every new candidate needs data after that
date, or a paper shadow record.

## 6. Multiple-testing ledger

- +2 tradable trials (LIN and GBM selectors), so ≈ 166 in total.
- The 26 information tests are corrected inside FC-1 (Bonferroni z* 2.89).
