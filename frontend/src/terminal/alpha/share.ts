// P&L card: configuration, presets, image handling and the canvas renderer shared by the preview and the export.
// Figures always come from the verified closed-trade set for the chosen period; the editor can show or hide figures but
// never change them. Every card carries the ALPHA brand and the PAPER / simulated watermark.

import type { VerifiedTrade } from "../types";
import { computeStats, realizedSeries, round2, startOfLocalDay, toMs, type SeriesPoint } from "./model";
import { clearPref, KEYS, readJson, readPref, writePref, type KV } from "./prefs";

// ---------------------------------------------------------------- options
export type SharePeriod = "DAY" | "WEEK" | "MONTH" | "YEAR" | "ALL";
export const SHARE_PERIODS: { id: SharePeriod; label: string; title: string }[] = [
  { id: "DAY", label: "Daily", title: "Today" }, { id: "WEEK", label: "Weekly", title: "Past 7 days" }, { id: "MONTH", label: "Monthly", title: "Past 30 days" },
  { id: "YEAR", label: "Yearly", title: "Past 365 days" }, { id: "ALL", label: "All time", title: "All time" },
];
export type ShareLayout = "landscape" | "square" | "portrait";
export const SHARE_LAYOUTS: { id: ShareLayout; label: string; w: number; h: number }[] = [
  { id: "landscape", label: "Landscape", w: 1600, h: 900 },
  { id: "square", label: "Square", w: 1080, h: 1080 },
  { id: "portrait", label: "Portrait", w: 1080, h: 1350 },
];
/** Export renders at this multiple of the preview size (3200×1800, 2160×2160, 2160×2700). */
export const EXPORT_SCALE = 2;
export type ShareBackground = "black" | "carbon" | "ember" | "midnight" | "titanium" | "custom";
export const SHARE_BACKGROUNDS: { id: ShareBackground; label: string }[] = [
  { id: "black", label: "Pure black" }, { id: "carbon", label: "Carbon" }, { id: "ember", label: "Ember" },
  { id: "midnight", label: "Midnight" }, { id: "titanium", label: "Titanium" }, { id: "custom", label: "Custom" },
];
export type ShareFont = "modern" | "bold" | "elegant" | "mono";
export const SHARE_FONTS: { id: ShareFont; label: string }[] = [
  { id: "modern", label: "Modern" }, { id: "bold", label: "Bold" }, { id: "elegant", label: "Elegant" }, { id: "mono", label: "Monospace" },
];
export const SHARE_ACCENTS = ["#FF8B38", "#FFB14A", "#FF5E3A", "#F5F5F5", "#35DF83"] as const;
export type ShareAlign = "left" | "center" | "right";
export type SharePosition = "top" | "center" | "bottom";

export interface ShareConfig {
  period: SharePeriod;
  layout: ShareLayout;
  background: ShareBackground;
  accent: string;
  /** 0.7–1.5 × the emblem and wordmark. */
  logoSize: number;
  /** 0–1 accent glow behind the figures. */
  glow: number;
  /** 0.4–1.6 brightness of the background layer. */
  bgBrightness: number;
  /** 0–24 px blur of a custom background image. */
  bgBlur: number;
  /** 0–1 opacity of a custom background image over black. */
  bgOpacity: number;
  font: ShareFont;
  /** 0.8–1.25 × all card text. */
  fontScale: number;
  align: ShareAlign;
  position: SharePosition;
  username: string;
  signature: string;
  showAvatar: boolean;
  showAmount: boolean;
  showPercent: boolean;
  showChart: boolean;
  showStats: boolean;
  showWinRate: boolean;
  showTrades: boolean;
  showProfitFactor: boolean;
}

