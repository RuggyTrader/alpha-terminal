# ALPHA TERMINAL — AMD + STDV + PD-array strategy: historical candle backtests (MNQ 1-minute)

SIMULATED. QuantConnect US Futures MNQ 1-minute trade bars, individual contracts, raw prices, roll-safe front contract.
Development period 2019-05-07 → 2025-08-31 (330 weeks, 3,240,355 bars). Train = 2019-05 → 2022-12 (191 weeks),
validation = 2023-01 → 2025-08 (139 weeks). 1 MNQ contract. Baseline costs: $0.74/side commission, 1 tick slippage on
stops/forced exits, limit orders fill only if price trades 1 tick through, adverse-first intrabar path.
Weekly figures include no-trade weeks. Weekly % uses a $50,000 reference account (MFFU 50k size) for scale only.
No CVD in these runs (candle data only; CVD needs tick samples). Every configuration is reported, including failures.

## Batch D1 (bundle 2ab209b8, strict AMD = accumulation box must be the swept liquidity, 5-minute anchoring, zone P -2..-2.5, target STDV 0)

| config | trades | net $ | avg/wk $ | avg/wk % | median/wk $ | PF | max DD $ | win % | trades/wk | avg win / loss $ | gross exp $ | net exp $ | commission $ | slippage $ | weekly t | train avg/wk (PF, n) | val avg/wk (PF, n) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C01 AMD+STDV, reaction (rejection close) | 1,761 | -7,579.78 | -22.97 | -0.046 | -34.94 | 0.77 | 7,989.52 | 12.7 | 5.34 | 111.49 / -21.18 | -2.82 | -4.30 | 2,606.28 | 768.50 | -2.62 | -8.15 (0.90, 977) | -43.33 (0.64, 784) |
| **C03 AMD+STDV+PD array (new 1m array after touch)** | 1,369 | **+2,884.88** | **+8.74** | +0.017 | -24.96 | **1.10** | 4,599.44 | 17.5 | 4.15 | 132.53 / -25.62 | +3.59 | +2.11 | 2,026.12 | 564.50 | 0.97 | **+18.67 (1.23, 803)** | **-4.89 (0.95, 566)** |
| C07 immediate entry at -2 | 1,476 | -12,561.48 | -38.07 | -0.076 | -50.92 | 0.81 | 13,675.80 | 25.1 | 4.47 | 144.45 / -59.68 | -7.03 | -8.51 | 2,184.48 | 554.00 | -3.28 | -32.93 (0.82, 844) | -45.12 (0.80, 632) |
| C08 reaction: rejection + 1m structure shift | 437 | -1,527.76 | -4.63 | -0.009 | 0.00 | 0.90 | 3,154.08 | 34.6 | 1.32 | 95.40 / -55.71 | -2.02 | -3.50 | 646.76 | 143.00 | -0.75 | -6.28 (0.87, 244) | -2.36 (0.95, 193) |
| C0D adaptive (immediate if external liquidity in zone, else C) | 1,406 | -11,740.38 | -35.58 | -0.071 | -51.69 | 0.79 | 12,852.52 | 22.2 | 4.26 | 141.41 / -51.06 | -6.87 | -8.35 | 2,080.88 | 547.50 | -3.15 | -32.63 (0.80, 812) | -39.62 (0.78, 594) |

By year (net $): C01 2019 -995, 2020 -315, 2021 -799, 2022 +551, 2023 -2,761, 2024 -1,563, 2025 -1,698 ·
C03 2019 -398, 2020 -332, 2021 +613, **2022 +3,682**, 2023 -1,605, 2024 -855, 2025 +1,779 ·
C07 every year negative · C08 2022 +108, 2025 +811, others negative · C0D every year negative.
Best / worst week: C01 +650 / -1,429; C03 +852 / -700; C07 +884 / -827; C08 +963 / -385; C0D +729 / -656.

C03 breakdowns (whole period, trades / net $): PD array — IFVG 412 / +3,667, FVG 341 / +936, order block 251 / -868,
rejection block 365 / -850. Session — Asia 156 / +1,100, London 286 / +444, NY AM 277 / +71, NY PM 128 / +328, other
522 / +941; opening hour 423 / -1,042 vs rest 946 / +3,927. Long +1,611, short +1,274. Exits: 240 targets +31,807,
1,129 stops -28,922.
C01 session breakdown: Asia +276, London +238, NY AM -2,064, NY PM -1,323, other -4,707.
Immediate entries (C07, and the A-part of C0D: 1,021 trades / -10,933) are the worst component.

