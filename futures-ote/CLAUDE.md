# ALPHA TERMINAL futures research: persistent instructions for Claude Code

Read this before any futures research work. It applies to everything under `futures-ote/`. The repository-wide rules in
`../AGENTS.md` also apply, above all **no fake data** and **funded vs hypothetical**.

## 1. Objectives

1. Research MNQ (Micro E-mini Nasdaq-100) futures strategies by **historical simulation only**.
2. **Long-term target:** $2,000 average weekly net profit.
   - It is a target, not an assumption.
   - **Never manufacture profitability** to approach it: no leverage, contract count or risk-control relaxation to make
     numbers look larger, and no selecting settings on the sample they are reported on.
   - Scaling is reported separately from edge, always with its drawdown.
3. **Current priorities, in order:**
   1. recover outstanding QuantConnect experiments;
   2. collect the completed cross-market results;
   3. NB-1 + ORB-T shared-account simulation;
   4. ORB-T drawdown reduction;
   5. stronger entry signals and complementary strategies;
   6. realistic paths to higher weekly profit;
   7. a more reliable workflow, less dependent on the browser.

## 2. Operating restrictions (hard)

- **Historical simulation only.**
  - No live execution, no broker or prop-firm connection, no orders.
  - No production change to ALPHA TERMINAL (Worker, engine, bots, ledger).
- **No purchases.** No QuantConnect subscription, no paid data, no Databento. Free-tier QuantConnect features only.
- **No OTE.** The OTE / PD-Array strategy (`ote_engine/`) is retired for this research. Its code stays only as history.
- **QuantConnect terms 2.6.** Market data must not leave QuantConnect by any means, including logs. Only summary
  results and our own trade results may be exported. Never log or export prices or volumes of the raw bars.
- **Credentials.** Never type, store, print or request QuantConnect, broker or prop-firm credentials. The owner signs
  in. Never commit `.env`, keys or downloaded data.
- **Preserve all research.**
  - Never delete or rewrite results, logs, queue history or failed experiments.
  - Corrections are new entries that reference the old ones.

## 3. Candidates (recovered and verified 2026-12-03)

Recovered 2026-12-03 from `ALPHA_TERMINAL_research_recovery_2026-12-03.zip` and verified in Claude Code. See
`recovery/2026-12-03/VERIFICATION.md` and `recovery/2026-12-03/MANIFEST.md`.

**Both are FROZEN CONTROLS:**
- never edit their code or parameters;
- every variant is a separate item;
- `tests/test_amd.py::test_nb1_frozen` guards NB-1.

| Id | Definition (code) | Avg weekly net | PF | Max DD | Train / validation weekly | Status |
|---|---|---|---|---|---|---|
| **NB-1** | `X:NOISE@B`: `amd/ext.py` `run_noise` (+ `_mod`, `_Sim`, `_days`, `run`) and `amd/model.py` `execution("B")`; source SHA-256 `fbba7f98…cd8f5` | **$54.51** | 1.32 | $1,784 | $37.00 (t 2.47) / $78.57 (t 2.60) | **Reproduced locally from its export (exact).** **H-1 holdout 2025-09 → 2026-08: $17.20/week (t 0.25), PF 1.05, DD $3,211**; edge not confirmed |
| **ORB-T** | `X:ORBB30:10:T@B`: `amd/ext2.py` `run_orb_x(m=30, k_tp=10, no_trend=True)`. A 30-minute opening-range breakout with a 10× range target and the stop at the opposite side of the range; at most 1 trade per day; the day is skipped when the breakout is in yesterday's RTH direction | **$65.42** | 1.36 | $2,946 | $44.52 / $94.14 | **Reproduced exactly from its export** (DP-OT0..2, 761 trades, `recovery/2026-12-03/results/dumps/OT.json`). Train half t 1.82 (not significant alone). **H-1 holdout: −$43.38/week, PF 0.87, DD $3,984** |

**Shared parameters:**
- 1 MNQ;
- cost B = $0.74/side plus 1 tick on market and stop fills;
- QuantConnect project **40263902**;
- window 2019-05-07 → 2025-08-31 (330 weeks);
- train < 2023, validation ≥ 2023. The validation period was inspected during development, so it is not a clean
  holdout. 2025-09 → 2026-08 was used in earlier ALPHA research.

