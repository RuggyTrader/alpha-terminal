# ALPHA TERMINAL — NB-1 trade-level diagnosis and exit variants (2026-12-02)

This is historical simulation only, with 1 MNQ and cost B unless stated. The frozen NB-1 (item X:NOISE@B) is unchanged; its sha test still passes.
- Train = 2019-05 → 2022-12; validation = 2023-01 → 2025-08. Validation has been inspected before, so it is not untouched data.
- Source runs: QC 40263902 R5-0 (N:DIAG), R5-1..R5-3 (X:NOISE:X1..X6), R3-1 (stress). Numbers: results/r5_exit_variants.json.

## 1. Control: NB-1

| | weekly avg | PF | max DD | trades | train weekly | validation weekly |
|---|---|---|---|---|---|---|
| NB-1 @B | **$54.51** | 1.32 | $1,784 | 1,193 (3.62/wk) | $37.00 (t 2.47) | $78.57 (t 2.60) |

## 2. Where the money comes from and goes

| item | value | reading |
|---|---|---|
| gross / costs / net | $19,754 / $1,766 / $17,989 | costs are 9% of gross; they are not the main problem |
| winners | 493 trades, +$74,611 (avg $151) | |
| losers | 700 trades, −$56,622 (avg −$81) | |
| exits at end of day | 420 trades, **+$64,628** | all the profit comes from trades held to the close |
| exits by trailing band/VWAP | 771 trades, **−$45,955** | the cost of being in the market |
| winners: share of maximum open profit kept | 63.4% | winners give back about a third of their peak |
| after trail exits, the move to the close | +$23 average in the trade's direction (+$163 average best excursion) | trail exits are slightly early, but $23 is small against the risk of holding |
| adverse move in the first 30 min | winners $33, losers $86 | losers go wrong immediately |
| minutes to best open profit | winners 143, losers 20 | losers peak almost at once, then fail |
| hold time | winners 192 min, losers 63 min | |
| entry price vs the close 30 min before entry | $107 average already moved in the trade's direction (96.7%) | NB-1 enters after a large part of the move. This is the band-break design; "entering earlier" means entering without the signal. |
| days with no trade | 553 days; only 13 with a move ≥ 2 noise bands | very few big moves are missed |

**Profile by the size of the day's move** (this uses the day's close, so it is a diagnosis only, never a filter):

| day's move in the trade's direction | train $/trade | validation $/trade |
|---|---|---|
| ≥ $600 (trend day) | +211.57 | +282.55 |
| $200–600 | +31.26 | +37.06 |
| $0–200 | −37.15 | −62.47 |
| < 0 | −78 to −150 | −84 to −150 |

**Conclusion:** NB-1 is a trend-day capture system. Its edge is the fat right tail: about 5% of trades on trend days carry the whole year. Losses come from many small band breaks on days that do not follow through. The weakness is not exits or costs. It is that **entry cannot distinguish trend days from false breaks at the moment of entry.**

## 3. Entry-condition buckets: predictive value, train vs validation

A filter is only worth testing if the bucket has the same sign in both halves and makes sense. About 45 bucket comparisons were made, so 2–3 same-sign "hits" are expected by chance alone.

| feature (at entry) | bucket | train $/trade (n) | val $/trade (n) | consistent? |
|---|---|---|---|---|
| previous day's direction | trade **against** previous day | +14.48 (345) | +30.58 (248) | yes |
| | trade **with** previous day | +5.94 (349) | +13.30 (251) | yes |
| noise-band width percentile | 0.5–0.7 | −3.78 (149) | −8.73 (106) | yes, but a middle bucket only (non-monotonic) |
| | 0.7–1.0 | +8.29 | −14.94 | no |
| | > 1.0 (very wide) | +54.83 (68) | +311.40 (13) | sign yes; tiny n |
| σ-displacement beyond band | buckets | mixed | mixed | no |
| move from open (bp) | 40–70 | −0.21 | +20.50 | no |
| entry minute | 11:30–13:00 | −0.82 | +32.63 | no |
| VWAP distance (bp) | 40–70 | −11.99 | +8.63 | no |
| ORB agreement | agree / disagree | 9.67 / 12.24 | 23.17 / 16.82 | no |
| weekday | — | mixed | mixed | no |

**Verdict:**
- No bucket justifies a filter at this stage. Removing "with previous day" trades would drop about half the profit; both halves are positive.
- The band-width 0.5–0.7 hole is non-monotonic and would be a classic multiple-testing artefact.
- One pre-registered follow-up is reasonable: a *size* tilt (not a filter), e.g. weighting trades against the previous day's direction. Even that is fragile, so it is not run yet.

## 4. Exit variants (entries identical to NB-1)

