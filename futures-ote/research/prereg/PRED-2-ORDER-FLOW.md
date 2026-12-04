# Pre-registration: PRED-2 tick-level order-flow information study (2026-12-04)

**Owner direction.** "ALPHA TERMINAL — New Information Sources and Profitability Research" (2026-12-04): PRED-2 first,
then event-conditioned research. Use an information study to decide whether further backtesting is justified; select
tick windows before inspecting results; separate observed from inferred information; test seconds, minutes and longer
intraday horizons; a predictive signal must also survive spreads, commissions, slippage, delays, conservative fills
and decay; no strategy that depends on unrealistic latency.

**Timing.** Code (`amd/of.py`, `qc/main.py` parameter `pred2`), tests (`tests/test_of.py`,
`tests/test_cloud_amd_imports.py`) and this document are committed **before any PRED-2 run**, including the data probe.

## 1. Literature and prior

- **Cont, Kukanov & Stoikov (2014), "The Price Impact of Order Book Events"**, J. Financial Econometrics 12(1) (arXiv
  1011.6402). Order-flow imbalance (OFI) at the best quotes explains **contemporaneous** 10-second mid-price changes in
  50 US stocks (average R² ≈ 65%, level-1 TAQ data, one month), with a slope inversely proportional to depth. The
  paper is in-sample and contemporaneous: it reports no out-of-sample prediction.
- **SSRN 2702117** (supplied by the owner): the page refused automated access (HTTP 403) and no other copy could be
  identified, so its content is **not used** here. If the owner supplies the title or a copy, it will be added as a
  note referencing this document.
- Related evidence already summarised in `reports/2026-12-03_new_direction_data_feasibility.md`: level-1 queue
  imbalance and the microprice predict the **next** mid-price move (about one tick); signed order flow has some
  short-horizon persistence; all of these are small next to a taker's round-trip cost.

**Prior, stated in advance.**
- Contemporaneous OFI will explain a large share of 10-second mid changes (a data and code check, not an edge).
- Predictive information will exist at 10 seconds and decay quickly; at 5 minutes and beyond it will be small.
- After the spread, commissions, one-tick slippage and a one-second delay, **no trading rule is expected to be
  profitable**. A failure is the expected outcome and will be reported as such.

## 2. Data: what is observed and what is inferred

QuantConnect free tier, US Futures (AlgoSeek), MNQ, **tick resolution**: exchange trade ticks and level-1 quote ticks,
front contract only, regular trading hours (09:30–16:00 New York), development period only (the spent 2025-09 →
2026-08 holdout is not used). There is **no depth beyond the best bid / ask, no order or queue identity, no exchange
aggressor flag** in this data; none is claimed.

| Information | Status | How |
|---|---|---|
| Best bid / ask price and size, quote update times | **Observed** | quote ticks (each updates one or both sides) |
| Trade price, size and time; trade count | **Observed** | trade ticks |
| Spread and spread changes | **Observed** | from the best quotes |
| Queue (size) imbalance, microprice | **Observed** quantities, model-based use | (bid size − ask size) ÷ sum; Stoikov's size-weighted mid |
| Trade arrival intensity | **Observed** | trade counts |
| Aggressor side, signed volume, cumulative volume delta | **Inferred** | quote rule against the prevailing quotes; tick test inside the spread |
| Order-flow imbalance (OFI) | **Inferred** from observed quote changes | Cont et al.'s event rule; a cancel and a trade of the same size look identical |
| Order-flow persistence, price / flow divergence, absorption | **Inferred** | functions of the above |

## 3. Sample weeks (fixed now, before any data is seen)

- One week per quarter: Monday–Friday of the week holding the **second Wednesday of the second month** of each quarter
  (February, May, August, November), 2019-Q3 → 2025-Q2: **24 weeks** (`amd/of.py` `of_weeks`).
- Those weeks lie 4–6 weeks before each quarterly expiry, so the front contract is unambiguous and no roll occurs.
- Days with fewer than 90% valid one-minute quote snapshots from 10:00 (holidays, partial sessions, data gaps) are
  skipped and counted, never filled.

**Data probe (`pred2=COV`, `pw=FIRST2`).** It reports only tick counts, valid days, runtime and the contemporaneous OFI
check (section 6, C0). No forecast is computed. Its runtime decides the sample before any forecast is seen:
- **ALL 24 weeks** if the projected single-backtest runtime (probe runtime per week × 24 × 1.5 for feature work) is at
  most 90 minutes;
- otherwise **HALF** (every second week, 12 weeks);
- if even HALF is projected above 90 minutes, PRED-2 is reported as **not feasible on the free tier**, with no forecast run.

The whole study runs in **one backtest** (`pred2=INFO`) so the walk-forward can carry coefficients from earlier weeks to
later ones; tick data is loaded only for the sample weeks (universe filter).

## 4. Decisions, features and labels

**Decision times.** Every 10 seconds (10-second horizon) or every 60 seconds (all others), 10:00:00 → 15:30:00. The
first 30 minutes of each session are warm-up for the causal scales. Every feature uses only ticks before the decision
time.

**Features (17; winsorised at ±10).**

