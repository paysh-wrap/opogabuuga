// Adapted from Motion Primitives InView (github.com/ibelick/motion-primitives), MIT.
// Content is only dimmed before it arrives, never hidden, so a missed observer cannot swallow a panel.
import type { ReactNode } from "react";
import { motion } from "motion/react";
import { useFxTier } from "../../motion";

export function Rise({ children, className, delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  if (useFxTier() === "static") return <div className={className}>{children}</div>;
  return (
    <motion.div className={className} initial={{ opacity: 0.35, y: 34, rotateX: -9, transformPerspective: 1100 }} whileInView={{ opacity: 1, y: 0, rotateX: 0, transitionEnd: { transform: "none" } }}
      viewport={{ once: true, margin: "0px 0px -8% 0px" }} transition={{ type: "spring", stiffness: 110, damping: 20, delay }}>{children}</motion.div>
  );
}
