# ALPHA TERMINAL — External trading-bot research (2026-12-02, first pass)

SIMULATED research only. No purchases, no Databento, no live execution, no OTE. Ranked by evidence quality and
relevance, not by advertised profit. "Confirmed" = stated in the source; nothing proprietary is guessed.

## 1. Headline
* Every commercial MNQ / NQ prop-firm bot found publishes **vendor-reported or simulated** results with **undisclosed
  entry rules**. None offers broker statements, downloadable trade logs or code that can be reproduced. They cannot be
  validated, only their *disclosed components* can be tested.
* The only strategies with **fully public rules and independent replications** are academic intraday momentum rules
  (opening-range breakout; noise-area momentum). Independent replications show the ORB edge on Nasdaq is roughly
  cost-sized: gross positive, net about zero.
* Both public rule sets are now implemented independently (amd/ext.py) and queued on QuantConnect with the same MNQ cost
  model, 16:10 flat, 1 contract, evaluation simulation and train/validation split as our AMD tests (runs XT-1…XT-4).

## 2. Comparison table

| # | Creator / source | Strategy (as disclosed) | Market / TF | Funded use | Reported results | Evidence quality | Reproducible? | Weaknesses | Useful for ALPHA TERMINAL | Our backtest |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Zarattini & Aziz 2023, SSRN 4416622; independent replication (MQL5 blog 776235) | 5-min ORB: first candle's direction, enter next open, stop other side, 10R target or close | QQQ (paper); NQ CFD (replication) | No | Paper: strong gross; replication on NQ: +0.131R gross, **+0.002R net**, out-of-sample 2021–26 ≤ +0.06R | **High** (paper + independent replication with costs) | **Yes** (rules public) | Edge ≈ round-trip cost; weak years 2015–17 | First-candle direction beats random by ~0.12R (t≈2) — a possible session-bias input | XT-1 queued |
| 2 | Zarattini, Aziz & Barbon 2024, "Beat the Market", SSRN 4824172 | Noise-area intraday momentum, HH:00/HH:30 checks, VWAP/boundary trailing, flat at close | SPY | No | 19.6% / yr net, Sharpe 1.33, −25% max DD (2007–2024, in-sample, assumed frictions) | **Medium-high** (peer-circulated paper, costs modelled, in-sample) | **Yes** | In-sample; vol-targeted sizing; SPY not MNQ | Regime filter (trend day vs noise), VWAP trailing for *extended* trades | XT-3 queued |
| 3 | Luca Girlando (independent project) | ORB 30-min on QQQ / NQ, 1:10 R:R | QQQ, NQ | No | Edge faded after 2021; QQQ version **net loss after costs**; NQ numbers not published | Medium (independent, partial) | Partly | No NQ statistics | Confirms cost sensitivity | — |
| 4 | Power Trading Group — "I Let a Bot Trade My Prop Account for 2 Weeks" (youtube.com/watch?v=_6n6ai6LqP4, 28 Nov 2025) | "Two Hour Trader" framework, AutoPilot Trader (APT); entries "when conditions line up" (undisclosed); 3-contract split: PT1, PT2, runner; max-stop filter; PT1 break-even option (0:50, 4:30, 6:15 in video; update video miUIYdPvBiI 4:56, 15:06, 24:24) | MNQ / NQ / YM / MYM, 2m & 5m | Yes (two evals passed, one payout, 50K account) | $2,850 profit, 77% win rate, 2.73 PF (one account, ~2 weeks); backtest claims $76.5K–$188K, "97.9% profit probability" Monte Carlo | **Low**: seller ($2,500→$5,000/yr licence, Black-Friday promo in video), vendor page says "published results are simulated", undisclosed "proprietary filter" | **No** | 2-week sample; undisclosed rules; sales incentive | Ideas only: morning-session focus (9:15 mark), max-stop filter, partial targets + runner (needs ≥2–3 contracts) | Not testable |
| 5 | Nine30 Trading (whop) | 9:30 ET opening-range breakout on MNQ | MNQ | Yes (claims) | Backtest: PF 1.72, 52% win, $2,089 max DD, 7 of 8 years profitable; "97–98.5%" prop pass estimates | Low (seller backtest) | Partly (ORB family) | Vendor backtest; pass rates on overlapping starts | Consistent with #1: ORB on MNQ at the 9:30 open | Covered by XT-1/XT-2 |
| 6 | QT Nexus (whop, $199/mo) | Undisclosed MNQ algorithm | MNQ | Yes (claims) | +$21,832 on 50K, 75.5% win, 3.0% DD (12 months) | Low (vendor claim) | No | Opaque | — | — |
| 7 | Breakaway Bot (QuantCrawler partner) | Undisclosed; 8,715 settings scored | MNQ, MES, MGC | Yes (claims) | Partner-reported; **no commissions, no slippage**, $200 risk / up to 50 contracts | Low (stated as unverified; costless) | No | Massive setting search + no costs = overfitting risk | Cautionary example | — |
| 8 | Automated Trading Strategies (Substack) | AI-generated strategies (paywalled rules) | NQ / MNQ | Planned | Forward test: one strategy +$31K in 24 days; others underperformed backtests; "high Max MAE" breaches daily limits | Medium-low (forward test shown, rules paywalled) | No | Paywall; short forward tests | Lesson: most backtests failed forward; MAE matters for prop rules | — |
| 9 | ICT-style bots (e.g. "Apex bot", BPR + FVG, killzones) | FVG / BPR entries in London / NY killzones, "ML filtered" | MNQ | Claims | Win-rate marketing only | Low | No | No data | Already part of our PD-array tests (no edge found so far) | — |

## 3. What the evidence says about the requested components
* **Opening-range breakout / session-open bias**: the best-documented intraday effect on Nasdaq, but independent work puts
  the net edge near zero after realistic costs. MNQ's cost per point is higher than NQ's, so expect worse, not better.