**D1 verdict:** no configuration passes. C03 is the only one with positive expectancy before and after costs over the
whole period, but its validation period is negative, weekly t = 0.97 (< 2), and 2022 alone exceeds the total profit.
Component evidence: waiting for a new PD array after the zone touch (C03) beats both an immediate entry at the STDV
level (C07) and a rejection-close entry (C01). The IFVG result is a post-hoc observation over the whole period and must
be tested as a new hypothesis on its own train/validation split before being trusted.

## Batch D2 (bundle ea6c771f; `liq` = any swept liquidity pool qualifies, accumulation box not required; otherwise as D1)
Payload too large for the free-tier log, so the per-session / PD-array breakdowns were dropped for this batch.

| config | trades | net $ | avg/wk $ | median/wk $ | PF | max DD $ | win % | trades/wk | avg win / loss $ | gross exp $ | net exp $ | commission $ | slippage $ | weekly t | train avg/wk (PF, n) | val avg/wk (PF, n) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C01+liq | 3,626 | -11,773.98 | -35.68 | -47.35 | 0.82 | 13,538.86 | 13.6 | 10.99 | 111.10 / -21.24 | -1.77 | -3.25 | 5,366.48 | 1,566.50 | -2.78 | -4.07 (0.98, 2,087) | -79.11 (0.66, 1,539) |
| C03+liq | 2,821 | -1,246.08 | -3.78 | -39.77 | 0.98 | 6,838.96 | 16.7 | 8.55 | 125.86 / -25.76 | +1.04 | -0.44 | 4,175.08 | 1,175.00 | -0.31 | +11.53 (1.07, 1,673) | -24.81 (0.87, 1,148) |
| C07+liq | 2,102 | -13,529.96 | -41.00 | -37.60 | 0.87 | 15,792.34 | 26.2 | 6.37 | 168.43 / -68.41 | -4.96 | -6.44 | 3,110.96 | 776.50 | -2.23 | -14.79 (0.95, 1,165) | -77.02 (0.79, 937) |
| C08+liq | 846 | -6,418.08 | -19.45 | -13.96 | 0.80 | 7,423.42 | 34.0 | 2.56 | 90.55 / -58.24 | -6.11 | -7.59 | 1,252.08 | 279.00 | -2.37 | -20.95 (0.78, 494) | -17.39 (0.83, 352) |
| C0D+liq | 2,174 | -14,619.52 | -44.30 | -62.12 | 0.84 | 15,540.48 | 23.0 | 6.59 | 157.64 / -55.69 | -5.24 | -6.72 | 3,217.52 | 838.00 | -2.74 | -33.71 (0.87, 1,231) | -58.85 (0.82, 943) |

By year (net $): C03+liq 2019 -983, 2020 -1,563, 2021 -51, **2022 +4,798**, 2023 -2,376, 2024 -2,465, 2025 +1,393.
**D2 verdict:** dropping the accumulation requirement doubles the trade count and makes every model worse
(C03 +8.74 → -3.78 per week). The accumulation box is a useful component; all D2 configurations fail.

## Batch D3 (bundle ea6c771f): anchoring timeframe, combined confluence, zones

| config | trades | net $ | avg/wk $ | median/wk $ | PF | max DD $ | win % | trades/wk | avg win / loss $ | gross exp $ | net exp $ | weekly t | train avg/wk (PF, n) | val avg/wk (PF, n) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C10 15-minute anchoring (strict AMD) | 588 | -2,968.24 | -8.99 | -18.47 | 0.83 | 4,632.84 | 11.2 | 1.78 | 214.31 / -32.78 | -3.57 | -5.05 | -1.17 | -7.37 (0.84, 328) | -11.23 (0.82, 260) |
| C10+liq 15-minute, any liquidity | 1,098 | +267.46 | +0.81 | -41.46 | 1.01 | 3,646.62 | 12.0 | 3.33 | 227.89 / -30.86 | +1.72 | +0.24 | 0.07 | +14.95 (1.19, 612) | -18.62 (0.83, 486) |
| C11 5-minute setup inside a 15-minute zone | 679 | +890.58 | +2.70 | -14.98 | 1.06 | 3,177.70 | 16.2 | 2.06 | 154.87 / -28.38 | +2.79 | +1.31 | 0.41 | +9.55 (1.22, 405) | -6.71 (0.88, 274) |
| C03+liq zone E (-1..-1.5) | 5,326 | -9,154.48 | -27.74 | -50.69 | 0.90 | 9,540.46 | 21.0 | 16.14 | 77.14 / -22.72 | -0.24 | -1.72 | -2.06 | -8.42 (0.97, 3,093) | -54.28 (0.82, 2,233) |
| C03+liq zone D (-4..-4.75) | 1,009 | -1,373.82 | -4.16 | -30.95 | 0.95 | 4,794.66 | 12.6 | 3.06 | 198.24 / -30.10 | +0.12 | -1.36 | -0.43 | -9.96 (0.86, 565) | +3.80 (1.04, 444) |