| Group | Feature | Definition |
|---|---|---|
| P (price only, the control) | RET60, RET300 | mid change over the last 60 s / 300 s ÷ the day's mean absolute 60 s / 300 s change so far |
| | RETD | mid change since the open ÷ (300 s scale × √(elapsed / 300 s)) |
| O (observed level 1) | QI | (bid size − ask size) ÷ (bid size + ask size) |
| | MPD | microprice − mid, in ticks |
| | SPR | spread in ticks − 1 |
| | DSPR | mean spread over the last 60 s − over the last 30 min |
| | INT | log((trades in the last 60 s + 1) ÷ (mean trades per 60 s over the last 30 min + 1)) |
| F (inferred flow) | OFI10, OFI60, OFI300 | OFI over the last 10 / 60 / 300 s ÷ (day-so-far mean absolute 10 s OFI × √blocks) |
| | TI60, TI300 | signed volume ÷ volume, last 60 / 300 s |
| | CVD | session signed volume ÷ session volume |
| | PERS | sign(OFI10) × share of the last six 10-second blocks with the same OFI sign |
| | DIV | TI300 − tanh(RET300): flow not matched by price |
| | ABS | TI300 ÷ (1 + abs(RET300)): flow absorbed without a price move |

**Labels.** The future mid change divided by the causal scale for that horizon (winsorised at ±10):
- H10, H60, H300, H1800: 10 seconds, 1 minute, 5 minutes, 30 minutes;
- EOD: to 15:59:00.

## 5. Models and walk-forward

- Ridge regression on standardised features, λ = 0.001 × n, **fixed** (no tuning).
- Feature sets: **P** (price only), **PO** (P + observed), **PF** (P + inferred flow), **ALL**.
- Walk-forward by sample week. Week *k* is predicted by a model fitted on all earlier sample weeks, with at least 4
  weeks of training. With 24 weeks that gives 20 out-of-sample weeks.
- Statistics are computed inside QuantConnect from summary moments (Σxxᵀ, Σxy, Σy² per week and horizon). Only
  R² values, t-statistics and trade totals are exported.
- Also exported, for information only: the single-feature out-of-sample R² for every feature, and the in-sample R² of
  ALL.

## 6. Acceptance

### C0. Data check (probe and study)

The contemporaneous regression of the 10-second mid change on the same block's OFI should show a clearly positive slope
and R² ≥ 0.10. If it does not, the OFI construction or the quote data is suspect: that is reported and **no predictive
conclusion is drawn**.

### I. Information gate (per horizon; 5 tests; one-sided Bonferroni z\* = 2.33)

A horizon is **order-flow informative** when both hold:
1. pooled out-of-sample R² of ALL > 0;
2. the weekly gain of ALL over P (each week's (SSE_P − SSE_ALL) ÷ SSE_baseline) has mean > 0 with t > 2.33 across
   the out-of-sample weeks.

PO and PF are reported against P to separate observed from inferred information.

### E. Trading economics (horizons H300, H1800, EOD; model ALL)

**Rule.**
- At each decision time, spaced one horizon apart so positions never overlap:
  - H300: every 5 minutes;
  - H1800: every 30 minutes;
  - EOD: once a day at 12:00, exit at 15:59.
- Forecast in points = model forecast × causal scale.
- Trade 1 MNQ in the forecast direction only when abs(forecast) exceeds the estimated round-trip cost: the current spread
  + 2 ticks + the commission in points.

**Conservative fills.**
- Entry is a market order filled at the quoted ask (long) or bid (short) **one second after** the decision, plus one
  tick.
- Exit is filled the same way one second after the horizon ends.
- Commission is $1.48 per round turn.
- Gross mid-to-mid profit and loss is reported alongside, so the spread's cost is visible.

**Stress.** Two ticks per side, and a five-second delay.

**H60 is information only.** It is evaluated the same way, but one-minute holding periods hundreds of times a day are
treated as a microstructure strategy and are not eligible. H10 is not traded: that would be high-frequency trading.

**A horizon is eligible only if it passed the information gate I.** All must hold:

| Code | Criterion |
|---|---|
| E1 | Mean weekly net over all out-of-sample weeks (weeks without trades count as 0) > 0, with t ≥ 3.0 |
| E2 | Net > 0 in both halves of the out-of-sample weeks (before 2023 / from 2023) |
| E3 | Profit factor ≥ 1.1 and at least 100 trades |
| E4 | Net > 0 under both stresses (2 ticks per side; 5-second delay) |

- **If all pass:** a development signal only. It then needs a strategy backtest on more weeks (its own
  pre-registration) and prospective validation after 2026-09-01. Account survival cannot be estimated from 20 separate
  weeks, so it is not reported as if it could.
- **If not:** reported as a failure. Nothing is re-tuned: features, scales, horizons, ridge, cost threshold or weeks.

**Multiple testing.** +3 tradable trials (H300, H1800 and EOD for ALL). The total becomes ≈ 173. P is a control.

## 7. Limits

- Level 1 only. True depth imbalance is not researchable on the free tier.
- 24 weeks (≈ 115 sessions) are a sample, not the whole history. Weekly figures from separate weeks must not be
  extrapolated to a year.
- The quote rule misclassifies some trades. The aggressor side is an inference.
- Simulated market fills at the touch ignore queue position and partial fills beyond the best quote. One MNQ is small
  next to typical best-quote sizes.
