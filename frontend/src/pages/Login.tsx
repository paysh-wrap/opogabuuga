import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { usePageTitle } from "../components/usePageTitle";
import { BuildFooter, StaleUiBanner } from "../components/BuildGuard";
import { RestartNotice } from "../components/UpdatePanel";
import { BRAND, BRAND_BY, BRAND_SUB } from "../lib/brand";

interface Required { required: boolean; commit: string | null; blocked: string | null; desktop: boolean }

/** A5: force the update AT the login screen. A desktop build with a newer desktop-latest cannot be signed into — the
 *  form is replaced by an Install wall (public /api/updates/force-install). Master/dev/browser builds never trigger it. */
function UpdateWall({ info }: { info: Required }) {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState("");
  async function install() {
    setBusy(true); setErr("");
    try { await api("/api/updates/force-install", { method: "POST" }); setDone(true); }
    catch (x) { setErr(x instanceof ApiError ? x.message : "Install failed"); setBusy(false); }
  }
  return (
    <div data-testid="login-update-wall" role="alertdialog" aria-label="Update required"
      className="w-full max-w-md space-y-3 rounded-2xl border border-gold bg-card p-7 text-goldLight shadow-[0_0_40px_-12px_#D4AF37]">
      <h1 className="text-2xl font-bold text-gold">Update required</h1>
      <p>A newer version of {BRAND} must be installed before you can sign in
        {info.commit ? <> (version <b className="font-mono text-gold">{info.commit.slice(0, 7)}</b>)</> : null}.</p>
      {info.blocked
        ? <p data-testid="login-update-blocked">Can't update yet: {info.blocked}. Resolve it, then reopen {BRAND}.</p>
        : <button data-testid="login-update-install" disabled={busy || done} onClick={install}
            className="w-full rounded-md border border-gold bg-gold/10 py-2 font-semibold text-gold disabled:opacity-50">
            {busy ? "Downloading…" : done ? "Restarting…" : "Install update"}
          </button>}
      {err && <p role="alert" className="text-sm">⚠ {err} — old version kept.</p>}
      {done && <RestartNotice />}
    </div>
  );
}

export default function Login() {
  usePageTitle("Login");
  const nav = useNavigate();
  const qc = useQueryClient();
  const [username, setU] = useState("PayDay");
  const [password, setP] = useState("");
  const [devPassword, setDev] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [upd, setUpd] = useState<Required | null>(null);

  useEffect(() => {  // force the update before anyone can sign in
    api<Required>("/api/updates/required").then(setUpd, () => setUpd(null));
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await api("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password, dev_password: devPassword }) });
      await qc.invalidateQueries();
      nav("/today");
    } catch (x) {
      setErr(x instanceof ApiError ? x.message : "Cannot reach server");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
    <StaleUiBanner />
    <div className="flex min-h-screen items-center justify-center p-4">
      {upd?.required && !upd.blocked ? (  // D207: a BLOCKED update never locks you out — sign in to fix the block
        <UpdateWall info={upd} />
      ) : (
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl border border-border bg-card p-7 shadow-[0_0_40px_-12px_#D4AF37]">
        <div className="text-center">
          <h1 className="text-3xl font-bold tracking-wide text-gold">{BRAND}</h1>
          <p className="text-sm font-semibold text-goldLight">({BRAND_SUB})</p>
          <p className="text-xs text-blueLight">{BRAND_BY}</p>
          <p className="mt-1 text-sm">Automated confluence trading · Lucid accounts</p>
          {upd?.required && upd.blocked && <p data-testid="login-update-blocked" className="mt-2 text-sm text-goldLight">Update {upd.commit?.slice(0, 7)} is waiting but blocked: {upd.blocked}. Sign in and fix it (disarm / correct the account), then update.</p>}
        </div>
        <label className="block text-sm">Username
          <input className="mt-1 w-full" value={username} onChange={(e) => setU(e.target.value)} autoComplete="username" />
        </label>
        <label className="block text-sm">Password
          <input className="mt-1 w-full" type="password" value={password} onChange={(e) => setP(e.target.value)}
            autoComplete="current-password" autoFocus />
        </label>
        <label className="block text-sm">Developer password
          <input className="mt-1 w-full" type="password" aria-label="Developer password" value={devPassword}
            onChange={(e) => setDev(e.target.value)} autoComplete="off" placeholder="required to enter" />
        </label>
        {err && <p role="alert" className="text-sm text-goldLight">⚠ {err}</p>}
        <button disabled={busy || !password || !devPassword} className="w-full rounded-md border border-blue bg-blue/10 py-2 font-semibold text-blue transition-colors hover:bg-blue/20 disabled:opacity-50">
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="text-center text-xs opacity-70">Locks for 1 minute after 5 failed attempts</p>
      </form>
      )}
    </div>
    <div className="-mt-16"><BuildFooter /></div>
    </>
  );
}
