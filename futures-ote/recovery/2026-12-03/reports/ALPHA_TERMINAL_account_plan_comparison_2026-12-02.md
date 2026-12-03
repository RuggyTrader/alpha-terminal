# ALPHA TERMINAL — Account plan comparison: Tradeify Miami V2 25K vs MFFU Builder 25K vs MFFU Rapid EOD 25K
2026-12-02 · historical simulation and rule research only · no purchases, no live connection

## 1. Official rules (read 2026-12-02 from the firms' help centers)

| Rule | Tradeify Miami V2 25K | MFFU Builder 25K | MFFU Rapid EOD 25K |
|---|---|---|---|
| Evaluation profit target | **$2,000** | $1,500 | $1,500 |
| Evaluation drawdown | **Static $1,000** below the start; never moves, also after payouts | $1,000 EOD trailing (start floor $24,000) | $1,000 EOD trailing |
| Daily loss limit | Optional soft $600 (cheaper variant) or none | Soft $600 (pauses the session, no breach) | None |
| Consistency (evaluation) | None | None | 30 % (best day ≤ 30 % of profit) |
| Minimum days | None ("pass in one day") | 1 | 4 |
| Max size | 20 micros | 2 minis / 20 micros | 2 minis / 20 micros |
| Funded start | New account at the starting balance; profit above target not carried over | $0 with MLL at −$1,000, trailing EOD to breakeven | $0, EOD trailing, locks at +$100 (balance must stay ≥ $100) |
| Funded drawdown | Same static $1,000 | $1,000 EOD trailing | $1,000 EOD trailing |
| Funded consistency | Not stated in the FAQ | 50 % per payout cycle (best day ≤ 50 % of cycle profit) | None |
| Payout trigger | Request once ≥ $400 gross profit; balance deducted immediately | $1,100 buffer + $250 net (first above buffer, later since last payout), 2 qualifying days per cycle, 48 h after first trade | $1,100 buffer; each later payout after +$250 net |
| Payout size | No daily cap; **$12,000 lifetime cap across all Miami accounts** (excess forfeited) | $250 min, **$1,000 max per payout**, up to 5 sim payouts | $500 min request, no cap per cycle |
| Payout frequency | Requests reviewed end of day | Per cycle after criteria | Daily |
| Split | 80 % trader / 10 % to your live fund / 10 % Tradeify | 80 / 20 | 90 / 10 |
| Path to live | At $12,000 of requests: live fund $1,200 + $300 → $1,500 static live account, 20 micros, 90/10, daily payouts ($250 min, all profit above $1,500); breach = 4-week cooldown | After the 5th approved payout: live, $1,000 EOD trailing, $600 DLL, 80/20, daily payouts; breach = 21-day cooldown | Same rules as standard Rapid live transition |
| News | Not covered in the Miami FAQ (Tradeify general guidelines: no news rule) | Unrestricted (eval + sim funded) | Allowed in eval, **not allowed in sim funded** |
| Price (list, as shown) | No-DLL $368 ($257.60 with the FAQ's 30 % code); soft-DLL table inconsistent ($243 vs $219) | Not on the official page read (third-party listing ~$105) | "No activation fees and no monthly subscription"; price not stated in the article |
| Account limits | ≤ 10 V2 evaluations; ≤ 3 funded Miami accounts (V1+V2); one person per household; KYC | ≤ 2 sim funded accounts; 7-day inactivity closes a sim funded account | ≤ 3 sim funded accounts |

Unclear / conflicting points (treated conservatively in the simulator):
- Builder funded MLL: the article says it trails to breakeven / "static once MLL reaches $0" in one table and "+$100" elsewhere → modelled at $0.
- MFFU evaluation MLL lock level not stated in the Rapid EOD article → modelled at +$100 (same as earlier MFFU research).
- Whether MFFU's EOD floor can also be hit intraday is not explicit ("open losses count at the EOD check") → both versions simulated: **s** = intraday adverse excursion also breaches, **e** = end-of-day only.
- Miami's static floor is treated as intraday (any adverse excursion through it breaches).
- Miami funded payout behaviour: modelled as requesting the whole profit as soon as it reaches $400; Builder: first eligible day, max $1,000; Rapid EOD: everything above the $1,100 buffer once ≥ $500.
- Qualifying days (Builder) modelled as profitable days; the 48-hour rule as ≥ 2 trading days.

## 2. The structural difference that matters for NB-1

* **Miami's static floor** never trails. After a run-up, giving back more than $1,000 from the peak does NOT breach as long
  equity stays above start − $1,000. That fits NB-1, whose historical peak-to-trough is $1,784 at 1 MNQ but which spends
  most of its life above its start. BUT: payouts are deducted from the balance and the floor stays where it is, so every
  withdrawal shrinks the cushion back toward $1,000. A trader who withdraws everything stays permanently $1,000 from death.
* **MFFU EOD trailing** follows every new closing high until it locks (+$100 eval / breakeven–+$100 funded). Early in an
  account a $1,000 give-back from the high breaches even if the account is still in profit.
* Miami needs **$2,000** instead of $1,500: at NB-1's +$54.51/week that is ≈ 37 weeks vs ≈ 27.5 weeks on average.
* Miami's lifetime payout cap ($12,000 across all Miami accounts) caps the upside; MFFU Builder caps each payout at $1,000
  and ends the sim stage after 5 payouts; Rapid EOD has no cap but a news ban in the funded stage.

## 3. Automation and ownership (important for NB-1)

**Tradeify** (Guidelines for Traders, read 2026-12-02): bots are allowed only if (1) you can prove you are the **sole owner of
the bot or strategy** and that nobody else has access to or uses it, (2) Tradeify may scan for similar orders on other
accounts and ask for a **live video of you enabling the code on your own PC**, (3) **exclusive use**: the bot may be used on
your personal accounts but **using it across multiple firms is against policy**, (4) no HFT bots, (5) documentation on request.
Funded accounts also need > 50 % of trades and > 50 % of profit from trades held > 10 seconds (NB-1 holds minutes–hours: fine).

What this means for NB-1:
- NB-1 is a re-implementation of a **published** rule (Zarattini, Aziz & Barbon 2024; the authors also published Python).
  You would own your code, but you cannot claim the strategy is exclusive to you, and other traders run near-identical
  noise-band systems. Tradeify's similar-order scan could flag correlated entries (NB-1 trades at fixed :00/:30 checks).
  The policy text does not say how "sole owner of the bot **or** strategy" applies to public research → **ask Tradeify in
  writing before any purchase**, describing the source, and keep the written answer.
- Exclusive use: running NB-1 at Tradeify AND at MFFU would break Tradeify's policy. Pick one firm per bot.

**MFFU** (Fair Play and Prohibited Trading Practices): automated strategies "tailored to their own specific settings" are
allowed as long as they do not aim to exploit the simulated environment's favourable fills; HFT is not allowed; live accounts
must follow CME guidelines; copy-trading between traders and coordinating identical/opposite strategies across unconnected
accounts are prohibited. No exclusivity clause towards other firms was found in that article. Rapid EOD's funded stage bans
news trading — NB-1 would need a news-time filter there (10:00 ET releases coincide with its first check).

## 4. Simulation design (queued: PL-1, PL-2)
- Same trades, same order, same weekly start dates for every plan; 1 and 2 MNQ on every trade.
- Evaluation horizon 365 days (none of the three plans has a fixed evaluation deadline on the pages read); funded horizon
  180 days after the pass, starting the next trading day.
- Strategies: NB-1 @B, NB-1 @P (stress), Chuk noise-band @B, ORB breakout ORBB30:10 @B.
- Reported per plan: evaluation pass / breach / open %, median days to pass, funded breach / promoted-to-live / still open %
  of passes, median days from pass to first payout, % of passes with ≥ 1 payout, payouts per pass, trader dollars per
  evaluation start and per pass (after split; fees not deducted).

Results will be appended in section 5 when PL-1 / PL-2 finish.

## 5. Results (NB-1, 1 MNQ, cost B, 264 weekly starts, audited simulator 2026-12-03)

The cloud plan runs PL-1/PL-2 used the pre-audit simulator, which did not apply the activity rules. They are **superseded** by the local audited runs below (simulator audit: ALPHA_TERMINAL_account_simulator_audit_2026-12-03.md).
- All rows assume the bot adds a minimal **activity trade** in trade-less weeks (Tradeify) or 7-day gaps (MFFU). Without it, every plan fails the activity rules (pass ≤ 6%).
- Rapid EOD funded uses NB-1 trades adjusted for the T1 news ban.

| | Miami V2 (Tradeify) | Builder (MFFU) | Rapid EOD (MFFU) |
|---|---|---|---|
| eval pass / breach [95% CI] / still open at 365 days | **68.6% / 1.5% [0–4.5] / 29.9%** | 82.2% / 4.2% [0–12.5] / 13.6% | 68.6% / 4.2% [0–12.5] / 27.3% |
| median days to pass | 204 | 157 | 163 |
| average weekly net during evaluation | **$51.14** | $52.64 | $54.14 |
| funded survival 30 / 90 / 180 days | 98.3 / 96.1 / 90.1% | 100 / 85.3 / 82.9% | 100 / 98.3 / 96.7% |
| P(≥ 1 payout) of passes | **95.0%** | 50.7% | 70.2% |
| median days start → first payout | 235 | 237 | 291 |
| trader payout per funded month | **$268** | $45 | $119 |
| trader payout per attempt | **$1,048** | $197 | $479 |
| fee (one-time, list) | $368 | $105 | $145 |
| **net per attempt after fee (list)** | **+$680** | +$92 | +$334 |
| net per attempt at 50% promo price | +$864 | +$144 | +$406 |
| activity trades needed (whole sample) | 33 weeks | 58 gaps | 58 gaps |

**News-rule cost:** applying the T1 news ban to NB-1 trades lowers the full-period weekly average from $55.01 to **$50.85** (−$4.16/week, −7.6%). Only Rapid EOD funded is affected.

**Payout cushion (Miami):** not re-run, per the instruction not to repeat sizing-type experiments. The static floor does not move after payouts, so a cushion only delays withdrawals; at 1 MNQ the breach rate is already 1.5%.

**2 MNQ (from the sizing study, pre-audit):** breach rates of 25–51% on every plan. Not recommended.

## 6. Verdict (best overall outcome for the bot, not the easiest pass)

1. **Miami V2 at 1 MNQ is the best plan.** It has the highest payout probability (95%), the highest payout per funded month (~$268) and the highest net per attempt (+$680). Its static $1,000 floor suits NB-1's fat-tailed, slow equity curve. Builder is easiest to pass, but its 50% consistency rule, $1,000 cap per payout and 5-payout limit leave little.
2. **Rapid EOD is second** (+$334). The news ban costs about 7.6% of NB-1's profit, and its 30% evaluation consistency rule slows passing.
3. **Automation and ownership risk:**
   - Tradeify allows bots only with sole ownership, a verification video, exclusive use (not across firms) and no HFT. NB-1 meets the HFT and hold-time conditions: it holds trades for hours and trades a few times a week.
   - The Tradeify email draft (DRAFT_email_to_Tradeify_support_bot_policy.txt) was prepared for review and **not sent**.
   - MFFU allows automation tailored to your own settings.
4. **Required before any paper or live use:**
   - an activity-trade module, which is a behaviour change needing your approval;
   - confirmation from Tradeify on bot verification;
   - no purchase has been made.