export const DEFAULT_SHARE: ShareConfig = {
  period: "MONTH", layout: "square", background: "black", accent: SHARE_ACCENTS[0], logoSize: 1, glow: 0.35, bgBrightness: 1, bgBlur: 8, bgOpacity: 0.6,
  font: "modern", fontScale: 1, align: "left", position: "center", username: "", signature: "", showAvatar: false,
  showAmount: true, showPercent: true, showChart: true, showStats: true, showWinRate: true, showTrades: true, showProfitFactor: false,
};

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** Keeps only known keys with the right types and ranges: a corrupted or older stored design can never break the editor. */
export function sanitizeConfig(raw: unknown): ShareConfig {
  const o = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const pick = <T>(k: keyof ShareConfig, ok: (v: unknown) => boolean): T => (ok(o[k]) ? (o[k] as T) : (DEFAULT_SHARE[k] as T));
  const oneOf = (xs: readonly string[]) => (v: unknown) => typeof v === "string" && xs.includes(v);
  const bool = (v: unknown) => typeof v === "boolean";
  const str = (max: number) => (v: unknown) => typeof v === "string" && v.length <= max;
  const num = (k: keyof ShareConfig, lo: number, hi: number) => (typeof o[k] === "number" && Number.isFinite(o[k]) ? clamp(o[k] as number, lo, hi) : (DEFAULT_SHARE[k] as number));
  return {
    period: pick("period", oneOf(SHARE_PERIODS.map((p) => p.id))),
    layout: pick("layout", oneOf(SHARE_LAYOUTS.map((p) => p.id))),
    background: pick("background", oneOf(SHARE_BACKGROUNDS.map((p) => p.id))),
    accent: pick("accent", (v) => typeof v === "string" && /^#[0-9a-f]{6}$/i.test(v)),
    logoSize: num("logoSize", 0.7, 1.5), glow: num("glow", 0, 1), bgBrightness: num("bgBrightness", 0.4, 1.6), bgBlur: num("bgBlur", 0, 24), bgOpacity: num("bgOpacity", 0, 1),
    font: pick("font", oneOf(SHARE_FONTS.map((p) => p.id))), fontScale: num("fontScale", 0.8, 1.25),
    align: pick("align", oneOf(["left", "center", "right"])), position: pick("position", oneOf(["top", "center", "bottom"])),
    username: pick("username", str(24)), signature: pick("signature", str(60)), showAvatar: pick("showAvatar", bool),
    showAmount: pick("showAmount", bool), showPercent: pick("showPercent", bool), showChart: pick("showChart", bool), showStats: pick("showStats", bool),
    showWinRate: pick("showWinRate", bool), showTrades: pick("showTrades", bool), showProfitFactor: pick("showProfitFactor", bool),
  };
}

// ---------------------------------------------------------------- presets and the remembered design (this browser only)
export interface SharePreset { id: string; name: string; config: ShareConfig; savedAt: string }
export const PRESET_KEY = KEYS.presets;
export const MAX_PRESETS = 12;
const cleanName = (n: string) => n.trim().slice(0, 40) || "Preset";
const newId = (now: Date) => `p${now.getTime().toString(36)}${Math.floor(Math.random() * 1e4).toString(36)}`;

export function loadPresets(kv?: KV | null): SharePreset[] {
  const arr = readJson("presets", kv);
  if (!Array.isArray(arr)) return [];
  return arr.filter((p) => p && typeof p.id === "string" && typeof p.name === "string").slice(0, MAX_PRESETS)
    .map((p) => ({ id: p.id, name: cleanName(String(p.name)), savedAt: String(p.savedAt ?? ""), config: sanitizeConfig(p.config) }));
}
export function savePresets(list: SharePreset[], kv?: KV | null): boolean { return writePref("presets", JSON.stringify(list.slice(0, MAX_PRESETS)), kv); }
/** Adds a preset, or replaces the one with the same name (case-insensitive). Newest first. */
export function upsertPreset(list: SharePreset[], name: string, config: ShareConfig, now = new Date()): SharePreset[] {
  const clean = cleanName(name);
  const rest = list.filter((p) => p.name.toLowerCase() !== clean.toLowerCase());
  return [{ id: newId(now), name: clean, config: sanitizeConfig(config), savedAt: now.toISOString() }, ...rest].slice(0, MAX_PRESETS);
}
/** Renames a preset; a name already used by another preset is refused (returns the list unchanged). */
export function renamePreset(list: SharePreset[], id: string, name: string): SharePreset[] {
  const clean = cleanName(name);
  if (list.some((p) => p.id !== id && p.name.toLowerCase() === clean.toLowerCase())) return list;
  return list.map((p) => (p.id === id ? { ...p, name: clean } : p));
}
/** Copies a preset as "<name> copy" (then "copy 2", …), placed right after it. */
export function duplicatePreset(list: SharePreset[], id: string, now = new Date()): SharePreset[] {
  const i = list.findIndex((p) => p.id === id);
  if (i < 0 || list.length >= MAX_PRESETS) return list;
  const base = `${list[i].name.slice(0, 32)} copy`;
  let name = base, n = 2;
  while (list.some((p) => p.name.toLowerCase() === name.toLowerCase())) name = `${base} ${n++}`;
  const copy = { id: newId(now), name, config: sanitizeConfig(list[i].config), savedAt: now.toISOString() };
  return [...list.slice(0, i + 1), copy, ...list.slice(i + 1)];
}
export const deletePreset = (list: SharePreset[], id: string) => list.filter((p) => p.id !== id);

export const loadDesign = (kv?: KV | null): ShareConfig => sanitizeConfig(readJson("design", kv));
export const saveDesign = (c: ShareConfig, kv?: KV | null) => writePref("design", JSON.stringify(sanitizeConfig(c)), kv);

// ---------------------------------------------------------------- uploaded images (safe handling)
export const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"] as const;
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export type ImageSlot = "background" | "avatar";
/**
 * Accepts PNG, JPEG or WebP up to 10 MB only (no SVG, so no scripts). The browser decodes it and it is re-drawn onto a
 * canvas and re-encoded, which drops metadata such as camera location. Nothing is uploaded to any server.
 */
export function checkUpload(file: { type: string; size: number }): string | null {
  if (!(IMAGE_TYPES as readonly string[]).includes(file.type)) return "Use a PNG, JPEG or WebP image.";
  if (file.size > MAX_UPLOAD_BYTES) return "That image is larger than 10 MB.";
  if (file.size === 0) return "That file is empty.";
  return null;
}
/** Longest side after re-encoding: backgrounds 1920 px (JPEG), profile pictures 320 px square (PNG). */
export const SLOT_MAX: Record<ImageSlot, number> = { background: 1920, avatar: 320 };
const DATA_URL = /^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/;
export const isSafeDataUrl = (v: string | null | undefined): v is string => !!v && DATA_URL.test(v);
export const loadImage = (slot: ImageSlot, kv?: KV | null): string | null => { const v = readPref(slot, kv); return isSafeDataUrl(v) ? v : null; };
export const saveImage = (slot: ImageSlot, dataUrl: string, kv?: KV | null) => (isSafeDataUrl(dataUrl) ? writePref(slot, dataUrl, kv) : false);
export const clearImage = (slot: ImageSlot, kv?: KV | null) => clearPref(slot, kv);

// ---------------------------------------------------------------- figures for the card
export interface ShareFigures {
  periodLabel: string; from: number | null; to: number;
  net: number; pct: number | null; trades: number; winRate: number | null; profitFactor: number | null; profitFactorInfinite: boolean;
  series: SeriesPoint[];
}
export function periodStart(p: SharePeriod, now: number): number | null {
  switch (p) {
    case "DAY": return startOfLocalDay(now);
    case "WEEK": return now - 7 * 86_400_000;
    case "MONTH": return now - 30 * 86_400_000;
    case "YEAR": return now - 365 * 86_400_000;
    case "ALL": return null;
  }
}
export function shareFigures(trades: VerifiedTrade[], period: SharePeriod, funded: number | null, now: number): ShareFigures {
  const from = periodStart(period, now);
  const inP = trades.filter((t) => { const c = toMs(t.closed_at); return Number.isFinite(c) && c <= now && (from === null || c >= from); });
  const s = computeStats(inP);
  return {
    periodLabel: SHARE_PERIODS.find((x) => x.id === period)!.title, from, to: now,
    net: s.netPnl, pct: funded !== null && funded > 0 ? (s.netPnl / funded) * 100 : null, trades: s.trades, winRate: s.winRate,
    profitFactor: s.profitFactor, profitFactorInfinite: s.profitFactorInfinite, series: realizedSeries(inP, now),
  };
}

const usd = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const signedUsd = (v: number) => { const r = round2(v); return `${r > 0 ? "+" : r < 0 ? "−" : ""}$${usd.format(Math.abs(r))}`; };
export const signedPct = (v: number) => `${v >= 0.005 ? "+" : v <= -0.005 ? "−" : ""}${Math.abs(v).toFixed(2)}%`;

/** What the card shows, in order: the preview and the exported PNG both draw exactly this (one source of truth). */
export interface CardModel {
  headline: string; headlineTone: "pos" | "neg" | "flat"; sub: string | null; stats: { k: string; v: string }[];
  dateLine: string; periodLine: string; chart: SeriesPoint[] | null;
}
export function cardModel(c: ShareConfig, f: ShareFigures): CardModel {
  const r = round2(f.net);
  const tone = r > 0 ? "pos" : r < 0 ? "neg" : "flat";
  const pct = f.pct === null ? null : signedPct(f.pct);
  const headline = c.showAmount ? signedUsd(f.net) : c.showPercent && pct ? pct : tone === "pos" ? "In profit" : tone === "neg" ? "In drawdown" : "Flat";
  const sub = c.showAmount && c.showPercent && pct ? pct : null;
  const stats: { k: string; v: string }[] = [];
  if (c.showStats) {
    if (c.showWinRate) stats.push({ k: "Win rate", v: f.winRate === null ? "N/A" : `${f.winRate.toFixed(1)}%` });
    if (c.showTrades) stats.push({ k: "Trades", v: String(f.trades) });
    if (c.showProfitFactor) stats.push({ k: "Profit factor", v: f.profitFactorInfinite ? "No losses" : f.profitFactor === null ? "N/A" : f.profitFactor.toFixed(2) });
  }
  const fmt = (t: number) => new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  const dateLine = f.from === null ? `All time · to ${fmt(f.to)}` : f.from >= startOfLocalDay(f.to) ? fmt(f.to) : `${fmt(f.from)} – ${fmt(f.to)}`;
  return { headline, headlineTone: tone, sub, stats, dateLine, periodLine: `${f.periodLabel} · realized P&L`, chart: c.showChart && f.series.length >= 2 ? f.series : null };
}

export const WATERMARK = "PAPER TRADING · SIMULATED · NOT REAL MONEY";
export const POS = "#35DF83", NEG = "#FF535E";

// ---------------------------------------------------------------- renderer
export interface CardAssets { background?: CanvasImageSource | null; avatar?: CanvasImageSource | null }
export interface Box { x: number; y: number; w: number; h: number; label: string }

const FAMILY: Record<ShareFont, { family: string; weight: number; head: number }> = {
  modern: { family: '-apple-system, "Segoe UI", Inter, Roboto, Arial, sans-serif', weight: 600, head: 800 },
  bold: { family: '"Arial Black", -apple-system, "Segoe UI", Inter, Roboto, Arial, sans-serif', weight: 800, head: 900 },
  elegant: { family: 'Georgia, "Times New Roman", "Noto Serif", serif', weight: 500, head: 600 },
  mono: { family: 'ui-monospace, "SF Mono", Menlo, Consolas, "Roboto Mono", monospace', weight: 600, head: 700 },
};
const BRAND_FAMILY = '-apple-system, "Segoe UI", Inter, Roboto, Arial, sans-serif';

export function hexA(hex: string, a: number): string {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
  if (!m) return `rgba(255,139,56,${a})`;
  return `rgba(${parseInt(m[1], 16)},${parseInt(m[2], 16)},${parseInt(m[3], 16)},${a})`;
}

const dims = (img: CanvasImageSource, fw: number, fh: number) => ({
  iw: Number((img as { width?: number }).width) || fw, ih: Number((img as { height?: number }).height) || fh,
});
function cover(ctx: CanvasRenderingContext2D, img: CanvasImageSource, x: number, y: number, w: number, h: number) {
  const { iw, ih } = dims(img, w, h);
  const s = Math.max(w / iw, h / ih);
  ctx.drawImage(img, x + (w - iw * s) / 2, y + (h - ih * s) / 2, iw * s, ih * s);
}

function drawBackground(ctx: CanvasRenderingContext2D, c: ShareConfig, w: number, h: number, u: number, assets: CardAssets) {
  ctx.fillStyle = "#000000";
  ctx.fillRect(0, 0, w, h);
  const bg = c.background;
  if (bg === "carbon") {
    ctx.fillStyle = "#0c0c0c"; ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "rgba(255,255,255,0.035)"; ctx.lineWidth = 2 * u;
    const step = 14 * u;
    for (let x = -h; x < w; x += step) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x + h, h); ctx.stroke(); }
  } else if (bg === "ember") {
    const g = ctx.createRadialGradient(w * 0.88, h * 0.06, 0, w * 0.88, h * 0.06, Math.max(w, h) * 0.95);
    g.addColorStop(0, hexA(c.accent, 0.42)); g.addColorStop(0.45, hexA(c.accent, 0.08)); g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  } else if (bg === "midnight") {
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, "#03050c"); g.addColorStop(1, "#0d1630");
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  } else if (bg === "titanium") {
    const g = ctx.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, "#1b1b1d"); g.addColorStop(0.5, "#2d2d30"); g.addColorStop(1, "#151517");
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  } else if (bg === "custom" && assets.background) {
    ctx.save();
    ctx.globalAlpha = c.bgOpacity;
    const blur = c.bgBlur * u;
    const ctxF = ctx as CanvasRenderingContext2D & { filter?: string };
    const canFilter = typeof ctxF.filter === "string";
    if (blur > 0 && canFilter) ctxF.filter = `blur(${blur.toFixed(1)}px)`;
    // Over-draw by the blur radius so the blurred edges do not fade to black.
    cover(ctx, assets.background, -blur * 2, -blur * 2, w + blur * 4, h + blur * 4);
    if (canFilter) ctxF.filter = "none";
    ctx.restore();
  }
  // Brightness of the background layer only (text is drawn afterwards, unaffected).
  if (c.bgBrightness < 1) { ctx.fillStyle = `rgba(0,0,0,${(1 - c.bgBrightness).toFixed(3)})`; ctx.fillRect(0, 0, w, h); }
  else if (c.bgBrightness > 1) { ctx.fillStyle = `rgba(255,255,255,${((c.bgBrightness - 1) * 0.25).toFixed(3)})`; ctx.fillRect(0, 0, w, h); }
}

