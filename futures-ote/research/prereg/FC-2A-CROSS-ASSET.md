# Pre-registration: FC-2A cross-asset information study (2026-12-04)

**Owner direction.** "ALPHA TERMINAL — FC-2 Cross-Asset Intelligence" (2026-12-04): cross-asset research first, then
the calibrated no-trade study; complete both FC-2 directions without asking again.

**Timing.** The FC-2A code, tests and evaluator were committed in `d6f5521`; this document follows the data probe and is
committed **before any FC-2A model run**. The only earlier FC-2A run is the data-availability probe `X:FC2:COV` (counts of sessions with data,
no prices, no labels, no models); its result is recorded in section 2.

## 1. Question and prior

Does information from other markets, available at 10:00 New York, forecast MNQ's rest-of-day outcomes **better than
the same model using MNQ's own information** (FC-1's 16 features)? And is any directional gain worth trading after
costs?

**Published evidence (stated before the run).**
- Market intraday momentum exists across more than 60 futures markets: the day's earlier return predicts the last
  30 minutes (Gao, Han, Li & Zhou 2018, JFE; Baltussen, Da, Lammers & Martens 2021, JFE, linked to gamma hedging).
  That is an own-market effect at a late-day horizon. FC-1 found MNQ's 10:00 persistence at chance (AUC ≤ 0.53).
- Cross-market lead-lag between Treasury, equity-index and FX futures is real but lives at **sub-second to second**
  horizons (Dobrev & Schaumburg, high-frequency cross-market trading, Federal Reserve). It is arbitraged long before
  a 1-minute bar closes. Large stocks leading small stocks (Lo & MacKinlay 1990) is a weekly effect in cash stocks.
- VIX and VIX futures move together with equity returns in the same minute (leverage effect); VIX levels forecast
  volatility, not direction.

**Prior, stated in advance.** Cross-asset features are expected to add a little to **magnitude** labels (range,
movement; mainly through VIX and the breadth of the opening move) and **nothing reliable to direction** at a
rest-of-day horizon. A negative directional result is the expected outcome and will be reported as such.

**Not R1.** R1 (rejected) filtered NB-1 entries by MNQ's strength relative to MES / M2K / MYM at NB-1's own decision
times. FC-2A does not filter or modify NB-1 or ORB-T. It asks whether a cross-asset information set forecasts MNQ
outcomes out of sample, against an MNQ-only model on the same days, and only then tests a separate directional rule.

## 2. Data (QuantConnect free tier, `mode=amd`, `period=dev`)

- MNQ 1-minute trade bars, 2019-05-07 → 2025-08-31, cost B. **The spent 2025-09 → 2026-08 holdout is not used.**
- Auxiliary roots, parameter `xa`, each as individual contracts (raw prices, no back-adjustment) or the cash index:

| Root | Market | QuantConnect symbol |
|---|---|---|
| ES | E-mini S&P 500 | `Futures.Indices.SP_500_E_MINI` |
| RTY | E-mini Russell 2000 | `Futures.Indices.RUSSELL_2000_E_MINI` |
| YM | E-mini Dow | `Futures.Indices.DOW_30_E_MINI` |
| ZN | 10-year Treasury note | `Futures.Financials.Y_10_TREASURY_NOTE` |
| VX | VIX futures (CFE) | `Futures.Indices.VIX` |
| 6E | Euro FX (dollar proxy) | `Futures.Currencies.EUR` |
| GC | Gold | `Futures.Metals.GOLD` |
| CL | WTI crude oil | `Futures.Energies.CRUDE_OIL_WTI` |
| VIX | Cboe VIX cash index | `add_index("VIX")` |

The US dollar index (DX) trades on ICE, which QuantConnect's futures data does not cover; 6E stands in for it.

**Data-availability probe** (`X:FC2:COV@B`, QC backtest `8d2262bc…`, bundle `b1656e7d…` = commit `d6f5521`,
`results/fc2/runs_COV_B.json`; counts of sessions only):
- MNQ RTH sessions in the window: 1,575.
- ES, RTY, YM, ZN, VX, 6E, GC, CL: a valid 10:00 record on **1,575 / 1,575** sessions, all normalised features on 1,566.
- VIX cash index: 1,566 sessions, 1,557 normalised.
- DX: QuantConnect resolves it to ICE ("OpenInterest data mapping mode is not available for ICE futures") but
  delivers **no data** (0 sessions). DX is dropped; 6E stays as the dollar proxy.
- Runtime with all roots: 1,015 seconds.

**Integrity rules (amd/xa.py).**
- Every value is a genuine (non fill-forward) bar, keyed by the New York time of the bar's **end**.
- At the 10:00 decision only these are used: the 09:30 open (first bar ending 09:31–09:35), the opening-range
  high / low (bars ending 09:31–10:00), the 10:00 close (latest bar ending 09:55–10:00), and earlier sessions'
  16:00 closes (bars ending 15:55–16:00). A price older than 5 minutes is never used; the feature is missing instead.
- Roll: a root's contract for a session is the one with the largest volume on the previous stored session that also
  trades today. The overnight return uses the **same contract's** previous 16:00 close.
- Returns are divided by the mean absolute value of the same quantity over the previous 20 sessions (≥ 10 needed).
- Missing features stay missing: LIN puts them at the training mean (0 after scaling); GBM handles them natively; a
  feature never seen in training is dropped from that fit.
- Session timing differs across markets (ZN, GC, CL, 6E trade nearly 23 hours; VX and the VIX index have their own
  hours). Only prices at the times above are used, so no root contributes information after 10:00.

