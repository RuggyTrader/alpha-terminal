// Advanced P&L card editor. Live preview drawn by the same renderer as the export (share.ts drawCard), so the PNG
// matches the preview (export is 2× resolution). Controls: period, format, background (five themes or a custom upload)
// with brightness / blur / opacity / glow, accent, logo size, font style and size, alignment, vertical position,
// username, signature, profile picture, and visibility of the dollar P&L, percentage, chart and statistics.
// Presets: save, rename, load, duplicate, delete, restore defaults; the last design is remembered on this device.
// Images are processed on this device only and never uploaded. Figures cannot be edited, only shown or hidden.

import { useEffect, useMemo, useRef, useState, type ChangeEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { VerifiedTrade } from "../types";
import {
  cardModel, checkUpload, clearImage, DEFAULT_SHARE, deletePreset, drawCard, duplicatePreset, EXPORT_SCALE, fileName, loadDesign, loadImage,
  loadPresets, MAX_PRESETS, renamePreset, saveDesign, saveImage, savePresets, SHARE_ACCENTS, SHARE_BACKGROUNDS, SHARE_FONTS, SHARE_LAYOUTS,
  SHARE_PERIODS, shareFigures, SLOT_MAX, upsertPreset, type CardAssets, type ImageSlot, type ShareConfig, type SharePreset,
} from "./share";

function useImage(src: string | null): HTMLImageElement | null {
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  useEffect(() => {
    if (!src) { setImg(null); return; }
    const el = new Image();
    let live = true;
    el.onload = () => { if (live) setImg(el); };
    el.onerror = () => { if (live) setImg(null); };
    el.src = src;
    return () => { live = false; };
  }, [src]);
  return img;
}

/** Decodes an accepted image and re-encodes it (downscaled, metadata dropped) as a data URL. */
async function processUpload(file: File, slot: ImageSlot): Promise<string> {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((res, rej) => { const el = new Image(); el.onload = () => res(el); el.onerror = () => rej(new Error("This image could not be read.")); el.src = url; });
    const max = SLOT_MAX[slot];
    const cv = document.createElement("canvas");
    const ctx = cv.getContext("2d");
    if (!ctx) throw new Error("This browser cannot process images.");
    if (slot === "avatar") {
      const s = Math.min(img.naturalWidth, img.naturalHeight);
      cv.width = cv.height = Math.min(max, s);
      ctx.drawImage(img, (img.naturalWidth - s) / 2, (img.naturalHeight - s) / 2, s, s, 0, 0, cv.width, cv.height);
      return cv.toDataURL("image/png");
    }
    const k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
    cv.width = Math.max(1, Math.round(img.naturalWidth * k)); cv.height = Math.max(1, Math.round(img.naturalHeight * k));
    ctx.drawImage(img, 0, 0, cv.width, cv.height);
    return cv.toDataURL("image/jpeg", 0.86);
  } finally {
    URL.revokeObjectURL(url);
  }
}

function Seg<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: { id: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <fieldset><legend>{label}</legend>
      <div className="ax-chips ax-chips-wrap">{options.map((p) => <button key={p.id} type="button" className={value === p.id ? "on" : ""} aria-pressed={value === p.id} onClick={() => onChange(p.id)}>{p.label}</button>)}</div>
    </fieldset>
  );
}
function Slider({ label, value, min, max, step, onChange, fmt }: { label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void; fmt: (v: number) => string }) {
  return (
    <label className="ax-slider"><span>{label}<b>{fmt(value)}</b></span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} aria-label={label} />
    </label>
  );
}
function Check({ label, checked, onChange, disabled }: { label: string; checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return <label className={`ax-toggle ${disabled ? "is-off" : ""}`}><input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} /> {label}</label>;
}
function Section({ title, children, open = false }: { title: string; children: ReactNode; open?: boolean }) {
  return <details className="ax-share-sec" open={open}><summary>{title}</summary><div className="ax-share-sec-in">{children}</div></details>;
}
const pct = (v: number) => `${Math.round(v * 100)}%`;

