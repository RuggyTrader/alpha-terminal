// Opening flash: once per app open (a page load) or genuine reopen (the app was hidden for REOPEN_AFTER_MS or more),
// compare this account's trading result (equity − net deposits) with what the previous session last saw. Polling,
// page switches, remounts and chart scrubbing never flash: the direction is evaluated once at the first data of a
// session and Home takes it only if it is showing at that moment.

import { useEffect } from "react";
import { useDash } from "../store";
import { flashDirection, type SessionRef } from "./model";
import { readJson, writePref, type KV } from "./prefs";

export const REOPEN_AFTER_MS = 30 * 60_000;
/** Home must be showing within this time of the evaluation to flash: it is already mounted when the app opens on it, so
 *  this only absorbs render timing. Opening another page and switching to Home afterwards never flashes. */
export const FLASH_MAX_AGE_MS = 1_000;

type Dir = -1 | 1;
let evaluated = false;
let prevRef: SessionRef | null | undefined;
let hiddenAt: number | null = null;
let pending: { dir: Dir; at: number } | null = null;
const listeners = new Set<() => void>();

function sanitizeRef(raw: unknown): SessionRef | null {
  const o = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : null;
  if (!o) return null;
  const ok = typeof o.account === "string" && typeof o.currency === "string" && [o.equity, o.netFunding, o.at].every((v) => typeof v === "number" && Number.isFinite(v));
  return ok ? { account: o.account as string, currency: o.currency as string, equity: o.equity as number, netFunding: o.netFunding as number, at: o.at as number } : null;
}
export const readRef = (kv?: KV | null): SessionRef | null => sanitizeRef(readJson("session", kv));
const writeRef = (r: SessionRef, kv?: KV | null) => writePref("session", JSON.stringify(r), kv);

/** The reference for the funded PAPER account, or null when equity or net deposits are not reported. */
export function sessionRefOf(
  portfolio: { label?: string; active: boolean; totals: { equity_usd?: number | null; net_funding_usd: number } } | null | undefined,
  now: number,
): SessionRef | null {
  if (!portfolio?.active) return null;
  const eq = portfolio.totals.equity_usd, nf = portfolio.totals.net_funding_usd;
  if (typeof eq !== "number" || !Number.isFinite(eq) || typeof nf !== "number" || !Number.isFinite(nf)) return null;
  return { account: portfolio.label ?? "ALPHA PAPER", currency: "USD", equity: eq, netFunding: nf, at: now };
}

/** Called on every fresh dashboard read. Evaluates the flash at the first read of a session, then keeps the reference current. */
export function noteSnapshot(cur: SessionRef | null, now = Date.now(), kv?: KV | null): void {
  if (!cur) return;
  if (!evaluated) {
    evaluated = true;
    if (prevRef === undefined) prevRef = readRef(kv);
    const d = flashDirection(prevRef, cur);
    if (d === 1 || d === -1) { pending = { dir: d, at: now }; listeners.forEach((f) => f()); }
  }
  writeRef(cur, kv);
}

/** Visibility changes: a return after REOPEN_AFTER_MS hidden is a new session, compared with the value at hiding time. */
export function noteVisibility(visible: boolean, now = Date.now(), kv?: KV | null): void {
  if (!visible) { hiddenAt = now; return; }
  if (hiddenAt !== null && now - hiddenAt >= REOPEN_AFTER_MS) { evaluated = false; prevRef = readRef(kv); }
  hiddenAt = null;
}

/** Takes the pending flash (once). Older than FLASH_MAX_AGE_MS means the user opened another page: no flash. */
export function takeOpeningFlash(now = Date.now()): Dir | null {
  const p = pending;
  pending = null;
  return p && now - p.at <= FLASH_MAX_AGE_MS ? p.dir : null;
}
export function onOpeningFlash(f: () => void): () => void {
  listeners.add(f);
  return () => { listeners.delete(f); };
}
export function resetSessionForTests(): void { evaluated = false; prevRef = undefined; hiddenAt = null; pending = null; listeners.clear(); }

/** App-level: feeds fresh (not stale) dashboard reads and visibility changes into the session tracker. */
export function useSessionTracker(): void {
  const { state } = useDash();
  const portfolio = state.data?.portfolio;
  const fresh = state.status === "ok";
  const at = state.lastSuccessAt;
  useEffect(() => {
    if (!fresh || !portfolio) return;
    noteSnapshot(sessionRefOf(portfolio, at ?? Date.now()));
  }, [fresh, portfolio, at]);
  useEffect(() => {
    if (typeof document === "undefined") return;
    const f = () => noteVisibility(document.visibilityState !== "hidden");
    document.addEventListener("visibilitychange", f);
    return () => document.removeEventListener("visibilitychange", f);
  }, []);
}
