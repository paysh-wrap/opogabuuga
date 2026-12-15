/**
 * D93 — connections that are MANDATORY to trade an EVAL or LIVE (Lucid) account, and the live checklist built from
 * existing API data only. Anything the API does not report is "unknown" (never assumed OK), and says so.
 *
 * Mandatory (spec §1.1/§1.3/§13/§15 + code):
 *   broker route   – Lucid has no API; orders + position read-back go through Tradovate (CrossTrade, D-live gate)
 *   TradingView    – the only live signal source (§1.1): heartbeat must be fresh (pre-flight heartbeat_fresh)
 *   webhook secret – webhook rejects unsigned alerts; without it no signal is accepted
 *   (public HTTPS URL is OPTIONAL since D178: a plain note when not set, never counted in the ready line)
 *   calendar       – "no calendar = no trading" (§15, pre-flight calendar)
 *   attestation    – external-positions attestation each session before arming (§1.11)
 *   clock sync     – pre-flight clock drift < 2 s (§13)
 *   pre-flight     – the server refuses SEMI/FULL automation unless the last pre-flight passed
 * Optional (normal colour, NEVER block starting/arming — D99): Discord/notifications, AI keys (TradingAgents daily
 * bias, Vibe-Trading, Alpha Vantage, FRED), Trading-R1, Databento/OpenBB/Fincept data, Lucid dashboard link, GitHub
 * updates. Missing daily bias only makes bias-dependent strategies skip with a notice (server: pre-flight "bias" is a
 * warning, not a failure).
 */
import type { ConnectionsResponse, WebhookStatus } from "./api";

/** Connection ids (from /api/connections) that get the mandatory highlight. Broker and URL are either/or pairs. */
export const MANDATORY_CONNECTION_IDS = ["tradingview", "crosstrade", "ankhreflect", "tradovate", "forexfactory"] as const;
/** D178 (user 2026-11-24): the public HTTPS URL connections (ngrok / Cloudflare tunnel / own domain) are OPTIONAL. */
export const OPTIONAL_URL_CONNECTION_IDS = ["ngrok", "tunnel"] as const;
export const NGROK_NOTE = "Set up ngrok in Connections so TradingView always has the same webhook URL.";
export const PUBLIC_URL_NOTE = "TradingView alerts cannot reach the app without a public HTTPS URL; set it if you use TradingView webhooks.";
export const isOptionalUrlConnection = (id: string): boolean => (OPTIONAL_URL_CONNECTION_IDS as readonly string[]).includes(id);
export function isMandatoryConnection(id: string): boolean {
  return (MANDATORY_CONNECTION_IDS as readonly string[]).includes(id);
}

export type CheckState = "ok" | "fail" | "unknown";
export interface CheckItem { id: string; label: string; state: CheckState; detail: string; optional?: boolean }
export interface PlanSlice {
  calendar_loaded?: boolean;
  attested_today?: boolean;
  preflight?: {
    ok: boolean;
    failures: string[];
    warnings?: string[];
    checks?: { check: string; ok: boolean; detail: string; optional?: boolean; unknown?: boolean }[];
    at: string;
  } | null;
}
export interface ChecklistInput {
  conns?: ConnectionsResponse;
  webhook?: WebhookStatus;
  plan?: PlanSlice;
}
export type Readiness = "yes" | "no" | "unconfirmed";

const NO_DATA = "unknown — not available from the API right now";

function broker(conns?: ConnectionsResponse): CheckItem {
  const label = "Broker order route (Tradovate via CrossTrade or AnkhReflect)";
  if (!conns) return { id: "broker", label, state: "unknown", detail: NO_DATA };
  const ct = conns.bridges?.crosstrade ?? conns.connections.find((c) => c.id === "crosstrade");
  const ar = conns.bridges?.ankhreflect ?? conns.connections.find((c) => c.id === "ankhreflect");
  const tv = conns.connections.find((c) => c.id === "tradovate");
  const arSaved = ar?.status === "saved" || ar?.status === "connected";
  const ctSaved = ct?.status === "saved" || ct?.status === "connected" || ct?.status === "failed";
  // D194: exactly one bridge may be saved; AnkhReflect's live link state is shown on the Live page
  if (arSaved && ctSaved) return { id: "broker", label, state: "fail", detail: "Both CrossTrade and AnkhReflect are saved — remove one" };
  if (ar?.status === "connected") return { id: "broker", label, state: "ok", detail: ar.detail || "AnkhReflect add-on connected" };
  if (arSaved) return { id: "broker", label, state: "fail", detail: ar?.detail || "AnkhReflect saved · add-on NOT connected — open NinjaTrader with the add-on running" };
  if (ct?.status === "connected") return { id: "broker", label, state: "ok", detail: ct.detail || "CrossTrade key tested OK" };
  if (ct?.status === "failed") return { id: "broker", label, state: "fail", detail: ct.detail || "CrossTrade test failed" };
  if (tv && (tv.status === "saved" || tv.status === "connected"))
    return { id: "broker", label, state: "unknown", detail: "unknown — Tradovate credentials saved but the API cannot test them here" };
  return { id: "broker", label, state: "fail", detail: "No broker route set up (CrossTrade, AnkhReflect or Tradovate)" };
}

