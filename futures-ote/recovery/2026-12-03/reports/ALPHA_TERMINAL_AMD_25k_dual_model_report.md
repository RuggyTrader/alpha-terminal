# ALPHA TERMINAL — AMD strategy on a $25,000 account: sizing, funded-account limits, scalp vs extended models

SIMULATED research only (QuantConnect MNQ 1-minute, May 2019 → Aug 2025, 330 weeks). No live orders, no purchases.
All weekly averages include no-trade weeks. "% of $25k" = average weekly net / $25,000.

## 1. What a $25k funded evaluation actually allows (MyFundedFutures, verified 2026-12-01 on help.myfundedfutures.com)
* 25k evaluations (Rapid / Flex / Builder): profit target **$1,500**, maximum loss limit **$1,000** (end-of-day trailing),
  max 2–3 minis / **20–30 micros**, 50% consistency rule during the evaluation; Builder adds a $600 soft daily pause.
* So the risk capital is **$1,000, not $25,000**. The best 1-contract AMD configuration had a **$4,810 maximum drawdown**
  over 2019–2025 — it would have breached a 25k evaluation even at one micro contract.

## 2. Risk-based sizing on the $25k balance (whole contracts, fixed % of $25k per trade, max 30 micros)
| configuration | risk / trade | avg contracts | net $ | avg/wk $ | % of $25k / wk | median/wk $ | PF | max DD $ | DD % of $25k | train avg/wk | val avg/wk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C03 target STDV 0.5 | 1 contract | 1 | +4,010 | +12.15 | 0.05% | -27.91 | 1.13 | 4,810 | 19% | +18.92 | +2.86 |
| C03 target STDV 0.5 | 0.5% ($125) | 8.7 | -5,866 | -17.78 | -0.07% | -245.23 | 0.96 | 29,116 | 116% | +47.13 | -106.96 |
| C03 target STDV 0.5 | 1% ($250) | 15.6 | +1,047 | +3.17 | 0.01% | -470.90 | 1.00 | 52,913 | 212% | +123.96 | -162.81 |
| C03 target STDV 0.5 | 2% ($500) | 22.9 | +35,490 | +107.55 | 0.43% | -653.81 | 1.07 | 82,223 | 329% | +334.60 | -204.45 |
| C03 target STDV 0.5, stress costs | 1% | 15.6 | -40,763 | -123.52 | -0.49% | -566.00 | 0.88 | 68,814 | 275% | -9.44 | -280.29 |
| C03 target external liquidity | 0.5% | 8.7 | -16,007 | -48.50 | -0.19% | -144.75 | 0.89 | 23,092 | 92% | -18.58 | -89.62 |
| C03 target external liquidity | 1% | 15.5 | -20,869 | -63.24 | -0.25% | -286.30 | 0.93 | 37,286 | 149% | -8.59 | -138.33 |
| C03 target external liquidity | 2% | 22.8 | -12,427 | -37.66 | -0.15% | -426.60 | 0.97 | 60,278 | 241% | +75.27 | -192.82 |
| C03 target external liquidity, stress | 1% | 15.5 | -62,282 | -188.73 | -0.76% | -388.25 | 0.80 | 76,602 | 306% | -141.16 | -254.10 |

**Finding:** risk-based sizing makes things worse, not better. Fixed-risk sizing puts the most contracts on the
tightest-stop trades, which are exactly the trades where costs are largest relative to risk, so expectancy per trade
falls and drawdowns become 1–3× the whole account. Every sized version would have blown a $25k evaluation (and the
account itself) many times. Bigger size cannot create profit from a strategy whose edge is ≈ 0 after costs.

## 3. Stage A — why weekly profit is insufficient (trade-level diagnostics, 1 contract, baseline costs)
Diagnostic labels are computed after each trade closes and are never used for decisions.

