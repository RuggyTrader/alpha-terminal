# ALPHA TERMINAL redesign — compliance audit and completion report

- Branch: `feature/alpha-redesign`.
- First redesign commit: `c0e5004`. This audit is the commit that follows it.
- Baseline: `bbcd588` (`research/futures`, local tag `baseline/redesign-2026-12-06`).
- Spec: the owner's "Complete Approved UI Specification and Compliance Audit", pasted in chat on 2026-12-06. It is the authority for everything below.
- Nothing was merged into `main` or deployed.
- No Worker, engine, backend, strategy, bot, risk, capital-allocation or futures-research file was changed (§25).
- **Every screenshot shows deterministic synthetic fixture data** (`tools/redesign-fixture`, tagged `REDESIGN_FIXTURE`). None of it is account results.

---

## 1. Compliance matrix

Status key:
- **V**: implemented and verified.
- **U**: implemented but unverified.
- **P**: partially implemented.
- **M**: missing.
- **B**: blocked by unavailable data.

"Browser" means the check ran in a real Chromium page against the fixture (§11–§13). "Unit" means it was checked in `alpha/alpha.test.tsx`.

### Global identity
| Requirement | Status | Evidence |
|---|---|---|
| Background #000000; surfaces #101010; borders #242424; text #FFFFFF | V | CSS tokens test; screenshots |
| Orange #FF8B38, positive #35DF83, negative #FF535E, neutral white | V | CSS tokens test. Browser: sort button colours computed as rgb(255,255,255), rgb(53,223,131), rgb(255,83,94). |
| Tabular digits | V | Browser: `font-variant-numeric: tabular-nums` on the value at every width |
| Values to 2 decimals with $ | V | Browser layout audit flagged no 2-decimal figure without `$` on any page at any width. The only bare 2-decimal number is profit factor (1.77), a ratio. |

### Navigation
| Requirement | Status | Evidence |
|---|---|---|
| Exactly five destinations: Home, Trades, ALPHA, Results, Settings | V | Unit (`NAV`); screenshots |
| Centre ALPHA is an orange circle with a black α | V | `AlphaGlyph`; screenshots |
| Mobile bottom nav with safe-area handling | U | Bottom nav verified. `env(safe-area-inset-bottom)` padding is in the CSS, but no notched device was available. |
| Desktop left sidebar | V | Screenshots at 1280 and 1440 |
| Every legacy route reachable | V | Unit: legacy routes test. `/trades/records`, `/bots`, `/engine`, `/mirror`, `/research/mffu`, `/portfolio`, `/activity` and `/performance` all still render. |

### Header
| Requirement | Status | Evidence |
|---|---|---|
| Sun on the left, orange α ALPHA in the centre, bell on the right | V | Unit (header order); screenshots |
| Access to account status, connection state, refresh and warnings | V | "PAPER DESK · ONLINE/STALE/OFFLINE" under the wordmark. The bell panel has connection state, last update, Refresh, warnings and events (`m390-notifications`). |

