// Adapted from Magic UI MagicCard (github.com/magicuidesign/magicui), MIT. Pointer glow only, in the app's own colours.
import type { ReactNode } from "react";
import { motion, useMotionTemplate, useMotionValue } from "motion/react";
import { useFxTier } from "../../motion";
import { cn } from "./cn";

export function MagicCard({ children, className, size = 260, ...rest }: { children: ReactNode; className?: string; size?: number; "data-testid"?: string }) {
  const x = useMotionValue(-size), y = useMotionValue(-size);
  const on = useFxTier() === "full";
  const glow = useMotionTemplate`radial-gradient(${size}px circle at ${x}px ${y}px, rgba(212, 175, 55, .16), rgba(59, 130, 246, .08) 55%, transparent)`;
  return (
    <section {...rest} className={cn("relative rounded-xl border border-border bg-card p-4", className)}
      onPointerMove={on ? (e) => { const r = e.currentTarget.getBoundingClientRect(); x.set(e.clientX - r.left); y.set(e.clientY - r.top); } : undefined}
      onPointerLeave={() => { x.set(-size); y.set(-size); }}>
      {children}
      {on && <motion.div aria-hidden className="pointer-events-none absolute inset-0 rounded-[inherit]" style={{ background: glow }} />}
    </section>
  );
}
