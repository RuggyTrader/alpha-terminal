# ALPHA TERMINAL — AMD v2 results (running log)

SIMULATED research only. MNQ, 1 contract, $0.74/side commission + 1 tick stop slippage, limit orders need a 1-tick
trade-through, adverse-first intrabar path. All positions flattened at 16:10 New York (MFFU). No-trade weeks count as 0.
Coverage: development period 2019-05-07 → 2025-08-31 (330 weeks); train before 2023-01-01, validation from it.
The 2025-09 → 2026-08 period has been inspected before and is not a fresh holdout.
Evaluation simulation: a new MFFU 25k evaluation started every Monday (321 starts), 60-day horizon, 1 contract.
Raw payloads are kept in the QuantConnect browser tab (localStorage atq_<backtest id>) and in QC backtest logs.

## V2-01 — CVD divergence with TradingView-style CVD (daily 18:00 anchor), 15m anchoring, entry after the −2.5 touch
Base: stop = 0.5 × manipulation leg (or post-touch extreme), target STDV 1, break-even when STDV 0 trades.

| Divergence | Trades | /wk | Avg / week | Median / week | % of $25k / wk | PF | Win % | Max DD | Avg stop (pts) | Avg win | Avg loss | Train /wk | Val /wk (t) | Largest win | ≥$500 / ≥$1,000 wins | Builder pass / breach (strict) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hidden (your Nov 25 pattern) | 323 | 0.98 | **−$12.74** | $0 | −0.05% | 0.74 | 19.2 | $6,597 | 37.7 | $193.79 | −$62.14 | −$3.91 | −$24.86 (t −2.25) | $875 | 5 / 0 | 0.0% / 3.7% |
| Regular | 495 | 1.50 | **−$8.33** | −$10.98 | −0.03% | 0.88 | 19.0 | $4,405 | 31.7 | $211.96 | −$56.54 | −$15.56 | +$1.61 (t 0.10) | $930 | 2 / 0 | 0.0% / 6.2% |
| Either | 647 | 1.96 | **−$7.03** | −$23.73 | −0.03% | 0.92 | 19.9 | $5,437 | 34.3 | $216.52 | −$58.40 | −$2.79 | −$12.85 (t −0.68) | $930 | 7 / 0 | 0.3% / 9.7% |

Notes
* "Open" (neither passed nor breached within 60 days) is 90–96% of evaluation starts: at ~1–2 trades per week on one
  contract the account barely moves. Rapid 25k: 0% pass, 8–13% breach.
* By year (hidden): 2019 +$361, 2020 +$1,053, 2021 −$846, 2022 −$1,315, 2023 −$603, 2024 −$1,440, 2025 −$1,413.
* By session (hidden): Asia +$73 (18 trades), London −$286 (59), NY AM −$1,363 (102), NY PM −$993 (35), other −$1,635 (109).
* Exits (hidden): stops −$15,676 (245), targets +$5,437 (21), 16:10 flat +$6,035 (57). Planned R:R averaged 8.4, but only
  21 of 323 trades reached STDV 1; realized R per trade −0.24.
* MFE (hidden): 26% of trades reach ≥ 2R (84 of 323), 15% ≥ 3R, 5% ≥ 5R — the same random-walk-like profile as v1.
* Inside the "either" run, the trades tagged hidden were +$258 on 184 trades and regular −$2,578 on 463; the stand-alone
  hidden run is worse because one-position-at-a-time changes which setups are taken. That instability is itself a
  warning sign.

Verdict so far: hidden CVD divergence, as an entry trigger after the −2.5 touch, does not add expectancy on the
TradingView-style estimate. Remaining runs (tick CVD like-for-like, structural stops, confluence, scalp vs extended,
trailing, break-even, targets, anchors) are still in progress.

## V2-02 / V2-03 — tick CVD vs TradingView-style CVD, like-for-like window 2019-07-15 → 2019-10-15 (14 weeks)
Same setups, same entry rule (confirmed 1m swing after the −2.5 touch), only the CVD source differs. Tick CVD = buyer /
seller inferred per trade from bid / ask; TradingView-style = 1-minute candle estimate (18:00 reset).

