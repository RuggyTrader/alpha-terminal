// Settings, in the approved structure:
//   1 Account & wallets   2 Bots & risk   3 Notifications   4 Appearance   5 P&L card   6 Data connections   7 Security   8 Advanced
// Editable values say so and link to where they are changed (with the passphrase); everything else is read-only.
// Broker configuration, infrastructure and diagnostics live under Advanced. No credential is ever shown.

import { AssetLogo } from "../components/AssetLogo";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAlphaAccount } from "../alpha/data";
import { useMotionPreference } from "../alpha/motionPref";
import { loadNotifyPrefs, NOTIFY_CATEGORIES, saveNotifyPrefs, type NotifyCategory } from "../alpha/notify";
import { loadPresets } from "../alpha/share";
import { ShareEditor } from "../alpha/ShareEditor";
import { Icon } from "../../components/icons";
import { engineStatus } from "../bots";
import { connectionLabel } from "../classify";
import { clock, costMoney, money, NA, signedMoney, stamp } from "../fmt";
import { candleAgeSeconds, markets } from "../health";
import { useFleet } from "../fleetStore";
import { StatusBadge } from "../components/ui";
import { useDash } from "../store";
import { PAPER_FILL_DISCLOSURE } from "../disclosures";
import { NotificationSettings } from "../components/NotificationSettings";
import { WalletOverview } from "../components/WalletOverview";
import { TRIAL_DISPLAY_NAME } from "../botNames";

function Group({ n, title, sub, children, id }: { n: number; title: string; sub?: string; children: ReactNode; id?: string }) {
  return (
    <section className="sg" aria-label={title} id={id}>
      <h2 className="sg-t"><span className="sg-n">{n}</span>{title}</h2>
      {sub ? <p className="sg-sub">{sub}</p> : null}
      <div className="card sg-card">{children}</div>
    </section>
  );
}

function Row({ k, children, edit }: { k: string; children: ReactNode; edit?: boolean }) {
  return (
    <div className="li">
      <span>{k}{edit ? <i className="sg-edit"> · editable</i> : null}</span>
      <b>{children}</b>
    </div>
  );
}

/** A collapsed advanced block: closed by default so the page stays short. */
function Fold({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="sg-fold">
      <summary>{title}</summary>
      <div className="sg-fold-in">{children}</div>
    </details>
  );
}

/** One black-and-orange identity on every device (no theme picker); motion follows the device or can be reduced here. */
function AppearanceGroup() {
  const [motion, setMotion] = useMotionPreference();
  return (
    <section className="sg" aria-label="Appearance" id="appearance">
      <h2 className="sg-t"><span className="sg-n">4</span>Appearance</h2>
      <p className="sg-sub">ALPHA TERMINAL uses its black and orange theme on every device.</p>
      <div className="card sg-card">
        <div className="li li-wrap">
          <span>Motion<i className="sg-edit"> · this device</i><small className="sg-small">Rolling numbers, the opening flash, chart and win-rate animations</small></span>
          <div className="ax-unit" role="radiogroup" aria-label="Motion">
            <button type="button" role="radio" aria-checked={motion === "system"} className={motion === "system" ? "on" : ""} onClick={() => setMotion("system")}>Device setting</button>
            <button type="button" role="radio" aria-checked={motion === "reduce"} className={motion === "reduce" ? "on" : ""} onClick={() => setMotion("reduce")}>Reduced</button>
          </div>
        </div>
      </div>
    </section>
  );
}

