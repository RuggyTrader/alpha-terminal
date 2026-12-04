# FC-2: cross-asset information, forecast-based target, calibrated no-trade (2026-12-04)

**Verdict.**
- **FC-2A (cross-asset information): FAILED, as the prior expected.** Information from ES, RTY, YM, ZN, VIX futures, the
  VIX index, 6E, gold and crude at 10:00 does not improve any forecast of MNQ's rest of day over MNQ's own features.
  Under LIN it makes every one of the 10 forecasts *worse* (Diebold–Mariano z −2.1 to −3.9). Under GBM no gain reaches
  the bar (best z 2.04 < 2.81). No directional rule is eligible.
- **FC-2B (forecast-based ORB-T target): FAILED.** $37.44/week vs frozen ORB-T's $65.42, DD $3,101 vs $2,946,
  paired t −1.81. Capping winners at the forecast move cuts the trend days that carry ORB-T.
- **FC-2C (calibrated no-trade on NB-1): FAILED.** The calibrated classifier passes the information gate (log-loss
  0.660 < 0.663), but skipping its days costs NB-1 money (paired t −0.26). Profit / DD 1.55 is below frozen NB-1's
  1.59 and the volatility filter's 1.56.
- No new candidate. Frozen NB-1 remains the best development control.

## Scope

- Historical simulation only, development data 2019-05-07 → 2025-08-31. **The spent 2025-09 → 2026-08 holdout was not
  used.**
- Pre-registrations, each committed with code, tests and evaluator before any run it reports on:
  - `research/prereg/FC-2A-CROSS-ASSET.md` (code `d6f5521`, pre-registration and data probe `97a94b4`);
  - `research/prereg/FC-2B-FORECAST-TARGET.md` and `research/prereg/FC-2C-CALIBRATED-NO-TRADE.md` (`08d5306`).
- QuantConnect project 40263902, bundle `b8d8e30b…` (= commit `2635949`, after the merge-order fix), self-test
  `b37fb922…`.
- Every payload was verified in the page (SHA-256, bytes, bundle, `orders_placed 0`, sources VERIFIED) and again after
  transfer (length and checksum, `research/qcjoin.py`). Summary statistics only; no market data left QuantConnect.

| Job | File | Notes |
|---|---|---|
| `X:FC2:COV@B` | `results/fc2/runs_COV_B.json` | data-availability probe (session counts only) |
| `X:FC2:LIN@B` | `results/fc2/runs_LIN_B.json` | first attempt failed at import (cloud merge order); fixed in `2635949`, re-run |
| `X:FC2:GBM@B` | `results/fc2/runs_GBM_B.json` | |

Verdict file: `results/fc2/verdict.json` (`research/fc2_eval.py`).

## 1. FC-2A: does cross-asset information help?

**Data.** All eight futures roots have a valid 10:00 record on 1,575 / 1,575 MNQ sessions (normalised features on
1,566); the VIX index on 1,566 (1,557). DX has no QuantConnect data (ICE) and was dropped before the run; 6E stands in.
Out of sample: 1,299 decision days, each forecast by a model fitted only on earlier contract segments.

