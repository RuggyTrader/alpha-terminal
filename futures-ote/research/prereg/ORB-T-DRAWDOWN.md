# Pre-registration: ORB-T drawdown overlays (2026-12-03)

**Timing.** Written and committed before any ORB-T trade data existed in this repository. As of this commit the ORB-T
definition and trades have not been recovered (see `../../CLAUDE.md` §3). Nothing below may change after the trade
export is added.

## Question

Can a simple, pre-defined trade-skipping overlay, deciding only from trades already closed, cut ORB-T's maximum
drawdown materially, without giving up most of its weekly net, on data it was not chosen on?

## Rules (`research/drawdown.py`)

**Overlays.** Fixed list; no other overlay may be added for this question.

| Id | Rule |
|---|---|
| O1 | After a losing taken trade, take no more trades that New York day |
| O2 (k = 2, 3) | After k consecutive losing taken trades, pause for the rest of that New York day |
| O3 (cap = $300, $500, $800) | Stop for the rest of the trading week once that week's taken net ≤ −cap |
| O4 (n = 10, 20) | Take a trade only if the strategy's last n closed signals summed ≥ 0 |

**Information boundary.** A decision uses only trades whose exit is at or before the candidate trade's entry.

**Split.**
- **Development:** the first 60% of calendar weeks between the first and last trade.
- **Holdout:** the remaining 40%.

**Selection, on development only.**
1. Keep the overlays whose development average weekly net is ≥ 90% of the baseline's.
2. Of those, keep the ones whose development max drawdown is below the baseline's.
3. Select the one with the lowest development max drawdown (ties are broken by id).

**Acceptance, on holdout, one selected overlay.** Both must hold:
1. The holdout max closed drawdown is ≥ 20% below the baseline's holdout drawdown.
2. The holdout average weekly net is ≥ 90% of the baseline's holdout average. If the baseline is negative, the overlay
   must not be worse.

**Reporting.**
- All 8 overlays are reported on both halves, with skipped-trade counts.
- A pass means **CANDIDATE OVERLAY**: it needs cross-market confirmation before use. It does not mean proven.
- No pass means the answer is no. **Thresholds are not loosened afterwards.**

## Known limits

- **Closed-trade drawdown understates the intratrade drawdown.** When the export has MAE, the conservative MAE bound is
  also reported.
- **ORB-T's own parameters are not re-tuned here.** This tests risk overlays only.
