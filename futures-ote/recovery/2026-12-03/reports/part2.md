## Part 2 — Is there an edge before costs? Why do trades lose?

| Measure (Config A, 302 trades) | Value |
|---|---|
| Net after costs | −$2,095.50 (−$6.94/trade) |
| Same run with commission = 0 and slippage = 0 (true pre-cost) | **−$463.00, PF 0.937, −$1.53/trade (−0.77 pt)** · OOS −2.13% |
| Commission paid | $1,510 (302 × $5) |
| Slippage (difference between pre-commission −$585.50 and zero-cost −$463) | ≈ $122 |
| Exit mix | 124 full stops −$7,885.50 (avg −$63.59) · 71 break-even-type exits −$448.50 (−$5.50 each after costs) · 39 small trail exits +$360 · 68 winners ≥ $25 +$5,878.50 |
| How far losers went in our favour before stopping | avg max run-up only $14.94 (≈ 7.5 pts); 35 of 124 reached +10 pts, 13 reached +20 pts |
| Same-bar entry+exit trades | 18 trades, −$488 |
| Touch-only limit fills | 9 trades, +$218.50 (optimistic) |
| P&L by entry hour, NY (worst) | 15:00 −$460 · 04:00 −$416 · 02:00 −$401 · 22:00 −$312 · 08:00 −$274 · 09:00 −$264 |
| P&L by entry hour, NY (best) | 11:00 +$259 · 18:00 +$212 · 13:00 +$175 · 14:00 +$175 · 06:00 +$102 |

**Conclusions**
1. **The entries have negative expectancy even before costs** (−0.77 pt/trade, PF 0.94 at zero cost). Costs then turn a small loss into a large one: commission + slippage (−$1,632.50) are 3.5× the pre-cost loss.
2. **Losers are wrong from the start.** The average stopped-out trade never got more than ~7.5 pts in our favour, so moving break-even or trailing earlier can't rescue them. That's why every BE/trail variant barely changed results.
3. "Break-even" isn't free: each BE exit costs −$5.50, and 71 of them cost −$448.50.
4. Losses cluster in overnight/Asia/London hours and at 15:00 NY; the 11:00–14:00 NY window was mildly positive. With 29 days this is only a hint.
5. The only configuration with a positive pre-commission result of any size was **entry at 0.618** (+$879 before commission on 399 trades = +$2.20/trade, below the $5 commission).

## Part 3 — Separate experiments (each changes ONE thing from Config A; everything else = Config A)

MNQ1! 1m · 1–30 Nov 2026 (27,881–27,891 bars) · 1 contract · $2.50/side + 1 tick · OOS = last week (23–30 Nov), IS = 1–23 Nov.
Weekly buckets: 5 futures weeks (Sun–Fri; the 30 Nov bucket is 1 day). Avg/wk = net ÷ 4.14. Median/wk counts empty weeks as $0.
"Pre-comm." = P&L before commission (still includes slippage).

