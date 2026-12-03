# ORB-T recovery, NB-1 + ORB-T shared account, ORB-T drawdown overlays (2026-12-03)

**Scope.** Historical simulation only: 1 MNQ per strategy, cost B ($0.74/side + 1 tick), QuantConnect window 2019-05-07 →
2025-08-31 (330 weeks).

**Frozen controls, unchanged.** NB-1 (`X:NOISE@B`) and ORB-T (`X:ORBB30:10:T@B`).

**Pre-registrations** (committed before the ORB-T export was read):
- `research/prereg/NB1-ORBT-SHARED-ACCOUNT.md`;
- `research/prereg/ORB-T-DRAWDOWN.md` (with its addendum).

## 1. ORB-T export recovered and verified

**Source.** QuantConnect project 40263902, backtests DP-OT0 `1c706b38…`, DP-OT1 `c2d656e3…` and DP-OT2 `bcaada31…`. The
logs were read through the owner's signed-in session, read-only.

**In-page checks, per part:**
- every chunk line present;
- payload SHA-256 and byte length equal the END line;
- bundle and self-test fingerprints equal the committed `qc/cloud_amd/at_build.py`;
- 0 orders, execution DISABLED, sources VERIFIED.

**After transfer.** The length, row count and checksum of each part are identical. 761 trades in all.
File: `recovery/2026-12-03/results/dumps/OT.json`, with its provenance in `OT.provenance.json`.

**Rounding correction.** Every dumped net is on the $0.50 grid, so the +$0.02 rounding correction applies (as for
NB-1).

**Reproduction gate: PASSED, exactly.**

| | Reported (R4-1) | Reproduced from the export |
|---|---|---|
| Trades | — | 761 |
| Weekly average (330 weeks) | $65.42 | **$65.42** (net $21,589.22) |
| Profit factor | 1.36 | **1.357** |
| Max drawdown | $2,946 | **$2,945.56** |
| Train / validation weekly | $44.52 / $94.14 | **$44.52 (t 1.82) / $94.14 (t 2.15)** |

**ORB-T yearly net:**

| Year | Net |
|---|---|
| 2019 | −$293 |
| 2020 | +$2,345 |
| 2021 | +$2,934 |
| 2022 | +$3,518 |
| 2023 | +$2,840 |
| 2024 | +$4,476 |
| 2025 | +$5,769 |

**Other ORB-T statistics:**
- weekly median $26.79; 95% interval of the weekly mean $22–$117;
- best trade $3,434, which is 16% of net;
- worst trade −$495.

**Caveat.** The train half is not significant on its own (t 1.82).

## 2. NB-1 + ORB-T shared account (common period from 2019-05-28)

**Method.** Same-day trades are merged with adverse excursions **summed**, which is conservative. The account
simulator is `acctsim.py`, recovered and unchanged:
- **reference:** no activity rules (`v1`);
- **rules-strict:** official inactivity rules (`v2`).

### Profitability and risk

| | NB-1 ×1 | ORB-T ×1 | **NB-1 + ORB-T** | NB-1 ×2 (scaling control) |
|---|---|---|---|---|
| Weekly average | $55.01 | $66.39 | **$121.40** | $110.02 |
| Weekly median | $0 | $27.04 | **$46.58** | $0 |
| 95% interval, weekly mean | $28–87 | $19–113 | **$59–191** | $57–173 |
| Profit factor | 1.40 | 1.36 | 1.41 | 1.40 |
| Sharpe (weekly, annualised) | 1.41 | 1.13 | 1.43 | 1.41 |
| **Max drawdown** | $1,675 | $2,946 | **$4,099** | $3,349 |
| Weekly × 52 / max DD | **1.71** | 1.17 | 1.54 | 1.71 |
| Train / validation weekly (t) | 37.6 (2.48) / 78.6 (2.61) | 45.9 (1.85) / 94.1 (2.15) | 83.5 (2.68) / 172.7 (2.57) | 75.2 / 157.1 |
| **No-trade weeks** | 10.1% | 4.3% | **0.9%** | 10.1% |

**Daily P&L correlation NB-1 / ORB-T: 0.51.** 50.7% of ORB-T's trading days are also NB-1 trading days. Both are
intraday momentum strategies on the same contract, so they make and lose money on the same days, and the
diversification is weak.

### Account simulation (Miami V2 and Rapid EOD, 264 weekly start dates)

