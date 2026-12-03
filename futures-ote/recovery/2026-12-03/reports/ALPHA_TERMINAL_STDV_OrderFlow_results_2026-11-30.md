# ALPHA TERMINAL — OTE + STDV + order flow on MNQ 1-minute (QuantConnect Cloud, free tier) — 30 Nov 2026

Historical simulation only: no orders, no brokerage, no Databento, no purchases. Configuration A locked and verified in every run (hash ab516876…; engine self-test b37fb922… identical to the local engine; all project files SHA-256 verified; 0 orders; external execution DISABLED). 1 MNQ contract per trade, 1-minute bars only.

## Data
- MNQ 1-minute trade bars 2019-05-07 → 2026-09-01 (QuantConnect's free data ends 1 Sep 2026).
- **Development:** 2019-05-07 → 2025-08-31 (330 weeks), split chronologically into **train** 2019-05 → 2022-12 (191 weeks) and **validate** 2023-01 → 2025-08 (139 weeks).
- **Unseen test (holdout):** 2025-09-01 → 2026-09-01 (53 weeks). This is its **second** use: the first use (rounds 1–2) tested A, P2E and P2F only.
- **Costs:** C2_base = $0.74/side + 1 tick on stops/forced exits; C3_conservative = $1.50/side, 2 ticks, limits need a 1-tick trade-through, adverse-first intrabar path.

## Order-flow data: what is genuine and what is estimated
- **Tick data verified (probe backtest):** QuantConnect's free tier has MNQ trade **and** quote ticks for every probed date 2019-06 → 2026-08.
- **No exchange aggressor flag:** trade ticks carry no aggressor side and no bid/ask. Buyer/seller-initiated volume is therefore inferred with the **quote rule** against the prevailing exchange bid/ask (tick test inside the spread). 99.5%+ of trades printed exactly at the bid or the ask, so the inference is near-unambiguous, but it is still an inference.
- **Genuine tick order flow (M3T, M4T, TF1–TF5):** trade and quote ticks are aggregated inside QuantConnect into 1-minute bars carrying buy volume, sell volume, top-of-book bid/ask size and trade count.
  - Validation: on a test week, the tick-built bars gave identical trades and P&L to QuantConnect's own minute bars for all four models.
  - Volume: 54M ticks for 3 weeks of 2019, growing about 20× by 2026. Genuine tick order flow therefore runs on development **samples**, not all 7 years.
- **Estimated order flow (M3E, M4E, OE1–OE4):** delta from the 1-minute candle's close location (volume × (2c − h − l)/(h − l)). This is **not order flow**; it is labelled an estimate everywhere.

## The four models — development (C2_base)
| Model | Definition | Trades | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Train avg/wk | Validate avg/wk | Pre-commission $ |
|---|---|---|---|---|---|---|---|---|---|---|
| 1. OTE baseline (= Config A) | locked | 25,868 | −40,534.14 | −122.83 | −136.64 | 0.81 | 40,550 | −114.89 | −133.74 | −2,249.50 |
| 2. OTE + STDV | VWAP 1σ discount entry + TP2 at −1 STDV leg extension, no BE/trail | 4,662 | −10,028.76 | −30.39 | −47.75 | 0.89 | 10,473 | −15.60 | −50.72 | −3,129.00 |
| 3E. OTE + order flow (ESTIMATED) | impulse est. delta ≥ 10% + est. CVD divergence or absorption at origin | 5,132 | −5,615.86 | −17.02 | −29.86 | 0.87 | 6,057 | −15.47 | −19.15 | +1,979.50 |
| 4E. OTE + STDV + order flow (ESTIMATED) | 2 and 3E together | 1,222 | −2,881.06 | −8.73 | −30.97 | 0.89 | 4,490 | −4.04 | −15.17 | −1,072.50 |
| 2 under C3 | | 4,546 | −20,671.00 | −62.64 | −75.50 | 0.80 | 20,753 | −45.43 | −86.29 | |
| 4E under C3 | | 1,179 | −5,959.50 | −18.06 | −38.00 | 0.78 | 6,235 | −12.49 | −25.71 | |

## The four models — unseen test 2025-09 → 2026-09 (second use of the holdout)
| Model | Trades | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Positive weeks |
|---|---|---|---|---|---|---|---|
| 1. OTE baseline (A) | 3,807 | −7,144.86 | −134.81 | −97.00 | 0.87 | 7,289 | 19/53 |
| 2. OTE + STDV | 748 | −10,178.54 | −192.05 | −201.66 | 0.62 | 10,620 | 14/53 |
| 2. under C3 | 744 | −11,746.00 | −221.62 | −235.50 | 0.58 | 12,149 | 13/53 |
| 3E. OTE + order flow (ESTIMATED) | 736 | −1,395.78 | −26.34 | −16.12 | 0.87 | 1,929 | 24/53 |
| 4E. OTE + STDV + order flow (ESTIMATED) | 215 | −4,023.70 | −75.92 | −92.46 | 0.47 | 4,030 | 11/53 |
| 4E. under C3 | 212 | −4,511.50 | −85.12 | −95.50 | 0.42 | 4,518 | 11/53 |
| SD2 (ICT −2 STDV exhaustion filter; best train result) | 175 | −829.50 | −15.65 | −17.96 | 0.77 | 1,138 | 21/53 |

## STDV components — development (C2_base)
| Id | Component | Trades | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Train avg/wk | Validate avg/wk |
|---|---|---|---|---|---|---|---|---|---|
| SD1 | ICT: origin reached −1 STDV of the prior swing (entry confirmation) | 2,927 | −3,071.46 | −9.31 | −16.36 | 0.88 | 3,630 | −8.55 | −10.35 |
| SD2 | ICT: origin reached −2 STDV (exhaustion zone) | 1,097 | −1,131.56 | −3.43 | −2.70 | 0.88 | 1,452 | −0.29 | −7.75 |
| SD3 | entry ≥ 1 session-VWAP σ on the discount side (statistical band) | 5,437 | −5,438.26 | −16.48 | −21.49 | 0.87 | 5,864 | −15.20 | −18.23 |
| SD4 | entry beyond mean60 ∓ 1.5 σ60 (statistical band) | 3,236 | −5,275.28 | −15.99 | −14.56 | 0.83 | 5,559 | −7.40 | −27.78 |
| SD5 | TP2 at −1 STDV leg extension, no BE/trail | 14,446 | −28,493.08 | −86.34 | −92.22 | 0.91 | 32,462 | −54.01 | −130.78 |
| SD6 | TP2 at −2 STDV leg extension (exhaustion target), no BE/trail | 11,244 | −12,056.62 | −36.54 | −110.61 | 0.95 | 21,106 | −45.54 | −24.17 |
| SD7 | dynamic: stop 2 σ60, target 3 σ60, no BE/trail | 15,967 | −40,383.16 | −122.37 | −153.20 | 0.90 | 40,582 | −134.87 | −105.21 |
| SD8 | VWAP 1σ discount entry, TP2 at session VWAP, no BE/trail | 4,895 | −12,485.10 | −37.83 | −39.39 | 0.85 | 13,082 | −30.67 | −47.68 |

## Estimated order-flow components (NOT genuine order flow) — development (C2_base)
| Id | Component (candle-estimated) | Trades | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Train avg/wk | Validate avg/wk |
|---|---|---|---|---|---|---|---|---|---|
| OE1 | impulse est. delta ≥ 10% of leg volume | 18,298 | −30,666.04 | −92.93 | −86.01 | 0.81 | 30,683 | −79.50 | −111.38 |
| OE2 | est. CVD divergence at origin | 3,463 | −4,477.24 | −13.57 | −21.83 | 0.84 | 5,165 | −16.33 | −9.77 |
| OE3 | absorption at origin (volume ≥ 2×, close back) | 4,310 | −6,088.30 | −18.45 | −29.52 | 0.83 | 6,336 | −19.36 | −17.19 |
| OE4 | weak pullback est. delta | 11,348 | −17,475.04 | −52.95 | −52.84 | 0.82 | 17,509 | −48.27 | −59.39 |

## Genuine tick order flow (quote-rule classified) — in progress
- **Throughput test (1 week of July 2019):** 0.98M trade + 17.2M quote ticks; numbers too small to judge.
  - M1: 84 trades, −$80.82
  - M3T: 15 trades, −$0.20
  - M4T: no trades
- **Running now:** all four models (plus the genuine versions M3T and M4T, and TF1) on a 50-week development sample, 2019-07-15 → 2020-06-30. Results will be added when it finishes (several hours of cloud compute).

## Conclusions so far
1. **Nothing is profitable after realistic costs**, in development, validation or the unseen year. STDV and order-flow filters cut trade count (and so commission) by 80–95%, which is why their losses shrink. None turns the weekly average positive in any period.
2. **STDV:** the ICT −2 STDV exhaustion filter (SD2) came closest: −$0.29/wk in train, −$7.75 in validate, −$15.65 on the unseen year.
   - The combined OTE + STDV model got **worse** on the unseen year (−$192.05/wk vs −$134.81 for the baseline).
   - Fixed −1 / −2 STDV targets and σ-based stops did not help.
3. **Estimated order flow** (candle-based, not real order flow) was the most stable of the four models: −$17/wk in development, −$26/wk on the unseen year. It is still negative, and its pre-commission edge (+$2.0k over 6.3 years) is smaller than costs.
4. **Overfitting control:** every variant was registered before its results; the train/validate split and the unseen year show no component with a positive edge to carry forward. The genuine tick order-flow sample is the remaining open question.
