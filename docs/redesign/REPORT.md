# ALPHA TERMINAL frontend redesign — implementation report

Branch `feature/alpha-redesign`, based on `research/futures` @ `bbcd588`. A local annotated tag
`baseline/redesign-2026-12-06` marks the base, and `origin/research/futures` keeps it on the remote.
Nothing was merged into `main` or deployed. No strategy, bot, risk setting, Worker or engine file was changed.

## Specification source

The "comprehensive approved implementation specification" was not available in this workspace. I searched local
session transcripts, artifacts, branches and worktrees. I implemented every requirement the owner listed in the request
(below) without inventing new design direction. Where a detail was unspecified, the choice is listed under "Decisions".

| Requirement | Where |
|---|---|
| Pure black and orange identity | `alpha/alpha.css`. Token overrides on `:root[data-skin="alpha"]` give `#000` backgrounds and an `#ff7a00` accent. They apply to every page, including advanced ones. |
| Five destinations: Home, Trades, ALPHA, Results, Settings | `AppShell.tsx` `NAV`. Advanced pages highlight their parent tab (bots, activity, engine, mirror and research → ALPHA; performance → Results; portfolio → Settings). |
| Robinhood-inspired portfolio Home | `alpha/HomeV2.tsx` |
| Phantom-style rolling digits | `alpha/Rolling.tsx`. Each digit is a 0–9 strip keyed from the right. |
| Portfolio dollars 320 ms, cents 95 ms, P&L 260 ms | `MOTION` in `alpha/model.ts`. Verified in the browser through computed `transition-duration` (0.32s / 0.095s / 0.26s). |
| Opening green/red flash 950 ms | `useOpeningFlash` plus `pf-flash-up/down 950ms`. Measured in the browser: applied at load, removed after ~959 ms. |
| Interactive chart with historical scrubbing | `alpha/PortfolioChart.tsx`. Pointer drag, touch, mouse hover, arrow keys and Escape work, and the header shows the scrubbed value, change and date. Ranges are 1D, 1W, 1M, 3M, 1Y and ALL. |
| Crypto, Stocks and Futures shortcuts | Home tiles link to `/trades?asset=…` and show open/closed counts and net P&L per class. |
| Expandable open positions | Home "Open positions" shows legacy ledger and bot-ledger positions. Each row expands to entry, mark, stop, target, opened time, market and proof link. |
| Available Cash section removed | Home no longer renders `WalletOverview` ("MAIN available"). Balances remain at Settings → Portfolio (`/portfolio`). |
| Trade filtering and a single cycling sort button | `alpha/TradesV2.tsx`. Filters cover search, status, market, direction and outcome. One button cycles Newest → Oldest → P&L high→low → P&L low→high → Symbol A→Z. |
| Results with separate Overview, Calendar and Statistics tabs | `alpha/ResultsV2.tsx` (`?tab=`) |
| Advanced P&L share editor with saved presets and image export | `alpha/ShareEditor.tsx` and `alpha/share.ts`. See the share editor section below. |
| Responsive mobile and desktop | Mobile uses a bottom bar. At ≥1024 px a fixed left sidebar replaces it and Home becomes two columns. The calendar, tiles and share editor reflow. |

### Share editor

- Options:
  - Period: Today, 7 days, 30 days, Year to date or All time.
  - Layout: Square 1080², Story 1080×1920 or Wide 1600×900.
  - Background: pure black, ember glow or terminal grid.
  - Four accent colours.
  - Seven field toggles, including hiding dollar amounts for percent-only sharing.
  - Editable title and caption.
- Presets live in this browser's `localStorage` under one key, `alpha.share.presets.v1`, with a maximum of 12. Saving a name that already exists replaces that preset. Presets are sanitized on load.
- Export draws a local canvas PNG and downloads it, or uses the native share sheet on touch devices. Nothing is uploaded.
- Every card carries "PAPER TRADING · SIMULATED · NOT REAL MONEY".

## Preserved

- **MFFU research page and importer compatibility.** `/research/mffu` is unchanged and linked from ALPHA (screenshot 19). Verification:
  - `mffu.test.tsx`: 4/4 pass.
  - `futures-ote` Python suite: 51/51 pass, including `tests/test_qc.py` (QuantConnect streaming, ATQC1 export/import, `qc_import --publish` into `frontend/public/research/mffu-dashboard.json`).
  - No file under `futures-ote/` or `frontend/public/research/` was changed.
- **Trading functionality, strategies, account separation, bot identities and risk protections.**
  - No changes to `worker/`, `engine/`, `backend/` or `futures-ote/`.
  - All previous pages keep their routes: bots, bot charts, proofs, activity, engine, mirror, portfolio, settings.
  - The previous Trades page (signals, risk decisions, order intents, per-bot records) is now at `/trades/records`, linked from Trades.
  - The new pages are read-only. They never call an owner action endpoint.
- **Funded vs hypothetical separation.** The new views use the same funded set as before: legacy ALPHA PAPER ledger plus bot ledger, each trade once. Strategy Mirror results are never listed or added.

## Decisions (not specified; chosen conservatively)

