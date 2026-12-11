import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { skipLabel } from "../lib/insights";
import LoadError from "../components/LoadError";
import { usePageTitle } from "../components/usePageTitle";
import { etTime } from "../lib/time";
import HindsightNote from "../components/HindsightNote";
import WhyNoTrade from "../components/WhyNoTrade";
import { EvalPaceCard } from "../components/DashboardExtras";
import { ApiError } from "../lib/api";
import type { BentoAcct } from "../components/MissionBento";
import { Assemble, BadgePop, ChartStory, CountUp, GlassCard, Orbit3D, TitleLockup } from "../motion";
import { useVault } from "../motion/vault";
import { tiltInput } from "../motion/tilt";
import { marketLabel } from "../lib/market";

interface Sig { id: number; symbol: string; profile: string; direction: string; status: string; skip_reason: string | null; score: string | null; at: string }
interface Tr { id: number; account_id: number; symbol: string; direction: string; qty: number; entry: string; exit: string | null; pnl: string | null; net_r: string | null; exit_reason: string | null; opened_at: string }

interface Plan {
  session: string; calendar_loaded: boolean;
  news: { at: string; title: string; no_entry_from: string; no_entry_until: string; flatten_at: string }[];
  news_rules: { no_entry_before_min: number; flatten_before_min: number };
  windows: { symbol: string; label: string; windows: [string, string][] }[];
  accounts: { id: number; label: string; stage: string; armed: boolean; selected: boolean }[];
  attested_today: boolean;
  preflight: { ok: boolean; failures: string[]; at: string } | null;
  cooldowns: { symbol: string; profile: string; until_session: string | null }[];
  eval_pace: { id: number; label: string; profit: string; target: string; profitable_days: number; min_profitable_days: number;
    sessions_used: number; target_sessions: number; max_sessions: number }[];
}

function ReadyToTrade({ plan }: { plan: Plan }) {
  const qc = useQueryClient();
  const [confirm, setConfirm] = useState(false);
  const [msg, setMsg] = useState("");
  const run = useMutation({
    mutationFn: async () => {
      if (!plan.attested_today) await api("/api/attestation", { method: "POST", body: JSON.stringify({ confirm: true }) });
      return api<{ ok: boolean; failures: string[]; checks?: { check: string; ok: boolean; detail: string; optional?: boolean }[] }>("/api/automation/preflight", { method: "POST" });
    },
    onSuccess: (r) => setMsg(r.ok ? "Pre-flight passed. Arm accounts on the Automation page." : `Pre-flight failed: ${r.failures.map((f) => { const d = r.checks?.find((c) => c.check === f)?.detail; return d ? `${f} (${d})` : f; }).join(" · ")}`),
    onError: (e) => setMsg(e instanceof ApiError ? e.message : "Request failed"),
    onSettled: () => void qc.invalidateQueries({ queryKey: ["plan"] }),
  });
  return (
    <div className="space-y-2">
      {!plan.attested_today && (
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
          <span>I hold no open positions at other firms or platforms that could hedge or correlate with these accounts.</span>
        </label>
      )}
      <button className="rounded-md border border-gold px-4 py-2 font-semibold text-gold disabled:opacity-50"
        disabled={run.isPending || (!plan.attested_today && !confirm)} onClick={() => run.mutate()}>
        {run.isPending ? "Checking…" : "Ready to trade"}
      </button>
      {msg && <p role="status" className="text-sm text-goldLight">{msg}</p>}
    </div>
  );
}