## 3. Unit of decision, walk-forward, models

Identical to FC-1 (`research/prereg/FC-1-PREDICTIVE-OPPORTUNITY.md`):
- one decision per RTH day at 10:00;
- labels from the 10:00 open to 15:59 (R30: to the 10:29 close);
- refit at each contract-segment start on earlier segments' days only, ≥ 250 training days.

| Model | Definition (fixed; **no tuning** after any result) |
|---|---|
| LIN | Ridge(α = 1) / LogisticRegression(C = 1) on standardised features |
| GBM | HistGradientBoosting (max_depth 3, learning_rate 0.05, max_iter 200, l2 1.0, random_state 0) |
| BASE | Training mean / positive rate (the reference for R² and log-loss) |

**Two feature sets, fitted side by side on identical days and labels (paired comparison):**
- **M**: FC-1's 16 MNQ features, unchanged (`amd/fc.py` `features`).
- **X**: M plus 25 cross-asset features (`amd/fc2.py` `xfeat`):
  - for each of the 9 roots: normalised overnight return (previous 16:00 close → 09:30 open) and normalised opening
    return (09:30 → 10:00): 18;
  - **equity divergence**: MNQ's normalised opening return − ES's;
  - **unexpected divergence**: MNQ's normalised opening return − β × ES's, β from the previous 60 sessions
    (no intercept, ≥ 30 pairs);
  - **cross-market confirmation**: sign(MNQ opening) × Σ sign(opening) over ES, RTY, YM;
  - **leadership (small vs large)**: RTY − ES normalised opening return;
  - **leadership change**: MNQ's normalised previous-day return − ES's;
  - **momentum acceleration**: mean (ES, RTY, YM) normalised opening return − mean normalised overnight return;
  - **correlated breakout**: mean (ES, RTY, YM) 10:00 location in the opening range − 0.5.

**Jobs:** `X:FC2:LIN@B` and `X:FC2:GBM@B`, one backtest each, parameter `xa=ES,RTY,YM,ZN,VX,6E,GC,CL,VIX` (DX dropped:
no data).

## 4. Labels (10)

| Id | Label | Type |
|---|---|---|
| RNG, MFE, MAE, MOVE, TRD, PER, BRK | As in FC-1 | as FC-1 |
| RET | (15:59 close − 10:00 open) ÷ ATR20: signed rest-of-day return | regression |
| R30 | (10:29 close − 10:00 open) ÷ ATR20: signed 30-minute return | regression |
| UPX | 1 if a long 10:00 → 15:59 trade nets > 0 after cost B: a directional move exceeding costs | classification |

## 5. Statistics (summable, inside the payload)

Per label and feature set: as FC-1 (Pearson sums and SSE, or log-loss and the exact Mann–Whitney U), plus the
**paired loss differential** d = loss(M) − loss(X) per day (squared error or log-loss), as Σd and Σd².

## 6. Acceptance

**Tests:** 10 labels × {LIN, GBM} = 20. One-sided Bonferroni α = 0.05 ÷ 20, **z\* = 2.81**.

### A. Cross-asset information (per label and model)

A label is **cross-asset informative** when both hold:
1. X passes FC-1's information gate at z\*: regression R²_oos > 0 and Fisher z > z\*; classification
   AUC − z\*·SE > 0.5 and log-loss < BASE;
2. X beats M: Diebold–Mariano z = mean(d) ÷ (sd(d) ÷ √n) > z\*.

"Economically useful" adds FC-1's thresholds: R²_oos(X) ≥ 0.05, or AUC(X) ≥ 0.55.

### B. Directional economics (per model)

**Rule (the job's trades):** at 10:00, if |predicted RET (X)| × ATR20 × $2 > the round-trip cost, trade 1 MNQ in the
predicted direction, market in at the 10:00 open, market out at the 15:59 close. No stop. Cost B.

**Controls (day-level, same days):**
- the same rule with M's forecast;
- always long 10:00 → 15:59.
The 30-minute variant (R30 forecast, out at 10:29) is reported for information only.

**Eligible only if RET, UPX or PER is cross-asset informative (A) for that model.** Otherwise the numbers are
information only. All must hold:

| Code | Criterion |
|---|---|
| E1 | Weekly net > 0 in the train half (< 2023) and the validation half (≥ 2023) |
| E2 | Weekly t (all 330 weeks) ≥ 3.0 |
| E3 | Mean day net of the X rule > that of the M rule and of always-long, on the same out-of-sample days |
| E4 | Stress S weekly > 0, in a separate run made only if E1–E3 pass |

- **If all pass:** a development candidate only. It needs prospective data (after 2026-09-01) under its own
  pre-registration before any claim.
- **Otherwise:** reported as a failure. Nothing is re-tuned: not the features, the roots, the normalisation, the
  models or the rule.

**Multiple testing:** +2 tradable trials (the LIN and GBM X rules). The M rule and always-long are controls.

### C. Hand-off to FC-2B and FC-2C

- If RNG, MOVE, MFE or MAE is cross-asset informative, FC-2B (forecast-based stop / target placement) may use the
  X forecast; otherwise FC-2B uses FC-1's M forecasts (LIN), as already established.
- FC-2C (calibrated no-trade ranking) is pre-registered separately.

## 7. Limits

- 1-minute trade bars. Lead-lag shorter than a minute (where the literature finds it) cannot be seen.
- VX and the VIX index have thin or missing early-morning data in some years; coverage is reported.
- Development data only, heavily used before (≈ 166 trials). Every pass is a development result.
