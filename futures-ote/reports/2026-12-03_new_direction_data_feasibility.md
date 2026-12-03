# New research direction: what the available data can support (2026-12-03)

## Data actually available (free tier; nothing purchased)

| Source | Content | Limits |
|---|---|---|
| QuantConnect US Futures (AlgoSeek), MNQ and other roots (MES, MYM, M2K, MGC, MCL, ...) | 1-minute trade bars, 2019-05 → 2026-09, all sessions | Full 6 years runs in about 4–5 minutes per backtest |
| Same, **tick** resolution | Every trade **and level-1 quotes** (best bid/ask price and **size**). The existing pipeline (`qc/main.py`) already signs trades by the quote rule (aggressor buy/sell volume) and keeps the quote sizes | Compute-heavy. The earlier tick study ran 3 months (2019-07 → 2019-10); a full history needs many split backtests |
| **Not available** | Level-2 depth (order book beyond the best bid/ask), queue positions, order IDs, cancellations | Free tier: no depth data, no Object Store, no API data export; logs ≤ 10 KB per backtest |
| **Licence constraint** | Market data must stay in QuantConnect (terms 2.6). **All feature computation and model fitting must run inside the cloud backtest**; only summary statistics come out | Local Python works only on our own exported trade results |

## Approaches: evidence, data fit, cost hurdle, novelty

**Cost hurdle.** One MNQ round trip costs $1.48 commission + 2 ticks ($1.00) = **~1.25 index points**. Any edge must
beat that per trade.

| Approach | Published evidence | Researchable here? | Cost hurdle | Status vs ledger |
|---|---|---|---|---|
| Order-book imbalance (multi-level OFI) | Cont, Kukanov & Stoikov (2014): OFI explains *contemporaneous* price changes; prediction over seconds | **No**: needs L2 depth | Seconds-horizon moves of a tick or two are below a taker's cost | **Not feasible** |
| Level-1 quote imbalance (best bid/ask size) | Cartea, Donnelly & Jaimungal (2018); Gould & Bonart (2016): predicts the next mid-price move | Yes (tick quotes), on limited windows | Predicts about 1 tick ahead, which is below cost for a taker. Useful only as an **entry-timing feature** | Untested; candidate feature (PRED-2) |
| Aggressive buying/selling (signed volume, CVD) | Chordia & Subrahmanyam (2004); Easley, López de Prado & O'Hara (2012, bulk volume classification) | Yes: tick (exact) or minute (BVC proxy) | Depends on horizon | CVD divergence at levels was **already tested** (ES2, no edge); flow as a general predictor is untested |
| Order-flow acceleration | Practitioner literature; weak academic evidence | Yes (tick / minute) | — | Untested; one feature |
| Liquidity absorption (large volume, little price change) | Kyle-lambda / Amihud-style impact (Amihud 2002) | Proxy from volume ÷ range (minute) | — | Untested; one feature |
| Cross-market lead-lag (ES/NQ/RTY/YM; bonds → equities) | Index-future lead-lag is arbitraged within seconds (Hasbrouck 2003); minute-level evidence is weak | Yes (aux roots) | — | R1 relative strength **rejected**. Only with genuinely new inputs (e.g. ZN) |
| Statistical dislocation (NQ–ES spread reversion) | Pairs-trading literature; small, costly edges in futures | Yes | Two legs, so double cost | Untested; low prior |
| **Volatility forecasting** (HAR-RV) | Corsi (2009); Andersen et al. (2003): volatility **is** predictable, robustly | Yes (minute bars) | Not a direction signal: a **sizing / regime / strategy-selection** input | VS-1 used P&L volatility. Market volatility forecasts are untested |
| Volume anomalies | Gervais, Kaniel & Mingelgrin (2001), the high-volume return premium (daily); intraday evidence is mixed | Yes | — | Untested; feature |
| Short-term prediction with ML | Gu, Kelly & Xiu (2020, monthly cross-section); intraday futures evidence is weak and cost-dominated | Yes, inside the cloud | The model must clear about 1.25 points per trade | **PRED-1** |

## Plan

1. **PRED-1: is there predictive information at all?**
   - Minute features covering returns, volatility, volume anomaly, BVC order flow, VWAP and range position.
   - Label: the 60-minute direction at 30-minute checkpoints.
   - Models: a constant baseline, a momentum baseline, logistic regression and gradient-boosted trees.
   - Expanding walk-forward refit each contract segment, with an embargo; full 2019–2025.
   - Pre-registered: `research/prereg/PRED-1-FEATURE-PREDICTABILITY.md`.
2. **Only if PRED-1 finds information:** PRED-2 adds exact tick order flow and level-1 quote imbalance on split
   windows, as features in the same framework.
3. **Volatility forecast as a regime input:** HAR features are part of PRED-1's set, and their marginal value is
   reported.