### Home
| Requirement | Status | Evidence |
|---|---|---|
| Order: header, value, P&L+%, chart, periods, shortcuts, positions, nav | V | Unit (Home order); screenshots |
| Centred value of about 43–52px | V | Browser computed size: 45px at 375, 46.8 at 390, 51.6 at 430, 52 at 768/1280/1440; `text-align: center` |
| No Available Cash, no substitute, no extra quick stats, no hide-balance | V | Browser: "Available cash" absent on all 10 pages at all 6 widths. Unit: `portfolio.test.tsx`. |
| Thin smooth line, minimal gradient, small latest dot with halo | V | Monotone cubic path; screenshots |
| Smooth rescaling between ranges | U | 420 ms requestAnimationFrame domain tween in code (and off under reduced motion). Not measured frame by frame. |
| Line colour by period performance (green, red, white) | V | Browser: 1D and 1W negative → `pc-neg`; 1M–ALL positive → `pc-pos`. Flat → white (unit). |
| Period filters 1D 1W 1M 3M YTD 1Y ALL | V | Browser: each one updates the P&L, % and basis label (§12). |
| Scrub: crosshair, moving marker, P&L, %, timestamp, reset on release; mouse and touch | V | Browser: touch, mouse hover, pointer-out and keyboard arrows/Escape (§12) |
| Scrub updates the main value | B | No total-equity history exists in the backend (§17). The value stays current equity and says so while scrubbing. |
| Shortcuts Crypto, Stocks, Futures open dashboards | V | `/markets/:asset`; screenshots |
| Stocks: separate broker account with an honest empty state | V | "No stock broker account information is available…" (fixture has no broker) |
| Futures: research, MFFU, backtests, risk, simulated funded performance; evaluation balances never in the portfolio | V | Futures dashboard links. No MFFU balance is read into any portfolio figure (code). Copy states it. |
| Positions: icon, name, symbol, direction, centred P&L with % below, expand control | V | Screenshots; unit |
| Expanded rows show only real details; futures multipliers, else N/A | V | `m390-home-expanded-position`. Unit: MNQ +$80 with the ×2 multiplier; unknown contract → N/A. |

### Animation
| Requirement | Status | Evidence |
|---|---|---|
| Dollars 320 ms, cents 95 ms, P&L 260 ms, easing `cubic-bezier(0.22, 1, 0.36, 1)` | V | Browser computed transitions (§11) |
| Opening flash 950 ms: white 0%, colour 12% and 55%, white 100%; no glow, bounce or scale | V | CSS test. Browser: `pf-flash-up` / `pf-flash-down`, 0.95 s, correct easing. |
| Account-scoped against the previous session; deposits and withdrawals neutral; once only; never on polling, page switches or scrubbing | V | Browser: 8 scenarios (§11). One defect found and fixed: a quick Trades → Home switch used to flash. |
| Respect reduced motion | V | Browser: no flash with the Reduced preference. CSS `prefers-reduced-motion` and `data-motion="reduce"` rules (unit). |

### Trades
| Requirement | Status | Evidence |
|---|---|---|
| All / Wins / Losses | V | Browser: 87 / 44 / 40. Wins and losses are realized only (defect fixed: an open position used to count as a win). |
| One cycling sort: Recent → Highest P&L % → Lowest P&L % → Highest $ profit → Recent; white / green / red / green | V | Browser cycle, labels and computed colours (§12) |
| Trophy opens the editor | V | Browser (editor runs open it from Trades) |
| Expandable rows linking to evidence | V | `m390-trades-expanded-row` ("Fills, entries, exits, fees and proof →") |

### ALPHA command center (read-only)
| Requirement | Status | Evidence |
|---|---|---|
| Covers crypto research, futures research, funded futures research, bots, engine health, strategy performance, historical backtests, risk monitoring, system status, research reports and trade evidence | V | 11 entries in three groups; unit; screenshots |
| Read-only | V | No action endpoints called. The unit test asserts no Start/Activate/Enable trading/Place order controls. |

### Results
| Requirement | Status | Evidence |
|---|---|---|
| Tabs Overview / Calendar / Statistics; last tab persisted; smooth transitions; trophy | V | Browser: a URL without a tab reopened the last-used Statistics tab. Keyed transition wrapper. Trophy shown. |
| Calendar: weekday alignment and month navigation | V | Unit (Sunday-first grid); browser |
| Calendar: large monthly net and monthly % | V | Screenshots |
| Calendar: green / red / neutral days; tap a date for its trades | V | Browser: tapping 1 Dec shows "Trades on 2026-12-01" with SOLUSD +$44.22 (`m390-calendar-day-trades`). |
| Calendar: winning, losing and no-trade day counts | V | Screenshots |
| Calendar: market filter, account filter | V / U | Market chips verified. The account select is implemented, but the fixture has one account, so multi-account filtering is unit-level only. |
| Calendar: $ / % toggle | V | Browser: "+$44" → "+0.44%" |
| Every dollar value carries $ | V | Layout audit |
| Missing days distinct from verified no-trade days; no future days | V | Browser and unit. Defect fixed: an account with no trades used to show "verified quiet days". |
| Statistics: net, %, gross profit/loss, fees, profit factor (∞ handled), average win/loss, win rate ring, win/loss/break-even/total counts, max drawdown $ and % | V | Unit. Browser screenshots. Break-even count is now always shown (it used to hide when 0). |
| Animated circular win-rate ring | V | Browser: `ax-ring` 0.9 s animation; labelled "Win rate 52.4%: 44 wins, 40 losses" |