* **Liquidity sweeps, AMD, STDV, FVG / IFVG / OB / RB, CVD divergence**: no independent, reproducible public evidence was
  found for any automated version; every bot claiming them is a closed product with vendor results. Our own tests agree:
  no stop / target / CVD variant produced reliable expectancy.
* **VWAP and noise-area regime detection**: public, cost-tested, long sample (SPY). The most promising *external*
  component for our extended model: it trades only on days where price leaves the normal intraday range and trails with
  VWAP, which is exactly the "large distribution day" we want to capture.
* **Multiple targets + runner** (PTG): needs 2–3 contracts per trade. Within the Builder 25k limits (20 micros, $1,000
  max loss) a 27-point stop allows about 3 MNQ at ~$160 risk, so a 3-contract split is feasible *only after* positive
  per-contract expectancy is shown. Not tested yet (your rule: no size increase to manufacture results).
* **Prop-firm risk geometry**: several sources stress daily loss halts and MAE versus the daily limit. Our evaluation
  simulator already models the Builder $600 soft daily limit and the EOD trailing $1,000 limit.

## 4. Queued independent tests (QuantConnect, MNQ 2019-05 → 2025-08, 1 contract, $0.74/side + 1 tick, 16:10 flat)
| Run | Strategies | Purpose |
|---|---|---|
| XT-1 | ORB 5 / 15 / 30 min (paper rules, 10R or close) | Reproduce the published ORB on MNQ with our costs |
| XT-2 | Classic range breakout 15m 2R, 30m 2R, 30m 10R | The common "bot" version of ORB (Nine30 / ORB Pro family) |
| XT-3 | Noise-area momentum; same with an intrabar protective stop | Candidate for the extended / large-winner model |
| XT-4 | ORB5 and noise at stress costs ($1.50 / side + 2 ticks) | Cost sensitivity |

Acceptance (pre-registered): positive net expectancy in the 2019–2022 train period AND the 2023–2025 validation period,
weekly t ≥ 2 on the full period, PF ≥ 1.2, survives stress costs. Anything weaker is reported as "no reliable edge".
If one passes, the next step is a *combination* test with the AMD confluence scalp (shared account, one position).

## 5. Limitations
* YouTube transcripts could not be retrieved automatically; video facts above come from titles, descriptions and
  timestamps the creators published, plus their product pages.
* Commercial claims were not purchased or verified (your no-purchase rule).
* This is a first pass; more creators can be added, but without public rules or trade logs they cannot be validated.

Sources: Power Trading Group video description (youtube.com/watch?v=_6n6ai6LqP4) and update video (youtube.com/watch?v=miUIYdPvBiI).

## 6. Noise-area intraday momentum — sources compared with our implementation (2026-12-02, 17:30 UTC)

Sources read: Chuk (2026) "Noise-band Intraday Momentum in Nasdaq-100 Futures" (SSRN 7609644; full text via the
academia.edu copy, SSRN blocked automated access); the original authors' published Python (concretumgroup.com); Sheimy Paz Serpa's
replication (SSRN 7290621) through its GitHub implementation (github.com/PazSheimy/spy-intraday-momentum-oos; IQFeed data,
licensed and not redistributed); EdgeLab's NQ long/short split (edgelabtrading.com, a publisher with lead-generation
intent). José Enrique Delgado's separate replication (SSRN 7323419) could not be opened (SSRN bot-verification page);
its findings are NOT included yet. (Correction 2026-12-02 13:20: these are two separate studies, as verified by the user.)

### 6.1 Rule-by-rule differences
| Element | Original paper (prose) | Authors' published code | Chuk 2026, frozen NQ rule | Our X:NOISE (XT-3) | New faithful versions (XT-5 / XT-6) |
|---|---|---|---|---|---|
| Noise σ | 14-session mean of \|P_t/O − 1\| per minute of day | same, rolling 14 (min 13), lagged one day | same, recomputed per minute | same (14 prior sessions) | same |
| Bands | max/min(open, prior close) × (1 ± σ) | same, prior close dividend-adjusted, multiplier 1 | same | same | same |
| Entry check | HH:00 / HH:30 | every 30 minutes from the open | :00 / :30 only, 10:00–15:30 | :00 / :30, 10:00–15:30 | same as each source |
| Entry confirmation | break of band | close beyond band **and** beyond VWAP | close beyond band **and** beyond VWAP | band only (**difference**) | VWAP side required (CHUK, NOISE:V) |
| Fill | next bar | next bar | next bar open | next bar open | next bar open |
| Exit / trailing | trail at max(band, VWAP) | signal off at a check (no trailing level, no intrabar stop) | **resting stop** at band or VWAP (closer), recomputed every 5 min, active next bar, intrabar fills | exit only at a check when the close is back through max(band, VWAP) (**difference**); NOISE:S adds an intrabar stop updated only every 30 min | CHUK: resting stop, 5-min updates, intrabar; NOISE:V: code version |
| Flat | 16:00 | session end | 15:55 | 15:59 | CHUK 15:55 |
| Sizing | 2% vol target, ≤4× | same | **1 MNQ fixed** | 1 MNQ | 1 MNQ |
| Extras | — | gap > 2% mean-reversion overlay at the open | conflict lock with ORB rule | — | not modelled |
| Bars | 1-min SPY | 1-min SPY (Alpaca 2018–2024) | 5-min NQ (from 1-min Databento) | 1-min MNQ (QuantConnect) | 1-min MNQ, stop moved on 5-min boundaries |
| Costs | commission + slippage (SPY) | $0.0035/share, no slippage | $2 round trip, no slippage; stress: +1 point on stop fills | $0.74/side + 1 tick on entry and exit | @C = $2 RT; @P = +1 point stops; @B = ours |