const usd = (n: number) => `$${Math.abs(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const pct = (v: number, m: number) => `${Math.max(0, Math.min(100, Math.round((100 * v) / m)))}%`;
const sgn = (n: number) => `${n > 0 ? "▲ +" : n < 0 ? "▼ −" : ""}${usd(n)}`;

/** Phone-first hero: only data the app already fetches (/api/dashboard, /api/today/plan, /api/today). "—" when unknown. */
export function TodayHero({ plan, net }: { plan: Plan | undefined; net: number }) {
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: () => api<{ accounts: BentoAcct[] }>("/api/dashboard"), refetchInterval: 5000 });
  const accts = dash.data?.accounts;
  const live = accts?.filter((a) => !a.error && a.armed) ?? [];
  const pnl = live.length ? live.reduce((x, a) => x + Number(a.today_pnl ?? 0), 0) : null;
  const withMll = live.filter((a) => a.to_mll != null).sort((a, b) => Number(a.to_mll) - Number(b.to_mll))[0];
  const withDll = live.filter((a) => a.dll_left != null).sort((a, b) => Number(a.dll_left) - Number(b.dll_left))[0];
  const reasons: string[] = [];
  if (!plan) reasons.push("plan not loaded");
  else {
    if (!plan.attested_today) reasons.push("attestation needed");
    if (!plan.preflight) reasons.push("pre-flight not run");
    else if (!plan.preflight.ok) reasons.push(`pre-flight failed (${plan.preflight.failures.join(", ")})`);
    if (!plan.calendar_loaded) reasons.push("calendar not loaded");
  }
  if (!accts) reasons.push(dash.isError ? "accounts not loaded" : "loading accounts");  // never READY before the data is in
  if (accts?.some((a) => a.error)) reasons.push("account error");
  // A paused account (kill switch, MLL, no live P&L, restart…) or a plan error blocks entries: never show READY then.
  for (const a of accts ?? []) {
    if (a.paused) reasons.push(`${a.label} paused (${a.paused})`);
    if (a.plan_error) reasons.push(`${a.label}: plan error`);
  }
  if (accts && live.length === 0) reasons.push("no account armed");
  const safe = reasons.length === 0;
  const mllMax = withMll?.max_loss != null ? Number(withMll.max_loss) : 0;
  const dllMax = withDll?.dll_limit != null ? Number(withDll.dll_limit) : 0;
  const roomFrac = withMll && mllMax > 0 ? Number(withMll.to_mll) / mllMax : null;
  const dllFrac = withDll && dllMax > 0 ? Number(withDll.dll_left) / dllMax : null;
  const ev = plan?.eval_pace[0];
  const evalFrac = ev && Number(ev.target) > 0 ? Math.max(0, Number(ev.profit)) / Number(ev.target) : null;
  const mode = !accts ? null : accts.some((a) => a.paused) ? "paused" : safe ? "ready" : "blocked";
  // D228: the WebGL vault core behind the P&L reads these (real values only; unknown = neutral pose)
  const setVault = useVault((v) => v.setVault);
  useEffect(() => { setVault({ room: roomFrac, dll: dllFrac, evalp: evalFrac, mode }); }, [setVault, roomFrac, dllFrac, evalFrac, mode]);
  useEffect(() => () => setVault({ room: null, dll: null, evalp: null, mode: null }), [setVault]);
  const [cine] = useState(() => { try { if (sessionStorage.getItem("paytience.cine")) return false; sessionStorage.setItem("paytience.cine", "1"); return true; } catch { return false; } });
  const drag = useRef<{ x: number; y: number } | null>(null);
  return (
    <GlassCard tilt={false} className={`hf-hero border-gold p-4 ${cine ? "hf-cine" : ""}`} data-testid="today-hero"
      onPointerDown={(e) => { if (e.pointerType === "touch") drag.current = { x: e.clientX, y: e.clientY }; }}
      onPointerMove={(e) => { const d = drag.current; if (!d) return; tiltInput.active = true;
        tiltInput.x = Math.max(-1, Math.min(1, (e.clientX - d.x) / 160)); tiltInput.y = Math.max(-1, Math.min(1, (e.clientY - d.y) / 160)); }}
      onPointerUp={() => { drag.current = null; tiltInput.active = false; tiltInput.x = 0; tiltInput.y = 0; }}
      onPointerCancel={() => { drag.current = null; tiltInput.active = false; tiltInput.x = 0; tiltInput.y = 0; }}>
      <div className="flex items-start justify-between gap-2">
        <div className="hf-hero-pnl" data-vault-anchor>
          <p className="hf-hero-kicker text-sm text-blueLight">P&amp;L today</p>
          <span className="hf-hero-rule" aria-hidden />
          <p className="hf-hero-num font-bold text-gold" data-testid="hero-pnl"><CountUp value={pnl ?? net} format={sgn} /></p>
        </div>
        <BadgePop label={safe ? "READY" : "BLOCKED"} data-testid="hero-chip" title={safe ? "" : reasons.join(" · ")}
          className={`rounded-full border px-3 py-1 text-sm font-bold ${safe ? "border-gold text-gold" : "border-blue text-goldLight"}`} />
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
        <div>
          <dt className="text-blueLight">Cushion to MLL</dt>
          <dd className="font-semibold text-gold" data-testid="hero-cushion">{withMll ? <CountUp value={Number(withMll.to_mll)} format={usd} /> : "—"}</dd>
          {withMll && mllMax > 0 && <ChartStory type="progress" data={[Number(withMll.to_mll), mllMax]} title="MLL room" labels={[`${usd(Number(withMll.to_mll))} of ${usd(mllMax)} · ${pct(Number(withMll.to_mll), mllMax)}`]} />}
        </div>
        <div>
          <dt className="text-blueLight">DLL left</dt>
          <dd className="font-semibold text-gold" data-testid="hero-dll">{withDll ? <CountUp value={Number(withDll.dll_left)} format={usd} /> : "—"}</dd>
          {withDll && dllMax > 0 && <ChartStory type="progress" data={[Number(withDll.dll_left), dllMax]} title="DLL left" delay={250} labels={[`${usd(Number(withDll.dll_left))} of ${usd(dllMax)} · ${pct(Number(withDll.dll_left), dllMax)}`]} />}
        </div>
      </dl>
      <Orbit3D center={safe ? "READY" : "BLOCKED"} rings={[
        { label: "MLL room", frac: roomFrac, tone: "gold" },
        { label: "DLL left", frac: dllFrac, tone: "blue" },
        { label: "Eval target", frac: evalFrac, tone: "goldLight" },
      ]} />
      {!safe && (
        <div className="mt-2 text-sm text-blueLight" data-testid="hero-blocked">
          <p>Blocked:</p>
          <ul className="hf-bullets mt-1 space-y-1"><Assemble step={80}>{reasons.map((r) => <li key={r}>{r}</li>)}</Assemble></ul>
        </div>
      )}
      <div className="mt-3">{plan ? <ReadyToTrade plan={plan} /> : <p className="text-sm text-blueLight">—</p>}</div>
    </GlassCard>
  );
}

function PlanPanel({ plan }: { plan: Plan }) {
  const pf = plan.preflight;
  return (
    <>
      <section className="rounded-xl border border-border bg-card p-4" data-testid="ready">
        <h2 className="font-semibold text-gold">Readiness details</h2>
        <p className="text-sm">Attestation: <b className="text-gold">{plan.attested_today ? "done today" : "needed"}</b> · Last pre-flight:{" "}
          <b className="text-gold">{pf ? `${pf.ok ? "passed" : `failed (${pf.failures.join(", ")})`} at ${etTime(pf.at)}` : "not run yet"}</b></p>
        <p className="text-sm">Armed / selected: {plan.accounts.length === 0 ? "none" : plan.accounts.map((a) => `${a.label} (${a.stage}${a.armed ? ", armed" : ""})`).join(" · ")}</p>
        <p className="text-sm">Cooldowns: {plan.cooldowns.length === 0 ? "none active" : plan.cooldowns.map((c) => `${c.symbol} ${c.profile}${c.until_session ? ` until ${c.until_session}` : ""}`).join(" · ")}</p>
      </section>

      <section className="rounded-xl border border-border bg-card p-4" data-testid="blackouts">
        <h2 className="font-semibold text-gold">High-impact news and blackouts</h2>
        <p className="text-xs text-blueLight">No entries {plan.news_rules.no_entry_before_min} min before; flat {plan.news_rules.flatten_before_min} min before.</p>
        {!plan.calendar_loaded && <p className="text-sm text-goldLight">⚠ Calendar not loaded — no trading until it is.</p>}
        {plan.calendar_loaded && plan.news.length === 0 && <p className="text-sm">None today.</p>}
        {plan.news.map((n) => (
          <p key={n.at + n.title} className="text-sm">{etTime(n.at)} · {n.title} — no entry {etTime(n.no_entry_from)} to {etTime(n.no_entry_until)} · flat by {etTime(n.flatten_at)}</p>
        ))}
      </section>

      <section className="rounded-xl border border-border bg-card p-4" data-testid="windows">
        <h2 className="font-semibold text-gold">Entry windows (ET)</h2>
        {plan.windows.map((w) => (
          <p key={w.symbol + w.label} className="text-sm"><b>{w.symbol}</b> · {w.label}: {w.windows.map(([a, b]) => `${a}–${b}`).join(", ")}</p>
        ))}
      </section>

      {plan.eval_pace.length > 0 && (
        <section className="rounded-xl border border-border bg-card p-4" data-testid="pace">
          <h2 className="font-semibold text-gold">Evaluation pace</h2>
          {plan.eval_pace.map((p) => <div key={p.id}><b className="text-sm">{p.label}</b><EvalPaceCard id={p.id} /></div>)}
        </section>
      )}
    </>
  );
}

export default function Today() {
  usePageTitle("Today");
  const q = useQuery({ queryKey: ["today"], queryFn: () => api<{ signals: Sig[]; trades: Tr[] }>("/api/today"), refetchInterval: 10000 });
  const qc = useQueryClient();
  const bias = useQuery({ queryKey: ["bias"], queryFn: () => api<{ decisions: { proxy: string; raw: string; mapped: string; reasoning: string; blend?: string | null }[] }>("/api/bias"), refetchInterval: 60000 });
  const runBias = useMutation({ mutationFn: () => api<{ ran: Record<string, string> }>("/api/bias/run", { method: "POST" }), onSettled: () => void qc.invalidateQueries({ queryKey: ["bias"] }) });
  const plan = useQuery({ queryKey: ["plan"], queryFn: () => api<Plan>("/api/today/plan"), refetchInterval: 15000 });
  const d = q.data;
  if (q.error && !d) return <LoadError what="today" error={q.error} onRetry={() => void q.refetch()} />;
  if (!d) return <p role="status">Loading…</p>;
  const net = d.trades.reduce((s, t) => s + Number(t.pnl ?? 0), 0);
  return (
    <div className="space-y-5">
      <TitleLockup wordmark="Today" className="today-lockup" />
      <TodayHero plan={plan.data} net={net} />
      <p className="text-sm">{d.signals.length} signals · {d.signals.filter((s) => s.status === "PASS").length} passed · {d.trades.length} trades · net{" "}
        <b className="text-gold">{net > 0 ? "▲ +" : net < 0 ? "▼ −" : ""}${Math.abs(net).toFixed(2)}</b></p>

      {plan.error && !plan.data && <LoadError what="today's plan" error={plan.error} onRetry={() => void plan.refetch()} />}
      {plan.data && <PlanPanel plan={plan.data} />}
      <WhyNoTrade />

      <section className="rounded-xl border border-border bg-card p-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold text-gold">Bias today (TradingAgents + Vibe-Trading + OpenBB)</h2>
          <button className="rounded-md border border-blue px-3 py-1 text-sm font-semibold text-blue disabled:opacity-50" disabled={runBias.isPending}
            onClick={() => runBias.mutate()}>{runBias.isPending ? "Running… (can take up to 20 min)" : "Run now"}</button>
        </div>
        {runBias.isError && <p role="alert" className="mt-1 text-sm text-goldLight" data-testid="bias-run-error">⚠ Run failed: {runBias.error instanceof ApiError ? runBias.error.message : "request failed"}</p>}
        {runBias.isSuccess && (
          <p role="status" className="mt-1 text-sm text-blueLight" data-testid="bias-run-result">
            {Object.keys(runBias.data?.ran ?? {}).length === 0
              ? "Run finished: nothing to run (each market already has a valid call today)."
              : `Run finished: ${Object.entries(runBias.data.ran).map(([k, v]) => `${marketLabel(k)} ${v}`).join(" · ")}.`}
          </p>
        )}
        {bias.data?.decisions.length === 0 && <p className="text-sm">Not run yet (runs 05:30, 08:30 and 09:00 ET). Advice only: it never blocks a trade (D176).</p>}
        {(() => {
          // newest first from the API: the latest run per market stays visible, the rest sits in a closed drop-down
          const all = bias.data?.decisions ?? [];
          const seen = new Set<string>();
          const latest = all.filter((b) => (seen.has(b.proxy) ? false : (seen.add(b.proxy), true)));
          const row = (b: (typeof all)[number], i: number, testid: boolean) => (
            <details key={i} className="text-sm" data-testid={testid ? `bias-${b.proxy}` : undefined}><summary>{marketLabel(b.proxy)}: <b className="text-gold">{b.mapped}</b> ({b.raw})</summary>
              {b.blend && <p className="mt-1 text-blueLight">Blend: {b.blend}</p>}
              <p className="whitespace-pre-wrap opacity-80">{b.reasoning.slice(0, 1500)}</p></details>
          );
          // a failed call says WHY right on the card (first line of the stored reason), not only inside the expanded line
          const why = (b: (typeof all)[number]) => (["ERROR", "NOT_CONFIGURED"].includes(b.raw) ? (b.reasoning.split("\n").find((l) => l.trim()) ?? "").slice(0, 200) : "");
          return (
            <>
              {latest.map((b, i) => (
                <div key={i}>{row(b, i, true)}{why(b) && <p className="ml-4 text-xs text-goldLight" data-testid={`bias-why-${b.proxy}`}>Why: {why(b)}</p>}</div>
              ))}
              {all.length > latest.length && (
                <details className="mt-2 text-sm" data-testid="bias-full-log"><summary className="cursor-pointer text-blue">Show full log ({all.length} runs today)</summary>
                  <div className="mt-1 max-h-72 overflow-y-auto pr-1">{all.map((b, i) => row(b, i, false))}</div></details>
              )}
            </>
          );
        })()}
      </section>

      {d.trades.length === 0 && <p className="text-sm text-blueLight" data-testid="trades-empty">Trades: none yet.</p>}
      {d.trades.length > 0 && <section className="rounded-xl border border-border bg-card p-4">
        <h2 className="font-semibold text-gold">Trades</h2>
        <table className="mt-2 w-full text-sm"><tbody>
          {d.trades.map((t) => (
            <tr key={t.id} className="border-t border-border">
              <td className="py-1">{etTime(t.opened_at)}</td><td>#{t.account_id}</td><td>{t.symbol} {t.direction} ×{t.qty}</td>
              <td>{t.entry} → {t.exit ?? "open"}</td><td>{t.exit_reason ?? ""}</td>
              <td className="text-gold">{t.pnl ? `${Number(t.pnl) >= 0 ? "▲ +" : "▼ −"}$${Math.abs(Number(t.pnl)).toFixed(2)}` : ""} {t.net_r ? `(${t.net_r}R)` : ""}</td>
              <td><a href={`/replay?trade=${t.id}`}>Replay</a></td>
            </tr>
          ))}
        </tbody></table>
      </section>}

      {d.signals.length === 0 && <p className="text-sm text-blueLight" data-testid="signals-empty">Signals: none yet.</p>}
      {d.signals.length > 0 && <section className="rounded-xl border border-border bg-card p-4">
        <h2 className="font-semibold text-gold">Signals</h2>
        <table className="mt-2 w-full text-sm"><tbody>
          {d.signals.map((s) => (
            <tr key={s.id} className="border-t border-border">
              <td className="py-1">{etTime(s.at)}</td><td>{s.symbol} {s.profile}</td><td>{s.direction}</td>
              <td className={s.status === "PASS" ? "text-gold" : ""}>{s.status}</td><td title={s.skip_reason ?? undefined}>{s.skip_reason ? skipLabel(s.skip_reason) : ""}</td><td>{s.score ? `score ${Number(s.score).toFixed(0)}` : ""}</td>
            </tr>
          ))}
        </tbody></table>
      </section>}

      <details className="text-sm" data-testid="projection-details"><summary className="cursor-pointer text-blueLight">Projection notice</summary><div className="mt-2"><HindsightNote /></div></details>
    </div>
  );
}
