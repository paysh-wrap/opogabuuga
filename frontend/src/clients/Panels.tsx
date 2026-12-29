import type { FormEvent } from "react";
import type { Act, Business, ClientsData, FeedsData, PayInfo } from "./types";
import { blue, Card, field, gold, plain, show, Table, Toggle, values } from "./ui";

export function Payments({ d, act }: { d: ClientsData; act: Act }) {
  return (
    <div className="space-y-4">
      <Card title={`"I've paid" — check and confirm (${d.claims.length})`} note="Cash App and Bitcoin payments. Check the money arrived first. Stripe payments confirm themselves.">
        {d.claims.length === 0 ? <p className="text-sm">None waiting.</p> : (
          <Table head={["When", "Client", "Method", "Name on payment", "Transaction", ""]}>
            {d.claims.map((c) => (
              <tr key={c.id}><td>{c.at}</td><td>{c.client} (#{c.key_id}{c.kind === "trial" && ", trial"})</td><td>{c.method}{c.amount && <b className="text-gold"> {c.amount}</b>}{c.pro && " (Pro)"}</td><td>{c.name}</td><td>{show(c.txid)}</td>
                <td className="space-x-2 whitespace-nowrap">
                  <button type="button" className={gold} onClick={() => act(`claims/${c.id}/confirm`, {}, `Did ${c.amount ?? "the money"} arrive? This renews ${c.client} for 30 days${c.kind === "trial" ? " and issues a new full key" : ""}.`)}>Confirm payment</button>
                  <button type="button" className={plain} onClick={() => act(`claims/${c.id}/reject`, {}, `Reject ${c.client}'s payment?`)}>Reject</button>
                </td></tr>
            ))}
          </Table>
        )}
      </Card>
      <Card title="Payments log">
        {d.log.length === 0 ? <p className="text-sm">No payments yet.</p> : (
          <Table head={["When", "Client", "Method", "Amount", "Renewed to"]}>
            {d.log.map((p, i) => <tr key={i}><td>{p.at}</td><td>{p.client} (#{p.key_id})</td><td>{p.method}</td><td className="font-semibold text-gold">{p.amount}</td><td>{p.renewed_to}</td></tr>)}
          </Table>
        )}
      </Card>
    </div>
  );
}

export function Referrals({ d, act }: { d: ClientsData; act: Act }) {
  const b = d.business;
  return (
    <div className="space-y-4">
      {b && (
        <Card title="Referral pay" note="What a member earns each month for every person they invited who pays. A new rate counts for people invited from then on.">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            {b.ref_choices.map((n) => <button key={n} type="button" aria-pressed={n === b.ref_rate} className={n === b.ref_rate ? gold : plain} onClick={() => { if (n !== b.ref_rate) act("ref_rate", { dollars: n }, `Pay $${n} a month for people invited from now on?`); }}>${n}{n === b.ref_rate && " ✓"}</button>)}
            <span>Inviting a Pro member pays <b className="text-gold">${b.ref_pro}</b> a month by itself.</span>
          </div>
        </Card>
      )}
      <Card title={`Pay today (${d.due.length})`}>
        {d.due.length === 0 ? <p className="text-sm">Nothing due today.</p> : (
          <Table head={["Client", "Amount", "Pay by", ""]}>
            {d.due.map((p) => (
              <tr key={p.key_id}><td>{p.client} (#{p.key_id})</td><td className="font-semibold text-gold">{p.amount}</td>
                <td>{p.method === "stripe" ? `Stripe${p.stripe_ready ? "" : " (setup not finished)"}` : p.method ? <>{p.method}: <code>{p.value}</code>{" "}
                  <button type="button" className={plain} onClick={() => void navigator.clipboard.writeText(p.value)}>Copy</button></> : <i>no payout method yet</i>}</td>
                <td className="space-x-2">
                  {p.method === "stripe" && d.stripe_payouts && <button type="button" className={gold} onClick={() => act(`referrals/${p.key_id}/pay_stripe`, {}, `Send ${p.amount} to ${p.client} by Stripe?`)}>Pay by Stripe</button>}
                  <button type="button" className={blue} onClick={() => act(`referrals/${p.key_id}/paid`, {}, p.sending ? `Checked in Stripe that ${p.amount} reached ${p.client}?` : `Did you send ${p.amount} to ${p.client}? This marks it paid.`)}>{p.sending ? "Already paid" : "Mark paid"}</button>
                  {p.sending && <button type="button" className={plain} onClick={() => act(`referrals/${p.key_id}/payout_failed`, {}, "Checked in Stripe that this payout never went? Its earnings open again.")}>Payout failed</button>}
                  {p.sending && <p className="text-xs">Sent but not confirmed. Retry is safe for 23 hours.</p>}
                </td></tr>
            ))}
          </Table>
        )}
      </Card>
      <Card title={`New sign-ups from invite links (${d.signups.length})`} note="Issue their key on the Clients tab with the invite code filled in.">
        {d.signups.length === 0 ? <p className="text-sm">None.</p> : (
          <Table head={["When", "Name", "Contact", "Invited by", ""]}>
            {d.signups.map((u) => <tr key={u.id}><td>{u.at}</td><td>{u.name}</td><td>{u.contact}</td><td>{u.by} (code <code>{u.code}</code>)</td>
              <td><button type="button" className={blue} onClick={() => act(`signups/${u.id}/done`)}>Done</button></td></tr>)}
          </Table>
        )}
      </Card>
      <Card title="All referral earnings">
        {d.earnings.length === 0 ? <p className="text-sm">No referral earnings yet.</p> : (
          <Table head={["Referrer", "Invited", "Amount", "Kind", "Status", "Pays on", ""]}>
            {d.earnings.map((e) => <tr key={e.id}><td>{e.referrer}</td><td>{e.referred}</td><td className="text-gold">{e.amount}</td><td>{e.kind}</td><td>{e.status}</td><td>{e.pays_on}</td>
              <td>{e.kind !== "clawback" && e.status !== "cancelled" && <button type="button" className={plain} onClick={() => act(`earnings/${e.id}/clawback`, {}, "Was this payment refunded? Pending: cancelled. Paid: taken from their next payout.")}>Refunded</button>}</td></tr>)}
          </Table>
        )}
      </Card>
    </div>
  );
}

export function OrderFlow({ d, act }: { d: ClientsData; act: Act }) {
  const o = d.order_flow;
  return (
    <Card title="Order flow for clients" note={"Clients see it as \"Coming soon\" until you switch it on. It refuses until all three checks pass."}>
      <Toggle on={o.on} label="Order flow trades go to every client on an order flow feed"
        onClick={() => act("order_flow/switch", { on: o.on ? 0 : 1 }, o.on ? "Switch order flow OFF? Only test clients will get its trades." : "Switch order flow ON for every client on an order flow feed?")} />
      <ul className="mt-3 space-y-1 text-sm">{o.checks.map((c) => <li key={c.name}><span className={c.ok ? "text-gold" : ""}>{c.ok ? "✓" : "○"} {c.name}</span>: {c.detail}</li>)}</ul>
      <p className="mt-3 text-sm">Test clients: {o.testers.map((t) => `${t.name} (#${t.id})`).join(", ") || "none. Switch on Order flow tester for your own Sim101 key."}</p>
      <button type="button" className={`${blue} mt-3`} onClick={() => act("order_flow/reviewed")}>I reviewed what it would have traded</button>
    </Card>
  );
}

export function Strategies({ f, act, live }: { f: FeedsData; act: Act; live: boolean }) {
  return (
    <div className="space-y-4">
      {f.strategies.map((s) => (
        <Card key={s.name} title={`${s.name} — ${s.version ? `settings version ${s.version}` : "never published"}`} id={`feed-${s.name}`}>
          {s.diff === null ? <p className="text-sm">Your own settings could not be read on this server.</p> : s.diff.length === 0 ? <p className="text-sm">Clients have your latest settings.</p> : (
            <Table head={["Setting", "Clients now", "Your app"]}>{s.diff.map(([k, a, b]) => <tr key={k}><td>{k}</td><td>{show(a)}</td><td className="text-gold">{show(b)}</td></tr>)}</Table>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-3">
            {s.diff !== null && <button type="button" className={gold} onClick={() => act(`feeds/${s.name}/publish`, {}, `Publish these settings to all ${s.name} clients?`)}>Publish to clients</button>}
            {s.versions.length > 0 && (
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); const v = values(e.currentTarget).version ?? ""; act(`feeds/${s.name}/rollback`, { version: v }, `Put ${s.name} clients back on version ${v}?`); }}>
                <select name="version" aria-label={`${s.name} version`} className={field}>{s.versions.map((v) => <option key={v}>{v}</option>)}</select>
                <button className={plain}>Go back to this version</button>
              </form>
            )}
          </div>
        </Card>
      ))}
      <Card title="Feeds" note={live ? undefined : "A few of the feeds, with sample numbers."}>
        <Table head={["Feed", "Open trades", "Messages today", "Clients"]}>{f.feeds.map((x) => <tr key={x.feed_id}><td>{x.feed_id}</td><td>{x.open}</td><td>{x.today}</td><td>{x.keys}</td></tr>)}</Table>
      </Card>
    </div>
  );
}

const PAY: [keyof PayInfo, string][] = [["stripe_monthly", "Stripe Standard link"], ["stripe_lifetime", "Stripe lifetime link"], ["cashtag", "Cashtag"], ["btc_address", "Bitcoin address"], ["support_email", "Support email"], ["telegram", "Telegram"]];

const PHASE = { public: "Open to everyone.", members: "Now only for people a member invited.", full: "Closed: every seat is taken." };
function Offer({ b, act }: { b: Business; act: Act }) {
  const cap = b.phase === "public" ? b.seats_public : b.seats_total;
  return (
    <Card title="Seats and prices" note="New prices are for new members only. Everyone already in keeps the price they joined at.">
      <p className="text-sm"><b className="text-gold">{b.seats_taken} of {cap} seats taken.</b> {PHASE[b.phase]}</p>
      <div className="my-3 h-2 overflow-hidden rounded-full border border-border" aria-hidden><div className="h-full bg-gold" style={{ width: `${Math.min(100, (100 * b.seats_taken) / cap)}%` }} /></div>
      <form key={`${b.monthly}-${b.pro}-${b.pro_link}`} className="flex flex-wrap items-end gap-3 text-sm" onSubmit={(e) => { e.preventDefault(); act("prices", values(e.currentTarget), "Use these prices for new members?"); }}>
        <label>Standard, $ a month<input name="monthly" type="number" min={10} max={999} required defaultValue={b.monthly} className={`${field} mt-1 block w-28`} /></label>
        <label>Pro, $ a month<input name="pro" type="number" min={11} max={1000} required defaultValue={b.pro} className={`${field} mt-1 block w-28`} /></label>
        <label className="min-w-64 flex-1">Stripe Pro link<input name="pro_link" defaultValue={b.pro_link} placeholder="https://buy.stripe.com/..." className={`${field} mt-1 block w-full`} /></label>
        <button className={gold}>Save prices</button>
      </form>
      {!b.pro_link && <p className="mt-2 text-sm text-goldLight">⚠ No Stripe link for Pro yet. Members can pay for Pro by Cash App or Bitcoin only.</p>}
    </Card>
  );
}

export function ClientSettings({ d, act }: { d: ClientsData; act: Act }) {
  const save = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); act("payinfo", values(e.currentTarget), "Publish these details to every client? A changed Cashtag or Bitcoin address shows clients a warning until an app update confirms it."); };
  return (
    <div className="space-y-4">
      {d.business && <Offer b={d.business} act={act} />}
      <Card title="Payment and contact details" note={`What clients see in their app. Version ${d.pay.version}.`}>
        <form key={d.pay.version} className="grid gap-3 sm:grid-cols-2" onSubmit={save}>
          {PAY.map(([k, label]) => <label key={k} className="text-sm">{label}<input name={k} defaultValue={String(d.pay[k])} className={`${field} mt-1 block w-full`} /></label>)}
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <button className={gold}>Save and publish</button>
            <button type="button" className={blue} onClick={() => act("links/test")}>Test saved links</button>
          </div>
        </form>
        {d.links && <ul className="mt-3 text-sm">{Object.entries(d.links).map(([n, r]) => <li key={n}>{n}: {r}</li>)}</ul>}
      </Card>
      <Card title="Bad-fill limits" note="A fill this many ticks worse than yours is flagged, and you get a Discord alert.">
        <div className="flex flex-wrap gap-4">
          {Object.entries(d.limits).map(([inst, t]) => (
            <form key={`${inst}-${t}`} className="flex items-center gap-2 text-sm" onSubmit={(e) => { e.preventDefault(); act("slip_limits", { instrument: inst, ...values(e.currentTarget) }); }}>
              <label>{inst} <input name="ticks" type="number" min={1} max={100} defaultValue={t} className={`${field} w-16`} /> ticks</label><button className={plain}>Save</button>
            </form>
          ))}
        </div>
      </Card>
      <Card title="Delivery check: TradingView alerts today" note="Only checks that each feed received every alert. Your own trades are never compared.">
        {d.delivery ? (
          <Table head={["Feed service", "Delivered", "Missed"]}>{Object.entries(d.delivery.feeds).map(([u, v]) => <tr key={u}><td>{u}</td><td>{v.ok} of {d.delivery?.alerts}</td><td className={v.failed ? "text-goldLight" : ""}>{v.failed}</td></tr>)}</Table>
        ) : <p className="text-sm text-goldLight">⚠ The alert service is not answering (beast-fanout).</p>}
      </Card>
    </div>
  );
}