### P&L editor
| Requirement | Status | Evidence |
|---|---|---|
| Emblem, ALPHA, TERMINAL | V | Screenshots |
| Backgrounds black / carbon / ember / midnight / titanium / custom upload | V | Screenshots (custom upload in `editor-custom-d1440`) |
| Accent, logo size, glow, brightness, blur, opacity, font ×4, font size, alignment, position, username, signature, avatar, chart toggle | V | Editor sections; unit (sanitizer clamps every value) |
| Landscape / square / portrait with no overlap | V | Unit: overlap test over 3,456 option combinations at ×1 and ×2. Screenshots of all three. |
| Periods daily / weekly / monthly / yearly / all | V | Unit; editor |
| Toggles $, %, chart, stats (win rate, trade count, profit factor) | V | Editor; unit |
| Presets: save, rename, load, duplicate, delete, restore defaults; persisted | V | Browser: full flow including a reload (§21); unit |
| Export: high-res; download fallback; export matches preview | V | Browser: real PNG downloads 3200×1800, 2160×2160 and 2160×2700. Export vs preview mean difference < 1/255 per channel (§21). |
| Native share | U | `navigator.share` with files is used when `canShare` accepts them. A share sheet cannot be driven in automation. |
| Uploads handled safely | V | Browser: PNG and JPEG uploads re-encoded on a canvas. A text file named `.png` is rejected ("This image could not be read."). Type and size limits are unit-tested. |
| Figures not editable; branding and PAPER always shown | V | Browser: the only text inputs are username, signature and preset name. Unit: watermark drawn in every combination. |

### Settings and notifications
| Requirement | Status | Evidence |
|---|---|---|
| Appearance, P&L card, notification preferences, account, engine and bots, data connections, security | V | Unit: eight numbered sections in order; screenshots |
| Bell shows real events only | V | Notices come from the feed state, the ledger consistency check, broker errors, bot heartbeats and `/api/dashboard/events`. There is no placeholder content, and the empty fixture shows no badge. |

### Integrity and testing
| Requirement | Status | Evidence |
|---|---|---|
| Never present incomplete closed-trade records as equity history | V | §17 |
| Distinguish realized, unrealized, equity, deposits, withdrawals and missing data; honest unavailable states | V | §17; empty-fixture screenshots |
| Widths 375, 390, 430, 768, 1280, 1440 inspected | V | §13 |
| Demo isolation test on baseline | V | §18 |
| Modified existing assertions reviewed | V | §20 |

---

## 2. Completed in this audit (on top of `c0e5004`)

- **Identity.** Exact spec tokens replace the earlier `#ff7a00` accent. White is the neutral colour. The digit easing is `cubic-bezier(0.22, 1, 0.36, 1)`. The flash keyframes are 0/12/55/100 with no glow.
- **Header.** A new `alpha/Header.tsx`:
  - Sun → Appearance; α ALPHA wordmark with the PAPER DESK connection line; bell with unread badge.
  - The notifications panel has connection state, last update, Refresh and real events.
  - Categories are configurable in Settings.
- **Navigation.** The centre α item is an orange circle with a black α (`glyphs.tsx`).
- **Home.**
  - Rebuilt to the spec order: centred value; P&L with % below; borderless chart with YTD; icon shortcuts; compact expandable positions.
  - The earlier today-change flash basis and quick stats were removed.
- **Opening flash** (`alpha/session.ts`).
  - Compares equity − net deposits with the previous session of the same account and currency, so deposits and withdrawals never flash.
  - Fires once per app open or genuine reopen (30 min hidden).
  - Never fires on polls, page switches or scrubbing. Respects reduced motion.