1. **Portfolio chart history.** The chart starts at funded capital plus cumulative ledger-net realized P&L, stepping only at real closes. Its last point is the Worker-reported equity, which includes open P&L. Funding deposits are not replayed over time: the first point uses current net funding.
2. **Opening flash direction.** The flash follows today's change (current equity vs. the value at local midnight), as Robinhood does. The change line under the value follows the selected range.
3. **Open P&L on bot-ledger positions.** It is computed at the last mark, before the exit fee, and labelled that way. For futures it shows N/A, because the bot record has no contract multiplier (e.g. $2/pt for MNQ).
4. **Theme picker.** The black and orange identity applies on every device, so Settings → Appearance now explains this instead of showing Light/Dark/System. `theme.ts` and its stored key are unchanged.
5. **Asset classes.** These come from the symbol:
   - Crypto: pairs and known coins.
   - Futures: CME roots and contract codes.
   - Stocks: everything else.
6. **Calendar days** use the device time zone and the close time.

## Tests

| Check | Result |
|---|---|
| `npx tsc --noEmit` | clean |
| `npx vitest run` | **273 passed**: 237 existing + 36 new in `alpha/alpha.test.tsx`. 7 existing assertions were updated for the redesign (see below). |
| `npx vite build` | succeeds. The bundle has no `REDESIGN_FIXTURE` or `DEMO_UI_REPLAY` marker. The >500 kB chunk warning was already there. |
| `node --test tools/demo-replay/test/isolation.test.mjs` | 12/13. The one failure, "Worker has no broker order submission path", flags `worker/src/webpush.ts` (a non-GET push-notification fetch). This branch does not touch the Worker, so the result is the same on the baseline. |
| `futures-ote` pytest | 51/51 |

Updated existing tests:

- `terminal.test.tsx`
  - The five Home tests now render the pre-redesign `HomePage` inside the shell directly, because that page is no longer `/`. This keeps its components covered.
  - The nav assertion now expects the five destinations.
  - The "never stores credentials" test gained one audited exception: `alpha/share.ts` may only `getItem`/`setItem` the `PRESET_KEY`.
- `portfolio.test.tsx`: the Home summary-card test now asserts that Available Cash / "MAIN available" is **absent** from Home and that balances remain on `/portfolio`.

## Browser verification

- Built-in browser, Vite dev server and `tools/redesign-fixture/server.mjs`.
- The fixture server is loopback-only and GET-only. It serves deterministic synthetic PAPER data tagged `REDESIGN_FIXTURE`, and `FIXTURE_EMPTY=1` serves an unfunded account.
- Mobile was tested at 375×812 and desktop at 1440×900. The pages had no console errors. The only failed requests were `/api/dashboard/mirror/overview` 404s, which the fixture does not serve and the existing activity panel handles.
- **The screenshots show fixture data, not account results.**
- Defects found and fixed during browser checks:
  - Missing space before the percentage.
  - Flash timer cancelled by effect re-runs (React StrictMode).
  - Share dialog trapped under the nav; now rendered in a portal.
  - Share-card caption overlapping the stats.
  - Calendar cell amounts truncated on mobile.
  - Nav grid still sized for six items.
  - Sidebar items not filling the sidebar.
  - Duplicate disclaimer.
  - Futures P&L ignoring the contract multiplier.

Screenshots (`screenshots/`):

| # | View |
|---|---|
| 01 | Mobile Home |
| 02 | Opening flash, mid-animation |
| 03 | Scrubbing |
| 04 | Expanded position |
| 05 | Trades: Futures, P&L high→low |
| 06 | ALPHA |
| 07–09 | Results Overview, Calendar, Statistics |
| 10–11 | Share editor, default and customized preset |
| 12–13 | Empty or unfunded states |
| 14–19 | Desktop Home, Calendar, Trades, ALPHA, Share editor, MFFU research |

## Remaining limitations

- The written approved specification was not available. Visual details beyond the listed requirements may differ from it, and the owner should compare.
- History is limited by what the backend returns:
  - The chart, calendar and statistics use the closed-trade list the backend returns (legacy list plus up to 50 recent bot-ledger closes).
  - When that list is incomplete, the pages say so.
  - Lifetime headline figures use the authoritative lifetime aggregate.
- Funding changes over time are not replayed in the chart.
- Native share-sheet export only runs on touch devices. On desktop the export downloads the PNG. The download itself was not clicked during verification; blob generation was verified (valid PNG, 1080×1080).
- Not verified against the production Worker, by design: no deploy and no production access. Real-data rendering depends on the same endpoints the previous Home and Performance pages used.
- Stale worktree note: `feature/command-center` (scratchpad `ui-wt`) has 324 uncommitted deletions. Every tracked .png/.jpg/.json/.txt/.css/.svg/.html/.ico/.csv file is gone and all code files remain. This looks like a file-type cleanup of the %TEMP% folder, not a git operation. Commit `de6fd2c` is intact on `origin`, so everything is recoverable. It was left untouched as instructed. This redesign worktree lives outside %TEMP% (`~/AlphaTerminal/redesign/repo`) to avoid the same risk.