| # | Experiment | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Trades | Win % | Pre-comm. $ | OOS return (trades) | OOS verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | **Config A (re-checked 3×, identical)** | −2,095.50 | −505.8 | −511.5 | 0.749 | 2,352.00 | 302 | 34.4 | −585.5 | −6.5% (63–64) | Did not survive |
| NC | Config A, zero commission & slippage | −463.00 | −111.8 | −95.5 | 0.937 | 1,334.00 | 302 | 39.4 | −463.0 | −2.13% (64) | Did not survive |
| E1 | OTE entry 0.618 | −1,116.00 | −269.4 | −263.0 | 0.896 | 2,240.00 | 399 | 36.3 | **+879.0** | −2.45% (73) | Survived* |
| E2 | OTE entry 0.705 (= A) | −2,095.50 | −505.8 | −511.5 | 0.749 | 2,352.00 | 302 | 34.4 | −585.5 | −6.54% (64) | Did not survive |
| E3 | OTE entry 0.786 | −1,104.50 | −266.6 | −90.0 | 0.793 | 1,776.50 | 220 | 33.6 | −4.5 | +1.98% (52) | Survived* |
| C1 | Min confluence 1 (= A) | −2,095.50 | −505.8 | −511.5 | 0.749 | 2,352.00 | 302 | 34.4 | −585.5 | −6.5% | Did not survive |
| C2 | Min confluence 2 | −900.50 | −217.4 | −91.0 | 0.725 | 1,041.50 | 134 | 29.1 | −230.5 | −5.21% (29) | Did not survive |
| C3 | Min confluence 3 | −158.50 | −38.3 | −56.5 | 0.790 | 351.00 | 23 | 17.4 | −43.5 | −0.91% (2) | Too few trades |
| P1 | FVG only | −1,286.00 | −310.4 | −215.5 | 0.799 | 1,600.50 | 240 | 35.4 | −86.0 | −3.08% (53) | Did not survive |
| P2 | OB only | −1,174.00 | −283.4 | −101.5 | 0.638 | 1,321.50 | 105 | 26.7 | −649.0 | −6.22% (17) | Did not survive |
| P3 | RB only | −987.50 | −238.4 | −68.5 | 0.669 | 1,061.00 | 118 | 28.0 | −397.5 | −3.40% (25) | Did not survive |
| T1 | TP at 0.5 level | −1,840.00 | −444.1 | −380.5 | 0.737 | 1,995.00 | 319 | 42.0 | −245.0 | −3.86% (64) | Did not survive |
| T2 | TP at 0.25 level (= A) | −2,095.50 | −505.8 | −511.5 | 0.749 | 2,352.00 | 302 | 34.4 | −585.5 | −6.5% | Did not survive |
| T3 | TP at 0.0 (swing extreme) | −1,497.50 | −361.5 | −250.5 | 0.832 | 2,494.00 | 294 | 34.4 | −27.5 | −2.49% (63) | Did not survive |
| T4 | TP −0.27 extension | −2,201.50 | −531.4 | −125.5 | 0.763 | 2,829.00 | 290 | 32.8 | −751.5 | +0.98% (62) | Did not survive |
| T5 | TP −0.62 extension | −1,757.50 | −424.2 | −62.5 | 0.803 | 3,357.00 | 287 | 33.1 | −322.5 | +7.23% (63) | Survived* |
| S1 | Swing length 3 (A = 5) | −1,312.00 | −316.7 | −213.5 | 0.843 | 2,495.00 | 305 | 36.4 | +213.0 | −1.70% (70) | Did not survive |
| S2 | Swing length 8 | −1,315.50 | −317.5 | −247.0 | 0.829 | 1,508.00 | 278 | 33.5 | +74.5 | −4.53% (59) | Did not survive |
| L1 | Min leg 2.5 ATR (A = 3.5) | −3,005.50 | −725.5 | −651.0 | 0.687 | 3,057.50 | 349 | 33.0 | −1,260.5 | −9.45% (76) | Did not survive |
| L2 | Min leg 5.0 ATR | −1,206.50 | −291.2 | −192.0 | 0.770 | 1,236.50 | 168 | 32.7 | −366.5 | −6.93% (43) | Did not survive |
| D1 | OB displacement 0.5 ATR (A = 1.0) | −2,295.50 | −554.1 | −373.0 | 0.742 | 2,562.00 | 318 | 34.3 | −705.5 | −6.76% (65) | Did not survive |
| D2 | OB displacement 1.5 ATR | −1,937.50 | −467.7 | −539.0 | 0.746 | 2,445.50 | 280 | 33.9 | −537.5 | −6.86% (59) | Did not survive |
| F1 | Min FVG 0.3 ATR (A = 0.1) | −2,025.50 | −488.9 | −473.5 | 0.735 | 2,347.00 | 276 | 34.8 | −645.5 | −9.95% (58) | Did not survive |
| R1 | RTH 09:30–16:00 NY + long-only | **+91.00** | +22.0 | 0.0 | 1.081 | 601.00 | 36 | 36.1 | +271.0 | +1.81% (7) | Survived* (t-stat 0.17) |

