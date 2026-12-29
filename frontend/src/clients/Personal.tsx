import { useState } from "react";
import type { Act, ClientsData, Personal } from "./types";
import { blue, Card, field, gold, plain } from "./ui";

const NOW: Record<string, string> = { requested: "New request", building: "You are building it", testing: "Testing on Sim101", live: "Live", off: "Turned off" };
const PRESS: Record<string, [string, string]> = { // next status: button, question
  building: ["Start building", "Tell the member you are building it?"], testing: ["Test on Sim101", "Start testing? Its trades reach this member only, on a practice account only."],
  live: ["Go live", "Go live? Its trades then go to this member's chosen account."], off: ["Turn off", "Turn this strategy off for the member?"],
  removed: ["Remove", "Remove this strategy? The member's slot opens again."],
};
const RULES: [string, string][] = [["when", "When"], ["entry", "Enter"], ["stop", "Stop"], ["target", "Profit"], ["extra", "Also"]];

function Copy({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  return <button type="button" className={plain} onClick={() => void navigator.clipboard.writeText(text).then(() => setDone(true))}>{done ? "Copied" : label}</button>;
}

function One({ p, act }: { p: Personal; act: Act }) {
  const [note, setNote] = useState(p.note);
  const path = `personal/${p.id}`, tested = p.filled >= p.need && p.missed === 0;
  return (
    <article className="rounded-lg border border-border p-3" data-testid={`personal-${p.id}`}>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <b className="text-gold">{p.name}</b><span className="text-xs opacity-80">{p.client} (#{p.key_id}) · {p.instrument} · strategy {p.slot} of 2 · asked {p.asked}</span>
        <span className={`rounded border px-1.5 text-xs ${p.status === "live" ? "border-gold text-gold" : "border-border"}`}>{NOW[p.status] ?? p.status}</span>
        {p.in_trade && <span className="rounded border border-gold px-1.5 text-xs text-goldLight">In a trade</span>}
      </div>
      <dl className="mt-2 space-y-1 text-sm">{RULES.filter(([k]) => p.rules[k]).map(([k, label]) => <div key={k}><dt className="inline text-blue">{label}: </dt><dd className="inline whitespace-pre-wrap">{p.rules[k]}</dd></div>)}</dl>
      {p.status === "testing" && <p className={`mt-2 text-sm ${p.missed ? "text-goldLight" : ""}`}>{tested ? "✓" : "○"} {p.filled} of {p.need} test trades filled{p.missed > 0 && `, ${p.missed} missed`}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <input aria-label={`Note to ${p.client}`} placeholder="Note the member sees (optional)" value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} className={`${field} w-72`} />
        {note !== p.note && <button type="button" className={blue} onClick={() => act(`${path}/status`, { status: p.status, note })}>Save note</button>}
        {p.next.map((n) => { const [label, ask] = PRESS[n] ?? [n, `${n}?`]; return <button key={n} type="button" disabled={n === "live" && !tested} className={n === "live" || n === "testing" ? gold : plain} onClick={() => act(`${path}/status`, { status: n, note }, ask)}>{p.status === "off" && n === "live" ? "Turn on" : p.status === "testing" && n === "building" ? "Back to building" : label}</button>; })}
      </div>
      {p.status !== "requested" && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          <span>TradingView webhook address:</span><Copy text={p.hook} label="Copy address" />
          <button type="button" className={plain} onClick={() => act(`${path}/new_hook`, {}, "Make a new address? The old one stops working at once.")}>New address</button>
        </div>
      )}
    </article>
  );
}

/** Pro and lifetime members' own strategies: they send the rules, you build them as a TradingView alert. */
export default function PersonalStrategies({ d, act }: { d: ClientsData; act: Act }) {
  if (!d.personal) return <Card title="Members' own strategies"><p className="text-sm">Your client server is an older version. Update it to use this.</p></Card>;
  return (
    <div className="space-y-4">
      <Card title={`Members' own strategies (${d.personal.length})`} note="Pro and lifetime members can have two. Build it as a TradingView alert, test it on Sim101, then go live. Each one trades for that member only.">
        {d.personal.length === 0 ? <p className="text-sm">None yet. Requests from the Strategies page of the client app show up here.</p>
          : <div className="space-y-3">{d.personal.map((p) => <One key={`${p.id}-${p.status}-${p.note}`} p={p} act={act} />)}</div>}
      </Card>
      {d.alerts && (
        <Card title="Alert messages for TradingView" note="Paste one into the alert's Message box. Your Pine script plots the stop and target.">
          <ul className="space-y-2 text-sm">{Object.entries(d.alerts).map(([what, text]) => <li key={what} className="flex flex-wrap items-center gap-2"><b className="w-24 text-blue">{what}</b><code className="order-last w-full break-all sm:order-none sm:w-auto sm:min-w-0 sm:flex-1 rounded border border-border bg-bg px-2 py-1 text-xs">{text}</code><Copy text={text} label="Copy" /></li>)}</ul>
        </Card>
      )}
    </div>
  );
}
