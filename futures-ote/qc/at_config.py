"""Pre-registered QuantConnect run boundaries for the MNQ research backtests.

Filled ONCE from the coverage backtest (its 'proposed' values), committed, then frozen. Development runs end before
HOLDOUT_START and never load holdout bars. The holdout refuses to run until the development results have been imported
(qc/qc_import.py), committed, and their SHA-256 written to DEV_RESULTS_SHA256 below.
"""
ROOT = "MNQ"                  # CME Micro E-mini Nasdaq-100 (first session 2019-05-06)
DATA_START = (2019, 5, 5)     # backtest start date: the first MNQ session opens on the evening of 2019-05-05
DATA_END = "2026-09-01 23:59"   # "YYYY-MM-DD HH:MM" (ET): last minute bar seen by the coverage backtest (QC payload fa39c75f6261, 2026-11-30)
HOLDOUT_START = "2025-09-01"  # "YYYY-MM-DD": DATA_END - 365 days at midnight ET (the same rule as the local reference)
DEV_RESULTS_SHA256 = None     # printed by qc_import.py for the committed development results
NEWS_VARIANT = "union"        # T1 calendar variant (mffu/t1_calendar.py): official releases plus MFFU's own 2026 list
RESEARCH_DEV_SHA256 = "cc580ac19e018032baeccc1ab746a861cbf111044ee77d122bfc42340907f48c"  # results/qc/research/dev/DEV-RESULTS-R3.json (rounds 1-3); earlier seal 10c6fc9a... (rounds 1-2)
RESEARCH_FINALISTS = ("P2E", "P2F", "M2", "M3E", "M4E", "SD2")  # round 3 adds the four-model comparison (M1 = A) and the best train-period STDV filter; SECOND use of the holdout, reported as such
LAB_DEV_SHA256 = None         # STDV + CVD + PD-array lab: SHA-256 of the committed lab development results (seals the lab holdout)
LAB_FINALISTS = ()            # lab models allowed on the (already inspected) 2025-09..2026-08 holdout once sealed
AMD_DEV_SHA256 = "7dad5807101eefce1558d95539d81b4b12f3231fbe51c329c0db41b90e26a0f1"  # results/u1/verdict.json (U-1 dev results); H-1 seal, research/prereg/H-1-F-HOLDOUT.md
AMD_FINALISTS = ("X:U:FH", "X:U:E", "X:U:NB", "X:U:OT")  # H-1 only: one run per cost (B, S); after it the holdout is spent for F-family candidates
