# STDV + CVD + PD-array lab (MNQ, 1-minute, SIMULATED)

Pre-registered 2026-11-30 (America/New_York) **before any lab result was seen**. Code: `ote_engine/stdv_lab.py`
(cloud: `ote_stdv_lab.py`), tests: `tests/test_lab.py`. Configuration A is untouched (`ote_engine/locked.py`), and the lab
does not import or change the OTE strategy apart from reusing its broker emulator, cost model and roll-safe replay.

## 1. The user's STDV tool, exactly
TradingView **Fib Retracement**, Reverse off, logarithmic scale off, Extend: don't extend. Levels:
`1, 0.5, 0, -1, -1.5, -2, -2.25, -2.5, -3.5, -4, -4.25, -4.5, -4.75` (colours: blue -1/-1.5, red -2/-2.25/-2.5,
orange -3.5, white the rest; the colours are visual groupings, **not** trading rules).

Projection formula (linear, TradingView orientation): `price(L) = p2 + (p1 - p2) * L`, where p1 is the first point
drawn (level 1) and p2 the second (level 0). Values below 0 are extensions beyond p2 in the direction p1 → p2
(TradingView's documentation: values between 0 and 1 are internal retracements, values below 0 are extensions).
Check on a chart: draw from a low (p1) to a high (p2) → -1 is one leg above the high, -2.5 is 2.5 legs above it.
These are ICT "standard deviations" (multiples of the anchor leg), **not** statistical standard deviations.

Zones: **E** -1..-1.5 (early extension), **P** -2..-2.5 (primary exhaustion hypothesis), **I** -3.5, **D** -4..-4.75.
Control levels that are *not* in the user's set: 0.75, 0.25, -0.5, -0.75, -1.25, -1.75, -2.75, -3, -3.25, -3.75, -5, -5.5;
control zones X1 -0.5..-0.75, X2 -2.75..-3.25, X3 -5..-5.5. A level or zone only has predictive value if it beats the
controls under the same conditioning (same anchors, same touch rule, same outcome labels).

## 2. Anchors (all causal, tested independently)
| id | anchor leg | established at |
|---|---|---|
| SW | confirmed 5/5 swing leg, prior opposite swing → new swing, size ≥ 1 ATR(14) | pivot confirmation bar (5 bars after the extreme) |
| SWP | SW whose end wick-swept the previous same-side swing and closed back (liquidity sweep / manipulation leg) | same |
| DSP | SW containing a candle body ≥ 1.5 ATR in its direction (displacement leg) | same |
| MSS | SW that closed beyond the previous same-side structure swing (market structure shift leg) | same |
| CONS | 30-bar range ≤ 3 ATR broken by a close (consolidation breakout) | breakout bar |
| OR | 09:30–09:59 NY opening range (both directions) | 10:00 bar |
| ASIA | 20:00–23:59 NY range (both directions) | 00:00 bar |
| CBDR | 14:00–19:59 NY range (both directions) | 20:00 bar |
| PDR | previous Globex day 18:00–17:00 high/low (both directions) | first bar of the new day |

Swing anchors live 390 bars, CONS 240, OR 360, ASIA 960, CBDR 1200, PDR 1380, and an anchor stops when price closes
beyond its p1 (level 1). A newer swing anchor of the same family and direction replaces the older one. No anchor is
ever chosen with hindsight; the most profitable swing is never selected.

## 3. Event study (STUDY jobs)
Event = the first touch of a level after the anchor is established (extensions only when reached in the projection
direction). Outcome labels, measured from the **close** of the touch bar (the earliest causal decision price):
`r1/c1` = 1 ATR reversal / continuation barrier reached first (ties within one bar count as neither), `r2/c2` the same
for 2 ATR, `nx` = the next deeper enabled level reached within 120 bars. Conditions recorded at zone touches: `sw`
liquidity sweep of the latest confirmed swing on the touch bar, `rj` close back on the approach side (rejection), PD
arrays of reversal polarity overlapping ±0.5 ATR of the level (`F` FVG, `I` IFVG, `O` OB, `B` breaker, `R` rejection
block, `P` BPR), and on tick samples `cv` (regular CVD divergence vs the anchor end, same session) and `ab` (absorption).

Reversal rate = r1 / (r1 + c1). Test: two-proportion z against the pooled control levels of the same family and period;
Holm correction across all level × family cells (and separately across zone × flag cells). **A level/zone has predictive
value only if** (a) Holm-adjusted p < 0.05 in the train period (2019-05 → 2022-12), (b) the same sign with p < 0.05 in
validation (2023-01 → 2025-08), and (c) the effect is ≥ 3 percentage points (smaller effects cannot pay MNQ costs).

## 4. Strategy models (ModelJob, ids in `stdv_lab.MODELS`)
1 A (Configuration A) · 2 L2 STDV only · 3 L3 CVD only · 4 L4 PD arrays only · 5 L5 STDV+CVD · 6 L6 STDV+PD ·
7 L7 CVD+PD · 8 L8 STDV+CVD+PD · 9 L9 +OTE · 10 L10 +sweep · 11 L11 +MSS · 12 L12 complete reversal model.
Minute-data variants without CVD (L6S, L6M, L6C), zone variants (L6D deep, L6E early, L6X / L2X **control zone X2**),
the user's named hypotheses (H1 P + CVD divergence + IFVG, H2 P + absorption + FVG, H3 D + CVD + PD), and LC (E-zone
continuation to -2). Default anchor SW; other anchors as `id@FAM`. Entry/stop/target rules are in the module.
Costs: C2_base $0.74/side + 1 tick (screening), C3_conservative $1.50/side, 2 ticks, 1-tick limit trade-through,
adverse-first intrabar path (stress). 1 whole MNQ contract, no fractional sizing.

CVD models need genuine tick data (QuantConnect trade + quote ticks, aggressor side INFERRED by the quote rule with a
tick test inside the spread; QuantConnect's MNQ data carries no exchange aggressor flag). Without tick fields they
place no trades. Candle-volume estimates are never used as CVD in the lab.

**Model acceptance (all required):** net expectancy > 0 and average weekly net > 0 (no-trade weeks included) under
C2 in both train and validation; still > 0 under C3; ≥ 100 trades in each period (tick-sample models: reported as
exploratory if fewer); weekly t ≥ 2 over the development period; no single year carrying more than 50% of the profit;
the same sign at the neighbouring anchor families / zones (stability); then the sealed holdout (2025-09 → 2026-08,
already inspected during the OTE research, so it is reported as a *secondary* check, not a fresh one) and prospective
paper trading. Selection uses train results only; validation results are reported for every model, including failures.

## 5. Periods and untouched data
QuantConnect's MNQ minute data ends 2026-09-01 (coverage run). Train 2019-05-06 → 2022-12-31, validation 2023-01-01 →
2025-08-31. 2025-09 → 2026-08 is sealed for lab finalists (`LAB_FINALISTS`) and is *not* fresh. Tick samples are small
windows (tick processing ≈ 35 s per 2019 day on the free node, 6–20× denser later); windows used for selection are listed
with each result, and unprocessed windows are kept for validation of tick models.