| CVD | Divergence | Trades | Avg / week | Median / week | PF | Win % | Max DD | Avg stop (pts) | Largest win |
|---|---|---|---|---|---|---|---|---|---|
| Tick | Hidden | 12 | −$24.66 | −$16.48 | 0.20 | 8.3 | $496 | 23.9 | $86 |
| Tick | Regular | 10 | +$7.19 | $0 | 1.32 | 20.0 | $277 | 27.1 | $403 |
| Tick | Either | 19 | −$6.62 | −$12.47 | 0.84 | 15.8 | $608 | 25.5 | $403 |
| TradingView-style | Hidden | 13 | +$18.41 | −$5.48 | 1.91 | 23.1 | $329 | 24.3 | $402 |
| TradingView-style | Regular | 17 | −$5.80 | −$1.49 | 0.85 | 17.6 | $443 | 23.2 | $403 |
| TradingView-style | Either | 22 | +$0.57 | −$13.46 | 1.01 | 22.7 | $540 | 23.1 | $403 |

Reading: 10–22 trades each, so no row is statistically distinguishable from zero (|t| ≤ 1.95). The two CVD sources
disagree about which swings diverge (tick says hidden is the worst, TradingView-style says the best), and both rows'
result rests on a single $400 trade (2019-08-25 18:06, long). Over the full 2019–2025 period the TradingView-style hidden
filter was −$12.74 / week (V2-01). **Conclusion: no evidence that either CVD source adds expectancy; the sign flips with
the data source and the period.** Evaluation simulation: no 60-day window possible inside a 14-week sample with so few
trades (0% pass, 0% breach).

## V2-04 / V2-05 — stop placement (immediate limit at −2.5, 15m legs, target STDV 1, break-even when STDV 0 trades)

| Stop | Trades | /wk | Avg / week | Median / week | % of $25k | PF | Win % | Max DD | Avg stop (pts) | Avg win | Avg loss | Train /wk | Val /wk (t) | ≥$500 wins | Builder pass / breach |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 × leg (base "V") | 525 | 1.59 | −$13.87 | −$25.22 | −0.06% | 0.82 | 19.1 | $7,122 | 32.2 | $205 | −$59 | −$5.44 | −$25.46 (−1.66) | 5 | 0% / 7.5% |
| 0.25 × leg | 541 | 1.64 | −$12.08 | −$23.72 | −0.05% | 0.75 | 11.3 | $5,884 | 16.6 | $194 | −$33 | −$1.31 | −$26.88 (−2.65) | 3 | 0% / 2.2% |
| Manipulation (next STDV level / post-touch extreme) | 500 | 1.52 | −$11.13 | $0 | −0.04% | 0.89 | 31.2 | $7,386 | 64.4 | $198 | −$101 | +$7.50 | −$36.73 (−1.75) | 8 | 1.2% / 15.6% |
| External HTF swing | 454 | 1.38 | −$19.89 | −$6.23 | −0.08% | 0.73 | 20.5 | $8,543 | 50.0 | $188 | −$67 | −$14.36 | −$27.49 (−1.76) | 1 | 0% / 10.0% |
| PD-array invalidation | 230 | 0.70 | −$2.42 | $0 | −0.01% | 0.76 | 6.5 | $1,900 | 7.9 | $173 | −$16 | −$1.43 | −$3.78 (−0.78) | 0 | 0% / 0% |
| Internal 1m swing | 0 | — | — | — | — | — | — | — | — | — | — | — | — | — | — |

Notes
* Internal-swing stops produced no trades with the immediate entry: a resting limit at −2.5 sits where price has not yet
  traded, so no confirmed 1m swing exists beyond it (10,585 orders rejected for "no stop"). It is tested with the
  divergence entry in V2-12, where the touch creates that structure.
* The PD-array stop looks least bad only because it trades less and risks 7.9 points; per trade it is no better
  (PF 0.76, win 6.5%). Lower loss from fewer trades is not an improvement in expectancy.
* Wider structural stops (manipulation 64 points) raise the win rate to 31% but cut the planned R:R to 3.5 and leave
  PF < 1; the larger losses put Builder breach at 15.6% while pass stays at 1.2%.
* Largest winners on 1 contract: $830 (manipulation stop), no trade ≥ $1,000 in any variant.
* Exit split (base): stops −$23,938 (401), STDV 1 targets +$10,390 (33), 16:10 flat +$8,971 (91).

**Stop conclusion: changing the stop moves losses around but no stop rule produces positive expectancy, in train or
validation.** That points back at entries (B1 in the plan), not exits.

## V2-06 — overlapping 5m + 15m STDV projections (immediate limit at −2.5, stop 0.5 leg, target STDV 1, BE at STDV 0)
"cf" = trade only when the −2.5 entry lies within 0.1 × the smaller leg of a level of another active 5m/15m projection.

