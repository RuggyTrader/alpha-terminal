# ALPHA TERMINAL — activity rules, MFFU Signature 20K, natural activity from genuine signals (2026-12-03)

This is historical simulation only. NB-1 is frozen, including its 30-minute decision interval.
- **Activity trades are NOT approved.** The activity-trade results in the simulator audit are kept as a separate **hypothetical** experiment (results/sim_audit.json "v2+keepalive", results/signature20k.json "HYPOTHETICAL").
- All decision tables below use the **rules-strict** model (v2): any rule-breaking gap closes the account.
- Account simulator: `acctsim.py`, plus a browser port (`acctsim.js`) that reproduces the Python results exactly on NB-1. Miami V2 v1: pass 68.9 / breach 1.5 / +$688.63 in both.

## 1. Clarification requests (drafts, not sent)

`DRAFT_emails_activity_rule_clarification_2026-12-03.txt` asks Tradeify and MFFU about:
- whether a minimal trade placed only to satisfy the activity rule is allowed;
- whether the rule covers evaluations;
- the warning or grace process;
- the Hyperprop automation path (Signature);
- whether Signature's static drawdown limit stays fixed after payouts.

## 2. MFFU Signature 20K: verified rules

Source: help.myfundedfutures.com 18543937, read 2026-12-03.

| rule | Signature 20K |
|---|---|
| price | $280 one-time, no activation fee |
| evaluation target | $2,000 |
| max loss | **$1,000 static** ("set when the account starts and never moves"); behaviour after payouts **not stated** |
| daily loss limit / consistency / min days | none / none / none |
| contracts | 20 micros, no minis |
| sim funded | starts at $0; **daily profit cap $10,000** (profit above it is forfeited); split 80/20 |
| payouts | anytime once flat; any amount of net profit above $0; minimum $250; no buffer, waiting period or qualifying days; frequency, per-payout cap and number of payouts **not stated** |
| live transition | after 5 approved payouts **or** $5,000 requested; live starts at 40% of total requested, capped at $2,000, with an end-of-day trailing loss limit |
| news | allowed |
| inactivity | **7 calendar days** (evaluation and sim funded) |
| account limit | **one active Signature account at a time** |
| platform | **Hyperprop only**; automation, bot and copy-trading rules **not stated** |

**Compatibility with NB-1** (1 MNQ; same 264 starts; payouts modelled as "withdraw everything once ≥ $250"; sim stage ends at 5 payouts or $5,000):

| plan | model | pass | breach | inactive | survival 180d | P(payout) | trader $ per attempt | net after fee | $ per funded month |
|---|---|---|---|---|---|---|---|---|---|
| Signature 20K | reference, no activity rule | 68.9% | 1.5% | — | 73.6% | 95.1% | $811 | +$531 | $325 |
| Signature 20K | **rules-strict** | **1.9%** | 1.5% | 96.6% | 0% | — | $4 | **−$276** | — |
| Signature 20K | hypothetical activity trades | 68.6% | 1.5% | — | 73.5% | 95.0% | $801 | +$521 | $323 |
| Miami V2 | reference, no activity rule | 68.9% | 1.5% | — | 90.1% | 95.1% | $1,057 | +$689 | $268 |
| Miami V2 | rules-strict | 6.1% | 1.5% | 92.4% | 0% | — | $35 | −$333 | — |

**Verdict on Signature 20K:**
1. Evaluation behaviour is identical to Miami: same $2,000 target, same static $1,000, no consistency rule. It is cheaper ($280 vs $368).
2. In the funded stage it pays out faster ($325 vs $268 per funded month) and ends in a live transition (86 of 182 passes). But funded survival is lower (73.6% vs 90.1%), because withdrawing everything at $250 keeps the balance close to the static floor more often. Net per attempt is +$531 vs Miami's +$689.
3. **Hard limits:** one Signature account at a time (Miami allows up to 5 funded); Hyperprop-only with unstated automation rules; and the same 7-day activity problem as every other plan.
4. **Signature is a reasonable second choice, not better than Miami V2, for NB-1.** It cannot be the account to scale on.

## 3. Weeks without trading: each strategy (full sample 2019-05 → 2025-08)

| strategy (1 MNQ, cost B) | weekly avg | PF | Sharpe | max DD | Mon–Fri weeks with no trade | gaps > 7 calendar days | longest gap |
|---|---|---|---|---|---|---|---|
| **NB-1** | $55.01 | 1.32 | 1.41 | $1,784 | **10.1%** | **44** | 24 days |
| NB-1, news-adjusted | $50.77 | | | | 10.1% | 44 | 24 days |
| Chuk intraday momentum | $44.53 | 1.31 | 1.45 | $2,004 | 10.1% | 44 | 24 days (same quiet days; daily correlation with NB-1 0.81) |
| ORB (ORBB30:10) | $55.16 | 1.14 | 0.78 | **$6,399** | **0%** | 0 | 5 days |

The other strategies' figures (ORB-W, NOISE:V, the cross-market NB-1 roots) are added when their trade exports finish.

**Do genuine signals satisfy the activity rules?**
- Same-family momentum (Chuk) goes quiet on the same days as NB-1, so it does not help.
- ORB trades every week but is too risky on a $1,000 allowance.
- **NB-1 + ORB in one shared account** (daily correlation 0.58; same-day losses counted as hitting together):

| | weekly avg | PF | Sharpe | max DD | no-trade weeks | Miami pass / breach | Signature pass / breach | net per attempt (Miami / Signature) |
|---|---|---|---|---|---|---|---|---|
| NB-1 + ORB, rules-strict | $110.17 | 1.22 | 1.17 | $5,788 | **0%** | 52.3% / **46.2%** | 52.3% / 46.2% | −$6 / +$114 |

So combining with ORB solves the activity problem but almost halves survival. **It is not acceptable.**
A genuine weekly signal must have **low adverse excursion** (well under about $300 per trade) **and a non-negative edge**. Candidates queued or running:
1. NB-1 on smaller-notional index micros (M2K, MYM), and whether their quiet weeks differ from MNQ's;
2. MGC/MCL NB-1, which have different quiet days;
3. a low-risk session-specific rule from the day-level study (DS-runs).

## 4. Still running (not interrupted)

- Cross-market NB-1 dumps for MES, M2K, MYM, MGC and MCL: parts 2–3 are still running.
- Day-level predictability for the six roots (DS-runs).
- Compact cross-market day exports (DX-runs).
- Remaining ORB-W and NOISE:V exports.