### 6.2 Published results and deterioration
| Source | Period | Result | Out-of-sample / later data |
|---|---|---|---|
| Original paper (SPY) | 2007–2024 | 19.6%/yr net, Sharpe 1.33, −25% max DD | — |
| Paz Serpa replication (SSRN 7290621; GitHub, IQFeed) | 2015–2024 in-sample | 19.8%/yr, Sharpe 1.34, −26.2% DD (faithful) | May 2024–Mar 2026: **4.8%/yr, Sharpe 0.39**, decline significant (p < 0.001); below buy-and-hold |
| Chuk 2026 (1 MNQ) | 2020–Jul 2026 | **+$10.26 / trading day** (95% CI +$3.27 to +$17.25), Sharpe 1.14, max DD $2,458; by year/day: 2020 +$0.20, 2021 +$7.99, 2022 +$18.83, 2023 +$14.15, 2024 +$13.85, 2025 +$3.38, 2026H1 +$16.23 | All in-sample; one of 2 survivors of **144 pre-registered tests**; 2014–2019 "flat"; +1 point stop slippage removes 22%; lag + slippage → +$7.39/day (2024–26: +$5.87); 95th-pct 3-year drawdown $3,406–$4,081 → author says a $150k account is needed for 1 MNQ |
| EdgeLab (NQ 2010–2026) | 2010–2017 IS / 2018–2026 OOS | long-only Sharpe 0.90 / 0.68; short-only −0.21 / 1.22 | short side only works out-of-sample (2018, 2022 selloffs); author trusts long side only |

### 6.3 What this means for a $25k evaluation (before our own test)
* +$10.26 per trading day ≈ **+$51 per week** per MNQ — far below the $250–$3,000 weekly benchmarks, and Chuk's own
  stressed figure for 2024–26 is about $29 per week.
* Chuk's bootstrapped 3-year drawdown (median ~$1.9k, 95th pct $3.4–4.1k) is larger than the 25k evaluation's **$1,000**
  trailing limit; at 1 MNQ the rule should be expected to breach many 25k evaluations. Our evaluation simulator will
  measure this directly.
* Large winners: a trend day of 1.5–2% on NQ (~300–400 points) is worth $600–$800 on 1 MNQ; $1,000+ winners need ≥ 500
  points or more contracts.

### 6.4 Queued (after XT-1…XT-4, no existing run touched)
| Run | Items | Window | Purpose |
|---|---|---|---|
| XT-5 | X:CHUK@C, X:CHUK@P, X:CHUK@B | 2020-01-01 → 2025-08-29 | Independent reproduction of Chuk's frozen rule at his costs, his stress, and our costs. 2025-09 onward is excluded because our runner keeps it sealed for AMD; note it was already inspected in earlier ALPHA research (OTE / lab), so it is unused for this strategy but NOT a globally untouched holdout |
| XT-6 | X:NOISE:V@C, X:NOISE@C, X:NOISE:S@C | same | Attribution: authors' code vs paper prose vs our protective variant, all at the paper's costs |

Reproduction criterion (pre-registered): per-day net within Chuk's 95% interval (+$3.27 to +$17.25) on the common years,
same sign in each year 2021–2024, and similar trade count (~1.35 trades/session on ~60% of sessions).
Acceptance (corrected 2026-12-02 13:20): for runs starting in January 2020 the comparison periods are **2020–2022 (train)
and 2023-01 → 2025-08 (validation)** — a 2020 start cannot show anything about 2019; XT-1…XT-4 cover 2019-05 → 2022 as train.
Both periods positive, full-period weekly t ≥ 2, PF ≥ 1.2, positive at stress costs, AND drawdown / breach rate compatible
with the 25k evaluation ($1,000 trailing limit). A standalone rule failing the drawdown test is not adopted even if
profitable; its components may still be tested as AMD context (section 7).

## 7. Next batch (after XT-1…XT-6 and the queued audit runs finish) — noise area as AMD context
Each hypothesis is tested alone against the unchanged AMD candidates (scalp V+tfB+cf+S; extended V+tfB+cf+X), measured
at setup time with information available then (σ from the prior 14 sessions, VWAP from 09:30 to the decision bar):
| H | Component | Test |
|---|---|---|
| H1 | Price inside vs outside the noise band | Split AMD trades by band state; filter "outside only" and "inside only" |
| H2 | VWAP alignment | Keep only setups whose direction agrees with price vs session VWAP |
| H3 | Band expansion | Distance beyond the band in σ units: does it separate scalp-type from extended-type outcomes (MFE ≥ 3R)? |
| H4 | Volatility-scaled targets | Extended target sized by σ (e.g. 1–2 × band width) vs structural target |
| H5 | Resting VWAP / band stop | Replace the extended model's trailing with the Chuk-style 5-minute resting stop |
Overnight (non-RTH) AMD setups have no noise band; they are reported separately, not dropped silently.

## 8. RESULTS — XT-1 / XT-2 opening-range strategies on MNQ (QuantConnect, 2019-05-07 → 2025-08-31, 330 weeks)
1 MNQ, $0.74/side + 1 tick on market entries and stop / end-of-day exits, stop entries need a trade-through, adverse-first
inside a bar, flat 15:59. No-trade weeks count as 0. Train = 2019-05 → 2022-12, validation = 2023-01 → 2025-08.

