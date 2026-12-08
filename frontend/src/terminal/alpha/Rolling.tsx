// Rolling financial digits: every digit is a vertical strip 0–9 that slides to its new value. Digits are keyed from the
// right (ones, tens, …) so a value that gains a digit rolls in place instead of shifting. Durations come from the approved
// spec (MOTION): whole dollars 320 ms, cents 95 ms, P&L 260 ms. prefers-reduced-motion turns the roll off (alpha.css).

import type { CSSProperties } from "react";
import { MOTION, splitMoney } from "./model";

const DIGITS = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"];

function Strip({ ch, ms }: { ch: string; ms: number }) {
  if (!/\d/.test(ch)) return <span className="rd-sym">{ch}</span>;
  const n = Number(ch);
  return (
    <span className="rd-col" aria-hidden>
      <span className="rd-strip" style={{ transform: `translateY(${-n * 10}%)`, transitionDuration: `${ms}ms` } as CSSProperties}>
        {DIGITS.map((d) => <span key={d}>{d}</span>)}
      </span>
      <span className="rd-ghost">{ch}</span>
    </span>
  );
}

/** Rolls a string of characters, keying from the right so place values keep their slot. */
export function RollingText({ text, ms, className }: { text: string; ms: number; className?: string }) {
  const chars = [...text];
  return (
    <span className={`rd ${className ?? ""}`}>
      {chars.map((c, i) => <Strip key={chars.length - i} ch={c} ms={ms} />)}
    </span>
  );
}

/** Portfolio value: dollars roll at 320 ms, cents at 95 ms. */
export function RollingMoney({ value, className, signed = false, label }: { value: number; className?: string; signed?: boolean; label?: string }) {
  const p = splitMoney(value, signed);
  const text = `${p.sign}$${p.dollars}.${p.cents}`;
  return (
    <span className={`rd-money ${className ?? ""}`} role="text" aria-label={label ? `${label} ${text}` : text} data-value={text}>
      {p.sign ? <span className="rd-sym">{p.sign}</span> : null}
      <span className="rd-sym">$</span>
      <RollingText text={p.dollars} ms={MOTION.dollarsMs} className="rd-dollars" />
      <span className="rd-sym">.</span>
      <RollingText text={p.cents} ms={MOTION.centsMs} className="rd-cents" />
    </span>
  );
}

/** Signed P&L that rolls at 260 ms, with an optional percentage (beside it, or underneath when stacked). */
export function RollingPnl({ value, pct, className, stacked = false }: { value: number; pct?: number | null; className?: string; stacked?: boolean }) {
  const p = splitMoney(value, true);
  const text = `${p.sign}$${p.dollars}.${p.cents}`;
  const pctText = pct === null || pct === undefined ? null : `${pct > 0 ? "+" : pct < 0 ? "−" : ""}${Math.abs(pct).toFixed(2)}%`;
  const tone = p.sign === "+" ? "pos" : p.sign === "−" ? "neg" : "flat";
  if (stacked) {
    return (
      <span className={`rd-pnl rd-stacked t-${tone} ${className ?? ""}`} role="text" aria-label={pctText ? `${text} (${pctText})` : text} data-value={text}>
        <RollingText text={text} ms={MOTION.pnlMs} />
        {pctText ? <RollingText text={pctText} ms={MOTION.pnlMs} className="rd-pct-under" /> : null}
      </span>
    );
  }
  return (
    <span className={`rd-pnl t-${tone} ${className ?? ""}`} role="text" aria-label={pctText ? `${text} (${pctText})` : text} data-value={text}>
      <RollingText text={text} ms={MOTION.pnlMs} />
      {pctText ? <span className="rd-pct"><span className="rd-paren">(</span><RollingText text={pctText} ms={MOTION.pnlMs} /><span className="rd-paren">)</span></span> : null}
    </span>
  );
}