/** In-app bell categories (this device). Phone push notifications have their own settings below. */
function InAppNotifications() {
  const [prefs, setPrefs] = useState(() => loadNotifyPrefs());
  const toggle = (id: NotifyCategory, on: boolean) => {
    const next = { ...prefs, off: on ? prefs.off.filter((x) => x !== id) : [...prefs.off, id] };
    setPrefs(next); saveNotifyPrefs(next);
    window.dispatchEvent(new Event("alpha:notify-prefs"));
  };
  return (
    <div className="card sg-card">
      <p className="li-note">The bell in the header lists these events as they are reported. Nothing is invented.</p>
      {NOTIFY_CATEGORIES.map((c) => (
        <label key={c.id} className="remember nt-row">
          <input type="checkbox" checked={!prefs.off.includes(c.id)} onChange={(e) => toggle(c.id, e.target.checked)} />
          <span className="remember-switch" aria-hidden />
          <span className="remember-text"><b>{c.label}</b><small>{c.sub}</small></span>
        </label>
      ))}
    </div>
  );
}

function CardGroup() {
  const acct = useAlphaAccount();
  const [open, setOpen] = useState(false);
  const n = loadPresets().length;
  return (
    <Group n={5} title="P&L card" sub="Design of the shareable PAPER P&L image. Figures always come from verified trades." id="pnl-card">
      <Row k="Saved presets">{n}</Row>
      <div className="li"><span>Backgrounds, fonts, layout, identity and presets<i className="sg-edit"> · editable</i></span>
        <button type="button" className="btn btn-sm m-press" onClick={() => setOpen(true)} disabled={!acct.closed.length}>Customize →</button></div>
      {!acct.closed.length ? <p className="li-note">Available after the first closed PAPER trade.</p> : null}
      {open ? <ShareEditor trades={acct.closed} funded={acct.funded} onClose={() => setOpen(false)} /> : null}
    </Group>
  );
}

