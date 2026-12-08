// Appearance → Motion: "system" follows the device's reduced-motion setting; "reduce" turns rolling digits, the opening
// flash and chart transitions off in this browser regardless. Applied as data-motion on <html>.

import { useEffect, useState } from "react";
import { readMotion as readLegacyMotion } from "../prefs";
import { readPref, writePref, type KV } from "./prefs";

export type MotionChoice = "system" | "reduce";
/** The in-app choice. Without one, a "Reduced" choice saved by the earlier command-center Settings carries over. */
export function readMotion(kv?: KV | null): MotionChoice {
  const v = readPref("motion", kv);
  if (v !== null) return v === "reduce" ? "reduce" : "system";
  return kv === undefined && readLegacyMotion() === "reduced" ? "reduce" : "system";
}

export function applyMotion(m: MotionChoice): void {
  if (typeof document === "undefined") return;
  if (m === "reduce") document.documentElement.setAttribute("data-motion", "reduce");
  else document.documentElement.removeAttribute("data-motion");
}

export function setMotion(m: MotionChoice, kv?: KV | null): void {
  writePref("motion", m, kv);
  applyMotion(m);
  if (typeof window !== "undefined") window.dispatchEvent(new Event("alpha:motion"));
}

/** True when motion should be skipped (device setting or the in-app choice). */
export function motionReduced(): boolean {
  if (typeof window === "undefined") return false;
  return readMotion() === "reduce" || !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

export function useMotionPreference(): [MotionChoice, (m: MotionChoice) => void] {
  const [m, setM] = useState<MotionChoice>(() => readMotion());
  useEffect(() => {
    applyMotion(m);
    const f = () => setM(readMotion());
    window.addEventListener("alpha:motion", f);
    return () => window.removeEventListener("alpha:motion", f);
  }, [m]);
  return [m, (x: MotionChoice) => { setMotion(x); setM(x); }];
}
