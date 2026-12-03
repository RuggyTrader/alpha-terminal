# ALPHA TERMINAL — NB-1 Priority Research Report (2026-12-02)

SIMULATED historical research only (QuantConnect free tier, MNQ 1-minute, 2019-07 → 2025-08, 330 weeks).
No live orders, no evaluation purchases, no Databento, no OTE. NB-1 was frozen before any of these runs and was not changed.

## 0. Summary
* NB-1 = `X:NOISE@B` (noise-area intraday momentum, 1 MNQ, $0.74/side + 1 tick): **+$54.51/week average**, median $0,
  PF 1.32, max drawdown $1,784, 1,193 trades, train t 2.47, validation t 2.60. Reproduced exactly in XT-7.
* Stress costs (+4 ticks on stops): **+$41.79/week**, t 2.71 — but the 2019–2022 half falls to t 1.61. Cost-sensitive.
* The 60-day window is our research horizon, **not** an MFFU rule (no fixed evaluation time limit; monthly renewal).
  Without the cap, fixed 1 MNQ passes Builder EOD in **81.6%** of 365-day attempts with **4.0%** breach (median 168 days).
* Bigger fixed size raises pass rate inside 60 days but raises breach rate faster. Risk-constrained dynamic sizing was
  worse than fixed 1 MNQ on every plan and horizon. Size is not the lever; NB-1's historical drawdown ($1,784) already
  exceeds the $1,000 loss allowance at 1 contract.
* Feature study: only volatility-regime features (band width σ, move from open, previous-day direction) separated
  outcomes in BOTH halves. No rule added yet — they need a pre-registered single test.
* NB-1 + ORB (ORBB30:10) is NOT complementary: daily correlation 0.58, 80% of NB-1 trades overlap a same-direction ORB
  trade, combined drawdown $5,805, combined Builder strict pass/breach 27.7% / 50.5%.

## 1. Account terms used
* "$25k" is the nominal balance. The usable loss allowance is the **$1,000 maximum loss limit** (trailing from the highest
  end-of-day balance on Builder, from the intraday unrealised peak on Rapid; locks at +$100), plus the $600 soft daily loss
  limit on Builder. Target $1,500. Contract caps: Builder 25k 20 micros, Rapid 25k 30 micros.
* Every sizing rule below computes contracts from the **remaining allowance = balance − current floor**, never from $25k.
* 60-day horizon = research choice. 365-day horizon added on identical weekly start dates.

## 2. Sizing — NB-1 (X:NOISE@B)
Weekly MFFU 25k starts (identical dates for every policy). Cells: pass % / breach % / still open % · median days to pass · avg contracts · % trades skipped (1 contract exceeded the budget).

**60-day horizon**

| Policy | Builder strict (intraday MAE) | Builder EOD | Rapid (intraday trailing) |
|---|---|---|---|
| Fixed 1 MNQ | 8.4 / 10.3 / 81.3 · 49d · 1c · 0% | 8.7 / 1.6 / 89.7 · 49.5d · 1c · 0% | 8.4 / 22.4 / 69.2 · 49d · 1c · 0% |
| Fixed 2 | 25.9 / 42.7 / 31.5 · 30d · 2c · 0% | 28.7 / 34.9 / 36.4 · 31d · 2c · 0% | 16.2 / 67 / 16.8 · 33.5d · 2c · 0% |
| Fixed 3 | 28.3 / 62.9 / 8.7 · 17d · 3c · 0% | 37.1 / 47.4 / 15.6 · 22d · 3c · 0% | 10 / 84.7 / 5.3 · 29.5d · 3c · 0% |
| Fixed 5 | 31.8 / 67.9 / 0.3 · 9d · 5c · 0% | 39.6 / 58.6 / 1.9 · 10d · 5c · 0% | 3.1 / 96.9 / 0 · 39.5d · 5c · 0% |
| Dynamic 10% of allowance | 24.3 / 57 / 18.7 · 15d · 4.41c · 42.6% | 29.3 / 32.1 / 38.6 · 17d · 4.37c · 52% | 1.2 / 82.9 / 15.9 · 27.5d · 4.5c · 49.3% |
| Dynamic 20% | 23.4 / 74.1 / 2.5 · 9d · 6.11c · 24.5% | 31.5 / 53.6 / 15 · 10d · 5.81c · 42% | 1.2 / 96.9 / 1.9 · 30d · 6.99c · 27.3% |
| Dynamic 33% | 20.2 / 78.5 / 1.2 · 4d · 8.4c · 22.8% | 29 / 63.6 / 7.5 · 7d · 8.05c · 40.6% | 0.3 / 99.4 / 0.3 · 51d · 9.55c · 14.6% |
| Dynamic 15% → 30% after +$750 | 23.4 / 66.7 / 10 · 10d · 5.09c · 37.3% | 30.2 / 46.7 / 23.1 · 11d · 4.99c · 46.5% | 1.6 / 90 / 8.4 · 11d · 5.82c · 45% |
| Dynamic 20%, risk floored at 75th-pct stop | 4 / 0 / 96 · 39d · 1.01c · 31.1% | 4 / 0 / 96 · 39d · 1.01c · 31.1% | 2.5 / 0.9 / 96.6 · 43.5d · 1.01c · 48.1% |

