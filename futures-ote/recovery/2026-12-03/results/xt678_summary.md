# XT-6/7/8 results (collected 2026-12-02 ~17:55Z), 1 MNQ unless noted
Format: wk_avg / wk_med / PF / maxDD / n / full t | train wk (t) | val wk (t) | Builder strict pass/breach | EOD pass/breach | Rapid pass/breach
XT-6 (window 2020-01..2025-08 period, costs C = $1/side no slip):
- X:NOISE@C   : +62.63 / 2 / 1.34 / 1764 / 1073 / 3.68 | strict 9.4/11.2 | EOD 9.8/1.7 | rapid 9.4/24.1
- X:NOISE:V@C : +67.20 / 3.75 / 1.38 / 1789 / 1041 / 3.90 | strict 10.1/9.8 | EOD 12.2/1.4 | rapid 8.7/21.7
- X:NOISE:S@C : +47.16 / 0 / 1.30 / 1912 / 1563 / 3.32 | strict 9.4/9.8 | EOD 9.4/8.0 | rapid 8.0/18.5
XT-7 (full dev 2019-07..2025-08):
- X:CHUK@B : +44.15 / 0 / 1.31 / 2004 / 1832 / 3.63 | train 42.38 (2.86) | val 46.57 (2.26) | strict 10.3/6.2 | EOD 10.3/6.2 | rapid 6.5/16.2
   years 2019 -358, 2020 1206, 2021 1912, 2022 5335, 2023 2843, 2024 3330, 2025 301
   evk (pass/breach strict): 2c 23.4/30.5, 3c 36.1/48.0, 5c 39.6/55.5 ; EOD 2c 27.1/22.7 3c 42.4/37.4 5c 49.5/45.5; rapid 2c 14/57 3c 8.4/81.6 5c 2.8/94.7
- X:CHUK@C : +46.81 / 0 / 1.34 / 1968 / 1832 / 3.85 | train 45.05 (3.05) | val 49.23 (2.40) | strict 10.6/5.9 | EOD 10.6/4.4 | rapid 6.9/15.9
- X:NOISE@B (NB-1, frozen): +54.51 / 0 / 1.32 / 1784 / 1193 / 3.54 | train 37.00 (2.47) | val 78.57 (2.60) | strict 8.4/10.3 | EOD 8.7/1.6 | rapid 8.4/22.4
   evk strict: 2c 25.9/42.7, 3c 28.3/62.9, 5c 31.8/67.9 ; EOD 2c 28.7/34.9, 3c 37.1/47.4, 5c 39.6/58.6 ; rapid 2c 16.2/67, 3c 10/84.7, 5c 3.1/96.9
   winners >=250: 96, >=500: 21, >=1000: 1, >=2000: 1, >=3000: 1 ; worst loss streak 11 ; max loss -447
XT-8:
- X:CHUK@P (stress 4 ticks): +24.60 / 0 / 1.16 / 2312 / t 2.01 | train 22.81 (1.53) | val 27.07 (1.30) | strict 4.7/10.0 ; loss streak 29 ; 2025 -407
- X:NOISE@P (NB-1 stress): +41.79 / 0 / 1.23 / 1932 / t 2.71 | train 24.21 (1.61) | val 65.94 (2.19) | strict 4.0/12.1 | EOD 4.4/5.6
- X:NOISE:V@B (authors' code, signal-exit): +58.57 / 0 / 1.35 / 1807 / 1153 / 3.75 | train 41.74 (2.82) | val 81.71 (2.64) | strict 8.4/9.0 | EOD 10.3/1.2 | rapid 7.2/19.9
   years 2019 -265, 2020 2290, 2021 1401, 2022 4546, 2023 3332, 2024 4274, 2025 3751
Takeaway: fixed 2/3/5-contract scaling raises breach faster than pass for every candidate (strict and rapid); EOD 3c CHUK best ratio (42/37) still near coin-flip. Single 2025-04-09 trade = $3.6k of NB-1 net.
