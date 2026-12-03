# ON-1 overnight drift (pre-registered) and $2,000/week feasibility (2026-12-03)

**Scope.** Historical simulation only. QuantConnect project 40263902, bundle `c95fba4a` (built with Python 3.12, self-test
unchanged). MNQ 1-minute bars, 2019-05-07 → 2025-08-31.

**Pre-registration:** `research/prereg/ON-1-OVERNIGHT-DRIFT.md`, committed and pushed in `41c4238` **before** the run.

## 1. ON-1 results (1 MNQ, LONG only, time exit, all nights Sunday–Thursday)

**Payload verification.** Each backtest's payload was verified in the page:
- SHA-256 and byte length;
- bundle `c95fba4a…` and self-test `b37fb922…`;
- 0 orders, execution DISABLED, sources VERIFIED.

**Runs:**
- **First attempt** (6 jobs in one backtest, `2a8e5391…`): logged `TOO_LARGE` (11,507 characters over the log limit),
  with no results. It is recorded as failed and was split into two runs.
- **Cost B:** `a4eb6747…`.
- **Stress S** ($1.50/side + 2 ticks): `b1805a6d…`.

**Saved summaries:**
- `results/on1/dev_B.json`: the full summary, checksum-verified after transfer;
- `results/on1/dev_S.json`: an extract.

| Variant | Window (New York) | Nights | Weekly avg B | Full t | PF | Max DD | Train / val weekly (t) | Weekly avg S | 52 × wk / DD |
|---|---|---|---|---|---|---|---|---|---|
| ON:A | 18:00 → 08:25 | 1,628 | $22.75 | 1.06 | 1.07 | $5,385 | 24.01 (1.04) / 21.02 (0.52) | $10.32 | 0.22 |
| **ON:B (selected)** | 18:00 → 04:00 | 1,628 | **$34.65** | **2.11** | 1.14 | **$3,964** | **34.00 (1.75)** / 35.55 (1.25) | $22.22 | **0.45** |
| ON:C | A, after a down RTH day | 569 | $17.61 | 1.38 | 1.16 | $2,163 | 15.05 (0.95) / 21.13 (1.00) | $13.27 | 0.42 |

**Selection.** The pre-registered rule takes the highest train weekly average at cost B, so ON:B was selected.

**Yearly net for ON:B (B):**

| Year | Net |
|---|---|
| 2019 | +$1,474 |
| 2020 | +$5,436 |
| 2021 | +$1,016 |
| 2022 | **−$1,431** |
| 2023 | **−$998** |
| 2024 | +$3,698 |
| 2025 | +$2,242 |

**Gross and fees (ON:B):** gross $13,846, commission $2,409, net $11,436. Costs take 17% of gross at B, and 47% of the
edge at S.

**Verdict: FAILED** (`results/on1/verdict.json`)

| Criterion | ON:B | Pass |
|---|---|---|
| c1 train and validation > 0 | +$34.00 / +$35.55 | ✅ |
| c2 full t ≥ 3.0 | 2.11 | ❌ |
| c3 stress S > 0 | +$22.22 | ✅ |
| c4 52 × weekly / max DD ≥ 1.0 | 0.45 | ❌ |
| c5 holdout > 0 | **not run**: the variant already failed, so the holdout year is preserved unseen | — |
| c6 portfolio vs NB-1 | not run (failed earlier) | — |

**What it shows:**
- **The drift is real but small.** It is positive in both halves and survives stress costs, consistent with the
  published finding.
- **It is too small for one MNQ.** About $7 per night against a $3,964 drawdown, and it loses whole years
  (2022–2023). It does not raise profit per unit of drawdown, which is the binding constraint.
- **No re-tuning.** Other times, stops or filters for this hypothesis are not tested.

**Ledger:** +3 trials, about 148 in total.

## 2. Is $2,000/week feasible with the verified edges? (`results/feasibility_2000.json`)

**Method.** Linear scaling of the verified trade streams (common window from 2019-05-28). Scaling multiplies profit and
risk alike; it adds no edge.

| Configuration (1 contract each) | Weekly avg | Weekly SD | 95% interval low | Max DD | Contracts for $2,000/week | Contracts at the interval low | Scaled max DD | Scaled worst week | Losing weeks |
|---|---|---|---|---|---|---|---|---|---|
| NB-1 | $55.01 | $281 | $28.49 | $1,675 | **36** | 70 | **$60,900** | −$25,500 | 40.4% |
| ORB-T | $66.39 | $424 | $19.09 | $2,946 | **30** | 105 | **$88,700** | −$33,800 | 41.9% |
| NB-1 + ORB-T | $121.40 | $611 | $59.02 | $4,099 | **16.5 each** | 34 | **$67,500** | −$29,400 | 42.8% |

**Conclusion.** With the edges verified so far, $2,000/week means:
- roughly **$60,000–$90,000 of historical drawdown** and single weeks of **−$25,000 to −$34,000**;
- about **4 in 10 losing weeks**;
- a strategy whose 95% lower bound would need **34–105 contracts**.

That cannot be done on one prop account (25K–50K plans allow trailing drawdowns of about $1,000–$2,500). Spreading it
over many accounts multiplies the same correlated risk. **The target is not reachable by scaling the current
candidates without unacceptable risk.**

Reaching it responsibly needs edges with several times more profit per unit of drawdown (NB-1 has 1.71 ×52/DD), not
more contracts.

## 3. Research status after this batch

**Verified and frozen:**
- NB-1: $55/week;
- ORB-T: $65/week.

**Rejected this batch:**
- NB-1 + ORB-T as a funded portfolio;
- ORB-T loss-skip overlays;
- ON-1 overnight drift.

**Next directions** (each needs its own pre-registration):
1. **Prospective paper record of NB-1 ×1.** The in-sample edge needs out-of-time evidence before anything else. This
   needs live data, not historical simulation; it is the owner's decision.
2. **Volatility-scaled sizing of the existing edges** (same trades, risk-based contract count). It targets
   profit-per-drawdown directly and is testable locally on the recovered dumps.
3. **Unused holdout year** 2025-09 → 2026-08 for NB-1 and ORB-T, as a single confirmatory run. It is not clean for NB-1
   (inspected earlier).
