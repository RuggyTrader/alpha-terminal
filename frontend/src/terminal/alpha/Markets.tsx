// Market dashboards behind the Home shortcuts. Each keeps its accounts separate:
//   Crypto  – the funded ALPHA PAPER crypto positions, bots, history and research.
//   Stocks  – the separate optional Alpaca PAPER broker account (read-only), or an honest empty state.
//   Futures – research only (MFFU simulation, backtests, simulated funded performance). Hypothetical futures evaluation
//             balances are never added to the main portfolio.

import { Link, Navigate, useParams } from "react-router-dom";
import { money, NA, signedMoney } from "../fmt";
import { useFleet } from "../fleetStore";
import { useDash } from "../store";
import { botMarket, botStateText, useAlphaAccount } from "./data";
import { MarketIcon } from "./glyphs";
import { OpenPositions } from "./HomeV2";
import { computeStats, type AssetClass, assetClassOf } from "./model";

const isAsset = (v: string | undefined): v is AssetClass => v === "crypto" || v === "stocks" || v === "futures";
const LABEL: Record<AssetClass, string> = { crypto: "Crypto", stocks: "Stocks", futures: "Futures" };
const LEDGER_NOUN: Record<AssetClass, string> = { crypto: "crypto", stocks: "stock", futures: "futures" };

function Links({ items }: { items: { to: string; title: string; sub: string }[] }) {
  return <nav className="ax-links">{items.map((l) => <Link key={l.to + l.title} to={l.to} className="ax-row-link">{l.title} <span>{l.sub} →</span></Link>)}</nav>;
}

function Summary({ asset }: { asset: AssetClass }) {
  const acct = useAlphaAccount();
  const closed = acct.closed.filter((t) => assetClassOf(t.symbol) === asset);
  const s = computeStats(closed);
  const open = acct.open.filter((x) => x.asset === asset);
  return (
    <>
      <h2 className="ax-source">ALPHA PAPER ledger · {LEDGER_NOUN[asset]} trades</h2>
      <div className="ax-tiles ax-tiles-3">
        <div className="ax-tile"><span>Realized P&amp;L</span><b className={s.trades ? `t-${s.netPnl > 0 ? "pos" : s.netPnl < 0 ? "neg" : "flat"}` : "na"}>{s.trades ? signedMoney(s.netPnl) : NA}</b><i>{s.trades} closed · after fees</i></div>
        <div className="ax-tile"><span>Open positions</span><b>{open.length}</b></div>
        <div className="ax-tile"><span>Win rate</span><b className={s.winRate === null ? "na" : ""}>{s.winRate === null ? NA : `${s.winRate.toFixed(1)}%`}</b></div>
      </div>
      <OpenPositions items={open} />
      {!acct.completeHistory && acct.closed.length ? <p className="ax-note">Based on the closed trades returned; lifetime totals are in Results.</p> : null}
    </>
  );
}

export function MarketPage() {
  const { asset } = useParams();
  const { state } = useDash();
  const { fleet } = useFleet();
  if (!isAsset(asset)) return <Navigate to="/" replace />;
  const bots = (fleet?.available ? fleet.bots : []).filter((b) => assetClassOf(b.symbol) === asset);
  const broker = state.data?.broker;

  return (
    <div className="ax-page">
      <header className="ax-page-h">
        <div className="ax-market-h"><span className="ax-short-ic" aria-hidden><MarketIcon kind={asset} /></span><h1>{LABEL[asset]}</h1></div>
        <Link to={`/trades?asset=${asset}`} className="ax-btn">History</Link>
      </header>

      {asset === "crypto" ? (
        <>
          <p className="ax-meta">Funded ALPHA PAPER account · crypto only</p>
          <Summary asset="crypto" />
          {bots.length ? (
            <section className="ax-card" aria-label="Crypto bots">
              <header className="ax-card-h"><h2>Bots</h2><span className="ax-count">{bots.length}</span></header>
              <ul className="ax-bots">{bots.map((b) => (
                <li key={b.bot_id}><Link to={`/bots/${encodeURIComponent(b.bot_id)}/chart`} className="ax-bot"><span className="ax-bot-id"><b>{b.bot_id}</b><i>{botMarket(b)} · {botStateText(b)}</i></span><span className={`ax-bot-pnl t-${b.paper.net_usd > 0 ? "pos" : b.paper.net_usd < 0 ? "neg" : "flat"}`}>{signedMoney(b.paper.net_usd)}<i>{b.paper.trades} trades</i></span></Link></li>
              ))}</ul>
            </section>
          ) : null}
          <Links items={[
            { to: "/portfolio", title: "Crypto portfolios", sub: "Wallets, allocation and ledger history" },
            { to: "/bots", title: "Bots", sub: "Every bot, its wallet, risk and pipeline" },
            { to: "/trades?asset=crypto", title: "Trading history", sub: "Every crypto PAPER trade" },
            { to: "/research", title: "Crypto research", sub: "Strategy Mirror: hypothetical, never funded" },
          ]} />
        </>
      ) : asset === "stocks" ? (
        <>
          <p className="ax-meta">Separate optional Alpaca PAPER broker account · read-only · not used by the strategies</p>
          {broker?.account ? (
            <div className="ax-tiles ax-tiles-3">
              <div className="ax-tile"><span>Broker equity</span><b>{money(Number(broker.account.equity))}</b><i>Alpaca PAPER</i></div>
              <div className="ax-tile"><span>Positions</span><b>{broker.positions.length}</b></div>
              <div className="ax-tile"><span>Status</span><b>{String(broker.account.status ?? NA)}</b></div>
            </div>
          ) : (
            <p className="ax-empty">No stock broker account information is available. The optional Alpaca PAPER account is not connected on this backend{broker?.errors.length ? ` (${broker.errors[0].code})` : ""}.</p>
          )}
          <Summary asset="stocks" />
          <Links items={[
            { to: "/trades?asset=stocks", title: "Trading history", sub: "Stock PAPER trades in the ALPHA ledger" },
            { to: "/settings", title: "Data connections", sub: "Broker connection status" },
          ]} />
        </>
      ) : (
        <>
          <p className="ax-meta">ALPHA PAPER futures trades, futures research and MFFU simulation. Hypothetical evaluation balances are never part of the portfolio value.</p>
          <Summary asset="futures" />
          <Links items={[
            { to: "/research/mffu", title: "MFFU simulation", sub: "Funded futures evaluation research, rules and compliance" },
            { to: "/research/mffu", title: "Backtests", sub: "Existing QuantConnect research backtests and imports" },
            { to: "/research", title: "Strategy research", sub: "Strategy Mirror and hypothetical comparisons" },
            { to: "/performance", title: "Risk metrics", sub: "Drawdown, profit factor and proofs of funded PAPER" },
            { to: "/research/mffu", title: "Simulated funded performance", sub: "Hypothetical, kept apart from the portfolio" },
          ]} />
        </>
      )}
    </div>
  );
}