**Paired comparison, same days and labels** (M = FC-1's 16 MNQ features; X = M + 25 cross-asset features). The DM z is
positive when X beats M. The bar is z\* = 2.81 (Bonferroni over 20 tests), and X must also pass the information gate.

| Label | LIN: M | LIN: X | LIN DM z | GBM: M | GBM: X | GBM DM z |
|---|---|---|---|---|---|---|
| RNG (range) | R² 0.207 | R² 0.165 | −3.41 | R² 0.147 | R² 0.145 | −0.17 |
| MOVE (largest move after costs) | R² 0.167 | R² 0.146 | −2.96 | R² 0.148 | R² 0.162 | 1.65 |
| MFE | R² 0.064 | R² 0.019 | −3.88 | R² −0.020 | R² 0.003 | 1.08 |
| MAE | R² 0.012 | R² −0.014 | −2.10 | R² −0.052 | R² −0.059 | −0.37 |
| TRD (trend vs range) | R² −0.013 | R² −0.044 | −2.93 | R² −0.065 | R² −0.060 | 0.30 |
| RET (signed rest-of-day return) | R² −0.018 | R² −0.068 | −3.05 | R² −0.066 | R² −0.073 | −0.40 |
| R30 (signed 30-minute return) | R² −0.033 | R² −0.073 | −2.66 | R² −0.096 | R² −0.055 | 2.04 |
| PER (persistence) | AUC 0.532 | AUC 0.521 | −3.71 | AUC 0.503 | AUC 0.508 | −0.41 |
| BRK (breakout holds) | AUC 0.557 | AUC 0.546 | −2.96 | AUC 0.535 | AUC 0.526 | −1.19 |
| UPX (long move beats costs) | AUC 0.518 | AUC 0.523 | −3.09 | AUC 0.485 | AUC 0.513 | 0.63 |

Every classification log-loss (M and X, both models) is above the base rate, so no direction label passes the
information gate under any feature set.

**How to read this:**
- **No cross-asset gain anywhere.** With a linear model, the 25 extra features add noise that costs accuracy on every
  label. GBM is less hurt but gains nothing significant; its best label (R30) has R² −0.055, i.e. still worse than
  the training mean.
- **Direction stays unforecastable.** RET, R30, PER and UPX are at chance with or without other markets. This matches
  the literature summarised in the pre-registration: cross-market lead-lag lives at sub-second horizons and is gone by
  the close of a 1-minute bar.
- **Magnitude stays forecastable from MNQ alone** (LIN RNG R² 0.21, MOVE 0.17), as FC-1 found; cross-asset data does
  not add to it.

**Directional economics (information only; not eligible because no direction label is cross-asset informative).**
Trade 1 MNQ 10:00 → 15:59 in the forecast direction when the expected move exceeds the cost, cost B, all 330 weeks:

| Rule | Trades | Weekly | t | Train / validation weekly | PF | Max DD |
|---|---|---|---|---|---|---|
| LIN X | 1,257 | −$8.10 | −0.21 | $16.30 / −$41.64 | 0.98 | $13,225 |
| GBM X | 1,266 | $18.62 | 0.59 | $44.02 / −$16.30 | 1.04 | $7,540 |

Day-level controls on the same out-of-sample days (mean net per day, t): LIN X −$2.13 (−0.23), LIN M $5.84 (0.62);
GBM X $4.85 (0.53), GBM M $10.07 (1.16); always long $2.68 (0.30). None is distinguishable from zero, and the M rules
are not worse than the X rules. GBM X's train profit came mostly from 2020–2022 and reversed in 2024–2025.

**Result:** FC-2A FAILED. Nothing is re-tuned (features, roots, normalisation, models, rule). Per section C of the
pre-registration, FC-2B uses FC-1's MNQ-only (LIN) forecasts.

## 2. FC-2B: forecast-based ORB-T target

**Rule.** Frozen ORB-T, except the profit target is the LIN forecast of the move in the trade's direction (MFE or MAE
× ATR20, fitted only on earlier segments). Where no usable forecast exists, the frozen 10× target is kept. MNQ-only
forecasts, as FC-2A did not qualify the cross-asset ones. File: `results/fc2/runs_FC2B_OTF_B.json`; verdict:
`research/fc2bc_eval.py`.

| | Frozen ORB-T (export) | OTF (forecast target) |
|---|---|---|
| Trades | 761 | 761 (same entries) |
| Weekly net (330 weeks) | **$65.42** | $37.44 (t 2.48) |
| Train / validation weekly | $44.52 / $94.14 | $27.49 / $51.10 |
| PF | 1.36 | 1.24 |
| Max closed-trade DD | $2,946 | $3,101 |

- OTF: win rate 58.1%, largest win $735.52.
- The forecast target was used on 615 trades, the 10× target was kept on 10, and 327 trades reached the forecast
  target.
