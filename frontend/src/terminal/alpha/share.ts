// P&L share card: configuration, saved presets (this browser only) and PNG rendering on a <canvas>.
// The card always carries the "PAPER · simulated" watermark: a shared image can never be mistaken for real-money results.
// Figures come from the verified closed-trade set for the chosen period; amounts can be hidden (percent-only sharing).

import type { VerifiedTrade } from "../types";
import { computeStats, startOfLocalDay, toMs } from "./model";

export type SharePeriod = "TODAY" | "7D" | "30D" | "YTD" | "ALL";
export const SHARE_PERIODS: { id: SharePeriod; label: string }[] = [
  { id: "TODAY", label: "Today" }, { id: "7D", label: "7 days" }, { id: "30D", label: "30 days" }, { id: "YTD", label: "Year to date" }, { id: "ALL", label: "All time" },
];
export type ShareLayout = "square" | "story" | "wide";
export const SHARE_LAYOUTS: { id: ShareLayout; label: string; w: number; h: number }[] = [
  { id: "square", label: "Square", w: 1080, h: 1080 },
  { id: "story", label: "Story", w: 1080, h: 1920 },
  { id: "wide", label: "Wide", w: 1600, h: 900 },
];
export type ShareBackground = "black" | "ember" | "grid";
export const SHARE_BACKGROUNDS: { id: ShareBackground; label: string }[] = [
  { id: "black", label: "Pure black" }, { id: "ember", label: "Ember glow" }, { id: "grid", label: "Terminal grid" },
];
export const SHARE_ACCENTS = ["#ff7a00", "#ffb000", "#ff4d00", "#f5f5f5"] as const;

export interface ShareConfig {
  period: SharePeriod;
  layout: ShareLayout;
  background: ShareBackground;
  accent: string;
  title: string;
  caption: string;
  showAmount: boolean;
  showPercent: boolean;
  showWinRate: boolean;
  showTrades: boolean;
  showProfitFactor: boolean;
  showBestTrade: boolean;
  showDate: boolean;
}

export const DEFAULT_SHARE: ShareConfig = {
  period: "30D", layout: "square", background: "ember", accent: SHARE_ACCENTS[0], title: "ALPHA TERMINAL", caption: "",
  showAmount: true, showPercent: true, showWinRate: true, showTrades: true, showProfitFactor: false, showBestTrade: false, showDate: true,
};

export interface SharePreset { id: string; name: string; config: ShareConfig; savedAt: string }
export const PRESET_KEY = "alpha.share.presets.v1";
export const MAX_PRESETS = 12;

interface KV { getItem: (key: string) => string | null; setItem: (key: string, value: string) => void }
const store = (): KV | null => {
  try { return typeof localStorage === "undefined" ? null : localStorage; } catch { return null; }
};

