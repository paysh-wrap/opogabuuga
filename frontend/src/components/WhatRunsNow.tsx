import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import LoadError from "./LoadError";
import type { StrategiesResp } from "./StrategyButtons";

// "What runs now" (user 2026-12-08: the old "Trading mode · Intraday ✓" card was fixed text). Live summary only, read
// from the same API queries as the Strategy / Trade / Dashboard pages; it changes nothing.
interface Acct { id: number; label: string; stage: string; paper: boolean; armed: boolean; paused: string | null; plan?: string | null }

export default function WhatRunsNow() {
  const strat = useQuery({ queryKey: ["strategies"], queryFn: () => api<StrategiesResp>("/api/strategies"), refetchInterval: 30000 });
  const auto = useQuery({ queryKey: ["automation"], queryFn: () => api<{ mode: string }>("/api/automation"), refetchInterval: 10000 });
  const live = useQuery({ queryKey: ["live"], queryFn: () => api<{ live: boolean }>("/api/live"), refetchInterval: 30000 });
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: () => api<{ accounts: Acct[] }>("/api/dashboard"), refetchInterval: 5000 });

  const strategies = (strat.data?.strategies ?? []).filter((s) => s.enabled && !s.disabled);
  const options = (strat.data?.toggles ?? []).filter((t) => t.value);
  const size = strat.data?.size_profiles?.active;

  return (
    <section className="rounded-xl border border-gold bg-card p-4" data-testid="what-runs-now">
      <h2 className="font-semibold text-gold">What runs now</h2>
      <p className="text-xs">Live from your settings. Change strategies on the Strategy page, automation on the Trade page.</p>
      {strat.error && <LoadError what="strategies" error={strat.error} onRetry={() => void strat.refetch()} />}
      {auto.error && <LoadError what="automation" error={auto.error} onRetry={() => void auto.refetch()} />}
      {dash.error && <LoadError what="accounts" error={dash.error} onRetry={() => void dash.refetch()} />}

      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-gold">Automation</dt>
        <dd data-testid="wrn-automation">{auto.data?.mode ?? "—"}</dd>
        <dt className="text-gold">Real-money orders</dt>
        <dd data-testid="wrn-live">{live.data == null ? "—" : live.data.live ? "LIVE allowed (all live gates pass)" : "PAPER only (live gates not all passing)"}</dd>
        <dt className="text-gold">Strategies ON</dt>
        <dd data-testid="wrn-strategies">
          {strat.data == null ? "—" : strategies.length === 0 ? "None — nothing will trade" : strategies.map((s) => (s.addon ? s.addon_title || s.name : s.name)).join(" · ")}
        </dd>
        {size && (<><dt className="text-gold">Size table</dt><dd data-testid="wrn-size">{size === "high" ? "High risk" : "Regular"}</dd></>)}
        <dt className="text-gold">Options ON</dt>
        <dd data-testid="wrn-options">
          {strat.data == null ? "—" : options.length === 0 ? "None" : (
            <ul className="space-y-0.5">{options.map((t) => <li key={t.key}><b className="text-gold">{t.title}</b>: {t.on_label}</li>)}</ul>
          )}
        </dd>
      </dl>

      <h3 className="mt-3 text-sm font-semibold text-gold">Accounts</h3>
      {dash.data && dash.data.accounts.length === 0 && <p className="text-sm">No accounts yet.</p>}
      <ul className="mt-1 space-y-1 text-sm" data-testid="wrn-accounts">
        {dash.data?.accounts.map((a) => (
          <li key={a.id}>
            <b className="text-gold">{a.label || a.id}</b> · {a.stage} · {a.paper ? "Paper (sim)" : "Real"} · {a.armed ? "Armed" : "Disarmed"}
            {a.paused && <span className="text-goldLight"> · Paused: {a.paused}</span>}
          </li>
        ))}
      </ul>
    </section>
  );
}