| Model | Trades | /wk | Avg / week | Median / week | PF | Win % | Max DD | Stop (pts) | Avg win / loss | Train /wk | Val /wk (t) | ≥$1,000 wins | Builder pass / breach |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5m + 15m legs, all | 931 | 2.82 | −$20.76 | −$47.98 | 0.83 | 18.9 | $9,189 | 29.3 | $193 / −$54 | −$9.38 | −$36.40 (−1.96) | 0 | 1.9% / 17.8% |
| 5m + 15m, **confluence only** | 1,052 | 3.19 | **+$3.99** | −$43.46 | 1.03 | 20.0 | $5,278 | 27.1 | $202 / −$49 | +$11.00 | −$5.65 (−0.18) | 1 ($2,547) | 3.1% / 13.4% |
| 5m + 15m, target = nearest level of another projection | 974 | 2.95 | −$15.60 | $0 | 0.83 | 44.2 | $7,492 | 28.8 | $59 / −$56 | −$13.29 | −$18.77 (−1.78) | 0 | 0% / 5.9% |

## V2-07 — SCALP model (target = nearest untaken internal 1m swing ≥ 1R, no break-even)

| Model | Trades | /wk | Avg / week | Median / week | % of $25k | PF | Win % | Max DD | Stop (pts) | Avg win / loss | Train /wk | Val /wk (t) | ≥$500 / ≥$1,000 wins | Builder pass / breach (strict) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 15m legs | 527 | 1.60 | −$5.33 | −$15.48 | −0.02% | 0.93 | 24.1 | $4,519 | 32.1 | $172 / −$59 | −$4.78 | −$6.08 (−0.40) | 6 / 0 | 0% / 3.7% |
| 5m + 15m | 946 | 2.87 | −$14.88 | −$34.70 | −0.06% | 0.87 | 25.8 | $8,229 | 29.3 | $136 / −$54 | −$17.78 | −$10.89 (−0.62) | 5 / 0 | 2.2% / 10.9% |
| **5m + 15m, confluence only** | 1,075 | 3.26 | **+$16.90** | −$22.71 | +0.07% | **1.14** | 27.2 | **$3,259** | 27.1 | $153 / −$50 | +$5.32 | **+$32.82 (1.11)** | 9 / 2 | **5.9% / 8.7%** |

Best scalp in detail (V+tfB+cf+S): by year 2019 −$60, 2020 +$1,505, 2021 +$279, 2022 −$707, 2023 +$1,225, 2024 −$431,
2025 (to Aug) +$3,767. By session: Asia −$59 (60), London +$1,001 (210), NY AM +$660 (204), NY PM +$195 (38), other hours
+$3,782 (563). 15m legs +$4,530 (421 trades), 5m legs +$1,048 (654). Largest wins $1,967 and $1,721 (both April 2025
tariff volatility); without 2025 the 2019–2024 average is about +$6 / week. Longest losing streak 17. Full-period weekly
t = 1.16: not statistically significant, and it is one of ~45 configurations tested.

## V2-08 / V2-09 — EXTENDED model (external liquidity target ≥ 2R, structural break-even), trailing variants

| Model | Trades | Avg / week | Median / week | PF | Win % | Max DD | Stop (pts) | Train /wk | Val /wk (t) | ≥$1,000 wins | Builder pass / breach |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 15m legs | 546 | −$20.59 | −$9.71 | 0.63 | 11.5 | $8,263 | 31.6 | −$16.78 | −$25.81 (−2.20) | 1 | 0% / 4.7% |
| 5m + 15m | 969 | −$20.52 | −$24.44 | 0.77 | 13.9 | $8,140 | 28.9 | −$13.66 | −$29.96 (−2.29) | 0 | 0% / 8.7% |
| **5m + 15m, confluence only** | 1,090 | **−$0.98** | −$27.20 | 0.99 | 15.6 | $4,048 | 26.9 | −$3.11 | +$1.94 (0.11) | 0 | 0% / 8.1% |
| 5m + 15m + AMD trailing | 971 | −$22.31 | −$22.45 | 0.74 | 18.1 | $8,865 | 28.9 | −$15.51 | −$31.67 (−2.60) | 0 | 0% / 8.4% |
| 5m + 15m, STDV extension target + AMD trailing | 951 | −$21.05 | −$37.45 | 0.79 | 22.7 | $8,699 | 29.1 | −$19.02 | −$23.84 (−1.49) | 1 | 0% / 12.1% |
| 5m + 15m, no target, AMD trailing + structural BE | 964 | −$23.62 | −$33.70 | 0.72 | 17.6 | $9,520 | 28.9 | −$21.05 | −$27.15 (−1.92) | 1 | 0% / 9.3% |

