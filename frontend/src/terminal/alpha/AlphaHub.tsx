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

const LINKS: { to: string; title: string; sub: string }[] = [
  { to: "/bots", title: "Bots", sub: "Every bot, its wallet, risk and pipeline" },
  { to: "/activity", title: "Activity", sub: "Signals, fills and exits as they happen" },
  { to: "/engine", title: "Engine", sub: "Strategy engine health and heartbeat" },
  { to: "/mirror", title: "Strategy Mirror", sub: "Hypothetical replay of the strategy (never funded)" },
  { to: "/research/mffu", title: "MFFU research", sub: "Futures prop-firm compliance research results" },
  { to: "/performance", title: "Verified performance", sub: "Lifetime funded PAPER report with proofs" },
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
          <p className="ax-meta">Strategy engine and PAPER bots · read-only view</p>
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
                  <span className="ax-bot-id"><b>{b.bot_id}</b><i>{b.symbol} · {b.timeframe}m · {b.status}{b.entries_paused ? " · entries paused" : ""}</i></span>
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

      <nav className="ax-links" aria-label="ALPHA pages">
        {LINKS.map((l) => (
          <Link key={l.to} to={l.to} className="ax-row-link">{l.title} <span>{l.sub} →</span></Link>
        ))}
      </nav>
    </div>
  );
}
