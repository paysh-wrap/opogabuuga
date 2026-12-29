// D228 / WCAG 2.2.2: "Motion: on/off". Off sets <html data-motion="off"> (remembered, try/catch storage): the WebGL world,
// orbit spin, ticker marquee and page transitions stop at once. Plain button: never tilted.
import { setMotion } from "./fx";
import { useMotionOn } from "./useFx";

export default function MotionToggle({ className = "" }: { className?: string }) {
  const on = useMotionOn();
  return (
    <button type="button" aria-pressed={on} data-testid="motion-toggle" onClick={() => setMotion(!on)}
      className={`hf-motion-toggle rounded-full border border-gold/60 px-3 py-1 text-sm font-semibold text-gold ${className}`.trim()}>
      Motion: {on ? "on" : "off"}
    </button>
  );
}
