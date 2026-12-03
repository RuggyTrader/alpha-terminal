# Pre-registration: ON-1 overnight drift on MNQ (2026-12-03)

**Timing.** Written and committed **before any ON-1 backtest**. The code (`amd/ext2.py` `run_overnight`, tests
`tests/test_on1.py`) is committed in the same commit, and no ON-1 result exists anywhere.

## Why this test (new evidence, not a repeat)

**Already tested and rejected; not repeated:**
- intraday momentum on Nasdaq: NB-1, ORB-T, Chuk, Gao/Baltussen end-of-day momentum (IMOM);
- the overnight-gap fade (COOC).

**Binding constraint.** The constraint is drawdown, and NB-1 + ORB-T are correlated (daily 0.51). A useful addition
must come from a **different mechanism and holding period**.

**Source.** Boyarchenko, Larsen & Whelan (2023), *The Overnight Drift*, Review of Financial Studies. Most of the US
equity index futures' return is earned overnight, concentrated before and around the European open. The paper links it
to dealer inventory: it is larger after the previous day's RTH session fell. That is a long-only, non-RTH holding
mechanism, unlike anything in the ledger.

## Rules (`run_overnight`, 1 MNQ, LONG only, no stop, time exit)

| Id | Entry | Exit | Filter |
|---|---|---|---|
| **ON:A** | market, open of the first bar at or after 18:00 New York (Globex reopen), Sunday–Thursday | market, open of the first bar at or after **08:25** the next calendar day (before the 08:30 data releases) | none |
| **ON:B** | same | first bar at or after **04:00** | none |
| **ON:C** | same | 08:25 | only if that day's RTH session (09:30 open → 15:59 close) fell |

**Night skips.** A night is skipped when its exit is not on the next calendar day (weekend or holiday), or falls
outside the contract segment.

**No stop.** The paper holds unconditionally. Adverse excursion is recorded on every trade and used, summed, in the
account simulation.

## Data, costs and periods

**Data:**
- QuantConnect US Futures MNQ 1-minute bars, individual contracts, volume-based roll (the same pipeline as NB-1).
- Project 40263902, bundle built with Python 3.12 (`qc/build_bundle.py --profile=amd`).

**Costs:**
- **B:** $0.74/side + 1 tick on market entry and exit.
- **S (stress):** $1.50/side + 2 ticks. Overnight spreads are wider, so S matters.

**Development window:** 2019-05-07 → 2025-08-31 (`period=dev`).
- train: weeks before 2023-01-01;
- validation: weeks from 2023-01-01.

**Holdout window:** 2025-09-01 → 2026-09-01 (`period=hold`).
- Run **once**, for the selected variant only, after the development results are committed.
- These months were inspected in earlier ALPHA research (OTE), but never for any overnight rule.

## Selection (frozen)

Among A, B and C at cost B with ≥ 100 train trades, select the **one variant with the highest train weekly average**.
Validation is not used for the selection. All three are reported at B and S.

## Acceptance (all, for the selected variant)

1. Train weekly average > 0, and validation weekly average > 0.
2. Full development weekly t ≥ **3.0**. Stricter than NB-1's 2.47, because the ledger now holds about 145 trials.
3. Stress costs (S): full development weekly average > 0.
4. Profit per drawdown: 52 × weekly average ÷ max closed drawdown ≥ **1.0**.
5. Holdout, cost B: weekly average > 0.
6. **Portfolio**, from the local trade dump with the original `xmarket.py` method:
   - daily P&L correlation with NB-1 ≤ **0.30**;
   - NB-1 + ON on a shared account has `ret_dd` ≥ NB-1 ×1's on the same window.

**Outcomes:**
- **Pass:** PORTFOLIO CANDIDATE, which needs prospective paper testing. Rules-strict account results are reported.
- **Fail:** the variant is recorded as rejected. No re-tuning: no other times, stops or filters for this hypothesis.

## Ledger

+3 trials (A, B, C). The stress and holdout runs of the same items are not new trials.

## Known limits, stated in advance

- **Bar-level fills at the 18:00 reopen** may understate the reopen spread. The stress costs partly cover this.
- **Prop-firm rules.**
  - MFFU permits positions from the 18:00 open to 16:10 (S17), so an 18:00 → 08:25 hold fits its trading day.
  - Whether Tradeify Miami V2 permits holding through 18:00 → 08:25 is **UNRESOLVED**. Account results for Miami are
    therefore labelled conditional.
- **Unconditional long holds** carry index crash risk (for example 2020-03 and 2022). The drawdown criteria exist for
  that reason.
