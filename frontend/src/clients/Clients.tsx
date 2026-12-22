// Clients: everything about client mode in one Paytience page, developer mode only. The data and every button belong to
// the client server (paysh-wrap/beast), passed through /api/beast. With no server on this PC it runs on sample data.
import { useRef, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { api, ApiError } from "../lib/api";
import { TitleLockup } from "../motion";
import { usePageTitle } from "../components/usePageTitle";
import ClientApp from "./ClientApp";
import ClientList from "./ClientList";
import PersonalStrategies from "./Personal";
import { ClientSettings, OrderFlow, Payments, Referrals, Strategies } from "./Panels";
import { makeSample, pressSample, sampleTrades, type Sample } from "./sample";
import type { Act, Answer, ClientsData, FeedsData, Form, TradesData } from "./types";
import { blue, field, gold, plain, Toggle, values } from "./ui";

const TABS = ["Clients", "Payments", "Referrals", "Pro strategies", "Strategies", "Order flow", "Settings", "Client app"] as const;
type Main = ClientsData | { off: true }; // off = no client server on this PC
const real = (d: Main | undefined): d is ClientsData => !!d && !("off" in d);
const post = (path: string, form: Form) =>
  api<Answer>(`/api/beast/${path}`, { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" }, body: new URLSearchParams(Object.entries(form).map(([k, v]) => [k, String(v)])).toString() });

function SignIn({ done }: { done: () => void }) {
  const [err, setErr] = useState("");
  const go = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); setErr(""); post("login", values(e.currentTarget)).then(done, (x: Error) => setErr(x.message)); };
  return (
    <form className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-card p-4" onSubmit={go}>
      <label className="text-sm">Clients page password <input name="password" type="password" autoComplete="off" required className={`${field} ml-2`} /></label>
      <button className={gold}>Open</button>
      {err && <span role="alert" className="text-sm text-goldLight">{err}</span>}
    </form>
  );
}

function IssuedKey({ a, close }: { a: Answer; close: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <section role="status" className="rounded-xl border border-gold bg-card p-4" data-testid="issued-key">
      <h2 className="font-semibold text-gold">Key for {a.name}</h2>
      <p className="my-2 break-all rounded-md border border-border p-2 font-mono text-goldLight">{a.key}</p>
      <p className="mb-3 text-sm">This key is shown only once. Copy it now and send it to your client. {a.note}</p>
      <button type="button" className={gold} onClick={() => void navigator.clipboard.writeText(a.key ?? "").then(() => setCopied(true))}>{copied ? "Copied" : "Copy key"}</button>{" "}
      <button type="button" className={plain} onClick={close}>I saved it</button>
    </section>
  );
}

export default function Clients() {
  usePageTitle("Clients");
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams(); // the section is in the address, so a refresh stays on it
  const tab = TABS.find((t) => t === params.get("section")) ?? "Clients";
  const setTab = (t: string) => setParams({ section: t }, { replace: true });
  const [find, setFind] = useState({ q: "", page: 1 });
  // Kept outside the page, so opening another tab and coming back does not reset it.
  const sample = useQuery({ queryKey: ["clients-sample"], queryFn: makeSample, initialData: makeSample, staleTime: Infinity, gcTime: Infinity }).data;
  const setSample = (s: Sample) => qc.setQueryData(["clients-sample"], s);
  const [said, setSaid] = useState<{ text: string; bad: boolean } | null>(null);
  const [issued, setIssued] = useState<Answer | null>(null);
  const busy = useRef(false);

  const main = useQuery({
    queryKey: ["beast", "clients", find], retry: false, placeholderData: (old) => old,
    // "No server" is an answer, not an error: an error without data would blank and rebuild the page on every check.
    // Once real clients were shown, a stopped server is an error; the page never swaps back to made-up clients.
    queryFn: () => api<Main>(`/api/beast/clients?q=${encodeURIComponent(find.q)}&page=${find.page}`).catch((e: unknown) => {
      const seen = qc.getQueriesData<Main>({ queryKey: ["beast", "clients"] }).some(([, d]) => real(d));
      if (e instanceof ApiError && e.status === 502 && !seen) return { off: true } as const;
      throw e;
    }),
    refetchInterval: (q) => (real(q.state.data) ? 15000 : 30000),
  });
  const code = main.error instanceof ApiError ? main.error.status : 0;
  const now = code === 401 ? undefined : main.data; // signed out: hide clients. Any other failed check: keep showing them.
  const preview = !!now && !real(now);
  const live = real(now);
  const feeds = useQuery({ queryKey: ["beast", "feeds"], queryFn: () => api<FeedsData>("/api/beast/feeds"), enabled: live && tab === "Strategies", retry: false });

  const refresh = () => void qc.invalidateQueries({ queryKey: ["beast"] });
  const act: Act = (path, form = {}, ask) => {
    if (busy.current || (ask && !window.confirm(ask))) return;
    const finish = (a: Answer) => {
      if (a.key) setIssued(a);
      setSaid({ text: a.message || "Saved.", bad: !!a.message && !path.startsWith("feeds/") });
    };
    setSaid(null);
    if (preview) {
      const { s, a } = pressSample(sample, path, form);
      setSample(s);
      finish(a);
      return;
    }
    busy.current = true;
    post(path, { ...form, csrf: real(main.data) ? main.data.csrf : "" }).then(finish, (e: Error) => setSaid({ text: e.message, bad: true })).finally(() => { busy.current = false; refresh(); });
  };

  const q = find.q.toLowerCase();
  const keys = sample.d.keys.filter((k) => !q || `${k.client_name} ${k.contact} ${k.feed_id} ${k.id}`.toLowerCase().includes(q));
  const d = preview ? { ...sample.d, keys, total: keys.length, q: find.q } : live ? now : undefined;
  const f = preview ? sample.f : feeds.data;
  const load = (id: number) => (preview ? Promise.resolve(sampleTrades(sample.d, id)) : api<TradesData>(`/api/beast/clients/${id}/trades`));

  return (
    <div className="space-y-5">
      <TitleLockup wordmark="Clients" />
      {preview && (
        <p role="note" className="rounded-xl border border-gold bg-card p-3 text-sm" data-testid="preview-note">
          <b className="text-gold">Preview with made-up clients.</b> Try every button: nothing is saved or sent. When your client server runs on this
          computer, this page switches to your real clients by itself. <button type="button" className={`${plain} ml-1`} onClick={() => { setSample(makeSample()); setIssued(null); setSaid(null); }}>Reset sample</button>
        </p>
      )}
      {code === 401 && <SignIn done={refresh} />}
      {main.error && code !== 401 && <p role="alert" className="rounded-lg border border-gold p-3 text-sm text-goldLight">⚠ {main.error.message} <button type="button" className={`${plain} ml-2`} onClick={refresh}>Try again</button></p>}
      {main.isLoading && <p role="status">Loading…</p>}
      {said && <p role={said.bad ? "alert" : "status"} className={`rounded-lg border p-3 text-sm ${said.bad ? "border-gold text-goldLight" : "border-blue text-blueLight"}`}>{said.bad && "⚠ "}{said.text}</p>}
      {issued && <IssuedKey a={issued} close={() => setIssued(null)} />}
      {d && (
        <>
          <section className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-card p-4 ${d.paused ? "border-gold" : "border-border"}`}>
            <div>
              <Toggle on={!d.paused} label="All clients get new trades" onClick={() => act("pause_all", { paused: d.paused ? 0 : 1 }, d.paused ? "Resume all clients?" : "Pause ALL clients? No new entries will go out.")} />
              <p className="mt-1 text-xs opacity-80">{d.paused ? "All clients are PAUSED. Exits and stop moves still go out." : "Switching off stops new entries. Exits and stop moves always go out."}</p>
            </div>
            <p className={`text-xs ${d.pin.state === "differ" ? "text-goldLight" : "opacity-80"}`}>{d.pin.text}</p>
          </section>
          <nav aria-label="Clients sections" className="flex flex-wrap gap-2">
            {TABS.map((t) => {
              const n = t === "Payments" ? d.claims.length : t === "Referrals" ? d.due.length + d.signups.length
                : t === "Pro strategies" ? (d.personal ?? []).filter((p) => p.status === "requested").length : 0;
              return <button key={t} type="button" aria-pressed={tab === t} className={tab === t ? gold : blue} onClick={() => setTab(t)}>{t}{n > 0 && ` (${n})`}</button>;
            })}
          </nav>
          {tab === "Clients" && <ClientList d={d} act={act} load={load} search={(s, page) => setFind({ q: s, page })} />}
          {tab === "Payments" && <Payments d={d} act={act} />}
          {tab === "Referrals" && <Referrals d={d} act={act} />}
          {tab === "Pro strategies" && <PersonalStrategies d={d} act={act} />}
          {tab === "Strategies" && (f ? <Strategies f={f} act={act} live={live} /> : <p role="status">{feeds.error ? feeds.error.message : "Loading…"}</p>)}
          {tab === "Order flow" && <OrderFlow d={d} act={act} />}
          {tab === "Settings" && <ClientSettings d={d} act={act} />}
          {tab === "Client app" && <ClientApp />}
        </>
      )}
    </div>
  );
}
