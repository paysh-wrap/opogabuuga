// D228 max 3D: the Paytience world behind every page. Decorative only (aria-hidden, pointer-events none).
// full/phone tiers load the WebGL engine as a lazy chunk; static tier (reduced motion, Motion: off, no WebGL, Data Saver)
// shows a CSS radial-gradient poster and never loads three. Pauses while the tab is hidden or a dialog is open.
import { useEffect, useRef } from "react";
import { useFxTier } from "./useFx";
import { useVault } from "./vault";
import type { WorldCtl } from "./worldEngine";

const DOLLY_KEY = "paytience.dolly";

function takeDolly(): boolean {
  try {
    if (window.sessionStorage.getItem(DOLLY_KEY)) return false;
    window.sessionStorage.setItem(DOLLY_KEY, "1");
    return true;
  } catch {
    return false;
  }
}

export default function World3D() {
  const ref = useRef<HTMLDivElement>(null);
  const tier = useFxTier();
  useEffect(() => {
    const host = ref.current;
    const root = document.documentElement;
    if (!host || tier === "static") { delete root.dataset.world; return; }
    let ctl: WorldCtl | null = null, cancelled = false;
    const unsubs: (() => void)[] = [];
    void import("./worldEngine").then((m) => {
      if (cancelled) return;
      ctl = m.startWorld(host, { tier, dolly: !!document.querySelector("[data-vault-anchor]") && takeDolly() });
      root.dataset.world = "on";
      const push = () => { const v = useVault.getState(); ctl?.setVault({ room: v.room, dll: v.dll, evalp: v.evalp, mode: v.mode }); };
      push();
      unsubs.push(useVault.subscribe(push));
      const pause = () => ctl?.setPaused(root.dataset.modal === "on");
      const mo = new MutationObserver(pause);
      mo.observe(root, { attributes: true, attributeFilter: ["data-modal"] });
      unsubs.push(() => mo.disconnect());
      pause();
    }).catch(() => { /* decorative: the poster stays if the chunk fails */ });
    return () => { cancelled = true; unsubs.forEach((u) => u()); ctl?.dispose(); delete root.dataset.world; };
  }, [tier]);
  return (
    <div ref={ref} className="hf-scene3d hf-world" aria-hidden data-testid="scene3d" data-tier={tier}>
      {tier === "static" && <div className="hf-world-poster" />}
    </div>
  );
}
