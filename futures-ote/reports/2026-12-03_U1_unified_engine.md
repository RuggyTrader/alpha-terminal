# U-1 unified NB-1 + ORB-T engine and VF-1 volatility forecast (2026-12-03)

**Scope.** Historical simulation only. Pre-registered in `research/prereg/U-1-UNIFIED-ENGINE.md` and pushed
(`618829b`) before any run. QuantConnect project 40263902, bundle `9df88085…`, MNQ minute bars 2019-05-07 →
2025-08-31 (330 weeks), split 2023-01-01. Every payload was verified in the page (SHA-256, bytes, bundle, self-test,
`orders_placed 0`, execution DISABLED, sources VERIFIED) and again after transfer (length and checksum):
`results/u1/runs_{1,2,3}_B.json`, `runs_4_S.json`, `runs_5_S.json`; verdict `results/u1/verdict.json`.

## Architecture tested

One simulator, one position, at most 1 MNQ. Both modules are evaluated bar by bar on the same chronological minute
bars; no completed trades are merged. Opposing positions and duplicate exposure are impossible by construction.

**Parity gate: PASSED exactly.** Inside the unified engine, module NB reproduces frozen NB-1 (1,193 trades,
$54.51/week, PF 1.32, max DD $1,783.66) and module OT reproduces frozen ORB-T (761 trades, $65.42/week, PF 1.36,
max DD $2,945.56), to the cent.

## Results (cost B, 1 MNQ maximum)

Profit / DD = 52 × weekly mean ÷ max closed-trade drawdown. Pass % / breach % are the in-cloud evaluation simulator
(`ev`, 321 starts; Builder EOD / Builder strict / Rapid), reported, not gated.

| System | Trades/wk | Weekly avg | Weekly median | t | PF | Max DD | Profit/DD | Train / val weekly | Pass % (B-EOD / B-strict / Rapid) | Breach % | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NB-1 alone | 3.62 | $54.51 | $0.00 | 3.54 | 1.32 | $1,784 | **1.59** | 37.00 / 78.57 | 8.7 / 8.4 / 8.4 | 1.6 / 10.3 / 22.4 | reference |
| ORB-T alone | 2.31 | $65.42 | $26.79 | 2.81 | 1.36 | $2,946 | 1.16 | 44.52 / 94.14 | 22.4 / 20.9 / 14.6 | 21.2 / 27.4 / 40.2 | reference |
| Independent combo (2 contracts possible; earlier test) | — | $121.40 | — | — | — | $4,099 | 1.54 (acctsim basis) | — | — | — | rejected earlier |
| A latest signal wins | 4.93 | $76.81 | $48.37 | 3.45 | 1.27 | $3,072 | 1.30 | 52.91 / 109.65 | 19.9 / 19.6 / 14.0 | 23.7 / 28.0 / 44.5 | FAILED (c2) |
| B first signal controls | 4.73 | $81.01 | $46.58 | 3.64 | 1.28 | $2,780 | 1.52 | 58.59 / 111.81 | 21.2 / 20.6 / 14.3 | 18.1 / 24.3 / 43.0 | FAILED (c2) |
| C agreement | 2.67 | $48.65 | $0.00 | 2.95 | 1.36 | $2,252 | 1.12 | 26.52 / 79.07 | 8.1 / 5.9 / 5.3 | 6.2 / 11.8 / 18.7 | FAILED (c2, c3) |
| D ORB entries, NB exits | 2.31 | $46.38 | $17.78 | 2.62 | 1.28 | $2,378 | 1.01 | 40.41 / 54.59 | 19.0 / 19.0 / 13.7 | 22.4 / 23.7 / 39.3 | FAILED (c2, c3) |
| **E NB-1 + range stop** | 3.62 | $55.98 | $0.00 | 3.64 | 1.33 | $1,786 | **1.63** | 37.95 / 80.75 | 8.7 / 8.4 / 8.4 | 1.6 / 10.6 / 21.5 | passes c1–c4 (see caveats) |
| G NB-1 priority | 4.95 | $75.40 | $46.58 | 3.43 | 1.27 | $2,672 | 1.47 | 56.70 / 101.09 | 19.6 / 19.0 / 12.8 | 22.1 / 27.4 / 42.7 | FAILED (c2) |
| **F volatility regime (validation only)** | 3.12 in val | $100.81 (val) | $29.04 (val) | 2.44 (val) | 1.55 | $2,153 (val) | **2.43 (val)** vs NB-1 2.29, ORB-T 1.95 | — / 100.81 | not comparable (no train trades) | — | see F stress below |

**Stress cost S** ($1.50/side + 2 ticks):
- E: $46.87/week (t 3.05, DD $1,892);
- NB-1: $45.40 (t 2.95, DD $1,890);
- F: see the addendum.

## What the integration hypotheses show

1. **Sharing one contract adds profit, not risk-adjusted profit.**
   - B, A and G earn $75–81/week at 1 MNQ maximum, 40–50% more than NB-1 alone. Both halves are positive and t > 3.4.
   - Drawdown rises faster ($2,670–3,070), so profit per drawdown (1.30–1.52) stays below NB-1 alone (1.59).
   - This is the same 0.51 daily correlation seen in the shared-account test: the two modules lose on the same days.
