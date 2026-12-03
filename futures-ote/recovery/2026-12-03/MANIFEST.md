# ALPHA TERMINAL — research recovery package (2026-12-03)

Packaged from the original Claude cloud workspace of this conversation (`/home/claude/work` and the repository clone `/home/claude/ruggytrader/alpha-terminal/futures-ote`). The research in it was historical simulation only.
- No credentials are included (scanned for API keys, secrets, passwords and tokens: none found; the git remote URL has no token).
- No raw market data is included. Trade exports contain per-trade P&L and adverse-excursion figures that our backtests computed, not price bars.

## Where things are

| need | location in this ZIP |
|---|---|
| **NB-1 source (frozen)** | `source/futures-ote/amd/ext.py` → `run_noise()`. The frozen job is `X:NOISE@B` (routing in `amd/ext2.py` `parse_x`/`run_x`; costs in `amd/model.py` `execution()`). A frozen copy is also in `simulator/nb1_frozen_source.py`. The frozen hash is guarded by `tests/test_amd.py::test_nb1_frozen`. |
| **ORB / ORB-T source** | `source/futures-ote/amd/ext2.py` → `run_orb_x()` (ORB-T = `X:ORBB30:10:T`: skips breakouts in yesterday's direction; W = wide-range skip; WT = both). The original ORB is `amd/ext.py` → `run_orb()`. |
| NB-1 variants and research jobs | `amd/nbexit.py` (exit variants X1–X6, decision intervals I5/I15, rejected entry filters D2 and R1, baseline L1030); `amd/nbx.py` (dumps, diagnosis, day studies); `amd/nbdiag.py`; `amd/plans.py` |
| Cross-market support | `qc/main.py` (parameters `root`, `aux`), `amd/model.py` (`set_root`, `AUX`, `aux_disp`), `mffu/instruments.py` |
| QuantConnect flat bundle exactly as uploaded to project 40263902 | `source/futures-ote/qc/cloud_amd/` (built by `qc/build_bundle.py --profile=amd`) and `qc_upload_history/cloud_project_40263902_snapshot/` |
| Upload/patch history | `qc_upload_history/pa*.json` (each diff that was uploaded), `mkpatch_amd.py` |
| Uncommitted code state | `git_state/` (HEAD bbcd588, status, full diff vs HEAD). **Nothing was committed or pushed.** |
| Tests | `source/futures-ote/tests/` (161 passing at last run) |
| **Corrected account simulator** | `simulator/acctsim.py` (audited: `INACT="v2"` = official activity rules; `keep_alive_trades` = HYPOTHETICAL activity-trade experiment, not approved); `simulator/acctsim.js` (browser port, validated identical on NB-1); `simulator/acctsim_v1_backup.py` (pre-audit) |
| **Contract-sizing study** | `simulator/run_sizing.py`; `results/sizing_study.json`, `results/sizing_study.md`, `results/sizing_named.json`; report `reports/ALPHA_TERMINAL_NB1_contract_size_study_2026-12-02.md` |
| Simulator audit | `simulator/audit_run.py`, `results/sim_audit.json`, `reports/ALPHA_TERMINAL_account_simulator_audit_2026-12-03.md` |
| Signature 20K | `simulator/sig_run.py`, `results/signature20k.json` |
| NB-1 trade exports (reproduce +$54.51/week after the documented +$0.02/trade rounding correction) | `results/dumps/NB.json` (1,193 trades), `results/dumps/NBN.json` (news-adjusted) |
| Other results | `results/*.json` (exit variants, decision interval, feasibility, cross-market), `results/qc*/` raw log excerpts |
| All reports and email drafts | `reports/` (every ALPHA_TERMINAL_*.md, PDFs, DRAFT emails — not sent) |
| AMD archive | `archive/AMD_research_archive_2026-12-02.zip` |
| **QuantConnect project and backtest IDs** | `qc_backtest_index.txt`. Main project **40263902** ("ALPHA AMD Strategy Research MNQ 1m"); OTE project 40251350; labelling project 40331732. |

## What is NOT inside this ZIP, and how to recover it

1. **Raw result logs of the cloud backtests** (the "ATQC2" JSON lines with full per-run statistics), plus the trade exports for:
   - ORB-T (DP-OT0..2), ORB (DP-OR), ORB-W (DP-OW), NOISE:V (DP-NV), Chuk (DP-CH);
   - cross-market NB-1 (XM-*), day studies (DS-*, DX-*);
   - D2 (E1-*), R1 / L1030 (RS-*).
   - These exist (a) in QuantConnect itself, retrievable per backtest ID from `qc_backtest_index.txt` via the QC API `backtests/read/log` on project 40263902, and (b) in the QuantConnect browser tab's local storage (123 runs, about 0.8 MB).
   - They are not in this ZIP because the cloud workspace cannot reach QuantConnect's API (network allowlist), and the free tier blocks Object Store export.
   - Their key numbers are already in the reports (e.g. ORB-T: $65.42/week, PF 1.36, max DD $2,946, train $44.52 / val $94.14 — run 5a6a71774e8c86b0e92488ead43bb33f).
2. **The ORB-T shared-account test with NB-1** was never run: the browser disconnected before its trade export finished. The ORB-T export (3 parts) now exists in QuantConnect but has not been analysed.
3. **QuantConnect market data** is not exported (licensing; not needed — the code re-reads it in the cloud).
