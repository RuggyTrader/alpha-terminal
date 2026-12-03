# MyFundedFutures rules relevant to one automated multi-strategy bot (read 2026-12-03)

Read-only review of the official help centre (https://help.myfundedfutures.com/). Paraphrased; dates are the
"updated" dates shown on the pages. **Nothing here is legal or compliance advice; items marked CLARIFY need written
confirmation from MFF support before any evaluation or funded use.**

| Topic | What the official pages say | Effect on the unified bot | Status |
|---|---|---|---|
| Automation | Automated strategies allowed if tailored to the trader's own settings and not exploiting simulated fills; no HFT (undefined). Section 4: each trader must personally enter, exit and cancel their own executions. [Fair Play, 2026-10-30](https://help.myfundedfutures.com/en/articles/8444599-fair-play-and-prohibited-trading-practices) | Own bot, ≤ a few orders per day, no fill exploitation | **CLARIFY** (self-built bot vs "personally enter"; HFT threshold) |
| Multiple strategies, one account | No statement found | One engine, one position: no conflict expected | **CLARIFY** (confirm) |
| Multiple accounts / copying | Collaborative trading (identical or opposite strategies across unconnected accounts) and copy trading between traders prohibited; account-count limits conflict between articles | Run one account | **CLARIFY** |
| Hedging | Prohibited of any kind on the same underlying (e.g. NQ vs MNQ); live FAQ says no hedging at all. [Hedging](https://help.myfundedfutures.com/en/articles/12011241-hedging-what-you-should-know) | Impossible by construction (one position). Close-and-reverse (policy A, G) is a reversal, not a hedge | **CLARIFY** close-and-reverse |
| News | Flat and no resting orders 2 minutes before/after Tier-1 releases (FOMC, NFP, CPI); T1 prohibited on Rapid and Pro sim-funded, allowed on evaluations and Builder. Conflicting text on non-T1 releases. [News policy, 2026-08-31](https://help.myfundedfutures.com/en/articles/8230009-news-trading-policy) | Global risk layer must flatten / block entries around T1 times (existing `DUMPN` news adjustment and `mffu_t1_calendar`) | **CLARIFY** non-T1 and resting stops |
| Session | Positions auto-closed 16:10 ET; holiday early closes not auto-liquidated. [Permitted times](https://help.myfundedfutures.com/en/articles/9558251-permitted-times-to-trade) | Engine is flat by 15:59; holiday early close needs an explicit rule | OK; add holiday rule |
| Drawdown | EOD trailing (Pro, Builder; locks +$100); intraday trailing on Rapid sim; open losses count | Global drawdown guard on open equity | OK |
| Daily loss | Builder: soft pause ($1,750 at 100K); payout overview says none on Builder/Rapid/Pro | Global daily-loss stop | **CLARIFY** |
| Contracts | Rapid 50K: 5 minis / 50 micros; mixing instruments beyond limits can breach. [Cross-instrument](https://help.myfundedfutures.com/en/articles/10244682-cross-instrument-policy) | 1 MNQ: far below | OK |
| Consistency / min days / inactivity | Consistency 30–50% by plan; inactivity 7 calendar days on several plans (Pro rule page 404) | No artificial activity trades (owner rule); report inactivity breaches honestly | **CLARIFY** Pro inactivity |
| Prohibited | Sim-fill exploitation, tight-bracket fill gaming, stacked limit orders, HFT; microscalping allowed on live (FAQ), unstated for sim | Not used | OK |

**Questions for MFF support (written):** (1) is a self-built, fully automated bot allowed on evaluation and sim
accounts, and what counts as HFT; (2) does a close-and-reverse in one order count as hedging; (3) does the 2-minute
rule cover non-T1 releases and resting stop orders; (4) Builder daily-loss limit; (5) Pro / Rapid-Intraday
inactivity rule text; (6) account-count limits per plan.
