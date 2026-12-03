# ALPHA TERMINAL — What your reference screenshots show vs what the algorithm did (2026-12-01)

Sources: your 10 TradingView screenshots (MNQ1!, 1m / 3m / 15m; Nov 25, Nov 30, Dec 1 2026). These are selected
winning setups: used here to understand your method, NOT as evidence of profitability. Several screenshots show the
same event and are counted once: Nov 25 long (4 views), Nov 30 short-side projections (2 views), Dec 1 (3 views).

## 0. Data availability (important)
QuantConnect's MNQ data ends 2026-09-01, so the algorithm cannot be run on Nov 25 – Dec 1 2026 there. Exact
reconstruction of those days needs 1-minute MNQ data for those dates (e.g. a TradingView chart-data CSV export of
MNQ1! 1m with volume, which your TradingView plan may allow). Until then, the comparison below uses only what is
visible on the screenshots; no entries, stops, fills or timestamps are invented.
TradingView's MNQ1! is a continuous contract in New York time on your charts (the screenshots' axis labels match
the New York session times); QuantConnect uses individual contracts, so prices around rolls can differ slightly.

## 1. STDV projection formula — verified exactly against your numbers (now a unit test)
Formula price(L) = p2 + (p1 − p2) × L, with p1 = TradingView level 1 (first point), p2 = level 0 (second point).
* Dec 1: 1 = 27,140.50, 0 = 27,257.50 → −1 27,374.50, −1.5 27,433.00, −2 27,491.50, −2.25 27,520.75,
  −2.5 27,550.00 — all exact.
* Dec 1 second projection: 1 = 27,044.50, 0 = 27,126.25 → −1 27,208.00, −2.25 27,310.25, −3.5 27,412.50 (exact after
  TradingView's rounding to the 0.25 tick).
* Nov 25 (15m, bearish-drawn leg): 1 ≈ 25,875.50, 0 = 25,636.75 → −1 25,398.00, −2.5 25,040.00 (exact on the tick grid).
Orientation confirmed: the leg is drawn from its origin (1) to the manipulation extreme (0); negative levels extend
beyond the extreme in the manipulation's direction, for both bullish and bearish setups. The algorithm already used
this orientation, so STDV math is NOT the problem.

## 2. What the screenshots reveal about your method (observations, not inventions)
| element | your examples | v1 algorithm | match? |
|---|---|---|---|
| anchor timeframe / leg size | Nov 25: 15m leg ≈ 239 points; Dec 1: legs of 82 and 117 points on 3m/5m | 5m default, legs ≥ 0.75 HTF ATR | partly — your key long used the 15m leg |
| simultaneous projections | Dec 1: two projections at once; the reversal (~27,410–27,433) sits where −1.5 of one leg meets −3.5 of the other | each setup handled independently; confluence between projections not used | **no** |
| reversal level | Nov 25: −2.5 (25,040 — price low ≈ 25,038.5); Dec 1: −1.5 / −3.5 confluence and −2.25 (27,306 high vs 27,310.25) | zone −2..−2.5 only | partly |
| entry | Nov 25: position line at 25,038.50, i.e. AT the −2.5 level (immediate) — the divergence formed afterwards | default waited for a new 1m PD array after the touch | **no** |
| CVD divergence | Nov 25: price makes a HIGHER low while CVD makes a LOWER low (aggressive selling absorbed) | only the regular kind (price lower low, CVD higher low) | **no — opposite pattern** |
| CVD source | TradingView "Cumulative Volume Delta": each 1-minute intrabar's whole volume counted as buying or selling by its direction, reset each anchor period (default 1 day) — an estimate | genuine tick data, buyer/seller inferred from bid/ask per trade | different — see §3 |
| stop | Nov 25: grey risk box below the entry, roughly 140 points deep (≈ 0.6 of the manipulation leg) | 0.1 ATR beyond the newest 1m wick: average 13 points | **no — about 10× tighter** |
| targets | Nov 25: "TP1/BE" near STDV 0 (≈ 25,600–25,637) and "Full TP" near STDV 1 (≈ 25,875–25,900) | STDV 0 / 0.5 / liquidity variants, single target | partly |
| break-even | moved to entry at TP1 (STDV 0 ≈ 60–70% of the way) | 50% of the way to the single target | close, but tied to a different target |

The two most consequential mismatches:
1. **Stops.** v1 averaged 13-point stops; your Nov 25 stop was ~140 points. With 13-point stops, ordinary 1-minute noise
   decides most trades, which matches the Stage A finding that v1 entries behaved like a random walk.
2. **Divergence direction.** Your Nov 25 signal is price higher low + CVD lower low (absorption); v1 looked for the
   opposite. So the CVD tests so far did not test your signal.

## 3. CVD: TradingView vs our tick CVD
TradingView's built-in Cumulative Volume Delta estimates delta from lower-timeframe bars: on intraday charts it uses
1-minute intrabars, counts each intrabar's volume as up or down by its direction, and restarts at each anchor period
(default one day). Our research CVD classifies every trade from tick data against the prevailing bid/ask (quote
rule). They will differ — TradingView's version is a candle estimate. Plan: keep tick CVD as the primary research
method (samples only, due to free-tier limits), and add a clearly labelled replica of TradingView's estimate ("tv")
built from 1-minute bars so YOUR visual signal can be tested on the full 2019–2025 history. Results are always reported
separately and never mixed.

## 4. What I rebuilt (v2 module, `amd/v2.py`, tests 28/28 pass, no OTE)
Pre-registered before any v2 result:
* AMD manipulation leg as before (wick to wick, liquidity sweep, failed breakout); 15m default, 5m variant; all active
  projections considered at once.
* Entry `imm`: limit at the STDV level (−2.5 default; −2, −1.5, −3.5 variants) as soon as the projection is usable.
* Entry `div`: after the zone is touched, a confirmed 1-minute swing back near the first extreme with
  `abs` = price higher/equal low + CVD lower low (your Nov 25 pattern), `reg` = regular, or `any`; CVD from ticks
  (primary) or the TradingView-style estimate (`tv`, labelled).
* Stop: the entry level minus 0.5 × the manipulation leg (0.25 variant), never inside the post-touch extreme.
* Exits: `X` (default) = target STDV 1 with the stop moved to entry once STDV 0 trades (your TP1/BE);
  `S` = target STDV 0; `X0` = target STDV 1 without break-even.
* Unit test with your Dec 1 projection numbers.

## 5. Next runs (queued when the Mac is back online; QuantConnect free node, one at a time)
1. Finish the running one-year tick CVD test (v1 setups) — not duplicated.
2. v2 on 2019–2025 minute data: V (15m, −2.5 immediate, X), V+S, V+X0, V+sl25, V+L-2, V+tf5, V+strict,
   V+div+abs+tv, V+div+reg+tv, V+div+any+tv — train 2019–22 / validation 2023–25, baseline and stress costs.
3. v2 with genuine tick CVD (`V+div+abs`) on a tick sample.
4. The entry-quality event study and the 50-chart audit (already queued) for v1, then the same for v2.
5. False positives: every v2 report includes all setups that looked like your examples but failed (losses, stops),
   not just the winners.
Reports keep: average and median weekly net on the $25,000 account, PF, drawdown, trades per week, large-winner counts.