**365-day horizon**

| Policy | Builder strict (intraday MAE) | Builder EOD | Rapid (intraday trailing) |
|---|---|---|---|
| Fixed 1 MNQ | 65.3 / 22 / 12.6 · 140d · 1c · 0% | 81.6 / 4 / 14.4 · 168.5d · 1c · 0% | 56.7 / 40.1 / 3.2 · 121d · 1c · 0% |
| Fixed 2 | 45.1 / 54.9 / 0 · 45d · 2c · 0% | 52 / 48 / 0 · 51.5d · 2c · 0% | 25.6 / 74.4 / 0 · 45d · 2c · 0% |
| Fixed 3 | 34.7 / 65.3 / 0 · 22.5d · 3c · 0% | 49.1 / 50.9 / 0 · 29d · 3c · 0% | 14.4 / 85.6 / 0 · 37d · 3c · 0% |
| Fixed 5 | 32.9 / 67.1 / 0 · 10d · 5c · 0% | 41.2 / 58.8 / 0 · 10d · 5c · 0% | 3.6 / 96.4 / 0 · 39.5d · 5c · 0% |
| Dynamic 10% of allowance | 24.9 / 74 / 1.1 · 15d · 4.38c · 47.2% | 31.8 / 50.2 / 18.1 · 18d · 4.24c · 79.2% | 1.8 / 97.1 / 1.1 · 30d · 4.52c · 53.8% |
| Dynamic 20% | 20.2 / 79.8 / 0 · 8d · 6.43c · 20.8% | 30.3 / 63.9 / 5.8 · 10d · 5.73c · 69.3% | 1.4 / 98.6 / 0 · 30d · 7.49c · 28.5% |
| Dynamic 33% | 19.5 / 80.5 / 0 · 3d · 8.79c · 21.3% | 26.7 / 70.8 / 2.5 · 4d · 8.33c · 66.8% | 0.4 / 99.3 / 0.4 · 51d · 10.13c · 30.3% |
| Dynamic 15% → 30% after +$750 | 22 / 78 / 0 · 8d · 5.1c · 36.9% | 30 / 62.1 / 7.9 · 10d · 4.85c · 70.9% | 2.2 / 97.8 / 0 · 14d · 5.87c · 45.3% |
| Dynamic 20%, risk floored at 75th-pct stop | 18.4 / 0 / 81.6 · 87d · 1.03c · 78.4% | 18.4 / 0 / 81.6 · 87d · 1.03c · 78.4% | 10.8 / 0.4 / 88.8 · 72d · 1.02c · 87% |

**Fixed size, whole period (1 account, no resets)**