| | C03 target STDV 0 | C03 target STDV 0.5 | C03 target external liquidity |
|---|---|---|---|
| trades / win % | 1,369 / 17.5% | 1,371 / 15.1% | 1,381 / 20.6% |
| avg risk (points / $ per contract) | 12.7 / $25 | 12.9 / $26 | 13.1 / $26 |
| gross / net expectancy per trade | +$3.59 / +$2.11 | +$4.41 / +$2.93 | +$3.97 / +$2.49 |
| trades whose best move reached ≥ 1R | 56% | 55% | 55% |
| … ≥ 2R / ≥ 3R / ≥ 5R | 34% / 23% / 10.5% | 35% / 25% / 13.6% | 33% / 22% / 8.6% |
| losers that were first ≥ 1R / ≥ 2R in profit | 511 / 252 of 1,129 | 546 / 286 of 1,164 | 470 / 214 of 1,096 |
| target exits where price ran ≥ 1R / ≥ 3R further within 2 h | 187 / 100 of 240 | 154 / 88 of 207 | 218 / 126 of 285 |
| avg hold winners / losers (minutes) | 136 / 35 | 194 / 44 | 107 / 33 |
| largest win / loss | +$1,073 / -$532 | +$1,360 / -$532 | +$1,549 / -$532 |
| wins ≥ $250 / ≥ $500 / ≥ $1,000 (1 contract) | 26 / 2 / 1 | 40 / 7 / 1 | 17 / 3 / 1 |
| worst losing streak | 29 | 29 | 22 |
| longest time without a new equity high | 96 weeks | 96 weeks | 141 weeks |
| avg weekly / median weekly | +$8.74 / -$24.96 | +$12.15 / -$27.91 | +$10.44 / -$15.19 |

**Diagnosis.**
1. **Entry quality is the binding problem, not exits.** With a stop at -1R, a price path with no directional edge
   reaches +kR before -1R with probability 1/(1+k): 50% for 1R, 33% for 2R, 25% for 3R, 17% for 5R. The AMD entries
   reach 1R / 2R / 3R / 5R in 55% / 33–35% / 22–25% / 9–14% of trades — almost exactly the no-edge curve. Any
   combination of stop, target, break-even or trailing applied to such entries has ≈ zero expectancy before costs, and
   costs (~$2 per round trip on a $26 risk ≈ 0.08R) make it negative. This is why every exit variant moved results by
   only a few dollars per week and why sizing up multiplied losses.
2. Exits do leave money on the table in single trades (many target exits keep running; many losers were in profit
   first), but because the entries are directionless, holding longer or exiting sooner just trades one set of
   outcomes for another of equal expected value — the D4/D5 exit experiments confirm this.
3. Profit is regime-dependent: 2022 Q1 and 2025 Q2 produce most of the gain; 2023 and 2024 lose in most quarters.
4. Filtering is not the problem: loosening the AMD definition (any liquidity) doubled trades and made results worse;
   the stricter accumulation requirement is the only filter that clearly helped.
5. Extended winners exist but are rare: on one contract only 1–7 trades in 6.3 years made ≥ $500, and none ≥ $2,000.
   $1,000–$3,000 single wins on a 25k account would need 10–30 micros, which would also turn the -$26 average loss into
   -$260 to -$780 and breach the $1,000 maximum loss limit within a few losing trades.

## 4. Stage C/D/F — scalping model, extended-distribution model, and both on one shared account (1 contract)
Pre-registered classification (fixed before results): at order time, **extended (X)** if the nearest untaken external
liquidity (HTF swing / session / previous-day high-low) is ≥ 3R away AND the manipulation leg is ≥ 1.5 HTF ATR;
management X = break-even at 50% of the way to target + recursive AMD/STDV trailing (new cycle's milestones, target may
extend to its -2.5). **Scalp (S)** if the nearest internal 1-minute swing (or else the nearest opposing PD array) is
≥ 1.5R away; S has no break-even or trailing. Combined (SX): X first, else S, else no trade; one position at a time on
one account (no duplicated or conflicting exposure, one order per setup). Entry for all: strict AMD → STDV -2..-2.5
(5-minute anchor) → new 1-minute FVG/IFVG/OB/RB, limit at its boundary, stop beyond the extreme.