\*Alpha Charts' "Survived" only means the last week didn't fall apart relative to 1–23 Nov. It does not mean the configuration made money: E1, E3 and T5 still lost overall.

All 21 runs were recorded, none failed. Each run's full input set was read back from the settings panel and confirmed before recording.

## Part 4 — Overfitting check

- **Configurations tried on the same 29 days: 36** (15 in the first session + 21 here), plus 3 identical Config A re-checks.
- **Only 1 of 36 made money**: R1 (RTH + long-only), +$91 on 36 trades, PF 1.08, **t-stat 0.17**. Alpha Charts' own threshold for "not luck" is t ≈ 2. When picking the best of 36 noisy variants, a t-stat of 0.17 is exactly what chance alone produces, so **R1 is not evidence of an edge**. Its median week is $0 (2 up weeks, 2 down, 1 flat).
- Per-week stability: no configuration had more than 2 of 5 positive weeks.
- Every single-parameter change still has negative after-cost expectancy. The "improvements" mostly come from trading less (C3, R1, P2/P3), which cuts commission drag, not from better trades.
- **Recommendation: adopt no new parameters from November.** Treat E1 (0.618 entry), RTH-only and long-only as hypotheses to re-test on longer, unseen data, not as settings.

## Part 5 — Longer free 1-minute futures history

| Option | What's free | Fit for this test | Caveats |
|---|---|---|---|
| **QuantConnect (free plan)** | Cloud backtests on CME futures minute data (NQ, and MNQ since its 2019 launch), unlimited backtests | **Best option.** Real futures minute bars over years, so it would give a true out-of-sample test on 2019–2025 | Needs the Pine logic ported to Python/LEAN. Data can't be downloaded on free (cloud only). Free compute is limited per month |
| Alpha Charts free tier | 1-hour/daily over 2 years; minute bars only for the newest 30 days for strategy runs (chart holds 1m back to 15 Jun 2026 but backtests are capped) | Not usable for a 1-minute strategy beyond 30 days | Prop Ready ($39) would unlock 2 years of 1m — excluded (no purchases) |
| Dukascopy historical export / JForex | Free 1-minute/tick history for the USA Tech 100 index CFD (years) | Proxy only: Nasdaq-100 CFD, not MNQ futures | Different session hours and no futures roll. Usable for a logic check, not for cost-accurate futures results |
| NinjaTrader (free platform) | Historical minute data servers reach back to ~2006 for futures | Possible, but the strategy must be ported to NinjaScript | Futures data access may depend on a connected data feed/brokerage account. Market Replay keeps only ~90 days |
| FirstRate Data / MarketParquet / Barchart | Free samples only (≈1 week) or paid/trial downloads | Not sufficient | Barchart's 1m download needs a Premier trial or paid plan |

**Genuine blocker reached:** within Alpha Charts' free tier the strategy can't see more than the newest 30 days of 1-minute bars, so no further tuning there can be validated. The next step that stays free is porting the strategy to QuantConnect and testing it on years of NQ/MNQ minute data with the same costs. That needs your QuantConnect sign-in.

## What changed in Alpha Charts this session
- Original "OTE + PD Array Strategy (Research)" verified unchanged after all runs (565 lines; BE 0.45, trail 0.05, TP 0.25, minScore 1, costs $2.50 + 1 tick).
- Working copy "(Research) (edited)" now also contains: an `oteLvl` input (default 0.705), the EMA/VWAP filter inputs (default off), a read-only audit block, and the info table hidden. Its settings were reset to Config A and re-verified: −$2,095.50 / 302 trades.
