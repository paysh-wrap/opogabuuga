// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
// liquid-glass-widgets / ios26-liquid-glass: backdrop blur, inner highlight, hairline border, in the navy/blue/gold palette.
// D228: 3D tilt + sheen on fine pointers (useTilt).
import { useRef, type HTMLAttributes } from "react";
import { useTilt } from "./useTilt";

export default function GlassCard({ as: Tag = "section", className = "", ...rest }: { as?: "section" | "div" | "article" } & HTMLAttributes<HTMLElement>) {
  const ref = useRef<HTMLElement>(null);
  useTilt(ref);
  // rounded-xl + bg-card also make the global glass rule (hyperframes.css) apply; hf-glass is the explicit hook.
  return <Tag {...(rest as object)} ref={ref as never} className={`hf-glass rounded-xl border border-border bg-card ${className}`.trim()} />;
}
