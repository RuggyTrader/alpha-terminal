# Pre-registration: U-1 unified NB-1 + ORB-T engine, with VF-1 volatility forecast (2026-12-03)

**Timing.** Written and committed before any U-1 or VF-1 run on market data. Code: `amd/unified.py`, dispatch in
`amd/ext2.py` (`X:U:<policy>`), tests `tests/test_unified.py` (synthetic bars only). Historical simulation only.

## Question

The independent NB-1 + ORB-T combination (two contracts possible) was rejected for drawdown
(`reports/2026-12-03_ORBT_recovery_shared_account_drawdown.md`). Does ONE engine, with ONE position of at most 1 MNQ
and one risk layer, that integrates both signal modules, raise profit per unit of drawdown above the best single
frozen strategy?

## Architecture (all policies)

- One simulator (`amd/ext.py` `_Sim`, unchanged), one open position, at most 1 MNQ. Opposing positions and duplicate
  exposure are impossible by construction. Flat by the 15:59 bar close.
- Every fill comes from the chronological minute-bar loop. No completed trades are merged.
- Modules are re-implemented in `amd/unified.py`; the frozen `run_noise` / `run_orb_x` are not edited.
- **Parity gate (first):** policies `NB` and `OT` must reproduce frozen NB-1 ($54.51/week, 1,193 trades) and ORB-T
  ($65.42/week, 761 trades) at cost B in the cloud run, to the cent on weekly mean and trade count. If either fails,
  nothing else is reported.

## Policies (7 tradable trials; total on this dataset ≈ 161)

| Id | Rule |
|---|---|
| A | Latest signal wins: the other module's signal takes over a same-side position or reverses an opposite one |
| B | First signal controls the position until its exit; the other module is ignored meanwhile |
| C | Agreement: an entry needs the other module's state on the same side (NB: last checkpoint band state; ORB: direction of the day's first range break) |
| D | ORB-T entries only; NB's trail / reversal rule exits once NB's band state has agreed once; ORB stop kept, 10× target removed |
| E | NB-1 entries and exits plus a structural stop at the far side of the 30-minute opening range |
| F | Regime selection by VF-1 (below): the module allowed to trade a day comes from the day's HAR forecast tercile; cut-offs and module map frozen from train days only; F trades only from 2023-01-01 |
| G | NB-1 priority: NB signals take over or reverse ORB positions; ORB-T enters only when flat |

No parameters are tuned. All NB-1 / ORB-T inputs are the frozen ones.

## VF-1 volatility forecast (information test, inside F)

- Target: log of the day's RTH realised variance (sum of squared 1-minute log returns, 09:31–15:59).
- Model: HAR in logs (Corsi 2009): `1, lv[t-1], log mean(5), log mean(22)`; OLS refit at each contract segment on
  earlier days only (≥ 250 samples).
- Reported separately for train and validation: out-of-sample MSE vs naive (yesterday) and vs the 22-day mean, and
  the correlation of forecast with realised. **Information gate:** validation MSE below both benchmarks.
- Per-tercile standalone NB-1 / ORB-T net per trade, train (the estimation sample) and validation.

## Data and costs

- QuantConnect project 40263902, MNQ, window 2019-05-07 → 2025-08-31 (dev period), split 2023-01-01.
- Cost B ($0.74/side + 1 tick on market and stop fills); stress S for every policy that passes at B.
- The holdout (2025-09 →) stays sealed. It was used in earlier ALPHA research, so it is not fully clean either.

## Acceptance (each policy separately; B unless stated)

1. Weekly mean > 0 in both train and validation (F: validation only).
2. Full-period `ret_dd` = 52 × weekly mean ÷ max closed-trade drawdown **> the higher of NB-1 and ORB-T** in the same
   run (F: validation `ret_dd` > both modules' validation `ret_dd`). Beating NB-1 alone also beats the independent
   combination (which was below NB-1).
3. Full-period weekly t ≥ 3.0 (F: validation t ≥ 2.0).
4. Weekly mean > 0 at stress cost S.
5. Reported, not a gate: in-cloud evaluation pass / breach (`ev`), trades per week, no-trade weeks, Bonferroni p
   over ≈ 161 trials.

**Selection.** Among passing policies, the highest `ret_dd` becomes the single U-1 finalist. A finalist is a holdout
candidate only, not a result; its holdout run needs its own pre-registered unsealing. If none passes, U-1 fails and
the failure is reported. Account simulation (`acctsim`) with dumps is run only for a finalist.

## Not changed

Frozen NB-1 and ORB-T code and parameters; `ENABLE_TRADING`; production systems.