function heartbeat(conns?: ConnectionsResponse): CheckItem {
  const label = "TradingView webhook feed (heartbeat)";
  const c = conns?.connections.find((x) => x.id === "tradingview");
  if (!c) return { id: "heartbeat", label, state: "unknown", detail: NO_DATA };
  if (c.status === "connected") return { id: "heartbeat", label, state: "ok", detail: c.detail };
  if (c.status === "failed") return { id: "heartbeat", label, state: "fail", detail: c.detail };
  if (/market closed/i.test(c.detail)) return { id: "heartbeat", label, state: "unknown", detail: `unknown — ${c.detail}` };
  return { id: "heartbeat", label, state: "fail", detail: c.detail || "No heartbeat received yet" };
}

function secret(webhook?: WebhookStatus): CheckItem {
  const label = "Webhook secret";
  if (!webhook) return { id: "webhook_secret", label, state: "unknown", detail: NO_DATA };
  return webhook.secret_set
    ? { id: "webhook_secret", label, state: "ok", detail: "Set — unsigned alerts are rejected" }
    : { id: "webhook_secret", label, state: "fail", detail: "Not set — no alert can be accepted" };
}

function publicUrl(conns?: ConnectionsResponse): CheckItem {
  // D178: OPTIONAL. Never "fail": not running = an informational note, and it is not counted in the ready line.
  // D248 (user 2026-12-15): the row is about ngrok, the permanent TradingView webhook URL he uses.
  const label = "ngrok (TradingView webhook URL)";
  const item = (state: CheckState, detail: string): CheckItem => ({ id: "public_url", label, state, detail, optional: true });
  if (!conns) return item("unknown", NO_DATA);
  const n = conns.connections.find((c) => c.id === "ngrok");
  const t = n?.tunnel;
  const manual = conns.connections.find((c) => c.id === "tunnel");
  if (t?.mode === "ngrok") return item("ok", `Running: ${t.public_url}`);
  if (t?.mode === "server") return item("ok", `Not needed: own domain ${t.public_url}`);
  if (manual?.status === "connected") return item("ok", `Not needed: ${manual.detail || "own tunnel tested OK"}`);
  const why = t?.error ? ` (${t.error})` : "";
  if (t?.mode === "cloudflare")
    return item("unknown", `Not running${why} — a temporary Cloudflare link is used, and the webhook URL changes on every restart`);
  return item("unknown", `Not running${why}. ${NGROK_NOTE}`);
}

function calendar(plan?: PlanSlice): CheckItem {
  const label = "Economic calendar (news blackouts)";
  if (plan?.calendar_loaded === undefined) return { id: "calendar", label, state: "unknown", detail: NO_DATA };
  return plan.calendar_loaded
    ? { id: "calendar", label, state: "ok", detail: "Loaded for this session" }
    : { id: "calendar", label, state: "fail", detail: "Not loaded — no calendar = no trading" };
}

function attestation(plan?: PlanSlice): CheckItem {
  const label = "External-positions attestation";
  if (plan?.attested_today === undefined) return { id: "attestation", label, state: "unknown", detail: NO_DATA };
  return plan.attested_today
    ? { id: "attestation", label, state: "ok", detail: "Done for this session" }
    : { id: "attestation", label, state: "fail", detail: "Not done yet — attest on Today or Trade before arming" };
}

function clock(plan?: PlanSlice): CheckItem {
  // D99: the server measures the drift (HTTP Date header of a reliable host). "unknown" = not measurable right now:
  // it never blocks, but it is never shown as OK either. Only a KNOWN drift over 2 s fails.
  const label = "Clock sync (drift < 2 s)";
  const c = plan?.preflight?.checks?.find((x) => x.check === "clock_drift");
  if (!c) return { id: "clock", label, state: "unknown", detail: "unknown — not measured yet: run pre-flight (the server checks the clock drift there)" };
  if (c.unknown) return { id: "clock", label, state: "unknown", detail: c.detail || "unknown — not measurable (no time source reachable)" };
  return c.ok ? { id: "clock", label, state: "ok", detail: c.detail } : { id: "clock", label, state: "fail", detail: c.detail };
}

function preflight(plan?: PlanSlice): CheckItem {
  const label = "Pre-flight (last run)";
  if (!plan) return { id: "preflight", label, state: "unknown", detail: NO_DATA };
  if (!plan.preflight) return { id: "preflight", label, state: "unknown", detail: "unknown — not run yet this server session" };
  return plan.preflight.ok
    ? { id: "preflight", label, state: "ok", detail: "Passed" }
    : { id: "preflight", label, state: "fail", detail: `Failed: ${plan.preflight.failures.join(", ")}` };
}

export function buildChecklist(x0: ChecklistInput): { items: CheckItem[]; ready: Readiness } {
  // A partial/odd payload (older server, error body) counts as "not available", never as OK.
  const x: ChecklistInput = {
    conns: Array.isArray(x0.conns?.connections) ? x0.conns : undefined,
    webhook: typeof x0.webhook?.secret_set === "boolean" ? x0.webhook : undefined,
    plan: x0.plan && typeof x0.plan === "object" ? x0.plan : undefined,
  };
  const items = [broker(x.conns), heartbeat(x.conns), secret(x.webhook), publicUrl(x.conns), calendar(x.plan),
    attestation(x.plan), clock(x.plan), preflight(x.plan)];
  const counted = items.filter((i) => !i.optional); // D178: optional items never decide readiness
  const ready: Readiness = counted.some((i) => i.state === "fail") ? "no"
    : counted.some((i) => i.state === "unknown") ? "unconfirmed" : "yes";
  return { items, ready };
}
