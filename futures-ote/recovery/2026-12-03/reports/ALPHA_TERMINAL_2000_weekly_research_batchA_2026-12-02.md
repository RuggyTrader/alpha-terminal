# ALPHA TERMINAL — $2,000/week research, batch A (2026-12-02)

This is historical simulation and paper research only. Nothing was purchased, traded or connected live. NB-1 is unchanged (control).
Labels used throughout:
- **[BT]** = measured from the real NB-1 backtest export (1,193 trades, net $17,988.86, reproduced exactly).
- **[PROJ]** = mathematical projection from those measurements. Not a backtest.

## 0. Verdict up front

1. **$2,000/week is not supported by any evidence we hold, on one $25K evaluation or on the account counts the firms allow.**
   - Scaling NB-1 to $2,000/week needs about 36 MNQ [PROJ].
   - At that size the historical drawdown is about $65K, against a $1,000 drawdown allowance [PROJ].
   - Inside a $1,000 allowance with at most a 10% yearly breach, $2,000/week needs an annual Sharpe of about 14 [PROJ, weekly-close basis, optimistic]. NB-1's Sharpe is 1.41 [BT].
2. **Even $100/week on one 25K account is out of reach for NB-1 as it stands.** It needs Sharpe ≈ 3.3 at a 10% breach budget [PROJ]. The sizing study measured this directly: at 2 MNQ the Miami V2 breach rate is 25.4% [14.4–36.7] [BT].
3. **The realistic path is edge quality first, then account count:**
   - Raise per-contract Sharpe (NB-1 diagnosis R5 is running now).
   - Add uncorrelated strategies and instruments (batch B).
   - Spread 1-MNQ risk over the funded accounts the firms allow: Tradeify 5 per household; MFFU 5 at 25K/50K.
   - The ceiling of that route **at NB-1's current edge** is about 10 accounts × ~$50/week ≈ **$500/week gross, before fees, splits and failures** [PROJ]. It is not $2,000.
4. **Most realistic alternative target:** $250–$500/week across multiple 1-contract accounts, conditional on new validated edge. Section 4 shows what would change this.

## 1. NB-1 baseline (1 MNQ, cost B, 2019-05 → 2025) [BT]

| metric | value |
|---|---|
| trades / weeks (incl. no-trade weeks) | 1,193 / 327 |
| trades per week | 3.65 |
| average weekly net | **$55.01** (frozen grid: $54.51) |
| median weekly net | $0.00 |
| weekly SD | $280.59 |
| weeks with zero trades / negative | 10.1% / 40.4% |
| expectancy per trade | $15.08 (≈7.5 pts net) |
| win rate | 41.3% |
| average win / average loss | $151.34 / −$80.89 |
| profit factor | 1.318 |
| max drawdown | $1,783.66 |
| longest losing streak | 11 trades; 5 consecutive losing or flat weeks |
| worst / best week | −$701.28 / +$3,063.16 |
| weekly t-stat (naive) | 3.55 |

Over a 52-week horizon (8-week block bootstrap, 4,000 draws) [PROJ from BT weeks]:
- median max drawdown $806; 95th-percentile max drawdown $1,455;
- 5th-percentile annual profit +$231; median annual profit +$2,651;
- probability of a losing year 3.7%.

Costs [BT, sizing study, Miami V2, 1 MNQ]:

| cost model | weekly average in eval | breach | net per attempt after fee |
|---|---|---|---|
| B | $51.48 | 1.5% | +$688.63 |
| S (+$2.52 per round trip) | $45.29 | 2.7% | +$436.60 |
| X (+$5.52 per round trip) | $36.93 | 11.0% [4.5–18.9] | +$89.73 |

The edge survives realistic costs but thins quickly.

## 2. Feasibility of $100 / $250 / $500 / $1,000 / $2,000 per week [PROJ unless marked]

Scaling NB-1 linearly. Drawdowns scale with contracts. $25K plans allow a $1,000 drawdown.