| Strategy | Trades | /wk | Avg / week | Median / week | % of $25k / wk | PF | Win % | Max DD | Stop (pts) | Avg win / loss | Gross / net exp. per trade | Train /wk (t) | Val /wk (t) | Full t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ORB5 (paper rule, 10R / close) | 1,570 | 4.76 | **+$25.39** | +$12.83 | +0.10% | 1.09 | 23.6 | $3,450 | 38.9 | $271 / −$77 | $6.82 / $5.34 | +$25.97 (1.01) | +$24.58 (0.75) | 1.25 |
| ORB15 (direction of first 15m candle) | 1,568 | 4.75 | **+$50.16** | −$0.91 | +0.20% | 1.15 | 31.8 | $7,483 | 57.9 | $260 / −$106 | $12.04 / $10.56 | +$2.02 (0.07) | +$116.31 (2.72) | 1.98 |
| ORB30 (direction of first 30m candle) | 1,569 | 4.75 | **+$48.60** | +$14.10 | +0.19% | 1.13 | 37.7 | $4,786 | 74.2 | $229 / −$122 | $11.70 / $10.22 | +$16.81 (0.57) | +$92.29 (2.06) | 1.91 |
| Breakout of 15m range, 2× range target | 1,574 | 4.77 | **+$40.28** | +$15.35 | +0.16% | 1.10 | 42.1 | $4,772 | 76.3 | $213 / −$141 | $9.92 / $8.44 | +$15.38 (0.52) | +$74.49 (1.81) | 1.66 |
| Breakout of 30m range, 2× range target | 1,568 | 4.75 | **+$44.35** | +$48.85 | +0.18% | 1.11 | 47.2 | $6,432 | 98.6 | $197 / −$159 | $10.81 / $9.33 | +$13.62 (0.42) | +$86.58 (2.12) | 1.75 |
| Breakout of 30m range, 10× target (≈ hold to close) | 1,568 | 4.75 | **+$54.22** | **+$52.33** | +0.22% | 1.14 | 46.2 | $6,387 | 98.6 | $207 / −$157 | $12.89 / $11.41 | +$19.43 (0.58) | +$102.03 (2.14) | 1.94 |

By year (ORBB30:10): 2019 +$18, **2020 −$4,818**, 2021 +$1,875, 2022 +$6,637, 2023 +$3,969, 2024 +$6,098, 2025 (to Aug) +$4,115.
Every ORB variant lost in 2020 (−$1,143 to −$4,980) and was positive 2021–2024; ORB5 also lost in 2023.

Large winners (1 contract): ORB15 3 trades ≥ $1,000 incl. **$3,398** (2025-04-09, tariff-pause rally, 10R target);
ORB30 $3,647 same day; ORBB30:10 $3,434 same day; next largest $1,100–$1,550 (2022-02-24, 2022-10-13, 2025-02-27).
Roughly 1 trade per year ≥ $1,000 and ~1 per month ≥ $500; the single April-2025 day supplies $3.4k of the totals.

Long vs short: longs earned more in every variant (e.g. ORB15 longs +$13,949 / shorts +$2,603; ORBB30:10 +$10,033 / +$7,860).

Exits: most profit comes from holding to the close (ORBB30:10: end-of-day exits +$132,906 vs stops −$115,012). Fixed 2×
targets cut the large-day payoff (ORBB30:2 vs :10 — same entries, −$9.87/week).

Simulated MFFU 25k evaluations (1 contract, weekly starts, 60-day horizon):
| Strategy | Builder pass / breach (strict) | Builder pass / breach (EOD) | Rapid pass / breach | Median days to pass |
|---|---|---|---|---|
| ORB5 | 14.0% / 39.3% | 14.3% / 36.8% | 8.1% / 54.2% | 38 |
| ORB15 | 20.9% / 44.5% | 21.8% / 38.0% | 16.5% / 53.6% | 25 |
| ORB30 | 16.5% / 42.1% | 17.1% / 36.4% | 11.8% / 57.9% | 32 |
| ORBB15:2 | 13.7% / 45.5% | 13.7% / 43.6% | 12.1% / 50.2% | 28.5 |
| ORBB30:2 | 23.1% / 43.0% | 26.5% / 35.5% | 18.7% / 57.6% | 29.5 |
| ORBB30:10 | 20.6% / 46.7% | 24.3% / 38.3% | 15.3% / 61.4% | 25 |

### 8.1 Verdict on XT-1 / XT-2
* **Clearly better than every AMD configuration** (AMD best +$16.90/week, PF 1.14): ORB earns +$25 to +$54 per week on the
  same costs, with real large winners. Preserved as an **independent candidate** (not combined with AMD).
* **Does not pass the pre-registered acceptance rule**: full-period t 1.25–1.98 (< 2), PF 1.09–1.15 (< 1.2), and the
  2019–2022 train half is ≈ flat (t ≤ 1.0) because of 2020. The edge is concentrated in 2021–2025 — the same "behaviour
  changed around 2020" pattern Chuk (2026) reports for NQ, and the 2023–25 validation t ≥ 2 in four of six variants.
  Six variants were tested, so these t-values are not multiple-testing adjusted.
* **Unsuitable for the $25k evaluation as is**: drawdowns of $3.4k–$7.5k on one contract against a $1,000 trailing
  limit; 36–47% of Builder starts breach and only 14–27% pass. Cause: wide range-based stops (39–99 points = $78–$197 per
  loss) and 10–18-trade losing streaks. Position size will not be increased to "fix" this.
* Next (cause, not parameter search): (a) why 2020 failed — volatility regime / stop width; (b) whether a pre-entry risk
  cap (skip days whose range-based stop exceeds a fixed $ budget) brings breach risk inside the 25k rules without
  destroying the long-tail payoff; (c) whether the noise-area context (section 7, H1–H3) separates the profitable ORB
  days. These are new hypotheses and will be tested on the 2019–2022 train half first.

## 9. RESULTS — noise-area intraday momentum on MNQ (XT-3, XT-4, XT-5)
Same cost model; no-trade weeks count as 0. XT-3/XT-4: 2019-05-07 → 2025-08-31 (330 weeks; train 2019-05 → 2022, validation
2023 → 2025-08). XT-5: 2020-01-01 → 2025-08-29 sample window (the platform drops the year / train-validation breakdown for
sample windows, so XT-7 re-runs it over the full development period to supply them).

