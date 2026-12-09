// D228 max 3D: one place that decides how much motion/3D this device gets.
//   full   = desktop WebGL world + bloom + tilt
//   phone  = small screen: lighter WebGL world (≤ 900 particles, fake bloom, 30 fps), no blur
//   static = reduced motion, Motion: off (WCAG 2.2.2), no WebGL, or Data Saver: CSS poster only, nothing moves
// The tier is mirrored to <html data-fx="…"> (CSS keys off it) and re-computed live when any input changes.

export type FxTier = "full" | "phone" | "static";
export interface FxEnv { reduced: boolean; motionOff: boolean; webgl: boolean; saveData: boolean; phone: boolean }

export function computeTier(e: FxEnv): FxTier {
  if (e.reduced || e.motionOff || !e.webgl || e.saveData) return "static";
  return e.phone ? "phone" : "full";
}

const MOTION_KEY = "paytience.motion";
const PHONE_MQ = "(max-width: 767px)";
const REDUCE_MQ = "(prefers-reduced-motion: reduce)";

function mq(q: string): MediaQueryList | null {
  try { return typeof window !== "undefined" && window.matchMedia ? window.matchMedia(q) : null; } catch { return null; }
}

/** Stored "Motion: off" choice (try/catch: storage can be blocked). */
export function storedMotionOff(): boolean {
  try { return window.localStorage.getItem(MOTION_KEY) === "off"; } catch { return false; }
}

let glCache: boolean | null = null;
/** WebGL probe; the probe context is released at once so it never counts against the browser's context limit. */
export function hasWebGL(): boolean {
  if (glCache != null) return glCache;
  try {
    const c = document.createElement("canvas");
    const gl = (c.getContext("webgl2") || c.getContext("webgl")) as WebGLRenderingContext | null;
    glCache = !!gl;
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
  } catch {
    glCache = false;
  }
  return glCache;
}

function saveData(): boolean {
  const c = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
  return !!c?.saveData;
}

export function readEnv(): FxEnv {
  const reduceQ = mq(REDUCE_MQ);
  return {
    reduced: !reduceQ || reduceQ.matches,   // no matchMedia (old engines, jsdom) = treat as reduced: static, safe
    motionOff: typeof document !== "undefined" && document.documentElement.dataset.motion === "off",
    webgl: typeof document !== "undefined" && hasWebGL(),
    saveData: typeof navigator !== "undefined" && saveData(),
    phone: !!mq(PHONE_MQ)?.matches,
  };
}

const subs = new Set<() => void>();
let tier: FxTier = "static";
let installed = false;

function apply(): void {
  if (typeof document === "undefined") return;
  const next = computeTier(readEnv());
  document.documentElement.dataset.fx = next;
  if (next !== tier) { tier = next; subs.forEach((f) => f()); }
}

/** Installs the live listeners once (reduced-motion / phone media queries, Data Saver, Motion toggle in another tab). */
export function installFx(): void {
  if (typeof window === "undefined") return;
  if (!installed) {
    installed = true;
    document.documentElement.dataset.motion = storedMotionOff() ? "off" : "on";
    for (const q of [REDUCE_MQ, PHONE_MQ]) mq(q)?.addEventListener?.("change", apply);
    (navigator as Navigator & { connection?: EventTarget }).connection?.addEventListener?.("change", apply);
    window.addEventListener("storage", (e) => { if (e.key === MOTION_KEY) setMotion(e.newValue !== "off", false); });
  }
  apply();
}

export function getTier(): FxTier { return tier; }
export function subscribeFx(f: () => void): () => void {
  installFx();
  subs.add(f);
  return () => { subs.delete(f); };
}

export function motionOn(): boolean {
  return typeof document === "undefined" || document.documentElement.dataset.motion !== "off";
}

/** Motion toggle (Settings + More sheet): data-motion="off" stops the world, orbit spin, ticker and page transitions. */
export function setMotion(on: boolean, persist = true): void {
  document.documentElement.dataset.motion = on ? "on" : "off";
  if (persist) { try { window.localStorage.setItem(MOTION_KEY, on ? "on" : "off"); } catch { /* storage blocked: session only */ } }
  apply();
  subs.forEach((f) => f());   // motion-only listeners (toggle buttons) re-render even if the tier was already static
}

/** Test hook. */
export function _resetFx(): void { installed = false; glCache = null; tier = "static"; subs.clear(); }
