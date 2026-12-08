// Approved chart: wide, borderless, thin smooth line, faint green/red gradient, small latest-value dot with a subtle
// halo, smooth rescaling between ranges and data updates. Dragging (mouse, pen, touch) or arrow keys scrub; a crosshair
// marks the point and the parent shows its value and time. The line is monotone between real data points (no
// overshoot, so it never shows a value beyond the recorded ones). Chart motion is independent of the rolling digits.

import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { CHART_RANGES, nearestIndex, type ChartRange, type SeriesPoint } from "./model";
import { motionReduced } from "./motionPref";

const W = 1000, H = 260, PAD_Y = 22;
export const CHART_TWEEN_MS = 420;

export interface Domain { t0: number; t1: number; lo: number; hi: number }
export function domainOf(points: SeriesPoint[]): Domain {
  const vs = points.map((p) => p.v);
  let lo = Math.min(...vs), hi = Math.max(...vs);
  if (hi === lo) { const pad = Math.max(1, Math.abs(hi) * 0.01); lo -= pad; hi += pad; }
  return { t0: points[0]?.t ?? 0, t1: points[points.length - 1]?.t ?? 1, lo, hi };
}

/** Monotone cubic (Fritsch–Carlson) path through the points: smooth, and never beyond neighbouring values. */
export function chartPath(points: SeriesPoint[], dom: Domain = domainOf(points)): { d: string; x: (i: number) => number; y: (v: number) => number } {
  const xt = (t: number) => ((t - dom.t0) / (dom.t1 - dom.t0 || 1)) * W;
  const y = (v: number) => PAD_Y + (1 - (v - dom.lo) / (dom.hi - dom.lo || 1)) * (H - 2 * PAD_Y);
  const xs = points.map((p) => xt(p.t)), ys = points.map((p) => y(p.v));
  const n = points.length;
  if (n === 0) return { d: "", x: () => 0, y };
  let d = `M${xs[0].toFixed(1)},${ys[0].toFixed(1)}`;
  if (n === 2) d += ` L${xs[1].toFixed(1)},${ys[1].toFixed(1)}`;
  if (n > 2) {
    const dx: number[] = [], m: number[] = [];
    for (let i = 0; i < n - 1; i++) { dx.push(xs[i + 1] - xs[i] || 1e-6); m.push((ys[i + 1] - ys[i]) / (dx[i])); }
    const tan: number[] = [m[0]];
    for (let i = 1; i < n - 1; i++) tan.push(m[i - 1] * m[i] <= 0 ? 0 : (3 * (dx[i - 1] + dx[i])) / ((2 * dx[i] + dx[i - 1]) / m[i - 1] + (dx[i] + 2 * dx[i - 1]) / m[i]));
    tan.push(m[n - 2]);
    for (let i = 0; i < n - 1; i++) {
      const h = dx[i] / 3;
      d += ` C${(xs[i] + h).toFixed(1)},${(ys[i] + tan[i] * h).toFixed(1)} ${(xs[i + 1] - h).toFixed(1)},${(ys[i + 1] - tan[i + 1] * h).toFixed(1)} ${xs[i + 1].toFixed(1)},${ys[i + 1].toFixed(1)}`;
    }
  }
  return { d, x: (i: number) => xs[i], y };
}

/** Consecutive runs of points between gaps (a point with gap: true starts a new run). */
export function segmentsOf(points: SeriesPoint[]): SeriesPoint[][] {
  const out: SeriesPoint[][] = [];
  for (const p of points) { if (!out.length || p.gap) out.push([p]); else out[out.length - 1].push(p); }
  return out;
}

/** Line and area paths; a gap is never bridged (each run is drawn and filled on its own). */
export function chartGeometry(points: SeriesPoint[], dom: Domain) {
  const all = chartPath(points, dom);
  const segs = segmentsOf(points);
  if (segs.length <= 1) return { ...all, area: `${all.d} L${all.x(points.length - 1).toFixed(1)},${H} L${all.x(0).toFixed(1)},${H} Z`, gaps: 0 };
  let i = 0;
  const parts = segs.map((sg) => {
    const g = chartPath(sg, dom), a = i, b = i + sg.length - 1; i += sg.length;
    return { d: g.d, area: sg.length > 1 ? `${g.d} L${all.x(b).toFixed(1)},${H} L${all.x(a).toFixed(1)},${H} Z` : "" };
  });
  return { d: parts.map((p) => p.d).join(" "), area: parts.map((p) => p.area).filter(Boolean).join(" "), x: all.x, y: all.y, gaps: segs.length - 1 };
}

