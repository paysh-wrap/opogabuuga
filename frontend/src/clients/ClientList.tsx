import { useState, type FormEvent } from "react";
import type { Act, ClientRow, ClientsData, TradesData } from "./types";
import { blue, Card, field, gold, plain, show, Table, Toggle, values } from "./ui";

const DOT: Record<string, string> = { green: "bg-emerald-400", amber: "bg-amber-400", red: "bg-red-500", grey: "bg-slate-400", unknown: "bg-slate-600" };
const STATE: Record<string, string> = { expiring: "Expiring soon", grace: "Grace period", expired: "Expired", cancelled: "Cancelled", active: "Active", trial: "Trial" };

function Feeds({ feeds, value }: { feeds: string[]; value?: string }) {
  return (
    <select name="feed_id" aria-label="Feed" defaultValue={value} className={field}>
      {value && !feeds.includes(value) && <option>{value}</option>}
      {feeds.map((f) => <option key={f}>{f}</option>)}
    </select>
  );
}

function NewKey({ d, act }: { d: ClientsData; act: Act }) {
  const [trial, setTrial] = useState(false);
  const submit = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); act(trial ? "keys/trial" : "keys/issue", values(e.currentTarget)); e.currentTarget.reset(); };
  return (
    <Card title="New key" note={trial ? "Free trial: 3 hours, look around only, no trades." : "Works for 30 days, or forever for Lifetime. The first login locks it to their PC."}>
      <div className="mb-3 flex gap-2">
        <button type="button" aria-pressed={!trial} className={trial ? plain : gold} onClick={() => setTrial(false)}>Full key</button>
        <button type="button" aria-pressed={trial} className={trial ? gold : plain} onClick={() => setTrial(true)}>Free trial</button>
      </div>
      <form className="flex flex-wrap items-center gap-2" onSubmit={submit}>
        <input name="client_name" aria-label="Client name" placeholder="Client name" required className={field} />
        <input name="contact" aria-label="Contact" placeholder="Telegram / email" className={field} />
        {!trial && <>
          <Feeds feeds={d.feeds} />
          <label className="text-sm">Max contracts <input name="max_qty" type="number" min={1} max={50} defaultValue={1} className={`${field} w-16`} /></label>
          <select name="kind" aria-label="Kind" className={field}>
            <option value="monthly">{d.business ? `Standard $${d.business.monthly}` : "Monthly"}</option>
            {d.business && <option value="pro">Pro ${d.business.pro}</option>}
            <option value="lifetime">Lifetime</option>
          </select>
        </>}
        <input name="referred_by" aria-label="Invite code" placeholder="Invite code (optional)" className={field} />
        <button className={gold}>{trial ? "Generate trial key" : "Issue key"}</button>
      </form>
    </Card>
  );
}

function Trades({ load, id }: { load: (id: number) => Promise<TradesData>; id: number }) {
  const [t, setT] = useState<TradesData | null>(null);
  const [err, setErr] = useState("");
  if (!t) return <button type="button" className={plain} onClick={() => { setErr(""); load(id).then(setT, (e: Error) => setErr(e.message)); }}>{err ? `Could not load: ${err}` : "Show trades"}</button>;
  return (
    <div className="mt-2 w-full">
      <button type="button" className={plain} onClick={() => setT(null)}>Hide trades</button>
      {t.rows.length === 0 ? <p className="mt-2 text-sm">No trades sent yet.</p> : (
        <Table head={["When (ET)", "Trade", "Result", "Feed price", "Client price", "Ticks worse"]}>
          {t.rows.map((r, i) => (
            <tr key={i}><td>{r.at}</td><td>{r.what}</td><td>{r.status}{r.reason && ` (${r.reason})`}</td><td>{show(r.feed)}</td><td>{show(r.price)}</td>
              <td className={r.bad ? "font-semibold text-goldLight" : ""}>{show(r.slip)}{r.bad && " ⚠"}</td></tr>
          ))}
        </Table>
      )}
    </div>
  );
}

