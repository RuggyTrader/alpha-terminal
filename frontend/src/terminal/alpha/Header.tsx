// Approved header: Sun (left) · orange α ALPHA wordmark (centre) · notification bell (right). The account status and
// connection state sit in one small line under the wordmark; refresh and every warning are in the bell's panel.

import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useNavigate } from "react-router-dom";
import { useActivity } from "../activity";
import { connectionLabel } from "../classify";
import { clock } from "../fmt";
import { useFleet } from "../fleetStore";
import { useDash } from "../store";
import { AlphaGlyph, BellIcon, SunIcon } from "./glyphs";
import { buildNotices, loadNotifyPrefs, saveNotifyPrefs, unreadCount, visibleNotices, type NotifyPrefs } from "./notify";

const ago = (t: number, now: number) => {
  const s = Math.max(0, Math.round((now - t) / 1000));
  return s < 60 ? `${s}s ago` : s < 3600 ? `${Math.round(s / 60)}m ago` : s < 86_400 ? `${Math.round(s / 3600)}h ago` : new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric" });
};

export function AlphaHeader() {
  const { state, refresh, reconnected } = useDash();
  const { fleet } = useFleet();
  const conn = connectionLabel(state);
  const [open, setOpen] = useState(false);
  const [prefs, setPrefs] = useState<NotifyPrefs>(() => loadNotifyPrefs());
  const firstSeen = useRef(new Map<string, number>());
  const activity = useActivity(reconnected, state.status === "stale" || state.status === "error");
  const now = state.lastAttemptAt ?? Date.now();
  const all = useMemo(
    () => buildNotices({ feed: state, activity: activity.items, bots: fleet?.available ? fleet.bots : [], now, firstSeen: firstSeen.current }),
    [state, activity.items, fleet, now],
  );
  const unread = unreadCount(all, prefs);
  const list = visibleNotices(all, prefs);
  const nav = useNavigate();

  // Preferences changed in Settings apply here too.
  useEffect(() => {
    const f = () => setPrefs(loadNotifyPrefs());
    window.addEventListener("alpha:notify-prefs", f);
    return () => window.removeEventListener("alpha:notify-prefs", f);
  }, []);

  const close = () => {
    setOpen(false);
    const next = { ...prefs, seenAt: Math.max(prefs.seenAt, ...list.map((n) => n.at), 0) };
    setPrefs(next); saveNotifyPrefs(next);
  };
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  });

  const panel = open ? (
    <div className="ax-np-scrim" onClick={close}>
      <aside className="ax-np" role="dialog" aria-modal="true" aria-label="Notifications" onClick={(e) => e.stopPropagation()}>
        <header className="ax-np-h">
          <h2>Notifications</h2>
          <button type="button" className="ax-icon-btn" onClick={close} aria-label="Close notifications">×</button>
        </header>
        <div className="ax-np-status">
          <span className={`conn conn-${conn.tone} ${reconnected ? "is-reconnected" : ""}`}><i aria-hidden /><span>{conn.text}</span></span>
          <span className="ax-note">{state.lastSuccessAt ? `Updated ${clock(state.lastSuccessAt)}` : "Not updated yet"}</span>
          <button type="button" className={`ax-btn ax-btn-sm ${state.inFlight ? "is-spinning" : ""}`} onClick={refresh} disabled={state.inFlight} aria-label="Refresh">Refresh</button>
        </div>
        {list.length === 0 ? (
          <p className="ax-empty">No notifications. Verified trade events, warnings and connection issues appear here.</p>
        ) : (
          <ul className="ax-np-list">
            {list.map((n) => (
              <li key={n.id} className={`ax-np-i tone-${n.tone} ${n.at > prefs.seenAt ? "is-new" : ""}`}>
                <button type="button" disabled={!n.url} onClick={() => { if (n.url) { close(); nav(n.url); } }}>
                  <span className="ax-np-t"><b>{n.title}</b><time>{n.active ? "Active now" : ago(n.at, now)}</time></span>
                  <span className="ax-np-b">{n.body}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="ax-note">{activity.error ? `Events unavailable: ${activity.error}` : "Real events only. Choose categories in Settings → Notifications."}</p>
        <Link to="/settings#notifications" className="ax-link" onClick={close}>Notification settings →</Link>
      </aside>
    </div>
  ) : null;

  return (
    <header className="topbar ax-top">
      <Link to="/settings#appearance" className="ax-top-btn" aria-label="Appearance settings" title="Appearance"><SunIcon /></Link>
      <Link to="/" className="ax-wordmark" aria-label="ALPHA TERMINAL home">
        <span className="ax-wordmark-row"><AlphaGlyph size={26} /><b>ALPHA</b></span>
        <span className="ax-wordmark-sub" title={state.lastSuccessAt ? `Last update ${clock(state.lastSuccessAt)}` : undefined}>
          <i className={`ax-conn-dot tone-${conn.tone}`} aria-hidden />PAPER DESK · {conn.text}
        </span>
      </Link>
      <button type="button" className="ax-top-btn ax-bell" onClick={() => (open ? close() : setOpen(true))} aria-label={unread ? `Notifications, ${unread} new` : "Notifications"} aria-expanded={open}>
        <BellIcon />
        {unread ? <span className="ax-badge">{unread > 9 ? "9+" : unread}</span> : null}
      </button>
      {panel && typeof document !== "undefined" ? createPortal(panel, document.body) : panel}
    </header>
  );
}
