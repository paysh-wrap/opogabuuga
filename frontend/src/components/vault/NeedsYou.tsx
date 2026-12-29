import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, type ConnectionsResponse, type WebhookStatus } from "../../lib/api";
import { buildChecklist, type PlanSlice } from "../../lib/mandatory";
import { attention, type AttentionInput, type VaultAcct } from "../../lib/vaultTowers";
import { MagicCard } from "../fx/MagicCard";

type Plan = PlanSlice & NonNullable<AttentionInput["plan"]>;

/** Everything waiting on the owner, from queries the app already runs. It never says "all clear" while a source is missing. */
export default function NeedsYou({ accounts }: { accounts: VaultAcct[] }) {
  const auto = useQuery({ queryKey: ["automation"], queryFn: () => api<{ approvals?: unknown[] }>("/api/automation"), refetchInterval: 10_000 });
  const conns = useQuery({ queryKey: ["connections"], queryFn: () => api<ConnectionsResponse>("/api/connections"), refetchInterval: 30_000 });
  const hook = useQuery({ queryKey: ["webhook-status"], queryFn: () => api<WebhookStatus>("/api/webhook/status"), refetchInterval: 15_000 });
  const plan = useQuery({ queryKey: ["plan"], queryFn: () => api<Plan>("/api/today/plan"), refetchInterval: 15_000 });
  const src = [["approvals", auto], ["connections", conns], ["alert status", hook], ["today's plan", plan]] as const;
  const failed = src.filter(([, q]) => q.error).map(([n]) => n);
  const loading = src.some(([, q]) => q.isLoading);
  const checks = conns.data ? buildChecklist({ conns: conns.data, webhook: hook.data, plan: plan.data }).items : [];
  const items = attention({ accounts, approvals: auto.data?.approvals?.length, plan: plan.data, checks });
  return (
    <MagicCard data-testid="needs-you">
      <h2 className="font-semibold text-gold">Needs you{items.length > 0 && ` (${items.length})`}</h2>
      {failed.length > 0 && <p role="alert" className="text-sm text-goldLight">⚠ Could not check {failed.join(", ")}.</p>}
      {items.length === 0 && loading && <p role="status" className="text-sm">Checking…</p>}
      {items.length === 0 && !loading && failed.length === 0 && <p className="text-sm">Nothing right now.</p>}
      <ul className="mt-1 divide-y divide-border">
        {items.map((i) => (
          <li key={i.key} data-testid={`need-${i.key}`} className="flex items-center justify-between gap-3 py-2 text-sm">
            <span className="min-w-0 break-words">{i.text}</span><Link to={i.to} className="shrink-0 font-semibold">{i.action}</Link>
          </li>
        ))}
      </ul>
    </MagicCard>
  );
}
