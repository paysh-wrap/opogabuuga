// 3D orbit gauge (D228): up to three tilted rings (CSS 3D) whose arcs show real fractions, e.g. MLL room, DLL left, eval progress.
// Value arcs are fixed and start at 12 o'clock; only the decorative dashed tracks spin (stopped by reduced motion / Motion: off,
// via html[data-fx="static"] in CSS, live). Pure SVG + CSS; no WebGL. A missing value is simply not drawn (no mock data).
// a11y: the stage is one role="img" with the full reading (incl. the READY/BLOCKED centre); the legend stays a real list.

export interface OrbitRing { label: string; frac: number | null; tone: "gold" | "blue" | "goldLight" }

const pct = (f: number) => Math.round(100 * Math.max(0, Math.min(1, f)));

export default function Orbit3D({ rings, center }: { rings: OrbitRing[]; center?: string }) {
  const shown = rings.filter((r) => r.frac != null && Number.isFinite(r.frac));
  if (!shown.length) return null;
  const reading = shown.map((r) => `${r.label} ${pct(r.frac as number)}%`).join(", ");
  return (
    <div className="hf-orbit" data-testid="orbit3d">
      <div className="hf-orbit-stage" role="img" data-testid="orbit3d-stage" aria-label={center ? `${center}. ${reading}` : reading}>
        {shown.map((r, i) => {
          const f = Math.max(0, Math.min(1, r.frac as number)), R = 46 - i * 11, C = 2 * Math.PI * R;
          return (
            <svg key={r.label} viewBox="0 0 100 100" className={`hf-orbit-ring hf-orbit-ring-${i}`} aria-hidden focusable="false">
              <circle cx="50" cy="50" r={R} className="hf-orbit-track" />
              <g className="hf-orbit-dash"><circle cx="50" cy="50" r={R} className="hf-orbit-dashes" /></g>
              <circle cx="50" cy="50" r={R} className={`hf-orbit-arc tone-${r.tone}`} transform="rotate(-90 50 50)"
                strokeDasharray={`${(f * C).toFixed(2)} ${C.toFixed(2)}`} />
            </svg>
          );
        })}
        {center && <span className="hf-orbit-center text-gold" aria-hidden>{center}</span>}
      </div>
      <ul className="hf-orbit-legend text-xs">
        {shown.map((r) => <li key={r.label}><i className={`tone-${r.tone}`} aria-hidden /> <span className="text-blueLight">{r.label}</span> <b className="text-gold">{pct(r.frac as number)}%</b></li>)}
      </ul>
    </div>
  );
}
