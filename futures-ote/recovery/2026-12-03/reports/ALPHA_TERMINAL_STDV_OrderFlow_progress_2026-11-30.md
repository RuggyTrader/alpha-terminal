# ALPHA TERMINAL — STDV + order flow research: progress so far (interrupted, 30 Nov 2026)

## Tick-data availability (QuantConnect free tier, MNQ) — verified with a probe backtest
- Trade AND quote ticks exist for every probed date: 2019-06-10, 2020-06-10, 2021-06-10, 2022-06-10, 2023-06-12, 2024-06-10, 2025-06-10, 2026-06-10, 2026-08-31 (RTH 10:00 and overnight 03:00 windows).
- Trade ticks carry NO exchange aggressor flag and no bid/ask fields. Aggressor side must be inferred from the prevailing exchange quote (quote rule). 99.5%+ of trades printed exactly at the bid or the ask, so the quote rule is unambiguous for almost all volume (inside-spread prints: 0–0.4%).
- Volume: 10 RTH minutes = ~49k quotes + 2.8k trades (2019) up to ~1M quotes + 58k trades (2026). Processing all ticks for 7 years is not feasible on the free node; tick order flow is tested on development-period samples (throughput test: 1 week of 2019 incl. warm-up ≈ 30 min).

## Development results (2019-05-07 → 2025-08-31, 1 MNQ, $0.74/side + 1 tick), chronological split train ≤2022 / validate 2023→2025-08
| Model / variant | Trades | Net $ | Avg/wk $ | Median/wk $ | PF | Max DD $ | Train avg/wk | Validate avg/wk |
|---|---|---|---|---|---|---|---|---|
| M1 OTE baseline (Config A) | 25,868 | −40,534.14 | −122.83 | −136.64 | 0.81 | 40,550 | −114.89 | −133.74 |
| M2 OTE + STDV (VWAP −1σ entry + −1 STDV leg target, no BE/trail) | 4,662 | −10,028.76 | −30.39 | −47.75 | 0.89 | 10,473 | −15.60 | −50.72 |
| M3E OTE + order flow (ESTIMATED from candles, not real order flow) | 5,132 | −5,615.86 | −17.02 | −29.86 | 0.87 | 6,057 | −15.47 | −19.15 |
| M4E OTE + STDV + order flow (ESTIMATED) | 1,222 | −2,881.06 | −8.73 | −30.97 | 0.89 | 4,490 | −4.04 | −15.17 |
| SD1 ICT −1 STDV exhaustion entry filter | 2,927 | −3,071.46 | −9.31 | −16.36 | 0.88 | 3,630 | −8.55 | −10.35 |
| SD2 ICT −2 STDV exhaustion entry filter | 1,097 | −1,131.56 | −3.43 | −2.70 | 0.88 | 1,452 | −0.29 | −7.75 |
Still to run: SD3–SD8, OE1–OE4, C3 stress, and the genuine tick models M3T/M4T and TF1–TF5 on samples.
