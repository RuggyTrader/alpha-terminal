# NB-1 — frozen candidate (2026-12-02)

First ALPHA TERMINAL candidate to pass the pre-registered acceptance rule. SIMULATED research only; not deployment-ready.

* Item: `X:NOISE@B` (QuantConnect project 40263902, mode=amd).
* Rule: noise-area intraday momentum, paper-prose version (Zarattini, Aziz & Barbon 2024) adapted to MNQ — σ(minute) =
  14-session mean |close/open − 1|; bands max/min(open, prior RTH close) × (1 ± σ); checks on the bar closing at :00 / :30,
  10:00–15:30 New York; long above the upper band, short below the lower; market fill at the next bar open; exit at a check
  whose close is back through max(upper, VWAP) / min(lower, VWAP), or reversal; flat at the 15:59 bar close; 1 MNQ.
* Costs: $0.74 per side, 1 tick on every market entry and exit; conservative intrabar path.
* Code: amd/ext.py (_mod, _Sim, _days, run_noise, run) + amd/model.py execution("B");
  SHA-256 of that source = fbba7f989bf513f1cab7cc30b237bd533428a454974358c7200b5218ec0cd8f5
  (copy: nb1_frozen_source.py; enforced by tests/test_amd.py::test_nb1_frozen).
* Frozen results (XT-3, 2019-05-07 → 2025-08-31, 330 weeks): +$54.51/week, median $0, PF 1.32, max DD $1,784,
  1,193 trades, train +$37.00/week (t 2.47), validation +$78.57/week (t 2.60), full t 3.54; stress costs +$45.40/week.
* Selection context (for later multiple-testing adjustment): found after 49 AMD v1 configurations, ~45 v2
  configurations, 6 ORB variants and 4 noise-band variants; the noise-band family was chosen from public literature,
  not from our search. Chuk (2026) reports it as 1 of 2 survivors of 144 tests on NQ.
* Validation status: in-sample on data already used. 2025-09 → 2026-08 is unused for this strategy but was inspected in
  earlier ALPHA research, so it is not a clean holdout. Prospective paper testing is required before any claim of
  readiness.
* Research variants (CHUK, NOISE:S, NOISE:V, sizing, features, pairing) never modify NB-1; they run as separate items.

## Update 2026-12-02 ~19:30 UTC
* XT-7 re-run of the frozen item reproduced XT-3 exactly (+$54.51/week, 1,193 trades) — the freeze is intact.
* Stress (@P, $1/side + 4 ticks stop slippage): +$41.79/week, PF 1.23, t 2.71; train t 1.61, validation t 2.19.
  The 2019–2022 half is not significant under stress costs: the edge depends on execution quality.
* Multiple-testing ledger (trials run so far on this MNQ dataset): AMD v1 49 · AMD v2 ~45 · ORB 6 · noise family 7
  (NOISE, NOISE:S, NOISE:V, CHUK × cost models) · H1–H5 context 10 (queued, AMD only, cannot change NB-1).
  Rough Bonferroni check: NB-1 full-period t 3.54 → two-sided p ≈ 0.0004; × ~115 trials ≈ 0.05. Borderline after the
  crudest correction; better than that only if the literature-chosen noise family is treated as a single prior-driven
  test (Chuk reports it as 1 of 2 survivors in 144). Conclusion unchanged: prospective paper testing is required.
* Single-trade dependence: the 2025-04-09 trade ($3,629) is 20% of total net. Without it NB-1 is ≈ +$43.5/week.