| Contracts | Avg weekly net | Max drawdown | Worst losing streak | Worst single-trade adverse excursion | Trades ≥ $500 | ≥ $1k | ≥ $2k | ≥ $3k |
|---|---|---|---|---|---|---|---|---|
| 1 | $54.51 | $1,783.66 | 11 | $578.5 | 21 | 1 | 1 | 1 |
| 2 | $109.02 | $3,567.32 | 11 | $1,157 | 96 | 21 | 1 | 1 |
| 3 | $163.53 | $5,350.98 | 11 | $1,735.5 | 162 | 54 | 6 | 1 |
| 5 | $272.55 | $8,918.3 | 11 | $2,892.5 | 235 | 133 | 37 | 11 |

Base (1 MNQ): 1193 trades, 3.62 trades/week, win rate 41.32%, weekly median $0.

## 3. Sizing — Chuk rules (X:CHUK@B), comparison
Weekly MFFU 25k starts (identical dates for every policy). Cells: pass % / breach % / still open % · median days to pass · avg contracts · % trades skipped (1 contract exceeded the budget).

**60-day horizon**

| Policy | Builder strict (intraday MAE) | Builder EOD | Rapid (intraday trailing) |
|---|---|---|---|
| Fixed 1 MNQ | 10.3 / 6.2 / 83.5 · 45d · 1c · 0% | 10.3 / 6.2 / 83.5 · 45d · 1c · 0% | 6.5 / 16.2 / 77.3 · 45d · 1c · 0% |
| Fixed 2 | 23.4 / 30.5 / 46.1 · 31d · 2c · 0% | 27.1 / 22.7 / 50.2 · 30d · 2c · 0% | 14 / 57 / 29 · 38d · 2c · 0% |
| Fixed 3 | 36.1 / 48 / 15.9 · 25d · 3c · 0% | 42.4 / 37.4 / 20.2 · 30.5d · 3c · 0% | 8.4 / 81.6 / 10 · 31d · 3c · 0% |
| Fixed 5 | 39.6 / 55.5 / 5 · 14d · 5c · 0% | 49.5 / 45.5 / 5 · 15d · 5c · 0% | 2.8 / 94.7 / 2.5 · 31d · 5c · 0% |
| Dynamic 10% of allowance | 10.6 / 10.9 / 78.5 · 20d · 4.12c · 34% | 10.6 / 0 / 89.4 · 20d · 4.08c · 35.5% | 0 / 38.6 / 61.4 · Noned · 4.02c · 43% |
| Dynamic 20% | 17.1 / 28 / 54.8 · 15d · 5.35c · 33.6% | 17.1 / 0 / 82.9 · 15d · 5.15c · 38.4% | 0.9 / 66.7 / 32.4 · 43d · 5.25c · 41.3% |
| Dynamic 33% | 21.2 / 54.2 / 24.6 · 4d · 6.64c · 39.2% | 21.5 / 0 / 78.5 · 4d · 5.94c · 50.7% | 0.3 / 89.1 / 10.6 · 53d · 6.35c · 46.8% |
| Dynamic 15% → 30% after +$750 | 16.2 / 19 / 64.8 · 17.5d · 4.76c · 32.8% | 16.2 / 0 / 83.8 · 17.5d · 4.64c · 35.5% | 0.3 / 55.1 / 44.5 · 45d · 4.83c · 41.3% |
| Dynamic 20%, risk floored at 75th-pct stop | 13.7 / 0 / 86.3 · 36.5d · 1.98c · 20.8% | 13.7 / 0 / 86.3 · 36.5d · 1.98c · 20.8% | 6.5 / 7.8 / 85.7 · 49d · 1.69c · 30.8% |

**365-day horizon**

