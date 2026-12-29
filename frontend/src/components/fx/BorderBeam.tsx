// Adapted from Magic UI BorderBeam (github.com/magicuidesign/magicui), MIT. Two passes, then it rests (WCAG 2.2.2).
import { motion } from "motion/react";
import { theme } from "../../lib/theme";
import { useFxTier } from "../../motion";

export function BorderBeam({ size = 70 }: { size?: number }) {
  if (useFxTier() === "static") return null;
  return (
    <span aria-hidden className="vault-beam">
      <motion.span style={{ width: size, offsetPath: `rect(0 auto auto 0 round ${size}px)`, background: `linear-gradient(to left, ${theme.goldLight}, ${theme.blue}, transparent)` }}
        initial={{ offsetDistance: "0%", opacity: 1 }} animate={{ offsetDistance: "100%", opacity: [1, 1, 0] }}
        transition={{ offsetDistance: { duration: 2, repeat: 1, ease: "linear" }, opacity: { duration: 4, times: [0, 0.9, 1] } }} />
    </span>
  );
}
