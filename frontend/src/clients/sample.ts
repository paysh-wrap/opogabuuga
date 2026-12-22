// Sample clients for the Clients page while no client server runs on this PC. Lives in this tab only: nothing is saved
// or sent. Every button changes the sample the way the real server would.
import type { Answer, ClientRow, ClientsData, FeedsData, Form, TradesData } from "./types";

const PLANS = ["DAILY25K", "FLEX25K", "FLEX50K", "FLEX100K", "FLEX150K", "PRO25K", "PRO50K", "PRO100K", "PRO150K"];
const FEEDS = ["NOISE", "CANDACE", "ORDER_FLOW"].flatMap((s) => PLANS.flatMap((p) => [`${s}-${p}-EVAL`, `${s}-${p}-FUNDED`]));
const day = (n: number) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
const NONE = { sent: 0, filled: 0, skipped: 0, missed: 0, bad: 0 };

function row(id: number, name: string, over: Partial<ClientRow> = {}): ClientRow {
  return {
    id, client_name: name, contact: `sample${id}@example.com`, kind: "monthly", state: "active", feed_id: "NOISE-FLEX50K-EVAL", max_qty: 2,
    expires: `${day(24)} 15:00 UTC`, left: "24d 0h left", online: true, device: true, paused: false, tester: false, slow: false,
    health: { seen: "now", color: "green", version: "0.9.0", old: false, addon: true, open: 0, error: "", account_kind: "eval" },
    today: { sent: 4, filled: 4, skipped: 0, missed: 0, bad: 0 }, ...over,
  };
}

export interface Sample { d: ClientsData; f: FeedsData }

