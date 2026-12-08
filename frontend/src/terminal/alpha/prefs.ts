// The redesign's only browser-storage module. Every key is listed here, all are non-sensitive display preferences on
// this device: share-card designs and images the user chose, the last Results tab, notification read state and
// categories, the reduced-motion choice, and the previous session's PAPER equity reference for the opening flash.
// Never credentials, sessions, tokens or anything sent to the server.

export const KEYS = {
  presets: "alpha.share.presets.v1",
  design: "alpha.share.design.v1",
  background: "alpha.share.bg.v1",
  avatar: "alpha.share.avatar.v1",
  session: "alpha.session.v1",
  resultsTab: "alpha.results.tab.v1",
  notify: "alpha.notify.v1",
  motion: "alpha.motion.v1",
} as const;
export type PrefKey = keyof typeof KEYS;

export interface KV { getItem: (key: string) => string | null; setItem: (key: string, value: string) => void; removeItem: (key: string) => void }

export function browserKV(): KV | null {
  try { return typeof localStorage === "undefined" ? null : localStorage; } catch { return null; }
}

export function readPref(k: PrefKey, kv: KV | null = browserKV()): string | null {
  try { return kv?.getItem(KEYS[k]) ?? null; } catch { return null; }
}
/** Returns false when the browser refused (storage full or blocked): the preference then lives for this visit only. */
export function writePref(k: PrefKey, value: string, kv: KV | null = browserKV()): boolean {
  try { if (!kv) return false; kv.setItem(KEYS[k], value); return true; } catch { return false; }
}
export function clearPref(k: PrefKey, kv: KV | null = browserKV()): void {
  try { kv?.removeItem(KEYS[k]); } catch { /* nothing stored */ }
}
export function readJson(k: PrefKey, kv: KV | null = browserKV()): unknown {
  try { const raw = readPref(k, kv); return raw === null ? null : JSON.parse(raw); } catch { return null; }
}

/** An in-memory KV for tests and for browsers without storage. */
export function memoryKV(seed: Record<string, string> = {}): KV & { data: Record<string, string> } {
  const data = { ...seed };
  return {
    data,
    getItem: (key) => (key in data ? data[key] : null),
    setItem: (key, value) => { data[key] = value; },
    removeItem: (key) => { delete data[key]; },
  };
}
