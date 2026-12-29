// D228 gyro parallax for phones (coarse pointers only). iOS needs DeviceOrientationEvent.requestPermission() from a tap:
// the "Enable 3D motion" chip in the More sheet. The choice is remembered (localStorage, try/catch).
// Clamped to ±6 deg, low-pass filtered; writes --tx/--ty/--sx/--sy/--sa on <html> once per animation frame and feeds the
// WebGL camera (tiltInput). Never runs with reduced motion / Motion: off / static tier, and never moves numbers (sheen + world only).
import { useEffect, useSyncExternalStore } from "react";
import { getTier, subscribeFx } from "./fx";
import { tiltInput } from "./tilt";

const KEY = "paytience.gyro";
export const GYRO_MAX = 6;

export function clampTilt(v: number, max = GYRO_MAX): number {
  if (!Number.isFinite(v)) return 0;
  return Math.max(-max, Math.min(max, v));
}
/** One low-pass step: moves `prev` a fraction `k` toward `next`. */
export function lowPass(prev: number, next: number, k = 0.12): number {
  return prev + (next - prev) * k;
}
/** Maps device beta/gamma (deg) relative to a resting pose to clamped tilt degrees (x = rotateX, y = rotateY). */
export function orientationToTilt(beta: number, gamma: number, beta0: number, gamma0: number): { x: number; y: number } {
  return { x: clampTilt(-(beta - beta0) * 0.3), y: clampTilt((gamma - gamma0) * 0.3) };
}

type DOE = typeof DeviceOrientationEvent & { requestPermission?: () => Promise<"granted" | "denied"> };

export function gyroCapable(): boolean {
  return typeof window !== "undefined" && "DeviceOrientationEvent" in window && !!window.matchMedia?.("(pointer: coarse)").matches;
}
export function gyroNeedsPermission(): boolean {
  return gyroCapable() && typeof (window.DeviceOrientationEvent as DOE).requestPermission === "function";
}
function stored(): boolean {
  try { return window.localStorage.getItem(KEY) === "on"; } catch { return false; }
}
function store(on: boolean): void {
  try { window.localStorage.setItem(KEY, on ? "on" : "off"); } catch { /* blocked storage: session only */ }
}

const subs = new Set<() => void>();
let enabled = false;
let stopFn: (() => void) | null = null;
const notify = () => subs.forEach((f) => f());

function start(): void {
  if (stopFn || !gyroCapable() || getTier() === "static") return;
  const root = document.documentElement;
  let b0: number | null = null, g0 = 0, tx = 0, ty = 0, gx = 0, gy = 0, raf = 0;
  const onOrient = (e: DeviceOrientationEvent) => {
    if (e.beta == null || e.gamma == null) return;
    if (b0 == null) { b0 = e.beta; g0 = e.gamma; }
    const t = orientationToTilt(e.beta, e.gamma, b0, g0);
    gx = t.x; gy = t.y;
    if (!raf) raf = requestAnimationFrame(frame);
  };
  const frame = () => {
    raf = 0;
    tx = lowPass(tx, gx); ty = lowPass(ty, gy);
    root.style.setProperty("--tx", `${tx.toFixed(2)}deg`);
    root.style.setProperty("--ty", `${ty.toFixed(2)}deg`);
    root.style.setProperty("--sx", `${(50 + (ty / GYRO_MAX) * 50).toFixed(1)}%`);
    root.style.setProperty("--sy", `${(50 - (tx / GYRO_MAX) * 50).toFixed(1)}%`);
    root.style.setProperty("--sa", `${((ty / GYRO_MAX) * 60).toFixed(1)}deg`);
    tiltInput.x = ty / GYRO_MAX; tiltInput.y = -tx / GYRO_MAX; tiltInput.active = true;
    if (Math.abs(tx - gx) > 0.02 || Math.abs(ty - gy) > 0.02) raf = requestAnimationFrame(frame);
  };
  window.addEventListener("deviceorientation", onOrient);
  stopFn = () => {
    window.removeEventListener("deviceorientation", onOrient);
    cancelAnimationFrame(raf);
    for (const p of ["--tx", "--ty", "--sx", "--sy", "--sa"]) root.style.removeProperty(p);
    tiltInput.active = false; tiltInput.x = 0; tiltInput.y = 0;
  };
}
function stop(): void { stopFn?.(); stopFn = null; }

/** From a tap: asks iOS for permission when needed, then starts. Returns whether gyro is now on. */
export async function enableGyro(): Promise<boolean> {
  if (!gyroCapable()) return false;
  const D = window.DeviceOrientationEvent as DOE;
  if (typeof D.requestPermission === "function") {
    try { if ((await D.requestPermission()) !== "granted") return false; } catch { return false; }
  }
  enabled = true; store(true); start(); notify();
  return true;
}
export function disableGyro(): void { enabled = false; store(false); stop(); notify(); }
export function gyroEnabled(): boolean { return enabled; }

/** Installs gyro for the app shell: resumes a remembered choice (iOS re-asks silently on the first tap), follows the fx tier. */
export function useGyro(): void {
  useEffect(() => {
    if (!gyroCapable()) return;
    if (stored()) {
      enabled = true;
      if (!gyroNeedsPermission()) start();
      else {
        const once = () => { void enableGyro(); };
        window.addEventListener("pointerup", once, { once: true });
      }
      notify();
    }
    const unsub = subscribeFx(() => { if (getTier() === "static") stop(); else if (enabled) start(); });
    return () => { unsub(); stop(); };
  }, []);
}

export function useGyroEnabled(): boolean {
  return useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f); }; }, gyroEnabled, () => false);
}
