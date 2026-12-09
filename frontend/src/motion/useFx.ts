// React bindings for fx.ts (tier + Motion toggle), re-rendering live when they change.
import { useSyncExternalStore } from "react";
import { getTier, motionOn, subscribeFx, type FxTier } from "./fx";

export function useFxTier(): FxTier {
  return useSyncExternalStore(subscribeFx, getTier, () => "static" as FxTier);
}

export function useMotionOn(): boolean {
  return useSyncExternalStore(subscribeFx, motionOn, () => true);
}
