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

## 3. Candidates (owner-reported; NOT YET VERIFIED in this repository)

The owner reported these figures on 2026-12-03 from earlier Claude Cowork research. As of that date, **their
definitions, code, QuantConnect projects, trade exports and logs are not in this repository or on the Mac.** They are
probably on the Windows PC or in the owner's QuantConnect account.

**Until recovered:**
- treat the figures as **unverified**;
- do not reconstruct either strategy from memory or guesswork.

| Id | Instrument | Avg weekly net | Profit factor | Max drawdown | Definition |
|---|---|---|---|---|---|
| NB-1 | 1 MNQ | $54.51 | 1.32 | $1,784 | **NOT RECOVERED** |
| ORB-T | 1 MNQ | $65.42 | 1.36 | $2,946 | **NOT RECOVERED** (name suggests an opening-range breakout variant; unconfirmed) |

**Scale of the gap:**
- Together they report ~$120/week against the $2,000/week target, a factor of ~17.
- Getting there by contract count alone would scale drawdown ~17× too, to roughly $50k combined before any
  diversification benefit.
- See §6: that is not an acceptable path by itself.

**When recovered**, replace each NOT RECOVERED cell with a link to the committed definition, and record:
- data period;
- QuantConnect project and backtest ids;
- cost model (commission per side, slippage ticks);
- in-sample vs out-of-sample split.

## 4. Experiments: completed and rejected (committed evidence only)

| Area | Result | Source |
|---|---|---|
| Crypto OTE (rounds 1–6) | FAILED: negative after fees; negative before fees on independent markets | `docs/research/FAILED-CANDIDATES.md` |
| Crypto families (round 7) | 0 eligible; long-only trend and momentum INCONCLUSIVE | `docs/research/round7/REPORT.md` |
| Futures OTE (MNQ, phase 1) | Engine built; no performance claim; OTE retired | `PHASE1-STATUS.md` |
| MFFU account simulator | Foundation built (rules, news calendar, compliance gate) | `MFFU-FOUNDATION.md`, `mffu/` |
| QuantConnect Cloud pipeline (OTE) | Bundle and import built; superseded by the no-OTE rule | `QUANTCONNECT.md`, `qc/` |
| NB-1, ORB-T, cross-market runs | **Results not in the repository** | to recover (§7) |

**Rejected configurations:** every OTE / Fibonacci variant, crypto mean reversion, volatility squeeze and short-side
trend. Add each newly rejected configuration to `research/queue.json` with status `rejected` and its reason. Never
delete one.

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

## 7. Recovery checklist (owner actions; the session cannot do these itself)

1. **On the Windows PC**, commit and push the NB-1 / ORB-T research (code, configs, reports, trade exports, queue) to a
   new branch.
   - Do not commit market data.
   - Check `%USERPROFILE%\AlphaTerminal\research\futures-ote\qc-logs\` and the Cowork session's outputs folder.
2. **Or, in Claude Code's browser pane**, sign in to QuantConnect yourself. Claude can then read the project list and
   the backtest logs and results, read-only.
3. **Trade exports for the simulators:** see `research/README.md`. The required CSV columns are:
   - `entry_time`, `exit_time` (ISO, with time zone);
   - `net_pnl` (USD per trade after costs).

   Optional columns: `gross_pnl`, `costs`, `direction`, `contracts`, `mae`.

## 8. Workflow (durable; resumes after interruption)

- **Queue:** `research/queue.json` (current state) plus `research/journal.jsonl` (append-only history), through
  `python3 -m research.queue …` from `futures-ote/`.
  - Each experiment has a spec hash.
  - A `done` spec is never re-run.
  - A `running` spec found after a crash is reported as `stale`; resume or fail it explicitly.
- **Local analysis:** `research/account.py` (shared account, weekly statistics, bootstrap, prop-rule breaches) and
  `research/drawdown.py` (walk-forward drawdown overlays). They need standard-library Python 3.9+ only.
- **QuantConnect Cloud:** only for bar-level historical backtests. The free tier has no API, so runs are pasted into
  the web IDE and results come back as logs. Import the logs with checks (`qc/qc_import.py` pattern); never re-type
  numbers by hand.
- **Tests:** `python3 -m unittest discover -s tests -p "test_research_*.py"` from `futures-ote/`. The older engine
  tests need Python 3.12 with pandas.