- Paired day-level difference vs a shadow frozen ORB-T on the 1,299 forecast days: **−$7.11 per day, t −1.81**, i.e. about
  −$28 a week.
- Exits: 327 at the target (+$50,529), 238 at the stop (−$44,091), 196 at 15:59 (+$5,916).

| Gate | Criterion | Result |
|---|---|---|
| B1 | Train ≥ $44.52 and validation ≥ $94.14 | **fail** ($27.49 / $51.10) |
| B2 | Max DD < $2,946 | **fail** ($3,101) |
| B3 | Paired t ≥ 2.0 | **fail** (−1.81) |

**How to read this.** H-B was wrong in direction. Taking profit at the forecast excursion raises the win rate
(58%) but cuts off the few large trend days that carry ORB-T, and it does not cut losses: the stop is unchanged, so
drawdown does not fall. Forecasting the *size* of the day (R² 0.06 for MFE) is not precise enough to place a target
that beats letting winners run to the close.

**Result:** FC-2B FAILED. Stress S (B4) was not run. The target rule is not re-tuned.

## 3. FC-2C: calibrated no-trade ranking on frozen NB-1

**Rule.** At 10:00, a GBM on FC-1's 16 features (fitted on the older 70% of earlier segments' days) ranks "neither
NB-1 nor ORB-T is profitable today" (NONE). Platt calibration is fitted on the newer 30%. NB-1 sits the day out when the
calibrated P(NONE) exceeds the cost-aware threshold p\* (expected NB-1 day net < 0). The controls skip at the matched
frequency q: at random (date hash), or on the quietest opening ranges (VOL). Files: `results/fc2/runs_FC2C_*_B.json`;
verdict: `results/fc2/verdict_bc.json`.

**Calibration (out of sample, 1,299 days).** This is the first FC-series model to pass the information gate on a
trade-level label:

| | Model | Base rate |
|---|---|---|
| Log-loss | **0.6599** | 0.6631 |
| Brier | 0.2336 | 0.2351 |
| AUC | 0.552 ± 0.016 | 0.5 |
| Mean predicted / observed NONE rate | 0.623 / 0.623 | |

**Economics (cost B, all 330 weeks).**

| Variant | Days skipped | Trades | Weekly | t | Train / validation | PF | Max DD | Profit / DD | Active weeks |
|---|---|---|---|---|---|---|---|---|---|
| BASE (frozen NB-1) | 0 | 1,193 | **$54.51** | 3.54 | $37.00 / $78.57 | 1.32 | $1,784 | **1.59** | 84.5% |
| CA (calibrated abstention) | 220 | 1,030 | $52.98 | 3.49 | $33.27 / $80.07 | 1.36 | $1,784 | 1.55 | 79.3% |
| RAND (random skip) | 184 | 1,055 | $50.73 | 3.54 | $31.99 / $76.48 | 1.34 | $1,766 | 1.49 | 81.3% |
| VOL (quietest opening ranges) | 184 | 1,089 | $51.71 | 3.41 | $30.89 / $80.31 | 1.32 | $1,721 | 1.56 | 79.6% |

BASE reproduces frozen NB-1 exactly (1,193 trades, $54.51/week), so the batch is valid.

**Paired change vs never skipping (NB-1, 1,299 forecast days).**

| | CA | RAND | VOL |
|---|---|---|---|
| Total | −$505 | −$1,249 | −$925 |
| t | −0.26 | −0.67 | −0.69 |

**Prop-account simulator** (321 starts, 1 MNQ; pass / breach / still open %):

| | Builder EOD | Builder strict | Rapid |
|---|---|---|---|
| BASE | 8.7 / 1.6 / 89.7 | 8.4 / 10.3 / 81.3 | 8.4 / 22.4 / 69.2 |
| CA | 6.2 / 0.3 / 93.5 | 6.2 / 7.2 / 86.6 | 6.2 / 18.1 / 75.7 |
| RAND | 8.4 / 0.3 / 91.3 | 8.4 / 5.0 / 86.6 | 8.1 / 19.0 / 72.9 |
| VOL | 6.5 / 2.2 / 91.3 | 6.5 / 7.8 / 85.7 | 6.5 / 19.0 / 74.5 |

