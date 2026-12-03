# ALPHA TERMINAL — NB-1 contract-size study for $25K evaluations (2026-12-02)
Historical simulation only. NB-1 (X:NOISE@B) unchanged; every row replays the same NB-1 trades.

## 1. Data check (done before trusting anything)
* Exported trade list (QuantConnect jobs DP-NB0..2) = 1,193 trades, 2019-05-28 → 2025-08-29.
* First pass: total $17,965.00 vs frozen $17,988.86 (−$23.86). Diagnosis: every NB-1 net is a multiple of $0.50 minus
  $1.48 commission, so it ends in .02 or .52; the export rounds to $0.10, which removes exactly $0.02 per trade
  (1,193 × $0.02 = $23.86). Corrected by adding $0.02 back to each trade.
* After correction: **reproduced exactly** — 1,193 trades, net $17,988.86, every year identical (2019 −$235.76,
  2020 +$1,869.14, 2021 +$979.72, 2022 +$4,454.28, 2023 +$3,041.22, 2024 +$4,393.16, 2025 +$3,487.10),
  **+$54.51/week** over the frozen 330-week frame (+$55.01 over the 327 weeks between the first and last trade).
* MFFU news rule version (DP-NN, used for Rapid EOD funded): 1,190 trades, 7 trades cut at T−3 minutes, 3 dropped;
  weekly **+$50.85** (−$4.16/week, −7.6 %). $1,029 of the loss is one trade: 2025-04-09 (+$3,628.52 → +$2,599.50,
  closed before the 14:00 FOMC-minutes release). Releases come from the primary-source Fed/BLS calendar.

## 2. Method
* Plans: Tradeify Miami V2 25K (static $1,000 floor, $2,000 target), MFFU Builder 25K and Rapid EOD 25K ($1,000 EOD-trailing
  MLL, $1,500 target). MFFU breach checked two ways: end-of-day balance only (help-center wording) and "strict" (an intraday
  adverse excursion through the floor also breaches). Miami always intraday.
* Weekly start dates (same for every row), 365-day evaluation horizon (none of the plans has a time limit), then a 180-day
  simulated funded stage starting the next trading day. Payouts taken at the first eligible moment.
* Intraday equity: each trade's historical adverse excursion × contracts is checked against the floor before its result is booked.
* Sizing: fixed 1/2/3/4/5/6/8/10 MNQ (control) and dynamic contracts = floor(f × remaining allowance / risk), f = 0.25–1.0,
  capped at 20 micros, risk per contract from EARLIER trades only: W = all-time worst excursion/loss; Q95 / Q99 = rolling
  250-trade 95th / 99th percentile of adverse excursions; VOL = volatility-adjusted (95th pct of excursion ÷ recent volatility,
  × current recent volatility). A trade is skipped if even 1 contract exceeds the budget. "+min1" (forced 1 contract) is shown
  in the per-plan tables only as a research comparison; it is never selected.
* Breach confidence intervals: 26-start moving-block bootstrap (neighbouring weekly starts share most trades, so a plain
  binomial interval would be far too narrow). Selection uses the UPPER end of the interval.