export function ShareEditor({ trades, funded, onClose, now = Date.now() }: { trades: VerifiedTrade[]; funded: number | null; onClose: () => void; now?: number }) {
  const [c, setC] = useState<ShareConfig>(() => loadDesign());
  const [presets, setPresets] = useState<SharePreset[]>(() => loadPresets());
  const [name, setName] = useState("");
  const [renaming, setRenaming] = useState<{ id: string; name: string } | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [bgUrl, setBgUrl] = useState<string | null>(() => loadImage("background"));
  const [avatarUrl, setAvatarUrl] = useState<string | null>(() => loadImage("avatar"));
  const [busy, setBusy] = useState(false);
  const bgImg = useImage(bgUrl), avatarImg = useImage(avatarUrl);
  const canvas = useRef<HTMLCanvasElement>(null);
  const fig = useMemo(() => shareFigures(trades, c.period, funded, now), [trades, c.period, funded, now]);
  const model = useMemo(() => cardModel(c, fig), [c, fig]);
  const assets: CardAssets = useMemo(() => ({ background: bgImg, avatar: avatarImg }), [bgImg, avatarImg]);
  const layout = SHARE_LAYOUTS.find((l) => l.id === c.layout)!;
  const set = (p: Partial<ShareConfig>) => setC((o) => ({ ...o, ...p }));
  const nav = typeof navigator === "undefined" ? null : (navigator as Navigator & { canShare?: (d: unknown) => boolean });
  const canShareFiles = useMemo(() => {
    if (!nav?.canShare || typeof nav.share !== "function" || typeof File === "undefined") return false;
    try { return nav.canShare({ files: [new File([new Uint8Array(1)], "probe.png", { type: "image/png" })] }); } catch { return false; }
  }, [nav]);

  useEffect(() => { saveDesign(c); }, [c]);
  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext?.("2d");
    if (!el || !ctx) return;
    el.width = layout.w; el.height = layout.h;
    drawCard(ctx, c, model, assets, 1);
  }, [c, model, layout, assets]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);

  const persist = (list: SharePreset[], msg: string) => {
    setPresets(list);
    setStatus(savePresets(list) ? msg : `${msg} (this browser would not save it; it lasts until you close the editor)`);
  };

  const upload = async (slot: ImageSlot, e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const bad = checkUpload(file);
    if (bad) { setStatus(bad); return; }
    try {
      setBusy(true);
      const data = await processUpload(file, slot);
      const stored = saveImage(slot, data);
      if (slot === "background") { setBgUrl(data); set({ background: "custom" }); } else { setAvatarUrl(data); set({ showAvatar: true }); }
      setStatus(`${slot === "background" ? "Background" : "Profile picture"} added${stored ? "" : " (too large to remember on this device; it lasts until you close the editor)"}.`);
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "This image could not be used.");
    } finally { setBusy(false); }
  };
  const removeImage = (slot: ImageSlot) => {
    clearImage(slot);
    if (slot === "background") { setBgUrl(null); if (c.background === "custom") set({ background: "black" }); } else { setAvatarUrl(null); set({ showAvatar: false }); }
  };

  /** Renders the export at 2× on a fresh canvas with the same renderer and config as the preview. */
  const renderBlob = () => new Promise<Blob | null>((res) => {
    const cv = document.createElement("canvas");
    cv.width = layout.w * EXPORT_SCALE; cv.height = layout.h * EXPORT_SCALE;
    const ctx = cv.getContext("2d");
    if (!ctx) { res(null); return; }
    drawCard(ctx, c, model, assets, EXPORT_SCALE);
    cv.toBlob((b) => res(b), "image/png");
  });
  const download = async () => {
    setBusy(true);
    const blob = await renderBlob();
    setBusy(false);
    if (!blob) { setStatus("Export failed: this browser could not create the image."); return; }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = fileName(c); a.rel = "noopener"; document.body.appendChild(a); a.click(); a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
    setStatus(`Downloaded ${fileName(c)} (${layout.w * EXPORT_SCALE}×${layout.h * EXPORT_SCALE}, ${Math.round(blob.size / 1024)} KB).`);
  };
  const share = async () => {
    setBusy(true);
    const blob = await renderBlob();
    setBusy(false);
    if (!blob || !nav) { setStatus("Export failed: this browser could not create the image."); return; }
    const file = new File([blob], fileName(c), { type: "image/png" });
    try { await nav.share({ files: [file], title: "ALPHA TERMINAL PAPER P&L" }); setStatus("Shared."); }
    catch (e) { setStatus(e instanceof Error && e.name === "AbortError" ? "Sharing cancelled." : "Sharing is not available here; use Download PNG."); }
  };

  const dialog = (
    <div className="ax-modal" role="dialog" aria-modal="true" aria-label="P&L card editor">
      <div className="ax-modal-in">
        <header className="ax-modal-h">
          <h2>P&amp;L card</h2>
          <button type="button" className="ax-icon-btn" onClick={onClose} aria-label="Close">×</button>
        </header>
        <div className="ax-share">
          <div className="ax-share-preview">
            <canvas ref={canvas} className={`ax-share-canvas ax-share-${c.layout}`} aria-label={`Preview: ${fig.periodLabel} P&L ${model.headline}`} data-headline={model.headline} />
            <div className="ax-share-actions">
              {canShareFiles ? <button type="button" className="ax-btn" onClick={share} disabled={busy}>Share</button> : null}
              <button type="button" className="ax-btn ax-btn-accent" onClick={download} disabled={busy}>Download PNG</button>
            </div>
            {status ? <p className="ax-note" role="status">{status}</p> : null}
            <p className="ax-note">Verified closed PAPER trades only, realized after fees. Rendered on this device; always marked PAPER · simulated.</p>
          </div>
          <div className="ax-share-ctl">
            <Section title="Content" open>
              <Seg label="Period" value={c.period} onChange={(v) => set({ period: v })} options={SHARE_PERIODS} />
              <fieldset><legend>Show</legend>
                <div className="ax-toggles">
                  <Check label="Dollar P&L" checked={c.showAmount} onChange={(v) => set({ showAmount: v })} />
                  <Check label="Percentage" checked={c.showPercent} onChange={(v) => set({ showPercent: v })} />
                  <Check label="Chart" checked={c.showChart} onChange={(v) => set({ showChart: v })} />
                  <Check label="Trading statistics" checked={c.showStats} onChange={(v) => set({ showStats: v })} />
                  <Check label="Win rate" checked={c.showWinRate} disabled={!c.showStats} onChange={(v) => set({ showWinRate: v })} />
                  <Check label="Trade count" checked={c.showTrades} disabled={!c.showStats} onChange={(v) => set({ showTrades: v })} />
                  <Check label="Profit factor" checked={c.showProfitFactor} disabled={!c.showStats} onChange={(v) => set({ showProfitFactor: v })} />
                </div>
              </fieldset>
            </Section>
            <Section title="Layout and type" open>
              <Seg label="Format" value={c.layout} onChange={(v) => set({ layout: v })} options={SHARE_LAYOUTS} />
              <Seg label="Font style" value={c.font} onChange={(v) => set({ font: v })} options={SHARE_FONTS} />
              <Seg label="Text alignment" value={c.align} onChange={(v) => set({ align: v })} options={[{ id: "left", label: "Left" }, { id: "center", label: "Centre" }, { id: "right", label: "Right" }]} />
              <Seg label="Text position" value={c.position} onChange={(v) => set({ position: v })} options={[{ id: "top", label: "Top" }, { id: "center", label: "Middle" }, { id: "bottom", label: "Bottom" }]} />
              <Slider label="Font size" value={c.fontScale} min={0.8} max={1.25} step={0.05} onChange={(v) => set({ fontScale: v })} fmt={pct} />
              <Slider label="Logo size" value={c.logoSize} min={0.7} max={1.5} step={0.05} onChange={(v) => set({ logoSize: v })} fmt={pct} />
            </Section>
            <Section title="Background and colour">
              <Seg label="Background" value={c.background} onChange={(v) => set({ background: v })} options={SHARE_BACKGROUNDS.filter((b) => b.id !== "custom" || bgUrl)} />
              <div className="ax-upload">
                <label className="ax-btn ax-btn-sm">Upload background<input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => upload("background", e)} hidden /></label>
                {bgUrl ? <button type="button" className="ax-clear" onClick={() => removeImage("background")}>Remove</button> : null}
              </div>
              <Slider label="Background brightness" value={c.bgBrightness} min={0.4} max={1.6} step={0.05} onChange={(v) => set({ bgBrightness: v })} fmt={pct} />
              <Slider label="Background blur" value={c.bgBlur} min={0} max={24} step={1} onChange={(v) => set({ bgBlur: v })} fmt={(v) => `${v}px`} />
              <Slider label="Background opacity" value={c.bgOpacity} min={0} max={1} step={0.05} onChange={(v) => set({ bgOpacity: v })} fmt={pct} />
              <Slider label="Background glow" value={c.glow} min={0} max={1} step={0.05} onChange={(v) => set({ glow: v })} fmt={pct} />
              <fieldset><legend>Brand accent</legend>
                <div className="ax-swatches">
                  {SHARE_ACCENTS.map((a) => <button key={a} type="button" className={c.accent.toLowerCase() === a.toLowerCase() ? "on" : ""} style={{ background: a }} aria-label={`Accent ${a}`} aria-pressed={c.accent.toLowerCase() === a.toLowerCase()} onClick={() => set({ accent: a })} />)}
                  <label className="ax-swatch-custom" aria-label="Custom accent colour"><input type="color" value={c.accent} onChange={(e) => set({ accent: e.target.value })} /></label>
                </div>
              </fieldset>
            </Section>
            <Section title="Identity">
              <label className="ax-field">Username<input maxLength={24} value={c.username} placeholder="Optional" onChange={(e) => set({ username: e.target.value.replace(/^@+/, "") })} /></label>
              <label className="ax-field">Signature<input maxLength={60} value={c.signature} placeholder="Optional" onChange={(e) => set({ signature: e.target.value })} /></label>
              <div className="ax-upload">
                <label className="ax-btn ax-btn-sm">Upload profile picture or logo<input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => upload("avatar", e)} hidden /></label>
                {avatarUrl ? <button type="button" className="ax-clear" onClick={() => removeImage("avatar")}>Remove</button> : null}
              </div>
              <Check label="Show profile picture" checked={c.showAvatar} disabled={!avatarUrl} onChange={(v) => set({ showAvatar: v })} />
              <p className="ax-note">PNG, JPEG or WebP up to 10 MB. Images are re-encoded on this device (location metadata removed) and never uploaded.</p>
            </Section>
            <Section title={`Presets (${presets.length}/${MAX_PRESETS})`} open>
              <div className="ax-preset-save">
                <input aria-label="Preset name" placeholder="Preset name" maxLength={40} value={name} onChange={(e) => setName(e.target.value)} />
                <button type="button" className="ax-btn" onClick={() => { persist(upsertPreset(presets, name, c), `Saved "${name.trim() || "Preset"}"`); setName(""); }}>Save</button>
              </div>
              {presets.length ? (
                <ul className="ax-presets">{presets.map((p) => (
                  <li key={p.id}>
                    {renaming?.id === p.id ? (
                      <form className="ax-preset-rename" onSubmit={(e) => { e.preventDefault(); const next = renamePreset(presets, p.id, renaming.name); persist(next, next === presets ? "That name is already used." : `Renamed to "${renaming.name.trim() || "Preset"}"`); setRenaming(null); }}>
                        <input aria-label={`New name for ${p.name}`} maxLength={40} value={renaming.name} autoFocus onChange={(e) => setRenaming({ id: p.id, name: e.target.value })} />
                        <button type="submit" className="ax-btn ax-btn-sm">OK</button>
                      </form>
                    ) : (
                      <button type="button" className="ax-preset" onClick={() => { setC(p.config); setStatus(`Loaded "${p.name}"`); }}>{p.name}</button>
                    )}
                    <span className="ax-preset-ops">
                      <button type="button" onClick={() => setRenaming({ id: p.id, name: p.name })} aria-label={`Rename ${p.name}`}>Rename</button>
                      <button type="button" onClick={() => persist(duplicatePreset(presets, p.id), `Duplicated "${p.name}"`)} disabled={presets.length >= MAX_PRESETS} aria-label={`Duplicate ${p.name}`}>Duplicate</button>
                      <button type="button" onClick={() => persist(deletePreset(presets, p.id), `Deleted "${p.name}"`)} aria-label={`Delete ${p.name}`}>Delete</button>
                    </span>
                  </li>
                ))}</ul>
              ) : <p className="ax-note">No saved presets yet.</p>}
              <button type="button" className="ax-btn ax-btn-sm" onClick={() => { setC(DEFAULT_SHARE); setStatus("Default design restored."); }}>Restore defaults</button>
            </Section>
          </div>
        </div>
      </div>
    </div>
  );
  // Rendered on <body>: the page container animates with transforms, which would trap a fixed overlay under the nav.
  return typeof document === "undefined" ? dialog : createPortal(dialog, document.body);
}