| target/week | MNQ needed | historical max DD at that size | 1-yr 95th-pct DD | worst week | 1-MNQ 25K accounts needed* | expectancy/trade needed at 3.65 trades/wk | trades/wk needed at $15.08/trade |
|---|---|---|---|---|---|---|---|
| $100 | 1.8 | $3,242 | $2,645 | −$1,275 | 2 | $27.4 (13.7 pts) | 6.6 |
| $250 | 4.5 | $8,106 | $6,613 | −$3,187 | 5 | $68.5 (34 pts) | 16.6 |
| $500 | 9.1 | $16,212 | $13,226 | −$6,374 | 10 | $137 (69 pts) | 33.2 |
| $1,000 | 18.2 | $32,423 | $26,453 | −$12,748 | 20 | $274 (137 pts) | 66.3 |
| $2,000 | 36.4 | $64,846 | $52,906 | −$25,496 | 39 | $548 (274 pts) | 132.6 |

\*Uses the measured Miami V2 in-evaluation $51.48/week per 1-MNQ account [BT]. Fees, 80/90% splits, the 29.5% "expired" share and failures are excluded, so real figures are worse.

Two checks on the "trades/week" column:
- More trades at the same expectancy is not available from NB-1; frequency is set by the signal (3.65/week).
- Mesfin (below) found 11 of 14 higher-frequency OHLCV signal families gross only 0.07–1.50 points, which is below costs.

**What edge would $X/week need inside ONE $1,000 allowance (≤10% yearly breach)?** Normal weekly-close model; intraday drawdowns make the true requirement harsher.

| target | max weekly SD allowed | required annual Sharpe | NB-1 now |
|---|---|---|---|
| $100 | $218 | 3.3 | 1.41 |
| $250 | $331 | 5.4 | 1.41 |
| $500 | $465 | 7.8 | 1.41 |
| $1,000 | $677 | 10.6 | 1.41 |
| $2,000 | $1,038 | 13.9 | 1.41 |

Sustained Sharpe ratios above about 3 after costs are essentially absent from public intraday futures research. This was confirmed by the measured 2-MNQ breach rate of 25% [BT].

**Account-count route (verified rules):**
- Tradeify caps simulated funded accounts at 5 per individual and per household; evaluations are unlimited.
- MFFU allows up to 10 evaluations and 5 simulated funded accounts at 25K/50K (3 if any 100K/150K is held). This MFFU figure comes from a third-party summary and needs confirming on the MFFU help center.
- Miami V2 has a **$12k lifetime payout cap per account** (verified earlier). At ~$268 per funded month [BT, sizing], one account takes about 3.7 years to reach it, so the cap does not bind at NB-1's edge.
- Copy-trading one strategy across your own accounts is allowed at both firms. Tradeify's bot policy requires sole ownership and exclusive use (no copying across firms). Each account still breaches independently, but breaches are **highly correlated** (same trades), so 10 accounts is not 10 independent chances.
- **Ceiling at today's edge:** about 10 accounts × ~$45–50/week of trader-side evaluation-equivalent profit ≈ $450–500/week gross [PROJ]. Before that, the user pays evaluation fees, waits a median of 205 days to pass, and accepts that roughly 30% of starts expire without passing.

**Larger accounts:** a 50K/100K/150K plan gives roughly 2×/3×/4.5× the drawdown allowance. Allowance grows about linearly, so the required Sharpe for a given $/week falls only modestly; the Sharpe table rescales by about the allowance ratio. Even 3 × 150K accounts at NB-1's edge do not reach $2,000/week inside a 10% breach budget [PROJ]. Account size is a ceiling-raiser, not a substitute for edge.

## 3. External research

### 3.1 Mathias Mesfin — MNQ falsification study (verified against the original)

- Source: arXiv:2605.04004 (q-fin.TR), also on SSRN 6709401. The manuscript is dated **May 2026**, not September. No September 2026 paper was found on arXiv, SSRN, ResearchGate or the author's site, which lists three undated papers.
- Data: 72,604 five-minute RTH bars, Dec 2021 – Aug 2025, 947 days, NinjaTrader continuous contract with **no roll adjustment**.
- Validation: expanding-window walk-forward, out-of-sample years 2023, 2024 and 2025 (partial).
- Pass criteria (all five): OOS net T ≥ 2.0; ≥ 30 trades per fold; positive net after friction; year-consistent; permutation p < 0.001.
- Friction: 2.0 points round trip ($4.00 per MNQ).
- Result: **none of the 14 families passed.** Eleven fail because gross edge (0.07–1.50 points) is below the friction floor. Three clear friction but fail elsewhere:

