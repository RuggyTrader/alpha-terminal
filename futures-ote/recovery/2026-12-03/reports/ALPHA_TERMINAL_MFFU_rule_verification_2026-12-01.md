# ALPHA TERMINAL — MFFU $25k rule verification (2026-12-01, 23:30 UTC)

SIMULATED research only. No purchase, no account, no live connection. Rules re-checked independently today against
MyFundedFutures' own help center (help.myfundedfutures.com) before the AMD v2 batch is evaluated.

## 1. Closing time — VERIFIED
- Official article "Permitted times to trade" (help.myfundedfutures.com/en/articles/9558251): open positions are closed
  automatically at 4:10 PM ET on regular (non-holiday) trading days; holiday hours are announced separately.
- Trading window 6:00 PM ET (Globex open) to 4:10 PM ET; no overnight holding.
- **Implementation:** AMD v2 flattens any position on the bar ending 16:10 New York and places no orders from 16:10 to
  18:00 (reason code FLAT). Holiday early closes are NOT modelled (open item).
- **Consequence for earlier results:** AMD v1 (C01–C11, DM1–DM3, R1/R2, DA1) and OTE runs never flattened at 16:10, so
  they could hold trades overnight. Those results are preserved unchanged but are not MFFU-compliant and should not be
  compared one-to-one with v2.

## 2. Drawdown — VERIFIED (one open question)
| Plan (25k evaluation) | Target | Max loss | Type | Lock | Daily loss | Consistency | Min days | Max contracts |
|---|---|---|---|---|---|---|---|---|
| Builder 25k (article 17036130) | $1,500 | $1,000 | EOD trailing | start + $100 | $600 soft pause (not a breach) | none | 1 | 2 minis / 20 micros |
| Rapid 25k (article 14116402) | $1,500 | $1,000 "(EOD)" | listed EOD; same article describes it as trailing | $25,100 | none | 50% (evaluation only) | 2 | 3 minis / 30 micros |

- Open question X4: whether an intraday open-equity dip below an EOD-trailing floor breaches. MFFU does not say so in
  the Builder article; a third-party review states it is enforced continuously including open positions. The simulator
  therefore reports Builder two ways: `builder_strict` (any trade's worst open equity below the floor = breach) and
  `builder_eod` (closed balance at day end only). Treat `builder_strict` as the planning number.
- Rapid evaluation drawdown basis is ambiguous (EOD label vs trailing description). The simulator uses intraday
  trailing (stricter). Its 50% consistency rule implicitly forces >= 2 trading days.
- A legacy Builder 25k with no daily loss limit also exists; the simulator uses the current $600 soft-pause version.

## 3. Contract limit — VERIFIED, not binding
- Builder 25k: 2 minis / 20 micros. Rapid 25k: 3 minis / 30 micros.
- Every AMD v2 test uses exactly 1 MNQ contract (asserted in tests). Position size is NOT increased to compensate for
  weak expectancy; any later sizing study comes only after positive, validated per-contract expectancy.

## 4. Simulator (amd/v2.py `eval_sim`)
- A fresh evaluation is started every Monday of the test span; trades are replayed in order for up to 60 calendar days.
- Outcome per start: pass, breach, or open (neither within 60 days). Reported: pass %, breach %, open %, median days to pass.
- Limitations: trading day = exit date rolled at 18:00 NY; commissions are included in net; inactivity (7 days) and
  holiday closes are not modelled; Rapid's minimum-days rule is covered only through consistency.

Sources: help.myfundedfutures.com articles 9558251 (permitted times), 17036130 (Builder 25k), 14116402 (Rapid 25k),
16727601 / 18337038 (Rapid EOD variants, for reference).
