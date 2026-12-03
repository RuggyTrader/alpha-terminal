# ALPHA TERMINAL — OTE improvement research on 5+ years of MNQ 1-minute data (QuantConnect Cloud, free tier)

Run 30 Nov 2026. Historical simulation only: no orders, no brokerage, no Databento, no purchases. Configuration A locked (hash ab516876…, verified in every run).

## Data and method

- QuantConnect US Futures MNQ 1-minute trade bars, individual contracts, raw prices. Coverage run: first bar 2019-05-07 00:00 ET, last bar 2026-09-01 23:59 ET, 3,829,137 bars, 32 contracts; front-contract data checks: 0 duplicates, 0 bad OHLC, 0 off-tick prices (QuantConnect's free data currently ends 1 Sep 2026).
- Development: 2019-05-07 → 2025-08-31 (6.3 years, 330 weeks, 3,240,355 bars). Unseen validation (holdout): 2025-09-01 → 2026-09-01 (53 weeks), sealed until the development results were hashed (SHA-256 10c6fc9a…) and finalists fixed; it was run once.
- 1 MNQ contract per trade. Costs: C2_base = $0.74/side + 1 tick on stops/forced exits (TradingView intrabar path); C3_conservative = $1.50/side, 2 ticks, limits need a 1-tick trade-through, adverse-first path; C1_optimistic = $0.50/side, no slippage.
- Every cloud run verified: all 22 project files matched their SHA-256, engine self-test matched the local engine, 0 orders placed, external execution DISABLED.
- 32 variants pre-registered before any multi-year result (26 in round 1; 6 round-2 combinations registered after round-1 development results only, with an extra both-halves rule). Selection rule: net > 0, PF ≥ 1.05, weekly t ≥ 2, ≥ 60% positive years under C2, and still net-positive under C3.

## Development results (2019-05 → 2025-08), C2_base unless stated

Avg/wk and Median/wk are over all 330 weeks including no-trade weeks. Pre-comm. = P&L before commission (slippage included).

| Variant | Change vs Config A | Trades | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Win % | Pre-comm. $ | Weekly t | Positive years |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | Configuration A (locked) | 25,868 | -40,534.14 | -122.83 | -136.64 | 0.81 | 40,550 | 33.84 | -2,249.5 | -11.22 | 0/7 |
| A (C3) | Configuration A (locked) | 24,778 | -89,458.50 | -271.09 | -275.25 | 0.63 | 89,472 | 27.89 | -15,124.5 | -23.87 | 0/7 |
| EQ1 | limit entry at 0.618 | 32,834 | -48,785.82 | -147.84 | -143.82 | 0.81 | 48,799 | 36.4 | -191.5 | -11.88 | 0/7 |
| EQ2 | limit entry at 0.786 | 19,927 | -31,920.96 | -96.73 | -99.13 | 0.79 | 31,955 | 30.49 | -2,429.0 | -11.02 | 0/7 |
| EQ3 | setup expires after 16 bars (A: 32) | 25,475 | -37,550.00 | -113.79 | -119.96 | 0.8 | 37,576 | 32.73 | 153.0 | -11.39 | 0/7 |
| LS1 | leg origin swept a prior swing (120-bar look-back) | 17,619 | -24,196.62 | -73.32 | -79.24 | 0.83 | 24,226 | 34.31 | 1,879.5 | -7.89 | 0/7 |
| LS1 (C3) | leg origin swept a prior swing (120-bar look-back) | 16,939 | -58,927.00 | -178.57 | -182.50 | 0.65 | 58,940 | 28.11 | -8,110.0 | -18.48 | 0/7 |
| LS2 | leg origin swept a prior swing (480-bar look-back) | 21,042 | -31,083.66 | -94.19 | -99.96 | 0.82 | 31,101 | 34.15 | 58.5 | -9.48 | 0/7 |
| MS1 | market-structure shift: close beyond the last opposing swing | 20,792 | -33,382.66 | -101.16 | -97.81 | 0.81 | 33,410 | 33.77 | -2,610.5 | -9.74 | 0/7 |
| MS2 | sweep + market-structure shift | 14,397 | -20,211.06 | -61.25 | -58.58 | 0.84 | 20,324 | 34.28 | 1,096.5 | -7.04 | 0/7 |
| MS2 (C3) | sweep + market-structure shift | 13,922 | -48,600.00 | -147.27 | -148.25 | 0.66 | 48,628 | 28.22 | -6,834.0 | -16.33 | 0/7 |
| DP1 | leg has a candle body >= 1.5 ATR | 11,010 | -18,956.30 | -57.44 | -62.36 | 0.81 | 19,017 | 33.41 | -2,661.5 | -6.93 | 0/7 |
| DP2 | leg left a fair-value gap | 24,832 | -39,211.36 | -118.82 | -125.77 | 0.81 | 39,227 | 33.94 | -2,460.0 | -10.88 | 0/7 |
| DP3 | minimum leg 5.0 ATR (A: 3.5) | 14,750 | -25,861.00 | -78.37 | -84.35 | 0.81 | 25,880 | 34.25 | -4,031.0 | -7.8 | 0/7 |
| PD1 | minimum confluence 2 (A: 1) | 12,177 | -23,430.46 | -71.00 | -75.82 | 0.76 | 23,521 | 31.76 | -5,408.5 | -8.94 | 0/7 |
| PD2 | an FVG must overlap the OTE zone | 21,288 | -31,506.74 | -95.47 | -110.12 | 0.82 | 31,524 | 33.88 | -0.5 | -9.69 | 0/7 |
| PD3 | a PD array must cover the entry price | 17,811 | -28,913.78 | -87.62 | -99.74 | 0.8 | 28,932 | 32.83 | -2,553.5 | -9.63 | 0/7 |
| RR1 | TP2 at the -0.27 extension (A: 0.25 retracement) | 24,597 | -37,743.56 | -114.37 | -133.43 | 0.83 | 37,767 | 31.87 | -1,340.0 | -7.39 | 0/7 |
| RR2 | stop beyond 0.786 instead of the swing origin | 26,718 | -45,169.64 | -136.88 | -151.25 | 0.7 | 45,170 | 21.03 | -5,627.0 | -17.61 | 0/7 |
| RR3 | TP2 at the swing extreme (tp2_ext 0.0) | 24,999 | -45,627.52 | -138.27 | -149.73 | 0.8 | 45,648 | 31.82 | -8,629.0 | -10.55 | 0/7 |
| RR4 | TP2 at a fixed 2R | 25,177 | -45,919.96 | -139.15 | -148.29 | 0.79 | 45,939 | 32.09 | -8,658.0 | -11.25 | 0/7 |
| MG1 | no trailing stop (break-even only) | 24,820 | -42,031.10 | -127.37 | -120.87 | 0.83 | 42,054 | 28.62 | -5,297.5 | -9.12 | 0/7 |
| MG2 | trailing starts at 0.5 of the way to TP2 (A: 0.05) | 25,073 | -41,706.04 | -126.38 | -122.68 | 0.83 | 41,733 | 34.41 | -4,598.0 | -9.14 | 0/7 |
| MG3 | no break-even, no trailing (pure bracket) | 23,188 | -37,132.24 | -112.52 | -101.18 | 0.89 | 37,305 | 41.41 | -2,814.0 | -6.46 | 0/7 |
| SE1 | orders only 09:30-15:59 New York | 6,770 | -10,518.60 | -31.87 | -28.35 | 0.88 | 10,884 | 35.58 | -499.0 | -3.91 | 0/7 |
| SE2 | orders only 09:30-15:59 New York, longs only | 3,241 | -3,579.68 | -10.85 | -7.11 | 0.92 | 4,491 | 36.93 | 1,217.0 | -1.76 | 2/7 |
| SE2 (C3) | orders only 09:30-15:59 New York, longs only | 3,193 | -8,665.50 | -26.26 | -24.75 | 0.81 | 9,295 | 34.36 | 913.5 | -4.21 | 0/7 |
| CB1 | sweep + MSS + leg FVG | 13,983 | -19,478.84 | -59.03 | -58.41 | 0.84 | 19,569 | 34.39 | 1,216.0 | -6.85 | 0/7 |
| CB2 | CB1 + orders only 09:30-15:59 New York | 3,923 | -3,566.04 | -10.81 | -14.74 | 0.93 | 4,684 | 36.38 | 2,240.0 | -1.6 | 1/7 |
| CB2 (C3) | CB1 + orders only 09:30-15:59 New York | 3,859 | -11,019.00 | -33.39 | -35.50 | 0.81 | 11,188 | 33.25 | 558.0 | -4.9 | 0/7 |
| CB3 | sweep + MSS + leg FVG, no trailing | 13,645 | -19,365.60 | -58.68 | -69.95 | 0.87 | 19,606 | 28.46 | 829.0 | -5.33 | 1/7 |
| P2A | RTH + longs only + no BE/trail (SE2 + MG3) | 3,235 | -1,386.80 | -4.20 | -10.79 | 0.98 | 4,134 | 41.89 | 3,401.0 | -0.41 | 3/7 |
| P2B | RTH + longs only + sweep + MSS (SE2 + MS2) | 1,989 | -1,309.72 | -3.97 | -6.36 | 0.95 | 1,996 | 38.46 | 1,634.0 | -0.8 | 2/7 |
| P2C | RTH + longs only + sweep + MSS + no BE/trail | 1,988 | -971.74 | -2.94 | -5.39 | 0.98 | 2,863 | 42.56 | 1,970.5 | -0.38 | 3/7 |
| P2D | RTH + sweep + MSS + leg FVG + no BE/trail, both sides | 3,759 | -2,982.82 | -9.04 | -9.48 | 0.97 | 5,787 | 42.01 | 2,580.5 | -0.81 | 3/7 |
| P2E | RTH + longs only + no BE/trail + TP2 at -0.27 | 2,962 | 4,752.74 | 14.40 | -24.34 | 1.06 | 4,830 | 25.89 | 9,136.5 | 0.84 | 5/7 |
| P2E (C3) | RTH + longs only + no BE/trail + TP2 at -0.27 | 2,923 | -3,124.50 | -9.47 | -39.00 | 0.96 | 8,366 | 25.28 | 5,644.5 | -0.55 | 3/7 |
| P2E (C1) | RTH + longs only + no BE/trail + TP2 at -0.27 | 2,962 | 7,273.50 | 22.04 | -19.00 | 1.09 | 4,214 | 25.89 | 10,235.5 | 1.28 | 5/7 |
| P2F | RTH + longs only + sweep + MSS + no BE/trail + TP2 at the swing extreme | 1,939 | -863.22 | -2.62 | -12.39 | 0.98 | 2,754 | 31.82 | 2,006.5 | -0.29 | 3/7 |

**Selection outcome: no variant met the pre-registered rule.** Under the rule, the two highest weekly t-statistics (P2E, P2F) went to the holdout for information only, labelled as having failed.

- P2E (RTH + longs only + no BE/trail + TP2 at −0.27) was the only development variant with net > 0 under C2: +$4,752.74, +$14.40/wk, PF 1.06, t 0.84. It failed the rule: t < 2, first development half negative (2019–2022: −$711), and negative under C3 (−$3,124.50).

## Unseen validation (holdout, 2025-09-01 → 2026-09-01, 53 weeks) — run once

| Variant | Cost | Trades | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Win % | Pre-comm. $ | Weekly t | Positive weeks |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | C2_base | 3,807 | -7,144.86 | -134.81 | -97.00 | 0.87 | 7,289 | 36.85 | -1,510.5 | -2.13 | 19/53 |
| A | C3_conservative | 3,740 | -11,453.50 | -216.10 | -154.00 | 0.81 | 11,577 | 33.98 | -233.5 | -3.41 | 14/53 |
| P2E | C2_base | 432 | -4,612.86 | -87.04 | -89.74 | 0.78 | 4,909 | 21.53 | -3,973.5 | -2.04 | 23/53 |
| P2E | C3_conservative | 427 | -5,993.00 | -113.08 | -131.50 | 0.73 | 6,248 | 20.84 | -4,712.0 | -2.67 | 21/53 |
| P2F | C2_base | 290 | -3,011.20 | -56.82 | -70.42 | 0.77 | 3,396 | 28.62 | -2,582.0 | -2.2 | 20/53 |

**Holdout verdict: everything lost.** P2E's development profit did not carry over (−$87.04/wk, PF 0.78); Configuration A lost −$134.81/wk.

## What the 5-year test says about the strategy

1. **No entry edge before costs.** Configuration A made −$2,249.50 before commission over 25,868 development trades (≈ −$0.09/trade, i.e. zero). Every entry filter (sweep, MSS, displacement, PD-array quality, entry level) left pre-commission P&L within a few thousand dollars of zero over 6 years.
2. **Costs decide the result.** At ~78 trades a week, $1.48 round-trip commission plus slippage costs ≈ $116/week, which is almost exactly Configuration A's loss (−$122.83/wk). Every year 2019–2025 was negative for A under realistic costs.
3. **What helped (development only):** trading fewer setups (RTH only, longs only, sweep + MSS), and removing break-even/trailing (MG3 had the best PF of the single changes, 0.89). Wider targets helped only in combination. None of it produced a statistically meaningful edge, and the best combination failed on unseen data.
4. **What hurt:** stops beyond 0.786 (RR2, PF 0.70), entry at 0.618 (more trades, same zero edge), fixed 2R or swing-extreme targets with the A management.
5. **Alpha Charts November result is consistent:** Config A lost there too (−$505.8/wk with $2.50/side costs).

## Frozen for the December 2026 Alpha Charts forward check (unchanged)
- A (Configuration A), R1 (RTH 09:30–16:00 NY + long-only), E1 (OTE entry 0.618). Recorded in `ote_engine/research.py` (FROZEN_DEC_2026).

## Where things are
- QuantConnect project: ALPHA OTE Research (MNQ 1m), id 40251350 (your other two projects untouched).
- Repo working tree (not committed or pushed): `futures-ote/ote_engine/research.py`, engine hook in `ote_engine/strategy.py` (default off; self-test fingerprint unchanged), research mode + plain-text result lines in `qc/`, `RESEARCH.md`, `qc/research_import.py`, `tests/test_research.py` (64/64 tests pass), results in `results/qc/research/`.
- QuantConnect rejected the repo's compressed (zlib/base64) result logs under its terms; results are now plain-text JSON lines. MFFU payloads must now run one cost scenario per backtest to fit the 10 KB log limit.
