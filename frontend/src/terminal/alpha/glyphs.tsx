// Redesign glyphs: the orange α emblem and the header / sharing icons. Original line icons, no third-party artwork.

export const ALPHA_ORANGE = "#FF8B38";

/** Orange circle with a black lowercase Greek alpha. */
export function AlphaGlyph({ size = 28, color = ALPHA_ORANGE, ink = "#000000" }: { size?: number; color?: string; ink?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden className="ax-glyph">
      <circle cx="16" cy="16" r="16" fill={color} />
      <path d="M22.6 10.6c-1 4.3-2.7 10.8-6.9 10.8-2.9 0-4.6-2.5-4.6-5.4 0-3.3 2.2-5.6 4.9-5.6 3.9 0 4.6 4.8 7.6 11"
        fill="none" stroke={ink} strokeWidth="2.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

const STROKE = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" } as const;

export function SunIcon({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...STROKE}>
      <circle cx="12" cy="12" r="4.2" />
      <path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6" />
    </svg>
  );
}

export function BellIcon({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...STROKE}>
      <path d="M6 16.5V11a6 6 0 1 1 12 0v5.5l1.5 2h-15zM10 20.5a2.2 2.2 0 0 0 4 0" />
    </svg>
  );
}

export function TrophyIcon({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...STROKE}>
      <path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H4.5v1.5A3.5 3.5 0 0 0 8 11M16 6h3.5v1.5A3.5 3.5 0 0 1 16 11M12 13v4M8.5 20.5h7M9.5 17h5v3.5h-5z" />
    </svg>
  );
}

export function SortIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...STROKE}>
      <path d="M8 4v16M4.5 7.5 8 4l3.5 3.5M16 20V4M12.5 16.5 16 20l3.5-3.5" />
    </svg>
  );
}

/** Market shortcut icons: coin, candles, contract. */
export function MarketIcon({ kind, size = 20 }: { kind: "crypto" | "stocks" | "futures"; size?: number }) {
  const d = kind === "crypto"
    ? "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17zM10 8h3.2a2 2 0 0 1 0 4H10zm0 4h3.7a2 2 0 0 1 0 4H10zM11 6.5V8M11 16v1.5"
    : kind === "stocks"
      ? "M4 20h16M7 16V9M7 9h0M5.5 10h3v5h-3zM12 13V5M10.5 7h3v5h-3zM17 18v-6M15.5 12.5h3v4h-3z"
      : "M6 3.5h9l3 3v14H6zM15 3.5v3h3M9 11h6M9 14.5h6M9 18h3.5";
  return <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...STROKE}><path d={d} /></svg>;
}