export function makeSample(): Sample {
  const keys = [
    row(5, "Sample Trial", { kind: "trial", state: "trial", max_qty: 1, expires: `${day(0)} 21:00 UTC`, left: "0d 2h left", today: NONE, health: { seen: "now", color: "amber", version: "0.9.0", old: false, addon: false, open: 0, error: "" } }),
    row(4, "Your Sim test", { kind: "lifetime", feed_id: "ORDER_FLOW-FLEX50K-EVAL", expires: null, left: "", tester: true, max_qty: 1, health: { seen: "now", color: "green", version: "0.9.0", old: false, addon: true, open: 1, error: "", account_kind: "sim" } }),
    row(3, "Sample Carla", { state: "expiring", feed_id: "CANDACE-PRO50K-FUNDED", expires: `${day(2)} 15:00 UTC`, left: "2d 4h left", slow: true, today: { sent: 5, filled: 3, skipped: 1, missed: 1, bad: 1 } }),
    row(2, "Sample Ben", { online: false, state: "grace", expires: `${day(-1)} 15:00 UTC`, left: "ended 1d ago", today: NONE, health: { seen: "42 min ago", color: "red", version: "0.8.0", old: true, addon: false, open: 0, error: "NinjaTrader not connected" } }),
    row(1, "Sample Ann", { feed_id: "NOISE-FLEX100K-FUNDED", max_qty: 4, health: { seen: "now", color: "green", version: "0.9.0", old: false, addon: true, open: 1, error: "", account_kind: "funded" } }),
  ];
  return {
    d: {
      csrf: "sample", keys, total: keys.length, pages: 1, pg: 1, q: "", paused: false, feeds: FEEDS,
      pay: { stripe_monthly: "https://buy.stripe.com/your-monthly-link", stripe_lifetime: "https://buy.stripe.com/your-lifetime-link", cashtag: "$YourCashtag", btc_address: "your-bitcoin-address", support_email: "you@example.com", telegram: "https://t.me/you", version: 1 },
      order_flow: {
        on: false, testers: [{ id: 4, name: "Your Sim test" }],
        checks: [{ name: "Real footprint alerts", ok: false, detail: "waiting for TradingView" }, { name: "Test client traded it", ok: true, detail: "sample" }, { name: "You reviewed the trades", ok: false, detail: "not yet" }],
      },
      links: null, limits: { MNQ: 8, MGC: 5 }, stripe_payouts: true, pin: { state: "same", text: "Clients and your app run the same strategy version." },
      claims: [{ id: 1, client: "Sample Ben", key_id: 2, kind: "monthly", method: "cashapp", name: "Ben S", txid: "", at: `${day(0)} 13:05 UTC` }, { id: 2, client: "Sample Trial", key_id: 5, kind: "trial", method: "bitcoin", name: "T Sample", txid: "sample-tx", at: `${day(0)} 14:20 UTC` }],
      log: [{ at: `${day(-6)} 15:00 UTC`, client: "Sample Ann", key_id: 1, method: "stripe", amount: "$150", renewed_to: day(24) }],
      due: [{ key_id: 1, client: "Sample Ann", cents: 6000, amount: "$60.00", method: "stripe", value: "", stripe_ready: true, sending: false }, { key_id: 3, client: "Sample Carla", cents: 3000, amount: "$30.00", method: "cashapp", value: "$SampleCarla", stripe_ready: false, sending: false }],
      earnings: [{ id: 2, referrer: "Sample Ann", rid: 1, referred: "Sample Carla", amount: "$30.00", kind: "monthly", status: "pending", pays_on: day(9) }, { id: 1, referrer: "Sample Carla", rid: 3, referred: "Sample Ben", amount: "$30.00", kind: "monthly", status: "paid", pays_on: day(-3) }],
      signups: [{ id: 1, name: "New Person", contact: "new@example.com", by: "Sample Ann", code: "SAMPLE12", at: `${day(0)} 09:40 UTC` }],
      delivery: { alerts: 390, feeds: { "noise-eval:8611": { ok: 390, failed: 0 }, "noise-funded:8612": { ok: 390, failed: 0 }, "candace-eval:8613": { ok: 389, failed: 1 } } },
    },
    f: {
      message: "", feeds: FEEDS.slice(0, 18).map((feed_id, i) => ({ feed_id, open: i === 4 ? 1 : 0, today: i % 5, keys: keys.filter((k) => k.feed_id === feed_id).length })),
      strategies: [
        { name: "NOISE", version: 3, versions: [2, 1], diff: [["max_risk_usd", 200, 250], ["cooldown_min", 15, 20]] },
        { name: "CANDACE", version: 1, versions: [], diff: [] },
        { name: "ORDER_FLOW", version: null, versions: [], diff: [["order_flow", null, true]] },
      ],
    },
  };
}

export function sampleTrades(d: ClientsData, id: number): TradesData {
  const name = d.keys.find((k) => k.id === id)?.client_name ?? "?";
  return { name, rows: [
    { at: "12-21 14:10", what: "LONG MNQ", status: "filled", reason: "", feed: "21000.25", price: "21000.50", slip: 1, bad: false },
    { at: "12-21 11:32", what: "SHORT MGC", status: "filled", reason: "", feed: "2650.10", price: "2649.50", slip: 6, bad: true },
    { at: "12-21 10:05", what: "LONG MNQ", status: "skipped", reason: "daily_loss", feed: "20980.00", price: null, slip: null, bad: false },
    { at: "12-20 15:20", what: "SHORT MNQ", status: "missed", reason: "", feed: "21044.75", price: null, slip: null, bad: false },
  ] };
}

const letters = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
const code = () => Array.from({ length: 20 }, () => letters[Math.floor(Math.random() * letters.length)]).join("");

