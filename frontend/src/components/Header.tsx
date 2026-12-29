import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api, type ConnectionsResponse, type Health } from "../lib/api";
import { useLive } from "../app/live";
import { Brand3D, Ticker } from "../motion";
import HeaderStatus from "./HeaderStatus";
import NowRunning from "./NowRunning";
import { AlertsBell, JobsIndicator } from "./HeaderAlerts";
import { BRAND, BRAND_BY, BRAND_SUB } from "../lib/brand";

function useEtClock(): string {
  const fmt = () =>
    new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit",
      second: "2-digit", hour12: false }).format(new Date());
  const [t, setT] = useState(fmt);
  useEffect(() => {
    const id = setInterval(() => setT(fmt()), 1000);
    return () => clearInterval(id);
  }, []);
  return t;
}

/** D228 phones: once the tall wrapped header scrolls away, a slim fixed bar slides in OVER the page (fixed, so nothing in
 * the page moves) with brand, PAPER/LIVE mode, the clock and KILL SWITCH. The kill button scrolls back up and opens the
 * header's own typed-KILL confirmation, so there is still exactly one kill switch implementation. Hidden on desktop. */
export function useHeaderCompact(ref: React.RefObject<HTMLElement | null>): boolean {
  const [compact, setCompact] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver((entries) => { const last = entries.at(-1); if (last) setCompact(!last.isIntersecting); }, { threshold: 0 });
    io.observe(el);
    return () => io.disconnect();
  }, [ref]);
  useEffect(() => {
    const root = document.documentElement;
    if (compact) root.dataset.hdrCompact = "on"; else delete root.dataset.hdrCompact;
    return () => { delete root.dataset.hdrCompact; };
  }, [compact]);
  return compact;
}

function CompactBar({ show, mode, clock }: { show: boolean; mode: string; clock: string }) {
  function openKill() {
    window.scrollTo({ top: 0, behavior: "auto" });
    const btn = document.querySelector<HTMLButtonElement>("header .kill-switch");
    btn?.click();
    btn?.focus();
  }
  if (!show) return null; // not in the DOM (or the tab order) until the full header has scrolled away
  return (
    <div className="hdr-compact" data-testid="header-compact" data-show="on">
      <span className="text-sm font-bold text-gold">{BRAND}</span>
      <span className="rounded border border-border px-1.5 py-0.5 text-[10px] font-semibold text-goldLight">{mode}</span>
      <span className="ml-auto font-mono text-xs text-goldLight">{clock} ET</span>
      <button type="button" onClick={openKill} data-testid="compact-kill"
        className="rounded border-2 border-gold px-2 py-1 text-[11px] font-bold text-gold">KILL SWITCH</button>
    </div>
  );
}

export default function Header() {
  const ref = useRef<HTMLElement>(null);
  const compact = useHeaderCompact(ref);
  const clock = useEtClock();
  const { up } = useLive();
  const qc = useQueryClient();
  const nav = useNavigate();
  const health = useQuery({ queryKey: ["health"], queryFn: () => api<Health>("/api/health"), refetchInterval: 15_000 });
  const conns = useQuery({ queryKey: ["connections"], queryFn: () => api<ConnectionsResponse>("/api/connections") });
  const s = conns.data?.summary;
  const low = useQuery({ queryKey: ["lowrisk"], queryFn: () => api<{ enabled: boolean }>("/api/risk/low-risk") });
  // user 2026-11-14: the header pill (was the static "Intraday" style label) is now "Live trade" and always says whether
  // live trading is really ON (every live gate green) or OFF — never just "Live trade" next to PAPER, which would mislead
  const live = useQuery({ queryKey: ["live"], queryFn: () => api<{ live: boolean }>("/api/live"), refetchInterval: 30000 });
  const liveOn = live.data?.live;
  // UI review 2026-11-24 (user approved): on phones the secondary chips sit behind a "Status" fold; KILL SWITCH, PAPER/LIVE,
  // the "Now running" strip and the clock stay visible. Desktop is unchanged (CSS in polish.css).
  const [more, setMore] = useState(false);

  async function logout() {
    await api("/api/auth/logout", { method: "POST" });
    qc.clear();
    nav("/login");
  }

  return (
    <>
    <CompactBar show={compact} mode={health.data?.mode ?? "…"} clock={clock} />
    <header ref={ref} className="border-b border-border bg-card" data-more={more ? "open" : undefined}>
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
        <span data-testid="brand" className="flex items-center gap-2 text-xl font-bold tracking-wide text-gold">
          <Brand3D />
          <span className="hdr-brand">
            <span className="hdr-brand-name">{BRAND}</span>
            <small className="hdr-brand-sub">({BRAND_SUB}) · {BRAND_BY}</small>
          </span>
        </span>
        <span data-testid="mode" className="rounded border border-border px-2 py-0.5 text-xs font-semibold text-goldLight">
          {health.data?.mode ?? "…"}
        </span>
        <NowRunning compact />
        {liveOn !== undefined && (
          <a href="/risk#live-trading" data-testid="live-trade-pill" title="Live trading: checklist and switch on the Risk page"
            className="rounded-full border border-gold/50 bg-gold/10 px-2.5 py-0.5 text-xs font-semibold text-gold hover:text-goldLight">
            Live trade · {liveOn ? "ON" : "OFF"}{low.data?.enabled ? " · Lower risk" : ""}
          </a>
        )}
        {s && (
          <a href="/connections" data-testid="conn-summary" className="text-xs text-blueLight"
            title={s.missing?.length ? `Not connected: ${s.missing.join(", ")}` : "Everything in use is connected"}>
            Connections <b className="text-gold">{s.connected}/{s.total}</b>
            {s.required_ready ? " · ready" : " · required missing"}
            {!!s.missing?.length && <span data-testid="conn-missing"> · not connected: {s.missing.join(", ")}</span>}
          </a>
        )}
        <Ticker />
        <HeaderStatus />
        <span className="ml-auto font-mono text-sm text-goldLight" aria-label="Eastern time">{clock} ET</span>
        <button type="button" className="hdr-more-btn rounded border border-blue px-2 py-1 text-xs" aria-expanded={more}
          aria-controls="hdr-secondary" onClick={() => setMore((m) => !m)} data-testid="header-more">Status {more ? "▴" : "▾"}</button>
        <JobsIndicator />
        <AlertsBell />
        <span id="hdr-secondary" className="text-xs text-blueLight" title="Live updates">
          <span aria-hidden className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: up ? "#22C55E" : "#EF4444" }} />
          {up ? "live" : "reconnecting"}
        </span>
        <button onClick={logout} className="rounded border border-blue px-2 py-1 text-xs text-blue hover:text-blueLight">
          Log out
        </button>
      </div>
    </header>
    </>
  );
}