| Strategy | Costs | Trades | Avg / week | Median / week | PF | Win % | Max DD | Stop (pts) | Avg win / loss | Gross / net exp. | $ / trading day | Train /wk (t) | Val /wk (t) | Full t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Ours (paper prose: band only, exit at :00/:30 checks) | base | 1,193 | **+$54.51** | $0 | **1.32** | 41.3 | **$1,784** | 30.7 | $151 / −$81 | $16.56 / $15.08 | +$13.31 | +$37.00 (2.47) | +$78.57 (2.60) | **3.54** |
| Ours | stress ($1.50 + 2 ticks) | 1,193 | +$45.40 | $0 | 1.26 | 40.4 | $1,890 | 30.9 | $152 / −$82 | $15.56 / $12.56 | +$11.08 | +$27.85 (1.86) | +$69.53 (2.30) | 2.95 |
| Ours + intrabar band stop (30-min updates) | base | 1,743 | +$39.08 | $0 | 1.26 | 27.1 | $1,941 | 30.3 | $133 / −$39 | $8.88 / $7.40 | +$9.54 | +$39.67 (2.53) | +$38.26 (1.76) | 3.04 |
| **Chuk (2026) frozen rule** (VWAP-confirmed entry, resting 5-min stop, flat 15:55) | paper ($2 RT) | 1,660 | **+$52.65** | $0 | **1.35** | 26.1 | **$1,968** | 27.2 | $138 / −$36 | $11.39 / $9.39 | **+$12.72** | (XT-7) | (XT-7) | **3.93** |
| Chuk frozen rule | paper + 1 pt stop slippage | 1,660 | +$30.21 | $0 | 1.18 | 24.9 | $2,312 | 28.2 | $140 / −$39 | $7.39 / $5.39 | +$7.30 | (XT-8) | (XT-8) | 2.24 |
| Chuk frozen rule | ours (base) | 1,660 | +$49.95 | $0 | 1.33 | 26.0 | $2,004 | 27.5 | $138 / −$36 | $10.39 / $8.91 | +$12.07 | (XT-7) | (XT-7) | 3.72 |
| ORB5 | stress | 1,555 | +$14.02 | +$1.50 | 1.05 | 23.8 | $4,448 | 39.4 | $269 / −$80 | $5.98 / $2.98 | +$2.94 | +$14.80 (0.58) | +$12.96 (0.39) | 0.69 |

By year, ours @ base: 2019 (May–Dec) −$236, 2020 +$1,869, 2021 +$980, 2022 +$4,454, 2023 +$3,041, 2024 +$4,393, 2025 (to Aug) +$3,487.
Long vs short (ours): longs +$12,986 (605 trades), shorts +$5,003 (588) — both positive, longs stronger (EdgeLab found the same).

### 9.1 Reproduction of Chuk (2026)
| Measure | Chuk (2020 → Jul 2026, 5-min bars) | Ours (2020 → Aug 2025, 1-min bars) |
|---|---|---|
| Net $ per trading day, paper costs | +$10.26 (95% CI +$3.27 to +$17.25) | **+$12.72** (inside the interval) |
| With +1 point stop slippage | +$7.98 | **+$7.30** |
| Trades per session | 1.35 | **1.36** (1,660 / 1,225) |
| Max drawdown (1 MNQ) | $2,458 | $1,968 |
**Reproduced** on independent data (QuantConnect / AlgoSeek vs his Databento), within his interval, with matching trade
frequency and stress sensitivity. Our window lacks his Sep 2025 – Jul 2026 data (2025 was his weakest full year).

### 9.2 Acceptance (pre-registered) — first candidate to pass
Ours @ base: train AND validation positive (t 2.47 / 2.60), full t 3.54, PF 1.32 ≥ 1.2, still positive at stress
(PF 1.26, t 2.95). Removing its single largest trade (+$3,629 on 2025-04-09) leaves about +$43.5 / week. About 10
external configurations were tested; t 3.5 survives a Bonferroni correction for that number (p ≈ 0.004).
**Preserved as independent candidate NB-1 (noise-band intraday momentum, 1 MNQ).** Not combined with AMD.

### 9.3 Fit to the $25k evaluation (1 contract)
| Strategy | Builder pass / breach (strict) | Builder pass / breach (EOD) | Rapid pass / breach | Median days to pass |
|---|---|---|---|---|
| Ours @ base | 8.4% / 10.3% | 8.7% / **1.6%** | 8.4% / 22.4% | 49 |
| Chuk @ base | 11.5% / 6.6% | 11.5% / 6.6% | 7.3% / 17.8% | 45 |
| Chuk @ paper costs | 11.9% / 6.3% | 11.9% / 4.9% | 7.7% / 17.5% | 45 |
Drawdown ($1.8–2.0k) is above the $1,000 trailing limit, but losses are small and spread out, so breach risk is low;
the problem is speed: about +$50/week means ~30 weeks to make $1,500, so ~90% of 60-day evaluations simply end open.
Positive expectancy is now established for this candidate, so a sizing study is justified: XT-7 reports the same
evaluation replay at 2, 3 and 5 contracts (within the 20-micro / 30-micro limits, no change to any rule).

### 9.4 Differences that mattered
* Our simplified version (exit only at :00/:30 checks) and Chuk's (resting 5-minute stop, VWAP-confirmed entries) earn
  about the same per week; Chuk's cuts the average loss from $81 to $36 and wins less often (26% vs 41%) — a different
  profile, same expectancy. Adding an intrabar stop that only moves every 30 minutes to ours is worse (+$39 vs +$55).
* Large winners come from holding to the close on trend days (end-of-day exits +$64.6k vs trailing exits −$46.0k in ours).
* The ORB family's weakness (2020 losses, wide stops) is absent here: noise-band trades start later (10:00+), only on
  days that already moved beyond normal range, and use a much tighter, moving exit.

## 10. RESULTS — XT-6 / XT-7 / XT-8 (collected 2026-12-02 ~17:55 UTC)

All 1 MNQ unless stated. Dev period 2019-07 → 2025-08 (330 weeks) except XT-6 (2020-01 → 2025-08, 296 weeks).
Eval columns = % of weekly-start MFFU 25k simulations, 60-day research horizon: pass / breach (rest = still open).

