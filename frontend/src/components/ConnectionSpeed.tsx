import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";

interface Stat { count: number; p50: number; p95: number; max: number; last: number }
interface LatencyResponse { warn_ms: number; metrics: Record<string, Stat> }

// D235: label + order of the rolling latency windows (milliseconds, synthetic-free: real samples only).
export const SPEED_ROWS: [string, string][] = [
  ["webhook_ack_ms", "Webhook receive → reply"],
  ["webhook_db_ms", "Webhook database write"],
  ["webhook_process_ms", "Webhook processing (total)"],
  ["webhook_lock_wait_ms", "· waiting for the same chart"],
  ["webhook_strategy_ms", "· strategy check"],
  ["webhook_after_ms", "· exits, stops, feed check"],
  ["bar_lag_ms", "Bar close → received"],
  ["signal_to_order_ms", "Signal → orders submitted"],
  ["place_bracket_ms", "Broker order call"],
  ["broker_http_ms", "Broker HTTP round trip"],
];

export default function ConnectionSpeed() {
  const q = useQuery({ queryKey: ["latency"], queryFn: () => api<LatencyResponse>("/api/monitor/latency"), refetchInterval: 10_000 });
  const rows = SPEED_ROWS.filter(([k]) => q.data?.metrics?.[k]);
  return (
    <section data-testid="connection-speed" className="rounded-xl border border-border bg-card p-3">
      <h2 className="text-lg font-semibold text-gold">Connection speed</h2>
      <p className="text-xs text-blueLight">Last 300 samples per measure, in milliseconds. Resets when the app restarts.</p>
      {q.error ? (
        <p role="alert" className="mt-2 text-sm text-goldLight">Could not load speed: {String(q.error.message)}</p>
      ) : rows.length === 0 ? (
        <p className="mt-2 text-sm text-blueLight">no samples yet</p>
      ) : (
        <table className="mt-2 w-full text-sm">
          <thead><tr className="text-left text-blueLight"><th>Measure</th><th>n</th><th>p50</th><th>p95</th><th>max</th><th>last</th><th /></tr></thead>
          <tbody>
            {rows.map(([k, label]) => {
              const s = q.data!.metrics[k]!;
              const slow = s.p95 > q.data!.warn_ms;
              return (
                <tr key={k} data-testid={`speed-${k}`}>
                  <td>{label}</td><td>{s.count}</td><td>{s.p50}</td><td>{s.p95}</td><td>{s.max}</td><td>{s.last}</td>
                  <td>{slow && <span data-testid="slow-badge" className="rounded-full border border-gold px-2 text-xs font-semibold text-gold">slow</span>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}
