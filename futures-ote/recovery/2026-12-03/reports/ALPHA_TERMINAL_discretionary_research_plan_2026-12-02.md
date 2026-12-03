# ALPHA TERMINAL — Discretionary Strategy Intelligence: research plan (2026-12-02)

Response to the brief "Discretionary Strategy Intelligence & Profitability Research". SIMULATED research only:
MNQ, QuantConnect Cloud (free tier), no Databento, no purchases, no live execution, no OTE logic, no commits or pushes.
Your exact STDV settings (1, 0.5, 0, −1, −1.5, −2, −2.25, −2.5, −3.5, −4, −4.25, −4.5, −4.75; wick-to-wick, linear,
Reverse off, log off) and 5m/15m anchoring with 1m execution stay fixed throughout.

## 0. Where we are (evidence, not assumptions)
* 49 AMD v1 configurations: best +$12/week on 1 contract, validation ≈ 0, MFE curve indistinguishable from a random walk.
* Tick CVD test (v1, Jul 2019 – Jun 2020): regular divergence cut 439 trades to 11 (−$0.17/week); unfiltered −$74.63/week.
* V2-01 (first v2 result, 2019–2025): hidden divergence −$12.74/week, regular −$8.33, either −$7.03; no $1,000 winner on
  1 contract; Builder 25k pass rate 0–0.3% (most evaluations neither pass nor breach in 60 days).
* 13 more v2 runs are queued and running untouched (tick vs TradingView CVD, structural stops, 5m+15m overlap, scalp vs
  extended, AMD trailing, break-even, targets, CVD anchors, annotated examples). They are reviewed before any change.

## 1. Hard constraint the data imposes on charts and reference setups
* QuantConnect's terms do not allow exporting raw market data, so charts are drawn from the algorithm's own records
  (timestamps, leg prices, STDV levels, sweep points, CVD readings, PD-array bounds), not candle-by-candle prices.
* QC MNQ data ends 2026-09-01; your reference trades (Nov 25 – Dec 1 2026) cannot be replayed there. They are used
  as structural templates; I search the available history for setups with the same characteristics.
* Best route to replicate your decisions: I give you a list of timestamps per sampled setup; you open each in
  TradingView and mark it take / skip / scalp / extended. Your labels then become the ground truth the recognition model
  is scored against. This is optional; without it, the dataset is labelled by objective outcome and rule audit only.

## 2. Batches (each: weakness → hypothesis → acceptance criteria → implement → verify → backtest → compare → keep all)

**B0 — Finish and review V2 (running).** Report every configuration with the full metric list, separate scalp and
extended, flag changes that raise expectancy versus changes that only cut trade count (compare net expectancy per trade
and per week, not totals).

**B1 — Entry quality before exits.** Weakness: entries look random. Test: for each v2 entry type, forward movement at
5/15/30/60 minutes, MFE, MAE, P(1R/2R/3R/5R), time to each, P(structural invalidation first), against 5 matched controls
(same session, ATR ±20%, same prior 60-minute trend). Accept an entry type only if P(≥2R before stop) beats controls
after Holm adjustment on train AND keeps the sign in validation. If none does, exits cannot rescue it.

**B2 — Discretionary setup dataset (80 setups).** Objective stratified sample from all candidate 5m/15m manipulation legs
(not hand-picked): by year × session × outcome, including taken winners, taken losers, rejected setups, weak/strong
divergence, scalp-type and extended-type moves, look-alikes with different outcomes, and 10 random "no setup" windows.
Two views each: decision time (only information before entry) and outcome (separately). Recorded fields: timestamp,
session, direction, accumulation range, manipulation leg, swept liquidity, STDV anchors/levels, CVD reading,
PD arrays, proposed entry, structural stop, internal/external targets, scalp/extended class, accept/reject reason.

**B3 — AMD recognition audit.** Hypotheses: the algorithm (a) picks the wrong manipulation leg (any 5m/15m fractal pair
qualifies), (b) confirms it too late (2-bar fractal on the HTF), (c) treats ordinary consolidation as accumulation.
Measure on B2: leg-selection agreement with your labels (if provided), confirmation delay in minutes, and how often the
−2.5 level had already been reached before the leg was confirmable (missed entries). No retrospective swing selection.

**B4 — CVD interpretation.** Test regular/hidden divergence on both CVD types, plus absorption (large opposing delta with
no price progress) and exhaustion (delta spike followed by no follow-through), measured on the relevant swings (touch
extreme vs the manipulation extreme) instead of the first post-touch extreme. Value is incremental only: same setups
with vs without the CVD condition; accept only if expectancy per trade rises on train and validation.

**B5 — Setup scoring.** Features: range quality, leg strength/displacement, swept-liquidity significance, STDV location,
overlapping projections, CVD strength, PD-array quality, HTF context, session, structural reward/risk. Compare
(1) current binary rules, (2) equal-weight score, (3) weights from train-period univariate evidence, (4) context-specific
scores, (5) logistic regression with few features. Calibrate on 2019-05 → 2022-12 only; accept a score only if
forward returns rise monotonically across score quintiles in 2023-01 → 2025-08 and net expectancy of the top quintile
is positive after costs.

**B6 — Context.** Pre-entry regime tags (range vs trend from HTF structure and ATR percentile, recent manipulation size,
active projection overlap, secondary AMD cycle). Check which setup type works in which context using B1 metrics.

**B7 — Trade management.** For every break-even exit in the 50% rule run, check whether the original target would have
been hit before the original stop (counterfactual from the same price path). Compare no BE / 50% / structural BE and
AMD trailing on entries that pass B1 only.

**B8 — Large winners, feasibility.** On 1 MNQ, $1,000 = 500 points; within Builder 25k limits (20 micros, $1,000
maximum loss), a 37-point structural stop allows about 3 micros at $250 risk per trade, so a $1,000 winner needs about
167 points (~4.5R). Measure how often 5m/15m distribution legs of that size occur, whether they were recognizable before
entry, how much the algorithm captures, and survival through losing streaks between large winners. No sizing until
B1/B5 show positive expectancy.

**B9 — Combined portfolio.** Only after a scalp and an extended model each pass validation: one chronological
simulation on one $25k account (shared risk budget, contract cap, conflicting positions, duplicates, daily loss
limit, EOD trailing drawdown, consistency, 16:10 flat).

## 3. Reporting (every configuration)
Total net, arithmetic and median weekly net (no-trade weeks = 0), weekly % of $25k, monthly and quarterly P&L, PF, gross
and net expectancy, max drawdown, win rate, trades, average winner/loser, largest winner/loser, $1,000–$3,000 winner
counts, average stop, realized R:R, MFE/MAE, session and year splits, scalp vs extended, evaluation pass and breach
rates, weekly t-statistic, exact coverage, benchmarks at $250 / $500 / $1,000 / $2,000 / $3,000 per week.

## 4. Stopping rule
If B1 and B5 find no entry or score with predictive value that survives validation, I will report that this AMD +
STDV + CVD + PD-array rule set shows no reliable edge on available MNQ data, rather than continue changing thresholds.