/** Keeps only known keys with the right types: a corrupted or older stored preset can never break the editor. */
export function sanitizeConfig(raw: unknown): ShareConfig {
  const o = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const pick = <T>(k: keyof ShareConfig, ok: (v: unknown) => boolean): T => (ok(o[k]) ? (o[k] as T) : (DEFAULT_SHARE[k] as T));
  const oneOf = (xs: readonly string[]) => (v: unknown) => typeof v === "string" && xs.includes(v);
  const bool = (v: unknown) => typeof v === "boolean";
  const str = (max: number) => (v: unknown) => typeof v === "string" && v.length <= max;
  return {
    period: pick("period", oneOf(SHARE_PERIODS.map((p) => p.id))),
    layout: pick("layout", oneOf(SHARE_LAYOUTS.map((p) => p.id))),
    background: pick("background", oneOf(SHARE_BACKGROUNDS.map((p) => p.id))),
    accent: pick("accent", (v) => typeof v === "string" && /^#[0-9a-f]{6}$/i.test(v)),
    title: pick("title", str(40)), caption: pick("caption", str(120)),
    showAmount: pick("showAmount", bool), showPercent: pick("showPercent", bool), showWinRate: pick("showWinRate", bool),
    showTrades: pick("showTrades", bool), showProfitFactor: pick("showProfitFactor", bool), showBestTrade: pick("showBestTrade", bool), showDate: pick("showDate", bool),
  };
}

export function loadPresets(kv: KV | null = store()): SharePreset[] {
  try {
    const arr = JSON.parse(kv?.getItem(PRESET_KEY) ?? "[]");
    if (!Array.isArray(arr)) return [];
    return arr.filter((p) => p && typeof p.id === "string" && typeof p.name === "string").slice(0, MAX_PRESETS)
      .map((p) => ({ id: p.id, name: String(p.name).slice(0, 40), savedAt: String(p.savedAt ?? ""), config: sanitizeConfig(p.config) }));
  } catch { return []; }
}
export function savePresets(list: SharePreset[], kv: KV | null = store()): void {
  try { kv?.setItem(PRESET_KEY, JSON.stringify(list.slice(0, MAX_PRESETS))); } catch { /* storage full or blocked: presets stay in memory */ }
}
/** Adds a preset, or replaces the one with the same name (case-insensitive). Newest first. */
export function upsertPreset(list: SharePreset[], name: string, config: ShareConfig, now = new Date()): SharePreset[] {
  const clean = name.trim().slice(0, 40) || "Preset";
  const rest = list.filter((p) => p.name.toLowerCase() !== clean.toLowerCase());
  const id = `p${now.getTime().toString(36)}${Math.floor(Math.random() * 1e4).toString(36)}`;
  return [{ id, name: clean, config: sanitizeConfig(config), savedAt: now.toISOString() }, ...rest].slice(0, MAX_PRESETS);
}

// ---------------------------------------------------------------- figures for the card
export interface ShareFigures {
  periodLabel: string; from: number | null; to: number;
  net: number; pct: number | null; trades: number; winRate: number | null; profitFactor: number | null;
  best: { symbol: string; pnl: number } | null;
}
export function periodStart(p: SharePeriod, now: number): number | null {
  const d = new Date(now);
  switch (p) {
    case "TODAY": return startOfLocalDay(now);
    case "7D": return now - 7 * 86_400_000;
    case "30D": return now - 30 * 86_400_000;
    case "YTD": return new Date(d.getFullYear(), 0, 1).getTime();
    case "ALL": return null;
  }
}
export function shareFigures(trades: VerifiedTrade[], period: SharePeriod, funded: number | null, now: number): ShareFigures {
  const from = periodStart(period, now);
  const inP = trades.filter((t) => { const c = toMs(t.closed_at); return Number.isFinite(c) && c <= now && (from === null || c >= from); });
  const s = computeStats(inP);
  const best = inP.length ? inP.reduce((a, b) => (Number(b.realized_pnl) > Number(a.realized_pnl) ? b : a)) : null;
  return {
    periodLabel: SHARE_PERIODS.find((x) => x.id === period)!.label, from, to: now,
    net: s.netPnl, pct: funded !== null && funded > 0 ? (s.netPnl / funded) * 100 : null, trades: s.trades, winRate: s.winRate, profitFactor: s.profitFactor,
    best: best && Number(best.realized_pnl) > 0 ? { symbol: best.symbol, pnl: Number(best.realized_pnl) } : null,
  };
}

const usd = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const signedUsd = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}$${usd.format(Math.abs(Math.round(v * 100) / 100))}`;
export const signedPct = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}%`;

/** The lines the card shows, in order: what the preview and the PNG both draw (one source of truth). */
export interface CardModel { headline: string; headlineTone: "pos" | "neg" | "flat"; sub: string | null; stats: { k: string; v: string }[]; dateLine: string | null }
export function cardModel(c: ShareConfig, f: ShareFigures): CardModel {
  const tone = f.net > 0 ? "pos" : f.net < 0 ? "neg" : "flat";
  const pct = f.pct === null ? null : signedPct(f.pct);
  const headline = c.showAmount ? signedUsd(f.net) : c.showPercent && pct ? pct : f.net > 0 ? "In profit" : f.net < 0 ? "In drawdown" : "Flat";
  const sub = c.showAmount && c.showPercent && pct ? pct : null;
  const stats: { k: string; v: string }[] = [];
  if (c.showTrades) stats.push({ k: "Trades", v: String(f.trades) });
  if (c.showWinRate) stats.push({ k: "Win rate", v: f.winRate === null ? "N/A" : `${f.winRate.toFixed(1)}%` });
  if (c.showProfitFactor) stats.push({ k: "Profit factor", v: f.profitFactor === null ? "N/A" : f.profitFactor.toFixed(2) });
  if (c.showBestTrade) stats.push({ k: "Best trade", v: f.best ? `${f.best.symbol} ${c.showAmount ? signedUsd(f.best.pnl) : ""}`.trim() : "N/A" });
  const fmt = (t: number) => new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  const dateLine = c.showDate ? (f.from === null ? `All time · to ${fmt(f.to)}` : `${fmt(f.from)} – ${fmt(f.to)}`) : null;
  return { headline, headlineTone: tone, sub, stats, dateLine };
}

export const WATERMARK = "PAPER TRADING · SIMULATED · NOT REAL MONEY";