| variant | weekly | PF | max DD | train / val weekly | weekly/DD ratio | vs NB-1 |
|---|---|---|---|---|---|---|
| **NB-1 control** | **$54.51** | 1.32 | $1,784 | 37.00 / 78.57 | 0.0306 | — |
| X1 volatility trail (best − 1σ) | $51.60 | 1.27 | $1,450 | 41.46 / 65.54 | 0.0356 | less profit, less DD; validation worse |
| X2 15-min exit checks | $56.23 | 1.34 | $2,139 | 43.80 / 73.32 | 0.0263 | +$1.7/wk, DD +20%; validation worse |
| X3 60-min time stop if not in profit | $54.18 | 1.32 | $1,596 | 33.33 / 82.84 | 0.0339 | same profit, DD −11%; train worse |
| X4 break-even after +1σ | $46.06 | 1.27 | $1,452 | 38.36 / 56.63 | 0.0317 | worse |
| X5 VWAP-only trail | $60.07 | 1.33 | **$2,633** | 55.66 / 66.13 | 0.0228 | +$5.6/wk but DD +48%, worst trade −$705 |
| X6 2 contracts: target leg + runner | $87.76 (2 MNQ) | 1.27 | $2,611 | 57.03 / 130.00 | 0.0336 | **less than 2× NB-1 ($109/wk, DD $3,567)**; per contract $43.9/wk |

**Verdict:** no exit variant improves NB-1 in **both** halves.
- The ones that cut drawdown (X1, X3, X4) cost profit in one half.
- The one that adds profit (X5) adds proportionally more drawdown.
- X6 shows that a scale-out with 2 contracts is *safer per dollar* than 2 plain contracts (ratio 0.0336 vs 0.0306). It is still not profitable enough to change the account math: its drawdown of $2,611 is above any 25K allowance.

This matches the diagnosis: the money is in holding to the close on trend days. Tighter exits cut those, and looser exits enlarge the false-break losses. **NB-1's exits stay as they are.**

Stress checks (R3-1, cost S):
- the authors' original code (NOISE:V): $49.77/wk, PF 1.29, DD $1,906;
- ORB-W: $38.03/wk, PF 1.11, DD $4,723, 2020 −$3,233. ORB-W remains weak and drawdown-heavy.

## 5. What could substantially raise profit per trade (next, pre-registered)

1. **Trend-day probability at entry.** This is the only lever the diagnosis points to.
   - Candidates must be causal (known at entry time): band width vs its own history, gap size, prior-day range, overnight range, cross-index agreement (MES/M2K/MYM breaking their bands at the same check).
   - Cross-index agreement becomes testable once the cross-market dumps arrive.
   - Test as one composite score, split train/validation, counted in the ledger.
2. **More independent trend-day exposure instead of more contracts.** Use the same rule on other markets, only if their trend days are not the same days (cross-market batch, running now).
3. **Not pursued:** stacking filters, re-optimising the 30-minute grid or the 14-day lookback, profit targets (X6 shows targets cut the right tail).

## 6. Multiple-testing ledger

About 123 prior trials + 6 exit variants + about 45 diagnostic bucket comparisons (descriptive, not traded) + 2 ORB items. **Tradable trials ≈ 131.**

At 131 trials, a deflated threshold for a new "winner" is roughly t ≥ 3.5 on weekly returns. NB-1's full-period t is 3.54, borderline, and NB-1 was pre-specified from the paper rather than selected. No variant in this batch improves on the control by more than noise.

## 7. Decision interval: 30 min (frozen) vs 15 and 5 min — run XI-1 (2026-12-03)

Entries **and** exits are checked every 15 or 5 minutes (10:00–15:30). The band, sigma and lookback are unchanged. This answers whether the half-hour grid misses moves.

| interval | weekly | PF | max DD | trades/wk | gross | commissions | win % | train / val weekly | end-of-day exits | trail exits | worst trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **30 min (NB-1)** | **$54.51** | **1.32** | **$1,784** | 3.62 | $19,754 | $1,766 | 41.3 | 37.00 / 78.57 | 420 / +$64,628 | 771 / −$45,955 | −$447 |
| 15 min | $44.64 | 1.23 | $2,181 | 4.75 | $17,054 | $2,322 | 35.3 | 32.03 / 61.97 | 417 / +$68,947 | 1,152 / −$54,216 | −$1,180 |
| 5 min | $32.41 | 1.14 | $3,307 | 7.92 | $14,561 | $3,866 | 28.8 | 14.65 / 56.81 | 419 / +$73,758 | 2,192 / −$62,666 | −$989 |
| 5 min @ stress S | $12.46 | 1.05 | $5,345 | 7.92 | — | $7,836 | 26.2 | −5.53 / 37.19 | | | |

**Verdict:**
- Faster decisions are **worse in both halves**.
- They capture slightly more of the trend days: end-of-day exits earn +$4k to +$9k more.
- But they add many more false band breaks: trail exits lose −$8k to −$17k more. Gross profit itself falls, before costs.
- Costs then double to quadruple.
- So the 30-minute grid does not lose money by missing moves; it filters noise. **NB-1 keeps the 30-minute grid.** The ledger gains +3 trials.
