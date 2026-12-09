// 3D card tilt (D228): the card leans up to 5 deg toward a fine pointer and a light sheen follows it. Mouse/pen only, never touch,
// only on the "full" fx tier (so reduced motion / Motion: off switch it off live). Writes CSS variables only (transform in CSS).
// Never use on inputs, the order ticket, safety confirmations or cards whose numbers refresh every few seconds.
import { useEffect, type RefObject } from "react";
import { useFxTier } from "./useFx";

export function useTilt(ref: RefObject<HTMLElement>, max = 5, enabled = true): void {
  const tier = useFxTier();
  useEffect(() => {
    const el = ref.current;
    if (!el || !enabled || tier !== "full" || !window.matchMedia?.("(pointer: fine)").matches) return;
    el.classList.add("hf-tilt");
    let raf = 0, px = 0, py = 0;
    const paint = () => {
      raf = 0;
      el.style.setProperty("--tx", `${(-py * max).toFixed(2)}deg`);
      el.style.setProperty("--ty", `${(px * max).toFixed(2)}deg`);
      el.style.setProperty("--sx", `${((px + 0.5) * 100).toFixed(1)}%`);
      el.style.setProperty("--sy", `${((py + 0.5) * 100).toFixed(1)}%`);
      el.style.setProperty("--sa", `${(px * 120).toFixed(1)}deg`);
    };
    const move = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      px = (e.clientX - r.left) / r.width - 0.5; py = (e.clientY - r.top) / r.height - 0.5;
      if (!raf) raf = requestAnimationFrame(paint);
    };
    const leave = () => { cancelAnimationFrame(raf); raf = 0; el.style.setProperty("--tx", "0deg"); el.style.setProperty("--ty", "0deg"); };
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerleave", leave);
    return () => {
      cancelAnimationFrame(raf);
      el.removeEventListener("pointermove", move); el.removeEventListener("pointerleave", leave);
      el.classList.remove("hf-tilt");
      for (const p of ["--tx", "--ty", "--sx", "--sy", "--sa"]) el.style.removeProperty(p);
    };
  }, [ref, max, enabled, tier]);
}
