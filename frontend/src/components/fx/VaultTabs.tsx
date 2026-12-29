// Tabs built on Motion Primitives AnimatedBackground + TransitionPanel (github.com/ibelick/motion-primitives), MIT, adapted:
// real tab roles, arrow keys, and no animation at all in the static tier. Only the open tab is mounted.
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { AnimatePresence, motion } from "motion/react";
import { useFxTier } from "../../motion";

export interface VaultTab { id: string; label: string; body: ReactNode }

export function VaultTabs({ tabs, label }: { tabs: VaultTab[]; label: string }) {
  const [active, setActive] = useState(tabs[0]!.id);
  const uid = useId();
  const refs = useRef<Record<string, HTMLButtonElement | null>>({});
  const still = useFxTier() === "static";
  const cur = tabs.find((t) => t.id === active) ?? tabs[0]!;
  function key(e: KeyboardEvent) {
    const i = tabs.indexOf(cur), n = tabs.length;
    const next = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (next < 0) return;
    e.preventDefault();
    setActive(tabs[next]!.id);
    refs.current[tabs[next]!.id]?.focus();
  }
  const panel = { role: "tabpanel", id: `${uid}-p`, "aria-labelledby": `${uid}-${cur.id}`, className: "space-y-4" } as const;
  return (
    <div data-testid="vault-tabs">
      <div role="tablist" aria-label={label} className="vault-tabs" onKeyDown={key}>
        {tabs.map((t) => {
          const on = t.id === cur.id;
          return (
            <button key={t.id} ref={(el) => { refs.current[t.id] = el; }} type="button" role="tab" id={`${uid}-${t.id}`} aria-selected={on}
              aria-controls={on ? `${uid}-p` : undefined} tabIndex={on ? 0 : -1} onClick={() => setActive(t.id)} className={on ? "text-goldLight" : "text-blueLight"}>
              {on && (still ? <span aria-hidden className="vault-tab-bg" /> :
                <motion.span aria-hidden layoutId={`${uid}-bg`} className="vault-tab-bg" transition={{ type: "spring", bounce: 0.15, duration: 0.45 }} />)}
              <span className="relative">{t.label}</span>
            </button>
          );
        })}
      </div>
      {still ? <div {...panel}>{cur.body}</div> : (
        <div style={{ perspective: 1200 }}>
          <AnimatePresence initial={false} mode="wait">
            <motion.div key={cur.id} {...panel} initial={{ opacity: 0, rotateX: -6, y: 14 }} animate={{ opacity: 1, rotateX: 0, y: 0 }}
              exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.18 }}>{cur.body}</motion.div>
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}
