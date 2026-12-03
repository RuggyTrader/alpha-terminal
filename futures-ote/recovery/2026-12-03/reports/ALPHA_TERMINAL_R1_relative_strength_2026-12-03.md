# ALPHA TERMINAL — R1 relative-strength test (2026-12-03)

This is historical simulation only. Frozen NB-1 is unchanged (control). D2 stays rejected and is not repeated.

## 1. Implementation and data integrity

- **One backtest, four markets:** MNQ is the traded market (its own engine stream and volume-based roll, unchanged). MES, M2K and MYM are loaded as **individual contracts** alongside it.
- **Routing:** bars are routed by contract root. MNQ uses the same number of bars as every earlier MNQ run (3,240,355), so the auxiliary data does not leak into the MNQ stream.
- **Timestamps:** every auxiliary price is the close of the minute bar **ending** at the same check minute as MNQ's decision bar (New York time). The 09:30 open is the open of the 09:30–09:31 bar.
- **Stale prices:** only a bar ending within 5 minutes before the check is accepted. Anything older blocks the entry.
- **Rollover:** each day's auxiliary contract is the one with the largest regular-session volume on the **previous** session (causal).
- **Normalisation:** each market's move from its own open is divided by its own noise sigma (mean |close/open − 1| at that check minute over the previous 14 sessions; at least 10 required). Price levels and volatility differences cancel.
- **No lookahead:** all inputs are known at the check. Fills are at the next bar's open, as in NB-1.
- **Coverage:** 4,386 R1 entry checks; **0** blocked by missing or stale auxiliary data.

**Rule R1 (pre-registered, one parameter, not tuned):**
- NB-1's band signal, **only at checks from 10:30 on**.
- Entry also requires MNQ's move in σ minus the average of MES/M2K/MYM's moves in σ, signed by the trade's side, to be **≥ 0.5**. MNQ must lead the other indices for longs and lag them for shorts.
- Exits are NB-1's.

**Fair baseline L1030:** NB-1 with entries only at checks from 10:30 on (same eligible hours as R1, same exits). This removes profits earned before the 10:30 signal existed.

## 2. Results (1 MNQ, cost B unless stated; all no-trade weeks included)

| | weekly avg | weekly median | trades/wk | expectancy/trade | PF | max DD | train / val weekly (t) | win % | avg win / loss |
|---|---|---|---|---|---|---|---|---|---|
| **Frozen NB-1 (all checks)** | **$54.51** | $0 | 3.62 | $15.08 | **1.32** | **$1,784** | 37.00 (2.47) / 78.57 (2.60) | 41.3 | $151 / −$81 |
| **L1030 baseline (≥ 10:30)** | $48.49 | $0 | 3.27 | $14.84 | 1.32 | $1,561 | 36.48 (2.62) / 64.99 (2.24) | 41.5 | $146 / −$78 |
| **R1 @B** | **$18.41** | $0 | 1.83 | $10.06 | 1.22 | $1,501 | **4.06 (0.38)** / 38.14 (2.28) | 40.9 | $137 / −$78 |
| R1 @S (stress) | $13.80 | $0 | 1.83 | $7.54 | 1.16 | $1,705 | −0.32 / 33.21 | 40.1 | |

R1 yearly: 2019 −435, 2020 +235, 2021 +23, 2022 +951, 2023 +1,635, 2024 +4,067, 2025 −401.
L1030 yearly: 2019 −458, 2020 +1,644, 2021 +344, 2022 +5,438, 2023 +3,353, 2024 +2,346, 2025 +3,334.

**Verdict: R1 is REJECTED.**
- Against the fair baseline it is worse in **both** halves: train $4.06 vs $36.48; validation $38.14 vs $64.99.
- It is also worse on profit relative to drawdown: weekly/DD 0.012 vs 0.031.
- The day-level relative-strength pattern does not turn into better trades.
  - R1 discards NB-1 trades on days that become trends without MNQ leading at the moment of entry.
  - The trades it keeps have **lower** expectancy ($10.06 vs $14.84).
- Per your instruction, **no follow-up hypotheses** are run: earlier confirmation, shorts-only weakness, four-way agreement, acceleration, volatility-adjusted RS, leadership change, market selection.

**Side finding (fair comparison):**
- NB-1's entries before 10:30 add about **$6/week** ($54.51 vs $48.49).
- Restricting to ≥ 10:30 gives the same PF and a slightly better weekly/DD ratio (0.031 vs 0.031).
- So the early checks are not where NB-1's risk comes from. NB-1 stays frozen.

## 3. Other results collected this batch (1 MNQ, cost B)

| strategy | weekly avg | PF | max DD | train / val weekly | no-trade weeks | notes |
|---|---|---|---|---|---|---|
| NOISE:V (authors' original code) | $59.04 | 1.35 | $1,808 | — | 10.1% | same family and same quiet weeks as NB-1. Miami V2 reference: 83.3% pass / 1.5% breach / +$740 per attempt; rules-strict 6.1% pass |
| ORB-W (wide-range skip) | $48.61 | 1.14 | $4,533 | — | 0.3% | NB-1 + ORB-W in one account: $103/week, but Miami breach 37.8%. **Not acceptable.** |
| **ORB-T (pre-registered R4-1, previous-day trend filter)** | **$65.42** | **1.36** | $2,946 | **44.52 / 94.14** | pending | positive in both halves; PF equal to NB-1; drawdown 1.65× NB-1 |
| ORB-WT | $48.09 | 1.31 | $2,346 | 44.05 / 53.63 | pending | |

**Next (queued):**
- ORB-T trade export → its correlation with NB-1, no-trade weeks, and a rules-strict shared-account test (NB-1 + ORB-T at 1 MNQ each).
- ORB-T trades on most weeks, so it is the most promising **genuine** activity source found so far. Its $2,946 drawdown is the obstacle.

## 4. Ledger

About 140 + R1 + L1030 = **≈ 142 tradable trials**. R1 and D2 are archived as rejected; configurations and logs are preserved.