| family | net pts | T | OOS trades | why it failed |
|---|---|---|---|---|
| ORB long, exit bar+15 | +2.82 | 0.88 | 447 | T, year-unstable |
| VVG classifier reversal | +13.49 | 1.26 | 35 | T, year-unstable, small N |
| Gap continuation short (Kalman v>2.5) | +14.52 | 1.46 | 35 (~12/fold) | 2024 −11.87, < 30/fold |

Failures:
- ORB short, ORB pullback (80.7% stop-out rate);
- Asia expansion and Asia liquidity-grab (fade and with-trend);
- gap-fill fade at 09:30/09:45/10:00;
- volume spike up/down; volume dry-up exhaustion;
- event-day trend (T 0.14–0.69);
- MGC Ornstein-Uhlenbeck mean reversion (all negative after 0.5 pts; half-life ~8 h is too slow for intraday).

Stated limitations:
- 53+ parameter combinations behind one specification;
- a regime model fit on 2022 data, contaminating a fold;
- full-sample ATR baseline (mild look-ahead);
- friction fixed in points;
- 2025 partial;
- earlier versions had errors (T-stats on gross returns, wrong friction applied to MGC).

Companion papers:
- The VVG regime classifier: "77.6% of active days reverse from peak", but no directional strategy passed.
- LSTM vs gradient boosting: neither beat the 51.8% base rate.

**Implications for us:**
1. It independently corroborates our own AMD / CVD / STDV / gap / EOD failures. Short-horizon OHLCV patterns on MNQ mostly do not clear costs.
2. NB-1 nets about 7.5 points per trade at cost B (gross about 8.5 points), roughly 4× Mesfin's friction floor. That makes NB-1 structurally different from his failed families: it uses a daily-anchored volatility band, holds for hours, and trades a few times a week.
3. The paper does **not** test a noise-band momentum rule, so it neither confirms nor refutes NB-1.
4. Two leads are worth an independent look on our longer data (2019–2025 roughly triples per-fold counts, which the author himself recommends):
   - (a) gap-continuation short on large gaps;
   - (b) late-session reversal on high-volatility/volume/gap days.
   Both have tiny N and wide uncertainty. They are **hypotheses, not edges**. They would be counted in the multiple-testing ledger.

### 3.2 Other public evidence already in our record

From earlier batches (see the NB-1 priority and external-bot research reports):
- Zarattini/Aziz/Barbon noise-band momentum is the NB-1 origin and our only replicated survivor.
- Zarattini/Aziz ORB is our best secondary (ORB-W). It is weaker and drawdown-heavy.
- Chuk-style intraday momentum: positive but weak at our costs.
- Gao et al. last-half-hour momentum (EOD) and overnight-gap reversion: failed at our costs.
- No YouTube or "funded-bot" claim reviewed so far came with verifiable rules, data and costs.
  The standard applied: rules disclosed, real data, costs stated, out-of-sample. Unverifiable claims are not used.

### 3.3 Which "more informative" approaches can we actually test?

| approach | testable with our data? | note |
|---|---|---|
| order-flow imbalance, delta acceleration, absorption | **partially** | QC tick data exists but is impractical on the free tier (tick runs are slow, 1 node). CVD from tick already failed (AMD v2). Proper OFI needs L1 quotes at scale; Databento is excluded. **Low priority.** |
| volatility expansion / regime classification | yes (minute OHLCV) | NB-1 diagnosis buckets (R5-0) measure this first |
| intraday trend persistence | yes | this is NB-1's mechanism; the diagnosis tests persistence filters |
| failed breakouts | yes | ORB short/pullback failed (Mesfin, ours); a "false-breakout reversal" after NB-1 stop-outs is in the diagnosis |
| statistical mean reversion | yes | MGC OU failed (Mesfin); equity-index late-day reversal is a lead (3.1b) |
| session tendencies | yes | gap continuation (3.1a); weekday/minute buckets in R5-0 |
| cross-market / relative strength | **yes (batch B)** | QC serves MES/M2K/MYM/MGC/MCL minute futures; needs a code change to load 2 roots |
| volume profile | partially | minute volume only; no true profile without ticks |

