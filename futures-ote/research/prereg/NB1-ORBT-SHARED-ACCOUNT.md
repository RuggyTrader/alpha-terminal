# Pre-registration: NB-1 + ORB-T shared account (2026-12-03, Claude Code)

**Timing.** Written and committed before the ORB-T trade export (QuantConnect DP-OT0..2, project 40263902) has been
read by anyone. As of this commit those logs are in QuantConnect only. The recovery package says the export "has not
been analysed".

**Frozen controls.** NB-1 (`X:NOISE@B`, source SHA-256 `fbba7f98…`) and ORB-T (`X:ORBB30:10:T@B`, `amd/ext2.py`
`run_orb_x`) are used exactly as exported. Neither is changed.

## Method: the original cross-market method (`recovery/2026-12-03/simulator/xmarket.py`), unchanged

- **Inputs:** `results/dumps/NB.json` (1,193 trades) and the ORB-T dump: 3 parts, `days-since-previous-exit, net $,
  adverse excursion $`, 1 MNQ each, cost B.
- **Rounding correction (+$0.02 per trade):** applied to ORB-T only if every dumped net lies on the $0.50 grid. That is
  the condition under which the dump's $0.10 rounding removed exactly $0.02, as verified for NB-1. Otherwise the
  correction is not applied, and the report says so.
- **Reproduction gate (must pass before any combined result is reported):**
  - the ORB-T export alone must reproduce the reported R4-1 figures within rounding: PF 1.36, max DD $2,946, train
    $44.52/week, validation $94.14/week;
  - total net ÷ the R4-1 week count must give $65.42/week.
  - If it does not reproduce, stop and report the difference.
- **Shared account:**
  - same-day trades are merged into one daily pseudo-trade (net summed, adverse excursions **summed**: conservative);
  - common period from the later first trade;
  - statistics with `xmarket.stats`;
  - account simulation with `acctsim` on Miami V2 and Rapid EOD, under both the reference rules (`INACT = "v1"`) and
    the rules-strict activity model (`INACT = "v2"`).
- **Comparisons on the same window:** NB-1 ×1, NB-1 ×2, ORB-T ×1 and NB-1 + ORB-T.

## Acceptance: NB-1 + ORB-T becomes a PORTFOLIO CANDIDATE only if ALL hold

1. **More profit:** the combined weekly average ≥ NB-1 ×1's weekly average + $20.
2. **No worse profit per unit of drawdown:** combined `ret_dd` (52 × weekly mean ÷ max DD) ≥ NB-1 ×1's `ret_dd` on the
   same window.
3. **Beats simple scaling:** the combined max DD is below NB-1 ×2's max DD, with a higher weekly average than NB-1 ×2.
4. **Both halves:** combined train (< 2023) and validation (≥ 2023) weekly averages are both > 0 with t ≥ 2.0.
5. **Account risk:** the rules-strict Miami V2 evaluation breach rate is ≤ NB-1 ×1's breach rate + 5 percentage points.

**Always reported:**
- daily P&L correlation;
- same-day overlap;
- no-trade weeks (alone and combined);
- the largest single-trade share of net;
- yearly net;
- Rapid EOD results.

A pass is a candidate for prospective paper testing, not evidence of live profitability. A fail is recorded. Neither
strategy is re-tuned.

## Addendum to `ORB-T-DRAWDOWN.md` (same commit, before any ORB-T trade is seen)

**Day-level timing.** The recovered dumps carry exit days, not times. `research/dumps.py` maps each ORB-T trade to entry
10:00 New York and exit 16:00 New York on its exit day. ORB-T takes at most one trade per session (`run_orb_x` stops
after its first entry), and every position is flat by the session close.

**Information boundary.** An overlay therefore sees only trades from earlier sessions.

**O1 and O2 cannot act.** Both are same-day rules, and ORB-T has at most one trade per day, so they make no decision.
They are still run and reported as defined, not replaced. O3 and O4 are unaffected. Selection and acceptance are
unchanged.
