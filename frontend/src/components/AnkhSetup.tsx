import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";

type Step = { n: string; name: string; state: "PASS" | "FAIL" | "INFO" | "WAIT"; message: string };
type SetupStatus = {
  state: "idle" | "running" | "pass" | "fail";
  steps: Step[];
  last_lines: string[];
  result: string;
  started_at: string | null;
  finished_at: string | null;
  server_url?: string;
};

const BADGE: Record<Step["state"], string> = { PASS: "#22C55E", FAIL: "#EF4444", WAIT: "#F59E0B", INFO: "#3B82F6" };

/** D238: one-tap install + self-test of the AnkhReflect add-on on this PC. Only rendered while developer mode is unlocked. */
export default function AnkhSetup() {
  const qc = useQueryClient();
  const [err, setErr] = useState("");
  const [showDiag, setShowDiag] = useState(false);
  const [copied, setCopied] = useState(false);
  const [secretMsg, setSecretMsg] = useState("");
  const [urlMsg, setUrlMsg] = useState("");
  const copyUrl = async (url: string) => {
    try { await navigator.clipboard.writeText(url); setUrlMsg("Server address copied."); } catch { setUrlMsg("Copy failed — select the address and copy it by hand."); }
  };
  const st = useQuery({
    queryKey: ["ankh-setup"],
    queryFn: () => api<SetupStatus>("/api/dev/ankhreflect/setup/status"),
    retry: false,
    refetchInterval: (q) => (q.state.data?.state === "running" ? 2000 : false),
  });
  const start = useMutation({
    mutationFn: () => api<{ started: boolean }>("/api/dev/ankhreflect/setup", { method: "POST" }),
    onMutate: () => { setErr(""); setCopied(false); },
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["ankh-setup"] }),
    onError: (e) => setErr(e instanceof ApiError ? e.message : "could not start the setup"),
  });
  const s = st.data;
  const state = s?.state ?? "idle";
  const steps = s?.steps ?? [];
  const lines = s?.last_lines ?? [];
  const running = state === "running" || start.isPending;
  const copy = async () => {
    setShowDiag(true);
    try { await navigator.clipboard.writeText(lines.join("\n")); setCopied(true); } catch { setCopied(false); }
  };
  const copySecret = async () => {
    try {
      const r = await api<{ secret: string }>("/api/dev/ankhreflect/setup/secret", { method: "POST" });
      await navigator.clipboard.writeText(r.secret);
      setSecretMsg("Pairing secret copied — paste it where it is needed, then clear your clipboard.");
    } catch (e) {
      setSecretMsg(e instanceof ApiError ? e.message : "could not copy the pairing secret");
    }
  };
  return (
    <div className="mt-3 border-t border-border pt-2" data-testid="ankh-setup">
      <h3 className="font-semibold text-gold">Install AnkhReflect on this PC</h3>
      <p className="text-xs text-blueLight">One click: copies the add-on into NinjaTrader 8, pairs it with Paytience and runs the Sim-only self-test. Takes a few minutes.</p>
      <button type="button" disabled={running} onClick={() => start.mutate()}
        className="mt-1 rounded-md border-2 border-blue px-3 py-1 font-semibold text-blue disabled:opacity-50">
        {running ? "Installing…" : "Install & test AnkhReflect on this PC"}
      </button>
      {err && <p className="mt-1 text-goldLight">{err}</p>}
      {s?.server_url && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs" data-testid="ankh-server-url">
          <span className="text-blueLight">Server address:</span>
          <code className="select-all rounded border border-border px-1 text-blue">{s.server_url}</code>
          <button type="button" className="rounded-md border border-gold px-2 py-0.5 font-semibold text-gold" onClick={() => void copyUrl(s.server_url ?? "")}>
            Copy server address
          </button>
          {urlMsg && <span className="text-goldLight">{urlMsg}</span>}
        </div>
      )}
      {steps.length > 0 && (
        <ol className="mt-2 space-y-1 text-xs" data-testid="ankh-setup-steps">
          {steps.map((x) => (
            <li key={x.n} className="flex items-start gap-2 text-blue">
              <span className="rounded border px-1 text-[10px] font-semibold" style={{ color: BADGE[x.state], borderColor: BADGE[x.state] }}>{x.state}</span>
              <span>{x.n}. {x.name} — {x.message}</span>
            </li>
          ))}
        </ol>
      )}
      {(state === "pass" || state === "fail") && (
        <p className="mt-2 font-semibold text-gold" data-testid="ankh-setup-result">
          <span className="rounded border px-1 text-[10px]" style={{ color: state === "pass" ? BADGE.PASS : BADGE.FAIL, borderColor: state === "pass" ? BADGE.PASS : BADGE.FAIL }}>{state === "pass" ? "PASS" : "FAIL"}</span>{" "}
          {state === "pass" ? "AnkhReflect is installed and working." : "Setup did not finish."} {s?.result}
        </p>
      )}
      {(state === "pass" || state === "fail") && (
        <div className="mt-1">
          <button type="button" className="rounded-md border border-gold px-2 py-0.5 text-xs font-semibold text-gold" onClick={() => void copySecret()}>
            Copy pairing secret
          </button>
          {secretMsg && <span className="ml-2 text-xs text-goldLight" data-testid="ankh-secret-msg">{secretMsg}</span>}
        </div>
      )}
      {lines.length > 0 && (
        <div className="mt-1">
          <button type="button" className="rounded-md border border-blue px-2 py-0.5 text-xs text-blue" onClick={() => void copy()}>
            {copied ? "Copied" : "Copy diagnostics"}
          </button>
          {showDiag && <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap text-xs text-blue" data-testid="ankh-setup-diag">{lines.join("\n")}</pre>}
        </div>
      )}
    </div>
  );
}
