# Pre-registration: FC-2B forecast-based ORB-T target (2026-12-04)

**Owner direction.** FC-2 directive (2026-12-04), item 4: "use FC-1's range / MFE forecasts through a distinct
pre-registered hypothesis. Do not reopen general NB-1 / ORB-T optimisation."

**Timing.** Committed with its code (`amd/fc2b.py`), tests (`tests/test_fc2bc.py`) and evaluator
(`research/fc2bc_eval.py`) **before any FC-2B run**.

## Hypothesis (one variant, no grid)

ORB-T's target is 10× the opening range, which almost never fills, so ORB-T in practice exits at 15:59 or at its stop.
FC-1 showed that the size of the move after 10:00 is partly forecastable (MFE: LIN R² 0.064, passes; MAE: LIN R² 0.012,
passes the information gate but is below the "useful" threshold).

**H-B:** taking profit at the **forecast excursion** in the trade's direction improves ORB-T's profit per unit of
drawdown, because ORB-T otherwise gives back favourable moves before 15:59.

## Rule (`X:FC2B:OTF@B`)

Everything is frozen ORB-T (`X:ORBB30:10:T`: 30-minute opening-range breakout, stop at the far side, no trade when the
break is in yesterday's RTH direction, one trade a day), except the target:

- s0 = sign(09:59 close − 09:30 open); e = the 10:00 open; ATR20 = mean RTH range of the previous 20 sessions.
- Forecasts: FC-1's LIN model (Ridge α = 1 on FC-1's 16 standardised features), labels MFE and MAE exactly as in FC-1,
  refit at each contract-segment start on earlier segments' days only, ≥ 250 training days.
- Break in the s0 direction: target = e + side × max(MFE forecast, 0) × ATR20.
  Break against s0: target = e + side × max(MAE forecast, 0) × ATR20 (the adverse excursion against s0 is the
  favourable excursion of a trade against s0).
- If that target is not at least one tick beyond the entry price, or s0 = 0, or no forecast exists yet, the frozen
  10× target is kept.
- Target fills need a one-tick trade-through (the engine's existing rule); the stop is checked first inside a bar.

**Parity control** `X:FC2B:OT` reproduces frozen ORB-T trade for trade (unit test against `run_orb_x`). It is not run
in the cloud: the frozen ORB-T export (761 trades, $65.42/week, DD $2,946, train / validation $44.52 / $94.14) is the
reference, and the OTF job also records the paired day-level difference against a shadow frozen ORB-T.

## Data

QuantConnect project 40263902, `mode=amd`, `period=dev` (2019-05-07 → 2025-08-31), cost B; stress S only if the gate
passes. **The spent holdout is not used.** MNQ only (no `xa`).

## Acceptance (all must hold; +1 tradable trial)

| Code | Criterion |
|---|---|
| B1 | Weekly net ≥ frozen ORB-T's in the train half (≥ $44.52) **and** the validation half (≥ $94.14) |
| B2 | Max closed-trade drawdown < $2,946 |
| B3 | Paired day-level difference (OTF − frozen ORB-T, forecast days) has t ≥ 2.0 |
| B4 | Stress S weekly > 0, separate run, only if B1–B3 pass |

- **Pass:** a development variant only. ORB-T failed its holdout (−$43.38/week), so any pass needs prospective data
  after 2026-09-01 under its own pre-registration before any claim.
- **Fail:** reported; the target rule is not re-tuned (no multiples, no other labels, no other models).

**NB-1 is not varied.** NB-1 has no fixed stop or target by design (its exits are the band / VWAP trail), and its exit
variants X1–X6 were already tested and rejected; a forecast target on NB-1 would reopen that rejected family.