/**
 * Draws the card at the layout size × scale. Layout is computed top-down from measured text, so no option combination
 * can overlap or clip: the middle block shrinks until it fits between the brand header and the footer.
 * Returns the box of everything drawn (tests check that none overlap and all are inside the card).
 */
export function drawCard(ctx: CanvasRenderingContext2D, c: ShareConfig, m: CardModel, assets: CardAssets = {}, scale = 1): Box[] {
  const L = SHARE_LAYOUTS.find((x) => x.id === c.layout)!;
  const w = L.w * scale, h = L.h * scale;
  const u = (Math.min(L.w, L.h) / 1080) * scale;
  const fam = FAMILY[c.font];
  const boxes: Box[] = [];
  const font = (px: number, weight: number, family = fam.family) => `${weight} ${Math.max(1, Math.round(px))}px ${family}`;
  const text = (s: string, x: number, y: number, px: number, weight: number, color: string, align: CanvasTextAlign, label: string, family?: string) => {
    ctx.font = font(px, weight, family); ctx.fillStyle = color; ctx.textAlign = align; ctx.textBaseline = "top";
    ctx.fillText(s, x, y);
    const tw = ctx.measureText(s).width;
    const left = align === "center" ? x - tw / 2 : align === "right" ? x - tw : x;
    boxes.push({ x: left, y, w: tw, h: px * 1.18, label });
  };
  const fit = (s: string, px: number, weight: number, maxW: number, min: number, family?: string) => {
    let size = px; ctx.font = font(size, weight, family);
    while (ctx.measureText(s).width > maxW && size > min) { size -= 2 * u; ctx.font = font(size, weight, family); }
    return size;
  };

  ctx.save();
  drawBackground(ctx, c, w, h, u, assets);
  const pad = (L.id === "landscape" ? 80 : 72) * u;
  const innerW = w - pad * 2;
  const ax = c.align === "left" ? pad : c.align === "right" ? w - pad : w / 2;
  const align: CanvasTextAlign = c.align;

  // ---- brand header: α emblem, ALPHA wordmark, smaller TERMINAL subtitle; PAPER badge on the right
  const ls = c.logoSize;
  const r = 26 * u * ls;
  const top = pad;
  ctx.fillStyle = c.accent; ctx.beginPath(); ctx.arc(pad + r, top + r, r, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#000000"; ctx.font = font(r * 1.35, 800, BRAND_FAMILY); ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.fillText("α", pad + r, top + r * 0.92);
  boxes.push({ x: pad, y: top, w: r * 2, h: r * 2, label: "emblem" });
  const wx = pad + r * 2 + 16 * u * ls;
  const wordPx = 38 * u * ls, subPx = 15 * u * ls;
  const wordTop = Math.max(top, top + r - (wordPx * 1.18 + 2 * u + subPx * 1.18) / 2);
  text("ALPHA", wx, wordTop, wordPx, 800, "#FFFFFF", "left", "wordmark", BRAND_FAMILY);
  text("T E R M I N A L", wx, wordTop + wordPx * 1.18 + 2 * u, subPx, 700, "rgba(255,255,255,0.6)", "left", "subtitle", BRAND_FAMILY);
  const headerBottom = Math.max(top + r * 2, wordTop + wordPx * 1.18 + 2 * u + subPx * 1.18);
  const badgePx = 17 * u;
  ctx.font = font(badgePx, 800, BRAND_FAMILY);
  const bw = ctx.measureText("PAPER").width + 24 * u, bh = badgePx * 1.9;
  ctx.strokeStyle = hexA(c.accent, 0.9); ctx.lineWidth = 2 * u;
  roundRect(ctx, w - pad - bw, top + r - bh / 2, bw, bh, bh / 2); ctx.stroke();
  text("PAPER", w - pad - bw / 2, top + r - badgePx * 0.59, badgePx, 800, c.accent, "center", "badge", BRAND_FAMILY);

  // ---- footer (bottom-up): watermark + date; identity row above it
  const footPx = 19 * u;
  const footY = h - pad - footPx * 1.18;
  ctx.fillStyle = c.accent; ctx.fillRect(pad, footY - 22 * u, 56 * u, 5 * u);
  boxes.push({ x: pad, y: footY - 22 * u, w: 56 * u, h: 5 * u, label: "rule" });
  ctx.font = font(footPx, 700, BRAND_FAMILY);
  const wmW = ctx.measureText(WATERMARK).width;
  ctx.font = font(footPx, 600, BRAND_FAMILY);
  const dateW = ctx.measureText(m.dateLine).width;
  let footerTop = footY - 22 * u;
  if (wmW + dateW + 40 * u <= innerW) {
    text(WATERMARK, pad, footY, footPx, 700, "rgba(255,255,255,0.62)", "left", "watermark", BRAND_FAMILY);
    text(m.dateLine, w - pad, footY, footPx, 600, "rgba(255,255,255,0.62)", "right", "date", BRAND_FAMILY);
  } else {
    text(WATERMARK, pad, footY, fit(WATERMARK, footPx, 700, innerW, 10 * u, BRAND_FAMILY), 700, "rgba(255,255,255,0.62)", "left", "watermark", BRAND_FAMILY);
    const dY = footY - 22 * u - footPx * 1.6;
    text(m.dateLine, pad, dY, fit(m.dateLine, footPx, 600, innerW, 10 * u, BRAND_FAMILY), 600, "rgba(255,255,255,0.62)", "left", "date", BRAND_FAMILY);
    footerTop = dY;
  }
  const hasAvatar = c.showAvatar && !!assets.avatar;
  if (c.username || c.signature || hasAvatar) {
    const nPx = 26 * u * c.fontScale, sPx = 20 * u * c.fontScale;
    const textH = (c.username ? nPx * 1.18 : 0) + (c.signature ? sPx * 1.25 : 0);
    const av = hasAvatar ? Math.max(textH, 56 * u) : 0;
    const rowH = Math.max(av, textH);
    const rowTop = footerTop - 22 * u - rowH;
    let tx = pad;
    if (hasAvatar) {
      const cx = pad + av / 2, cy = rowTop + av / 2;
      ctx.save(); ctx.beginPath(); ctx.arc(cx, cy, av / 2, 0, Math.PI * 2); ctx.clip();
      cover(ctx, assets.avatar!, pad, rowTop, av, av); ctx.restore();
      ctx.strokeStyle = hexA(c.accent, 0.9); ctx.lineWidth = 2 * u; ctx.beginPath(); ctx.arc(cx, cy, av / 2, 0, Math.PI * 2); ctx.stroke();
      boxes.push({ x: pad, y: rowTop, w: av, h: av, label: "avatar" });
      tx = pad + av + 16 * u;
    }
    let ty = rowTop + (rowH - textH) / 2;
    const maxTW = w - pad - tx;
    if (c.username) { text(`@${c.username}`, tx, ty, fit(`@${c.username}`, nPx, fam.head, maxTW, 10 * u), fam.head, "#FFFFFF", "left", "username"); ty += nPx * 1.18; }
    if (c.signature) text(c.signature, tx, ty + sPx * 0.07, fit(c.signature, sPx, fam.weight, maxTW, 9 * u), fam.weight, "rgba(255,255,255,0.72)", "left", "signature");
    footerTop = rowTop;
  }

  // ---- middle block: period, headline, percentage, chart, statistics
  const regionTop = headerBottom + 40 * u, regionBottom = footerTop - 36 * u;
  const regionH = Math.max(0, regionBottom - regionTop);
  const tone = m.headlineTone === "pos" ? POS : m.headlineTone === "neg" ? NEG : "#FFFFFF";
  const statCols = Math.max(1, Math.min(m.stats.length, 3));
  const statRows = m.stats.length ? Math.ceil(m.stats.length / statCols) : 0;
  const headlinePx = (k: number) => fit(m.headline, (L.id === "landscape" ? 150 : 140) * u * c.fontScale * k, fam.head, innerW, 24 * u);
  const statRowH = (fs: number) => 22 * u * fs * 1.18 + 8 * u + 42 * u * fs * 1.18;
  const blockH = (k: number, chartH: number) => {
    const fs = c.fontScale * k;
    return 26 * u * fs * 1.18 + 14 * u * k + headlinePx(k) * 1.12 + (m.sub ? 12 * u * k + 52 * u * fs * 1.18 : 0)
      + (chartH > 0 ? 28 * u * k + chartH : 0) + (statRows ? 36 * u * k + statRows * statRowH(fs) + (statRows - 1) * 22 * u * k : 0);
  };
  const minChart = m.chart ? 110 * u : 0;
  let k = 1;
  while (blockH(k, minChart) > regionH && k > 0.45) k -= 0.04;
  let chartH = 0;
  if (m.chart) {
    const spare = regionH - blockH(k, minChart);
    chartH = spare >= 0 ? Math.min(minChart + spare, h * (L.id === "landscape" ? 0.24 : 0.22)) : 0;
  }
  const total = blockH(k, chartH);
  let y = c.position === "top" ? regionTop : c.position === "bottom" ? regionBottom - total : regionTop + (regionH - total) / 2;
  y = Math.max(regionTop, y);
  const fs = c.fontScale * k;

  if (c.glow > 0) {
    const gx = c.align === "left" ? pad + innerW * 0.25 : c.align === "right" ? w - pad - innerW * 0.25 : w / 2;
    const g = ctx.createRadialGradient(gx, y + total * 0.35, 0, gx, y + total * 0.35, Math.max(w, h) * 0.55);
    g.addColorStop(0, hexA(c.accent, 0.32 * c.glow)); g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  }

  const labelPx = 26 * u * fs;
  text(m.periodLine, ax, y, fit(m.periodLine, labelPx, fam.weight, innerW, 10 * u), fam.weight, "rgba(255,255,255,0.6)", align, "period");
  y += labelPx * 1.18 + 14 * u * k;
  const hp = headlinePx(k);
  text(m.headline, ax, y, hp, fam.head, tone, align, "headline");
  y += hp * 1.12;
  if (m.sub) {
    y += 12 * u * k;
    const sp = 52 * u * fs;
    text(m.sub, ax, y, fit(m.sub, sp, fam.head, innerW, 14 * u), fam.head, tone, align, "percent");
    y += sp * 1.18;
  }
  if (chartH > 0 && m.chart) {
    y += 28 * u * k;
    drawSpark(ctx, m.chart, pad, y, innerW, chartH, tone);
    boxes.push({ x: pad, y, w: innerW, h: chartH, label: "chart" });
    y += chartH;
  }
  if (statRows) {
    y += 36 * u * k;
    const colW = innerW / statCols;
    m.stats.forEach((s, i) => {
      const col = i % statCols, row = Math.floor(i / statCols);
      const cx0 = pad + col * colW;
      const cx = align === "left" ? cx0 : align === "right" ? cx0 + colW - 12 * u : cx0 + colW / 2;
      const cy = y + row * (statRowH(fs) + 22 * u * k);
      text(s.k.toUpperCase(), cx, cy, fit(s.k.toUpperCase(), 22 * u * fs, 700, colW - 24 * u, 9 * u), 700, "rgba(255,255,255,0.55)", align, `stat-k-${i}`);
      text(s.v, cx, cy + 22 * u * fs * 1.18 + 8 * u, fit(s.v, 42 * u * fs, fam.head, colW - 24 * u, 12 * u), fam.head, "#FFFFFF", align, `stat-v-${i}`);
    });
  }
  ctx.restore();
  return boxes;
}

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.arc(x + w - r, y + r, r, -Math.PI / 2, 0); ctx.lineTo(x + w, y + h - r);
  ctx.arc(x + w - r, y + h - r, r, 0, Math.PI / 2); ctx.lineTo(x + r, y + h); ctx.arc(x + r, y + h - r, r, Math.PI / 2, Math.PI);
  ctx.lineTo(x, y + r); ctx.arc(x + r, y + r, r, Math.PI, Math.PI * 1.5); ctx.closePath();
}