/** Draws the card on a canvas 2D context of the layout's size. Pure drawing: no network, no fonts fetched. */
export function drawCard(ctx: CanvasRenderingContext2D, c: ShareConfig, m: CardModel, periodLabel: string): void {
  const L = SHARE_LAYOUTS.find((x) => x.id === c.layout)!;
  const { w, h } = L;
  const u = Math.min(w, h) / 1080; // unit scale
  const font = (px: number, weight = 600) => `${weight} ${Math.round(px * u)}px -apple-system, "Segoe UI", Inter, Roboto, Arial, sans-serif`;
  ctx.save();
  ctx.fillStyle = "#000000";
  ctx.fillRect(0, 0, w, h);
  if (c.background === "ember") {
    const g = ctx.createRadialGradient(w * 0.85, h * 0.1, 0, w * 0.85, h * 0.1, Math.max(w, h) * 0.9);
    g.addColorStop(0, hexA(c.accent, 0.38)); g.addColorStop(0.45, hexA(c.accent, 0.08)); g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  } else if (c.background === "grid") {
    ctx.strokeStyle = hexA(c.accent, 0.12); ctx.lineWidth = 1;
    const step = 54 * u;
    for (let x = 0; x <= w; x += step) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
    for (let y = 0; y <= h; y += step) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }
  }
  const pad = 84 * u;
  // brand
  ctx.fillStyle = c.accent; ctx.beginPath(); ctx.arc(pad + 18 * u, pad + 18 * u, 18 * u, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#ffffff"; ctx.font = font(34, 800); ctx.textBaseline = "middle";
  ctx.fillText(c.title || "ALPHA TERMINAL", pad + 52 * u, pad + 18 * u);
  ctx.fillStyle = "rgba(255,255,255,0.55)"; ctx.font = font(28, 600); ctx.textBaseline = "alphabetic";
  ctx.fillText(`${periodLabel} P&L`, pad, h * 0.3);
  // headline
  ctx.fillStyle = m.headlineTone === "pos" ? "#22e07a" : m.headlineTone === "neg" ? "#ff4d4d" : "#ffffff";
  let size = 150;
  ctx.font = font(size, 800);
  while (ctx.measureText(m.headline).width > w - pad * 2 && size > 60) { size -= 6; ctx.font = font(size, 800); }
  ctx.fillText(m.headline, pad, h * 0.3 + size * u + 10 * u);
  let y = h * 0.3 + size * u + 10 * u;
  if (m.sub) { ctx.font = font(54, 700); y += 76 * u; ctx.fillText(m.sub, pad, y); }
  // stats: 3 columns (square), 4 (wide), 2 (story); each value shrinks to fit its column
  y += 110 * u;
  const maxCols = c.layout === "wide" ? 4 : c.layout === "story" ? 2 : 3;
  const cols = Math.max(1, Math.min(m.stats.length, maxCols));
  const colW = (w - pad * 2) / cols;
  m.stats.forEach((s, i) => {
    const cx = pad + (i % cols) * colW, cy = y + Math.floor(i / cols) * 130 * u;
    ctx.fillStyle = "rgba(255,255,255,0.5)"; ctx.font = font(26, 600); ctx.fillText(s.k.toUpperCase(), cx, cy);
    let vs = 48; ctx.font = font(vs, 750);
    while (ctx.measureText(s.v).width > colW - 24 * u && vs > 24) { vs -= 2; ctx.font = font(vs, 750); }
    ctx.fillStyle = "#ffffff"; ctx.fillText(s.v, cx, cy + 58 * u);
  });
  const statsEnd = m.stats.length ? y + (Math.ceil(m.stats.length / cols) - 1) * 130 * u + 58 * u : y - 110 * u;
  if (c.caption) {
    ctx.fillStyle = "rgba(255,255,255,0.85)"; ctx.font = font(32, 500);
    const capY = Math.min(statsEnd + 80 * u, h - pad - 140 * u);
    wrap(ctx, c.caption, pad, Math.max(capY, statsEnd + 56 * u), w - pad * 2, 42 * u, 2);
  }
  // footer
  ctx.fillStyle = hexA(c.accent, 1); ctx.fillRect(pad, h - pad - 52 * u, 64 * u, 6 * u);
  ctx.fillStyle = "rgba(255,255,255,0.6)"; ctx.font = font(22, 700);
  ctx.fillText(WATERMARK, pad, h - pad);
  if (m.dateLine) { ctx.textAlign = "right"; ctx.fillText(m.dateLine, w - pad, h - pad); ctx.textAlign = "left"; }
  ctx.restore();
}

function wrap(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, maxW: number, lh: number, maxLines: number) {
  const words = text.split(/\s+/);
  let line = "", n = 0;
  for (const wd of words) {
    const t = line ? `${line} ${wd}` : wd;
    if (ctx.measureText(t).width > maxW && line) { ctx.fillText(line, x, y + n * lh); line = wd; if (++n >= maxLines) return; }
    else line = t;
  }
  if (line) ctx.fillText(line, x, y + n * lh);
}

export function hexA(hex: string, a: number): string {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
  if (!m) return `rgba(255,122,0,${a})`;
  return `rgba(${parseInt(m[1], 16)},${parseInt(m[2], 16)},${parseInt(m[3], 16)},${a})`;
}

export function fileName(c: ShareConfig, now = new Date()): string {
  return `alpha-terminal-paper-pnl-${c.period.toLowerCase()}-${now.toISOString().slice(0, 10)}.png`;
}
