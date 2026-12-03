# ALPHA TERMINAL — frozen NB-1 on other markets (cross-market test, 2026-12-03)

This is historical simulation only.
- Method: the NB-1 rule is unchanged (same band, 14-day lookback, 30-minute checks 10:00–15:30 ET, next-bar fills, end-of-day flat). There is no instrument-specific optimisation.
- Per-instrument contract specs:
  - MES $5/pt (tick 0.25); M2K $5/pt (tick 0.1); MYM $0.5/pt (tick 1); MGC $10/pt (tick 0.1); MCL $100/pt (tick 0.01).
- Costs at "B":
  - commission is $0.74/side scaled by the MFFU micro round-trip ratio (MGC ×1.16, MCL ×0.61);
  - slippage is 1 tick of the traded instrument on stops and forced exits.
- Sessions: the frozen rule uses the 09:30–16:00 ET cash session for every root. Metals and crude trade continuously through it on Globex.
- Data: QuantConnect US Futures minute bars, individual contracts, volume-based roll. MCL data starts 2021-08.
- Fix during the run: the roll parser rejected the root "M2K" (digit in the root). It was fixed and M2K part 1 was re-run.
- Train = before 2023; validation = 2023 onward (validation has been inspected before).

## 1. Per market (1 micro, cost B, no-trade weeks included)

| root | trades | weekly avg | weekly median | PF | Sharpe | max DD | train / val weekly (t) | daily corr with MNQ NB-1 | no-trade weeks | gaps > 7 days | worst trade | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **MNQ (control)** | 1,193 | **$55.01** | $0 | 1.32 | 1.41 | $1,784 | 37.59 (2.48) / 78.57 (2.61) | 1.00 | 10.1% | 44 | −$447 | **edge** |
| MES | 1,196 | $17.71 | $0 | 1.16 | 0.76 | $1,676 | 28.35 (2.45) / **3.32 (0.22)** | 0.69 | 11.3% | 43 | −$363 | positive overall but **faded in validation** (2024 −$221, 2025 −$35) |
| M2K | 1,296 | **−$15.40** | −$6 | 0.82 | −1.01 | $5,345 | −14.34 / −16.83 | 0.36 | 13.1% | 34 | −$186 | negative every year |
| MYM | 1,250 | −$1.09 | −$4 | 0.99 | −0.06 | $2,589 | 2.89 / −6.47 | 0.42 | 13.1% | 41 | −$309 | no edge |
| MGC | 1,083 | −$7.16 | −$0.5 | 0.90 | −0.44 | $3,418 | −6.48 / −8.10 | **0.005** | 14.9% | 43 | −$223 | no edge (uncorrelated) |
| MCL (from 2021-08) | 627 | −$8.41 | $0 | 0.88 | −0.58 | $2,032 | −10.45 / −7.32 | 0.09 | 27.7% | 50 | −$418 | no edge |

Yearly net per market:
- MES: 2019 −190, 2020 +1,296, 2021 +1,131, 2022 +3,164, 2023 +769, 2024 −221, 2025 −35.
- M2K: 2019 −282, 2020 −1,236, 2021 −549, 2022 −441, 2023 −42, 2024 −1,154, 2025 −1,006.
- MGC: 2019 +55, 2020 −729, 2021 −947, 2022 +213, 2023 −438, 2024 −911, 2025 +82.

**Does NB-1 generalise without instrument-specific tuning? No.**
- The edge is specific to the Nasdaq-100 contract (MNQ).
- MES is the only other root that is positive in both halves, and its validation edge is about zero (t 0.22). Its 2019–2022 profit came from the same macro-trend years as MNQ's.
- The small caps (M2K), the Dow (MYM), gold and crude show no edge.
- This is consistent with the original authors' finding: noise-band momentum is an index-ETF/Nasdaq-type phenomenon, not a universal law.

**Preserved:**
- MNQ (NB-1 control).
- MES, kept as "weak / unconfirmed". It is not independently profitable in validation, so it is not a portfolio component.
- M2K, MYM, MGC and MCL are archived as unsuccessful. Their dumps and logs are preserved.

## 2. Shared-account simulations (1 micro per market, same-day losses summed as if simultaneous)

The table shows both the rules-strict model (activity rules enforced) and the reference model without activity rules. The reference rows are for comparing profit/risk only.

| combination | weekly avg | PF | Sharpe | max DD | weekly/DD ×52 | no-trade weeks | Miami pass / breach (reference) | Miami net per attempt (reference / rules-strict) |
|---|---|---|---|---|---|---|---|---|
| **NB-1 ×1** | $55.01 | 1.32 | 1.41 | $1,784 | **1.60** | 10.1% | 68.9% / **1.5%** | **+$689** / −$333 |
| NB-1 ×2 | $110.02 | 1.32 | 1.41 | $3,567 | 1.60 | 10.1% | 74.6% / 25.4% | +$517 / −$327 |
| NB-1 + MES | $72.72 | 1.35 | 1.28 | $3,033 | 1.25 | 7.3% | 73.5% / 26.1% | +$268 / −$334 |
| NB-1 + MGC | $47.68 | 1.27 | 1.13 | $2,097 | 1.18 | **0.3%** | 52.8% / 20.8% | +$14 / −$78 |
| NB-1 + MES + MGC | $65.33 | 1.27 | 1.11 | $3,106 | 1.09 | 0.3% | 56.2% / 35.8% | +$84 / +$45 |

Signature 20K shows the same ordering (reference net: NB-1 +$531; NB-1 + MES +$240; NB-1 + MGC +$87).

**Verdict:**
- Adding markets **lowers** profit relative to drawdown (1.60 → 1.09–1.25).
- Adding markets **raises** breach risk (1.5% → 21–36%).
- No combination beats NB-1 ×1. Trading more markets is not better than adding MNQ contracts; both are worse than one MNQ.
- MGC trades on 32 of NB-1's 33 quiet weeks, so it would satisfy the activity rules "naturally". But it loses money (−$7/week) and lifts the breach rate to about 21%. **It is not an acceptable activity source.**

## 3. Ledger

+5 roots, giving **≈ 139 tradable trials** (131 + 3 decision intervals + 5 roots).

## 4. Implications for the profitability objective

- The only validated edge remains NB-1 on 1 MNQ: **$55.01 per week** (frozen grid $54.51).
- Neither contract scaling nor cross-market diversification improved profit relative to drawdown.
- The remaining substantive lever is **entry quality** (identifying trend days early). The day-level study (DS runs, 6 roots) and the cross-index day export (DX runs) are running now.
- A genuine low-risk weekly activity signal is still unresolved. The trend-day study will test whether a session-specific rule with small adverse excursion exists.
