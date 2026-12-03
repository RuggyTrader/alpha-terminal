# Futures research tools (local Python, standard library only)

Run every command from `futures-ote/`. It needs Python 3.9+ and installs nothing.

| Tool | Purpose |
|---|---|
| `python3 -m research.queue status` | Durable queue: what is queued, running, stale, done or rejected (`queue.json` + append-only `journal.jsonl`) |
| `python3 -m research.account NB-1=nb1.csv ORB-T=orbt.csv --trailing-dd 2000 --out ../results/shared.json` | Shared-account simulation: weekly statistics over all calendar weeks, profit factor, closed and conservative (MAE) drawdown, weekly correlation, time overlap, maximum concurrent contracts, prop-rule breaches |
| `python3 -m research.drawdown ORB-T=orbt.csv --out ../results/orbt-dd.json` | Pre-registered walk-forward drawdown overlays (`prereg/ORB-T-DRAWDOWN.md`) |
| `python3 -m unittest discover -s tests -p "test_research_*.py"` | Tests |

## Trade export format (the input to both simulators)

One CSV per strategy, one row per round-trip trade:

| Column | Required | Meaning |
|---|---|---|
| `entry_time`, `exit_time` | yes | ISO 8601 **with a UTC offset**, e.g. `2025-03-04T09:42:00-05:00` |
| `net_pnl` | yes | USD after commission and slippage, for the whole trade |
| `gross_pnl`, `costs` | no | So gross and costs can be reported separately |
| `direction` | no | `long` / `short` (used for the same-direction overlap count) |
| `contracts` | no | Default 1 |
| `mae` | no | Most adverse open P&L in USD (≤ 0). Enables the conservative drawdown bound |

**Contents rule.** These are our own trade results, which QuantConnect's terms allow us to export. Do not include bar
prices or volumes.

## Resuming after an interruption

```bash
python3 -m research.queue status    # anything "running" is stale: resume (start ID) or fail it
python3 -m research.queue next
python3 -m research.queue verify    # every done result file still matches its recorded hash
```
