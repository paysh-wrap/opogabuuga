// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
// Motion helpers shared by the HyperFrames-style units. No GSAP: CSS keyframes + the Web Animations API.

/** True when the user asked for reduced motion (or there is no matchMedia, e.g. jsdom). Every unit then renders instantly. */
export function reducedMotion(): boolean {
  if (typeof window === "undefined" || !window.matchMedia) return true;
  if (document.documentElement.dataset.motion === "off") return true;   // D228 Motion: off toggle (WCAG 2.2.2)
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** One restrained scale pulse (count-up unit: 1 -> 1.07 -> 1, 0.165 s each half). Only transform. No-op when reduced / unsupported. */
export function pulse(el: Element | null): void {
  if (!el || reducedMotion() || typeof (el as HTMLElement).animate !== "function") return;
  (el as HTMLElement).animate(
    [{ transform: "scale(1)" }, { transform: "scale(1.07)", offset: 0.5, easing: "cubic-bezier(.215,.61,.355,1)" }, { transform: "scale(1)" }],
    { duration: 330, easing: "cubic-bezier(.165,.84,.44,1)" },
  );
}
