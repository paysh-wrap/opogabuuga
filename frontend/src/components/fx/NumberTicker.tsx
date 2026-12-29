// Adapted from Magic UI NumberTicker (github.com/magicuidesign/magicui), MIT.
// Changed for money: first paint is the real number (never counts up from 0) and it always lands exactly on the value.
import { useEffect, useRef } from "react";
import { animate } from "motion/react";
import { useFxTier } from "../../motion";

export function NumberTicker({ value, format, className }: { value: number; format: (n: number) => string; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const prev = useRef(value);
  const fmt = useRef(format);
  fmt.current = format;
  const still = useFxTier() === "static";
  useEffect(() => {
    const el = ref.current, from = prev.current;
    prev.current = value;
    if (!el || still || from === value) return;
    const run = animate(from, value, { type: "spring", damping: 30, stiffness: 120, onUpdate: (n) => { el.textContent = fmt.current(Math.round(n * 100) / 100); },
      onComplete: () => { el.textContent = fmt.current(value); } });
    return () => { run.stop(); el.textContent = fmt.current(value); };
  }, [value, still]);
  return <span ref={ref} className={className}>{format(value)}</span>;
}
