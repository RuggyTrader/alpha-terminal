// Advanced P&L sharing editor: live preview, period / layout / background / accent, which figures to show (amounts can
// be hidden for percent-only sharing), title and caption, saved presets (this browser only) and PNG export. The image is
// rendered locally on a canvas; nothing is uploaded. Every card carries the PAPER watermark.

import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { VerifiedTrade } from "../types";
import {
  cardModel, DEFAULT_SHARE, drawCard, fileName, loadPresets, savePresets, SHARE_ACCENTS, SHARE_BACKGROUNDS, SHARE_LAYOUTS, SHARE_PERIODS,
  shareFigures, upsertPreset, type ShareConfig, type SharePreset,
} from "./share";

type Toggle = "showAmount" | "showPercent" | "showWinRate" | "showTrades" | "showProfitFactor" | "showBestTrade" | "showDate";
const TOGGLES: { k: Toggle; label: string }[] = [
  { k: "showAmount", label: "Dollar amounts" }, { k: "showPercent", label: "Return %" }, { k: "showTrades", label: "Trade count" },
  { k: "showWinRate", label: "Win rate" }, { k: "showProfitFactor", label: "Profit factor" }, { k: "showBestTrade", label: "Best trade" }, { k: "showDate", label: "Date range" },
];

export function ShareEditor({ trades, funded, onClose, now = Date.now() }: { trades: VerifiedTrade[]; funded: number | null; onClose: () => void; now?: number }) {
  const [presets, setPresets] = useState<SharePreset[]>(() => loadPresets());
  const [c, setC] = useState<ShareConfig>(() => presets[0]?.config ?? DEFAULT_SHARE);
  const [name, setName] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const fig = useMemo(() => shareFigures(trades, c.period, funded, now), [trades, c.period, funded, now]);
  const model = useMemo(() => cardModel(c, fig), [c, fig]);
  const layout = SHARE_LAYOUTS.find((l) => l.id === c.layout)!;
  const set = (p: Partial<ShareConfig>) => setC((o) => ({ ...o, ...p }));

  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext?.("2d");
    if (!el || !ctx) return;
    el.width = layout.w; el.height = layout.h;
    drawCard(ctx, c, model, fig.periodLabel);
  }, [c, model, fig.periodLabel, layout]);

  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);

  const persist = (list: SharePreset[]) => { setPresets(list); savePresets(list); };
  const exportPng = () => {
    const el = canvas.current;
    if (!el) return;
    el.toBlob(async (blob) => {
      if (!blob) { setStatus("Export failed: this browser could not create the image."); return; }
      const file = typeof File === "undefined" ? null : new File([blob], fileName(c), { type: "image/png" });
      const nav = navigator as Navigator & { canShare?: (d: unknown) => boolean };
      if (file && nav.canShare?.({ files: [file] }) && typeof nav.share === "function" && matchMedia("(pointer: coarse)").matches) {
        try { await nav.share({ files: [file], title: "PAPER P&L" }); setStatus("Shared."); return; } catch { /* cancelled: fall back to download */ }
      }
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = fileName(c); document.body.appendChild(a); a.click(); a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 4000);
      setStatus(`Saved ${fileName(c)}`);
    }, "image/png");
  };

  const dialog = (
    <div className="ax-modal" role="dialog" aria-modal="true" aria-label="Share P&L">
      <div className="ax-modal-in">
        <header className="ax-modal-h">
          <h2>Share P&amp;L</h2>
          <button type="button" className="ax-icon-btn" onClick={onClose} aria-label="Close">×</button>
        </header>
        <div className="ax-share">
          <div className="ax-share-preview">
            <canvas ref={canvas} className={`ax-share-canvas ax-share-${c.layout}`} aria-label={`Preview: ${fig.periodLabel} P&L ${model.headline}`} />
            <p className="ax-note">Rendered on this device. Always watermarked PAPER · simulated.</p>
          </div>
          <div className="ax-share-ctl">
            <fieldset><legend>Period</legend>
              <div className="ax-chips">{SHARE_PERIODS.map((p) => <button key={p.id} type="button" className={c.period === p.id ? "on" : ""} aria-pressed={c.period === p.id} onClick={() => set({ period: p.id })}>{p.label}</button>)}</div>
            </fieldset>
            <fieldset><legend>Layout</legend>
              <div className="ax-chips">{SHARE_LAYOUTS.map((p) => <button key={p.id} type="button" className={c.layout === p.id ? "on" : ""} aria-pressed={c.layout === p.id} onClick={() => set({ layout: p.id })}>{p.label}</button>)}</div>
            </fieldset>
            <fieldset><legend>Background</legend>
              <div className="ax-chips">{SHARE_BACKGROUNDS.map((p) => <button key={p.id} type="button" className={c.background === p.id ? "on" : ""} aria-pressed={c.background === p.id} onClick={() => set({ background: p.id })}>{p.label}</button>)}</div>
            </fieldset>
            <fieldset><legend>Accent</legend>
              <div className="ax-swatches">{SHARE_ACCENTS.map((a) => <button key={a} type="button" className={c.accent === a ? "on" : ""} style={{ background: a }} aria-label={`Accent ${a}`} aria-pressed={c.accent === a} onClick={() => set({ accent: a })} />)}</div>
            </fieldset>
            <fieldset><legend>Show</legend>
              <div className="ax-toggles">{TOGGLES.map((t) => (
                <label key={t.k} className="ax-toggle"><input type="checkbox" checked={c[t.k]} onChange={(e) => set({ [t.k]: e.target.checked } as Partial<ShareConfig>)} /> {t.label}</label>
              ))}</div>
            </fieldset>
            <label className="ax-field">Title<input maxLength={40} value={c.title} onChange={(e) => set({ title: e.target.value })} /></label>
            <label className="ax-field">Caption<input maxLength={120} value={c.caption} placeholder="Optional" onChange={(e) => set({ caption: e.target.value })} /></label>
            <fieldset><legend>Presets</legend>
              <div className="ax-preset-save">
                <input aria-label="Preset name" placeholder="Preset name" maxLength={40} value={name} onChange={(e) => setName(e.target.value)} />
                <button type="button" className="ax-btn" onClick={() => { persist(upsertPreset(presets, name, c)); setStatus(`Preset "${name.trim() || "Preset"}" saved`); setName(""); }}>Save</button>
              </div>
              {presets.length ? (
                <ul className="ax-presets">{presets.map((p) => (
                  <li key={p.id}>
                    <button type="button" className="ax-preset" onClick={() => { setC(p.config); setStatus(`Applied "${p.name}"`); }}>{p.name}</button>
                    <button type="button" className="ax-icon-btn" aria-label={`Delete preset ${p.name}`} onClick={() => persist(presets.filter((x) => x.id !== p.id))}>×</button>
                  </li>
                ))}</ul>
              ) : <p className="ax-note">No saved presets yet.</p>}
            </fieldset>
            <div className="ax-share-actions">
              <button type="button" className="ax-btn" onClick={() => setC(DEFAULT_SHARE)}>Reset</button>
              <button type="button" className="ax-btn ax-btn-accent" onClick={exportPng}>Export image</button>
            </div>
            {status ? <p className="ax-note" role="status">{status}</p> : null}
          </div>
        </div>
      </div>
    </div>
  );
  // Rendered on <body>: the page container animates with transforms, which would trap a fixed overlay under the nav.
  return typeof document === "undefined" ? dialog : createPortal(dialog, document.body);
}
