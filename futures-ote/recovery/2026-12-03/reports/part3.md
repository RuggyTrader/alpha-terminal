# ALPHA TERMINAL — Session 3: longer date ranges on Alpha Charts (30 Nov 2026)
Timeframe kept at 1-minute throughout. No purchases. Configuration A preserved (original saved script untouched; working copy reset to Config A and re-verified: −$2,095.50 / 302 trades).

## 1. Date-range attempts (MNQ1! 1m, free account)

Alpha Charts' period menu offers: Newest 30 days · Last 6 months (Prop Ready) · Last 1 year (Prop Ready) · Last 2 years (Prop Ready) · Custom start/end date. It has **no 3-year or 5-year option**: the site's minute history stops at 2 years even on paid plans.

| Requested range | How attempted | Period actually applied | Bars processed | Script's first bar | Result |
|---|---|---|---|---|---|
| Last 3 months (from 30 Aug 2026) | Custom start date 2026-08-30 | **1 Nov – 30 Nov 2026** (start clamped) | 27,911 | 1 Nov 2026 18:00 NY | Blocked: free tier clamps to newest 30 days |
| Custom 31 Oct 2026 (1 day beyond the limit) | Custom start date | 1 Nov – 30 Nov 2026 (clamped) | 27,911 | 1 Nov 2026 18:00 | Clamp confirmed |
| Custom 10 Nov 2026 (inside the limit) | Custom start date | 10 Nov – 30 Nov 2026 (applied) | — | — | Control: the date control works; only older dates are refused |
| Last 6 months | Preset | 1 Nov – 30 Nov 2026 (unchanged) + Prop Ready upsell ($39) shown | 27,911 | 1 Nov 2026 18:00 | Paywalled — not purchased |
| Last 1 year | Preset | unchanged + upsell | 27,911 | 1 Nov 2026 18:00 | Paywalled — not purchased |
| Last 3 years | — | not offered | — | — | Not available on Alpha Charts at any tier (max 2 years) |
| Last 5 years | — | not offered | — | — | Not available on Alpha Charts at any tier |

Coverage check: the chart itself holds 163,630 one-minute bars (15 Jun 2026 18:00 → 30 Nov 2026), but every strategy run, in the backtest panel and on the chart alike, starts processing at **1 Nov 2026 18:00 NY**. This was confirmed by the audit block's first-processed-bar stamp and by the 27,911-bar count (in-sample 21,475 + out-of-sample 6,436). **The longest free 1-minute period on Alpha Charts is the newest ~30 days.**

## 2. Further improvement on the longest available period (still November)

With nothing older available, the only data never used for selection is future data (December onward). Two pre-registered combinations of the earlier single-factor "best" findings were tested once each:

| # | Configuration | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Trades | Win % | Pre-comm. $ | t-stat | OOS (last week) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | Config A (re-verified twice after page reload) | −2,095.50 | −505.8 | −511.5 | 0.749 | 2,352.00 | 302 | 34.4 | −585.5 | −1.69 | −6.48% (63) Did not survive |
| K1 | Entry 0.618 + RTH 09:30–16:00 + long-only | −336.50 | −81.2 | 0.0 | 0.739 | 669.50 | 41 | 26.8 | −131.5 | −0.64 | +0.59% (7) Survived* |
| K2 | Entry 0.618 + RTH 09:30–16:00, both sides | −912.00 | −220.1 | −78.0 | 0.758 | 1,298.00 | 99 | 33.3 | −417.0 | −0.87 | −6.18% (15) Did not survive |

Weekly buckets (Sun–Fri weeks; empty weeks count as $0): K1 = +7.5 / −61 / −339.5 / +56.5 / 0; K2 = −78 / −291 / +55.5 / −598.5 / 0.
\*"Survived" on 7 trades is meaningless.

**Reading:** putting together the two parts that looked best alone (0.618 entry, RTH + long-only: +$91) produced **worse** results than either part. That's the classic sign that the single-factor "improvements" were noise fitted to November. Total configurations evaluated on these 29 days: **38**. None shows after-cost profitability with t > 1.

## 3. Validation on unseen data — the only honest route left on free Alpha Charts
The 30-day window rolls forward daily. December bars that haven't happened yet are genuinely unseen. Freeze these now, with no further changes:
- **A** — Configuration A (benchmark)
- **R1** — RTH 09:30–16:00 NY + long-only (best single-factor, +$91, t 0.17)
- **E1** — OTE entry 0.618 (only positive pre-commission edge, +$2.20/trade before commission)

Re-run all three unchanged once the newest-30-day window covers only December (on or after ~31 Dec 2026). Any configuration that isn't profitable after costs on December, with t ≥ 2, is rejected. Interim weekly checks are fine for monitoring, but they must not be used to retune.

## 4. If longer 1-minute history is required before then (unchanged from session 2)
Alpha Charts can't provide it for free. The free route to years of real NQ/MNQ minute data is QuantConnect (cloud backtests on CME futures minute data, free plan), which needs a Python port of the strategy and your sign-in.