export function SettingsPage({ now = Date.now() }: { now?: number }) {
  const { state, signOut, doSignOut } = useDash();
  const { fleet } = useFleet();
  const d = state.data;
  const p = d?.portfolio ?? null;
  const t = p?.totals ?? null;
  const a = d?.broker.account ?? null;
  const acctErr = d?.broker.errors.find((e) => e.source === "account");
  const conn = connectionLabel(state);
  const lim = p?.limits ?? null;
  const age = candleAgeSeconds(d, now);
  const mk = markets(d, now);
  const bots = fleet?.available ? fleet.bots.filter((b) => b.status !== "DISABLED") : [];
  const loc = useLocation();
  useEffect(() => {
    if (!loc.hash) return;
    document.getElementById(loc.hash.slice(1))?.scrollIntoView({ block: "start" });
  }, [loc.hash]);

  return (
    <div className="page-narrow m-stagger">
      <h1 className="page-title">Settings</h1>

      {d?.portfolio ? <WalletOverview portfolio={d.portfolio} paper={d.paper} feedStale={state.status === "stale" || state.status === "error"} /> : null}
      <Group n={1} title="Account & wallets" sub="Simulated PAPER money: not cash, cannot be withdrawn.">
        <Row k="Account">ALPHA PAPER (internal ledger)</Row>
        <Row k="Account equity">{t ? money(t.book_balance_usd) : NA}</Row>
        {fleet?.available && fleet.main ? <Row k="MAIN wallet (unallocated)">{money(fleet.main.available_usd)}</Row> : null}
        {bots.filter((b) => b.ledger_api === "bot" || b.status === "ACTIVE").map((b) => (
          <div key={b.bot_id} className="li"><span><AssetLogo of={b.symbol} size={16} className="inline-logo" />{b.name} wallet</span><b>{money(b.balances.available_usd + b.balances.reserved_usd)}</b></div>
        ))}
        <Row k="Net realized P&L">{t ? signedMoney(t.net_realized_pnl_usd ?? t.realized_pnl_usd) : NA}</Row>
        <div className="li"><span>Add PAPER capital, allocate to bots, history<i className="sg-edit"> · editable</i></span><Link className="link" to="/portfolio">Wallets →</Link></div>
      </Group>

      <Group n={2} id="bots" title="Bots & risk" sub="Each bot trades its own wallet. Dollar risk and pausing are changed on the bot (passphrase required).">
        {bots.length ? bots.map((b) => {
          const es = engineStatus(b, now);
          return (
            <div key={b.bot_id} className="li li-wrap">
              <span><AssetLogo of={b.symbol} size={16} className="inline-logo" /><b>{b.name}</b> · {b.symbol.replace(/USD$/, "")} {b.timeframe} · risk {money(b.risk_usd)}<i className="sg-edit"> · editable</i>
                {" · "}{b.ledger_api === "bot" ? "LONG + SHORT" : "LONG only (upgrade pending)"}</span>
              <StatusBadge tone={es.tone} dot>{es.label}</StatusBadge>
            </div>
          );
        }) : <Row k="Bots">{fleet ? "No bot registry on this backend (schema 6)" : NA}</Row>}
        <div className="li"><span>Edit dollar risk, pause or resume a bot</span><Link className="link" to="/bots">Bots →</Link></div>
        <Fold title="Account-wide protections (read-only, enforced by the Worker)">
          <Row k="Maximum order size">{lim?.max_order_notional_usd ? money(lim.max_order_notional_usd) : NA}</Row>
          <Row k="Maximum total exposure">{lim?.max_total_exposure_usd ? money(lim.max_total_exposure_usd) : NA}</Row>
          <Row k="Maximum open positions">{lim?.max_open_positions ?? NA}</Row>
          <Row k="Daily loss limit">{lim?.daily_loss_limit_usd ? money(lim.daily_loss_limit_usd) : NA}</Row>
          <p className="li-note">Every order also needs enough capital in its own bot wallet; an oversized order is reduced to fit, and refused only if even the minimum size is unaffordable.</p>
        </Fold>
      </Group>

      <section className="sg" aria-label="Notifications" id="notifications">
        <h2 className="sg-t"><span className="sg-n">3</span>Notifications</h2>
        <InAppNotifications />
        <h3 className="sg-h3">Phone push notifications</h3>
        <NotificationSettings />
      </section>

      <AppearanceGroup />

      <CardGroup />

      <Group n={6} title="Data connections" sub="Where the figures come from. Diagnostics for each connection are in the last section." id="data">
        <Row k="ALPHA Worker (PAPER ledger)"><StatusBadge tone={conn.tone} dot>{conn.text}</StatusBadge></Row>
        <Row k="Crypto market data · Kraken"><StatusBadge tone={mk[0].tone}>{mk[0].state}</StatusBadge></Row>
        <Row k="Stocks broker · Alpaca PAPER (optional)">{!d ? NA : a ? "connected (read-only)" : acctErr?.code === "BROKER_NOT_CONFIGURED" ? "not configured" : acctErr?.code ?? "unavailable"}</Row>
        <Row k="Real-money trading">{d ? (d.enable_trading || d.broker_submission ? <StatusBadge tone="bad">ON</StatusBadge> : "Disabled") : NA}</Row>
      </Group>

      <Group n={7} title="Security">
        <Row k="This browser"><StatusBadge tone="ok">SIGNED IN</StatusBadge></Row>
        <Row k="Money actions">Need the passphrase again, every time</Row>
        <Row k="Secrets">Kept on the server only; never shown here</Row>
        <div className="li">
          <span>Sign out of this browser</span>
          <button type="button" className="btn btn-sm btn-ghost m-press" onClick={doSignOut} disabled={signOut.busy}>
            <Icon name="logout" size={15} /> {signOut.busy ? "Signing out…" : "Sign out"}
          </button>
        </div>
      </Group>

      <Group n={8} title="Advanced" sub="Diagnostics, research and optional integrations. Nothing here is needed day to day.">
        <div className="li"><span>Engine diagnostics (host, supervisor, ledger check, health)</span><Link className="link" to="/engine">Engine →</Link></div>
        <div className="li"><span>Research: Strategy Mirror and hypothetical comparisons (never actual PAPER results)</span><Link className="link" to="/research">Research →</Link></div>
        <div className="li"><span>Research trial: {TRIAL_DISPLAY_NAME} (BTC daily trend forward trial, its own research account)</span><Link className="link" to="/research/trial">Trial →</Link></div>
        <div className="li"><span>Research: S3 shadow test (simulated research account, BTC + ETH; start it here)</span><Link className="link" to="/research/trial">S3 shadow →</Link></div>
        <div className="li"><span>Research: MFFU funded-account simulator (SIMULATED; external execution DISABLED)</span><Link className="link" to="/research/mffu">MFFU research →</Link></div>
        <Fold title="Execution costs (read-only)">
          <Row k="Bot ledger fee model">Ndax-equivalent 0.20% per fill</Row>
          {!p ? <Row k="Legacy cost profile">{NA}</Row>
            : !p.costs ? <Row k="Legacy cost profile"><StatusBadge tone="muted">NOT AVAILABLE ON THIS WORKER</StatusBadge></Row>
            : p.costs.invalid ? <Row k="Legacy cost profile"><StatusBadge tone="bad">INVALID: {p.costs.profile ?? "unset"}</StatusBadge></Row>
            : (
              <>
                <Row k="Legacy cost profile">{p.costs.name}</Row>
                <Row k="Maker fee (inferred: limit entry, take-profit)">{p.costs.maker_pct}%</Row>
                <Row k="Taker fee (inferred: stops, time exits, market)">{p.costs.taker_pct}%</Row>
                <Row k="Taker slippage (estimate)">{p.costs.taker_slippage_pct}%</Row>
                <Row k="Fee source">{p.costs.fee_source}</Row>
                <Row k="Slippage source">{p.costs.slippage_source}</Row>
                {p.costs.caveat ? <p className="li-note">{p.costs.caveat}</p> : null}
              </>
            )}
          {t?.fees_usd !== undefined ? <Row k="Simulated fees paid">{costMoney(t.fees_usd)}</Row> : null}
          {t?.net_realized_pnl_usd !== undefined ? <Row k="Net realized ledger P&L">{signedMoney(t.net_realized_pnl_usd)}</Row> : null}
          {p ? <p className="li-note" data-testid="fill-disclosure">{p.costs?.fill_disclosure ?? PAPER_FILL_DISCLOSURE}</p> : null}
        </Fold>
        <Fold title="Market data and system">
          <Row k="Crypto · Kraken"><StatusBadge tone={mk[0].tone}>{mk[0].state}</StatusBadge></Row>
          <Row k="Stocks"><StatusBadge tone="muted">NOT CONFIGURED</StatusBadge></Row>
          <Row k="Backend"><StatusBadge tone={conn.tone} dot>{conn.text}</StatusBadge></Row>
          <Row k="Database (D1)">{d ? "Connected" : NA}</Row>
          <Row k="Legacy engine last candle">{age === null ? NA : `${Math.round(age / 60)} min after close`}</Row>
          <Row k="Mode">{d ? `${d.mode} · ${d.execution === "DRY_RUN_ONLY" ? "PAPER only" : d.execution}` : NA}</Row>
          <Row k="Real-money trading">{d ? (d.enable_trading || d.broker_submission ? <StatusBadge tone="bad">ON</StatusBadge> : "Disabled") : NA}</Row>
          <Row k="Last refresh"><span className="mono-s">{clock(state.lastSuccessAt)}</span></Row>
          <Row k="Snapshot"><span className="mono-s">{d ? stamp(d.generated_at) : NA}</span></Row>
        </Fold>
        <Fold title="Alpaca PAPER broker (optional) · not used by the strategies">
          <p className="li-note">A separate /webhook route to an Alpaca PAPER brokerage account. The strategy bots execute only in the internal PAPER ledger and never send orders here. Its state does not affect the strategy engine's status.</p>
          <Row k="Route state">{d?.engine ? `${d.engine.state}${d.engine.kill_switch ? " · kill switch engaged" : ""}` : NA}</Row>
          <Row k="Account">{!d ? NA : a ? `connected · equity ${money(a.equity)}` : acctErr?.code === "BROKER_NOT_CONFIGURED" ? "not configured" : acctErr?.code ?? "unavailable"}</Row>
        </Fold>
      </Group>
    </div>
  );
}
