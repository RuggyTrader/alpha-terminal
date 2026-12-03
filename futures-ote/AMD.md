# ALPHA TERMINAL — AMD + STDV + CVD + PD-array strategy (independent research module)

Pre-registered 2026-11-30 21:45 (America/New_York), **before any AMD backtest result existed**. SIMULATED research only:
no orders, no live execution, no purchases, no Databento. Code: `amd/core.py`, `amd/model.py`; tests: `tests/test_amd.py`;
QuantConnect project **ALPHA AMD Strategy Research (MNQ 1m)** (id 40263902), bundle built by
`python qc/build_bundle.py --profile=amd` into `qc/cloud_amd/` (23 files, SHA-256 manifest verified in the cloud).

**Independence.** The module contains no OTE entry levels, no Configuration A settings and no OTE logic (a test greps the
source for OTE ratios / imports). It reuses only generic infrastructure: ATR, tick rounding, the broker emulator (limit
entry + bracket), the roll-safe contract replay, and QuantConnect data access. Configuration A is untouched.

## 1. Data and timeframes
MNQ only (native micro contract, $2/point, 0.25 tick), individual contracts with raw prices, front contract chosen from
the previous day's volume, 10-day warm-up per roll segment (shared, tested infrastructure). Coverage: 2019-05-06 →
2026-09-01 (QuantConnect's last MNQ minute bar). 5- and 15-minute candles are built from 1-minute bars, clock-aligned;
a higher-timeframe candle is used only from the 1-minute bar that completes it (or the next bar if its last minute had
no trades) — tested against a pandas resample and for availability. Execution is 1-minute only.

## 2. Objective definitions (assumptions the user has not confirmed are marked ASSUMPTION)
* **Accumulation** (HTF): the longest window of N ∈ {8, 12, 16, 24, 36, 48} HTF candles with compression
  (height ≤ 0.9·ATR14·√N), overlapping candles (≥ 60% of consecutive pairs overlap), low directional efficiency
  (|net| / path ≤ 0.35) and repeated boundary reactions (≥ 2 highs in the top 20% and ≥ 2 lows in the bottom 20%).
  Variable length, no fixed swing length. Thresholds are ASSUMPTIONS to be varied in stability tests.
* **Liquidity pools**: accumulation box high/low (internal), confirmed HTF fractal swings (external), completed session
  highs/lows (Asia, London, NY AM, NY PM), previous Globex-day high/low. Each pool is known from a causal time and is
  "taken" at the first bar that trades through it.
* **Manipulation leg** (5m or 15m, wick to wick): an HTF fractal (2 bars each side) confirms an extreme; the leg runs
  from the latest opposite fractal (p1) to that extreme (p2); the extreme traded through a pool that was known and
  untaken when the leg began, and an HTF candle closed back on the original side of that pool before the extreme was
  confirmed (raid / failed breakout — a simple breakout does not qualify). Leg 0.75–8 HTF ATR. Strict AMD (default):
  an accumulation box completed before the leg began and its boundary is among the swept pools. Variant `liq`: any pool.
* **STDV**: the user's exact levels 1, 0.5, 0, −1, −1.5, −2, −2.25, −2.5, −3.5, −4, −4.25, −4.5, −4.75; TradingView Fib
  Retracement orientation (Reverse off, linear): price(L) = p2 + (p1 − p2)·L with p1 = leg origin and p2 = manipulation
  extreme, so negative levels extend the manipulation and are the candidate reversal / entry zones
  (E −1..−1.5, P −2..−2.5, I −3.5, D −4..−4.75). ASSUMPTION about orientation: the user draws from the origin to the
  extreme; if the user draws the other way, the anchor is flipped and the study rerun.
* **Distribution**: early evidence = 1-minute rejection close back through the zone edge, displacement (body ≥ 1.2 ATR),
  1-minute market-structure shift (close beyond the latest 3/3 swing confirmed before the extreme); full distribution is
  not required for entry.
* **CVD (genuine ticks only)**: QuantConnect trade + quote ticks; aggressor side INFERRED by the quote rule against the
  prevailing exchange bid/ask, tick test inside the spread; unclassified volume (no quote yet) kept separately; the
  tick-test-only classification (`bt/st`) and volume classified against quotes older than 2 s (`zq`) are recorded for
  sensitivity. QuantConnect's MNQ data has **no exchange aggressor flag**; inferred direction is not exchange-reported
  direction. CVD variants: session-anchored (reset 18:00 NY), swing-anchored (continuous within the contract segment),
  rolling 60-minute, normalised by traded volume, tick-test only. Regular divergence: the new extreme vs the
  manipulation extreme with CVD not confirming; hidden divergence recorded as a separate experiment. Contract rolls:
  each contract segment has its own CVD; no CVD crosses a roll. Candle-volume estimates are never used.
* **PD arrays** (the user's four): FVG (3-candle gap ≥ 0.1 ATR), IFVG (an FVG closed through, polarity flipped), order
  block (last opposite candle before a displacement body ≥ 1.2 ATR closing beyond it), rejection block (wick ≥ 50% of a
  confirmed 3/3 pivot candle). Confirmed at the close of the completing candle; invalidated by a close through; retests
  counted; displacement recorded.
* **Sessions** (ASSUMPTION, DST-aware via zoneinfo): Asia 20:00–23:59 NY, London 08:00–11:59 London time, NY AM
  09:30–11:59 NY, NY PM 13:30–15:59 NY; opening window = first 60 minutes. A session opening never creates an entry.

## 3. Entry models
A immediate (limit at the zone's near edge as soon as the projection exists; stop a quarter leg beyond the zone's far
edge) · B reaction (confirmations observed on a closed 1-minute bar; limit at that close, 5-bar life) · C additional PD
array (a new FVG/IFVG/OB/RB of reversal polarity forms after the touch; limit at its near boundary, 30-bar life) ·
D adaptive, fixed now: immediate when an untaken external liquidity pool lies inside the zone (± a quarter leg) at the
time the projection exists, otherwise C. Discipline: one position, no pyramiding, at most one order per setup, no
chasing (unfilled orders expire), stops only tighten, fixed 1 contract, optional circuit breaker after two full-risk
losses in a session (`cb`, research safeguard only).

## 4. Risk
Stop (fixed before entry): beyond the post-touch extreme by 0.1 ATR (structural manipulation/exhaustion extreme), or
`stpd` PD-array invalidation. Targets (fixed before entry): S0 level 0 (the manipulation extreme) default; S05, S1 (leg
origin), I internal 1m swing ≥ 1R, E external pool ≥ 1R, P opposing PD array ≥ 1R; optional minimum R:R 1.5/2/3.
Break-even at 50% of entry→target, applied from the next bar (conservative), plain or cost-adjusted. Trailing: SI
internal swings, SE HTF swings, SP new PD arrays, R recursive AMD (a new strict AMD setup in the trade's direction:
stop to its manipulation extreme; its reversed projection's levels become milestones and the stop trails to the
previously crossed level), RX = R and the target extends to the new −2.5 milestone. No partial exits.
Execution baseline: $0.74/side, 1 tick on stops/forced exits, **limits need a 1-tick trade-through** (touch ≠ fill),
adverse-first intrabar path. Stress: $1.50 + 2 ticks (`@S`), $2.00 + 4 ticks (`@X`).

## 5. Acceptance (all required)
Net expectancy > 0 and average weekly net > 0 (all weeks, no-trade weeks = 0) in train (2019-05 → 2022-12) AND
validation (2023-01 → 2025-08) at baseline costs; still > 0 at `@S`; ≥ 100 trades per period (tick samples: exploratory);
weekly t ≥ 2 over the development period after Holm adjustment for the number of configurations tried; no single year
> 50% of profit; top 5% of trades < 50% of profit; same sign at neighbouring settings (zone, timeframe, thresholds);
max drawdown < 25 × average weekly profit. Then the frozen configuration is run once on 2025-09 → 2026-08 (already
inspected during OTE research → secondary check only) and in prospective paper trading (the only genuinely untouched data).

## 6. Pre-registered experiment list (C-ids in amd/model.py)
1 AMD+STDV `C01` · 2 +CVD `C02` · 3 +PD `C03` · 4 +CVD+PD `C04` · 5 +BE `C05` · 6 +recursive trailing `C06` ·
7 immediate `C07` · 8 reaction `C01`, `C08` · 9 additional PD `C03` · 10 15-minute anchoring `C10` · 11 5m inside 15m
zone `C11` · adaptive `C0D`. Modifiers (`+`): be/bec, tf15, x15, zE/zP/zI/zD, tS0/tS05/tS1/tI/tE/tP, rr15/rr2/rr3,
trR/trRX/trSI/trSE/trSP, ow/ss, cb, liq, cvses/cvswg/cvrol/cvnrm/cvtk, bA–bD, rj/mss/disp, stpd, pdF/pdI/pdO/pdR.
Minute-data runs cover every non-CVD comparison over the whole development period; CVD comparisons run on tick samples
(full tick history is not feasible on the free node: ≈ 35 s per 2019 day, 6–20× denser later).
Annotated examples (`EX:` jobs) are produced and checked before the multi-year runs are interpreted.
