# ALPHA TERMINAL — AMD + STDV + CVD + PD-array strategy: build status (2026-11-30, 22:10 NY)

SIMULATED research only. No orders, no live execution, no purchases, no Databento. Nothing committed or pushed.
Configuration A and every previous strategy are untouched.

## What exists now
* **Independent module** `amd/core.py` + `amd/model.py` (no OTE levels, no Configuration A settings, no OTE logic — a
  test checks the source). It reuses only infrastructure: ATR, tick rounding, broker emulator, roll-safe replay, data.
* **Own QuantConnect project**: "ALPHA AMD Strategy Research (MNQ 1m)" (id 40263902). 23 files, each verified by
  SHA-256 in the cloud; build succeeded. The OTE project is unchanged in behaviour.
* **Tests: 139/139 pass** (24 new AMD tests): 5m/15m candles equal a pandas resample and are never used before they
  close; setups, liquidity pools and PD arrays are identical when future bars are removed (no lookahead); CVD sums
  check out and CVD configs place no trades without genuine tick data; stops only tighten; 1 whole contract;
  cloud stream = local reference; the 2025-09→2026-08 period is sealed.
* Full pre-registration (definitions, assumptions, acceptance rules, experiment list): `AMD.md` in the repo.

## How your discretionary rules were translated (assumptions marked)
* **Accumulation** (5m/15m): the longest window of 8–48 candles that is compressed for its length, mostly overlapping
  candles, low net directional movement and ≥ 2 reactions at each boundary. No fixed length.
* **Manipulation leg**: wick to wick, from the last opposite 5m/15m swing to the new extreme, and it must SWEEP liquidity
  known before the leg began (accumulation high/low, prior HTF swing, prior Asia/London/NY session high/low, or previous
  day high/low) and then close back inside (raid / failed breakout). A plain breakout never qualifies. Strict AMD
  requires the accumulation boundary to be the swept liquidity; the `liq` variant accepts any swept pool.
* **STDV**: your exact levels; TradingView orientation with p1 = leg origin, p2 = manipulation extreme, so -1 … -4.75
  extend the manipulation (reversal/entry zones E -1..-1.5, P -2..-2.5, I -3.5, D -4..-4.75). ASSUMPTION: you draw from
  the origin to the extreme. If you draw extreme → origin instead, tell me and I flip it.
* **Distribution**: early = 1m rejection close, displacement, or 1m structure shift; full confirmation not required.
* **CVD**: genuine QuantConnect trade+quote ticks; buyer/seller side INFERRED (quote rule, tick test inside the spread);
  no exchange aggressor flag exists in this data. Tracked: unclassified volume, tick-test-only classification (sensitivity),
  volume classified against quotes older than 2 s (stale), session/rolling/swing-anchored/normalised CVD, contract rolls
  (no CVD crosses a roll). Divergence = price makes the new extreme, CVD does not. Hidden divergence = separate experiment.
* **PD arrays**: your four only — FVG, IFVG, order block, rejection block.
* **Entry models**: A immediate at the zone · B reaction (rejection / CVD / displacement / structure shift) · C a NEW
  1-minute PD array after the reaction · D adaptive (fixed in advance: immediate when external liquidity sits inside the
  zone, otherwise C).
* **Stops/targets** fixed before entry: stop beyond the manipulation/exhaustion extreme (or PD-array invalidation);
  targets = STDV 0 (manipulation extreme), 0.5, 1, internal swing, external liquidity, or opposing PD array; optional
  minimum R:R. **Break-even** at 50% of the way to target (from the next bar, plain or cost-adjusted).
  **Recursive AMD trailing**: a new AMD cycle during the trade moves the stop to its manipulation extreme and its STDV
  levels become milestones; the stop trails to the previously crossed level (optionally extends the target to -2.5).
  No partial exits, stops never widen.
* **Sessions** (ASSUMPTION, DST-aware): Asia 20:00–23:59 NY, London 08:00–11:59 London time, NY AM 09:30–11:59,
  NY PM 13:30–15:59; opening window = first hour. A session open never creates a trade by itself.
* **Execution**: $0.74/side, 1 tick slippage on stops, **a limit only fills if price trades 1 tick through it**,
  adverse-first ordering inside a candle; stress $1.50 + 2 ticks and $2.00 + 4 ticks.

## Run queue (automatic, one at a time on the free node)
The previously started tick run (T1, OTE order-flow) is still running (≈ 6 more hours) and is being completed as you
asked earlier. Then, automatically:
1. AMD-EX1/EX2/EX3: annotated, timestamped examples (Jan–Jun 2024) for models C, B and A — accumulation box, swept
   liquidity, wick-to-wick leg, all STDV level prices, touch, extreme, PD array, entry, stop, target, break-even, exit.
   You will be able to check them on your TradingView chart at the given New York times.
2. AMD-T0 / T0X: tick pipeline check (2 weeks of July 2019): CVD variants + CVD examples.
3. AMD-D1–D3: full development period 2019-05 → 2025-08 on minute data for every non-CVD comparison
   (AMD+STDV, +PD arrays, immediate / reaction / additional-array / adaptive entries, strict vs any-liquidity
   manipulation, 5m vs 15m vs combined anchoring, zones E/P/I/D).
4. STDV level study (SW/SWP/DSP anchors) from the earlier lab.
Every result — passes and failures — will be reported with average and median weekly profit, PF, drawdown, trades,
gross and net expectancy, by year, session, zone, PD array, entry model and timeframe.

## Honest limits
* Full tick-level CVD for 2019–2026 is not possible on the free node (≈ 35 s per 2019 day, 6–20× slower in later
  years); CVD comparisons run on tick samples, non-CVD comparisons on the full minute history.
* No genuinely untouched historical data remains (QuantConnect's MNQ data ends 2026-09-01 and 2025-09→2026-08 was
  already inspected). Final validation of any surviving configuration must be prospective paper trading.
