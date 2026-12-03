# ALPHA TERMINAL — STDV + CVD + PD-array lab: status and pre-registered plan (2026-11-30, 21:15 NY)

SIMULATED research only. No orders, no live execution, no purchases, no Databento. Configuration A is unchanged (locked hash
check passes; the cloud self-test fingerprint b37fb9221c96e4a1 is unchanged). Nothing has been committed or pushed.

## Where things stand
* **Round-5 tick run (T1) is still running** on QuantConnect: backtest 00b94ee7…, window 2019-07-15 → 2020-06-30, 18 jobs
  (M1, M2, M3E, M4E, M3T, M4T, TF1–TF4, TF7–TF11, OFX1–OFX3). Progress 5.2% at last check (it reports progress in large
  steps). Per your spec it is being completed, not duplicated.
* **The lab is built, tested (115/115 tests pass) and uploaded** to the same QuantConnect project (bundle 5232444649653b4b,
  all 24 files verified by SHA-256 in the cloud, build succeeded). It is a separate module (`ote_engine/stdv_lab.py`)
  that does not change Configuration A.
* **A run queue is active in the QuantConnect tab**: when T1 finishes, it automatically launches the five lab runs below,
  one at a time (free tier = one node), and stores each log. Please keep the Claude desktop app open and the Mac awake.

## Your exact STDV tool (implemented and tested)
TradingView Fib Retracement, Reverse off, log off, linear: `price(L) = p2 + (p1 - p2) × L`, with p1 = first drawn point
(level 1) and p2 = second point (level 0); negatives are extensions beyond p2. Levels: 1, 0.5, 0, -1, -1.5, -2, -2.25,
-2.5, -3.5, -4, -4.25, -4.5, -4.75. Zones: E -1..-1.5, P -2..-2.5, I -3.5, D -4..-4.75.
Quick check on your chart: draw from a low to a high → -1 should sit exactly one leg above the high. If your -1 appears
BELOW the low instead, tell me (that would mean your drawings are made high→low for longs, and I would flip the anchor).
**Controls:** the same statistics are measured at levels you do NOT use (0.75, 0.25, -0.5, -0.75, -1.25, -1.75, -2.75,
-3, -3.25, -3.75, -5, -5.5). Your levels only count as predictive if they beat these controls.

## Anchoring methods (9, each causal and tested separately — no hindsight swing picking)
SW confirmed 5/5 swing leg · SWP leg ending in a liquidity sweep (manipulation leg) · DSP leg with displacement ·
MSS leg that shifted structure · CONS consolidation breakout · OR 09:30–09:59 · ASIA 20:00–23:59 · CBDR 14:00–19:59 ·
PDR previous Globex day high/low. Practitioner sources anchor ICT projections to the manipulation leg, CBDR, Asian range
or opening range; there is no peer-reviewed evidence for the levels, so they are treated as hypotheses.

## PD arrays (objective definitions)
FVG (3-bar gap ≥ 0.1 ATR), IFVG (FVG closed through → polarity flipped), order block (last opposite candle before a body
≥ 1.2 ATR that closes beyond it), breaker (OB closed through), rejection block (wick ≥ 50% of a confirmed pivot bar),
BPR (overlap of opposite FVGs). Mitigation blocks are not implemented yet (no objective definition agreed).
All are confirmed at the close of the completing bar and invalidated by a close through.

## Order flow (genuine ticks only)
CVD = session-anchored running sum of inferred buyer- minus seller-initiated volume from QuantConnect trade + quote ticks.
**Aggressor side is INFERRED** (quote rule against the prevailing exchange bid/ask, tick test inside the spread);
QuantConnect's MNQ data has no exchange aggressor flag. Candle-volume estimates are never used as CVD in the lab; CVD
models place no trades without tick data. Tick data is only feasible in samples on the free tier (≈ 35 s per 2019 day,
6–20× denser in later years).

## Queued runs (automatic, development period 2019-05 → 2025-08, minute data, C2_base costs $0.74/side + 1 tick)
1. LAB-S1 event study: SW, SWP, DSP anchors
2. LAB-S2 event study: MSS, CONS, OR
3. LAB-S3 event study: ASIA, CBDR, PDR
4. LAB-M1 models: A (baseline), L2 STDV only, L4 PD only, L6 STDV+PD, L6S +sweep, L6M +MSS/displacement
5. LAB-M2 models: L6C complete-minus-CVD, L6D deep zone, L6E early zone, L6X / L2X control zone, LC -1 continuation
Then a tick run on the T1 window: study with CVD divergence / absorption flags + CVD models L3, L5, L7–L12, H1–H3.

## Pre-registered acceptance rules (fixed before any result)
Level/zone predictive value: Holm-adjusted p < 0.05 vs controls in train (2019-05 → 2022-12), same sign with p < 0.05 in
validation (2023-01 → 2025-08), effect ≥ 3 percentage points. Strategy: positive net expectancy and average weekly net
(no-trade weeks included) in train AND validation under base costs, still positive under conservative costs, ≥ 100 trades
per period, weekly t ≥ 2, no year carrying > 50% of profit, stable at neighbouring settings. The 2025-09 → 2026-08 period
was already inspected, so it is only a secondary check; QuantConnect's data ends 2026-09-01, so truly fresh validation
needs prospective paper trading.
