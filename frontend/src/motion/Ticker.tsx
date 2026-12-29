// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Notice } from "../components/HeaderAlerts";

/** news-ticker: the latest notifications scroll in the header (same query as the alerts bell). Nothing when there are none. Reduced motion: static. */
export default function Ticker() {
  const q = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api<{ notifications: Notice[]; unread: number; unread_alerts?: number }>("/api/notifications?limit=30"),
    refetchInterval: 60_000,
  });
  const items = (q.data?.notifications ?? []).slice(0, 5);
  if (items.length === 0) return null;
  const line = (n: Notice) => <span key={n.id} className="hf-ticker-item"><b>{n.kind}</b> {n.title}</span>;
  return (
    <div className="hf-ticker hide-phone" data-testid="ticker" aria-label="Latest notifications">
      <span className="hf-ticker-brand">LATEST</span>
      <div className="hf-ticker-viewport">
        <div className="hf-ticker-track">{items.map(line)}<span aria-hidden>{items.map(line)}</span></div>
      </div>
    </div>
  );
}
