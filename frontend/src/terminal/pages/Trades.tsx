import type React from "react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { BotChips, BotTradesView } from "../components/BotTradesView";
import { AllBotTrades } from "../components/AllBotTrades";
import { useFleet } from "../fleetStore";
import { tradeFilter } from "../botTrades";
import { AlertCard } from "../components/AlertCard";
import { OrderIntentCard } from "../components/OrderIntentCard";
import { RiskDecisionCard } from "../components/RiskDecisionCard";
import { TradeCard } from "../components/TradeCard";
import { EmptyState, SectionHeader, SkeletonCards, StatusBadge } from "../components/ui";
import { AnimatedList } from "../motion";
import { useDash } from "../store";

export type TradesTab = "alerts" | "risk" | "orders" | "history";

const TABS: { id: TradesTab; label: string }[] = [
  { id: "alerts", label: "Signals" },
  { id: "risk", label: "Risk" },
  { id: "orders", label: "Orders" },
  { id: "history", label: "History" },
];

/** The legacy single-engine records (signals, risk decisions, order intents): folded away once the bot stages exist. */
function LegacyFold({ unified, children }: { unified: boolean; children: React.ReactNode }) {
  return unified ? <details className="bot-details"><summary>Legacy engine records (signals, risk decisions, order intents)</summary>{children}</details> : <>{children}</>;
}

export function TradesPage({ initialTab = "alerts" }: { initialTab?: TradesTab }) {
  const { state } = useDash();
  const [params] = useSearchParams();
  const filter = tradeFilter(params);
  const filtered = filter.bot !== null || filter.signal !== null;
  const { fleet } = useFleet();
  // With a bot registry, ONE all-bot view (every bot, legacy ALPHA-02 included, each trade once) replaces the legacy
  // History tab; the legacy signal / risk / intent records stay available below it. Without it (schema 6), unchanged.
  const unified = !!fleet?.available;
  const tabs = unified ? TABS.filter((t) => t.id !== "history") : TABS;
  const [tab, setTab] = useState<TradesTab>(unified && initialTab === "history" ? "alerts" : initialTab);
  const d = state.data;
  const c = d?.counts;
  const loading = state.status === "loading" && !d;
  const idx = tabs.findIndex((t) => t.id === tab);

  return (
    <div className="page-narrow">
      <h1 className="page-title">Trades</h1>
      <BotChips base="/trades/records" active={filter.bot} />
      {filtered ? <BotTradesView filter={filter} /> : null}
      {!filtered && unified ? <AllBotTrades initial={initialTab === "orders" ? "pending" : "completed"} /> : null}
      {filtered ? null : <LegacyFold unified={unified}>
      <div className="seg" role="tablist" style={{ ["--i" as string]: idx }}>
        <span className="seg-pill" aria-hidden />
        {tabs.map((t) => (
          <button key={t.id} type="button" role="tab" className={`m-press${tab === t.id ? " on" : ""}`} aria-selected={tab === t.id} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </div>

      {tab === "alerts" ? (
        <section aria-label="Alerts" className="m-fade">
          <SectionHeader
            title="Signals"
            right={c ? <span className="muted-s">{c.alerts.total} total · {c.alerts.rejected} rejected · {c.alerts.duplicates} dup</span> : null}
          />
          {loading ? <SkeletonCards count={3} /> : !d ? <EmptyState title="No data" />
            : d.recent.alerts.length === 0 ? <EmptyState title="No signals yet">Signals received by the Worker will appear here.</EmptyState>
            : <AnimatedList items={d.recent.alerts} getKey={(a) => String(a.id)} render={(a) => <AlertCard a={a} />} />}
        </section>
      ) : null}

      {tab === "risk" ? (
        <section aria-label="Risk decisions" className="m-fade">
          <SectionHeader
            title="Risk decisions"
            right={c ? <span className="muted-s">{c.risk.approved} approved · {c.risk.rejected} rejected</span> : null}
          />
          {loading ? <SkeletonCards count={3} /> : !d ? <EmptyState title="No data" />
            : d.recent.risk.length === 0 ? <EmptyState title="No risk decisions yet">Decisions from the PAPER risk engine will appear here.</EmptyState>
            : <AnimatedList items={d.recent.risk} getKey={(r) => String(r.id)} render={(r) => <RiskDecisionCard r={r} />} />}
        </section>
      ) : null}

      {tab === "orders" ? (
        <section aria-label="Order intents" className="m-fade">
          <SectionHeader title="Order intents" sub={<StatusBadge tone="warn" className="m-pop">DRY RUN — NO BROKER ORDER SUBMITTED</StatusBadge>} />
          {loading ? <SkeletonCards count={3} /> : !d ? <EmptyState title="No data" />
            : d.recent.orders.length === 0 ? <EmptyState title="No dry-run order intents yet">Approved alerts are recorded here as intents only.</EmptyState>
            : <AnimatedList items={d.recent.orders} getKey={(o) => String(o.id)} render={(o) => <OrderIntentCard o={o} />} />}
        </section>
      ) : null}

      {tab === "history" && !unified ? (
        <section aria-label="Trade history" className="m-fade">
          <SectionHeader
            title="Trade history"
            sub={<Link className="link" to="/performance">Verified performance →</Link>}
            right={c && c.trades.total > 0 ? <span className="muted-s">{c.trades.open} open · {c.trades.closed} closed</span> : null}
          />
          {loading ? <SkeletonCards count={2} /> : !d ? <EmptyState title="No data" />
            : d.recent.trades.length === 0 ? <EmptyState title="No completed ALPHA PAPER trades yet.">A trade is recorded when a simulated position is fully closed.</EmptyState>
            : <AnimatedList items={d.recent.trades} getKey={(t) => String(t.id)} render={(t) => <TradeCard t={t} />} />}
        </section>
      ) : null}
      </LegacyFold>}
    </div>
  );
}
