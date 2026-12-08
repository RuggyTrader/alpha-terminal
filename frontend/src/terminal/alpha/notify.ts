// In-app notifications behind the header bell. Built only from events the backend or this device actually reports:
// trade and research events from GET /api/dashboard/events, the dashboard connection state, ledger consistency checks,
// broker-account errors and bot heartbeat states. Nothing is invented; with nothing to report the list is empty.

import type { ActivityItem } from "../activity";
import type { Bot } from "../bots";
import { botState } from "../bots";
import type { FeedState } from "../poller";
import { readJson, writePref, type KV } from "./prefs";

export type NotifyCategory = "trades" | "system" | "connection" | "research" | "account";
export const NOTIFY_CATEGORIES: { id: NotifyCategory; label: string; sub: string }[] = [
  { id: "trades", label: "Verified trade events", sub: "Funded PAPER entries and exits from the ledger" },
  { id: "account", label: "Risk and account alerts", sub: "Ledger consistency checks, wallet shortfalls, broker account errors" },
  { id: "system", label: "System warnings", sub: "Bots whose engine heartbeat is stale or offline, engine messages" },
  { id: "connection", label: "Connection issues", sub: "The Worker could not be reached, or data is stale" },
  { id: "research", label: "Research updates", sub: "Strategy Mirror (hypothetical) events" },
];

export interface Notice {
  id: string;
  at: number;
  category: NotifyCategory;
  title: string;
  body: string;
  tone: "ok" | "bad" | "warn" | "info" | "muted";
  url: string | null;
  /** A condition that is true right now (cleared automatically when it resolves), not a past event. */
  active?: boolean;
}

export interface NotifyPrefs { seenAt: number; off: NotifyCategory[] }
export const DEFAULT_NOTIFY: NotifyPrefs = { seenAt: 0, off: [] };

export function loadNotifyPrefs(kv?: KV | null): NotifyPrefs {
  const o = readJson("notify", kv) as Partial<NotifyPrefs> | null;
  const ids = NOTIFY_CATEGORIES.map((c) => c.id);
  return {
    seenAt: typeof o?.seenAt === "number" && Number.isFinite(o.seenAt) ? o.seenAt : 0,
    off: Array.isArray(o?.off) ? o!.off.filter((x): x is NotifyCategory => ids.includes(x as NotifyCategory)) : [],
  };
}
export function saveNotifyPrefs(p: NotifyPrefs, kv?: KV | null): void { writePref("notify", JSON.stringify(p), kv); }

const ACT_CATEGORY: Record<ActivityItem["source"], NotifyCategory> = { funded: "trades", mirror: "research", system: "system", device: "connection" };

export function buildNotices(args: {
  feed: Pick<FeedState, "status" | "error" | "lastSuccessAt" | "lastAttemptAt" | "data">;
  activity: ActivityItem[] | null;
  bots: Bot[];
  now: number;
  /** When each active condition was first seen, so a condition that persists across polls is not "new" every poll. */
  firstSeen?: Map<string, number>;
}): Notice[] {
  const { feed, activity, bots, now, firstSeen } = args;
  const out: Notice[] = [];
  const at = feed.lastAttemptAt ?? now;
  if (feed.status === "error" && feed.error) {
    out.push({ id: `conn-error-${feed.error.code}`, at, category: "connection", tone: "bad", active: true, url: null,
      title: feed.error.status === 0 ? "Backend unreachable" : "Backend error", body: `${feed.error.code}: ${feed.error.message}` });
  } else if (feed.status === "stale") {
    out.push({ id: "conn-stale", at, category: "connection", tone: "warn", active: true, url: null,
      title: "Showing the last data received", body: "The latest refresh failed; retrying automatically." });
  }
  const p = feed.data?.portfolio;
  for (const issue of p?.consistency?.ok === false ? p.consistency.issues : []) {
    out.push({ id: `ledger-${issue}`, at, category: "account", tone: "bad", active: true, url: "/portfolio", title: "Ledger consistency check failed", body: issue });
  }
  for (const e of feed.data?.broker?.errors ?? []) {
    out.push({ id: `broker-${e.source}-${e.code}`, at, category: "account", tone: "warn", active: true, url: "/settings", title: `Broker ${e.source} unavailable`, body: `${e.code}: ${e.message}` });
  }
  for (const b of bots) {
    if ((b.balances?.shortfall_usd ?? 0) > 0) {
      out.push({ id: `shortfall-${b.bot_id}`, at, category: "account", tone: "bad", active: true, url: `/bots/${encodeURIComponent(b.bot_id)}/chart`,
        title: `${b.bot_id} wallet shortfall`, body: `The ledger records a shortfall of $${b.balances.shortfall_usd.toFixed(2)}.` });
    }
    const st = botState(b, now);
    if (st === "STALE" || st === "OFFLINE") {
      out.push({ id: `bot-${b.bot_id}-${st}`, at, category: "system", tone: st === "OFFLINE" ? "bad" : "warn", active: true, url: "/engine",
        title: `${b.bot_id} engine ${st.toLowerCase()}`, body: st === "OFFLINE" ? "No engine heartbeat for this bot." : "The engine heartbeat is late." });
    }
  }
  for (const a of activity ?? []) {
    const t = Date.parse(a.at);
    if (!Number.isFinite(t)) continue;
    out.push({ id: `ev-${a.id}`, at: t, category: ACT_CATEGORY[a.source] ?? "system", tone: a.tone, url: a.url,
      title: a.symbol ? `${a.title} · ${a.symbol}` : a.title, body: a.outcome });
  }
  if (firstSeen) {
    const live = new Set(out.filter((n) => n.active).map((n) => n.id));
    for (const k of [...firstSeen.keys()]) if (!live.has(k)) firstSeen.delete(k);
    for (const n of out) if (n.active) { if (!firstSeen.has(n.id)) firstSeen.set(n.id, n.at); n.at = firstSeen.get(n.id)!; }
  }
  return out.sort((x, y) => Number(!!y.active) - Number(!!x.active) || y.at - x.at || x.id.localeCompare(y.id));
}

export const visibleNotices = (all: Notice[], prefs: NotifyPrefs) => all.filter((n) => !prefs.off.includes(n.category));
export const unreadCount = (all: Notice[], prefs: NotifyPrefs) => visibleNotices(all, prefs).filter((n) => n.at > prefs.seenAt).length;
