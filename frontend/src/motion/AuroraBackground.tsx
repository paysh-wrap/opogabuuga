// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import { useEffect, useRef } from "react";

/** aurora-drift: three slow navy/blue/gold blobs drifting on sine-like paths behind the shell. transform only; paused while the tab is hidden. */
export default function AuroraBackground() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const sync = () => ref.current?.setAttribute("data-paused", document.hidden ? "true" : "false");
    sync();
    document.addEventListener("visibilitychange", sync);
    return () => document.removeEventListener("visibilitychange", sync);
  }, []);
  return (
    <div ref={ref} className="hf-aurora" aria-hidden data-testid="aurora">
      <i className="hf-blob hf-blob-a" /><i className="hf-blob hf-blob-b" /><i className="hf-blob hf-blob-c" />
    </div>
  );
}