| Policy | Builder strict (intraday MAE) | Builder EOD | Rapid (intraday trailing) |
|---|---|---|---|
| Fixed 1 MNQ | 71.1 / 26.7 / 2.2 · 156d · 1c · 0% | 71.5 / 26.4 / 2.2 · 157d · 1c · 0% | 63.5 / 35.4 / 1.1 · 160d · 1c · 0% |
| Fixed 2 | 61.7 / 38.3 / 0 · 67d · 2c · 0% | 65.3 / 34.7 / 0 · 65d · 2c · 0% | 36.8 / 63.2 / 0 · 65d · 2c · 0% |
| Fixed 3 | 50.9 / 49.1 / 0 · 35d · 3c · 0% | 64.3 / 35.7 / 0 · 42d · 3c · 0% | 15.2 / 84.8 / 0 · 42.5d · 3c · 0% |
| Fixed 5 | 44.8 / 55.2 / 0 · 15d · 5c · 0% | 55.2 / 44.8 / 0 · 17d · 5c · 0% | 5.4 / 94.6 / 0 · 43d · 5c · 0% |
| Dynamic 10% of allowance | 16.2 / 48.7 / 35 · 32d · 3.44c · 65.7% | 16.2 / 0 / 83.8 · 32d · 3.26c · 72% | 0.4 / 65.3 / 34.3 · 94d · 4.12c · 69.4% |
| Dynamic 20% | 20.9 / 68.2 / 10.8 · 29d · 4.92c · 64.1% | 20.9 / 0 / 79.1 · 29d · 4.46c · 81.7% | 1.1 / 92.8 / 6.1 · 43d · 6.35c · 65% |
| Dynamic 33% | 22 / 77.6 / 0.4 · 4d · 6.68c · 53.4% | 22.4 / 0 / 77.6 · 5.5d · 5.46c · 89.2% | 0.4 / 99.3 / 0.4 · 53d · 6.63c · 60.3% |
| Dynamic 15% → 30% after +$750 | 21.3 / 63.5 / 15.2 · 29d · 4.19c · 64.9% | 21.3 / 0 / 78.7 · 29d · 3.85c · 78.5% | 1.1 / 87 / 11.9 · 241d · 5.39c · 70.7% |
| Dynamic 20%, risk floored at 75th-pct stop | 37.2 / 0 / 62.8 · 71d · 1.92c · 70.8% | 37.2 / 0 / 62.8 · 71d · 1.92c · 70.8% | 20.2 / 7.9 / 71.8 · 77d · 1.83c · 77.3% |

**Fixed size, whole period (1 account, no resets)**

| Contracts | Avg weekly net | Max drawdown | Worst losing streak | Worst single-trade adverse excursion | Trades ≥ $500 | ≥ $1k | ≥ $2k | ≥ $3k |
|---|---|---|---|---|---|---|---|---|
| 1 | $44.15 | $2,004.1 | 18 | $399.5 | 15 | 1 | 0 | 0 |
| 2 | $88.3 | $4,008.21 | 18 | $799 | 71 | 15 | 1 | 1 |
| 3 | $132.45 | $6,012.31 | 18 | $1,198.5 | 125 | 41 | 6 | 1 |
| 5 | $220.75 | $10,020.52 | 18 | $1,997.5 | 194 | 108 | 28 | 9 |

Base (1 MNQ): 1832 trades, 5.55 trades/week, win rate 25.55%, weekly median $0.

### Why dynamic sizing failed
* NB-1 has **no resting stop**: exits happen at the :00/:30 checks. Its "initial risk" (distance to the band/VWAP,
  avg 30.7 points) understates real losses — losing trades averaged 55.5 points adverse excursion. Sizing by stop
  distance therefore over-sizes exactly the trades that lose most. Stop-distance sizing is not valid for NB-1.
* "No trade when 1 contract exceeds the budget" freezes accounts after early losses (allowance shrinks, nothing is
  ever affordable again) — this is why many dynamic runs stay "open" for a year with 50–90% of trades skipped.
* The volatility-floored variant (DV) is safe (≈0% breach on Builder) but trades ~1 contract on only ~20% of
  signals, so it rarely reaches the target.
* Conclusion: on this evidence the best evaluation configuration is **fixed 1 MNQ, Builder EOD, no self-imposed deadline**
  (81.6% pass / 4.0% breach over 365 days; median 168 days ≈ 24 weeks). Average +$54.51/week means ≈ 27.5 weeks to
  $1,500 on average — slow, and each month costs an evaluation renewal.

