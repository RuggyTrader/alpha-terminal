# ALPHA TERMINAL — entry quality: can strong trend days be identified early? (2026-12-03)

This is historical simulation only. NB-1 is frozen and remains the control.
- Source runs: QC 40263902 DS-MNQ, DS-MES, DS-M2K, DS-MYM, DS-MGC, DS-MCL (job N:DAYF).
- One row per regular-session day; all features are known by 10:30 ET.
- Quintile edges are fitted on **training days only** (before 2023) and then applied to validation (2023 →). There is no lookahead in the features.

Outcomes per bucket:
- **cont**: close minus the 10:30 price, in the direction of the 10:30 move from the open (bp);
- **trend%**: share of days whose close-to-open move exceeds 2× the 15:30 noise sigma;
- **NB $/day**: frozen NB-1 net per day, on all days including flat ones.

## 1. MNQ (the market NB-1 trades): feature → outcome, train | validation

| feature (by 10:30) | quintile 1 (low) | Q2 | Q3 | Q4 | Q5 (high) | same-sign & monotone? |
|---|---|---|---|---|---|---|
| **10:30 displacement from open, in σ (edges 0.4/0.85/1.35/2.09)**: trend% | 7.8 \| 4.1 | 9.1 \| 4.4 | 13.1 \| 12.4 | 15.6 \| 12.1 | **29.7 \| 30.6** | **yes** |
| same: NB-1 $/day | −19.0 \| −11.6 | +7.9 \| −7.0 | −12.4 \| −13.0 | +1.8 \| +27.5 | **+67.0 \| +83.6** | **yes (Q5)** |
| **overnight gap in the direction of the 10:30 move (edges −58/−19/+12/+61 bp)**: NB $/day | −7.7 \| −2.3 | −5.1 \| −8.6 | +10.0 \| +24.1 | +11.9 \| +31.3 | **+36.1 \| +44.7** | **yes, monotone in both** |
| **persistence (10:00 and 10:30 moves same sign)**: NB $/day | no: −9.6 \| −6.2 | yes: +15.3 \| +26.4 | | | | **yes** |
| 10:00 displacement in σ: trend% | 9.2 \| 8.4 | 9.7 \| 10.3 | 12.4 \| 11.3 | 14.3 \| 11.5 | 29.7 \| 24.8 | yes (trend%), NB $/day mixed |
| overnight range in σ: NB $/day | 16.2 \| 5.3 | 2.1 \| 21.4 | 11.0 \| 6.1 | 4.0 \| 7.1 | 12.7 \| 62.0 | no |
| first-30-min volume vs 14-day average | 14.6 \| 2.5 | 17.5 \| 36.0 | 9.4 \| 6.6 | 4.2 \| 27.6 | −1.2 \| 17.0 | no |
| noise sigma level (volatility regime) | 6.2 \| 19.0 | −4.6 \| 14.8 | 20.5 \| −2.3 | −2.9 \| 30.1 | 27.0 \| 74.2 | no |

The continuation measure in bp is noisy in every feature (for example, displacement Q5 +2.8 | +19.8 bp). **The predictive information is in the trend-day probability, not in an average continuation.**

## 2. Does the trend-day signal generalise across markets? (top displacement quintile)

| root | trend% top quintile, train \| val | trend% bottom quintile | NB $/day top quintile, train \| val |
|---|---|---|---|
| MNQ | 29.7 \| 30.6 | 7.8 \| 4.1 | +67.0 \| +83.6 |
| MES | 32.1 \| 29.9 | 8.4 \| 9.6 | +32.2 \| +34.7 |
| M2K | 35.8 \| 31.8 | 6.7 \| 5.9 | +13.1 \| +8.6 |
| MYM | 34.9 \| 30.1 | 9.3 \| 7.5 | +28.0 \| +17.4 |
| MGC | 38.1 \| 33.6 | 7.7 \| 3.5 | +11.5 \| +25.2 |
| MCL | 20.0 \| 31.0 | 18.6 \| 7.7 | +2.2 \| +8.5 |

**Finding:**
- A large move from the open by 10:30 (≥ about 2 noise sigmas) roughly **triples to quintuples the probability of a trend day** in every market and in both halves.
- On those days NB-1 earns in every market, even the ones where NB-1 loses overall (M2K, MYM, MGC, MCL).
- NB-1's losses are concentrated on **low-displacement days**.
- The gap-alignment and persistence effects are consistent on MNQ (and MES for gap alignment) but weak or absent on the others, so they are less robust.

## 3. Pre-registered test: one rule, one parameter (running: E1)

**D2:** NB-1 unchanged, except that a new entry or reversal is allowed only when, at the decision check, the price is at least **2.0 noise sigmas** from the open (|close − open| ≥ 2 × open × σ at that minute). Exits are unchanged.
- The threshold 2.0 is a round number matching the train-fitted top-quintile edge (2.09σ). It was chosen before seeing any trade-level result.
- Everything D2 uses is known at the check, so there is no lookahead.
- Run E1: X:NOISE:D2 at cost B and S, plus a trade dump for the account simulations.
- Ledger: +1 trading trial; the descriptive day-level features add about 40 comparisons that are not traded.

**Caveat set in advance:**
- The earlier trade-level diagnosis bucketed "σ-displacement beyond the band" and found it inconsistent.
- D2 differs: it measures distance from the **open**, not beyond the band. It may still only shift trades later and lose the early part of trend days.
- D2 will be judged on train **and** validation, and on profit relative to drawdown, not on weekly profit alone.

