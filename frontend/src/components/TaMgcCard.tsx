import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { StrategiesResp } from "./StrategyButtons";

// D84 / D252: the TradingAgents research (the TradingAgents strategy), per market: latest report, the structured setup
// it produced, and today's decision with its reason code.
const card = "rounded-xl border border-border bg-card p-4";

export default function TaMgcCard() {
  const q = useQuery({ queryKey: ["strategies"], queryFn: () => api<StrategiesResp>("/api/strategies"), refetchInterval: 30000 });
  const t = q.data?.ta_mgc;
  if (!t) return null;
  return (
    <section className={card} data-testid="ta-mgc">
      <h2 className="font-semibold text-gold">TradingAgents research (MNQ + MGC) — UNVERIFIED</h2>
      <p className="text-xs text-blue">One setup per market a day: side, entry zone, stop and target all come from TradingAgents. 1 micro, never below 1.5R. No setup = no trade.</p>
      {!t.connected && <p className="mt-2 text-sm text-gold" data-testid="ta-mgc-key">{t.message ?? "AI key not connected"} — nothing runs until the TradingAgents key is saved on the API Keys page.</p>}
      {t.connected && !t.enabled && <p className="mt-2 text-sm text-blue">Off — turn on the TradingAgents button to run the research each morning.</p>}
      {t.markets.map(({ symbol, research: r, decision }) => {
        const s = r?.setup;
        return (
          <div key={symbol} data-testid={`ta-${symbol}`}>
            {r ? (
              <div className="mt-2 text-sm" data-testid={`ta-research-${symbol}`}>
                <p>{symbol} report of <b className="text-gold">{r.day}</b> · call <b className="text-gold">{r.label}</b>{r.error && <> · <span className="text-gold">failed: {r.error}</span></>}</p>
                {s && s.side && (
                  <p data-testid={`ta-setup-${symbol}`}>
                    Setup: <b className="text-gold">{s.side}</b>{s.confidence != null && ` (${s.confidence}%)`}
                    {s.entry_low != null && <> · zone {s.entry_low}–{s.entry_high}</>}{s.invalidation != null && <> · invalidation {s.invalidation}</>}{s.target != null && <> · target {s.target}</>}{s.valid_until && <> · valid until {s.valid_until} ET</>}
                  </p>
                )}
                {s?.reasons && s.reasons.length > 0 && <ul className="list-disc pl-5 text-blue">{s.reasons.map((x) => <li key={x}>{x}</li>)}</ul>}
              </div>
            ) : (
              t.connected && <p className="mt-2 text-sm text-blue">{symbol}: no research report yet.</p>
            )}
            {decision && (
              <p className="mt-2 text-sm" data-testid={`ta-decision-${symbol}`}>
                {symbol} decision {decision.day}: <b className="text-gold">{decision.status === "PASS" ? `TRADE ${decision.direction}` : "NO TRADE"}</b> · {decision.code}{decision.below_preferred_2r ? " · below preferred 2R" : ""}
              </p>
            )}
          </div>
        );
      })}
    </section>
  );
}
