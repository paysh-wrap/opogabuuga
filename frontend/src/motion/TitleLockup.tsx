// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import type { ReactNode } from "react";
import { BRAND } from "../lib/brand";

/**
 * titlecard-lockup as a page header: mono kicker fades up (0.45 s), the wordmark settles (scale .96 -> 1, 0.85 s from 0.25 s),
 * a gold hairline draws left to right (0.55 s from 0.9 s), the label fades up (0.5 s from 1.3 s). Plays once, on mount.
 * The wordmark is the page's <h1>; the product name stays in the kicker.
 */
export default function TitleLockup({ wordmark, kicker = BRAND, label, className = "" }: { wordmark: ReactNode; kicker?: string; label?: ReactNode; className?: string }) {
  return (
    <header className={`hf-lockup ${className}`.trim()}>
      <p className="hf-lockup-kicker">{kicker}</p>
      <h1 className="hf-lockup-word">{wordmark}</h1>
      <i className="hf-lockup-rule" aria-hidden />
      {label != null && <p className="hf-lockup-label">{label}</p>}
    </header>
  );
}
