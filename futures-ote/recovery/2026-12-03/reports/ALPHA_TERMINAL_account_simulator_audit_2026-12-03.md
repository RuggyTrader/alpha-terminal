# ALPHA TERMINAL — account simulator audit (2026-12-03)

Scope: `acctsim.py` (the two-stage evaluation → funded simulator behind the contract-sizing study).
Re-run: NB-1, 1 MNQ, cost B, the same 264 weekly starts (`audit_run.py` → results/sim_audit.json). This is historical simulation only.

## 1. Findings

| # | item audited | what the model did | verified rule (source) | verdict |
|---|---|---|---|---|
| 1 | **Activity / inactivity rules** | Only MFFU **Builder funded**: closed after more than 7 calendar days between trading days | **Tradeify:** ≥ 1 trade per Mon–Fri week, **evaluation and funded**; the account is deleted after an email warning; a trade as short as 5 s counts. **MFFU (one-time-payment model from 2026-08-25):** no trade for 7 consecutive calendar days → the account *could be closed*, **including evaluations and sim-funded** (help.myfundedfutures.com 16596524; older article 11972075 says funded only) | **ERROR: under-modelled.** NB-1 has 33 trade-less Mon–Fri weeks and 58 gaps of more than 7 days. |
| 2 | Builder inactivity as modelled | > 7 calendar days between trades → closed | "7 Calendar Days" on the Builder 25K guide; "at least one trade every 7 calendar days" | the rule is right; it should also cover evaluations and Rapid EOD |
| 3 | Miami V2 payout requirement | pay the full balance once it is ≥ $400 above start; 80% trader / 10% live fund; $12k cap; static floor −$1,000 that never moves | V2: 80/10/10 split; 20 micros at 25K; minimum gross payout $400 at 25K; payouts "anytime above minimum"; $12k cap; $1,000 static drawdown | **consistent** |
| 4 | Funded-survival denominator | an account counts at horizon h only if it died before h or was observed ≥ h days | — | **correct**: incomplete follow-up is *excluded*, not counted as survival |
| 5 | Payout-probability denominator | all passes, including passes with < 180 days of funded data left | — | biased **down**, not up. Re-computed on passes with complete follow-up: **identical** values (e.g. Miami 95.1% → 95.1%), because the latest start is 365 days before the data end. |
| 6 | Horizons | evaluation 365 days, funded 180 days | Tradeify: one-time purchase, active until pass, fail or expiry. MFFU: no time limit in evaluation. | **Our assumption, not a rule.** The 29.5% "open/expired" Miami evaluations would continue in reality, so the true pass rate is ≥ 68.9% if the edge persists. |
| 7 | Fees | Miami $368 (list), Builder $105, Rapid EOD $145, one-time | Tradeify: all accounts one-time purchases. Miami V2 25K: $368 list (a 30% code is common). MFFU: one-time model since 2026-08-25. Builder/Rapid prices are from third-party listings. | acceptable; MFFU prices still to confirm at checkout (no purchase made) |
| 8 | Splits | Miami 80% trader (+10% live fund, reported separately); Builder 80%; Rapid EOD 90% | as verified earlier | consistent |
| 9 | Account counts | not modelled | Tradeify: max 5 sim-funded per individual and per household; evaluations unlimited; Miami V2 evaluations up to 10. MFFU: max 10 evaluations; 5 sim-funded (25K/50K only); **Rapid EOD 25K max 3, Builder 25K max 2** (help.myfundedfutures.com 16498635). Tradeify bot policy: **exclusive use, not across firms**. | constraint for multi-account plans (section 3) |

## 2. Effect on the sizing results (1 MNQ, base costs)

| plan | inactivity model | pass | breach | expired | funded survival 180d | P(first payout) | net per attempt after fee |
|---|---|---|---|---|---|---|---|
| Miami V2 | v1 (as reported) | 68.9% | 1.5% | 29.5% | 90.1% | 95.1% | +$688.63 |
| Miami V2 | **v2 official rules, no activity trades** | **6.1%** | 1.5% | 0% (rest closed for inactivity) | 0% | — | **−$333** |
| Miami V2 | **v2 + weekly activity trade** (33 trades, −$3 each) | **68.6%** | **1.5%** | 29.9% | **90.1%** | **95.0%** | **+$680.41** |
| Builder | v1 | 83.0% | 4.2% | 12.9% | 0% (inactivity) | 9.6% | −$83.62 |
| Builder | v2 + activity trade (58) | 82.2% | 4.2% | 13.6% | **82.9%** | **50.7%** | **+$91.66** |
| Rapid EOD | v1 | 68.6% | 4.2% | 27.3% | 96.7% | 71.3% | +$343.85 |
| Rapid EOD | v2, no activity trades | 1.9% | 0% | — | — | — | −$145 |
| Rapid EOD | v2 + activity trade (58) | 68.6% | 4.2% | 27.3% | 96.7% | 70.2% | +$333.56 |

**Conclusions:**
1. **The reported sizing conclusions stand only if the bot places an activity trade in any week (Tradeify) or 7-day window (MFFU) in which NB-1 has no signal.** Without it, frozen NB-1 would lose almost every account to the activity rules.
   - This is a required **operational module**, not a strategy change: a minimal 1-MNQ round trip (Tradeify allows a 5-second trade; budgeted at −$3 and $10 adverse excursion).
   - It is a change to the bot's behaviour and needs the user's approval before any paper or live use.
2. With the activity module, Miami V2 @ 1 MNQ remains the best plan: +$680 per attempt; 1.5% breach [0–4.5%]; 95% first-payout probability.
3. Builder turns from negative to slightly positive (+$92 per attempt) once inactivity no longer kills it.
4. Survival statistics never counted incomplete follow-up as survival. The payout-probability denominator was conservative but in fact unaffected.

## 3. What this means for multi-account plans

- One bot can run on **Tradeify only** (exclusivity) on up to **5** sim-funded accounts.
- **Or** MFFU only: up to **5** sim-funded at 25K/50K, with plan caps of Rapid EOD 25K ≤ 3 and Builder 25K ≤ 2.
- It cannot run on both firms at once with the same bot under Tradeify's policy.
- Copying identical trades across accounts does **not** diversify: all 5 accounts breach on the same days. Expected profit scales by 5; the probability of losing every account at once is about the single-account breach probability.

Sources: help.tradeify.co 12268167 (Essential Trading Rules), 10468318 (Guidelines for traders), 18370624 (Miami plan FAQ), intercom.help/tradeify-test 11808007 (account limits); help.myfundedfutures.com 16596524 (inactivity, one-time model), 11972075, 15862870 (Builder 25K), 16498635 (account limits).