By year (net $): C11 2022 +3,246 (all other years together -2,355); C10+liq 2022 +2,401; C03+liq+zD 2023 +547, 2024 +1,279.
**D3 verdict:** none passes. 15-minute anchoring alone is worse than 5-minute; requiring the 5-minute setup to sit
inside a 15-minute zone lowers trade count and drawdown but its validation is still negative. Zone E (-1..-1.5) is
clearly harmful; zone D is roughly break-even before costs. The recurring pattern: positive train results come almost
entirely from 2022, and 2023-2025 is negative.

## Batch D4 (bundle ea6c771f): target selection on the strict C03 model (base target = STDV 0, +8.74/wk)

| config | trades | net $ | avg/wk $ | median/wk $ | PF | max DD $ | win % | avg win / loss $ | gross exp $ | net exp $ | weekly t | train avg/wk (PF, t) | val avg/wk (PF, t) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C03 target STDV 0.5 (tS05) | 1,371 | +4,010.42 | **+12.15** | -27.91 | 1.13 | 4,809.94 | 15.1 | 166.35 / -26.14 | +4.41 | +2.93 | 1.14 | +18.92 (1.22, 1.43) | +2.86 (1.03, 0.16) |
| C03 target external liquidity (tE) | 1,381 | +3,445.12 | **+10.44** | -15.19 | 1.12 | 3,299.80 | 20.6 | 112.73 / -26.17 | +3.97 | +2.49 | 1.24 | +15.87 (1.20, 1.50) | +2.98 (1.03, 0.22) |
| C03 target internal 1m swing (tI) | 1,391 | +803.32 | +2.43 | -13.20 | 1.03 | 2,082.54 | 32.4 | 56.80 / -26.40 | +2.06 | +0.58 | 0.37 | +5.31 (1.08) | -1.52 (0.98) |
| C03 target opposing PD array (tP) | 1,423 | +131.46 | +0.40 | -7.40 | 1.01 | 2,203.60 | 43.7 | 35.57 / -27.45 | +1.57 | +0.09 | 0.07 | +5.55 (1.09) | -6.67 (0.91) |

By year: tS05 2022 +3,415, 2025 +3,666, 2023 -1,993, 2024 -1,276 · tE 2022 +3,492, 2025 +2,746, 2023 -1,587, 2024 -745.
PD array (tE): IFVG 414 / +5,144, FVG 350 / +275, OB 252 / -904, RB 365 / -1,069. NY PM is negative in every target variant.

## Batch D5 (bundle ea6c771f): stop buffer, break-even, recursive AMD trailing on strict C03

| config | trades | net $ | avg/wk $ | median/wk $ | PF | max DD $ | win % | weekly t | train avg/wk (PF) | val avg/wk (PF) |
|---|---|---|---|---|---|---|---|---|---|---|
| C03 break-even at 50% of target (be) | 1,371 | +2,011.42 | +6.10 | -26.87 | 1.08 | 4,736.92 | 14.7 | 0.74 | +17.24 (1.24) | -9.22 (0.89) |
| C03 cost-adjusted break-even (bec) | 1,371 | +2,016.42 | +6.11 | -27.41 | 1.08 | 4,672.42 | 26.8 | 0.74 | +16.87 (1.24) | -8.67 (0.90) |
| C03 stop buffer 0.5 ATR (buf05) | 1,352 | +1,368.54 | +4.15 | -22.40 | 1.04 | 6,341.50 | 19.8 | 0.43 | +20.65 (1.22) | -18.53 (0.85) |
| C03 recursive AMD/STDV trailing (trR) | 1,371 | +1,087.92 | +3.30 | -24.67 | 1.04 | 4,464.58 | 18.7 | 0.40 | +8.22 (1.10) | -3.46 (0.96) |

**D4/D5 verdict:** choosing the target matters most. Targets at STDV 0.5 or the nearest external liquidity are the only
variants positive in BOTH train and validation (+$12.15 and +$10.44 per week overall), but validation is barely above
zero (PF 1.03, t ≈ 0.2), weekly t over the whole period is only 1.1–1.2 (acceptance needs ≥ 2), and 2022 + 2025 carry
all the profit while 2023-2024 lose. Break-even (-$2.6/week vs the base), a wider stop (-$4.6/week) and recursive
trailing (-$5.4/week) all reduce results. Not accepted.