function Client({ k, d, act, load }: { k: ClientRow; d: ClientsData; act: Act; load: (id: number) => Promise<TradesData> }) {
  const [edit, setEdit] = useState(false);
  const path = `keys/${k.id}`, dead = k.state === "cancelled", h = k.health, b = d.business;
  const late = ["expiring", "grace", "expired", "cancelled"].includes(k.state);
  const save = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); act(`${path}/edit`, values(e.currentTarget)); setEdit(false); };
  return (
    <article className="rounded-lg border border-border p-3" data-testid={`client-${k.id}`}>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className={`inline-block h-2.5 w-2.5 rounded-full ${DOT[h.color] ?? DOT.unknown}`} aria-hidden />
        <b className="text-gold">{k.client_name}</b><span className="text-xs opacity-80">#{k.id} · {k.contact || "no contact"}</span>
        <span className={`rounded border px-1.5 text-xs ${late ? "border-gold text-goldLight" : "border-border"}`}>{STATE[k.state] ?? k.state}</span>
        {k.paused && <span className="rounded border border-gold px-1.5 text-xs font-semibold text-goldLight">PAUSED</span>}
        {k.pro && <span className="rounded border border-gold bg-gold/10 px-1.5 text-xs font-semibold text-gold">PRO</span>}
        <span className="text-xs">{k.price ? `${k.price} a month, locked` : k.kind}{k.left && ` · ${k.left}`}</span>
      </div>
      <dl className="mt-2 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2 lg:grid-cols-3">
        <div><dt className="inline text-blue">Feed: </dt><dd className="inline">{k.feed_id}</dd></div>
        <div><dt className="inline text-blue">Max contracts: </dt><dd className="inline">{k.max_qty}</dd></div>
        <div><dt className="inline text-blue">App: </dt><dd className="inline">{k.online ? "online" : `offline, seen ${h.seen}`}{h.version && ` · v${h.version}${h.old ? " (old)" : ""}`}</dd></div>
        <div><dt className="inline text-blue">NinjaTrader: </dt><dd className="inline">{h.addon === null ? "—" : h.addon ? "connected" : "DOWN"}{h.open !== null && ` · ${h.open} open`}</dd></div>
        <div><dt className="inline text-blue">Today: </dt><dd className="inline">{k.today.filled}/{k.today.sent} taken{k.today.missed > 0 && ` · ${k.today.missed} missed`}{k.today.bad > 0 && ` · ${k.today.bad} bad fill`}</dd></div>
        <div><dt className="inline text-blue">PC: </dt><dd className="inline">{k.device ? "locked to one PC" : "not used yet"}</dd></div>
      </dl>
      {h.error && <p className="mt-1 text-sm text-goldLight">⚠ {h.error}</p>}
      {k.slow && <p className="mt-1 text-sm text-goldLight">⚠ Slow fills in the last 7 days</p>}
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        {k.kind === "trial" ? <span className="text-sm opacity-80">Trial keys never get trades</span> : <>
          <Toggle on={!k.paused} label="Gets new trades" onClick={() => act(`${path}/pause`, { paused: k.paused ? 0 : 1, reason: "" }, k.paused ? `Resume ${k.client_name}?` : `Pause ${k.client_name}? No new entries; exits still go.`)} />
          <Toggle on={k.tester} label="Order flow tester" onClick={() => act(`${path}/tester`, { on: k.tester ? 0 : 1 })} />
        </>}
        <span className="flex flex-wrap gap-2">
          {k.kind === "monthly" && !dead && <button type="button" className={gold} onClick={() => act(`${path}/renew`, {}, `Renew ${k.client_name} for 30 days?`)}>Renew 30 days</button>}
          {b && k.kind === "monthly" && !dead && <button type="button" className={plain} onClick={() => act(`${path}/plan`, { pro: k.pro ? 0 : 1 }, `Move ${k.client_name} to ${k.pro ? `Standard, $${b.monthly}` : `Pro, $${b.pro}`} a month?`)}>{k.pro ? "Move to Standard" : "Move to Pro"}</button>}
          <button type="button" className={blue} aria-expanded={edit} onClick={() => setEdit(!edit)}>Edit</button>
          <button type="button" className={plain} onClick={() => act(`${path}/reset_device`, { confirm: "yes" }, `Reset ${k.client_name}'s device? Their current PC is cut off.`)}>Reset device</button>
          {!dead && <button type="button" className={plain} onClick={() => act(`${path}/cancel`, { confirm: "yes" }, `Cancel ${k.client_name}'s key now? No grace.`)}>Cancel key</button>}
          <Trades load={load} id={k.id} />
        </span>
      </div>
      {edit && (
        <form className="mt-3 flex flex-wrap items-center gap-2 border-t border-border pt-3" onSubmit={save}>
          <input name="client_name" aria-label="Edit name" defaultValue={k.client_name} required className={field} />
          <input name="contact" aria-label="Edit contact" defaultValue={k.contact} className={field} />
          <Feeds feeds={d.feeds} value={k.feed_id} />
          <label className="text-sm">Max contracts <input name="max_qty" type="number" min={1} max={50} defaultValue={k.max_qty} className={`${field} w-16`} /></label>
          <button className={gold}>Save</button>
        </form>
      )}
    </article>
  );
}

export default function ClientList({ d, act, load, search }: { d: ClientsData; act: Act; load: (id: number) => Promise<TradesData>; search: (q: string, page: number) => void }) {
  return (
    <div className="space-y-4">
      <NewKey d={d} act={act} />
      <Card title={`Your clients (${d.total})`}>
        <form className="mb-3 flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); search(values(e.currentTarget).q ?? "", 1); }}>
          <input name="q" aria-label="Search clients" placeholder="Search name, contact, feed or #" defaultValue={d.q} className={`${field} w-64`} />
          <button className={blue}>Search</button>
          {d.q && <button type="reset" className={plain} onClick={() => search("", 1)}>Clear</button>}
        </form>
        <div className="space-y-3">{d.keys.map((k) => <Client key={k.id} k={k} d={d} act={act} load={load} />)}</div>
        {d.keys.length === 0 && <p className="text-sm">{d.q ? "Nobody matches." : "No clients yet. Issue your first key above."}</p>}
        {d.pages > 1 && (
          <p className="mt-3 flex items-center gap-3 text-sm">
            <button type="button" className={plain} disabled={d.pg <= 1} onClick={() => search(d.q, d.pg - 1)}>Previous</button>
            Page {d.pg} of {d.pages}
            <button type="button" className={plain} disabled={d.pg >= d.pages} onClick={() => search(d.q, d.pg + 1)}>Next</button>
          </p>
        )}
      </Card>
    </div>
  );
}
