# Pre-registration: VS-1 volatility-scaled sizing of NB-1 and ORB-T (2026-12-03)

**Timing.** Written and committed before any VS-1 computation. This is the **final** optimisation study on NB-1 and
ORB-T. If it fails, no further sizing, filter or exit work on them is queued. Both remain frozen controls.

## Question

Can sizing each trade inversely to the strategy's recently realised risk raise profit per unit of drawdown, out of
sample? The trade signals stay unchanged.

**Why it might work:**
- Volatility-managed portfolios (Moreira & Muir 2017, JF) raise Sharpe ratios because volatility is persistent and is
  not matched by higher returns.
- NB-1 and ORB-T losses cluster in high-volatility regimes (2020, 2022).

## Data

**Inputs:** the verified trade exports, 1 MNQ per trade, cost B:
- `recovery/2026-12-03/results/dumps/NB.json`: 1,193 trades;
- `recovery/2026-12-03/results/dumps/OT.json`: 761 trades.

Each trade carries its exit day, net (+$0.02 rounding correction) and adverse excursion.

**Split:**
- train: exit before 2023-01-01;
- validation: on or after.

## Rules (`research/volsize.py`; contracts are integers 0–3)

**Risk estimate.** `s_i` uses only trades whose exit day is **before** trade i's day. It is computed over the last 20
such trades. Before 20 prior trades exist, size is 1 contract.

| Rule | Risk estimate `s_i` | Contracts |
|---|---|---|
| **VS-SD** | standard deviation of net P&L per contract | `clip(round(R / s_i), 0, 3)` |
| **VS-MAE** | mean adverse excursion per contract | `clip(round(R / s_i), 0, 3)` |

**Calibration of R.** For each rule × strategy, `R` is set **on train only**, so that the mean contract count on train
is 1.00. It is found by bisection, then frozen.

**P&L and MAE scale linearly with contracts.** That is exact for MNQ: commission and slippage are per contract.

## Baseline

The fixed 1-contract frozen strategy, on the same trades.

## Acceptance (validation half; each rule × strategy is judged separately; 4 tests)

1. `ret_dd` (52 × weekly mean ÷ max closed drawdown, both within validation) ≥ **1.20 ×** the baseline's validation
   `ret_dd`.
2. Validation weekly t ≥ the baseline's validation t − 0.20.
3. Mean validation contract count between 0.70 and 1.50. Rules out improvements that come from simply trading less or
   more.
4. Validation max drawdown ≤ **1.10 ×** the baseline's.

**Also reported (not gates):**
- train results;
- full period;
- the NB-1 + ORB-T shared account with both scaled;
- Miami V2 rules-strict account results for any passing rule.

**Outcomes:**
- **Pass:** SIZING CANDIDATE, which needs prospective confirmation.
- **Fail:** NB-1 / ORB-T optimisation ends. Research moves to new information sources.

## Limits

- Day-level exports: a trade's own same-day predecessors are not used, which is conservative.
- Scaled MAE assumes the worst point is reached at the same size.