**Multiple testing:** ≈ 170 tradable trials (after ON-1, VS-1, PRED-1, U-1, H-1 controls F0/FI/FR, FC-1 selectors, FC-2A LIN / GBM, FC-2B, FC-2C) so far on this MNQ dataset. NB-1's full-period t 3.54 is borderline after
Bonferroni (p ≈ 0.05).

**Scale of the gap:**
- NB-1 + ORB-T at 1 MNQ each report about $120/week against the $2,000/week target, a factor of ~17.
- The contract-size study found size is not the lever: above 1 MNQ, breaches rise faster than passes.

## 4. Experiments: completed and rejected (committed evidence only)

**The queue (`research/queue.json`) holds all 159 QuantConnect entries of project 40263902 (updated 2026-12-04):**
- 152 done;
- 6 failed (4 runtime errors, each re-run; 1 superseded stale run; ON1-DEV, payload too large, re-split);
- 1 superseded before running (U1-F-HOLDOUT, run as H-1);
- FC2A-LIN-B failed once at import (cloud merge order) and was re-run in place after the fix (`2635949`);
- each with its backtest id and local evidence.

`research.queue add` refuses to queue any of them again.

| Area | Result | Source |
|---|---|---|
| Crypto OTE (rounds 1–6) | FAILED | `../docs/research/FAILED-CANDIDATES.md` |
| Futures OTE (MNQ) | retired | `PHASE1-STATUS.md`, `recovery/2026-12-03/reports/ALPHA_TERMINAL_OTE_5yr_QuantConnect_research_2026-11-30.md` |
| AMD v1 (49 configs) and v2 (~45 + CTX-1..6) | ARCHIVED; best +$16.90/week, t 1.16; no significant edge | `recovery/2026-12-03/reports/ALPHA_TERMINAL_AMD_v2_results.md` |
| NB-1 | frozen candidate | `recovery/2026-12-03/reports/ALPHA_TERMINAL_NB1_FROZEN.md` |
| NB-1 exit variants X1–X6, decision intervals I5 / I15 | none improves both halves | `…NB1_diagnosis_and_exits_2026-12-02.md` |
| NB-1 contract sizing (Miami V2 / Builder / Rapid EOD) | size is not the lever | `…NB1_contract_size_study_2026-12-02.md` |
| Account simulator audit (v2 official activity rules) | without an activity trade, frozen NB-1 fails almost every account; keep-alive trades are hypothetical | `…account_simulator_audit_2026-12-03.md` |
| NB-1 cross-market (MES, M2K, MYM, MGC, MCL) | does not generalise. MES is weak (validation t 0.22). Every combination is worse than NB-1 ×1 in profit per drawdown | `…cross_market_NB1_2026-12-03.md` |
| ORB, ORB-W, ORB-WT, ORB-T (R4-1) | ORB-T is the best; NB-1 + ORB-W was rejected (Miami breach 37.8%) | `…R1_relative_strength_2026-12-03.md` |
| NOISE:V (the authors' code) | $59.04/week; the same family and quiet weeks as NB-1 | same |
| **NB-1 + ORB-T shared account** (pre-registered) | **NOT ACCEPTED**: $121.40/week but DD $4,099; ret_dd 1.54 < NB-1 1.71; Miami rules-strict breach 27.4%, funded breach 98.6%. ORB-T does fix inactivity (no-trade weeks 0.9%; rules-strict pass 52.9% vs 5.8%). Daily corr 0.51 | `reports/2026-12-03_ORBT_recovery_shared_account_drawdown.md` |
| **ORB-T drawdown overlays O1–O4** (pre-registered walk-forward) | **FAILED**: the selected O3 ($500 weekly cap) cut holdout DD by 0% | same |
| **ON-1 overnight drift A/B/C** (Boyarchenko et al. 2023; pre-registered `41c4238`) | **FAILED**: selected ON:B $34.65/week, t 2.11 < 3.0, ret_dd 0.45 < 1.0; loses 2022–2023; holdout preserved unseen | `reports/2026-12-03_ON1_overnight_drift_and_2000_feasibility.md` |
| **VS-1 volatility sizing** (pre-registered `9c74e84`; final NB-1/ORB-T optimisation) | NB-1 VS-SD and VS-MAE pass the validation gate (VS-SD val ret_dd 4.03 vs 2.27) but act as skip filters and **worsen** train (1.45 → 0.79) and the full period: weak, queued for holdout confirmation. ORB-T both FAILED | `reports/2026-12-03_VS1_PRED1_results.md` |
| **PRED-1 ML feature predictability** (pre-registered `e63a830`, code `7ed5ec3`) | INFORMATION ONLY: LOGIT AUC 0.5245 (SE 0.005), log-loss < BASE, but −$4.94/week after costs; GBM miscalibrated (log-loss > BASE). Corr(p, forward return) ≈ 0.01 | same |
| **U-1 unified engine** (pre-registered `618829b`; one engine, one position, ≤ 1 MNQ) | Parity exact (NB, OT). A/B/C/D/G FAILED: sharing one contract gives $75–81/week but profit/DD 1.30–1.52 < NB-1 1.59. E (NB-1 + opening-range stop) passes but negligible (+$1.47/week). **F (HAR volatility forecast picks NB-1 on low, ORB-T on mid/high days) = finalist**: validation $100.81/week, DD $2,153, profit/DD 2.43 vs NB-1 2.29; stress $92.96; holdout candidate only. VF-1 HAR forecast passes the information gate (val corr 0.75) | `reports/2026-12-03_U1_unified_engine.md` |
| **H-1 F holdout** (pre-registered `f7e1ca9`, sealed `c50a0f0`; owner-approved one-time unsealing) | **FAILED** (H1, H2, H3 all fail). Frozen F reproduced exactly on dev (433 / $14,013.16), then lost −$71.06/week at B (−$78.33 at S), DD $6,237, worse than both modules (NB-1 $17.20, ORB-T −$43.38, E $21.39). All four negative without their largest win. Dev controls: F beat F0 / FI / FR on dev only. **The 2025-09 → 2026-08 holdout is spent** | `reports/2026-12-04_H1_F_holdout.md` |
| **FC-1 predictive opportunity** (pre-registered `dad2a02`; dev only, walk-forward, 1,299 OOS days at 10:00) | **Magnitude predictable, direction and strategy profit not.** Pass: RNG (LIN R² 0.21), MOVE (0.17), MFE (0.06), EXP (0.03). Fail: PER, BRK, TRD, NB-1 / ORB-T day net (r within ±0.03); NBP / NONE rank (AUC 0.57–0.58) but are miscalibrated. Selectors information only; GBM $58.07/week, t 4.03, DD $1,504 is consistent with random selection (H-1 FR) and is not a candidate. Persistence trade t ≤ 1.07 | `reports/2026-12-04_FC1_predictive_opportunity.md` |
| **FC-2A cross-asset information** (pre-registered `97a94b4`; ES, RTY, YM, ZN, VX, 6E, GC, CL futures + VIX index at 10:00; DX has no data) | **FAILED (as the prior expected).** No label is cross-asset informative: LIN makes all 10 forecasts worse than MNQ-only (DM z −2.1 to −3.9); GBM best z 2.04 < 2.81. Directional rules information only: LIN −$8.10/week, GBM $18.62/week (t 0.59, val −$16.30) | `reports/2026-12-04_FC2_cross_asset_calibrated_no_trade.md` |
| **FC-2B forecast-based ORB-T target** (pre-registered `08d5306`; target = LIN MFE / MAE forecast × ATR) | **FAILED B1–B3**: $37.44/week vs frozen ORB-T $65.42, DD $3,101 vs $2,946, paired t −1.81; capping at the forecast cuts the trend days | same |
| **FC-2C calibrated no-trade on frozen NB-1** (pre-registered `08d5306`; GBM 70% + Platt 30%, cost-aware threshold) | **FAILED C1, C3.** Calibration passes (log-loss 0.660 < 0.663, AUC 0.552) but skipping costs NB-1 money: CA $52.98/week, profit/DD 1.55 vs BASE 1.59 (parity exact), VOL 1.56, RAND 1.49; paired t −0.26; DD unchanged | same |
| MyFundedFutures rules for one automated bot | six items need written clarification (automation, close-and-reverse, non-T1 news, Builder daily loss, inactivity, account counts) | `reports/2026-12-03_MFF_policy_review.md` |
| $2,000/week feasibility | NOT reachable by scaling: 16–36 contracts, scaled max DD $61k–89k, worst week −$25k to −$34k | same, `results/feasibility_2000.json` |

**Rejected (never re-run):**
- every OTE / Fibonacci variant;
- AMD v1 and v2;
- D2 (false-break entry filter, E1);
- R1 relative strength (RS-1);
- NB-1 on M2K, MYM, MGC and MCL;
- NB-1 + ORB-W;
- NB-1 + ORB-T as a funded-account portfolio (drawdown); ORB-T loss-skip overlays O1–O4;
- ON-1 overnight drift (A/B/C; no re-tuning of times, stops or filters);
- ORB-T volatility sizing (VS-1); further NB-1 / ORB-T sizing, filter or exit optimisation (owner: stop optimising them);
- PRED-1 LOGIT/GBM as trading models (60-minute direction label; no re-tuning);
- U-1 policies A, B, C, D, G (no re-tuning of the integration rules);
- U-1 F / FH and any re-mapped, re-cut or re-forecast tercile selector of NB-1 / ORB-T (H-1 failed; never pick FI from the holdout);
- FC-1 selectors and the 10:00 persistence trade (no re-tuning of features, models or thresholds); direction labels PER / TRD on these minute-bar features;
- FC-2A cross-asset 10:00 features (no re-tuning of roots, features, normalisation, models or the directional rule);
- FC-2B forecast-excursion target on ORB-T (no other multiples, labels or models);
- FC-2C calibrated NONE abstention on NB-1 (no re-tuning of classifier, calibration split, threshold or features);
- crypto mean reversion, volatility squeeze and short-side trend.

## 5. Validation requirements (every candidate, before any claim)

1. **Pre-registered:** hypothesis, rules, parameter grid, data split, costs and acceptance criteria are committed
   **before** the run that reports on them.
2. **Out of sample:** the last ≥ 12 months (or ≥ 30% of weeks) are a holdout, run once after development is
   committed. Cross-market confirmation (e.g. MES, M2K, MYM) uses the frozen rules with no re-tuning.
3. **Costs:** realistic round-turn commission per contract plus ≥ 1 tick of slippage per side for market and stop
   fills; a stress case at 2 ticks. Gross, costs and net are reported separately.
4. **Weekly statistics:**
   - average weekly net over **all calendar weeks** in the window, including weeks with no trades;
   - median week, worst week, % positive weeks;
   - a block-bootstrap 95% interval of the weekly mean (its lower bound is reported, not hidden).
5. **Drawdown:**
   - max drawdown on the closed-trade curve **and** a conservative intratrade estimate when MAE is available;
   - the longest drawdown duration;
   - under prop-account rules, the trailing-drawdown breach count.
6. **Sample size:** ≥ 100 trades and ≥ 52 weeks before an average weekly figure is quoted without a warning.
7. **No "best of" promotion.** If nothing passes, report failure.

## 6. Realistic paths to higher weekly profit (research directions, none proven)

- **Diversification across uncorrelated strategies and markets:** the main lever that raises return per unit of
  drawdown. Measure the weekly P&L correlation and the shared-account drawdown (`research/account.py`).
- **Contract scaling:** only after an edge passes validation. Report the drawdown at each size and the capital it
  requires. It never creates edge.
- **Better entries and filters:** pre-registered, with a holdout. Drawdown overlays are tested walk-forward
  (`research/drawdown.py`).

## 7. Last verified checkpoint and next steps (updated 2026-12-04)

**Checkpoint (latest):** FC-2 (`reports/2026-12-04_FC2_cross_asset_calibrated_no_trade.md`): cross-asset information (FC-2A), the forecast-based ORB-T target (FC-2B) and calibrated no-trade on NB-1 (FC-2C) all FAILED their pre-registered gates; no new candidate. Before that, FC-1 (`reports/2026-12-04_FC1_predictive_opportunity.md`): range / movement forecastable at 10:00, direction and NB-1 / ORB-T day profit not; no selector qualifies. Before that, H-1 (`reports/2026-12-04_H1_F_holdout.md`): F FAILED its one-time holdout; NB-1 and ORB-T did not hold their development edge on 2025-09 → 2026-08 either. The amd holdout is spent. Before that: U-1 unified engine (`reports/2026-12-03_U1_unified_engine.md`), VS-1 and PRED-1 (`reports/2026-12-03_VS1_PRED1_results.md`). Earlier: ORB-T export recovered and reproduced exactly. The NB-1 + ORB-T shared account and the ORB-T drawdown
overlays have run, and both were rejected by their pre-registrations. Report:
`reports/2026-12-03_ORBT_recovery_shared_account_drawdown.md`.

**Binding constraint: drawdown, not activity.**
- NB-1 and ORB-T are correlated intraday Nasdaq momentum strategies (daily corr 0.51).
- More contracts, more markets, exit and entry tweaks and loss-skip overlays have all been tested and rejected.

**Next research** (each pre-registered; NB-1 / ORB-T optimisation has ended at the owner's request):
0. Done: H-1 (F holdout) FAILED. Every new candidate is developed on 2019-05 → 2025-08 with walk-forward, nested selection, then needs prospective validation on data after 2026-09-01 (its own pre-registration).
1. Done: FC-2A / FC-2B / FC-2C FAILED. The 10:00 public-bar information set (MNQ and nine other markets) is exhausted
   for direction and for NB-1 / ORB-T day selection; only range / movement size is forecastable.
2. Fundamentally different sources (each pre-registered): event-conditioned designs with the release as the unit of
   decision (`t1_calendar.py`), and multi-day holding periods (days to weeks). Not ON-1 re-tuning.
3. PRED-2: exact tick order flow and level-1 quote imbalance on split windows. Allowed by PRED-1's information gate;
   low economic prior.
4. `VS1-NB1-SD-HOLDOUT`: the amd holdout is spent (NB-1's holdout result is known), so only prospective data can confirm it.
5. A prospective paper record of NB-1 (the owner's decision).

The ON-1 holdout must stay unseen.

**Reading QuantConnect logs (read-only).** In the owner's signed-in Chrome, call
`POST /api/v2/backtests/read/log {projectId, backtestId, start:0, end:200, query:" "}`.
- Verify each ATQC2 payload in the page (SHA-256, bytes, bundle and self-test).
- Return trade rows in slices of at most 1,000 characters, and check each slice's length and checksum after transfer.
- The extension blocks hex hashes in tool output, so compare hashes inside the page.

## 8. Workflow (durable; resumes after interruption)

- **Queue:** `research/queue.json` (current state) plus `research/journal.jsonl` (append-only history), through
  `python3 -m research.queue …` from `futures-ote/`.
  - Each experiment has a spec hash.
  - A `done` spec is never re-run.
  - A `running` spec found after a crash is reported as `stale`; resume or fail it explicitly.
- **Recovered originals (unchanged):** `recovery/2026-12-03/simulator/` (`acctsim.py`: the corrected two-stage
  account simulator; `xmarket.py`; `run_sizing.py`, which still has its cloud paths `/home/claude/work` and is kept as
  recovered). Run from `recovery/2026-12-03/` with `PYTHONPATH=simulator`.
- **Bundle builds:** use `~/.venvs/alpha-futures312` (Python 3.12.16, the original version). `build_bundle --check` passes
  there. Upload only the changed files, verifying by checksum, and split jobs so each log payload stays under 10 KB.
- **Python environment:** `~/.venvs/alpha-futures` (Python 3.9, pandas 2.2.3, pytest, matplotlib) for the recovered
  `amd/` code and its 161 tests. `qc/build_bundle.py --check` fails cosmetically on 3.9 (`ast.unparse`); run it on 3.12
  before any re-upload.
- **Local analysis:** `research/account.py` (shared account, weekly statistics, bootstrap, prop-rule breaches) and
  `research/drawdown.py` (walk-forward drawdown overlays). They need standard-library Python 3.9+ only.
- **QuantConnect Cloud:** only for bar-level historical backtests. The free tier has no API, so runs are pasted into
  the web IDE and results come back as logs. Import the logs with checks (`qc/qc_import.py` pattern); never re-type
  numbers by hand.
- **Tests:** `python3 -m unittest discover -s tests -p "test_research_*.py"` from `futures-ote/`. The older engine
  tests need Python 3.12 with pandas.