| | Rule set | Eval pass | Eval breach | Funded survival 90 / 180 days | P(first payout) | Funded breach | Trader payout per pass | **Net per attempt** |
|---|---|---|---|---|---|---|---|---|
| NB-1 ×1 | Miami V2, reference | 62.8% | 5.1% | 93.0% / 88.4% | 93.0% | 11.6% | $1,424 | **+$526** |
| NB-1 ×1 | Miami V2, **rules-strict** | **5.8%** | 3.3% | 0% / 0% | 81.2% | 0% | $576 | **−$334** |
| ORB-T ×1 | Miami V2, rules-strict | 19.3% | 21.9% | 22.6% / 7.5% | 45.3% | 66.0% | $380 | −$294 |
| **NB-1 + ORB-T** | Miami V2, reference | 70.1% | 29.6% | 29.7% / 1.0% | 78.6% | 99.0% | $1,533 | +$707 |
| **NB-1 + ORB-T** | Miami V2, **rules-strict** | **52.9%** | **27.4%** | 29.0% / **1.4%** | 73.1% | **98.6%** | $1,664 | **+$513** |
| NB-1 ×2 | Miami V2, rules-strict | 18.2% | 20.4% | 0% / 0% | 28.0% | 48.0% | $164 | −$338 |
| NB-1 + ORB-T | Rapid EOD, rules-strict | 35.8% | 36.1% | 14.3% / 4.1% | 39.8% | 89.8% | $831 | +$152 |
| NB-1 ×1 | Rapid EOD, rules-strict | 1.8% | 0% | — | 0% | — | $0 | −$145 |

### Does ORB-T solve NB-1's inactivity problem?

**Partly, and at the cost of account survival.** Here is what it does:
- **Activity:** ORB-T adds genuine, profitable trades in almost every week. No-trade weeks fall from 10.1% to 0.9%.
- **Evaluations:** under the official activity rules, the Miami V2 pass rate rises from 5.8% to 52.9%, and net per
  attempt goes from −$334 to +$513.

**But** the drawdown it adds ($4,099 combined, against $1,675 for NB-1) is too large for the funded stage:
- funded breach is 98.6%;
- 180-day funded survival is 1.4%;
- the payout comes almost entirely in the first weeks after passing, before the account is lost.

### Pre-registered verdict: **NOT ACCEPTED**

| Criterion | Result |
|---|---|
| c1 more profit (≥ NB-1 + $20/week) | ✅ $121.40 vs $55.01 |
| c2 profit per drawdown not worse than NB-1 | ❌ 1.54 vs 1.71 |
| c3 beats NB-1 ×2 (lower DD, higher weekly) | ❌ DD $4,099 vs $3,349, although weekly is $121.40 vs $110.02 |
| c4 both halves positive, t ≥ 2 | ✅ t 2.68 / 2.57 |
| c5 Miami rules-strict breach ≤ NB-1 + 5 pp | ❌ 27.4% vs 3.3% |

The combination is recorded, not promoted. ORB-T remains a frozen control.

## 3. ORB-T drawdown overlays (pre-registered walk-forward)

**Split:**
- development: weeks 2019-05-06 → 2023-02-20 (440 trades);
- holdout: 2023-02-20 → 2025-09-01 (321 trades).

**Information boundary.** Each overlay sees only trades from earlier sessions.

| Overlay | Development weekly / DD | Holdout weekly / DD | Trades skipped |
|---|---|---|---|
| Baseline (frozen ORB-T) | $41.08 / $2,946 | $101.94 / $2,507 | 0 |
| O1 day stop after a loss | identical (cannot act: ≤ 1 trade per day, as pre-declared) | identical | 0 |
| O2 2 or 3 consecutive losses | identical (cannot act) | identical | 0 |
| O3 weekly cap $300 | $30.33 / $2,697 | $93.81 / **$2,766** (worse) | 50 |
| **O3 weekly cap $500 (selected on development)** | $38.91 / $2,909 | $103.57 / **$2,507** (0% reduction) | 10 |
| O3 weekly cap $800 | $38.82 / $2,946 | $101.94 / $2,507 | 1 |
| O4 equity filter, last 10 signals | $32.92 / $2,175 | $79.85 / $2,555 | 277 |
| O4 equity filter, last 20 signals | $22.10 / $1,807 | $73.21 / $2,675 | 249 |

**Verdict: FAILED.**
- The development-selected overlay (O3 $500) reduced holdout drawdown by **0%**. The pre-registered requirement was
  ≥ 20%, with ≥ 90% of net kept.
- No overlay lowered holdout drawdown at all.
- The equity filters lowered development drawdown only by giving up 20–45% of profit, and did not hold out of sample.
- ORB-T's drawdown is not a sequence of losing days that a simple skip rule can avoid.

## 4. Implications

1. **Best verified profit is about $121/week**, from NB-1 + ORB-T at 1 MNQ each, with a $4,099 drawdown. Neither
   evaluation path survives the funded stage under the simulated rules.
2. **Drawdown is the binding constraint**, not activity. Raising the edge, meaning profit per unit of drawdown, is the
   only path that scales. More contracts, more correlated intraday momentum strategies and loss-skipping overlays
   have each been tested and do not improve it.
3. **Next research** must add a return stream that is **uncorrelated with intraday Nasdaq momentum** (different holding
   period or mechanism), tested under the same pre-registration discipline.
