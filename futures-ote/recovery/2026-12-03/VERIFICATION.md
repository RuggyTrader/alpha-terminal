# Verification of the research recovery package (Claude Code, 2026-12-03)

**Package:** `ALPHA_TERMINAL_research_recovery_2026-12-03.zip`
- SHA-256 `755d7dc77e575294e4cd96d7f54a427675332b6c7ee6536b20c9be5d5aee6e87`
- 389 entries (336 files)

**Nested:** `archive/AMD_research_archive_2026-12-02.zip`
- SHA-256 `88ee1de98bc0b1afb0b0306ac8ae03afefee54520b87a89f648e92dce0d3e49f`
- 94 entries

Both were extracted into an isolated scratch folder. No package code ran before these checks.

## 1. Integrity and safety

| Check | Result |
|---|---|
| Unsafe paths (absolute, `..`), symlinks | none in either archive |
| Credentials: API keys, tokens (`ghp_`/`gho_`/`sk-`/`AKIA`/`xox`), private keys, passwords, URLs with embedded credentials, `.env`/`.pem`/`.key` files | **none found** |
| Personal details | no email addresses; the draft emails contain only placeholders |
| Raw market data | none in the results (summary statistics and per-trade P&L / adverse excursion only). See the exclusions in §6 |

## 2. Source code against the recorded git state

| Check | Result |
|---|---|
| `git_state/HEAD.txt` | `bbcd588`, which is `origin/research/futures` and the base of `research/futures-claude-code` |
| `git_state/uncommitted_changes_vs_HEAD.patch` (17 files) | applies cleanly to `bbcd588`; each patched file is **byte-identical** to `source/futures-ote/` |
| `source/futures-ote/` vs `bbcd588` + patch | identical, except exactly the 20 untracked entries listed in `git_state/status.txt` (and the empty `qc-logs/`) |
| `qc/cloud_amd/` vs `qc_upload_history/cloud_project_40263902_snapshot/` | **identical**: the repository bundle is what was uploaded to QuantConnect project 40263902 |
| `qc/build_bundle.py --profile=amd --check` | text differs on Python 3.9 for 4 files; **every one has an identical AST**. The bundle is generated with `ast.unparse`, whose formatting changed between Python 3.9 and 3.12, the original environment. The difference is cosmetic only |

## 3. Tests (recovered suite)

**Setup:** Python 3.9.6 with pandas 2.2.3, pytest and matplotlib (`~/.venvs/alpha-futures`). The original ran on
Python 3.12.

**Result: 160 of 161 pass.** The one deselected test is `test_amd_cloud_bundle_builds`, the Python-version formatting
check explained in §2.

**Included:** `test_nb1_frozen`. The NB-1 source matches its frozen SHA-256 `fbba7f98…cd8f5`, and
`simulator/nb1_frozen_source.py` is byte-identical to the live source.

## 4. Reproduction of reported results (from the recovered exports, original code)

| Item | Reported | Reproduced |
|---|---|---|
| NB-1 trades / net | 1,193 / $17,988.86 | **1,193 / $17,988.86** |
| NB-1 yearly net 2019–2025 | (frozen table) | **all 7 exact** |
| NB-1 weekly (330-week QuantConnect window) | $54.51 | **$54.51** |
| NB-1 train / validation weekly | $37.00 / $78.57 | **$37.00 / $78.57** |
| NB-1 PF / max DD | 1.32 / $1,784 | **1.318 / $1,783.66** |
| `simulator/audit_run.py` → `sim_audit.json` | saved file | **byte-identical** |
| `simulator/sig_run.py` → `signature20k.json` | saved file | **byte-identical** |
| `simulator/feas.py` → `feasibility.json` | saved file | **byte-identical** |
| `simulator/xmarket.py` → `xmarket.json` | saved file | **byte-identical** |
| `simulator/run_sizing.py` → `sizing_study.json`, `sizing_named.json` | saved files | **0 differing values across all shared fields**. The re-run only *adds* 3 fields the corrected simulator writes (`funded_status`, `p_first_payout_complete_followup`, `passes_complete_followup`). `sizing_study.md` is byte-identical |

## 5. Not reproducible locally (data still in QuantConnect)

**ORB-T** (`X:ORBB30:10:T@B`, run R4-1 `5a6a71774e8c86b0e92488ead43bb33f`):
- reported $65.42/week, PF 1.36, max DD $2,946, train $44.52 / validation $94.14;
- its trade export (DP-OT0..2) is in QuantConnect only;
- `research/nb1_orbt.py` runs the reproduction gate as soon as it is saved.

**Cross-market roots** (MES, M2K, MYM, MGC, MCL), day studies (DS/DX), D2, R1/L1030, ORB/ORB-W, NOISE:V and Chuk dumps:
- their summaries are in the reports;
- their dumps and logs are in QuantConnect only.

## 6. Not committed to the public repository (still preserved in the ZIP on the owner's Desktop)

- `archive/AMD_research_archive_2026-12-02.zip`: its `data/` holds example trades with entry/stop/exit prices, and its
  `charts/` are price charts.
- `reports/ALPHA_TERMINAL_AMD_C03_visual_audit_50_examples.pdf` and `reports/ALPHA_TERMINAL_AMD_V2_EX2_tv_cvd_examples.pdf`:
  price charts.

The reason for both: QuantConnect terms 2.6 forbid exporting market data, and `alpha-terminal` is a **public**
repository.

- `reports/DRAFT_*.txt`: unsent private correspondence drafts.