function drawSpark(ctx: CanvasRenderingContext2D, pts: SeriesPoint[], x: number, y: number, w: number, h: number, color: string) {
  const t0 = pts[0].t, t1 = pts[pts.length - 1].t;
  let lo = Math.min(...pts.map((p) => p.v)), hi = Math.max(...pts.map((p) => p.v));
  if (hi === lo) { lo -= 1; hi += 1; }
  const dot = Math.max(4, h / 30);
  const px = (t: number) => x + dot + ((t - t0) / (t1 - t0 || 1)) * (w - dot * 2);
  const py = (v: number) => y + dot + (1 - (v - lo) / (hi - lo)) * (h - dot * 2);
  ctx.save();
  ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
  ctx.beginPath();
  pts.forEach((p, i) => (i ? ctx.lineTo(px(p.t), py(p.v)) : ctx.moveTo(px(p.t), py(p.v))));
  ctx.lineTo(px(t1), y + h); ctx.lineTo(px(t0), y + h); ctx.closePath();
  const g = ctx.createLinearGradient(0, y, 0, y + h);
  g.addColorStop(0, color === POS ? "rgba(53,223,131,0.22)" : color === NEG ? "rgba(255,83,94,0.22)" : "rgba(255,255,255,0.16)"); g.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = g; ctx.fill();
  ctx.beginPath();
  pts.forEach((p, i) => (i ? ctx.lineTo(px(p.t), py(p.v)) : ctx.moveTo(px(p.t), py(p.v))));
  ctx.strokeStyle = color; ctx.lineWidth = Math.max(2, h / 60); ctx.lineJoin = "round"; ctx.stroke();
  ctx.fillStyle = color; ctx.beginPath(); ctx.arc(px(t1), py(pts[pts.length - 1].v), dot, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}

export function fileName(c: ShareConfig, now = new Date()): string {
  // The user's local date (an evening export must not carry tomorrow's UTC date).
  const d = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  return `alpha-terminal-paper-pnl-${c.period.toLowerCase()}-${c.layout}-${d}.png`;
}