| Run | Config | Weekly avg | Weekly median | PF | Max DD | Trades | t (weekly) | Train 2019-22 wk (t) | Val 2023-25/08 wk (t) | Builder strict | Builder EOD | Rapid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| XT-7 | **NB-1 = X:NOISE@B (frozen)** | **+$54.51** | $0 | 1.32 | $1,784 | 1,193 | 3.54 | +$37.00 (2.47) | +$78.57 (2.60) | 8.4 / 10.3 | 8.7 / 1.6 | 8.4 / 22.4 |
| XT-8 | NB-1 stress @P (+4 ticks stop slip) | +$41.79 | $0 | 1.23 | $1,932 | 1,193 | 2.71 | +$24.21 (1.61) | +$65.94 (2.19) | 4.0 / 12.1 | 4.4 / 5.6 | 4.0 / 26.2 |
| XT-8 | X:NOISE:V@B (authors' code: signal exit, no trailing stop) | +$58.57 | $0 | 1.35 | $1,807 | 1,153 | 3.75 | +$41.74 (2.82) | +$81.71 (2.64) | 8.4 / 9.0 | 10.3 / 1.2 | 7.2 / 19.9 |
| XT-7 | X:CHUK@B (Chuk rules, our costs) | +$44.15 | $0 | 1.31 | $2,004 | 1,832 | 3.63 | +$42.38 (2.86) | +$46.57 (2.26) | 10.3 / 6.2 | 10.3 / 6.2 | 6.5 / 16.2 |
| XT-7 | X:CHUK@C (Chuk's cost model) | +$46.81 | $0 | 1.34 | $1,968 | 1,832 | 3.85 | +$45.05 (3.05) | +$49.23 (2.40) | 10.6 / 5.9 | 10.6 / 4.4 | 6.9 / 15.9 |
| XT-8 | X:CHUK@P (stress) | +$24.60 | $0 | 1.16 | $2,312 | 1,832 | 2.01 | +$22.81 (1.53) | +$27.07 (1.30) | 4.7 / 10.0 | 4.7 / 10.0 | 3.7 / 19.6 |
| XT-6 | X:NOISE@C (2020-01 start) | +$62.63 | $2 | 1.34 | $1,764 | 1,073 | 3.68 | — | — | 9.4 / 11.2 | 9.8 / 1.7 | 9.4 / 24.1 |
| XT-6 | X:NOISE:V@C | +$67.20 | $3.75 | 1.38 | $1,789 | 1,041 | 3.90 | — | — | 10.1 / 9.8 | 12.2 / 1.4 | 8.7 / 21.7 |
| XT-6 | X:NOISE:S@C (protective stop variant) | +$47.16 | $0 | 1.30 | $1,912 | 1,563 | 3.32 | — | — | 9.4 / 9.8 | 9.4 / 8.0 | 8.0 / 18.5 |

Per-year net (1 MNQ):
- NB-1 @B: 2019 −$236 · 2020 +$1,869 · 2021 +$980 · 2022 +$4,454 · 2023 +$3,041 · 2024 +$4,393 · 2025 (to Aug) +$3,487
- NOISE:V @B: 2019 −$265 · 2020 +$2,290 · 2021 +$1,401 · 2022 +$4,546 · 2023 +$3,332 · 2024 +$4,274 · 2025 +$3,751
- CHUK @B: 2019 −$358 · 2020 +$1,206 · 2021 +$1,912 · 2022 +$5,335 · 2023 +$2,843 · 2024 +$3,330 · 2025 +$301
- CHUK @P: 2019 −$925 · 2025 −$407 (other years positive)

Winner frequency (1 MNQ, whole period): NB-1 ≥$250: 96 · ≥$500: 21 · ≥$1k: 1 · ≥$2k: 1 · ≥$3k: 1 (the 2025-04-09 tariff-pause day, $3,629).
CHUK ≥$250: 71 · ≥$500: 15 · ≥$1k: 1. Worst losing streak: NB-1 11, CHUK 18 (29 under stress costs).

### Fixed contract scaling (XT-7 evk; same weekly start dates; pass / breach %)
| Candidate | Plan | 1 MNQ | 2 MNQ | 3 MNQ | 5 MNQ |
|---|---|---|---|---|---|
| NB-1 | Builder strict | 8.4 / 10.3 | 25.9 / 42.7 | 28.3 / 62.9 | 31.8 / 67.9 |
| NB-1 | Builder EOD | 8.7 / 1.6 | 28.7 / 34.9 | 37.1 / 47.4 | 39.6 / 58.6 |
| NB-1 | Rapid | 8.4 / 22.4 | 16.2 / 67.0 | 10.0 / 84.7 | 3.1 / 96.9 |
| CHUK | Builder strict | 10.3 / 6.2 | 23.4 / 30.5 | 36.1 / 48.0 | 39.6 / 55.5 |
| CHUK | Builder EOD | 10.3 / 6.2 | 27.1 / 22.7 | 42.4 / 37.4 | 49.5 / 45.5 |
| CHUK | Rapid | 6.5 / 16.2 | 14.0 / 57.0 | 8.4 / 81.6 | 2.8 / 94.7 |

Reading: at 1 MNQ almost every 60-day attempt simply runs out of time (≈80–90% "open") because +$55/week needs ~27 weeks to
make $1,500. Scaling up converts "open" into both passes and breaches, but breaches grow faster than passes in every plan
except Builder EOD at 2–3 contracts, where it is roughly even. On Rapid (intraday trailing from unrealised peak) larger size is
strictly worse. Fixed scaling does not create an edge; it only trades time for breach risk. Risk-constrained dynamic sizing
(NB-SZ1/2, queued) is the next test.

### Rule checks
- 60-day deadline: NOT a provider rule. MFFU evaluations have no fixed time limit (monthly renewal). 60 days is our
  research horizon only; NB-SZ runs also report a 365-day horizon on identical start dates.
- Nominal vs available risk: the account is "$25k" nominally, but the usable loss allowance is the $1,000 maximum loss
  limit (trailing, locking at +$100), plus the $600 soft daily limit on Builder. All sizing is computed from the
  remaining allowance (balance − floor), never from $25k.

### Status of candidates
- NB-1 (X:NOISE@B) remains frozen and the first candidate to pass the acceptance windows. Stress costs keep it positive
  (t 2.71) but the 2019–2022 train half falls to t 1.61 under stress: the edge is cost-sensitive.
- NOISE:V (authors' code) is slightly better than NB-1 on every metric. It is NOT adopted: it was selected after seeing
  NB-1's results, so it counts as one more trial in the multiple-testing ledger. It is kept as a documented variant.
- CHUK reproduces Chuk (2025) on MNQ but 2025 is weak (+$301 at our costs, −$407 stressed).

## 11. RESULTS — H1–H5 noise-band context applied to the AMD models (CTX-1…6, collected 2026-12-02 19:52 UTC)
Dev period 2019-07 → 2025-08 (330 weeks), 1 MNQ, costs B. Context measured at the order bar (causal). Baselines unchanged.
Eval = 60-day Builder strict pass / breach %.

| Run | Config | Weekly avg | Weekly median | PF | Max DD | Trades | t | Train wk (t) | Val wk (t) | Builder strict |
|---|---|---|---|---|---|---|---|---|---|---|
| CTX-1 | Scalp V+tfB+cf+S (control) | +$16.90 | −$22.71 | 1.14 | $3,259 | 1,075 | 1.16 | +$5.32 (0.40) | +$32.82 (1.11) | 5.9 / 8.7 |
| CTX-1 | Extended V+tfB+cf+X (control) | −$0.98 | −$27.20 | 0.99 | $4,048 | 1,090 | −0.11 | −$3.11 | +$1.94 | 0 / 8.1 |
| CTX-2 | H1 scalp, outside band only (nbO) | +$0.69 | $0 | 1.20 | $535 | 23 | 0.33 | −$1.23 | +$3.34 | 0 / 0 |
| CTX-2 | H1 scalp, inside band only (nbI) | −$6.95 | $0 | 0.56 | $2,542 | 111 | −2.26 | −$4.49 (−1.27) | −$10.34 (−1.90) | 0 / 0 |
| CTX-3 | H1 extended, outside only | +$0.67 | $0 | 1.22 | $535 | 22 | 0.34 | −$0.57 | +$2.37 | 0 / 0 |
| CTX-3 | H1 extended, inside only | −$5.69 | $0 | 0.56 | $2,215 | 112 | −2.24 | −$5.54 (−2.05) | −$5.89 (−1.24) | 0 / 0 |
| CTX-4 | H2 scalp, VWAP-aligned only (nbV) | −$3.22 | $0 | 0.51 | $1,181 | 44 | −1.28 | +$0.54 | −$8.39 | 0 / 0 |
| CTX-4 | H2 extended, VWAP-aligned only | −$3.26 | $0 | 0.36 | $1,220 | 44 | −1.81 | −$1.17 | −$6.12 | 0 / 0 |
| CTX-5 | H4 extended, target 1σ (tsg1) | +$0.62 | $0 | 1.05 | $1,147 | 139 | 0.17 | −$2.91 | +$5.47 | 0 / 0 |
| CTX-5 | H4 extended, target 2σ (tsg2) | +$1.34 | $0 | 1.09 | $1,363 | 139 | 0.39 | −$2.16 | +$6.15 | 0 / 0 |
| CTX-6 | H5 extended + resting band/VWAP stop (trN) | +$2.65 | −$19.21 | 1.03 | $3,186 | 1,094 | 0.28 | −$3.85 | +$11.58 | 2.8 / 2.8 |
| CTX-6 | H5 scalp + resting band/VWAP stop | +$15.52 | −$14.98 | 1.14 | $3,040 | 1,080 | 1.06 | −$1.21 | +$38.51 | 4.7 / 6.2 |

Split of the control trades by band state at the order bar (trades / net / wins / trades reaching MFE ≥ 3R):
- Scalp: overnight (no band) 848 / +$3,054 / 210 / 158 · RTH beyond the band AGAINST the trade (reversal after an
  abnormal move) 115 / +$2,932 / 45 / 16 · RTH inside the band 110 / −$326 / 37 / 16 · beyond the band WITH the trade 2.
- Extended: overnight 852 / −$2,800 · against 121 / +$1,252 · inside 115 / +$1,301 · with 2.
- VWAP: almost every RTH AMD trade is on the "wrong" side of VWAP (vw0: scalp 215 / +$2,597); VWAP-aligned trades are rare and negative.

Findings
* 79% of AMD trades happen outside RTH, where the noise band does not exist — the context can only touch ~20% of trades.
* H1: inside-band RTH setups lose in BOTH halves for both models (t −2.26 / −2.24). Outside-band-only leaves 22–23 trades
  (filtering at order time also removes setups whose first order bar was inside the band), too few to judge.
* H2: VWAP alignment hurts. AMD is a reversal setup; it fires against VWAP by construction.
* H3: displacement does not separate scalp-type from extended-type outcomes (MFE ≥ 3R share ≈ 14–15% in every state).
* H4: σ-scaled targets only exist in RTH (139 trades); ≈ breakeven, not significant.
* H5: the Chuk-style resting stop turns the extended model from −$0.98 to +$2.65/week (t 0.28) — not significant; no help to the scalp.
* None of H1–H5 meets the acceptance rule (train AND validation positive, t ≥ 2, PF ≥ 1.2, survives stress). Nothing adopted.
  The one consistent signal is negative: AMD setups inside the noise band during RTH lose. A single pre-registered test
  "exclude RTH inside-band setups, keep overnight" is the only follow-up worth a trial; it is NOT run yet.
* The AMD models still have no predictive entry signal. AMD scalp stays at +$16.90/week (t 1.16), below acceptance.

## 12. RESULTS — research batch R2 (collected 2026-12-02 ~22:40 UTC; 1 MNQ, costs B, dev 2019-07 → 2025-08)
Acceptance rule: train (2019–22) AND validation (2023–25/08) positive, each t ≥ 2, PF ≥ 1.2, survives stress costs.
Eval = 60-day MFFU 25K Builder strict / EOD / Rapid, pass / breach %.

| Item | What it tests | Weekly avg | Weekly median | PF | Max DD | Trades | t | Train wk (t) | Val wk (t) | Builder strict | EOD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| X:NOISE@B (NB-1 control) | frozen | **+$54.51** | $0 | 1.32 | $1,784 | 1,193 | 3.54 | +$37.00 (2.47) | +$78.57 (2.60) | 8.4 / 10.3 | 8.7 / 1.6 | control |
| X:NOISE:G@B | skip entries when σ < 0.394 % (low-vol gate) | +$36.84 | $0 | 1.25 | $1,740 | 948 | 2.48 | +$28.33 (2.02) | +$48.53 (1.65) | 4.4 / 15.6 | 4.7 / 5.9 | rejected — removes profitable trades too (2024: +$747 vs +$4,393) |
| X:NOISE:T@B | skip entries in yesterday's direction | +$38.12 | $0 | **1.46** | $2,028 | 593 | 2.72 | +$26.15 (2.13) | +$54.55 (1.90) | 2.8 / 9.3 | 2.8 / 5.9 | rejected — higher PF but −30 % weekly profit and a larger DD |
| X:ORBB30:10@B (ORB control) | — | +$54.22 | +$52.33 | 1.14 | $6,387 | 1,568 | — | — | — | — | — | control |
| X:ORBB30:10:W@B | skip days whose 30-min range > 1.5 × 20-day median | +$48.70 | **+$41.58** | 1.14 | **$4,531** | 1,396 | 2.19 | +$37.63 (1.37) | +$63.90 (1.73) | 16.8 / 39.3 | 18.7 / 32.1 | improved DD (−29 %) and streak (8 vs 16); not accepted (halves t < 2); 2020 −$2,678 |
| X:ORBB30:10:M@B | stop at range midpoint | +$23.80 | −$13.92 | 1.08 | $4,740 | 1,568 | 1.14 | +$22.78 (0.86) | +$25.20 (0.75) | 15.6 / 37.1 | 15.6 / 32.7 | rejected |
| X:IMOM:G@B | Gao et al. 2018 end-of-day momentum | −$29.17 | −$19.91 | 0.82 | $12,041 | 1,572 | −2.41 | −$31.79 (−1.93) | −$25.56 (−1.44) | 0.6 / 25.5 | — | rejected — fails on MNQ 2019–2025 |
| X:IMOM:B@B | Baltussen et al. 2021 end-of-day momentum | −$12.73 | −$18.65 | 0.92 | $8,333 | 1,572 | −1.13 | +$16.53 (1.22) | **−$52.94 (−2.84)** | 3.1 / 23.1 | — | rejected — positive to 2022, strongly negative 2023–2025 |

Notes
* End-of-day momentum is well replicated in the literature (to 2020 in Baltussen et al.), but on MNQ 2023–2025 it reversed
  (−$3,999 in 2025 alone). Not tradable as published. Fading it would be a data-mined reversal: not tested.
* The ORB wide-range skip is the only R2 change that helped: drawdown −29 %, worst losing streak 8 (control 16), weekly
  median +$41.58; it loses its single ≥ $1k winner. Still below acceptance; kept as the ORB working variant, not adopted.
* Multiple-testing ledger: +6 trials (G, T, W, M, IMOM:G, IMOM:B) → ≈ 121 trials on this MNQ dataset.
* Pending: COOC (overnight-gap fade), IMOM:B stress, NB-1 complementarity pairs (R2-5/6), ORB feature table (re-run R2-3b
  after an upload race), stress of ORB:W and NOISE:V (R3-1), trade dumps for local portfolio/account simulations.

### 12b. R2 completion (collected 2026-12-02 23:30 UTC)

| Item | Weekly avg | Weekly median | PF | Max DD | Trades | t | Train wk (t) | Val wk (t) | Builder strict | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| X:COOC@B — overnight-gap fade, 09:30→16:00 | −$2.91 | −$36.16 | 0.99 | $13,491 | 1,571 | −0.07 | −$44.02 (−0.84) | +$53.58 (0.68) | 22.1 / 68.2 | rejected — no edge; 2025 +$11,032 is the April tariff days alone (largest win $4,126 on 2025-04-09) |
| X:IMOM:B@S — end-of-day momentum, stress costs | −$24.73 | −$31.25 | 0.85 | $10,074 | 1,572 | −2.20 | +$4.51 (0.33) | −$64.92 (−3.48) | 2.8 / 26.5 | rejected |

Complementarity with NB-1 (one simulated account, 1 MNQ each):
- NB-1 + COOC: daily correlation **−0.02** (genuinely uncorrelated) but COOC loses (−$960 total), combined DD $6,735, combined
  60-day Builder strict pass/breach 26.2 / 62.0 → not useful. Uncorrelated is not enough without positive expectancy.
- NB-1 + IMOM:B: correlation 0.14, combined DD $4,211, Builder strict 13.1 / 24.6 → not useful.

ORB feature table (R2-3b, ORBB30:10@B, terciles from train; cells = trades / avg net per trade, train | validation):
- **Previous-session direction is consistent in both halves**: breakouts AGAINST yesterday's move +$16.72 | +$44.92 per trade;
  breakouts WITH yesterday's move −$3.76 | +$4.79. The same pattern appeared for NB-1 (NB-FT1), so it is a candidate for one
  pre-registered ORB test (skip breakouts in yesterday's direction) — not yet run.
- Gap size: the middle tercile (small gaps) is weakest in both halves (−$7.83 | +$14.34).
- Band width, displacement, VWAP distance and time of breakout flip between halves → not predictive.
- ORB MFE/MAE: average stop distance 98.6 points ($197 per contract); only 13.4 % of losers were ever +1R → the
  drawdown comes from the wide range-based stop on large-range days, consistent with the W filter result.

Ledger: +2 trials (COOC, IMOM:B@S) → ≈ 123.