2. **Confirmation (C) and mixed exits (D) remove good trades:** lower profit, lower t, lower profit per drawdown.
3. **E passes the pre-registered criteria, but the effect is negligible.**
   - The opening-range stop fired on 27 of 1,193 trades in six years.
   - +$1.47/week; profit per drawdown 1.63 vs 1.59; same drawdown.
   - Statistically indistinguishable from NB-1 alone. It is effectively NB-1 with a rarely used catastrophic stop, not a
     new edge.
4. **F (volatility forecast picks the module) is the only structurally different result.**
   - The map frozen from train: NB-1 on low-forecast days, ORB-T on mid and high days.
   - In validation, $100.81/week at 1.31 trades/week, PF 1.55, DD $2,153: better profit per drawdown than either module
     alone over the same years.
   - **Caveats:**
     - It is validation-only (139 weeks), and the validation years were inspected during earlier development.
     - The low-tercile choice was marginal on train ($9.59 vs $7.54 per trade). In validation, ORB-T was better in all
       three terciles.
     - The high-volatility tercile holds only 26 ORB-T trades but contributes $6,351.
     - One trade (2025-04-09, +$3,434) is 24% of F's validation net.

## VF-1: HAR volatility forecast (information test)

Out of sample, log RTH realised variance; the HAR model is refit at each contract segment on earlier days only:

| Half | Days | MSE HAR | MSE naive (yesterday) | MSE 22-day mean | R² vs 22-day mean | Corr (forecast, realised) |
|---|---|---|---|---|---|---|
| Train | 638 | **0.298** | 0.361 | 0.505 | 0.41 | 0.79 |
| Validation | 661 | **0.232** | 0.287 | 0.438 | 0.47 | 0.75 |

**Information gate: PASSED.** Daily MNQ volatility is strongly forecastable, as the literature says. The module that
profits by volatility tercile (standalone, per trade):

| Tercile | Train NB-1 | Train ORB-T | Val NB-1 | Val ORB-T |
|---|---|---|---|---|
| Low | $9.59 (140) | $7.54 (91) | $17.99 (311) | $21.91 (213) |
| Mid | $12.99 (166) | $37.79 (95) | $13.47 (144) | $21.54 (96) |
| High | $13.67 (191) | $36.39 (105) | $76.97 (44) | $244.27 (26) |

ORB-T earns most of its edge on mid- and high-volatility days in both halves; NB-1 is more uniform. Validation days
were mostly low-forecast days (311 of 499 NB-1 trades), matching calmer 2023–2025 markets.

## Multiple testing

The trial count is ≈ 161 (7 policies added). Bonferroni p (two-sided, × 161) on full-period weekly t:
- E: 0.044;
- B: 0.044;
- NB-1: 0.064.

F's validation t 2.44 alone would not survive.

## Verdict and next step

See the addendum for F's stress result and the frozen finalist choice. In every case:
- **No unified configuration is a proven improvement.** The candidates are holdout candidates only.
- **The holdout (2025-09 → 2026-08) stays sealed.** Unsealing needs its own pre-registration. It was used in earlier
  ALPHA research, so it is not perfectly clean.
- **$2,000/week remains unsupported.** The best systems make $55–101/week at 1 MNQ.

**MyFundedFutures rules** relevant to one automated bot: `reports/2026-12-03_MFF_policy_review.md`. Six points need
written clarification from MFF support before any evaluation use.

## Addendum: stress runs and the frozen verdict (`results/u1/verdict.json`)

| Policy | c1 halves | c2 profit/DD | c3 t | c4 stress S | Result |
|---|---|---|---|---|---|
| E NB-1 + range stop | pass | 1.63 > 1.59 | 3.64 | $46.87/week (NB-1 alone $45.40) | **PASS** |
| F volatility regime | val $100.81 | val 2.43 > 2.29 / 1.95 | val 2.44 | val $92.96/week, t 2.25, DD $2,244 | **PASS** |

Under the pre-registered rule (highest profit per drawdown), **F is the single U-1 finalist: a holdout candidate
only, not a result.** E also passed, but its gain over NB-1 is negligible (27 stop exits in six years).

**Caveat on the selection.** The rule compares F's validation-only ratio (2.43) with E's full-period ratio (1.63).
These bases differ, and NB-1's own validation ratio (2.29) is higher than its full-period one (1.59). F's margin over
NB-1 on the same validation years is 2.43 vs 2.29, i.e. small. This is recorded, not re-decided after the fact.

**Next step (needs its own pre-registration before any run):** unseal the holdout (2025-09 → 2026-08) once for F, E,
NB-1 and ORB-T at costs B and S, with the frozen F cut-offs and map: low-forecast days NB-1, mid and high ORB-T,
cut-offs −9.4901 and −8.7987 in log variance. Holdout acceptance must be fixed before unsealing.
