import { Component, lazy, Suspense, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useFxTier } from "../../motion";
import { ribbonOf, type RibbonTrade, type Tower } from "../../lib/vaultTowers";
import { BorderBeam } from "../fx/BorderBeam";
import { NumberTicker } from "../fx/NumberTicker";
import { TiltCard } from "../fx/TiltCard";

const TowerScene = lazy(() => import("./TowerScene"));
const usd = (n: number) => `$${Math.abs(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const signed = (n: number) => `${n > 0 ? "▲ +" : n < 0 ? "▼ −" : ""}${usd(n)}`;
const pct = (f: number | null) => (f == null ? "—" : `${Math.round(f * 100)}%`);

/** The scene is a bonus: if WebGL or the chunk fails, the cards below still carry everything. */
class SceneGuard extends Component<{ children: ReactNode }, { dead: boolean }> {
  override state = { dead: false };
  static getDerivedStateFromError() { return { dead: true }; }
  override render() { return this.state.dead ? null : this.props.children; }
}

function Meter({ label, f, tone }: { label: string; f: number | null; tone: "gold" | "blue" }) {
  return (
    <span className="vault-meter"><span>{label}</span><b className="text-goldLight">{pct(f)}</b>
      <i aria-hidden><u className={tone === "gold" ? "bg-gold" : "bg-blue"} style={{ width: `${(f ?? 0) * 100}%` }} /></i></span>
  );
}

export default function VaultStage({ towers, trades, news, selected, onSelect }: { towers: Tower[]; trades?: RibbonTrade[]; news: string; selected: number | null; onSelect: (id: number) => void }) {
  const tier = useFxTier();
  const ribbon = ribbonOf(trades ?? []);
  // Same rule as the Today hero: totals cover armed accounts that report data.
  const live = towers.filter((t) => t.armed && t.pnl != null);
  const pnl = live.length ? live.reduce((s, t) => s + t.pnl!, 0) : null;
  const last = trades?.filter((t) => t.exit != null && t.pnl != null).sort((a, b) => b.id - a.id)[0];
  const wins = ribbon.filter((r) => r.pnl > 0).length, losses = ribbon.filter((r) => r.pnl < 0).length;
  return (
    <section className="vault-stage" data-testid="vault-stage" aria-label="Accounts overview">
      <BorderBeam size={160} />
      <div className="vault-read">
        <div>
        <p className="text-sm text-blueLight">P&amp;L today, armed accounts</p>
        <p className="vault-pnl text-gold" data-testid="vault-pnl">{pnl == null ? "—" : <NumberTicker key="n" className={tier === "static" ? undefined : "vault-shine"} value={pnl} format={signed} />}</p>
        {trades && <p className="text-sm text-blueLight" data-testid="vault-ribbon">Last 24 h: {ribbon.length === 0 ? "no closed trades" : `${wins} won · ${losses} lost`}</p>}
        </div>
        <div className="vault-side">
        {last && <p className="text-sm text-blueLight" data-testid="vault-last">Last trade: {last.symbol} {last.direction?.toLowerCase()} {signed(Number(last.pnl))}</p>}
        <p className="text-sm text-blueLight" data-testid="vault-news">Next news: {news}</p>
        </div>
      </div>
      {tier !== "static" && towers.length > 0 && (
        <div className="vault-canvas" aria-hidden data-testid="vault-canvas">
          <SceneGuard><Suspense fallback={null}><TowerScene towers={towers} ribbon={ribbon} selected={selected} onSelect={onSelect} phone={tier === "phone"} /></Suspense></SceneGuard>
        </div>
      )}
      {towers.length === 0 && <p className="vault-empty">No accounts yet. <Link to="/automation">Add one on Automation</Link>.</p>}
      <ul className="vault-cards">
        {towers.map((t) => (
          <li key={t.id}><TiltCard>
            <button type="button" className="vault-card" aria-pressed={t.id === selected} data-state={t.state} data-testid={`tower-${t.id}`} onClick={() => onSelect(t.id)}>
              {t.id === selected && <BorderBeam />}
              <span className="vault-card-top"><b className="text-gold">{t.label}</b><span className="vault-chip">{t.status}</span></span>
              <span className="text-xs text-blueLight">{t.stage} · today {t.pnl == null ? "—" : signed(t.pnl)}</span>
              <Meter label="Drawdown room" f={t.room} tone="gold" />
              <Meter label="Daily loss left" f={t.dll} tone="blue" />
              {t.stage === "EVAL" && <Meter label="Eval target" f={t.evalp} tone="gold" />}
            </button>
          </TiltCard></li>
        ))}
      </ul>
      {towers.length > 0 && tier !== "static" && <p className="vault-legend text-xs text-blueLight">Height: drawdown room · Fill: daily loss left · Ring: eval target · Front bars: trades</p>}
    </section>
  );
}
