// ALPHA tab: the strategy side of the terminal in one place. It reuses the existing, tested components unchanged (engine
// status, bot pipeline, live activity) and links to every advanced page (bots, activity, engine, Strategy Mirror, MFFU
// research). It is read-only: nothing here starts, stops or reconfigures a bot or a strategy.

import { Link } from "react-router-dom";
import { openAssistant } from "../askAlpha";
import { BotPipelinePanel } from "../components/BotPipeline";
import { EngineStatusCard } from "../components/EngineStatusCard";
import { ActivityPanel, PipelinePanel } from "../components/HomePanels";
import { useActivity } from "../activity";
import { useFleet } from "../fleetStore";
import { useDash } from "../store";
import { signedMoney } from "../fmt";
import { botMarket } from "./data";

const GROUPS: { title: string; links: { to: string; title: string; sub: string }[] }[] = [
  { title: "Research", links: [
    { to: "/research", title: "Crypto research", sub: "Strategy Mirror: hypothetical replay, never funded" },
    { to: "/research/mffu", title: "Futures research", sub: "Futures strategy research and QuantConnect imports" },
    { to: "/research/mffu", title: "Funded futures research", sub: "MFFU evaluation rules and simulated compliance" },
    { to: "/research/mffu", title: "Historical backtests", sub: "Existing research backtests and their reports" },
    { to: "/research", title: "Research reports", sub: "Hypothetical comparisons, kept apart from PAPER results" },
  ] },
  { title: "Operations", links: [
    { to: "/bots", title: "Bots", sub: "Every bot, its own wallet, risk and pipeline" },
    { to: "/engine", title: "Engine health", sub: "Strategy engine heartbeat, supervisor and ledger check" },
    { to: "/engine", title: "System status", sub: "Market data, Worker and host diagnostics" },
    { to: "/settings#bots", title: "Risk monitoring", sub: "Per-bot dollar risk and account-wide protections (read-only here)" },
    { to: "/activity", title: "Activity", sub: "Signals, fills and exits as they happen" },
  ] },
  { title: "Performance and evidence", links: [
    { to: "/performance", title: "Strategy performance", sub: "Lifetime funded PAPER report with proofs" },
    { to: "/trades/records", title: "Trade evidence", sub: "Orders, fills, rejections, signals and risk decisions" },
    { to: "/mirror", title: "Strategy Mirror", sub: "Hypothetical fills of the original strategy" },
  ] },
];

export function AlphaHubPage() {
  const { state, reconnected } = useDash();
  const { fleet } = useFleet();
  const fleetAvailable = !!fleet?.available;
  const activity = useActivity(reconnected, state.status === "stale" || state.status === "error");
  const bots = fleet?.available ? fleet.bots : [];
  return (
    <div className="ax-page ax-alpha">
      <header className="ax-page-h">
        <div>
          <h1>ALPHA</h1>
          <p className="ax-meta">Research command center · read-only</p>
        </div>
        <button type="button" className="ax-btn ax-btn-accent m-press" onClick={openAssistant}>Ask ALPHA</button>
      </header>

      {bots.length ? (
        <section className="ax-card" aria-label="Bots">
          <header className="ax-card-h"><h2>Bots</h2><span className="ax-count">{bots.length}</span></header>
          <ul className="ax-bots">
            {bots.map((b) => (
              <li key={b.bot_id}>
                <Link to={`/bots/${encodeURIComponent(b.bot_id)}/chart`} className="ax-bot m-press">
                  <span className="ax-bot-id"><b>{b.bot_id}</b><i>{botMarket(b)} · {b.status}{b.entries_paused ? " · entries paused" : ""}</i></span>
                  <span className={`ax-bot-pnl t-${b.paper.net_usd > 0 ? "pos" : b.paper.net_usd < 0 ? "neg" : "flat"}`}>{signedMoney(b.paper.net_usd)}<i>{b.paper.trades} trades</i></span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <div className="ax-alpha-grid">
        {fleetAvailable ? <EngineStatusCard /> : <PipelinePanel state={state} mirror={activity.mirror} />}
        {fleetAvailable ? null : <BotPipelinePanel />}
        <ActivityPanel activity={activity} />
      </div>

      {GROUPS.map((g) => (
        <nav key={g.title} className="ax-links" aria-label={g.title}>
          <h3 className="ax-h3">{g.title}</h3>
          {g.links.map((l) => (
            <Link key={l.title} to={l.to} className="ax-row-link">{l.title} <span>{l.sub} →</span></Link>
          ))}
        </nav>
      ))}
      <p className="ax-note">Read-only: nothing on this page starts, stops or reconfigures a bot, a strategy or an order.</p>
    </div>
  );
}