| model | trades | net $ | avg/wk $ | % of $25k | median/wk $ | PF | max DD $ | win % | avg win / loss $ | gross / net exp $ | weekly t | train avg/wk | val avg/wk | worst streak | wins ≥ $500 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Scalp only (dmS) | 1,388 | +1,890.76 | +5.73 | 0.02% | -12.39 | 1.07 | 1,913.90 | 29.4 | 68.53 / -26.60 | +2.84 / +1.36 | 0.79 | +12.31 | -3.32 | 15 | 1 |
| Extended only (dmX) | 1,303 | -1,468.44 | -4.45 | -0.02% | -30.93 | 0.94 | 4,636.78 | 16.5 | 109.15 / -22.92 | +0.35 / -1.13 | -0.63 | +2.41 | -13.88 | 39 | 1 |
| Combined, shared account (dmSX) | 1,377 (X 1,300, S 77) | -1,515.96 | -4.59 | -0.02% | -30.94 | 0.94 | 4,756.56 | 17.3 | 102.79 / -22.81 | +0.38 / -1.10 | -0.65 | +1.54 | -13.02 | 36 | 1 |

By year — scalp: 2019 -504, 2020 +176, 2021 -475, **2022 +3,155**, 2023 -817, 2024 +78, 2025 +278; extended: 2022
+2,142 and 2025 +1,080, every other year negative.
* The scalp model has the lowest drawdown so far ($1,914) and the most even year profile, but validation is still
  slightly negative and its weekly t (0.79) is far from significant.
* The extended model loses: break-even exits fire 143 times and 121 of those trades then ran ≥ 1R further; the
  recursive trailing does not rescue directionless entries. With a tight structural stop, a ≥ 3R external target is
  almost always available, so the classifier sent 94% of setups to X — the classification rule does not separate
  setup quality, it separates nothing.
* Combined = extended (it takes almost every setup first) and therefore also loses.

## 4b. Management attribution and 15-minute variants (DM2, DM3)
| model | trades | net $ | avg/wk $ | median/wk $ | PF | max DD $ | win % | gross / net exp $ | weekly t | train avg/wk | val avg/wk | break-even exits (then ran ≥ 1R) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Scalp + break-even at 50% (dmS+beS) | 1,398 | -879.54 | -2.67 | -15.92 | 0.96 | 2,541.50 | 21.5 | +0.85 / -0.63 | -0.41 | +4.60 | -12.65 | 297 (253) |
| Extended, no break-even (dmX+noBeX) | 1,303 | -1,070.44 | -3.24 | -28.71 | 0.96 | 4,841.28 | 18.7 | +0.66 / -0.82 | -0.42 | +1.01 | -9.09 | 2 (1) |
| Extended, no trailing (dmX+trXno) | 1,302 | -1,152.46 | -3.49 | -30.94 | 0.96 | 4,902.76 | 14.1 | +0.59 / -0.89 | -0.44 | +3.74 | -13.43 | 177 (141) |
| Extended on 15-minute anchors, any liquidity (C10+liq+dmX) | 1,010 | +652.20 | +1.98 | -36.22 | 1.03 | 3,606.50 | 12.9 | +2.13 / +0.65 | 0.20 | +13.56 | -13.94 | 66 (53) |
| Combined, 5m setup inside 15m zone (C11+dmSX) | 685 | -1,238.30 | -3.75 | -13.47 | 0.91 | 2,777.36 | 16.1 | -0.33 / -1.81 | -0.70 | -1.40 | -6.99 | 69 (58) |
| Combined under stress costs (dmSX@S) | 1,377 | -4,215.50 | -12.77 | -37.00 | 0.85 | 6,032.00 | 17.1 | -0.06 / -3.06 | -1.80 | -6.72 | -21.09 | 145 (122) |

* Break-even turns the scalp model from +$5.73 to -$2.67 per week: 297 break-even exits, 253 of which then ran ≥ 1R.
  Your 50% break-even rule hurts on these entries.
* For the extended model, removing break-even or trailing changes little (-$3.2 to -$4.5 per week); the losses come
  from the entries, as the Stage A diagnosis predicted. 15-minute anchoring gives the largest single winners (38 trades
  ≥ $250, 4 ≥ $500, 1 ≥ $1,000 on one contract) but loses $13.94 per week in validation.
* Total AMD configurations tested so far: 49 (all reported). None meets the acceptance criteria.

