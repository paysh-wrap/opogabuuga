// Adapted from Motion Primitives Tilt + Spotlight (github.com/ibelick/motion-primitives), MIT. Mouse on the full tier only.
import type { PointerEvent, ReactNode } from "react";
import { motion, useMotionTemplate, useMotionValue, useSpring, useTransform } from "motion/react";
import { useFxTier } from "../../motion";

export function TiltCard({ children, max = 9 }: { children: ReactNode; max?: number }) {
  const on = useFxTier() === "full";
  const x = useMotionValue(0), y = useMotionValue(0), lit = useSpring(0, { stiffness: 200, damping: 26 });
  const spring = { stiffness: 220, damping: 20 };
  const rotateY = useSpring(useTransform(x, [-0.5, 0.5], [-max, max]), spring);
  const rotateX = useSpring(useTransform(y, [-0.5, 0.5], [max, -max]), spring);
  const gx = useTransform(x, (v) => (v + 0.5) * 100), gy = useTransform(y, (v) => (v + 0.5) * 100);
  const glare = useMotionTemplate`radial-gradient(circle at ${gx}% ${gy}%, rgba(242, 210, 122, .26), rgba(59, 130, 246, .10) 38%, transparent 66%)`;
  if (!on) return <>{children}</>;
  function move(e: PointerEvent) {
    if (e.pointerType !== "mouse") return;
    const r = e.currentTarget.getBoundingClientRect();
    x.set((e.clientX - r.left) / r.width - 0.5); y.set((e.clientY - r.top) / r.height - 0.5); lit.set(1);
  }
  return (
    <motion.div className="vault-tilt" onPointerMove={move} onPointerLeave={() => { x.set(0); y.set(0); lit.set(0); }} style={{ rotateX, rotateY, transformPerspective: 800 }}>
      {children}
      <motion.span aria-hidden className="vault-glare" style={{ background: glare, opacity: lit }} />
    </motion.div>
  );
}
