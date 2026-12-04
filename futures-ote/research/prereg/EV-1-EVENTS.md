# Pre-registration: EV-1 event-conditioned price discovery around Tier 1 releases (2026-12-04)

**Owner direction.** "ALPHA TERMINAL — New Information Sources and Profitability Research" (2026-12-04), part 3:
event-conditioned research after PRED-2; CPI, employment, FOMC and other releases; continuation, reversal and delayed
price discovery; no revised figures unavailable at decision time; check MyFundedFutures news restrictions.

**Timing.** Code (`amd/ev.py`, `amd/model.py` route `EV:`), tests (`tests/test_ev.py`) and this document are committed
**before any EV-1 run**. EV-1 is designed while PRED-2's data probe waits in the QuantConnect queue; no PRED-2 result
had been seen when this was written. It is independent of PRED-2 (different data, question and code).

## 1. Literature and prior

- **Andersen, Bollerslev, Diebold & Vega (2007), "Real-time price discovery in global stock, bond and foreign
  exchange markets"**, J. International Economics 73(2) (Fed IFDP 871; the ScienceDirect page refused automated
  access, the Fed working paper was read).
  - Data: five-minute futures returns (S&P 500, Treasury, FX, European) 1998–2002; surprises are actual minus the MMS
    survey median, standardised.
  - Findings used here: news causes conditional mean jumps, and "any systematic effect is almost exclusively
    restricted to the five-minute interval following the news release". The equity response depends on the state of
    the economy: good real news lowers stocks in expansions and raises them in contractions.
- **Prior, stated in advance.** Prices adjust within minutes. After five minutes, neither continuation nor reversal is
  expected to be large or stable enough to pay costs. **A failure is the expected outcome.**

## 2. Data availability (checked 2026-12-04)

| Information | Free, authorised source? | Used |
|---|---|---|
| Release timestamps | Yes: BLS release archives (embargo time), Federal Reserve press releases. Already in `mffu/t1_calendar.py`, read from each release | **Yes** |
| Actual first-release values | BLS archived releases; ALFRED / FRED vintages (`output_type=4`, initial release). The FRED API needs a key tied to a personal account; credentials are not requested or created | No (not needed for the price-based design; noted as a possible later study) |
| Consensus (survey median) forecasts | **None found.** The Philadelphia Fed SPF is quarterly; monthly NFP / CPI consensus comes from licensed vendors (MMS, Bloomberg, Refinitiv) | No |

**Consequence.** A true surprise (actual minus consensus) cannot be built from authorised free data, and is **not**
approximated with revised figures. Instead, the surprise is proxied by the market's own first reaction R0, which is
observable at decision time. Nothing published after the decision time is used.

## 3. MyFundedFutures news rule

From `mffu/t1_calendar.py` (MFFU S7 / S13, read 2026-11-27):
- T1 = FOMC statement and minutes, the Employment Report and CPI.
- No positions or orders from 2 minutes before to 2 minutes after the release on Rapid / Pro sim-funded and Rapid EOD
  sim-funded accounts; evaluations and Builder plans are permitted.

EV-1 enters at **release + 5 minutes**, outside the window, so it is compatible with every plan. Trading the first five
minutes (the ABDV jump) is not tested: it is forbidden on funded plans and needs the actual surprise.

## 4. Events, rule and horizons (fixed now)

- **Events.** Primary-source releases in `t1_calendar.events("official")`, development period 2019-05-07 → 2025-08-31.
  - 256 events: 76 CPI, 76 Employment Report, 53 FOMC statements (including the 2020 unscheduled ones) and 51 FOMC
    minutes.
  - The spent 2025-09 → 2026-08 holdout and the ON-1 holdout are **not used**.
- **Data.** QuantConnect MNQ minute bars, extended hours (08:30 releases fall before the 09:30 open), front contract
  per roll segment, as for NB-1 / ORB-T.
- **Reaction.** R0 = close at release + 5 min − close at the release, using the bars starting at release − 1 min and
  release + 4 min.
  - Events with R0 = 0 are skipped and counted.
  - Events with a missing bar (e.g. the Sunday 2020-03-15 17:00 statement, before the Globex reopen) are skipped and
    counted.
- **Trade.** One MNQ, market entry at the open of the bar starting release + 5 min.
  - CONT trades in the direction of R0; REV trades against it.
  - Exits:
    - **H30**: the open 30 minutes after entry;
    - **H120**: the open 120 minutes after entry, capped at the 15:59 close;
    - **EOD**: the 15:59 close.
  - For 08:30 events, H120 and EOD span the 09:30 open, which tests delayed price discovery into the cash session.
- **Costs** (applied locally to the exported gross):
  - B: $0.74 per side plus 1 tick per side, $2.48 per round turn;
  - S (stress): $0.74 per side plus 2 ticks per side, $3.48.
- **Control.** RTH days of the same segments with no T1 event get pseudo-events at 08:30 and 14:00 under the same
  rule. Only summary moments are exported (n, Σg, Σg²).
- **Export.** One row per event: type, days since the previous event, sign(R0), and the CONT gross for H30 / H120 / EOD
  ($, 1 MNQ, no costs). These are our own hypothetical trade results. No bar price, return size or volume is exported
  (QuantConnect terms 2.6).

## 5. Acceptance

Split: **train** = events before 2023-01-01, **validation** = events from 2023-01-01. The validation period was
inspected during NB-1 work, but never for this hypothesis.

### I. Information (per horizon; 3 tests; two-sided Bonferroni z\* = 2.39)

Horizon h is **event-informative** when both hold:
1. the mean CONT gross over all events has |t| > 2.39;
2. it differs from the same-clock-time control in the same direction, with Welch |t| > 1.96.

Per-event-type means and t (C, E, F, M) are reported as **information only**. A type is never selected.

### E. Trading (per horizon; +3 trials)

Direction **D(h)** = CONT if the train mean CONT gross > 0, else REV. It is fixed on train and never changed. All must
hold:

| Code | Criterion |
|---|---|
| E1 | Validation net per trade at B > 0, with t ≥ 2.0 |
| E2 | Train net at B > 0 |
| E3 | Full development PF ≥ 1.1 and ≥ 100 trades |
| E4 | Validation net at S > 0 |

**Reporting** (CLAUDE.md §5):
- average weekly net over all 330 calendar weeks, median, worst, % positive and the block-bootstrap 95% interval;
- closed-trade max drawdown and its duration.

Intratrade drawdown is **not available**: MAE is not exported, and this is stated. If a day holds two events and a
trade is still open, the later event is skipped in the economics, so there is never more than 1 MNQ.

- **If all pass:** a development signal only. It needs prospective validation on releases after 2026-09-01 (its own
  pre-registration). Weekly profit is bounded by about one event per week and is reported as such, never extrapolated.
- **If not:** reported as failure. No re-tuning of horizons, the 5-minute reaction window, the entry delay, event
  types or a magnitude threshold.

**Multiple testing.** +3 tradable trials (H30, H120, EOD with direction fixed on train), so ≈ 176 including PRED-2.

## 6. Limits

- R0 is a price-based proxy, not the economic surprise. ABDV's state dependence (expansion vs contraction) cannot be
  used without the actual surprise.
- About 256 events: a type-level analysis has 50–76 events per type, so it is information only.
- Market fills at the bar open plus slippage ignore the wider spreads and thinner books in the minutes after releases.
  The 1-tick B case may be optimistic; S is the guard.