- **Chart.**
  - Monotone smooth path, latest dot with halo, horizontal and vertical crosshair, eased domain tween.
  - Plots cumulative realized P&L and labels it that way (§17).
- **Market dashboards** (`alpha/Markets.tsx`): Crypto, Stocks and Futures as specified.
- **Positions.** Asset logos and names. Futures P&L uses contract multipliers (MNQ 2, NQ 20, MES 5, ES 50, M2K 5, RTY 50, MYM 0.5, YM 5, MCL 100, CL 1000, MGC 10, GC 100); unknown contracts show N/A.
- **Trades.**
  - All / Wins / Losses chips.
  - The four-step coloured sort cycle.
  - Trophy, expandable rows with evidence links, and secondary filters under "More filters".
- **ALPHA.** Command center with the eleven spec entries, read-only.
- **Results.**
  - Tab persistence and transitions.
  - Calendar with day statuses (trade, none, no data, today, future), market and account filters, $/% toggle and day trade lists.
  - Statistics with every spec metric and the animated ring (`WinRateRing.tsx`).
- **P&L editor** (`share.ts`, `ShareEditor.tsx`).
  - Every spec control; three formats; five periods.
  - Presets with rename, duplicate and restore.
  - Safe uploads re-encoded on a canvas.
  - 2× export via `toBlob`; native share when supported, download otherwise.
- **Settings.**
  - Notifications section: in-app categories plus the existing phone push settings.
  - Appearance: motion choice (Device setting or Reduced).
  - P&L card section and Data connections section.
  - Hash links from the header.
- **Preferences** (`alpha/prefs.ts`): one audited module with a fixed list of eight non-sensitive keys.

## 3. Defects found and fixed during this audit's browser checks

1. The floating assistant α button covered mobile content and duplicated the centre α. Under the ALPHA skin it is now hidden below 1024 px and restyled dark on desktop. The assistant stays reachable through ALPHA → "Ask ALPHA" and through every trade's "Ask ALPHA about this trade".
2. Market-dashboard tiles truncated dollar values ("+$496.…"). Tile figures are never ellipsized now, and three-tile rows reflow below 480 px. A CSS regression test allows ellipsis only on name and meta lines.
3. The Stocks dashboard showed ledger stats under a "no broker account" message without naming their source. Each dashboard now labels its figures "ALPHA PAPER ledger · … trades".
4. The Futures intro called the page "research and simulation only", but it also shows real ALPHA PAPER futures trades. The copy now says both.
5. Opening the app on Trades and switching to Home within 4 s flashed. The window now only covers render timing (1 s), and a regression test was added.
6. Statistics hid "Break-even trades" when the count was 0. It is always shown now.
7. The calendar counted "verified quiet days" for an account that had never traded, and for days before the first trade. Only days from the first PAPER close on can be verified quiet; earlier days are "no data". A regression test was added.
8. The Wins filter counted an open position's unrealized gain as a win. Wins and Losses are realized results only. A regression test was added. Counts now match Statistics: 44 / 40.
9. The export file name used the UTC date, so evening exports carried tomorrow's date. It now uses the local date (unit test; browser shows `…-2026-12-06.png`).
10. Line endings. Editing tools had switched some files between CRLF and LF. Each file was restored to its committed style, and new files are LF.

## 4. Changed files (vs `c0e5004`)

New:
- `frontend/src/terminal/alpha/`: `Header.tsx`, `Markets.tsx`, `WinRateRing.tsx`, `glyphs.tsx`, `motionPref.ts`, `notify.ts`, `prefs.ts`, `session.ts`.
- `docs/redesign/screenshots/audit/*` (45 images).

Modified:
- `frontend/src/terminal/`: `AppShell.tsx`, `Terminal.tsx`, `pages/Settings.tsx`, `portfolio.test.tsx`, `terminal.test.tsx`.
- `frontend/src/terminal/alpha/`: `AlphaHub.tsx`, `HomeV2.tsx`, `PortfolioChart.tsx`, `ResultsV2.tsx`, `Rolling.tsx`, `ShareEditor.tsx`, `TradesV2.tsx`, `alpha.css`, `alpha.test.tsx`, `data.ts`, `model.ts`, `share.ts`.
- `tools/redesign-fixture/server.mjs`: +5/−1, serves `/api/dashboard/events` with fixture-tagged events.
- `docs/redesign/REPORT.md`.

