// The Vault (2026-12-25): turns the numbers the API already returns into 3D towers and a "Needs you" list.
// Pure: no React, no I/O. null = unknown and is always shown as unknown, never as a made-up height.
import type { CheckItem } from "./mandatory";

export interface VaultAcct {
  id: number; label: string; stage: string; armed: boolean; paused?: string | null; error?: string; plan_error?: string | null;
  today_pnl?: string; to_mll?: string | null; max_loss?: string; kill_at?: string; dll_left?: string | null; dll_limit?: string | null;
  idle_days?: number; idle_alert_days?: number; idle_delete_days?: number;
}
export interface Pace { id: number; profit: string; target: string }
export type TowerState = "armed" | "off" | "stopped";
export interface Tower {
  id: number; label: string; stage: string; armed: boolean; state: TowerState; status: string;
  room: number | null; dll: number | null; evalp: number | null; pnl: number | null;
}

function frac(a: string | null | undefined, b: string | null | undefined): number | null {
  if (a == null || b == null) return null;
  const x = Number(a), y = Number(b);
  return Number.isFinite(x) && Number.isFinite(y) && y > 0 ? Math.max(0, Math.min(1, x / y)) : null;
}

export function towersOf(accounts: readonly VaultAcct[], pace: readonly Pace[] = []): Tower[] {
  return accounts.map((a) => {
    const stopped = !!(a.error || a.paused || a.plan_error);
    const p = pace.find((x) => x.id === a.id);
    return {
      id: a.id, label: a.label, stage: a.stage, armed: a.armed,
      state: stopped ? "stopped" : a.armed ? "armed" : "off",
      status: a.error ? "No data" : a.paused ? "Paused" : a.plan_error ? "Plan error" : a.armed ? "Armed" : "Disarmed",
      room: a.error ? null : frac(a.to_mll, a.max_loss),
      dll: a.error ? null : frac(a.dll_left, a.dll_limit),
      evalp: a.error || a.stage !== "EVAL" || !p ? null : frac(p.profit, p.target),
      pnl: a.error || a.today_pnl == null ? null : Number(a.today_pnl),
    };
  });
}

/** The account to open first: a stopped one, else the one with the least room to its drawdown limit. */
export function defaultTower(towers: readonly Tower[]): number | null {
  const stopped = towers.find((t) => t.state === "stopped");
  if (stopped) return stopped.id;
  const known = towers.filter((t) => t.room != null).sort((a, b) => a.room! - b.room!);
  return (known[0] ?? towers[0])?.id ?? null;
}

export interface RibbonTrade { id: number; pnl: string | null; exit: string | null; symbol?: string; direction?: string }
/** Closed trades oldest first, scaled to the biggest one (-1..1). */
export function ribbonOf(trades: readonly RibbonTrade[]): { id: number; pnl: number; h: number }[] {
  const closed = trades.filter((t) => t.exit != null && t.pnl != null && Number.isFinite(Number(t.pnl)))
    .map((t) => ({ id: t.id, pnl: Number(t.pnl) })).sort((a, b) => a.id - b.id).slice(-24);
  const max = Math.max(0, ...closed.map((t) => Math.abs(t.pnl)));
  return closed.map((t) => ({ ...t, h: max > 0 ? t.pnl / max : 0 }));
}

export interface Attention { key: string; text: string; to: string; action: string }
export interface AttentionInput {
  accounts: readonly VaultAcct[];
  approvals?: number;
  plan?: { attested_today?: boolean; calendar_loaded?: boolean; preflight?: { ok: boolean; failures: string[] } | null };
  checks?: readonly CheckItem[];
}
export function attention(x: AttentionInput): Attention[] {
  const out: Attention[] = [];
  for (const a of x.accounts) {
    const add = (k: string, text: string, to: string, action: string) => out.push({ key: `${k}-${a.id}`, text: `${a.label}: ${text}`, to, action });
    if (a.error) add("error", a.error, "/connections", "Check connection");
    if (a.paused) add("paused", `paused (${a.paused})`, "/accounts", "Open Accounts");
    if (a.plan_error) add("plan", `plan error (${a.plan_error})`, "/accounts", "Fix plan");
    if (!a.error && a.to_mll != null && a.kill_at != null && Number(a.to_mll) <= Number(a.kill_at) * 2) add("kill", "close to its drawdown limit", "/risk", "Open Risk");
    if (a.idle_days != null && a.idle_alert_days != null && a.idle_days >= a.idle_alert_days)
      add("idle", `no trade for ${a.idle_days} days; Lucid deletes inactive accounts at ${a.idle_delete_days ?? "its limit of"} days`, "/accounts", "Open Accounts");
  }
  if (x.approvals) out.push({ key: "approvals", text: `${x.approvals} trade${x.approvals === 1 ? "" : "s"} waiting for your approval`, to: "/trade", action: "Review" });
  if (x.plan?.attested_today === false) out.push({ key: "attest", text: "Today's attestation is not done", to: "/today", action: "Open Today" });
  if (x.plan?.calendar_loaded === false) out.push({ key: "calendar", text: "News calendar not loaded: no trading until it is", to: "/connections", action: "Check connection" });
  if (x.plan?.preflight === null) out.push({ key: "preflight", text: "Pre-flight has not run", to: "/automation", action: "Open Automation" });
  else if (x.plan?.preflight?.ok === false) out.push({ key: "preflight", text: `Pre-flight failed (${x.plan.preflight.failures.join(", ")})`, to: "/automation", action: "Open Automation" });
  const missing = (x.checks ?? []).filter((c) => c.state === "fail" && !c.optional);
  if (missing.length) out.push({ key: "checks", text: `Required but missing: ${missing.map((c) => c.label).join(", ")}`, to: "/connections", action: "Set up" });
  return out;
}

export interface NewsPlan { calendar_loaded?: boolean; news?: { at: string; title: string }[] }
/** The next event still ahead. Missing data is named as missing, never shown as "no news". */
export function nextNews(plan: NewsPlan | undefined, failed: boolean, now: number, time: (iso: string) => string): string {
  if (failed) return "could not check";
  if (!plan) return "checking…";
  if (!plan.calendar_loaded || !plan.news) return "calendar not loaded";
  const n = plan.news.filter((x) => Date.parse(x.at) > now).sort((a, b) => Date.parse(a.at) - Date.parse(b.at))[0];
  return n ? `${time(n.at)} ET ${n.title}` : "none left today";
}
