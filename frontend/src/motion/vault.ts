// D228: the hero "vault core" values, shared from TodayHero (real API data) to the lazy WebGL world.
// null = unknown → the core takes its neutral pose (never mock data).
import { create } from "zustand";

export type VaultMode = "ready" | "blocked" | "paused" | null;
export interface VaultValues {
  room: number | null;   // MLL room fraction 0..1 (worst armed account)
  dll: number | null;    // DLL left fraction 0..1
  evalp: number | null;  // eval progress fraction 0..1
  mode: VaultMode;
}
export const NEUTRAL_VAULT: VaultValues = { room: null, dll: null, evalp: null, mode: null };

const clamp01 = (v: number | null) => (v == null || !Number.isFinite(v) ? null : Math.max(0, Math.min(1, v)));

export const useVault = create<VaultValues & { setVault: (v: VaultValues) => void }>((set) => ({
  ...NEUTRAL_VAULT,
  setVault: (v) => set({ room: clamp01(v.room), dll: clamp01(v.dll), evalp: clamp01(v.evalp), mode: v.mode }),
}));

/** Shader uniform targets for a vault state. Neutral pose for unknown values. */
export function vaultTargets(v: VaultValues): { uRoom: number; uDll: number; uEval: number; uState: number } {
  return {
    uRoom: v.room ?? 0.75,
    uDll: v.dll ?? 1,
    uEval: v.evalp ?? 0,
    uState: v.mode === "ready" ? 1 : v.mode === "blocked" || v.mode === "paused" ? 2 : 0,   // 0 neutral · 1 ready · 2 stopped
  };
}
