// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import { useEffect, useRef } from "react";
import { useCountUp } from "../lib/useCountUp";
import { pulse } from "./prefs";

export interface CountUpProps {
  value: number;
  format?: (n: number) => string;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  /** "tspan" for use inside an SVG <text>. */
  as?: "span" | "tspan";
}

/**
 * Tweens from the previous value to the new one (power3.out, ~0.9 s) and lands EXACTLY on `value`; one scale pulse on change.
 * Mounting never animates (a 5 s refetch re-renders with the same number: nothing happens); prefers-reduced-motion = instant.
 * Intermediate frames are rounded to `decimals` (default 2) so the digits never jitter below the cent.
 */
export default function CountUp({ value, format, decimals = 2, prefix = "", suffix = "", as = "span" }: CountUpProps) {
  const v = useCountUp(value, 900);
  const shown = v === value ? value : Math.round(v * 10 ** decimals) / 10 ** decimals;
  const text = format
    ? format(shown)
    : `${prefix}${shown.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${suffix}`;
  const ref = useRef<HTMLSpanElement>(null);
  const prev = useRef(value);
  useEffect(() => {
    if (prev.current !== value && Number.isFinite(prev.current)) pulse(as === "span" ? ref.current : null);
    prev.current = value;
  }, [value, as]);
  const props = { "data-value": String(value), className: "hf-count" };
  return as === "tspan" ? <tspan {...props}>{text}</tspan> : <span ref={ref} {...props}>{text}</span>;
}
