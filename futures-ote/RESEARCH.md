# OTE improvement research on QuantConnect Cloud (MNQ, 1-minute, SIMULATED)

**Goal:** improve the existing OTE + PD Array strategy, not replace it. Configuration A stays locked (`ote_engine/locked.py`).
Every variant is Configuration A plus one pre-registered change (or a combination fixed in advance), run on the same data.

* **Data:** QuantConnect US Futures MNQ 1-minute trade bars, individual contracts, raw prices, May 2019 onwards. Front contract by the previous day's volume, roll-safe segments with 10-day warm-up (`qc/at_stream.py`, `ote_engine/rolls.py`).
* **Costs:** 1 MNQ contract per trade, `C2_base` ($0.74/side + 1 tick on stops and forced exits, TradingView intrabar path) for screening; `C3_conservative` ($1.50/side, 2 ticks, limits need a 1-tick trade-through, adverse-first intrabar path) as the stress test.
* **Periods:** development = 2019-05-05 .. `HOLDOUT_START - 1 day`; unseen validation = the last 12 months (`HOLDOUT_START = DATA_END - 365 days`, the repository's existing rule). The holdout is sealed: `mode=research, period=holdout` refuses to run until `RESEARCH_DEV_SHA256` and `RESEARCH_FINALISTS` are set in `qc/at_config.py`, and then only for those finalists and Configuration A.
* **Nothing is traded:** no brokerage, no orders, external execution DISABLED. Only summary statistics leave QuantConnect (plain-text `ATQC2` log lines; QuantConnect does not allow compressed or encoded project code, so the former zlib/base64 codec was replaced).

## Variants and selection rule
Defined in `ote_engine/research.py` (registered 2026-11-30 before any multi-year result): entry level (EQ), liquidity sweep (LS), market-structure shift (MS), displacement (DP), PD-array quality (PD), reward-to-risk via target/stop placement (RR), management (MG), session (SE) and three fixed combinations (CB). The selection rule is in the module docstring.

## Running (automated through the browser session)
Project **ALPHA OTE Research (MNQ 1m)**. Parameters: `mode=research`, `period=dev|holdout`, `jobs=<comma list of variant ids or id:scenario>`.
Logs are decoded with `python qc/research_import.py <log file>`.

## Frozen for the December 2026 Alpha Charts forward check
`research.FROZEN_DEC_2026`: A (Configuration A), R1 (RTH 09:30–16:00 NY + long-only), E1 (OTE entry 0.618). Re-run unchanged once Alpha Charts' newest-30-days window covers only December 2026.
