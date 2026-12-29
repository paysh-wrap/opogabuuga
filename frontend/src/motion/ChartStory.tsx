// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import { theme } from "../lib/theme";

export interface ChartStoryProps {
  type: "bars" | "line" | "donut" | "progress";
  /** bars/line: one number per label. donut: segments. progress: [value, max]. */
  data: number[];
  labels?: string[];
  /** index of the bar / point / segment drawn in gold (default: the last). */
  emphasize?: number;
  /** accessible name */
  title?: string;
  format?: (n: number) => string;
  /** progress only: ms before the bar starts filling, so several bars build in reading order */
  delay?: number;
}

/** D228 depth skin: a faint receding floor grid behind the marks (decorative, aria-hidden). Labels stay flat. */
function FloorGrid({ W, H }: { W: number; H: number }) {
  const rows = [0.18, 0.34, 0.52, 0.72, 1].map((t) => H * t);
  const cols = Array.from({ length: 9 }, (_, i) => i / 8);
  return (
    <g className="hf-floor" aria-hidden>
      {rows.map((y, i) => <line key={`r${i}`} x1={0} x2={W} y1={y} y2={y} />)}
      {cols.map((c, i) => <line key={`c${i}`} x1={W * (0.5 + (c - 0.5) * 0.55)} y1={0} x2={W * c} y2={H} />)}
    </g>
  );
}

const f0 = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 });

/**
 * chart-story: builds in reading order: bars grow staggered from the baseline (0.06 s apart), the line draws left to right,
 * the donut sweeps, the progress bar fills. Runs when the chart mounts; later data changes only transition (CSS), never replay.
 * Colours are theme blue/gold (never red/green). Values are always printed, so nothing depends on colour.
 */
export default function ChartStory({ type, data, labels = [], emphasize, title, format = f0, delay = 0 }: ChartStoryProps) {
  const W = 240, H = 90;
  const caption = (
    <figcaption className="hf-chart-cap">
      {data.map((d, i) => <span key={i} data-testid="chart-value">{labels[i] ? `${labels[i]} ` : ""}{format(d)}</span>)}
    </figcaption>
  );
  if (type === "progress") {
    const [value = 0, max = 0] = data;
    const pct = max > 0 ? Math.max(0, Math.min(100, (100 * value) / max)) : 0;
    return (
      <div className="hf-chart hf-progress" role="progressbar" aria-label={title} aria-valuemin={0} aria-valuemax={max} aria-valuenow={value} data-testid="chart-progress">
        <div className="hf-progress-track"><i style={{ transform: `scaleX(${pct / 100})`, animationDelay: `${200 + delay}ms` }} /></div>
        {labels[0] && <span className="hf-progress-cap" style={{ animationDelay: `${600 + delay}ms` }}>{labels[0]}</span>}
      </div>
    );
  }
  const max = Math.max(1e-9, ...data.map((d) => Math.abs(d)));
  const hi = emphasize ?? data.length - 1;
  if (type === "bars") {
    const bw = W / Math.max(1, data.length);
    const base = H / 2; // zero line in the middle: losses hang below it
    return (
      <figure className="hf-chart">
        <svg viewBox={`0 0 ${W} ${H + 18}`} role="img" aria-label={title ?? "bars"} data-testid="chart-bars" style={{ maxWidth: 560 }}>
          <FloorGrid W={W} H={H} />
          <line x1="0" x2={W} y1={base} y2={base} stroke={theme.border} strokeWidth="1" />
          {data.map((d, i) => {
            const h = Math.max(1, (Math.abs(d) / max) * (H / 2 - 4));
            const x = i * bw + bw * 0.18, w = bw * 0.64, y = d >= 0 ? base - h : base, z = Math.min(3, w * 0.3);
            return (
              <g key={i}>
                {/* extruded under-face (side + top), drawn once with the bar */}
                <path className="hf-bar-face" aria-hidden style={{ animationDelay: `${i * 60 + 250}ms` }}
                  d={`M${x + w} ${y} l${z} ${-z} v${h} l${-z} ${z} Z M${x} ${y} l${z} ${-z} h${w} l${-z} ${z} Z`}
                  fill={i === hi ? "#8a6f1c" : "#1d3f7a"} />
                <rect className="hf-bar" style={{ animationDelay: `${i * 60}ms` }} x={x} width={w}
                  y={y} height={h} rx="2" fill={i === hi ? theme.gold : theme.blue} data-value={d} />
              </g>
            );
          })}
          {labels.map((l, i) => <text key={i} x={i * bw + bw / 2} y={H + 13} textAnchor="middle" fontSize="7" fill={theme.blueLight}>{l}</text>)}
        </svg>
        {caption}
      </figure>
    );
  }
  if (type === "line") {
    const lo = Math.min(...data), span = Math.max(1e-9, Math.max(...data) - lo);
    const pts = data.map((d, i) => [data.length === 1 ? W / 2 : (i * W) / (data.length - 1), H - 6 - ((d - lo) / span) * (H - 12)] as const);
    const [hx, hy] = pts[hi] ?? [0, 0];
    return (
      <figure className="hf-chart">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={title ?? "line"} data-testid="chart-line">
          <FloorGrid W={W} H={H} />
          <path className="hf-line-face" aria-hidden transform="translate(2.5 3)" pathLength={1}
            d={pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ")}
            fill="none" stroke="#1d3f7a" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
          <path className="hf-line" pathLength={1} d={pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ")}
            fill="none" stroke={theme.blue} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          {pts.length > 0 && <circle className="hf-dot" cx={hx} cy={hy} r="4" fill={theme.gold} />}
        </svg>
        {caption}
      </figure>
    );
  }
  const total = data.reduce((s, d) => s + Math.max(0, d), 0) || 1;
  let acc = 0;
  return (
    <figure className="hf-chart">
      <svg viewBox="0 0 100 100" role="img" aria-label={title ?? "donut"} data-testid="chart-donut" style={{ maxWidth: 120 }}>
        <circle cx="50" cy="50" r="38" fill="none" stroke={theme.border} strokeWidth="12" />
        {data.map((d, i) => {
          const len = (100 * Math.max(0, d)) / total, start = acc;
          acc += len;
          return <circle key={i} className="hf-arc" style={{ animationDelay: `${i * 120}ms` }} cx="50" cy="50" r="38" fill="none" strokeWidth="12" pathLength={100}
            stroke={i === hi ? theme.gold : theme.blue} strokeOpacity={i === hi ? 1 : 0.55 + 0.4 / (i + 1)}
            strokeDasharray={`${Math.max(0, len - 0.6)} 100`} strokeDashoffset={-start} transform="rotate(-90 50 50)" data-value={d} />;
        })}
      </svg>
      {caption}
    </figure>
  );
}