/** Eases the domain to its new value so a new range or new data rescales smoothly instead of jumping. */
function useTweenedDomain(target: Domain | null): Domain | null {
  const [cur, setCur] = useState<Domain | null>(target);
  const from = useRef<Domain | null>(target);
  const key = target ? `${target.t0}|${target.t1}|${target.lo}|${target.hi}` : "";
  useEffect(() => {
    if (!target) { setCur(null); from.current = null; return; }
    const a = from.current;
    if (!a || motionReduced() || typeof requestAnimationFrame === "undefined") { setCur(target); from.current = target; return; }
    const start = performance.now();
    let raf = 0;
    const ease = (x: number) => 1 - Math.pow(1 - x, 3);
    const step = (now: number) => {
      const k = ease(Math.min(1, (now - start) / CHART_TWEEN_MS));
      const lerp = (p: number, q: number) => p + (q - p) * k;
      const d = { t0: lerp(a.t0, target.t0), t1: lerp(a.t1, target.t1), lo: lerp(a.lo, target.lo), hi: lerp(a.hi, target.hi) };
      from.current = d; setCur(d);
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return target ? cur ?? target : null;
}

export function PortfolioChart({
  points, range, onRange, onScrub, tone, label = "Realized P&L history", empty,
}: {
  /** Text when there is nothing to draw (defaults to the realized-P&L wording). */
  empty?: string;
  points: SeriesPoint[];
  range: ChartRange;
  onRange: (r: ChartRange) => void;
  /** Index into points while scrubbing; null when released. */
  onScrub: (i: number | null) => void;
  tone: "pos" | "neg" | "flat";
  label?: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [idx, setIdx] = useState<number | null>(null);
  const drawable = points.length >= 2;
  const dom = useTweenedDomain(drawable ? domainOf(points) : null);
  const geo = drawable && dom ? chartGeometry(points, dom) : null;

  const pick = useCallback((clientX: number) => {
    const r = box.current?.getBoundingClientRect();
    if (!r || !drawable) return;
    const i = nearestIndex(points, (clientX - r.left) / r.width);
    setIdx(i); onScrub(i);
  }, [points, drawable, onScrub]);
  const release = () => { setIdx(null); onScrub(null); };
  useEffect(() => { setIdx(null); }, [range]);

  const onKey = (e: KeyboardEvent) => {
    if (!drawable) return;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      const cur = idx ?? points.length - 1;
      const n = Math.max(0, Math.min(points.length - 1, cur + (e.key === "ArrowLeft" ? -1 : 1)));
      setIdx(n); onScrub(n);
    } else if (e.key === "Escape") release();
  };
  const last = points.length - 1;
  const at = idx ?? last;

  return (
    <div className="pc">
      <div
        ref={box}
        className={`pc-plot pc-${tone} ${idx !== null ? "is-scrub" : ""}`}
        role="slider"
        tabIndex={0}
        aria-label={`${label}. Drag or use the arrow keys to scrub.`}
        aria-valuemin={0}
        aria-valuemax={Math.max(0, last)}
        aria-valuenow={Math.max(0, at)}
        onPointerDown={(e: PointerEvent) => { (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId); pick(e.clientX); }}
        onPointerMove={(e: PointerEvent) => { if (e.pointerType === "mouse" || e.buttons) pick(e.clientX); }}
        onPointerUp={(e: PointerEvent) => { if (e.pointerType !== "mouse") release(); }}
        onPointerLeave={release}
        onPointerCancel={release}
        onKeyDown={onKey}
        onBlur={release}
      >
        {geo ? (
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden>
            <defs>
              <linearGradient id="pc-fill" x1="0" x2="0" y1="0" y2="1">
                <stop offset="0" stopColor="currentColor" stopOpacity="0.16" />
                <stop offset="1" stopColor="currentColor" stopOpacity="0" />
              </linearGradient>
            </defs>
            <line className="pc-base" x1={0} x2={W} y1={geo.y(points[0].v)} y2={geo.y(points[0].v)} />
            <path className="pc-area" d={geo.area} fill="url(#pc-fill)" />
            <path className="pc-line" d={geo.d} vectorEffect="non-scaling-stroke" />
            {idx !== null ? (
              <>
                <path className="pc-dim" d={`M${geo.x(idx)},0 H${W} V${H} H${geo.x(idx)} Z`} />
                <line className="pc-cursor" x1={geo.x(idx)} x2={geo.x(idx)} y1={0} y2={H} vectorEffect="non-scaling-stroke" />
                <line className="pc-cursor pc-cursor-h" x1={0} x2={W} y1={geo.y(points[idx].v)} y2={geo.y(points[idx].v)} vectorEffect="non-scaling-stroke" />
              </>
            ) : null}
          </svg>
        ) : (
          <div className="pc-empty">{empty ?? (points.length === 1 ? "One data point so far: the line starts after the next closed trade." : "No closed PAPER trades in this period.")}</div>
        )}
        {geo ? (
          <i className={`pc-dot ${idx === null ? "is-live" : ""}`} style={{ left: `${(geo.x(at) / W) * 100}%`, top: `${(geo.y(points[at].v) / H) * 100}%` }} aria-hidden />
        ) : null}
      </div>
      <div className="pc-ranges" role="tablist" aria-label="Chart period">
        {CHART_RANGES.map((r) => (
          <button key={r} type="button" role="tab" aria-selected={r === range} className={r === range ? "on" : ""} onClick={() => onRange(r)}>{r}</button>
        ))}
      </div>
    </div>
  );
}
