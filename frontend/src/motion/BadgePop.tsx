// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import type { HTMLAttributes, ReactNode } from "react";

/** badge-pop: the chip rises + fades in (0.34 s power2.out) and pops its scale (0.42 s, back.out). Re-pops when `label` changes. */
export default function BadgePop({ label, className = "", children, ...rest }: { label: string; className?: string; children?: ReactNode } & HTMLAttributes<HTMLSpanElement>) {
  return <span key={label} {...rest} className={`hf-badge ${className}`.trim()}>{children ?? label}</span>;
}