| Gate | Criterion | Result |
|---|---|---|
| C0 | Calibrated log-loss < base rate | **pass** (0.6599 < 0.6631) |
| C1 | Profit / DD of CA > BASE, RAND and VOL | **fail** (1.55 < BASE 1.59 and VOL 1.56; > RAND 1.49) |
| C2 | Weekly net > 0 in both halves | pass |
| C3 | Paired change vs BASE, t ≥ 2.0 | **fail** (−0.26) |
| C4 | Active weeks ≥ BASE − 10 points | pass (79.3% vs 84.5%) |

**How to read this:**
- **Calibration alone is not enough.** The probabilities are now honest, but the ranking is weak (AUC 0.55). The
  220 days it skips are on average slightly *profitable* for NB-1 (−$505 in total from skipping them). They are less
  costly to skip than random days, but not worth skipping.
- **Skipping does not reduce drawdown.** CA's max DD is identical to BASE's ($1,784): the worst losing run is on days
  the classifier does not flag.
- **Abstention lowers prop-account pass rates.** Fewer trades means fewer accounts reach the profit target in time
  (Builder EOD pass 6.2% vs 8.7%), with fewer breaches mostly because more accounts stay open.
- Note: CA skipped 220 days against RAND / VOL's 184. q is set on each segment's calibration days, while CA's realised
  rate on the new segment was higher. This does not change the verdict: per skipped day CA cost −$2.29, against
  RAND −$6.79 and VOL −$5.03.

**Result:** FC-2C FAILED (C1, C3). Stress S (C5) was not run. Nothing is re-tuned (classifier, calibration split,
threshold, features).

## 4. Conclusions

- **All three FC-2 directions failed their pre-registered gates.** No new candidate.
- **Trial ledger:** +4 tradable trials (FC-2A LIN and GBM directional rules, FC-2B OTF, FC-2C CA). The total is now
  ≈ 170 on this MNQ dataset.
- **What we now know about information at 10:00 on 1-minute bars:**
  - the *size* of the rest of the day is forecastable from MNQ's own data (R² ≈ 0.2);
  - other markets (equities, rates, volatility, FX, metals, energy) add nothing at this horizon;
  - direction, and whether NB-1 or ORB-T will profit today, are not forecastable, with or without calibration;
  - forecast-size targets do not beat letting ORB-T run.
- **The binding constraint is unchanged.** Frozen NB-1 ($54.51/week, DD $1,784) remains the best development control.
  No result here is evidence of progress toward the $2,000/week target, and none is presented as such.

## 5. Next directions (each needs its own pre-registration)

FC-2 exhausts the obvious public-bar information set at a once-a-day decision. Fundamentally different sources and
designs that remain within the free tier and the operating restrictions:

1. **PRED-2: tick order flow and quote imbalance** (already allowed by PRED-1's information gate; low economic prior).
   It is a genuinely different source: trade-signed volume and level-1 imbalance, which 1-minute trade bars cannot see.
   Free-tier tick data is heavy, so it needs split windows.
2. **Event-conditioned designs**: scheduled releases (FOMC, CPI, NFP; `t1_calendar.py`) as the *unit of decision*
   rather than a filter. This is a different information source: the release surprise, not the price path.
3. **Multi-day horizons**: holding periods of days to weeks, where cross-market and macro effects are documented
   (e.g. time-series momentum), instead of the 10:00 → 15:59 window FC-1 / FC-2 have now covered.
4. **Prospective record of frozen NB-1** (the owner's decision), the only way left to confirm or reject it after the
   spent holdout.

The ON-1 holdout stays unseen. Nothing here is a profitability claim.