## 4. NB-1 feature study (predictive value before rules)
Terciles fixed on the train half (2019-07 → 2022-12); the same cut-offs applied to validation (2023-01 → 2025-08).
Cells: trades / average net per trade ($, 1 MNQ). Measured at the signal bar with information available then.

| Feature | Tercile 1 train | T1 val | Tercile 2 train | T2 val | Tercile 3 train | T3 val | Consistent? |
|---|---|---|---|---|---|---|---|
| Band width σ (%) | –0.394: 231 / $3.19 | 219 / $9.99 | 0.394–0.646: 231 / $5.09 | 188 / $22.56 | 0.646–: 232 / $22.22 | 92 / $48.82 | YES — monotonic both halves |
| Move from open in trade direction (bp) | –64.47: 231 / $3.25 | 233 / $20.81 | 64.47–101.12: 231 / $6.7 | 178 / $12.95 | 101.12–: 232 / $20.56 | 88 / $42.82 | Partly — top tercile best in both |
| 20-day avg daily range (%) | –1.393: 231 / $2.92 | 304 / $19.81 | 1.393–2.071: 231 / $14.18 | 156 / $15.43 | 2.071–: 232 / $13.44 | 39 / $63.89 | No — low tercile weak only in train |
| Breakout displacement beyond band (σ units) | –0.158: 231 / $4.48 | 156 / $39.58 | 0.158–0.515: 231 / $2.63 | 163 / $16.27 | 0.515–: 232 / $23.38 | 180 / $11.64 | No — reverses in validation |
| Distance from VWAP in trade direction (bp) | –30.2: 231 / $6.9 | 215 / $11.97 | 30.2–58.46: 231 / $-2.87 | 189 / $34.44 | 58.46–: 232 / $26.45 | 95 / $19.37 | No |
| Time of day (minute, NY) | –630: 199 / $11.19 | 147 / $19.55 | 630–750: 236 / $-3.85 | 174 / $19.28 | 750–: 259 / $22.2 | 178 / $26.36 | Weak — midday worst in train only |
| Overnight gap in trade direction (bp) | –5.43: 230 / $3.98 | 183 / $24.88 | 5.43–59.57: 232 / $9.81 | 198 / $14.57 | 59.57–: 232 / $16.71 | 118 / $29.52 | No |
| 30-min opening direction agrees (0 = no, 1 = yes) | 0: 138 / $12.24 | 101 / $16.82 | 1: 556 / $9.67 | 398 / $23.17 | — | — | No — flips between halves |
| Previous session moved in trade direction (0 = no, 1 = yes) | 0: 345 / $14.48 | 248 / $30.58 | 1: 349 / $5.94 | 251 / $13.3 | — | — | YES — "against yesterday" better in both |

Reading: NB-1 earns most in high-volatility regimes (wide noise band) — the lowest-σ tercile is near breakeven in both
halves ($3.19 and $9.99 per trade). This matches the source papers (momentum after abnormal moves). Nine features were
examined, so one or two "consistent" results are expected by chance; nothing is adopted. Next step: one pre-registered
test (skip the lowest-σ tercile, cut-off fixed from train) on the same data, then prospective paper tracking.

### MFE / MAE and stop efficiency (1 MNQ, points)
* Winners: MFE 120.55, MAE 19.93. Losers: MFE 30.47, MAE 55.53. Average initial risk 30.67 pts.
* 50.7% of losing trades were at least 1× initial risk in profit before closing at a loss.
* Losers' adverse excursion (55.5) is 1.8× the initial-risk distance: the 30-minute check exit lets losses run past the band.
  These are the two improvement areas to study (profit protection, intrabar loss limit) — as separate variants, never as
  edits to NB-1. The protective-stop variant tested earlier (NOISE:S) was worse (+$39.08/week @B), so a naive stop is not the fix.