## Batch D6 (bundle ea6c771f): structural trailing, minimum R:R, IFVG only, sessions only (strict C03, target STDV 0)

| config | trades | net $ | avg/wk $ | median/wk $ | PF | max DD $ | win % | weekly t | train avg/wk (PF, t) | val avg/wk (PF, t) |
|---|---|---|---|---|---|---|---|---|---|---|
| C03 minimum R:R 2 (rr2) | 1,293 | +3,768.86 | +11.42 | -26.17 | 1.14 | 4,386.02 | 16.3 | 1.31 | **+22.10 (1.31, 2.03)** | -3.25 (0.96, -0.23) |
| C03 IFVG only (pdI) | 1,208 | +2,652.16 | +8.04 | -22.43 | 1.08 | 4,257.54 | 23.2 | 0.93 | +20.23 (1.24, 1.78) | -8.71 (0.92, -0.66) |
| C03 inside Asia/London/NY sessions only (ss) | 895 | +1,820.90 | +5.52 | -18.45 | 1.09 | 3,378.90 | 19.0 | 0.78 | +14.33 (1.24, 1.50) | -6.59 (0.90, -0.63) |
| C03 trail to internal 1m swings (trSI) | 1,384 | -1,246.82 | -3.78 | -14.45 | 0.93 | 3,048.92 | 31.2 | -0.72 | +1.34 (1.03) | -10.81 (0.83) |

Session-opening hour vs the rest (all C03 variants): the opening hour loses in every variant (e.g. ss: 460 trades
-1,447 vs 435 trades +3,268). NY PM is negative in most variants.
**D6 verdict:** the minimum-R:R-2 filter gives the best train result (t = 2.03) but validation is negative; IFVG-only
and sessions-only also fail in validation; structural trailing hurts. Not accepted.

## Batch D7 (bundle ea6c771f): higher-cost stress and IFVG-only on the two best targets

| config | trades | net $ | avg/wk $ | median/wk $ | PF | max DD $ | commission $ | slippage $ | weekly t | train avg/wk (PF) | val avg/wk (PF) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C03 target STDV 0.5 @ stress ($1.50/side, 2 ticks) | 1,371 | +1,344.50 | +4.07 | -35.25 | 1.04 | 5,846.00 | 4,113.00 | 1,164.00 | 0.38 | +10.74 (1.12) | **-5.09 (0.95)** |
| C03 target external liquidity @ stress | 1,381 | +798.00 | +2.42 | -21.00 | 1.03 | 4,286.00 | 4,143.00 | 1,096.00 | 0.29 | +7.75 (1.09) | **-4.91 (0.95)** |
| C03 target STDV 0.5, IFVG only (post-hoc idea) | 1,219 | +3,363.38 | +10.19 | -30.17 | 1.10 | 4,736.46 | 1,804.12 | 487.50 | 1.02 | +20.28 (1.22) | -3.67 (0.97) |
| C03 target external liquidity, IFVG only (post-hoc idea) | 1,231 | +3,045.12 | +9.23 | -18.68 | 1.09 | 2,765.24 | 1,821.88 | 449.50 | 1.13 | +17.62 (1.20) | -2.31 (0.98) |

**D7 verdict:** under higher costs both best variants turn negative in validation; restricting to IFVGs does not fix
validation. Not accepted.

## Overall conclusion (28 candle configurations, 2019-05 → 2025-08)
* **No configuration meets the pre-registered acceptance criteria.** The best (strict AMD → STDV -2/-2.5 → new 1-minute
  PD array, target at STDV 0.5 or the nearest external liquidity) makes about +$10 to +$12 per week before stress costs,
  with a NEGATIVE median week (about -$15 to -$28), PF 1.12–1.13, weekly t ≈ 1.2 (needs ≥ 2), validation barely above
  zero, and it fails under higher costs (validation about -$5 per week).
* Profit is concentrated in 2022 (and 2025); 2023–2024 lose in almost every variant — a regime effect, not a stable edge.
* What the data supports as components: requiring an accumulation range to be the swept liquidity (vs any liquidity),
  waiting for a new 1-minute PD array after the zone touch (vs immediate or rejection-close entries), zone -2..-2.5 over
  -1..-1.5, nearer targets (0.5 / external liquidity) over the far STDV 0 target. What hurts: immediate limit entries,
  15-minute-only anchoring, break-even, wider stops, structural or recursive trailing, the session-opening hour, NY PM.
* Not yet tested on candles: CVD (needs tick samples; queued), and the annotated examples for models B and A (queued).
* Multiple testing: 28 configurations were run; even the best weekly t (1.24) would not survive a Holm correction.