AMD trailing moved stops 297–536 times but cut average winners from ~$163 to ~$118 without raising the win rate enough;
holding with no target did not produce the hoped-for large winners (largest $1,005).

## V2-10 — break-even rule (base: 15m, imm −2.5, stop 0.5 leg, target STDV 1)

| Break-even | Avg / week | Median / week | PF | Win % | Max DD | BE moves | Val /wk |
|---|---|---|---|---|---|---|---|
| None | −$14.54 | −$27.21 | 0.81 | 19.1 | $7,240 | 0 | −$26.83 |
| At STDV 0 (base "V") | −$13.87 | −$25.22 | 0.82 | 19.1 | $7,122 | 57 | −$25.46 |
| **Your 50% rule** | −$15.53 | −$23.23 | 0.79 | 18.1 | $6,666 | 92 | −$21.87 |
| Structural (new 1m swing) | −$20.94 | −$13.22 | 0.62 | 11.2 | $8,415 | 238 | −$25.09 |

Break-even choice changes little; structural break-even fires early (238 times) and cuts the win rate to 11%.

## V2-11 — target choice (same base)

| Target | Avg / week | Median / week | PF | Win % | Planned R:R |
|---|---|---|---|---|---|
| STDV 1 (base) | −$13.87 | −$25.22 | 0.82 | 19.1 | 6.8 |
| STDV 0.5 | −$16.43 | −$25.22 | 0.78 | 19.4 | 5.9 |
| STDV 0 | −$13.77 | −$21.98 | 0.82 | 20.5 | 4.9 |
| Nearest opposing PD array ≥ 1R | −$12.10 | −$12.23 | 0.83 | 25.3 | 3.9 |
| Internal 1m swing ≥ 1R (V2-07 "S") | −$5.33 | −$15.48 | 0.93 | 24.1 | 4.2 |

## V2-12 — CVD-confirmed entries with structural stops, 5m + 15m

| Model | Trades | Avg / week | Median / week | PF | Win % | Max DD | Stop (pts) | Val /wk |
|---|---|---|---|---|---|---|---|---|
| Hidden divergence, internal-swing stop, scalp | 980 | −$12.38 | −$9.46 | 0.82 | 33.1 | $4,365 | 17.8 | −$6.79 |
| Hidden divergence, internal-swing stop, extended + trailing | 1,020 | −$11.97 | −$21.19 | 0.81 | 15.4 | $4,598 | 19.3 | −$11.68 |
| Either divergence, manipulation stop, scalp | 2,087 | −$16.97 | −$28.67 | 0.88 | 30.9 | $6,331 | 16.3 | −$12.76 |

Note: V2-12 was launched twice by the queue runner after a dropped connection; both copies completed with identical
results (one is a duplicate, kept for the record).

## Cross-run pattern: projection overlap (confluence) is the only consistent positive signal
In every run that took both kinds of trades, trades whose entry overlapped another projection lost less per trade:
base 15m −$6.29 (overlap, 439 trades) vs −$21.13 (no overlap, 86); scalp 15m −$1.96 vs −$10.37; extended 15m −$9.94 vs
−$25.64; and filtering to overlap only turned the 5m+15m runs from −$20.76 to +$3.99 / week (base) and from −$14.88 to
+$16.90 / week (scalp). This matches your Dec 1 observation (−1.5 of one leg ≈ −3.5 of another). It is a lead, not a
proven edge: the best result is not significant (t ≈ 1.2), leans on April 2025, and was found among ~45 configurations.

## V2-13 — TradingView CVD reset anchor (hidden divergence, 15m)
| Anchor | Trades | Avg / week | PF | Val /wk (t) |
|---|---|---|---|---|
| Daily 18:00 (V2-01) | 323 | −$12.74 | 0.74 | −$24.86 (−2.25) |
| Each session open | 317 | −$12.42 | 0.74 | −$24.07 (−2.19) |
| Weekly | 323 | −$12.74 | 0.74 | −$24.86 (−2.25) |
| Never | 323 | −$12.74 | 0.74 | −$24.86 (−2.25) |
The anchor setting is irrelevant to the result (divergence is measured over minutes, inside one anchor period).

