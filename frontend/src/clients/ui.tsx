import type { ReactNode } from "react";

export const btn = "rounded-md border px-3 py-1 text-sm font-semibold disabled:opacity-50";
export const blue = `${btn} border-blue text-blue`;
export const gold = `${btn} border-gold text-gold`;
export const plain = `${btn} border-border text-blueLight`;
export const field = "rounded-md border border-border bg-bg px-2 py-1 text-sm";

export function Card({ title, note, children, id }: { title: string; note?: string; children: ReactNode; id?: string }) {
  return (
    <section className="rounded-xl border border-border bg-card p-4" data-testid={id}>
      <h2 className="font-semibold text-gold">{title}</h2>
      {note && <p className="mt-1 text-xs opacity-80">{note}</p>}
      <div className="mt-3">{children}</div>
    </section>
  );
}

/** Same look as the other ON / OFF switches in Paytience. */
export function Toggle({ on, label, onClick, disabled }: { on: boolean; label: string; onClick: () => void; disabled?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm">
      <button type="button" role="switch" aria-checked={on} aria-label={label} disabled={disabled} onClick={onClick}
        className={`rounded border px-2 text-xs font-semibold ${on ? "toggle-on border-gold bg-gold/10 text-gold" : "toggle-off border-border text-blueLight"} disabled:opacity-50`}>
        {on ? "✓ ON" : "OFF"}
      </button>
      <span aria-hidden>{label}</span>
    </span>
  );
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead><tr>{head.map((h, i) => <th key={i} className="pb-1 pr-3 text-xs font-semibold text-blue">{h}</th>)}</tr></thead>
        <tbody className="[&_td]:border-t [&_td]:border-border [&_td]:py-2 [&_td]:pr-3">{children}</tbody>
      </table>
    </div>
  );
}

export const show = (v: unknown) => (v === null || v === undefined || v === "" ? "—" : typeof v === "object" ? JSON.stringify(v) : String(v));
/** Form fields as text, trimmed. */
export const values = (f: HTMLFormElement) => Object.fromEntries([...new FormData(f)].map(([k, v]) => [k, String(v).trim()])) as Record<string, string>;