Untouched: `worker/`, `engine/`, `backend/`, `futures-ote/`, `frontend/public/research/`, the MFFU page and importer.

## 5–10. Screenshots (`screenshots/audit/`)

- `m375-*`, `m390-*` and `m430-*` are mobile (2× captures, stored at 1×).
- `t768-*` is tablet; `d1280-*` and `d1440-*` are desktop.
- `empty-*` uses the unfunded, no-trade fixture.
- The earlier `screenshots/01–19` show `c0e5004`, i.e. before this audit.

| View | Mobile | Desktop |
|---|---|---|
| Home | `m375-home`, `m390-home`, `m430-home`, `t768-home` | `d1280-home`, `d1440-home` |
| Opening flash, mid-animation (green) | `m390-home-opening-flash` | |
| Scrubbing (crosshair, historic P&L, timestamp, note) | `m390-home-scrubbing` | |
| Expanded position | `m390-home-expanded-position` | |
| Notifications panel | `m390-notifications` | |
| Trades | `m375-trades`, `m390-trades` | `d1440-trades` |
| Trades: Wins + Highest P&L %, Losses + Lowest P&L %, expanded row | `m390-trades-wins-highest-pct`, `m390-trades-losses-lowest-pct`, `m390-trades-expanded-row` | |
| ALPHA | `m375-alpha` | `d1280-alpha`, `d1440-alpha` |
| Results: Overview | `m375-results-overview` | `d1440-results-overview` |
| Results: Calendar (+ tapped day) | `m375-results-calendar`, `m430-results-calendar`, `m390-calendar-day-trades` | `d1440-results-calendar` |
| Results: Statistics | `m375-results-statistics`, `t768-results-statistics` | `d1440-results-statistics` |
| Settings | `m375-settings` | `d1440-settings` |
| Markets: Crypto, Stocks, Futures | `m375-markets-*` | `d1440-markets-*` |
| P&L editor: landscape, square, portrait, custom background | `editor-portrait-m390` | `editor-landscape-d1440`, `editor-square-d1440`, `editor-portrait-d1440`, `editor-custom-d1440` |
| Empty or unfunded states | `empty-m375-home`, `-results-statistics`, `-results-calendar`, `-markets-stocks` | |

## 11. Animation verification (browser, fixture)

Rolling digits, from computed styles on `.rd-strip`:
- Dollars: 0.32 s.
- Cents: 0.095 s.
- P&L (value and %): 0.26 s.
- All use `cubic-bezier(0.22, 1, 0.36, 1)`.

Opening flash: an `animationstart` recorder was injected before page load through DevTools. The stored previous session was seeded each time.

