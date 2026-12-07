// Interactive portfolio chart. Dragging (mouse, pen or touch) or arrow keys scrub through history; the parent shows the
// scrubbed value and date in the header (Robinhood-style). Steps only at real closes: no interpolation between trades.

import { useCallback, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { CHART_RANGES, nearestIndex, type ChartRange, type SeriesPoint } from "./model";

const W = 1000, H = 260, PAD_Y = 18;

export function chartPath(points: SeriesPoint[]): { d: string; x: (i: number) => number; y: (v: number) => number } {
  const t0 = points[0]?.t ?? 0, t1 = points[points.length - 1]?.t ?? 1;
  const vs = points.map((p) => p.v);
  const lo = Math.min(...vs), hi = Math.max(...vs);
  const span = hi - lo || Math.max(1, Math.abs(hi) * 0.01);
  const xt = (t: number) => ((t - t0) / (t1 - t0 || 1)) * W;
  const y = (v: number) => PAD_Y + (1 - (v - (hi === lo ? lo - span / 2 : lo)) / span) * (H - 2 * PAD_Y);
  let d = "";
  points.forEach((p, i) => {
    d += i === 0 ? `M${xt(p.t).toFixed(1)},${y(p.v).toFixed(1)}` : ` H${xt(p.t).toFixed(1)} V${y(p.v).toFixed(1)}`;
  });
  return { d, x: (i: number) => xt(points[i].t), y };
}

export function PortfolioChart({
  points, range, onRange, onScrub, tone,
}: {
  points: SeriesPoint[];
  range: ChartRange;
  onRange: (r: ChartRange) => void;
  /** Index into points while scrubbing; null when released. */
  onScrub: (i: number | null) => void;
  tone: "pos" | "neg" | "flat";
}) {
  const box = useRef<HTMLDivElement>(null);
  const [idx, setIdx] = useState<number | null>(null);
  const drawable = points.length >= 2;
  const geo = drawable ? chartPath(points) : null;

  const pick = useCallback((clientX: number) => {
    const r = box.current?.getBoundingClientRect();
    if (!r || !drawable) return;
    const i = nearestIndex(points, (clientX - r.left) / r.width);
    setIdx(i); onScrub(i);
  }, [points, drawable, onScrub]);
  const release = () => { setIdx(null); onScrub(null); };

  const onKey = (e: KeyboardEvent) => {
    if (!drawable) return;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      const cur = idx ?? points.length - 1;
      const n = Math.max(0, Math.min(points.length - 1, cur + (e.key === "ArrowLeft" ? -1 : 1)));
      setIdx(n); onScrub(n);
    } else if (e.key === "Escape") release();
  };

  return (
    <div className="pc">
      <div
        ref={box}
        className={`pc-plot pc-${tone} ${idx !== null ? "is-scrub" : ""}`}
        role="slider"
        tabIndex={0}
        aria-label="Portfolio history. Drag or use the arrow keys to scrub."
        aria-valuemin={0}
        aria-valuemax={Math.max(0, points.length - 1)}
        aria-valuenow={idx ?? Math.max(0, points.length - 1)}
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
                <stop offset="0" stopColor="currentColor" stopOpacity="0.22" />
                <stop offset="1" stopColor="currentColor" stopOpacity="0" />
              </linearGradient>
            </defs>
            <line className="pc-base" x1={0} x2={W} y1={geo.y(points[0].v)} y2={geo.y(points[0].v)} />
            <path className="pc-area" d={`${geo.d} V${H} H0 Z`} fill="url(#pc-fill)" />
            <path className="pc-line" d={geo.d} vectorEffect="non-scaling-stroke" />
            {idx !== null ? (
              <>
                <line className="pc-cursor" x1={geo.x(idx)} x2={geo.x(idx)} y1={0} y2={H} vectorEffect="non-scaling-stroke" />
                <path className="pc-dim" d={`M${geo.x(idx)},0 H${W} V${H} H${geo.x(idx)} Z`} />
              </>
            ) : null}
          </svg>
        ) : (
          <div className="pc-empty">{points.length === 1 ? "One data point so far: the chart starts after the first closed trade." : "No portfolio history yet."}</div>
        )}
        {geo && idx !== null ? (
          <i className="pc-dot" style={{ left: `${(geo.x(idx) / W) * 100}%`, top: `${(geo.y(points[idx].v) / H) * 100}%` }} aria-hidden />
        ) : geo ? (
          <i className="pc-dot is-live" style={{ left: "100%", top: `${(geo.y(points[points.length - 1].v) / H) * 100}%` }} aria-hidden />
        ) : null}
      </div>
      <div className="pc-ranges" role="tablist" aria-label="Chart range">
        {CHART_RANGES.map((r) => (
          <button key={r} type="button" role="tab" aria-selected={r === range} className={r === range ? "on" : ""} onClick={() => onRange(r)}>{r}</button>
        ))}
      </div>
    </div>
  );
}