## AMD-ES1 — entry-quality event study (matched controls, 2019–2025, minute data)
Forward move after each event in ATR units at 5 / 15 / 30 / 60 minutes vs 5 matched controls (same session, ATR ±20%,
same prior 60-minute trend), and P(+2 ATR before −1 ATR). Examples (train / validation):
* STDV −2.5 touch: forward 60 min +0.22 / −0.25 ATR vs controls +0.21 / +0.08; t (event − control) at 60 min +0.03 / −1.20;
  P(+2 before −1) 0.36 / 0.31 vs 0.34 / 0.32.
* STDV −1, −1.5, −2, −2.25, −3.5 … −4.75 touches: every |t| < 2.2, signs flip between train and validation.
* PD arrays: FVG t +1.56 / +0.10; IFVG −0.84 / −2.58 (IFVG touches are mildly WORSE than random in validation).
**Conclusion: no STDV level or PD-array touch carries forward information beyond matched random entries.** This is
the root cause behind every v1/v2 result: exits cannot rescue entries with no predictive value.

## Summary (top-line, 2026-12-02)
* Best AMD candidate (preserved): scalp V+tfB+cf+S +$16.90/week, median −$22.71, PF 1.14, max DD $3,259, val +$32.82,
  full t 1.16 — not significant, April-2025 dependent. Best extended: −$0.98/week.
* Overlap of 5m and 15m projections is the only AMD feature that helps consistently.
* The event study shows the AMD entry levels themselves have no edge over random entries in the same conditions.
* By contrast the public noise-band momentum rule (external research file, section 9) earns about +$50–55/week on the
  same costs with t ≈ 3.5–3.9 and passes the pre-registered acceptance rule.

## ES2 — event study with tick CVD (2019-07-15 → 2019-10-15, train period only), collected 2026-12-02 22:30 UTC
Forward move after each event in the trade direction, ATR(14, 1m) units, vs matched controls (same session, ATR, trend).
t = t-statistic of event minus control at 5 / 15 / 30 / 60 minutes.

| Event | n | t 5m | t 15m | t 30m | t 60m | P(+2 ATR before −1) event / control |
|---|---|---|---|---|---|---|
| STDV −1.5 touch | 117 | −1.47 | −1.88 | −1.70 | −2.68 | 0.27 / 0.33 |
| STDV −2.0 touch | 99 | −1.54 | −1.61 | −1.10 | −0.63 | 0.33 / 0.35 |
| STDV −2.5 touch | 71 | −1.47 | −1.08 | −0.95 | −0.69 | 0.35 / 0.32 |
| STDV −4.0 / −4.5 | 43 / 37 | −1.31 / −1.77 | −0.34 / −1.50 | −0.56 / −0.96 | −0.50 / −0.16 | 0.28 / 0.21 · 0.27 / 0.30 |
| Tick-CVD divergence at the zone (Pcv, swing) | 9 | −0.89 | −1.01 | −1.53 | −0.88 | 0.44 / 0.43 |
| CVD divergence, rolling (Pcv_rol) | 26 | −0.77 | −1.66 | −1.43 | −0.63 | 0.42 / 0.38 |
| CVD divergence, session (Pcv_ses) | 7 | 0.24 | 0.37 | −0.36 | 0.69 | 0.43 / 0.44 |
| New reversal PD array after −2 touch (Pc) | 89 | −0.49 | 0.74 | 1.14 | 0.62 | 0.31 / 0.30 |
| 15-minute AMD setup | 255 | 0.60 | 0.89 | 1.25 | 1.16 | 0.36 / 0.32 |
| 5-minute AMD setup | 779 | −0.31 | 0.29 | 0.16 | 0.51 | 0.32 / 0.34 |
| Liquidity sweep | 1,968 | −1.43 | −1.79 | −1.20 | −1.32 | 0.31 / 0.35 |

Reading: on tick data the STDV levels and sweeps show CONTINUATION (negative values = price keeps going against the reversal
trade), and tick-CVD divergence at the zone is not better than its controls (n is small: 7–26). No event has a positive,
significant forward edge. This matches ES1 (minute data): no predictive entry signal has been found for AMD. Per the
instruction, no further AMD parameter optimisation is done; all AMD configurations and results stay preserved.

## V2-EX2 — annotated examples of the TV-style hidden-CVD-divergence model (EXV:V+tfB+div+hid+tv, 977 trades)
8 evenly spaced examples rendered as schematic charts (ALPHA_TERMINAL_AMD_V2_EX2_tv_cvd_examples.pdf): 3 wins (+$161.02,
+$143.02, +$101.02) and 5 losses (−$11.48 to −$74.48). Two of the three wins came from STDV-box sweeps; four of five losses
had an MFE of ≤ 3 points before the stop — entries placed on the first divergence often stop out immediately.