| Scenario | Result |
|---|---|
| Previous equity lower (gain) | `pf-flash-up`, 0.95 s, correct easing, once |
| Previous equity higher (loss) | `pf-flash-down`, 0.95 s, once |
| Deposit only (equity and deposits both +$1,000) | no flash |
| Withdrawal only | no flash |
| Different account | no flash |
| Plain reopen, no change | no flash |
| Gain, but the app was opened on Trades and then switched to Home | no flash (after fix #5) |
| Gain with the Reduced motion preference | no flash; `data-motion="reduce"` |
| Watching 6 s more (polls) in every case | no further flash |

Win-rate ring: `ax-ring` keyframes, 0.9 s.

## 12. Interaction verification (browser, fixture)

Scrubbing at 390 px:

| Input | P&L shown | Timestamp | Crosshair |
|---|---|---|---|
| Touch at 20% | −$196.52 (−1.97%) | Nov 12, 2026, 7:50 AM | yes |
| Touch at 60% | +$334.85 (+3.35%) | Nov 24 | yes |
| Touch at 95% | +$428.58 (+4.29%) | Dec 5 | yes |
| Release | back to +$365.47 (+3.65%) | removed | removed |

- Mouse hover and pointer-out work the same way.
- ArrowLeft steps back through points and Escape resets.

Period filters:

| Period | P&L | Line |
|---|---|---|
| 1D | −$63.11 (−0.63%) | red |
| 1W | −$55.92 (−0.56%) | red |
| 1M | +$365.47 (+3.65%) | green |
| 3M | +$1,252.38 (+12.52%) | green |
| YTD | +$1,226.99 (+12.27%) | green |
| 1Y | +$1,226.99 (+12.27%) | green |
| ALL | +$1,280.25 (+12.80%), labelled "Equity − net deposits · All time" | green |

Sort cycle:

| Step | Label | Colour |
|---|---|---|
| 1 | Recent | white |
| 2 | Highest P&L % | green |
| 3 | Lowest P&L % | red |
| 4 | Highest $ profit | green |
| 5 | Recent | white |

Rows reorder accordingly.

Other interactions:
- Outcome chips are a radio group (`aria-checked`). Counts: All 87, Wins 44, Losses 40.
- Calendar: tapping a day opens its trade list. The $/% toggle switches cells ("+$44" ↔ "+0.44%").

## 13. Responsive and layout audit

An in-page audit ran on all ten primary pages at each width:
- Pages: Home, Trades, ALPHA, Results Overview, Calendar and Statistics, Settings, Markets Crypto, Stocks and Futures.
- Widths: 375, 390, 430, 768, 1280 and 1440.

It checked:
- Horizontal document overflow.
- Elements outside the viewport, respecting clipping containers.
- Overlapping text boxes.
- Clipped dollar figures.
- 2-decimal figures without `$`.
- Any "Available cash" text.

Final result: **0 issues at every width**. Flags that turned out to be false positives were excluded with reasons:
- Items inside collapsed `<details>`.
- Ellipsized names whose overflow box extends past the clip.
- Wrapped inline elements.

The real defects it surfaced are fixed (§3, items 2–4).

## 14–16. Tests, build, type-check

| Check | Result |
|---|---|
| `npx tsc --noEmit -p .` (frontend) | clean |
| `npx vitest run` (frontend) | **305 passed / 305**, 17 files. `alpha.test.tsx` has 68 tests. |
| `npm run build` (frontend) | succeeds. The >500 kB chunk warning predates the redesign. The bundle contains no `REDESIGN_FIXTURE` or `DEMO_UI_REPLAY` marker. |
| `futures-ote` pytest | **51 passed** |
| `node --test tools/demo-replay/test/isolation.test.mjs` | 12/13, identical to the baseline (§18) |
| Worker suite (`npm test` in `worker/`) | §19 |

## 17. Data integrity findings

- **No equity time series exists.**
  - The backend's portfolio history is the last 60 `portfolio_entries` rows.
  - Unrealized P&L and deposit timing are not recorded over time.
  - So no chart can honestly show "total equity at time t".
  - The chart plots cumulative **realized** P&L of closed PAPER trades after fees, and says so under the chart.
  - The headline value is current reported equity.
  - While scrubbing, the P&L and timestamp follow the chart. The value does not, and a note says "Past total equity is not recorded" (status **B**).
- **Period P&L.**
  - ALL = equity − net deposits (authoritative, includes open P&L).
  - Other periods = realized P&L closed within the range.
  - The % is over net deposits.
  - Each basis is labelled ("Realized · Past month", "Equity − net deposits · All time").
- **Missing is not zero.**
  - Unknown equity, fees, stop or target render "N/A", never $0.00. Unit test: the unfunded Home contains no "$0.00".
  - Calendar days before the first PAPER close are "no data", not quiet days (fix #7).
  - A truncated closed-trade list says so, and lifetime totals come from the lifetime aggregate.
- **Separation.**
  - Funded PAPER (legacy ledger plus bot ledger, each trade once) is the only source of portfolio, Trades, Results and the card.
  - Strategy Mirror hypotheticals are never listed.
  - The Alpaca PAPER broker account is shown only on Stocks and in Settings.
  - MFFU and QuantConnect research figures stay on research pages and are never added to the portfolio.
- **Realized vs unrealized.** Wins and Losses are realized only (fix #8). Open-position P&L is labelled as a mark.
- **Fixture consistency note.** The fixture's ALL figure (+$1,280.25, equity − deposits) is not exactly realized (+$1,226.99) plus the three shown open marks. The fixture is synthetic, and the UI shows each figure from its own authoritative field rather than deriving one from another.

## 18. Baseline isolation comparison (`tools/demo-replay/test/isolation.test.mjs`)

Run on a clean detached worktree of `bbcd588` and on this branch's working tree. Both used the same installed `node_modules`, since the lockfiles are identical. The baseline frontend was built first, because the deploy dry-run needs `frontend/dist`.

| | `bbcd588` | this branch |
|---|---|---|
| tests / pass / fail | 13 / 12 / 1 | 13 / 12 / 1 |
| failing test | "deployed Worker → has no broker order submission path" | same |
| reason | `worker/src/webpush.ts makes a non-GET fetch` (Web Push delivery) | same |

- `worker/` is byte-identical between the two (`git diff bbcd588 -- worker` is empty).
- The failure is a pre-existing test limitation: Web Push's POST is not a broker order path.
- As instructed, no Worker code was changed to make it pass.
- The first baseline attempt failed 4 tests only because the fresh worktree had no `node_modules` and no `frontend/dist`. Those were environment gaps, not code differences.

## 19. Worker test suite

`worker/` (source and tests) is byte-identical to `bbcd588`. This branch changed no Worker file.

| Run | Result |
|---|---|
| This branch, full suite (`npm test`) | 354 tests: **345 pass, 0 fail, 9 cancelled**. The 9 are `engine_sync.test.mjs`. Its port guard refused to start because the redesign fixture server was holding 127.0.0.1:8798, by design. |
| This branch, `engine_sync.test.mjs` re-run with the fixture stopped | **9 / 9 pass**, giving 354/354 overall |
| Baseline `bbcd588`, run 1 (while the fixture, four dev servers and a headless browser were still running) | 287 pass, 14 fail, 53 cancelled. The failures are "Worker did not start" / `ECONNREFUSED`. |
| Baseline `bbcd588`, run 2 (machine quiet) | Stopped after 313 tests because the shell ran out of process slots (`fork: Resource temporarily unavailable`). 307 pass. The 6 failures are whole files failing to start within ~100 ms. |

Conclusion:
- The two code trees are identical.
- Every baseline failure is environmental: a fresh worktree under `%TEMP%`, a junctioned `node_modules`, and process exhaustion.
- No baseline run showed a test that passes on this branch but fails on `bbcd588` for code reasons, and none can exist, since the files are the same.
- A clean full baseline run was not achieved on this machine. That is stated rather than assumed.

## 20. Review of modified existing test assertions

| File | Change | Why it is sound |
|---|---|---|
| `terminal.test.tsx` (c0e5004) | Five Home tests render the classic `HomePage` inside the shell (`classicHome`) instead of `/`. | That page and its components still exist and are used elsewhere, so they stay covered. The same guarantees now **also** run on the real `/` route: new tests cover loading (skeleton, no numbers), first-load failure (no numbers, no $0.00, OFFLINE shown) and stale (last figures kept and flagged). |
| `terminal.test.tsx` (c0e5004) | Nav labels: Home, Trades, ALPHA, Results, Settings. Bots and Activity are asserted absent from the nav. | Required by the spec's five destinations. Bots and Activity stay reachable under ALPHA (legacy-routes test). |
| `terminal.test.tsx` (this audit) | Storage exception moved from `alpha/share.ts` to `alpha/prefs.ts`. | Stricter than before. Every storage call must use `KEYS[k]`, the key list must equal the exact eight keys, and no key may look like a credential. No other file may touch storage. |
| `terminal.test.tsx` (this audit) | Settings section-order search starts at `<main`. | The new header contains "Appearance" and "Notifications" links that would otherwise match first. Order is still asserted. |
| `portfolio.test.tsx` (c0e5004 + this audit) | Home asserts "MAIN available" and "Available cash" are **absent**, "Total portfolio value" and "Open positions" present, the unfunded Home shows N/A and never $0.00, and balances remain on `/portfolio`. | Encodes the spec's Available Cash removal and no-fabrication rule. Stricter than the old "Not funded yet" check. |

No assertion was deleted to make a failing test pass. All other existing tests are unchanged.

## 21. Export verification

Real browser downloads through Chrome's download handler:
- landscape: `alpha-terminal-paper-pnl-month-landscape-2026-12-06.png`, 3200×1800.
- square: 2160×2160.
- portrait: 2160×2700.

Each file is a valid PNG on disk. Size is reported in the editor's status line.

Export vs preview: each export was downscaled to the preview canvas size and compared pixel by pixel.

| Format | Mean difference per channel (of 255) | Pixels differing > 48 |
|---|---|---|
| square | 0.65 / 0.90 / 0.75 | 0.33 % |
| portrait | 0.62 / 0.82 / 0.70 | 0.29 % |
| landscape with an uploaded custom background and avatar | 0.69 / 0.91 / 0.64 | 0.37 % |

The differences are resampling noise at text and line edges: same renderer, same config, scale ×2.

Uploads, through the real file inputs:
- A 1200×800 PNG background was re-encoded to JPEG (≤1920 px) and stored.
- A JPEG avatar was re-encoded to a 320 px PNG.
- A text file named `.png` was rejected.

Presets in the browser:
- Save, rename (OK), load (Landscape → Portrait), duplicate and delete all work.
- Restore defaults works.
- Names and the last design persist across a reload.

## 22. Limitations

- **Scrubbing the main value** is blocked by data: the backend has no equity time series (§17). Adding one is a backend change and needs separate approval.
- **Native share sheet** cannot be driven in automation. The download fallback is verified.
- **Safe-area insets** are implemented but were not seen on a notched device.
- **Calendar account filter** is verified with a single fixture account only.
- **Production data.** Rendering against the production Worker was not exercised, by design: no deploy and no production access. The pages use the same endpoints as before.
- **History depth.** History pages depend on how many closed trades the backend returns. The UI states when the list is incomplete.
- **Assistant launcher on mobile.** The floating launcher is hidden under 1024 px. The assistant is reached through ALPHA or a trade.
- **Unrelated worktree.** The `feature/command-center` worktree's uncommitted deletions were left untouched, as instructed.

## 23. Local development (fixture, no production access)

```
node tools/redesign-fixture/server.mjs                        # 127.0.0.1:8798, synthetic PAPER data
set ALPHA_BACKEND_URL=http://127.0.0.1:8798&& npm --prefix frontend run dev -- --port 5187 --strictPort
# empty/unfunded states:
set FIXTURE_EMPTY=1&& set FIXTURE_PORT=8797&& node tools/redesign-fixture/server.mjs
set ALPHA_BACKEND_URL=http://127.0.0.1:8797&& npm --prefix frontend run dev -- --port 5188 --strictPort
```

Then open http://localhost:5187. The fixture is loopback-only and GET-only.

Tests:
- `npm --prefix frontend test` or `npx vitest run` in `frontend/`.
- `npx tsc --noEmit -p frontend`.

## 24. Commit

- One commit on `feature/alpha-redesign` after `c0e5004`, pushed to `origin/feature/alpha-redesign` only.
- Not merged and not deployed.

## 25. Trading behaviour unchanged

No change to:
- Strategies, strategy parameters, execution logic.
- Bot identities (ALPHA-01..04), risk rules, account protections, capital allocation.
- Backtesting methodology, funded-evaluation rules.
- The Worker, D1, the engine, the S3 shadow, the P1 forward engine, the SOL OI collector or any scheduled task.

The redesigned pages are read-only views over existing GET endpoints. External execution remains DISABLED, and everything stays PAPER.
