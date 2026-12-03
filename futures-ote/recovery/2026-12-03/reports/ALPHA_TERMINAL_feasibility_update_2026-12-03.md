# ALPHA TERMINAL — weekly-profit feasibility, updated after sizing, cross-market and audit results (2026-12-03)

[BT] = backtest result. [PROJ] = projection.

## 1. What the evidence now says

- The only validated edge is **NB-1 on 1 MNQ: $55.01/week** [BT] (frozen grid $54.51), PF 1.32, max DD $1,784, Sharpe 1.41.
- **Contract scaling** (sizing study [BT]): 2 MNQ gives about $104/week during evaluation, but a 25% breach rate on Miami V2 (51% on Rapid EOD).
- **Cross-market** [BT]: NB-1 has no reliable edge outside MNQ. Combinations lowered profit relative to drawdown (1.60 → 1.09–1.25) and raised breach risk to 21–36%.
- **Exits, decision interval** [BT]: no improvement.
- **Activity rules** (audit): frozen NB-1 alone cannot keep any Tradeify or MFFU account alive without extra trades. Activity trades are **not approved**, and clarification requests are drafted.

## 2. Milestones on one $25K account (static $1,000 allowance)

| target | status |
|---|---|
| $100/week | **Not supported.** Needs about 2× NB-1's profit. 2 MNQ breaches about 25% of evaluations [BT]. Needs an edge with roughly 2× NB-1's profit at the same drawdown. |
| $250 / $500 / $1,000 / $2,000 per week | **Not supported** by any tested strategy, combination or size [BT]. |

## 3. Across multiple accounts [PROJ]

- **Tradeify:** up to 5 sim-funded accounts per household. **MFFU:** 5 sim-funded at 25K/50K, but Rapid EOD 25K ≤ 3, Builder 25K ≤ 2, and Signature only 1.
- Tradeify's bot policy forbids running the same bot at another firm.
- Copying one strategy across accounts multiplies the expected profit but not the diversification: all accounts breach on the same days.
- Ceiling at today's edge: about 5 Miami accounts × ~$51/week = **about $255/week gross in evaluation**, before fees, splits and failures [PROJ]. It is conditional on the activity question being resolved.
- $500 and above is out of reach without a materially stronger edge.

## 4. The "Sharpe ≈ 14 for $2,000/week" figure: exact assumptions (not a universal law)

The number comes from a stylised model (batch A, section 2):

1. Weekly P&L is **independent and normally distributed** with mean = target and standard deviation σ. No fat tails, no autocorrelation, no regime changes. Real NB-1 weeks are fat-tailed (best week +$3,063 against a mean of $55), which makes reality **worse** for drawdowns.
2. Drawdown is measured on **weekly closes only**. Intraday and intra-week excursions are ignored, which makes the requirement **easier** than real static or trailing floors.
3. Allowance is **$1,000**, the 25K static floor, with no buffer growth.
4. The account must survive **52 weeks** with a breach probability of **≤ 10%**.
5. The largest σ meeting (3)–(4) was found by simulation; then Sharpe = mean / σ × √52.

Changing any assumption changes the number:
- a larger allowance (50K/150K accounts, or a trailing buffer that grows) lowers it roughly in proportion;
- a longer horizon or a lower breach tolerance raises it;
- fat tails raise it.

So the result is not "Sharpe 14 is a law". It is that **under these generous simplifications, $2,000/week from one $1,000 allowance needs a risk-adjusted edge about 10× NB-1's.** No tested strategy comes close.

## 5. Most realistic path

1. Raise NB-1's profit per unit of drawdown through **entry quality**. The trend-day study found a strong, cross-market-consistent signal; the D2 filter is running.
2. Resolve the activity-rule question (written answers from both firms) or find a **genuine** low-risk weekly signal.
3. Only then scale across the allowed number of accounts at **1 MNQ each**. A realistic near-term ceiling is **$100–$250/week gross across 5 accounts** if D2 or a successor holds up. $1,000–$2,000/week is not supported by any evidence under the current constraints.