* Fees: Miami V2 25K no-DLL $368 (official FAQ list price); Builder 25K $105 and Rapid EOD 25K $145 (third-party list prices;
  MFFU's own pages read did not state prices). Economics = trader share of simulated payouts − one fee per attempt.
* Stress: +$2.52 (S) and +$5.52 (X) per contract per trade (higher commission and slippage), and NB-1 without its best trade.

## 3. Answers
| Question | Answer |
|---|---|
| Best conservative configuration | **Miami V2, fixed 1 MNQ** — breach 1.5 % [0.0–4.5], pass 68.9 %, expired 29.5 % |
| Best balanced configuration | **Miami V2, fixed 1 MNQ** (same — no larger or dynamic size improves the trade-off) |
| Highest-profit configuration (breach upper bound ≤ 20 %) | **Miami V2, fixed 1 MNQ** — net +$688.63 per attempt after the $368 fee |
| Highest weekly profit by breach limit | ≤ 5 % and ≤ 10 %: Miami V2 F1, +$51.48/week; ≤ 15 % and ≤ 20 %: Rapid EOD F1 (EOD enforcement), +$54.70/week |
| Highest pass rate | Builder F1, 83.0 % (but see section 4: funded stage fails) |
| Highest cumulative simulated payouts | Miami V2 F1, $1,056.63 trader share per attempt ($1,534 per passed account in 180 funded days) |
| Best funded survival among useful configs | Rapid EOD F1: 96.7 % at 180 days; Miami V2 F1: 90.1 % |
| Optimal fixed size | **1 MNQ** on every plan. 2 MNQ already lifts breach to 25 % [14–37] (Miami), 45 % (Builder), 51 % (Rapid EOD) |
| Best dynamic method | None is economically viable: every dynamic method skips 66–98 % of trades and nets below its fee (best: Miami VOL-0.5, −$51 per attempt) |
| Best overall account plan | **Tradeify Miami V2 25K** — conditional on Tradeify confirming in writing that NB-1 is allowed (bot-ownership question); fallback: MFFU Rapid EOD 25K |
| Recommended contract size for paper testing | **1 MNQ fixed** |
| Expected weekly / monthly net trading profit (1 MNQ) | ≈ +$51.5/week ≈ +$224/month during the Miami evaluation; NB-1 overall +$54.51/week ≈ +$237/month |
| Expected monthly eligible payouts (trader share) | Miami V2 F1: ≈ $268 per funded month; Rapid EOD F1: ≈ $121 per funded month |
| Pass / breach probability | Miami V2 F1: pass 68.9 %, breach 1.5 % [0.0–4.5], expired 29.5 % within 365 days |
| Time to pass / first payout | Miami V2 F1: median 205 days to pass, **235 days from start to first payout**; Rapid EOD F1: 163 / 291 days |
| Net economics per attempt (after fee) | Miami V2 F1 +$688.63; Rapid EOD F1 +$343.85; Builder F1 −$83.62 (inactivity closures) |
| Does anything meet the risk requirement with meaningful profit? | Yes, but only at 1 MNQ, and the profit is slow: ≈ $50/week, ~7 months to the first payout |

## 4. Key findings
1. **Size is not the lever.** Every step above 1 MNQ converts expired attempts into breaches faster than into passes.
   With a $1,000 loss allowance, NB-1's worst historical trade ($447 loss, $578 adverse excursion at 1 MNQ) means 2 MNQ can
   lose more than half the allowance on one trade.
2. **Dynamic sizing fails for structural reasons**, not tuning: per-contract risk estimates are $200–$580, so with a
   $1,000 allowance f × allowance / risk is usually 0–2 contracts; after any loss the account cannot afford a contract and
   stalls (66–98 % skipped trades, 64–100 % expired attempts).
3. **The all-time-worst (W) method is far too conservative after shocks**: its estimate jumps from $133 (2019) to $492 after
   March 2020 and $578 after 2022 and never comes down, so it skips 95–98 % of trades from then on. Rolling Q95/Q99/VOL recover
   partly, but by 2025 even Q95 is $318 per contract.
4. **MFFU Builder is unusable for NB-1 as is**: NB-1 had 44 gaps of more than 7 calendar days between trading days (longest 24),
   and the Builder sim-funded account closes after 7 days without a trade → 100 % of funded accounts closed for inactivity.
   With a hypothetical keep-alive trade, Builder F1 would make $202.80 per attempt (net +$97.80): still the weakest plan, because
   of the $1,000 payout cap, 50 % cycle consistency and the $1,100 buffer. (Tradeify also requires one trade per week per account;
   its page says an idle account "may" be marked inactive after a message — a keep-alive rule would be needed there too.)
5. **MFFU breach enforcement matters**: if MFFU also breaches on an intraday excursion through the EOD-set floor ("strict"),
   Rapid EOD F1 breach rises from 4.2 % [0–12.5] to 23.1 % [3–50].
6. **Costs**: Miami F1 stays positive under +$5.52/trade costs (breach 11.0 % [4.5–18.9], net +$89.73); Rapid EOD F1 turns
   negative at +$5.52 (breach 44.7 %).
7. Removing NB-1's best trade barely changes the evaluation results (Miami F1 net +$610.86): the static floor protects the
   evaluation, but long-run profit still leans on rare large days.

## 5. Caveats
* One dataset (2019-05 → 2025-08, in-sample for NB-1; ~121 trials have been run on it). Weekly starts overlap heavily (≈ 264
  starts but only ≈ 5 independent years); the bootstrap intervals are wide for a reason.
* Fees for MFFU are third-party list prices; promotions change all economics (Miami at a 30 % code: $257.60).
* Payouts are simulated at the first eligible moment; real review times, KYC and the Miami $12,000 lifetime cap (not reached
  in 180 days at 1 MNQ) are not binding here. Tradeify's bot-ownership question is unresolved (draft email prepared).
* Paper/prospective testing is still required before any real decision.

---

# Appendix — full tables

# NB-1 contract-size study (25K evaluations) — results

Reproduction check vs frozen NB-1 (+$54.51/week, 1,193 trades, net $17,988.86): REPRODUCED (export: 1193 trades, net $17988.86; weekly average over the export's own week grid $55.01).

NB-1 @B, 1 MNQ: weekly avg $55.01, median $0.0, 1193 trades, worst trade $-446.98, largest adverse excursion $578.0, full-period max DD $1783.66. With the MFFU T1 news rule: weekly avg $50.85.

## Risk estimate per contract over time (median by year, $)

| method | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|
| W | 133.0 | 492.0 | 492.0 | 578.0 | 578.0 | 578.0 | 578.0 |
| Q95 | 94.0 | 133.0 | 182.0 | 230.0 | 220.0 | 212.0 | 318.0 |
| Q99 | 124.0 | 239.0 | 293.0 | 335.0 | 325.0 | 308.0 | 422.0 |
| VOL | 73.5 | 211.5 | 186.5 | 291.7 | 214.9 | 233.9 | 326.2 |

## Miami V2

| cfg | pass | breach | breach_ci95 | open | skip_pct | days_to_pass | wk_avg_in_eval | wk_med_in_eval | wk_avg_full | k_avg | k_max | max_loss_trade | max_adverse_trade | full_period_dd | eval_dd_max | surv30 | surv90 | surv180 | p_first_payout | trader_payout_per_attempt | net_per_attempt_after_fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 68.9 | 1.5 | [0.0, 4.5] | 29.5 | 0.0 | 205.0 | 51.48 | 53.9 | 55.01 | 1.0 | 1 | 446.98 | 578.0 | 1783.66 | 1364.78 | 98.4 | 96.2 | 90.1 | 95.1 | 1056.63 | 688.63 |
| F2 | 74.6 | 25.4 | [14.4, 36.7] | 0.0 | 0.0 | 98 | 103.69 | 102.3 | 110.02 | 2.0 | 2 | 893.96 | 1156.0 | 3567.32 | 2729.56 | 53.8 | 28.4 | 0.0 | 59.4 | 884.74 | 516.74 |
| F3 | 56.1 | 43.9 | [31.4, 54.2] | 0.0 | 0.0 | 44.0 | 169.82 | 159.0 | 165.03 | 3.0 | 3 | 1340.94 | 1734.0 | 5350.98 | 3112.32 | 33.1 | 2.7 | 0.0 | 58.8 | 570.54 | 202.54 |
| F4 | 47.3 | 52.7 | [41.7, 61.7] | 0.0 | 0.0 | 30 | 237.32 | 129.0 | 220.04 | 4.0 | 4 | 1787.92 | 2312.0 | 7134.64 | 3083.6 | 21.6 | 0.0 | 0.0 | 60.0 | 450.65 | 82.65 |
| F5 | 44.3 | 55.7 | [45.8, 63.3] | 0.0 | 0.0 | 22 | 355.92 | 45.2 | 275.05 | 5.0 | 5 | 2234.9 | 2890.0 | 8918.3 | 3327.0 | 13.7 | 0.0 | 0.0 | 44.4 | 366.36 | -1.64 |
| F6 | 40.2 | 59.8 | [51.1, 67.0] | 0.0 | 0.0 | 15.0 | 418.13 | 0.0 | 330.06 | 6.0 | 6 | 2681.88 | 3468.0 | 10701.96 | 3398.88 | 3.8 | 0.0 | 0.0 | 40.6 | 374.1 | 6.1 |
| F8 | 31.8 | 68.2 | [59.8, 73.5] | 0.0 | 0.0 | 8.0 | 482.1 | 0.0 | 440.08 | 8.0 | 8 | 3575.84 | 4624.0 | 14269.28 | 4531.84 | 1.2 | 0.0 | 0.0 | 46.4 | 330.85 | -37.15 |
| F10 | 28.8 | 71.2 | [63.6, 76.9] | 0.0 | 0.0 | 3.0 | 585.6 | 0.0 | 550.1 | 10.0 | 10 | 4469.8 | 5780.0 | 17836.6 | 5664.8 | 1.3 | 0.0 | 0.0 | 39.5 | 254.75 | -113.25 |
| W-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.5 | None | 0.79 | 0.0 | None | 1.26 | 4 | None | None | None | 1344.0 | None | None | None | 0.0 | 0.0 | -368.0 |
| W-0.25+min1 | 66.7 | 1.5 | [0.0, 4.5] | 31.8 | 0.0 | 198.0 | 50.64 | 53.9 | None | 1.01 | 4 | None | None | None | 1364.78 | 98.3 | 96.0 | 89.8 | 94.9 | 1048.67 | 680.67 |
| W-0.5 | 4.9 | 3.0 | [0.0, 7.2] | 92.0 | 94.8 | 57 | 3.27 | 0.0 | None | 1.7 | 11 | None | None | None | 3723.02 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | -368.0 |
| W-0.5+min1 | 67.4 | 7.6 | [0.0, 11.7] | 25.0 | 0.0 | 203.0 | 57.79 | 62.5 | None | 1.13 | 11 | None | None | None | 3723.02 | 100.0 | 100.0 | 89.3 | 100.0 | 907.46 | 539.46 |
| W-0.75 | 23.9 | 0.4 | [0.0, 1.1] | 75.8 | 77.7 | 65 | 9.43 | -6.5 | None | 1.47 | 15 | None | None | None | 2464.26 | 100.0 | 100.0 | 100.0 | 39.7 | 95.12 | -272.88 |
| W-0.75+min1 | 63.3 | 12.1 | [0.8, 19.3] | 24.6 | 0.0 | 148 | 52.25 | 60.2 | None | 1.28 | 15 | None | None | None | 2558.22 | 91.0 | 91.0 | 83.8 | 87.4 | 767.21 | 399.21 |
| W-1.0 | 28.4 | 1.1 | [0.0, 3.0] | 70.5 | 74.5 | 58 | 11.46 | -9.9 | None | 1.79 | 19 | None | None | None | 4032.0 | 84.0 | 84.0 | 84.0 | 61.3 | 172.47 | -195.53 |
| W-1.0+min1 | 51.9 | 40.9 | [19.3, 61.4] | 7.2 | 0.0 | 114 | 49.1 | 47.9 | None | 1.48 | 19 | None | None | None | 4032.0 | 85.4 | 46.7 | 43.8 | 79.6 | 438.75 | 70.75 |
| Q95-0.25 | 26.5 | 2.7 | [0.0, 5.7] | 70.8 | 76.9 | 85.5 | 10.52 | -5.1 | None | 1.32 | 7 | None | None | None | 2688.0 | 100.0 | 100.0 | 100.0 | 54.3 | 72.87 | -295.13 |
| Q95-0.25+min1 | 67.4 | 7.6 | [0.4, 11.0] | 25.0 | 0.0 | 164.5 | 57.04 | 71.5 | None | 1.2 | 7 | None | None | None | 2688.0 | 100.0 | 100.0 | 84.8 | 95.5 | 875.88 | 507.88 |
| Q95-0.5 | 28.4 | 1.5 | [0.0, 3.8] | 70.1 | 80.8 | 32 | 9.43 | -12.6 | None | 2.2 | 17 | None | None | None | 2952.0 | 100.0 | 100.0 | 100.0 | 44.0 | 182.97 | -185.03 |
| Q95-0.5+min1 | 39.4 | 60.6 | [40.5, 80.3] | 0.0 | 0.0 | 50.5 | 58.08 | -21.2 | None | 1.89 | 17 | None | None | None | 3262.72 | 76.0 | 50.0 | 31.7 | 65.4 | 366.94 | -1.06 |
| Q95-0.75 | 28.8 | 12.5 | [6.1, 17.8] | 58.7 | 86.2 | 22.0 | 13.39 | -15.0 | None | 3.23 | 20 | None | None | None | 5904.0 | 77.6 | 77.6 | 77.6 | 47.4 | 212.14 | -155.86 |
| Q95-0.75+min1 | 33.0 | 67.0 | [51.5, 80.7] | 0.0 | 0.0 | 24 | 86.36 | -29.6 | None | 2.42 | 20 | None | None | None | 5904.0 | 56.3 | 48.3 | 27.6 | 63.2 | 392.47 | 24.47 |
| Q95-1.0 | 26.1 | 26.1 | [18.2, 31.8] | 47.7 | 88.9 | 11 | 19.55 | -15.8 | None | 4.4 | 20 | None | None | None | 9348.0 | 69.6 | 69.6 | 69.6 | 52.2 | 234.06 | -133.94 |
| Q95-1.0+min1 | 28.4 | 71.6 | [58.0, 82.6] | 0.0 | 0.0 | 15 | 157.48 | -50.2 | None | 3.39 | 20 | None | None | None | 9348.0 | 40.0 | 2.7 | 1.3 | 57.3 | 272.07 | -95.93 |
| Q99-0.25 | 3.4 | 0.0 | [0.0, 0.0] | 96.6 | 95.2 | 50 | 0.54 | -0.3 | None | 1.35 | 6 | None | None | None | 2240.0 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | -368.0 |
| Q99-0.25+min1 | 67.8 | 1.5 | [0.0, 4.5] | 30.7 | 0.0 | 199 | 53.61 | 61.2 | None | 1.07 | 6 | None | None | None | 2240.0 | 100.0 | 100.0 | 92.2 | 97.8 | 985.54 | 617.54 |
| Q99-0.5 | 32.2 | 3.8 | [0.0, 8.0] | 64.0 | 71.3 | 70 | 16.97 | -8.0 | None | 1.63 | 12 | None | None | None | 4436.48 | 83.5 | 83.5 | 83.5 | 69.4 | 299.08 | -68.92 |
| Q99-0.5+min1 | 56.8 | 30.7 | [10.6, 51.5] | 12.5 | 0.0 | 106.5 | 58.89 | 69.8 | None | 1.39 | 12 | None | None | None | 4436.48 | 86.0 | 79.3 | 51.3 | 86.0 | 714.13 | 346.13 |
| Q99-0.75 | 29.5 | 4.9 | [0.8, 8.7] | 65.5 | 79.1 | 35.5 | 12.22 | -12.2 | None | 2.22 | 16 | None | None | None | 3080.9 | 100.0 | 100.0 | 100.0 | 51.3 | 199.63 | -168.37 |
| Q99-0.75+min1 | 33.7 | 66.3 | [48.9, 84.1] | 0.0 | 0.0 | 39 | 59.79 | -1.9 | None | 1.9 | 16 | None | None | None | 3437.24 | 59.6 | 53.9 | 32.6 | 59.6 | 346.12 | -21.88 |
| Q99-1.0 | 29.2 | 9.1 | [2.7, 16.7] | 61.7 | 83.4 | 24 | 13.0 | -14.3 | None | 2.84 | 20 | None | None | None | 4428.0 | 81.8 | 80.5 | 80.5 | 54.5 | 215.16 | -152.84 |
| Q99-1.0+min1 | 31.8 | 68.2 | [51.5, 84.8] | 0.0 | 0.0 | 26.5 | 62.93 | -29.0 | None | 2.26 | 20 | None | None | None | 4428.0 | 61.9 | 47.6 | 29.8 | 64.3 | 351.9 | -16.1 |
| VOL-0.25 | 34.1 | 0.0 | [0.0, 0.0] | 65.9 | 66.7 | 160.0 | 16.1 | -4.7 | None | 1.31 | 8 | None | None | None | 2291.88 | 100.0 | 100.0 | 100.0 | 84.4 | 278.69 | -89.31 |
| VOL-0.25+min1 | 67.0 | 1.5 | [0.0, 4.5] | 31.4 | 0.0 | 171 | 55.05 | 62.7 | None | 1.26 | 8 | None | None | None | 2521.28 | 100.0 | 100.0 | 94.4 | 100.0 | 1014.81 | 646.81 |
| VOL-0.5 | 28.4 | 3.0 | [0.0, 9.1] | 68.6 | 78.4 | 39 | 9.35 | -13.8 | None | 2.12 | 20 | None | None | None | 4126.3 | 85.3 | 85.3 | 85.3 | 64.0 | 316.69 | -51.31 |
| VOL-0.5+min1 | 47.0 | 50.0 | [28.4, 71.6] | 3.0 | 0.0 | 74.0 | 54.5 | 23.2 | None | 1.71 | 20 | None | None | None | 4354.6 | 87.9 | 68.5 | 55.6 | 84.7 | 725.59 | 357.59 |
| VOL-0.75 | 26.5 | 15.9 | [6.8, 25.0] | 57.6 | 84.9 | 22.0 | 10.02 | -15.9 | None | 2.86 | 20 | None | None | None | 4312.0 | 81.4 | 67.1 | 67.1 | 37.1 | 142.81 | -225.19 |
| VOL-0.75+min1 | 27.7 | 72.3 | [60.6, 84.5] | 0.0 | 0.0 | 22 | 69.93 | -44.7 | None | 2.34 | 20 | None | None | None | 4312.0 | 42.5 | 6.8 | 4.1 | 52.1 | 267.73 | -100.27 |
| VOL-1.0 | 24.6 | 32.6 | [18.6, 44.3] | 42.8 | 86.8 | 15 | 19.61 | -16.8 | None | 3.9 | 20 | None | None | None | 4605.22 | 72.3 | 72.3 | 70.8 | 36.9 | 147.23 | -220.77 |
| VOL-1.0+min1 | 24.2 | 75.8 | [64.8, 85.6] | 0.0 | 0.0 | 15.0 | 118.06 | -76.1 | None | 3.27 | 20 | None | None | None | 4605.22 | 20.3 | 1.6 | 0.0 | 43.8 | 187.02 | -180.98 |

Most profitable configuration within each breach limit (ranked by trader payout per attempt after the fee; weekly average shown alongside; a configuration qualifies only if the UPPER end of its 95 % breach interval is within the limit; forced-one-contract variants are excluded as research-only):

- breach ≤ 5%: best economics **F1** (pass 68.9%, breach 1.5%, 205.0 days, net/attempt $688.63); highest weekly in eval **F1** ($51.48/week, breach 1.5%)
- breach ≤ 10%: best economics **F1** (pass 68.9%, breach 1.5%, 205.0 days, net/attempt $688.63); highest weekly in eval **F1** ($51.48/week, breach 1.5%)
- breach ≤ 15%: best economics **F1** (pass 68.9%, breach 1.5%, 205.0 days, net/attempt $688.63); highest weekly in eval **F1** ($51.48/week, breach 1.5%)
- breach ≤ 20%: best economics **F1** (pass 68.9%, breach 1.5%, 205.0 days, net/attempt $688.63); highest weekly in eval **F1** ($51.48/week, breach 1.5%)

## Builder

| cfg | pass | breach | breach_ci95 | open | skip_pct | days_to_pass | wk_avg_in_eval | wk_med_in_eval | wk_avg_full | k_avg | k_max | max_loss_trade | max_adverse_trade | full_period_dd | eval_dd_max | surv30 | surv90 | surv180 | p_first_payout | trader_payout_per_attempt | net_per_attempt_after_fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 83.0 | 4.2 | [0.0, 12.5] | 12.9 | 0.0 | 158 | 53.45 | 55.8 | 55.01 | 1.0 | 1 | 446.98 | 578.0 | 1783.66 | 1364.78 | 50.7 | 3.7 | 0.0 | 9.6 | 21.38 | -83.62 |
| F2 | 54.5 | 45.5 | [34.5, 59.5] | 0.0 | 0.0 | 51.5 | 90.1 | 83.2 | 110.02 | 2.0 | 2 | 893.96 | 1156.0 | 3567.32 | 1718.12 | 34.7 | 0.7 | 0.0 | 9.7 | 34.84 | -70.16 |
| F3 | 51.5 | 48.5 | [36.4, 61.0] | 0.0 | 0.0 | 29.0 | 136.99 | 105.2 | 165.03 | 3.0 | 3 | 1340.94 | 1734.0 | 5350.98 | 2267.46 | 24.3 | 0.7 | 0.0 | 14.0 | 49.82 | -55.18 |
| F4 | 46.6 | 53.4 | [43.2, 63.3] | 0.0 | 0.0 | 17 | 154.36 | -44.0 | 220.04 | 4.0 | 4 | 1787.92 | 2312.0 | 7134.64 | 3023.28 | 16.3 | 0.8 | 0.0 | 7.3 | 27.27 | -77.73 |
| F5 | 40.9 | 59.1 | [47.7, 69.7] | 0.0 | 0.0 | 10.0 | 159.48 | -140.9 | 275.05 | 5.0 | 5 | 2234.9 | 2890.0 | 8918.3 | 2832.4 | 18.5 | 0.9 | 0.0 | 9.3 | 30.3 | -74.7 |
| F6 | 36.0 | 64.0 | [52.7, 73.9] | 0.0 | 0.0 | 8 | 105.79 | -264.7 | 330.06 | 6.0 | 6 | 2681.88 | 3468.0 | 10701.96 | 3398.88 | 15.8 | 0.0 | 0.0 | 11.6 | 36.36 | -68.64 |
| F8 | 36.4 | 63.6 | [55.3, 70.8] | 0.0 | 0.0 | 3.0 | 128.87 | -419.4 | 440.08 | 8.0 | 8 | 3575.84 | 4624.0 | 14269.28 | 5111.84 | 7.3 | 1.0 | 0.0 | 8.3 | 27.27 | -77.73 |
| F10 | 35.2 | 64.8 | [57.6, 69.3] | 0.0 | 0.0 | 3 | 61.99 | -644.1 | 550.1 | 10.0 | 10 | 4469.8 | 5780.0 | 17836.6 | 6389.8 | 6.5 | 1.1 | 0.0 | 8.6 | 24.24 | -80.76 |
| W-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.7 | None | 0.9 | 0.0 | None | 1.0 | 1 | None | None | None | 522.66 | None | None | None | 0.0 | 0.0 | -105.0 |
| W-0.25+min1 | 83.0 | 4.2 | [0.0, 12.5] | 12.9 | 0.0 | 158 | 53.45 | 55.8 | None | 1.0 | 1 | None | None | None | 1364.78 | 50.7 | 3.7 | 0.0 | 9.6 | 21.38 | -83.62 |
| W-0.5 | 4.2 | 0.0 | [0.0, 0.0] | 95.8 | 97.6 | 50 | 1.53 | 0.0 | None | 1.83 | 5 | None | None | None | 1494.86 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | -105.0 |
| W-0.5+min1 | 77.3 | 5.7 | [0.4, 13.3] | 17.0 | 0.0 | 153.5 | 48.73 | 50.2 | None | 1.04 | 5 | None | None | None | 1708.7 | 50.5 | 3.9 | 0.0 | 10.3 | 21.38 | -83.62 |
| W-0.75 | 8.3 | 0.0 | [0.0, 0.0] | 91.7 | 90.4 | 47.5 | 3.17 | -0.7 | None | 1.28 | 7 | None | None | None | 1792.0 | 50.0 | 9.1 | 0.0 | 0.0 | 0.0 | -105.0 |
| W-0.75+min1 | 73.9 | 8.3 | [0.4, 14.0] | 17.8 | 0.0 | 143 | 49.56 | 49.5 | None | 1.05 | 7 | None | None | None | 1792.0 | 49.2 | 4.1 | 0.0 | 9.7 | 19.44 | -85.56 |
| W-1.0 | 22.3 | 0.8 | [0.0, 1.9] | 76.9 | 83.0 | 72 | 8.36 | -1.1 | None | 1.34 | 10 | None | None | None | 2240.0 | 47.5 | 8.5 | 0.0 | 1.7 | 0.84 | -104.16 |
| W-1.0+min1 | 65.5 | 26.5 | [8.3, 42.4] | 8.0 | 0.0 | 128 | 49.65 | 48.8 | None | 1.15 | 10 | None | None | None | 2240.0 | 45.1 | 7.5 | 0.0 | 0.6 | 0.84 | -104.16 |
| Q95-0.25 | 5.3 | 0.0 | [0.0, 0.0] | 94.7 | 90.8 | 51.0 | 3.09 | 1.1 | None | 1.15 | 4 | None | None | None | 1344.0 | 28.6 | 0.0 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q95-0.25+min1 | 76.5 | 9.8 | [1.1, 16.7] | 13.6 | 0.0 | 144.0 | 50.16 | 52.5 | None | 1.03 | 4 | None | None | None | 1539.72 | 47.5 | 4.0 | 0.0 | 10.4 | 21.38 | -83.62 |
| Q95-0.5 | 24.6 | 0.8 | [0.0, 2.3] | 74.6 | 85.1 | 36 | 6.57 | -3.2 | None | 1.65 | 7 | None | None | None | 2240.0 | 38.5 | 3.1 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q95-0.5+min1 | 34.5 | 65.5 | [47.3, 81.8] | 0.0 | 0.0 | 46 | 22.59 | -15.4 | None | 1.37 | 7 | None | None | None | 2240.0 | 16.5 | 2.2 | 0.0 | 1.1 | 1.05 | -103.95 |
| Q95-0.75 | 26.9 | 4.9 | [0.8, 10.2] | 68.2 | 88.7 | 22 | 4.51 | -8.1 | None | 2.33 | 11 | None | None | None | 3444.0 | 47.9 | 2.8 | 0.0 | 7.0 | 13.43 | -91.57 |
| Q95-0.75+min1 | 33.3 | 66.7 | [50.8, 82.6] | 0.0 | 0.0 | 29.0 | 21.32 | -32.4 | None | 1.78 | 12 | None | None | None | 3444.0 | 23.9 | 1.1 | 0.0 | 6.8 | 16.11 | -88.89 |
| Q95-1.0 | 26.1 | 18.9 | [11.4, 25.4] | 54.9 | 90.9 | 9 | 4.44 | -12.1 | None | 3.23 | 18 | None | None | None | 4428.0 | 47.8 | 2.9 | 0.0 | 2.9 | 6.06 | -98.94 |
| Q95-1.0+min1 | 33.0 | 67.0 | [52.3, 80.3] | 0.0 | 0.0 | 15 | 26.81 | -67.1 | None | 2.27 | 18 | None | None | None | 4428.0 | 14.9 | 2.3 | 0.0 | 3.4 | 9.09 | -95.91 |
| Q99-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.0 | None | 0.52 | 0.0 | None | 1.18 | 2 | None | None | None | 896.0 | None | None | None | 0.0 | 0.0 | -105.0 |
| Q99-0.25+min1 | 79.9 | 4.2 | [0.0, 12.5] | 15.9 | 0.0 | 170 | 49.72 | 50.2 | None | 1.01 | 2 | None | None | None | 1364.78 | 51.7 | 3.8 | 0.0 | 10.0 | 21.38 | -83.62 |
| Q99-0.5 | 28.4 | 0.0 | [0.0, 0.0] | 71.6 | 82.2 | 72 | 10.46 | 1.4 | None | 1.24 | 5 | None | None | None | 1344.0 | 42.7 | 10.7 | 0.0 | 5.3 | 3.36 | -101.64 |
| Q99-0.5+min1 | 70.5 | 20.8 | [4.5, 35.6] | 8.7 | 0.0 | 128.0 | 52.11 | 52.5 | None | 1.09 | 5 | None | None | None | 1505.4 | 33.3 | 5.9 | 0.0 | 8.6 | 15.34 | -89.66 |
| Q99-0.75 | 25.0 | 2.7 | [0.0, 6.1] | 72.3 | 84.3 | 36.0 | 7.47 | -2.4 | None | 1.68 | 8 | None | None | None | 2240.0 | 36.4 | 4.5 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q99-0.75+min1 | 35.2 | 64.8 | [47.0, 81.8] | 0.0 | 0.0 | 43 | 30.76 | -5.9 | None | 1.42 | 8 | None | None | None | 2240.0 | 20.4 | 2.2 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q99-1.0 | 26.1 | 2.7 | [0.4, 5.7] | 71.2 | 87.1 | 24 | 7.02 | -3.3 | None | 2.13 | 12 | None | None | None | 2460.0 | 46.4 | 2.9 | 0.0 | 4.3 | 3.94 | -101.06 |
| Q99-1.0+min1 | 34.8 | 65.2 | [48.5, 82.2] | 0.0 | 0.0 | 36.5 | 31.16 | -15.5 | None | 1.7 | 12 | None | None | None | 2460.0 | 29.3 | 0.0 | 0.0 | 5.4 | 6.57 | -98.43 |
| VOL-0.25 | 18.2 | 0.0 | [0.0, 0.0] | 81.8 | 85.2 | 107.5 | 7.33 | 1.1 | None | 1.13 | 5 | None | None | None | 851.82 | 16.7 | 0.0 | 0.0 | 0.0 | 0.0 | -105.0 |
| VOL-0.25+min1 | 83.7 | 4.2 | [0.0, 12.5] | 12.1 | 0.0 | 165 | 53.69 | 55.9 | None | 1.04 | 5 | None | None | None | 1364.78 | 54.3 | 1.8 | 0.0 | 7.7 | 17.57 | -87.43 |
| VOL-0.5 | 24.6 | 3.4 | [0.0, 10.2] | 72.0 | 82.2 | 53 | 6.39 | -2.0 | None | 1.62 | 13 | None | None | None | 1505.76 | 53.8 | 9.2 | 0.0 | 15.4 | 26.86 | -78.14 |
| VOL-0.5+min1 | 40.9 | 42.0 | [19.7, 67.8] | 17.0 | 0.0 | 76.0 | 27.14 | 5.0 | None | 1.32 | 13 | None | None | None | 2081.6 | 66.7 | 0.9 | 0.0 | 33.3 | 89.77 | -15.23 |
| VOL-0.75 | 22.7 | 5.3 | [1.1, 8.7] | 72.0 | 87.3 | 22.5 | 1.91 | -9.0 | None | 2.23 | 20 | None | None | None | 2226.14 | 55.0 | 1.7 | 0.0 | 1.7 | 3.03 | -101.97 |
| VOL-0.75+min1 | 31.8 | 68.2 | [51.1, 84.1] | 0.0 | 0.0 | 30.5 | 21.23 | -31.8 | None | 1.78 | 20 | None | None | None | 2884.1 | 34.5 | 1.2 | 0.0 | 6.0 | 15.15 | -89.85 |
| VOL-1.0 | 23.9 | 16.3 | [5.7, 25.4] | 59.8 | 89.6 | 9 | 1.26 | -11.0 | None | 2.91 | 20 | None | None | None | 2637.46 | 44.4 | 7.9 | 0.0 | 0.0 | 0.0 | -105.0 |
| VOL-1.0+min1 | 24.6 | 75.4 | [63.6, 86.7] | 0.0 | 0.0 | 9 | -10.14 | -74.7 | None | 2.23 | 20 | None | None | None | 2797.44 | 15.4 | 3.1 | 0.0 | 0.0 | 0.0 | -105.0 |

Most profitable configuration within each breach limit (ranked by trader payout per attempt after the fee; weekly average shown alongside; a configuration qualifies only if the UPPER end of its 95 % breach interval is within the limit; forced-one-contract variants are excluded as research-only):

- breach ≤ 5%: best economics **Q99-0.5** (pass 28.4%, breach 0.0%, 72 days, net/attempt $-101.64); highest weekly in eval **Q99-0.5** ($10.46/week, breach 0.0%)
- breach ≤ 10%: best economics **Q99-1.0** (pass 26.1%, breach 2.7%, 24 days, net/attempt $-101.06); highest weekly in eval **Q99-0.5** ($10.46/week, breach 0.0%)
- breach ≤ 15%: best economics **VOL-0.5** (pass 24.6%, breach 3.4%, 53 days, net/attempt $-78.14); highest weekly in eval **F1** ($53.45/week, breach 4.2%)
- breach ≤ 20%: best economics **VOL-0.5** (pass 24.6%, breach 3.4%, 53 days, net/attempt $-78.14); highest weekly in eval **F1** ($53.45/week, breach 4.2%)

## Builder (strict: intraday excursion also breaches)

| cfg | pass | breach | breach_ci95 | open | skip_pct | days_to_pass | wk_avg_in_eval | wk_med_in_eval | wk_avg_full | k_avg | k_max | max_loss_trade | max_adverse_trade | full_period_dd | eval_dd_max | surv30 | surv90 | surv180 | p_first_payout | trader_payout_per_attempt | net_per_attempt_after_fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 65.9 | 23.1 | [3.0, 50.0] | 11.0 | 0.0 | 134.0 | 47.45 | 47.3 | 55.01 | 1.0 | 1 | 446.98 | 578.0 | 1783.66 | 1140.88 | 49.4 | 4.6 | 0.0 | 4.6 | 8.46 | -96.54 |
| F2 | 47.3 | 52.7 | [39.8, 65.9] | 0.0 | 0.0 | 45 | 105.81 | 96.9 | 110.02 | 2.0 | 2 | 893.96 | 1156.0 | 3567.32 | 1495.84 | 33.6 | 0.8 | 0.0 | 10.4 | 32.68 | -72.32 |
| F3 | 36.4 | 63.6 | [51.1, 75.8] | 0.0 | 0.0 | 22.5 | 161.48 | 77.8 | 165.03 | 3.0 | 3 | 1340.94 | 1734.0 | 5350.98 | 2188.44 | 20.8 | 1.0 | 0.0 | 13.5 | 35.96 | -69.04 |
| F4 | 35.2 | 64.8 | [53.4, 75.8] | 0.0 | 0.0 | 15 | 238.3 | 82.4 | 220.04 | 4.0 | 4 | 1787.92 | 2312.0 | 7134.64 | 2917.92 | 11.8 | 1.1 | 0.0 | 6.5 | 18.18 | -86.82 |
| F5 | 32.2 | 67.8 | [57.6, 76.9] | 0.0 | 0.0 | 9 | 319.05 | 64.0 | 275.05 | 5.0 | 5 | 2234.9 | 2890.0 | 8918.3 | 2832.4 | 17.6 | 0.0 | 0.0 | 9.4 | 24.24 | -80.76 |
| F6 | 30.7 | 69.3 | [60.2, 77.7] | 0.0 | 0.0 | 4 | 391.64 | 71.2 | 330.06 | 6.0 | 6 | 2681.88 | 3468.0 | 10701.96 | 3056.76 | 14.8 | 0.0 | 0.0 | 12.3 | 30.3 | -74.7 |
| F8 | 29.2 | 70.8 | [62.5, 76.5] | 0.0 | 0.0 | 3 | 519.37 | 0.0 | 440.08 | 8.0 | 8 | 3575.84 | 4624.0 | 14269.28 | 5111.84 | 0.0 | 0.0 | 0.0 | 5.2 | 12.12 | -92.88 |
| F10 | 25.8 | 74.2 | [68.6, 78.0] | 0.0 | 0.0 | 2.0 | 562.8 | 0.0 | 550.1 | 10.0 | 10 | 4469.8 | 5780.0 | 17836.6 | 6389.8 | 0.0 | 0.0 | 0.0 | 5.9 | 12.12 | -92.88 |
| W-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.7 | None | 0.9 | 0.0 | None | 1.0 | 1 | None | None | None | 522.66 | None | None | None | 0.0 | 0.0 | -105.0 |
| W-0.25+min1 | 65.9 | 23.1 | [3.0, 50.0] | 11.0 | 0.0 | 134.0 | 47.45 | 47.3 | None | 1.0 | 1 | None | None | None | 1140.88 | 49.4 | 4.6 | 0.0 | 4.6 | 8.46 | -96.54 |
| W-0.5 | 4.2 | 2.3 | [0.0, 5.7] | 93.6 | 97.5 | 50 | 1.79 | 0.0 | None | 1.83 | 5 | None | None | None | 1494.86 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | -105.0 |
| W-0.5+min1 | 59.8 | 30.3 | [7.2, 53.8] | 9.8 | 0.0 | 122.5 | 46.0 | 45.2 | None | 1.04 | 5 | None | None | None | 1494.86 | 49.4 | 5.1 | 0.0 | 5.1 | 8.46 | -96.54 |
| W-0.75 | 8.3 | 0.4 | [0.0, 1.1] | 91.3 | 90.3 | 47.5 | 3.26 | -0.7 | None | 1.28 | 7 | None | None | None | 1792.0 | 50.0 | 9.1 | 0.0 | 0.0 | 0.0 | -105.0 |
| W-0.75+min1 | 57.2 | 30.3 | [6.8, 53.8] | 12.5 | 0.0 | 116 | 45.3 | 43.6 | None | 1.06 | 7 | None | None | None | 1792.0 | 47.7 | 5.3 | 0.0 | 5.3 | 8.46 | -96.54 |
| W-1.0 | 22.3 | 0.8 | [0.0, 1.9] | 76.9 | 83.0 | 72 | 8.57 | -0.8 | None | 1.34 | 10 | None | None | None | 2240.0 | 45.8 | 8.5 | 0.0 | 1.7 | 0.84 | -104.16 |
| W-1.0+min1 | 52.7 | 47.3 | [21.6, 70.8] | 0.0 | 0.0 | 107 | 59.3 | 48.8 | None | 1.18 | 10 | None | None | None | 2240.0 | 37.4 | 0.7 | 0.0 | 0.7 | 0.84 | -104.16 |
| Q95-0.25 | 5.3 | 1.9 | [0.0, 3.8] | 92.8 | 90.7 | 51.0 | 3.45 | 1.1 | None | 1.15 | 4 | None | None | None | 1344.0 | 28.6 | 0.0 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q95-0.25+min1 | 58.0 | 31.4 | [10.2, 55.3] | 10.6 | 0.0 | 121 | 46.67 | 45.0 | None | 1.03 | 4 | None | None | None | 1479.24 | 45.8 | 5.2 | 0.0 | 5.2 | 8.46 | -96.54 |
| Q95-0.5 | 24.6 | 0.8 | [0.0, 2.3] | 74.6 | 85.1 | 36 | 6.82 | -2.7 | None | 1.65 | 7 | None | None | None | 2240.0 | 38.5 | 3.1 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q95-0.5+min1 | 34.5 | 65.5 | [47.3, 81.8] | 0.0 | 0.0 | 46 | 35.52 | -0.3 | None | 1.4 | 7 | None | None | None | 2240.0 | 14.3 | 2.2 | 0.0 | 1.1 | 1.05 | -103.95 |
| Q95-0.75 | 26.1 | 9.1 | [4.2, 13.6] | 64.8 | 88.2 | 21 | 6.76 | -4.6 | None | 2.33 | 11 | None | None | None | 3444.0 | 39.1 | 2.9 | 0.0 | 7.2 | 13.43 | -91.57 |
| Q95-0.75+min1 | 31.8 | 68.2 | [52.7, 84.5] | 0.0 | 0.0 | 26.5 | 59.17 | 12.9 | None | 1.88 | 12 | None | None | None | 3444.0 | 20.2 | 1.2 | 0.0 | 7.1 | 16.11 | -88.89 |
| Q95-1.0 | 26.1 | 25.4 | [18.6, 30.7] | 48.5 | 89.9 | 9 | 13.12 | 0.0 | None | 3.24 | 18 | None | None | None | 4428.0 | 40.6 | 2.9 | 0.0 | 2.9 | 6.06 | -98.94 |
| Q95-1.0+min1 | 30.7 | 69.3 | [54.2, 81.8] | 0.0 | 0.0 | 11 | 108.94 | 11.6 | None | 2.53 | 18 | None | None | None | 4428.0 | 12.3 | 2.5 | 0.0 | 3.7 | 9.09 | -95.91 |
| Q99-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.0 | None | 0.52 | 0.0 | None | 1.18 | 2 | None | None | None | 896.0 | None | None | None | 0.0 | 0.0 | -105.0 |
| Q99-0.25+min1 | 62.9 | 24.6 | [3.8, 50.0] | 12.5 | 0.0 | 143.0 | 44.4 | 43.6 | None | 1.01 | 2 | None | None | None | 1140.88 | 50.6 | 4.8 | 0.0 | 4.8 | 8.46 | -96.54 |
| Q99-0.5 | 28.4 | 0.4 | [0.0, 1.1] | 71.2 | 82.1 | 72 | 10.58 | 1.5 | None | 1.24 | 5 | None | None | None | 1344.0 | 42.7 | 10.7 | 0.0 | 5.3 | 3.36 | -101.64 |
| Q99-0.5+min1 | 54.9 | 39.0 | [16.3, 62.5] | 6.1 | 0.0 | 99 | 49.0 | 47.9 | None | 1.1 | 5 | None | None | None | 1494.86 | 32.4 | 2.8 | 0.0 | 2.8 | 3.36 | -101.64 |
| Q99-0.75 | 25.0 | 3.8 | [0.0, 6.8] | 71.2 | 84.1 | 36.0 | 8.6 | -1.8 | None | 1.68 | 8 | None | None | None | 1968.0 | 36.4 | 4.5 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q99-0.75+min1 | 34.5 | 65.5 | [48.1, 83.0] | 0.0 | 0.0 | 43 | 49.17 | 10.1 | None | 1.45 | 8 | None | None | None | 1968.0 | 12.1 | 2.2 | 0.0 | 0.0 | 0.0 | -105.0 |
| Q99-1.0 | 26.1 | 4.2 | [0.8, 6.1] | 69.7 | 86.8 | 24 | 8.28 | -2.1 | None | 2.13 | 12 | None | None | None | 2460.0 | 44.9 | 2.9 | 0.0 | 4.3 | 3.94 | -101.06 |
| Q99-1.0+min1 | 33.0 | 67.0 | [50.8, 83.3] | 0.0 | 0.0 | 32 | 53.52 | 10.3 | None | 1.73 | 12 | None | None | None | 2460.0 | 20.7 | 0.0 | 0.0 | 5.7 | 6.57 | -98.43 |
| VOL-0.25 | 18.2 | 0.0 | [0.0, 0.0] | 81.8 | 85.2 | 107.5 | 7.33 | 1.1 | None | 1.13 | 5 | None | None | None | 851.82 | 16.7 | 0.0 | 0.0 | 0.0 | 0.0 | -105.0 |
| VOL-0.25+min1 | 66.7 | 21.6 | [2.7, 46.6] | 11.7 | 0.0 | 135.5 | 48.42 | 46.8 | None | 1.05 | 5 | None | None | None | 1208.14 | 47.7 | 2.3 | 0.0 | 2.3 | 4.65 | -100.35 |
| VOL-0.5 | 24.6 | 3.8 | [0.0, 11.4] | 71.6 | 82.2 | 53 | 7.15 | -1.8 | None | 1.62 | 13 | None | None | None | 1505.76 | 53.8 | 9.2 | 0.0 | 15.4 | 26.86 | -78.14 |
| VOL-0.5+min1 | 39.4 | 59.1 | [35.6, 82.6] | 1.5 | 0.0 | 73.5 | 32.15 | 2.6 | None | 1.37 | 13 | None | None | None | 1829.72 | 68.3 | 1.0 | 0.0 | 34.6 | 89.77 | -15.23 |
| VOL-0.75 | 22.7 | 8.3 | [2.7, 13.3] | 68.9 | 87.0 | 22.5 | 3.38 | -7.8 | None | 2.23 | 20 | None | None | None | 2226.14 | 46.7 | 0.0 | 0.0 | 1.7 | 3.03 | -101.97 |
| VOL-0.75+min1 | 27.7 | 72.3 | [58.3, 86.4] | 0.0 | 0.0 | 24 | 43.61 | -11.8 | None | 1.87 | 20 | None | None | None | 2833.84 | 15.1 | 0.0 | 0.0 | 6.8 | 15.15 | -89.85 |
| VOL-1.0 | 23.5 | 28.0 | [14.0, 42.4] | 48.5 | 88.3 | 9.0 | 8.06 | -5.5 | None | 2.94 | 20 | None | None | None | 2637.46 | 40.3 | 4.8 | 0.0 | 0.0 | 0.0 | -105.0 |
| VOL-1.0+min1 | 23.5 | 76.5 | [65.2, 87.1] | 0.0 | 0.0 | 9.0 | 57.06 | -12.7 | None | 2.51 | 20 | None | None | None | 2797.44 | 12.9 | 0.0 | 0.0 | 0.0 | 0.0 | -105.0 |

Most profitable configuration within each breach limit (ranked by trader payout per attempt after the fee; weekly average shown alongside; a configuration qualifies only if the UPPER end of its 95 % breach interval is within the limit; forced-one-contract variants are excluded as research-only):

- breach ≤ 5%: best economics **Q99-0.5** (pass 28.4%, breach 0.4%, 72 days, net/attempt $-101.64); highest weekly in eval **Q99-0.5** ($10.58/week, breach 0.4%)
- breach ≤ 10%: best economics **Q99-1.0** (pass 26.1%, breach 4.2%, 24 days, net/attempt $-101.06); highest weekly in eval **Q99-0.5** ($10.58/week, breach 0.4%)
- breach ≤ 15%: best economics **VOL-0.5** (pass 24.6%, breach 3.8%, 53 days, net/attempt $-78.14); highest weekly in eval **Q99-0.5** ($10.58/week, breach 0.4%)
- breach ≤ 20%: best economics **VOL-0.5** (pass 24.6%, breach 3.8%, 53 days, net/attempt $-78.14); highest weekly in eval **Q99-0.5** ($10.58/week, breach 0.4%)

## Rapid EOD

| cfg | pass | breach | breach_ci95 | open | skip_pct | days_to_pass | wk_avg_in_eval | wk_med_in_eval | wk_avg_full | k_avg | k_max | max_loss_trade | max_adverse_trade | full_period_dd | eval_dd_max | surv30 | surv90 | surv180 | p_first_payout | trader_payout_per_attempt | net_per_attempt_after_fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 68.6 | 4.2 | [0.0, 12.5] | 27.3 | 0.0 | 163 | 54.7 | 58.3 | 55.01 | 1.0 | 1 | 446.98 | 578.0 | 1783.66 | 1908.74 | 100.0 | 98.3 | 96.7 | 71.3 | 488.85 | 343.85 |
| F2 | 42.0 | 51.1 | [36.4, 68.6] | 6.8 | 0.0 | 107 | 89.13 | 13.1 | 110.02 | 2.0 | 2 | 893.96 | 1156.0 | 3567.32 | 3817.48 | 76.6 | 53.2 | 20.7 | 64.0 | 591.29 | 446.29 |
| F3 | 38.6 | 56.8 | [43.2, 70.5] | 4.5 | 0.0 | 93.5 | 141.53 | 3.4 | 165.03 | 3.0 | 3 | 1340.94 | 1734.0 | 5350.98 | 4094.34 | 57.8 | 34.3 | 0.0 | 53.9 | 701.87 | 556.87 |
| F4 | 33.7 | 64.0 | [52.3, 75.4] | 2.3 | 0.0 | 81 | 199.7 | -30.6 | 220.04 | 4.0 | 4 | 1787.92 | 2312.0 | 7134.64 | 5459.12 | 41.6 | 0.0 | 0.0 | 46.1 | 354.49 | 209.49 |
| F5 | 29.5 | 68.2 | [56.8, 78.8] | 2.3 | 0.0 | 79.5 | 251.83 | -118.8 | 275.05 | 5.0 | 5 | 2234.9 | 2890.0 | 8918.3 | 6823.9 | 20.5 | 0.0 | 0.0 | 42.3 | 325.58 | 180.58 |
| F6 | 27.3 | 70.8 | [60.2, 81.4] | 1.9 | 0.0 | 79.0 | 299.36 | -244.4 | 330.06 | 6.0 | 6 | 2681.88 | 3468.0 | 10701.96 | 8188.68 | 15.3 | 0.0 | 0.0 | 37.5 | 278.98 | 133.98 |
| F8 | 22.3 | 75.8 | [67.4, 84.1] | 1.9 | 0.0 | 71 | 382.4 | -461.9 | 440.08 | 8.0 | 8 | 3575.84 | 4624.0 | 14269.28 | 10918.24 | 0.0 | 0.0 | 0.0 | 28.8 | 220.98 | 75.98 |
| F10 | 20.5 | 77.7 | [69.7, 85.6] | 1.9 | 0.0 | 70.5 | 464.3 | -722.2 | 550.1 | 10.0 | 10 | 4469.8 | 5780.0 | 17836.6 | 13647.8 | 0.0 | 0.0 | 0.0 | 38.9 | 279.76 | 134.76 |
| W-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.7 | None | 0.9 | 0.0 | None | 1.0 | 1 | None | None | None | 522.66 | None | None | None | 0.0 | 0.0 | -145.0 |
| W-0.25+min1 | 68.6 | 4.2 | [0.0, 12.5] | 27.3 | 0.0 | 163 | 54.47 | 58.3 | None | 1.0 | 3 | None | None | None | 3261.22 | 100.0 | 98.3 | 96.7 | 71.3 | 488.85 | 343.85 |
| W-0.5 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.5 | None | 0.66 | 0.0 | None | 1.96 | 7 | None | None | None | 2688.0 | None | None | None | 0.0 | 0.0 | -145.0 |
| W-0.5+min1 | 59.5 | 4.2 | [0.0, 12.5] | 36.4 | 0.0 | 179 | 51.84 | 53.4 | None | 1.07 | 7 | None | None | None | 6911.92 | 100.0 | 98.1 | 96.2 | 79.0 | 396.02 | 251.02 |
| W-0.75 | 3.8 | 1.1 | [0.0, 3.4] | 95.1 | 90.4 | 65.0 | 1.16 | -0.7 | None | 1.36 | 17 | None | None | None | 3757.58 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | -145.0 |
| W-0.75+min1 | 50.8 | 12.1 | [0.4, 21.6] | 37.1 | 0.0 | 178.5 | 42.45 | 43.6 | None | 1.12 | 17 | None | None | None | 8261.88 | 100.0 | 100.0 | 99.3 | 76.1 | 309.1 | 164.1 |
| W-1.0 | 10.2 | 4.5 | [0.0, 13.6] | 85.2 | 82.9 | 80 | 2.28 | -2.4 | None | 1.42 | 20 | None | None | None | 8960.0 | 100.0 | 100.0 | 100.0 | 7.4 | 3.82 | -141.18 |
| W-1.0+min1 | 40.9 | 37.5 | [13.3, 61.0] | 21.6 | 0.0 | 177.5 | 36.3 | 18.7 | None | 1.27 | 20 | None | None | None | 10009.06 | 100.0 | 97.2 | 96.3 | 31.5 | 84.87 | -60.13 |
| Q95-0.25 | 1.1 | 0.0 | [0.0, 0.0] | 98.9 | 91.0 | 58 | 2.07 | 1.1 | None | 1.17 | 5 | None | None | None | 2240.0 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | -145.0 |
| Q95-0.25+min1 | 56.1 | 9.5 | [1.1, 18.2] | 34.5 | 0.0 | 178.5 | 48.83 | 54.5 | None | 1.08 | 6 | None | None | None | 5808.6 | 100.0 | 98.0 | 97.3 | 79.7 | 377.5 | 232.5 |
| Q95-0.5 | 9.8 | 0.8 | [0.0, 2.3] | 89.4 | 85.0 | 82.5 | 1.77 | -3.2 | None | 1.84 | 18 | None | None | None | 4085.14 | 100.0 | 100.0 | 100.0 | 26.9 | 15.77 | -129.23 |
| Q95-0.5+min1 | 21.2 | 75.4 | [54.9, 92.8] | 3.4 | 0.0 | 121.0 | 13.65 | -3.9 | None | 1.59 | 20 | None | None | None | 22973.08 | 73.2 | 53.6 | 46.4 | 46.4 | 79.58 | -65.42 |
| Q95-0.75 | 5.3 | 9.8 | [2.3, 17.8] | 84.8 | 85.7 | 159.5 | 28.76 | -9.9 | None | 6.57 | 20 | None | None | None | 22537.82 | 85.7 | 85.7 | 83.3 | 0.0 | 0.0 | -145.0 |
| Q95-0.75+min1 | 6.1 | 90.5 | [78.8, 98.1] | 3.4 | 0.0 | 171.0 | 113.54 | -37.7 | None | 4.9 | 20 | None | None | None | 22537.82 | 68.8 | 68.8 | 0.0 | 6.2 | 11.18 | -133.82 |
| Q95-1.0 | 6.1 | 26.9 | [17.4, 34.1] | 67.0 | 87.1 | 103.0 | 30.6 | -14.9 | None | 8.4 | 20 | None | None | None | 22491.2 | 56.2 | 56.2 | 56.2 | 6.2 | 3.51 | -141.49 |
| Q95-1.0+min1 | 11.4 | 88.3 | [74.2, 97.7] | 0.4 | 0.0 | 210.0 | 279.22 | -77.3 | None | 6.25 | 20 | None | None | None | 22491.2 | 26.7 | 0.0 | 0.0 | 6.7 | 7.02 | -137.98 |
| Q99-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.0 | None | 0.52 | 0.0 | None | 1.18 | 2 | None | None | None | 896.0 | None | None | None | 0.0 | 0.0 | -145.0 |
| Q99-0.25+min1 | 60.2 | 4.2 | [0.0, 12.5] | 35.6 | 0.0 | 178 | 49.11 | 53.4 | None | 1.02 | 4 | None | None | None | 4645.32 | 100.0 | 98.1 | 96.2 | 81.1 | 488.85 | 343.85 |
| Q99-0.5 | 15.9 | 0.0 | [0.0, 0.0] | 84.1 | 82.8 | 79.5 | 5.02 | 1.4 | None | 1.32 | 12 | None | None | None | 4171.02 | 100.0 | 100.0 | 100.0 | 61.9 | 71.24 | -73.76 |
| Q99-0.5+min1 | 49.6 | 30.7 | [8.3, 49.2] | 19.7 | 0.0 | 190 | 45.15 | 52.3 | None | 1.17 | 12 | None | None | None | 7985.84 | 100.0 | 90.1 | 65.6 | 83.2 | 282.49 | 137.49 |
| Q99-0.75 | 6.4 | 9.1 | [0.0, 19.7] | 84.5 | 82.9 | 80 | 10.4 | -3.0 | None | 2.92 | 20 | None | None | None | 21297.6 | 100.0 | 100.0 | 100.0 | 5.9 | 1.85 | -143.15 |
| Q99-0.75+min1 | 11.4 | 86.4 | [70.1, 97.7] | 2.3 | 0.0 | 122.0 | 48.0 | -7.8 | None | 2.54 | 20 | None | None | None | 21840.48 | 96.7 | 96.7 | 86.7 | 20.0 | 25.21 | -119.79 |
| Q99-1.0 | 5.3 | 9.1 | [1.5, 17.0] | 85.6 | 84.0 | 212.0 | 35.17 | -7.1 | None | 5.98 | 20 | None | None | None | 23126.12 | 78.6 | 78.6 | 72.7 | 0.0 | 0.0 | -145.0 |
| Q99-1.0+min1 | 8.0 | 87.9 | [72.0, 98.5] | 4.2 | 0.0 | 287 | 184.65 | -26.4 | None | 5.43 | 20 | None | None | None | 23126.12 | 52.4 | 38.1 | 0.0 | 0.0 | 0.0 | -145.0 |
| VOL-0.25 | 15.2 | 0.0 | [0.0, 0.0] | 84.8 | 85.1 | 153.5 | 7.04 | 1.1 | None | 1.13 | 5 | None | None | None | 992.16 | 100.0 | 100.0 | 100.0 | 7.5 | 6.46 | -138.54 |
| VOL-0.25+min1 | 62.5 | 4.2 | [0.0, 12.5] | 33.3 | 0.0 | 184 | 53.29 | 57.5 | None | 1.08 | 11 | None | None | None | 4718.56 | 100.0 | 93.9 | 92.1 | 77.6 | 478.16 | 333.16 |
| VOL-0.5 | 7.2 | 3.4 | [0.0, 10.2] | 89.4 | 80.1 | 150 | 32.53 | -2.0 | None | 3.48 | 20 | None | None | None | 17315.2 | 100.0 | 100.0 | 100.0 | 26.3 | 22.6 | -122.4 |
| VOL-0.5+min1 | 22.3 | 39.8 | [17.8, 64.8] | 37.9 | 0.0 | 169 | 145.95 | 8.4 | None | 2.74 | 20 | None | None | None | 17315.2 | 100.0 | 94.9 | 50.8 | 35.6 | 135.58 | -9.42 |
| VOL-0.75 | 1.9 | 8.7 | [1.9, 15.9] | 89.4 | 85.4 | 93 | 19.99 | -9.1 | None | 5.0 | 20 | None | None | None | 22571.68 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | -145.0 |
| VOL-0.75+min1 | 5.3 | 88.3 | [77.3, 98.9] | 6.4 | 0.0 | 146.0 | 146.86 | -31.8 | None | 4.08 | 20 | None | None | None | 22855.64 | 92.9 | 64.3 | 0.0 | 0.0 | 0.0 | -145.0 |
| VOL-1.0 | 2.7 | 25.0 | [11.0, 36.4] | 72.3 | 87.5 | 86 | 26.0 | -12.9 | None | 6.21 | 20 | None | None | None | 23156.02 | 71.4 | 71.4 | 66.7 | 28.6 | 4.12 | -140.88 |
| VOL-1.0+min1 | 4.9 | 93.9 | [87.1, 99.6] | 1.1 | 0.0 | 280 | 212.52 | -79.4 | None | 5.55 | 20 | None | None | None | 23156.02 | 84.6 | 53.8 | 0.0 | 69.2 | 32.26 | -112.74 |

Most profitable configuration within each breach limit (ranked by trader payout per attempt after the fee; weekly average shown alongside; a configuration qualifies only if the UPPER end of its 95 % breach interval is within the limit; forced-one-contract variants are excluded as research-only):

- breach ≤ 5%: best economics **Q99-0.5** (pass 15.9%, breach 0.0%, 79.5 days, net/attempt $-73.76); highest weekly in eval **VOL-0.25** ($7.04/week, breach 0.0%)
- breach ≤ 10%: best economics **Q99-0.5** (pass 15.9%, breach 0.0%, 79.5 days, net/attempt $-73.76); highest weekly in eval **VOL-0.25** ($7.04/week, breach 0.0%)
- breach ≤ 15%: best economics **F1** (pass 68.6%, breach 4.2%, 163 days, net/attempt $343.85); highest weekly in eval **F1** ($54.7/week, breach 4.2%)
- breach ≤ 20%: best economics **F1** (pass 68.6%, breach 4.2%, 163 days, net/attempt $343.85); highest weekly in eval **F1** ($54.7/week, breach 4.2%)

## Rapid EOD (strict: intraday excursion also breaches)

| cfg | pass | breach | breach_ci95 | open | skip_pct | days_to_pass | wk_avg_in_eval | wk_med_in_eval | wk_avg_full | k_avg | k_max | max_loss_trade | max_adverse_trade | full_period_dd | eval_dd_max | surv30 | surv90 | surv180 | p_first_payout | trader_payout_per_attempt | net_per_attempt_after_fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 55.3 | 23.1 | [3.0, 50.0] | 21.6 | 0.0 | 136.5 | 47.25 | 52.6 | 55.01 | 1.0 | 1 | 446.98 | 578.0 | 1783.66 | 1908.74 | 99.3 | 90.4 | 85.6 | 59.6 | 260.0 | 115.0 |
| F2 | 35.2 | 61.4 | [43.6, 80.3] | 3.4 | 0.0 | 88 | 100.15 | 66.6 | 110.02 | 2.0 | 2 | 893.96 | 1156.0 | 3567.32 | 2438.6 | 71.0 | 45.2 | 0.0 | 63.4 | 473.47 | 328.47 |
| F3 | 28.0 | 70.5 | [56.1, 84.8] | 1.5 | 0.0 | 78.5 | 180.88 | 80.4 | 165.03 | 3.0 | 3 | 1340.94 | 1734.0 | 5350.98 | 3418.32 | 50.0 | 4.1 | 0.0 | 43.2 | 205.18 | 60.18 |
| F4 | 22.3 | 76.1 | [64.0, 87.5] | 1.5 | 0.0 | 78 | 236.02 | 72.0 | 220.04 | 4.0 | 4 | 1787.92 | 2312.0 | 7134.64 | 4877.2 | 25.4 | 0.0 | 0.0 | 39.0 | 193.83 | 48.83 |
| F5 | 17.4 | 81.1 | [71.2, 90.5] | 1.5 | 0.0 | 71.0 | 304.43 | 52.2 | 275.05 | 5.0 | 5 | 2234.9 | 2890.0 | 8918.3 | 6096.5 | 13.0 | 0.0 | 0.0 | 30.4 | 117.19 | -27.81 |
| F6 | 16.3 | 82.2 | [72.7, 91.3] | 1.5 | 0.0 | 72 | 377.56 | 55.3 | 330.06 | 6.0 | 6 | 2681.88 | 3468.0 | 10701.96 | 7315.8 | 0.0 | 0.0 | 0.0 | 18.6 | 73.56 | -71.44 |
| F8 | 12.5 | 86.0 | [77.7, 92.4] | 1.5 | 0.0 | 77 | 486.2 | 13.5 | 440.08 | 8.0 | 8 | 3575.84 | 4624.0 | 14269.28 | 9754.4 | 0.0 | 0.0 | 0.0 | 6.1 | 18.36 | -126.64 |
| F10 | 9.8 | 89.0 | [83.7, 93.9] | 1.1 | 0.0 | 90.5 | 547.58 | 0.0 | 550.1 | 10.0 | 10 | 4469.8 | 5780.0 | 17836.6 | 12193.0 | 0.0 | 0.0 | 0.0 | 23.1 | 32.39 | -112.61 |
| W-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.7 | None | 0.9 | 0.0 | None | 1.0 | 1 | None | None | None | 522.66 | None | None | None | 0.0 | 0.0 | -145.0 |
| W-0.25+min1 | 55.3 | 23.1 | [3.0, 50.0] | 21.6 | 0.0 | 136.5 | 47.1 | 52.6 | None | 1.0 | 2 | None | None | None | 3261.22 | 99.3 | 90.4 | 85.6 | 59.6 | 260.0 | 115.0 |
| W-0.5 | 0.0 | 4.2 | [0.0, 12.5] | 95.8 | 97.4 | None | 1.78 | 0.0 | None | 1.96 | 7 | None | None | None | 2688.0 | None | None | None | 0.0 | 0.0 | -145.0 |
| W-0.5+min1 | 47.0 | 28.4 | [8.0, 53.8] | 24.6 | 0.0 | 149.5 | 43.98 | 48.2 | None | 1.06 | 7 | None | None | None | 6911.92 | 99.2 | 88.7 | 83.1 | 70.2 | 257.9 | 112.9 |
| W-0.75 | 3.8 | 2.7 | [0.0, 8.0] | 93.6 | 90.3 | 65.0 | 1.59 | -0.7 | None | 1.36 | 17 | None | None | None | 3757.58 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | -145.0 |
| W-0.75+min1 | 44.7 | 34.5 | [9.5, 58.3] | 20.8 | 0.0 | 149.5 | 43.19 | 43.6 | None | 1.12 | 17 | None | None | None | 8261.88 | 99.2 | 89.0 | 86.4 | 72.9 | 254.31 | 109.31 |
| W-1.0 | 10.2 | 4.5 | [0.0, 13.6] | 85.2 | 82.9 | 80 | 5.02 | -0.8 | None | 1.42 | 20 | None | None | None | 8960.0 | 100.0 | 100.0 | 100.0 | 7.4 | 3.82 | -141.18 |
| W-1.0+min1 | 40.2 | 57.6 | [26.9, 81.1] | 2.3 | 0.0 | 177.5 | 54.04 | 44.4 | None | 1.25 | 20 | None | None | None | 8960.0 | 98.1 | 81.1 | 54.7 | 30.2 | 81.44 | -63.56 |
| Q95-0.25 | 1.1 | 4.2 | [0.0, 10.6] | 94.7 | 90.7 | 58 | 3.17 | 1.1 | None | 1.17 | 5 | None | None | None | 2240.0 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | -145.0 |
| Q95-0.25+min1 | 43.6 | 32.6 | [11.4, 58.7] | 23.9 | 0.0 | 135 | 44.89 | 49.6 | None | 1.07 | 6 | None | None | None | 5808.6 | 99.1 | 88.7 | 88.7 | 74.8 | 256.16 | 111.16 |
| Q95-0.5 | 9.8 | 1.9 | [0.0, 5.7] | 88.3 | 84.9 | 82.5 | 2.7 | -2.7 | None | 1.84 | 18 | None | None | None | 4085.14 | 100.0 | 100.0 | 100.0 | 26.9 | 15.77 | -129.23 |
| Q95-0.5+min1 | 18.6 | 81.4 | [62.1, 95.5] | 0.0 | 0.0 | 121 | 31.4 | 7.1 | None | 1.59 | 20 | None | None | None | 22973.08 | 59.2 | 55.1 | 49.0 | 53.1 | 79.58 | -65.42 |
| Q95-0.75 | 5.3 | 14.4 | [5.7, 22.7] | 80.3 | 84.9 | 159.5 | 35.77 | -4.5 | None | 6.58 | 20 | None | None | None | 22537.82 | 85.7 | 85.7 | 83.3 | 0.0 | 0.0 | -145.0 |
| Q95-0.75+min1 | 6.1 | 90.9 | [79.5, 98.1] | 3.0 | 0.0 | 171.0 | 179.0 | 7.1 | None | 5.57 | 20 | None | None | None | 22537.82 | 62.5 | 12.5 | 0.0 | 6.2 | 11.18 | -133.82 |
| Q95-1.0 | 6.1 | 36.7 | [27.3, 44.7] | 57.2 | 85.7 | 103.0 | 54.18 | 0.0 | None | 8.45 | 20 | None | None | None | 22491.2 | 56.2 | 56.2 | 56.2 | 6.2 | 3.51 | -141.49 |
| Q95-1.0+min1 | 10.2 | 89.4 | [75.0, 98.1] | 0.4 | 0.0 | 192 | 433.32 | 10.7 | None | 6.79 | 20 | None | None | None | 22491.2 | 29.6 | 0.0 | 0.0 | 7.4 | 7.02 | -137.98 |
| Q99-0.25 | 0.0 | 0.0 | [0.0, 0.0] | 100.0 | 97.0 | None | 0.52 | 0.0 | None | 1.18 | 2 | None | None | None | 896.0 | None | None | None | 0.0 | 0.0 | -145.0 |
| Q99-0.25+min1 | 47.0 | 23.1 | [3.0, 50.0] | 29.9 | 0.0 | 149.5 | 41.95 | 42.8 | None | 1.02 | 4 | None | None | None | 4645.32 | 99.2 | 88.7 | 83.1 | 70.2 | 260.0 | 115.0 |
| Q99-0.5 | 15.9 | 6.8 | [0.0, 19.3] | 77.3 | 81.7 | 79.5 | 7.53 | 1.5 | None | 1.32 | 12 | None | None | None | 4171.02 | 100.0 | 100.0 | 100.0 | 61.9 | 71.24 | -73.76 |
| Q99-0.5+min1 | 42.0 | 49.2 | [22.0, 70.8] | 8.7 | 0.0 | 150 | 46.19 | 49.1 | None | 1.16 | 12 | None | None | None | 7985.84 | 99.1 | 87.4 | 59.5 | 82.0 | 245.29 | 100.29 |
| Q99-0.75 | 6.4 | 10.6 | [0.0, 21.6] | 83.0 | 82.6 | 80 | 14.52 | -1.8 | None | 2.92 | 20 | None | None | None | 21297.6 | 100.0 | 100.0 | 100.0 | 5.9 | 1.85 | -143.15 |
| Q99-0.75+min1 | 11.0 | 88.3 | [71.2, 98.9] | 0.8 | 0.0 | 115 | 87.26 | 9.2 | None | 2.69 | 20 | None | None | None | 21840.48 | 96.6 | 86.2 | 72.4 | 6.9 | 4.03 | -140.97 |
| Q99-1.0 | 5.3 | 11.7 | [2.3, 19.7] | 83.0 | 83.5 | 212.0 | 43.02 | -1.9 | None | 5.97 | 20 | None | None | None | 23126.12 | 57.1 | 57.1 | 57.1 | 0.0 | 0.0 | -145.0 |
| Q99-1.0+min1 | 8.0 | 87.9 | [72.0, 98.5] | 4.2 | 0.0 | 287 | 235.84 | 10.1 | None | 5.64 | 20 | None | None | None | 23126.12 | 52.4 | 38.1 | 0.0 | 0.0 | 0.0 | -145.0 |
| VOL-0.25 | 15.2 | 0.0 | [0.0, 0.0] | 84.8 | 85.1 | 153.5 | 7.04 | 1.1 | None | 1.13 | 5 | None | None | None | 992.16 | 100.0 | 100.0 | 100.0 | 7.5 | 6.46 | -138.54 |
| VOL-0.25+min1 | 48.1 | 21.6 | [2.7, 46.6] | 30.3 | 0.0 | 151 | 46.73 | 43.6 | None | 1.09 | 11 | None | None | None | 4718.56 | 97.6 | 93.7 | 85.8 | 70.9 | 281.21 | 136.21 |
| VOL-0.5 | 7.2 | 7.6 | [0.0, 17.4] | 85.2 | 79.7 | 150 | 35.73 | -1.8 | None | 3.52 | 20 | None | None | None | 17315.2 | 100.0 | 100.0 | 100.0 | 26.3 | 22.6 | -122.4 |
| VOL-0.5+min1 | 22.0 | 64.8 | [39.4, 86.4] | 13.3 | 0.0 | 169.5 | 197.65 | 7.6 | None | 3.31 | 20 | None | None | None | 17315.2 | 100.0 | 63.8 | 15.5 | 34.5 | 130.51 | -14.49 |
| VOL-0.75 | 1.9 | 17.0 | [6.4, 29.2] | 81.1 | 84.5 | 93 | 27.02 | -7.1 | None | 5.02 | 20 | None | None | None | 22571.68 | 60.0 | 60.0 | 60.0 | 0.0 | 0.0 | -145.0 |
| VOL-0.75+min1 | 2.7 | 94.3 | [87.9, 99.2] | 3.0 | 0.0 | 107 | 179.12 | -3.0 | None | 4.44 | 20 | None | None | None | 22855.64 | 42.9 | 14.3 | 0.0 | 0.0 | 0.0 | -145.0 |
| VOL-1.0 | 2.7 | 42.4 | [24.6, 57.2] | 54.9 | 86.2 | 86 | 26.39 | -5.5 | None | 5.54 | 20 | None | None | None | 23156.02 | 71.4 | 71.4 | 66.7 | 28.6 | 4.12 | -140.88 |
| VOL-1.0+min1 | 4.9 | 94.7 | [88.6, 99.6] | 0.4 | 0.0 | 280 | 289.2 | -0.8 | None | 6.39 | 20 | None | None | None | 23156.02 | 61.5 | 0.0 | 0.0 | 15.4 | 4.12 | -140.88 |

Most profitable configuration within each breach limit (ranked by trader payout per attempt after the fee; weekly average shown alongside; a configuration qualifies only if the UPPER end of its 95 % breach interval is within the limit; forced-one-contract variants are excluded as research-only):

- breach ≤ 5%: best economics **VOL-0.25** (pass 15.2%, breach 0.0%, 153.5 days, net/attempt $-138.54); highest weekly in eval **VOL-0.25** ($7.04/week, breach 0.0%)
- breach ≤ 10%: best economics **Q95-0.5** (pass 9.8%, breach 1.9%, 82.5 days, net/attempt $-129.23); highest weekly in eval **VOL-0.25** ($7.04/week, breach 0.0%)
- breach ≤ 15%: best economics **Q95-0.5** (pass 9.8%, breach 1.9%, 82.5 days, net/attempt $-129.23); highest weekly in eval **VOL-0.25** ($7.04/week, breach 0.0%)
- breach ≤ 20%: best economics **Q99-0.5** (pass 15.9%, breach 6.8%, 79.5 days, net/attempt $-73.76); highest weekly in eval **Q99-1.0** ($43.02/week, breach 11.7%)

# Summary selections (base costs; forced-one-contract variants excluded; breach judged by the 95 % block-bootstrap upper bound)

- Highest weekly profit with breach upper bound <= 5%: Miami V2 F1 — $51.48/week in evaluation, pass 68.9%, breach 1.5% [0.0, 4.5], expired 29.5%
- Highest weekly profit with breach upper bound <= 10%: Miami V2 F1 — $51.48/week in evaluation, pass 68.9%, breach 1.5% [0.0, 4.5], expired 29.5%
- Highest weekly profit with breach upper bound <= 15%: Rapid EOD F1 — $54.7/week in evaluation, pass 68.6%, breach 4.2% [0.0, 12.5], expired 27.3%
- Highest weekly profit with breach upper bound <= 20%: Rapid EOD F1 — $54.7/week in evaluation, pass 68.6%, breach 4.2% [0.0, 12.5], expired 27.3%
- Highest pass rate: Builder F1 — pass 83.0%, breach 4.2% [0.0, 12.5]
- Highest simulated payouts per attempt: Miami V2 F1 — $1056.63 (pass 68.9%, breach 1.5%)
- Best funded survival (180 d, pass >= 10%): Miami V2 VOL-0.25 — 100.0%
- Optimal fixed size (breach UB <= 20%, by net payout after fee): Miami V2 F1
- Best dynamic method (breach UB <= 20%, pass >= 10%): Miami V2 VOL-0.5
- Best overall plan (best net payout after fee among configs with breach UB <= 20%): Miami V2 ($688.63 per attempt)

## Five best configurations (breach UB <= 20%, ranked by net simulated payout per attempt after fee)

| config | pass | breach [95% CI] | expired | days to pass | wk avg (eval) | wk median | avg contracts | skipped % | surv 90/180 | P(1st payout) | payout/attempt | net after fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Miami V2 F1 | 68.9 | 1.5 [0.0, 4.5] | 29.5 | 205.0 | 51.48 | 53.9 | 1.0 | 0.0 | 96.2/90.1 | 95.1 | 1056.63 | 688.63 |
| Rapid EOD F1 | 68.6 | 4.2 [0.0, 12.5] | 27.3 | 163 | 54.7 | 58.3 | 1.0 | 0.0 | 98.3/96.7 | 71.3 | 488.85 | 343.85 |
| Miami V2 VOL-0.5 | 28.4 | 3.0 [0.0, 9.1] | 68.6 | 39 | 9.35 | -13.8 | 2.12 | 78.4 | 85.3/85.3 | 64.0 | 316.69 | -51.31 |
| Miami V2 Q99-0.5 | 32.2 | 3.8 [0.0, 8.0] | 64.0 | 70 | 16.97 | -8.0 | 1.63 | 71.3 | 83.5/83.5 | 69.4 | 299.08 | -68.92 |
| Rapid EOD Q99-0.5 | 15.9 | 0.0 [0.0, 0.0] | 84.1 | 79.5 | 5.02 | 1.4 | 1.32 | 82.8 | 100.0/100.0 | 61.9 | 71.24 | -73.76 |

## The same five under stress

| config | scenario | pass | breach [95% CI] | expired | wk avg | payout/attempt | net after fee |
|---|---|---|---|---|---|---|---|
| Miami V2 F1 | costS | 63.3 | 2.7 [0.0, 7.6] | 34.1 | 45.29 | 804.6 | 436.6 |
| Miami V2 F1 | costX | 56.4 | 11.0 [4.5, 18.9] | 32.6 | 36.93 | 457.73 | 89.73 |
| Miami V2 F1 | no_best_trade | 68.2 | 1.5 [0.0, 4.5] | 30.3 | 50.39 | 978.86 | 610.86 |
| Rapid EOD F1 | costS | 53.8 | 22.7 [4.2, 48.1] | 23.5 | 37.14 | 189.65 | 44.65 |
| Rapid EOD F1 | costX | 35.6 | 44.7 [25.8, 63.3] | 19.7 | 22.1 | 83.51 | -61.49 |
| Rapid EOD F1 | no_best_trade | 68.6 | 4.2 [0.0, 12.5] | 27.3 | 52.13 | 488.85 | 343.85 |
| Miami V2 VOL-0.5 | costS | 22.3 | 2.7 [0.0, 6.8] | 75.0 | 1.5 | 213.19 | -154.81 |
| Miami V2 VOL-0.5 | costX | 17.4 | 2.3 [0.0, 5.3] | 80.3 | -2.7 | 128.52 | -239.48 |
| Miami V2 VOL-0.5 | no_best_trade | 28.4 | 3.0 [0.0, 9.1] | 68.6 | 9.35 | 316.69 | -51.31 |
| Miami V2 Q99-0.5 | costS | 26.5 | 3.4 [0.0, 9.1] | 70.1 | 9.45 | 156.79 | -211.21 |
| Miami V2 Q99-0.5 | costX | 25.0 | 4.2 [0.0, 11.7] | 70.8 | 8.12 | 92.36 | -275.64 |
| Miami V2 Q99-0.5 | no_best_trade | 32.2 | 3.8 [0.0, 8.0] | 64.0 | 16.97 | 299.08 | -68.92 |
| Rapid EOD Q99-0.5 | costS | 8.7 | 0.0 [0.0, 0.0] | 91.3 | 1.67 | 5.21 | -139.79 |
| Rapid EOD Q99-0.5 | costX | 7.6 | 0.0 [0.0, 0.0] | 92.4 | 1.03 | 0.0 | -145.0 |
| Rapid EOD Q99-0.5 | no_best_trade | 15.9 | 0.0 [0.0, 0.0] | 84.1 | 5.02 | 71.24 | -73.76 |

Risk requirement check: at least one configuration keeps the breach upper bound <= 20% with pass >= 25% and a positive net payout.

## Named configurations

| role | config | pass | breach [95% CI] | expired | days to pass | days start -> 1st payout | wk avg (eval) | month avg (eval) | payouts per funded month (trader) | payout per attempt | fee | net per attempt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| conservative (breach UB <= 5%, pass >= 25%) | Miami V2 F1 | 68.9 | 1.5 [0.0, 4.5] | 29.5 | 205.0 | 235 | 51.48 | 223.68 | 268.23 | 1056.63 | 368.0 | 688.63 |
| balanced (breach UB <= 15%, pass >= 40%) | Miami V2 F1 | 68.9 | 1.5 [0.0, 4.5] | 29.5 | 205.0 | 235 | 51.48 | 223.68 | 268.23 | 1056.63 | 368.0 | 688.63 |
| highest-profit (breach UB <= 20%) | Miami V2 F1 | 68.9 | 1.5 [0.0, 4.5] | 29.5 | 205.0 | 235 | 51.48 | 223.68 | 268.23 | 1056.63 | 368.0 | 688.63 |
| highest-profit (no breach limit, reference only) | Miami V2 F1 | 68.9 | 1.5 [0.0, 4.5] | 29.5 | 205.0 | 235 | 51.48 | 223.68 | 268.23 | 1056.63 | 368.0 | 688.63 |
| recommended fixed size for paper testing (breach UB <= 15%) | Miami V2 F1 | 68.9 | 1.5 [0.0, 4.5] | 29.5 | 205.0 | 235 | 51.48 | 223.68 | 268.23 | 1056.63 | 368.0 | 688.63 |
