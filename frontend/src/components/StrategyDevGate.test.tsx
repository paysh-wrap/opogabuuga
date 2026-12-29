import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import StrategyButtons, { type StrategiesResp, type Strat } from "./StrategyButtons";
import { visibleNav } from "../lib/developer";
vi.mock("../lib/developer", async (orig) => ({ ...(await orig<typeof import("../lib/developer")>()), useDeveloperQuery: () => ({ data: { unlocked: false }, isLoading: false }) }));

const strat = (o: Partial<Strat>): Strat => ({
  key: "x", name: "X", source: "s", verified: true, status: "VERIFIED", win_pct: 45, profit_factor: 1.3, usd_per_trade: 5, trades_per_week: 3, held_out_trades: 10,
  pro25k_pass_pct: 50, pro25k_bust_pct: 40, period: "p", note: "n", enabled: false, setting: "strategy.x", ...o,
});
const data: StrategiesResp = {
  strategies: [strat({ key: "noise", name: "NOISE", setting: "strategy.noise" }), strat({ key: "gala_pa", name: "GALA PRICE ACTION", setting: "strategy.gala_pa", enabled: true })],
  noise_warmup: { sessions: 10, needed: 10, ready: true }, ai_ledger: [], markets: {},
};
afterEach(() => vi.restoreAllMocks());

test("D199 client view: lesser strategies hidden, an ON one is still named", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify(data)));
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><StrategyButtons /></QueryClientProvider>);
  expect(await screen.findByTestId("lesser-on-locked")).toHaveTextContent(/GALA PRICE ACTION ON/);
  expect(screen.queryByTestId("lesser-strategies")).toBeNull();
});

test("D199: Backtest tab is developer only", () => {
  const nav = [{ to: "/today" }, { to: "/backtest" }];
  expect(visibleNav(nav, false).map((n) => n.to)).toEqual(["/today"]);
  expect(visibleNav(nav, true).map((n) => n.to)).toEqual(["/today", "/backtest"]);
});
