import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { signedUsd, type DayPnl } from "../lib/insights";
import { ChartStory, GlassCard } from "../motion";

/** Last sessions' net P&L per day (household), from the existing /api/pnl/daily (same query as the P&L calendar). Nothing when there are no closed trades. */
export default function RecentDays() {
  const q = useQuery({ queryKey: ["pnl-daily"], queryFn: () => api<{ household?: { days?: DayPnl[] } }>("/api/pnl/daily"), refetchInterval: 30000 });
  const days = (q.data?.household?.days ?? []).slice(-7);
  if (days.length === 0) return null;
  return (
    <GlassCard className="p-4" data-testid="recent-days">
      <h2 className="font-semibold text-gold">Net P&amp;L, last {days.length} sessions</h2>
      <ChartStory type="bars" title="Net P&L per day" data={days.map((d) => Number(d.pnl))} labels={days.map((d) => d.date.slice(5))} format={signedUsd} />
    </GlassCard>
  );
}
