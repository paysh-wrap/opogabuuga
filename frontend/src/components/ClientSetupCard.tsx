import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { helperCall, helperInfo } from "../lib/clientHelper";

type Step = { n: string; name: string; state: "PASS" | "FAIL" | "INFO" | "WAIT"; message: string };
type HelperStatus = { state: "idle" | "running" | "pass" | "fail"; steps: Step[]; last_lines: string[]; result: string };
type Pair = { client: string; secret: string; server_url: string };

const BADGE: Record<Step["state"], string> = { PASS: "#22C55E", FAIL: "#EF4444", WAIT: "#F59E0B", INFO: "#3B82F6" };
const TOKEN_KEY = "pt_client_setup";

function readToken(): string {
  try { return sessionStorage.getItem(TOKEN_KEY) ?? ""; } catch { return ""; }
}

/** D239: hidden client add-on setup. Shown ONLY inside the Paytience client app on the client's PC (local helper
 *  present). The secondary client pass unlocks this card and nothing else (its token works only on /api/client-setup). */
export default function ClientSetupCard() {
  const [token, setToken] = useState(readToken);
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [pairInfo, setPairInfo] = useState<Pair | null>(null);
  const [msg, setMsg] = useState("");
  const [diag, setDiag] = useState(false);
  const hdr = { "x-client-setup-token": token };
  const st = useQuery({
    queryKey: ["client-helper", token],
    queryFn: () => helperCall<HelperStatus>("/status"),
    enabled: !!token,
    retry: false,
    refetchInterval: (q) => (q.state.data?.state === "running" ? 2000 : false),
  });
  const srv = useQuery({
    queryKey: ["client-setup-status", token],
    queryFn: () => api<{ server_url: string; connected: boolean }>("/api/client-setup/status", { headers: hdr }),
    enabled: !!token,
    retry: false,
    refetchInterval: 10000,
  });
  if (!helperInfo()) return null;

  const unlock = async (e: FormEvent) => {
    e.preventDefault();
    setErr("");
    try {
      const r = await api<{ token: string }>("/api/client-setup/unlock", { method: "POST", body: JSON.stringify({ password: pw }) });
      try { sessionStorage.setItem(TOKEN_KEY, r.token); } catch { /* ignore */ }
      setToken(r.token);
      setPw("");
    } catch (x) { setErr(x instanceof ApiError ? x.message : "unlock failed"); }
  };
  const lock = async () => {
    try { await api("/api/client-setup/lock", { method: "POST", headers: hdr }); } catch { /* ignore */ }
    try { sessionStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ }
    setToken(""); setPairInfo(null);
  };
  const pair = async (): Promise<Pair> => {
    const p = pairInfo ?? (await api<Pair>("/api/client-setup/pair", { method: "POST", headers: hdr }));
    setPairInfo(p);
    return p;
  };
  const install = async () => {
    setErr(""); setBusy(true);
    try {
      const p = await pair();
      await helperCall("/setup", { method: "POST", body: JSON.stringify({ secret: p.secret, server_url: p.server_url }) });
      await st.refetch();
    } catch (x) { setErr(x instanceof Error ? x.message : "could not start the setup"); }
    finally { setBusy(false); }
  };
  const copy = async (what: string, text: string) => {
    try { await navigator.clipboard.writeText(text); setMsg(`${what} copied.`); } catch { setMsg(`Copy failed — ${what.toLowerCase()} could not be copied.`); }
  };

  const s = st.data;
  const state = s?.state ?? "idle";
  const running = busy || state === "running";
  const serverUrl = pairInfo?.server_url ?? srv.data?.server_url ?? "";

  return (
    <section className="rounded-xl border border-blue bg-card p-3 text-sm" data-testid="client-setup">
      <h2 className="font-semibold text-gold">Add-on setup on this PC (installer only)</h2>
      {!token ? (
        <form className="mt-1 flex flex-wrap items-center gap-2" onSubmit={unlock}>
          <input type="password" aria-label="Client setup pass" autoComplete="off" value={pw} onChange={(e) => setPw(e.target.value)}
            className="rounded-md border border-blue bg-transparent px-2 py-1" placeholder="Client setup pass" />
          <button type="submit" disabled={!pw} className="rounded-md border border-blue px-3 py-1 font-semibold text-blue disabled:opacity-50">Unlock</button>
          {err && <span className="text-goldLight">{err}</span>}
        </form>
      ) : (
        <>
          <ol className="mt-1 list-decimal space-y-0.5 pl-5 text-xs text-blueLight" data-testid="client-setup-howto">
            <li>Start NinjaTrader 8 on this PC and log in (Sim101 is enough).</li>
            <li>Click <b className="text-blue">Install &amp; test AnkhReflect on this PC</b> and wait for PASS.</li>
            <li>If NinjaTrader asks for the connection: click <b className="text-blue">Copy server address</b>, paste it into the add-on's <i>Server</i> box (Ctrl+V).</li>
            <li>Click <b className="text-blue">Copy pairing secret</b>, paste it into the add-on's <i>Pairing secret</i> box (Ctrl+V), then clear the clipboard.</li>
            <li>Click <b className="text-blue">Lock</b> when you are done.</li>
          </ol>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <button type="button" disabled={running} onClick={() => void install()}
              className="rounded-md border-2 border-blue px-3 py-1 font-semibold text-blue disabled:opacity-50">
              {running ? "Installing…" : "Install & test AnkhReflect on this PC"}
            </button>
            <button type="button" className="rounded-md border border-blue px-2 py-0.5 text-blue" onClick={() => void lock()}>Lock</button>
          </div>
          {err && <p className="mt-1 text-goldLight">{err}</p>}
          {serverUrl && (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
              <span className="text-blueLight">Server address:</span>
              <code className="select-all rounded border border-border px-1 text-blue">{serverUrl}</code>
              <button type="button" className="rounded-md border border-gold px-2 py-0.5 font-semibold text-gold" onClick={() => void copy("Server address", serverUrl)}>Copy server address</button>
              <span className="text-blueLight">{srv.data?.connected ? "· add-on connected" : "· add-on not connected"}</span>
            </div>
          )}
          <div className="mt-1 text-xs">
            <button type="button" className="rounded-md border border-gold px-2 py-0.5 font-semibold text-gold"
              onClick={() => void pair().then((p) => copy("Pairing secret", p.secret)).catch((x: unknown) => setMsg(x instanceof Error ? x.message : "could not copy"))}>
              Copy pairing secret
            </button>
            {msg && <span className="ml-2 text-goldLight" data-testid="client-setup-msg">{msg}</span>}
          </div>
          {(s?.steps ?? []).length > 0 && (
            <ol className="mt-2 space-y-1 text-xs" data-testid="client-setup-steps">
              {(s?.steps ?? []).map((x) => (
                <li key={x.n} className="flex items-start gap-2 text-blue">
                  <span className="rounded border px-1 text-[10px] font-semibold" style={{ color: BADGE[x.state], borderColor: BADGE[x.state] }}>{x.state}</span>
                  <span>{x.n}. {x.name} — {x.message}</span>
                </li>
              ))}
            </ol>
          )}
          {(state === "pass" || state === "fail") && (
            <p className="mt-2 font-semibold text-gold" data-testid="client-setup-result">
              <span className="rounded border px-1 text-[10px]" style={{ color: state === "pass" ? BADGE.PASS : BADGE.FAIL, borderColor: state === "pass" ? BADGE.PASS : BADGE.FAIL }}>{state === "pass" ? "PASS" : "FAIL"}</span>{" "}
              {state === "pass" ? "AnkhReflect is installed and working." : "Setup did not finish."} {s?.result}
            </p>
          )}
          {(s?.last_lines ?? []).length > 0 && (
            <div className="mt-1">
              <button type="button" className="rounded-md border border-blue px-2 py-0.5 text-xs text-blue"
                onClick={() => { setDiag(true); void copy("Diagnostics", (s?.last_lines ?? []).join("\n")); }}>Copy diagnostics</button>
              {diag && <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap text-xs text-blue">{(s?.last_lines ?? []).join("\n")}</pre>}
            </div>
          )}
        </>
      )}
    </section>
  );
}
