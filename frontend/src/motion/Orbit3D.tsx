// 3D orbit gauge (D228): up to three tilted rings (CSS 3D) whose arcs show real fractions, e.g. MLL room, DLL left, eval progress.
// Pure SVG + CSS transforms; no WebGL. Values come from the caller (API data); a missing value is simply not drawn.
import { reducedMotion } from "./prefs";

export interface OrbitRing { label: string; frac: number | null; tone: "gold" | "blue" | "goldLight" }

export default function Orbit3D({ rings, center }: { rings: OrbitRing[]; center?: string }) {
  const still = reducedMotion();
  const shown = rings.filter((r) => r.frac != null);
  if (!shown.length) return null;
  return (
    <div className={`hf-orbit ${still ? "hf-orbit-still" : ""}`} data-testid="orbit3d" role="img"
      aria-label={shown.map((r) => `${r.label} ${Math.round(100 * Math.max(0, Math.min(1, r.frac as number)))}%`).join(", ")}>
      <div className="hf-orbit-stage">
        {shown.map((r, i) => {
          const f = Math.max(0, Math.min(1, r.frac as number)), R = 46 - i * 11, C = 2 * Math.PI * R;
          return (
            <svg key={r.label} viewBox="0 0 100 100" className={`hf-orbit-ring hf-orbit-ring-${i}`}>
              <circle cx="50" cy="50" r={R} className="hf-orbit-track" />
              <circle cx="50" cy="50" r={R} className={`hf-orbit-arc tone-${r.tone}`} strokeDasharray={`${(f * C).toFixed(2)} ${C.toFixed(2)}`} />
            </svg>
          );
        })}
        {center && <span className="hf-orbit-center text-gold">{center}</span>}
      </div>
      <ul className="hf-orbit-legend text-xs">
        {shown.map((r) => <li key={r.label}><i className={`tone-${r.tone}`} /> <span className="text-blueLight">{r.label}</span> <b className="text-gold">{Math.round(100 * Math.max(0, Math.min(1, r.frac as number)))}%</b></li>)}
      </ul>
    </div>
  );
}
