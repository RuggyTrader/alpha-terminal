// Circular win-rate visualization: a thin green arc for wins over a red track for losses, drawn in from zero once
// (900 ms) when shown. Reduced motion shows the final arc at once. N/A when there are no closed trades.

const R = 52, C = 2 * Math.PI * R;
export const RING_MS = 900;

export function ringOffset(rate: number | null): number {
  if (rate === null || !Number.isFinite(rate)) return C;
  return C * (1 - Math.min(100, Math.max(0, rate)) / 100);
}

export function WinRateRing({ rate, wins, losses }: { rate: number | null; wins: number; losses: number }) {
  const off = ringOffset(rate);
  return (
    <figure className="ax-ring" aria-label={rate === null ? "Win rate N/A" : `Win rate ${rate.toFixed(1)}%: ${wins} wins, ${losses} losses`}>
      <svg viewBox="0 0 120 120" aria-hidden>
        <circle className={`ax-ring-track ${losses ? "has-loss" : ""}`} cx="60" cy="60" r={R} />
        {rate !== null ? (
          <circle className="ax-ring-arc" cx="60" cy="60" r={R} strokeDasharray={C.toFixed(2)} style={{ ["--off" as string]: off.toFixed(2), ["--len" as string]: C.toFixed(2) }} />
        ) : null}
      </svg>
      <figcaption>
        <b>{rate === null ? "N/A" : `${rate.toFixed(1)}%`}</b>
        <span>Win rate</span>
      </figcaption>
    </figure>
  );
}
