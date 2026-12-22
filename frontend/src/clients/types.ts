// The data beast's Clients page works from (beast/relay/admin_ui.py, same names).
export interface ClientRow {
  id: number; client_name: string; contact: string; kind: "monthly" | "lifetime" | "trial"; state: string; feed_id: string; max_qty: number; pro?: boolean; price?: string;
  expires: string | null; left: string; online: boolean; device: boolean; paused: boolean; tester: boolean; slow: boolean;
  health: { seen: string; color: string; version: string; old: boolean; addon: boolean | null; open: number | null; error: string; account_kind?: string };
  today: { sent: number; filled: number; skipped: number; missed: number; bad: number };
}
export interface Claim { id: number; client: string; key_id: number; kind: string; method: string; name: string; txid: string; at: string; amount?: string; pro?: boolean }
export interface Paid { at: string; client: string; key_id: number; method: string; amount: string; renewed_to: string }
export interface Due { key_id: number; client: string; cents: number; amount: string; method: string; value: string; stripe_ready: boolean; sending: boolean }
export interface EarningRow { id: number; referrer: string; rid: number; referred: string; amount: string; kind: string; status: string; pays_on: string }
export interface SignUp { id: number; name: string; contact: string; by: string; code: string; at: string }
export interface PayInfo { stripe_monthly: string; stripe_lifetime: string; cashtag: string; btc_address: string; support_email: string; telegram: string; version: number }
export interface Business {
  monthly: number; pro: number; pro_link: string; ref_rate: number; ref_pro: number; ref_choices: number[];
  seats_taken: number; seats_public: number; seats_total: number; phase: "public" | "members" | "full";
}
export interface Personal {
  id: number; key_id: number; client: string; slot: number; name: string; instrument: string; status: string; note: string; rules: Record<string, string>;
  asked: string; filled: number; missed: number; need: number; in_trade: boolean; hook: string; next: string[];
}
export interface ClientsData {
  csrf: string; keys: ClientRow[]; total: number; pages: number; pg: number; q: string; paused: boolean; feeds: string[]; pay: PayInfo;
  order_flow: { on: boolean; checks: { name: string; ok: boolean; detail: string }[]; testers: { id: number; name: string }[] };
  links: Record<string, string> | null; claims: Claim[]; log: Paid[]; due: Due[]; earnings: EarningRow[]; signups: SignUp[];
  stripe_payouts: boolean; limits: Record<string, number>; pin: { state: string; text: string };
  business?: Business; personal?: Personal[]; alerts?: Record<string, string>; // missing on an older client server
  delivery: { alerts: number; feeds: Record<string, { ok: number; failed: number }> } | null;
}
export interface FeedsData {
  strategies: { name: string; version: number | null; diff: [string, unknown, unknown][] | null; versions: number[] }[];
  feeds: { feed_id: string; open: number; today: number; keys: number }[]; message: string;
}
export interface TradesData { name: string; rows: { at: string; what: string; status: string; reason: string; feed: string | null; price: string | null; slip: string | number | null; bad: boolean }[] }
export type Form = Record<string, string | number>;
export interface Answer { message?: string; key?: string; name?: string; note?: string }
/** One button press: the path and fields beast expects. `ask` = a question first. */
export type Act = (path: string, form?: Form, ask?: string) => void;