## 4. Other investigated entry ideas: status

| idea | status |
|---|---|
| cross-market relative strength | day exports for MNQ/MES/M2K/MYM are partly in; analysis follows (does an MNQ move confirmed by the other indices predict trend days better?) |
| overnight momentum (gap direction) | consistent on MNQ (sections 1–2), weak elsewhere; held as a possible second filter only if D2 survives |
| opening-session displacement | **this is D2** |
| volatility expansion (overnight range, sigma level) | no consistent effect |
| volume participation (first-30-min volume) | no consistent effect |
| cross-session volatility forecasting | the overnight range does not forecast trend days consistently |
| directional persistence | consistent on MNQ; overlaps with D2 |
| false-breakout rejection | 5/15-minute checks add false breaks (run XI-1); D2 is the false-break filter |

## 5. RESULT: pre-registered D2 entry filter (run E1, 2026-12-03)

| | weekly avg | PF | max DD | trades/wk | train / val weekly (t) | win % | avg win / loss | end-of-day exits | trail exits |
|---|---|---|---|---|---|---|---|---|---|
| **NB-1 (control)** | **$54.51** | **1.32** | **$1,784** | 3.62 | 37.00 (2.47) / 78.57 (2.60) | 41.3 | $151 / −$81 | 420 / +$64,628 | 771 / −$45,955 |
| D2 @B | $16.48 | 1.18 | $2,811 | 1.48 | 7.00 (0.48) / 29.51 (1.59) | 42.5 | $174 / −$109 | 247 / +$30,727 | 242 / −$25,289 |
| D2 @S | $12.75 | 1.13 | $3,139 | 1.48 | 3.38 / 25.61 | 42.3 | | | |

D2 yearly: 2019 +96, 2020 +320, 2021 −288, 2022 +1,210, 2023 −747, 2024 +2,898, 2025 +1,951.

**Verdict: REJECTED.** D2 is worse in **both** halves, with lower profit and higher drawdown.
- The day-level fact (a ≥ 2σ move by 10:30 marks trend days) does **not** become a better entry rule.
- Waiting for 2σ forfeits the early, most profitable part of trend days: end-of-day profit halves.
- The losing extensions it still takes are larger: average loss $109 vs $81.
- The trend-day signal is useful for **diagnosis** (where NB-1 earns), not as an entry gate on its own.
- Ledger +1.

## 6. Cross-market relative strength (runs DX-MNQ/MES/M2K/MYM; 734 train / 572 validation days)

Features are known at 10:30.
- "Agreement" = how many of MES, M2K and MYM moved the same way as MNQ since the open.
- "Relative strength (RS)" = MNQ's move in σ minus the average move of the other three, signed in MNQ's direction. σ is each market's own historical noise sigma, so there is no lookahead.

Columns: days | continuation bp | trend% | NB-1 $/day.

| bucket | train | validation |
|---|---|---|
| agreement 0 | 93 \| +11.3 \| 17.2 \| +12.9 | 67 \| +1.4 \| 4.5 \| −18.8 |
| agreement 1 | 86 \| −2.0 \| 10.5 \| −2.4 | 104 \| +15.0 \| 14.4 \| +10.1 |
| agreement 2 | 157 \| +10.9 \| 10.8 \| +8.2 | 140 \| +3.1 \| 9.3 \| +12.5 |
| agreement 3 | 398 \| −2.2 \| 17.6 \| +12.1 | 261 \| +18.2 \| 17.2 \| +36.3 |
| RS quintile 1 (MNQ lagging; < −0.21σ) | 146 \| −4.2 \| 15.8 \| **−7.5** | 99 \| +7.1 \| 9.1 \| **−14.6** |
| RS Q2 | 147 \| +5.3 \| 12.2 \| +2.0 | 116 \| +24.0 \| 12.1 \| +38.9 |
| RS Q3 | 146 \| −5.8 \| 12.3 \| +9.7 | 90 \| +10.6 \| 10.0 \| +8.2 |
| RS Q4 | 147 \| +6.0 \| 12.2 \| +10.3 | 99 \| +11.1 \| 8.1 \| +10.3 |
| **RS quintile 5 (MNQ leading; ≥ +0.59σ)** | 148 \| +10.1 \| **23.6** \| **+33.4** | 168 \| +7.8 \| **21.4** \| **+36.8** |

**Findings:**
- **Agreement** among the indices is not consistent between halves.
- **Relative strength is:** when MNQ leads the other indices in its direction by ≥ 0.6σ at 10:30, trend days are about twice as common, and NB-1 earns about $35/day in both halves. When MNQ lags, NB-1 loses in both halves.
- This is the second consistent day-level signal. Given the D2 result, it must be tested at **trade level** before it is believed.
- Testing it at trade level needs the engine to stream MES/M2K/MYM bars alongside MNQ inside one backtest. That is a scoped engine extension, the next code change.
- Pre-registered candidate for that test: **R1**. A new NB-1 entry is allowed only when MNQ's move from the open in σ exceeds the average of MES/M2K/MYM by ≥ 0.5σ at the check. One parameter, set from the train quintile edge before any trade-level run.

## 7. Ledger

About 139 tradable trials + D2 = **140**. Descriptive day-level comparisons are about 60 (not traded).