## 4. Instruments (verified)

| root | Tradeify (Miami V2) | MFFU (Builder / Rapid EOD) | MFFU round-trip cost | $/point | notes |
|---|---|---|---|---|---|
| MNQ | permitted | permitted | $1.90 | 2 | current |
| MES | permitted | permitted | $1.90 | 5 | ~same session as MNQ |
| M2K | permitted | permitted | $1.90 | 5 | |
| MYM | permitted | permitted | $1.90 | 0.5 | |
| MGC | permitted | permitted; **25K: max 3 micro metals** | $2.20 | 10 | COMEX hours |
| MCL | permitted | permitted | $1.16 | 100 | NYMEX; heavy inventory-news risk |

Sources: Tradeify "Supported trading products" and MFFU "Futures instrument list" help-center pages. MFFU restricts silver, copper, platinum and natural gas; none of our six are affected.

QC data: the US Futures dataset is free in the cloud and covers CME/CBOT/COMEX/NYMEX at minute resolution. The engine currently hard-codes MNQ (root, $2/pt, 0.25 tick, and `2.0` in the dump/diagnosis code), so other roots need a scoped code change (batch B).

**Do not assume diversification:**
- MES/MYM/M2K are typically highly correlated with MNQ (index futures). A noise-band rule on them would likely fire on the same days, so they behave more like extra contracts than diversifiers.
- MGC/MCL are the genuinely different markets.
- Batch B will measure the trade-level overlap and the daily P&L correlation before treating anything as complementary.

## 5. Next batches (bounded, evidence-led)

- **R5 (running now):**
  - NB-1 trade-level diagnosis: giveback, post-exit drift, entry timing, adverse moves, and buckets by move size, σ-displacement, band width, minute, previous day, ORB agreement, VWAP, weekday, day move; worst/best 50 trades; missed days.
  - Six exit variants vs the control.
  - Output: the NB-1 profitability report, where any filter must show train→validation consistency before it is tested.
- **Batch B (next code change):**
  - Instrument parameterisation (root, tick, $/pt, costs per MFFU table).
  - NB-1 **unchanged** on MES, M2K, MYM (out-of-market replication; this is also independent validation of the rule).
  - Then MGC/MCL with session-appropriate anchors.
  - Trade overlap, correlation, and a **chronological shared-account** portfolio sim. Equity curves are not added together.
- **Batch C:** two Mesfin leads on 2019–2025 MNQ (gap-continuation short, late-session reversal), pre-registered with one config each and counted in the ledger.
- **Ledger:** about 123 prior trials + 6 exit + 2 ORB = **~131 trials**. Any new "winner" must clear a deflated / multiple-testing threshold, not a raw t of 2.

## Sources
- Mesfin (2026) arXiv:2605.04004 — https://arxiv.org/abs/2605.04004 ; SSRN 6709401 ; author site https://mathias-mesfin.netlify.app/
- Tradeify supported products — https://help.tradeify.co/en/articles/10468222
- Tradeify funded-account limit — https://intercom.help/tradeify-test/en/articles/11808007-how-many-simulated-funded-accounts-can-i-have-at-once
- MFFU instrument list — https://help.myfundedfutures.com/en/articles/9735811-futures-instrument-list
- MFFU account caps (third-party summary, to confirm) — https://propvator.com/blog/my-funded-futures-maximum-allocation/
- QC futures data — https://www.quantconnect.com/docs/v2/cloud-platform/datasets/quantconnect/futures
- Internal: results/feasibility.json, results/sizing_study.{json,md}, ALPHA_TERMINAL_NB1_contract_size_study_2026-12-02.md