## 4c. Tick CVD test (AMD-CVD1) — RESULT, 2026-12-02 02:52 UTC
Genuine MNQ ticks, 2019-07-15 → 2020-06-30 (51 weeks, 402,341 one-minute bars built from ticks), 1 contract, baseline
costs. AMD v1 entry logic (C03/C04), so the 16:10 New York flatten that MFFU requires is NOT applied in this run (v2 applies it).
Buyer/seller split is inferred from bid/ask per trade (the data has no exchange aggressor flag).

| Config | Trades | Net | Avg / week | Median / week | PF | Win % | Max DD | Avg win | Avg loss |
|---|---|---|---|---|---|---|---|---|---|
| C03+liq+tS05 — no CVD filter | 439 | −$3,806 | **−$74.63** | −$66.88 | 0.51 | 11.2 | $3,967 | $81.68 | −$20.02 |
| C04 — CVD divergence, swing-anchored | 11 | −$8.78 | −$0.17 | $0 | 0.94 | 18.2 | $678 | $68.52 | −$16.20 |
| C04 + session-anchored CVD | 11 | −$8.78 | −$0.17 | $0 | 0.94 | 18.2 | $678 | $68.52 | −$16.20 |
| C04 + volume-normalised CVD | 0 | — | — | — | — | — | — | — | — |

Divergence tags on the 439 unfiltered trades: tick-CVD divergence present on 7 trades (−$30.86), swing/session CVD on 8
(−$34.84), rolling CVD on 75 (−$468.50). No CVD tag separates winners from losers.

What it means:
* The v1 CVD filter (regular divergence, measured from the manipulation extreme) removes 97% of trades and leaves an
  11-trade sample that is still slightly negative. That is no evidence of an edge, and the sample is far too small to
  judge. This was the *regular* divergence definition; the hidden divergence from your Nov 25 example is tested in v2
  (V2-01 to V2-03, running now).
* The unfiltered baseline loses $74.63 per week on tick-built bars in this window. Most of that window (incl. the
  2020 Q1 crash, −$2,029) is the hardest part of the sample; the minute-data run over the whole 2019–2025 period was
  +$12.15 per week. MFE profile again looks like a random walk: 31% of trades reach 2R (134 of 439), while the take-profit (STDV 0.5) is
  hit on only 11%.
* No trade earned $250 or more (largest win $245.52), so the $1,000–$3,000 winners do not appear with v1 on 1 contract.
* Conclusion for v1: CVD as implemented does not rescue the entries. v2 (hidden divergence, structural stops, 5m+15m
  confluence, MFFU flat, evaluation simulation) is the current test.

## 5. Where this leaves the objective ($125–$3,000 per week on $25k)
* Measured, not assumed: the best 1-contract variants earn about **+$6 to +$12 per week (0.02–0.05% of $25k)** with a
  negative median week, weekly t ≈ 0.8–1.2 and validation at or below zero. Against the benchmarks ($125 = 0.5% per
  week and up) the strategy is 10–20× short **and** its edge is not statistically distinguishable from zero.
* More contracts cannot close that gap: sized versions either lose or make money only with drawdowns of 1–3× the
  whole account, and a 25k evaluation allows only $1,000 of loss.
* Stage G (sizing), H (independent validation) and I (funded-evaluation simulation) are therefore **not started**, as
  the spec requires positive, validated expectancy first.

## 6. Next research batches (in progress / queued, results will be appended)
1. DM2 — scalp with break-even, extended without trailing / without break-even (management attribution).
2. DM3 — extended on 15-minute anchoring, combined with 15-minute confluence, combined under stress costs.
3. The one component not yet tested at scale is **genuine tick CVD divergence** (the pipeline works: 2-week check in
   July 2019 produced trades with all five CVD variants). Because the entries currently behave like a random walk, the
   question is whether CVD divergence separates the 33% of entries that run ≥ 2R from the rest. Planned: tick runs on
   two untouched windows (one in 2023, one in 2024) comparing the same setups with vs without divergence, measured by
   the MFE curve (does P(≥ 2R) rise clearly above 33%?), before any further strategy building.
4. If CVD does not lift the MFE curve, the honest conclusion is that this AMD/STDV/PD-array rule set has no reliable
   edge on MNQ 1-minute data after costs, and further parameter variation would only be curve-fitting.
