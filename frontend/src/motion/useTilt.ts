// 3D card tilt (D228): the card leans up to 5 deg toward a fine pointer and a light sheen follows it. Mouse/pen only, never touch,
// never with reduced motion. Writes CSS variables only (transform in hyperframes.css), so React renders nothing new.
import { useEffect, type RefObject } from "react";
import { reducedMotion } from "./prefs";

export function useTilt(ref: RefObject<HTMLElement>, max = 5): void {
  useEffect(() => {
    const el = ref.current;
    if (!el || reducedMotion() || !window.matchMedia?.("(pointer: fine)").matches) return;
    el.classList.add("hf-tilt");
    const move = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      el.style.setProperty("--tx", `${(-y * max).toFixed(2)}deg`);
      el.style.setProperty("--ty", `${(x * max).toFixed(2)}deg`);
      el.style.setProperty("--sx", `${((x + 0.5) * 100).toFixed(1)}%`);
      el.style.setProperty("--sy", `${((y + 0.5) * 100).toFixed(1)}%`);
    };
    const leave = () => { el.style.setProperty("--tx", "0deg"); el.style.setProperty("--ty", "0deg"); };
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerleave", leave);
    return () => { el.removeEventListener("pointermove", move); el.removeEventListener("pointerleave", leave); el.classList.remove("hf-tilt"); };
  }, [ref, max]);
}