/** Applies one button press to the sample and answers like the server. Returns a new sample. */
export function pressSample(s0: Sample, path: string, form: Form = {}): { s: Sample; a: Answer } {
  const s = structuredClone(s0), { d, f } = s;
  const [area, id, verb] = path.split("/") as [string, string?, string?];
  const n = Number(id);
  const key = d.keys.find((k) => k.id === n);
  const a: Answer = { message: "" };
  const renew = (k: ClientRow | undefined) => { if (k) { k.state = "active"; k.kind = "monthly"; k.expires = `${day(30)} 15:00 UTC`; k.left = "30d 0h left"; } };
  const testers = () => { d.order_flow.testers = d.keys.filter((k) => k.tester).map((k) => ({ id: k.id, name: k.client_name })); };
  if (path === "pause_all") d.paused = form.paused === 1;
  else if (path === "keys/issue" || path === "keys/trial") {
    const trial = id === "trial", kind = trial ? "trial" : (form.kind as ClientRow["kind"]);
    d.keys.unshift(row(Math.max(0, ...d.keys.map((k) => k.id)) + 1, String(form.client_name), {
      contact: String(form.contact ?? ""), kind, state: trial ? "trial" : "active", feed_id: String(form.feed_id ?? "NOISE-FLEX50K-EVAL"), max_qty: Number(form.max_qty ?? 1),
      expires: kind === "monthly" ? `${day(30)} 15:00 UTC` : null, left: kind === "monthly" ? "30d 0h left" : "", online: false, device: false, today: NONE,
      health: { seen: "unknown", color: "unknown", version: "", old: false, addon: null, open: null, error: "" },
    }));
    d.total = d.keys.length;
    return { s, a: { key: `SAMPLE-${code()}`, name: String(form.client_name), note: trial ? "Trial: 3 hours from first login. Look around only, no trades." : "They paste it on the login page. The first login locks it to their PC." } };
  } else if (area === "keys" && key) {
    if (verb === "pause") key.paused = form.paused === 1;
    if (verb === "tester") { key.tester = form.on === 1; testers(); }
    if (verb === "renew") renew(key);
    if (verb === "cancel") { key.state = "cancelled"; key.online = false; }
    if (verb === "reset_device") { key.device = false; key.online = false; }
    if (verb === "edit") { Object.assign(key, { client_name: String(form.client_name), contact: String(form.contact), feed_id: String(form.feed_id), max_qty: Number(form.max_qty) }); testers(); }
  } else if (path === "order_flow/reviewed") d.order_flow.checks[2] = { name: "You reviewed the trades", ok: true, detail: "today" };
  else if (path === "order_flow/switch") {
    if (form.on === 1 && !d.order_flow.checks.every((c) => c.ok)) a.message = "Not switched on: real footprint alerts have not arrived yet.";
    else d.order_flow.on = form.on === 1;
  } else if (path === "slip_limits") d.limits[String(form.instrument)] = Number(form.ticks);
  else if (area === "claims") {
    const c = d.claims.find((x) => x.id === n);
    d.claims = d.claims.filter((x) => x.id !== n);
    if (c && verb === "confirm") { renew(d.keys.find((k) => k.id === c.key_id)); d.log.unshift({ at: `${day(0)} 15:00 UTC`, client: c.client, key_id: c.key_id, method: c.method, amount: "$150", renewed_to: day(30) }); }
  } else if (area === "referrals") d.due = d.due.filter((x) => x.key_id !== n);
  else if (area === "earnings") d.earnings.forEach((e) => { if (e.id === n) e.status = "cancelled"; });
  else if (area === "signups") d.signups = d.signups.filter((x) => x.id !== n);
  else if (path === "links/test") d.links = { "Stripe monthly": "ok (sample)", "Stripe lifetime": "ok (sample)", "Cash App": "ok (sample)", Telegram: "ok (sample)" };
  else if (path === "payinfo") d.pay = { ...d.pay, ...(form as unknown as ClientsData["pay"]), version: d.pay.version + 1 };
  else if (area === "feeds") {
    const st = f.strategies.find((x) => x.name === id);
    if (st) { const v = st.version; st.version = (v ?? 0) + 1; if (v) st.versions.unshift(v); if (verb === "publish") st.diff = []; a.message = `${id}: ${verb === "publish" ? `version ${st.version} is live for clients.` : `rolled back to version ${form.version} (now version ${st.version}).`}`; }
  }
  return { s, a };
}