## 5. NB-1 vs ORB compatibility (one chronological account, 1 MNQ each)
* ORB leg (X:ORBB30:10@B): +$54.22/week, weekly median $52.33, PF 1.14, max DD $6,387.12, 1568 trades.
* NB-1 traded on 799 days, ORB on 1568; both on 796 days. Daily P&L correlation **0.583**.
* 79.7% of NB-1 trades overlap an open ORB trade in the same direction (same bet twice).
* Days both lost: 278. Days only NB-1 won (no ORB trade): 0. Days only ORB won: 281.
* Combined net $35,883 (≈ +$108.74/week), combined max drawdown **$5,805.24**, expectancy $13/trade.
* Combined 60-day evaluation (pass / breach / open): Builder strict 27.7 / 50.5 / 21.8;
  EOD 31.2 / 46.1 / 22.7; Rapid 16.8 / 67.6 / 15.6.
* Verdict: not complementary. ORB adds the same directional exposure plus its own $6.4k drawdown. ORB stays a separate
  secondary candidate; it is not combined with NB-1.

## 6. Validation status and multiple testing
* NB-1 frozen (source SHA-256 fbba7f98…, enforced by test). All work above ran as separate research items.
* Trials so far on this MNQ data ≈ 115 (AMD v1 49, AMD v2 ~45, ORB 6, noise family 7, plus 10 queued AMD context tests).
  Crude Bonferroni on NB-1's full-period t 3.54 gives p ≈ 0.05 — borderline. The noise family came from published work,
  which argues for fewer effective trials, but the honest status is: promising, not proven.
* No unused historical data remains (2025-09+ was inspected earlier). The next evidence must be **prospective paper
  tracking** with the frozen rules, realistic and stress costs, and the same lookahead protections.
* Single-trade dependence: 2025-04-09 (+$3,629) is 20% of total net; without it ≈ +$43.5/week.

## 7. AMD
* Visual audit (C03 strict 5m, old v1 model) completed: 50 schematic charts (15 wins, 15 losses, 20 rejections) in
  ALPHA_TERMINAL_AMD_C03_visual_audit_50_examples.pdf. Population: 240 wins, 1,132 losses, 19,154 rejected setups;
  84% of rejections = price returned to the leg origin before reaching −2.
* Noise context hypotheses H1–H5 implemented as AMD-only modifiers (nbO/nbI, nbV, tsg1/tsg2, trN) with causal tests;
  6 runs (CTX-1…6) queued now. The AMD scalp (V+tfB+cf+S, +$16.90/week, t 1.16) still has no predictive entry signal,
  so no further AMD optimisation until one appears. The STDV overlap (cf) candidate is preserved unchanged.
* Labeling study still needs your answers in QuantConnect project 40331732.

## 8. Next
1. CTX-1…6 results (AMD + noise context), then ES2 and V2-EX2 (already queued).
2. One pre-registered NB-1 regime test (low-σ tercile skip) — reported against the frozen control, counted as a trial.
3. Prospective paper-tracking plan for NB-1 (frozen rules, daily log, no live connection).

## 9. Update — research batch R2 and sizing (2026-12-02 evening)
* NB-1 pre-registered filters did not beat the frozen control (+$54.51/week): σ gate +$36.84/week (PF 1.25), against-yesterday
  +$38.12/week (PF 1.46, DD $2,028). NB-1 stays unchanged.
* Complementary candidates tested: end-of-day momentum (Gao 2018 −$29.17/week; Baltussen 2021 −$12.73/week, validation
  −$52.94), overnight-gap fade (−$2.91/week, uncorrelated with NB-1 at −0.02 but no edge). None qualifies.
* ORB: the wide-range skip (ORBB30:10:W) cut max DD from $6,387 to $4,531 and the worst losing streak from 16 to 8 at
  +$48.70/week (median +$41.58), PF 1.14, t 2.19 — better, still below acceptance. ORB + NB-1 (unfiltered) correlation 0.58.
* Sizing (see ALPHA_TERMINAL_NB1_contract_size_study_2026-12-02.md): 1 MNQ fixed is optimal on all three plans; best plan
  Tradeify Miami V2 (pass 68.9 %, breach 1.5 % [0–4.5], expired 29.5 %, +$688.63 per attempt after fee), subject to Tradeify's
  written answer on bot ownership. MFFU Builder fails NB-1 on its 7-day inactivity rule.
