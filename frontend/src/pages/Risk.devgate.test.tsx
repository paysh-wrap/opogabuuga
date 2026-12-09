import { render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import Risk from "./Risk";

// Client build hides the settings editor and the settings-version history; developer mode shows them (owner request 2026-12-07).
function mock(unlocked: boolean) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
    const u = String(url);
    const j = (o: unknown) => new Response(JSON.stringify(o));
    if (u === "/api/dev/ankhreflect") return j({ unlocked });
    if (u === "/api/risk/settings") return j({ version: 1, settings: { "demo.one": 1 }, validation: { ok: true, errors: [], warnings: [] }, eval_mode_on: false, error: null });
    if (u === "/api/live") return j({ live: false, toggle_on: false, phrase: "GO LIVE", checklist: [] });
    if (u === "/api/plans") return j({ current: "p", plans: [{ id: "p", title: "T" }] });
    if (u === "/api/dashboard") return j({ accounts: [] });
    if (u === "/api/risk/low-risk") return j({ enabled: false, max_losses_per_day: 2, max_trades_per_day: 3 });
    if (u === "/api/risk/eval-mode") return j({ enabled: false });
    if (u === "/api/risk/fast-eval") return j({ enabled: false, has_eval_accounts: false, confirm_phrase: "", verify: [], accounts: [], config: {
      ladder: { enabled: false, steps: [], max_contracts: 0 }, harvest: { enabled: false, day_stop_pct_of_target: "0" },
      early: { enabled: false, first_trades: 0, until_profit_frac: null, cushion_frac: "0", risk_pct: null, extra_contracts: 0 },
      quality_day: { enabled: false, mode: "prev_day", trailing_days: 0 } } });
    if (u === "/api/risk/versions") return j({ versions: [] });
    if (u.startsWith("/api/rules")) return j({ rules: { eval: { drawdown_type: "EOD", daily_loss_limit: "600", consistency_max_day_pct: "40", profit_target: "1250", max_loss_limit: "24000" }, internal: { day_lockin_r: "2", kill_switch_mll_distance: "50", pause_below_risk_base: "500" } }, verify_paths: [], verified_paths: [], firm_version: 1 });
    if (u.startsWith("/api/logs")) return j({ logs: [] });
    return j({});
  });
}
function wrap() {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Risk /></MemoryRouter></QueryClientProvider>);
}
afterEach(() => vi.restoreAllMocks());

test("client view hides the settings editor and version history", async () => {
  mock(false);
  wrap();
  expect(await screen.findByText("Risk management")).toBeInTheDocument();
  expect(screen.queryByTestId("risk-save")).toBeNull();
  expect(screen.queryByTestId("versions")).toBeNull();
});

test("developer mode shows the settings editor and version history", async () => {
  mock(true);
  wrap();
  await waitFor(() => expect(screen.getByTestId("risk-save")).toBeInTheDocument());
  expect(screen.getByTestId("versions")).toBeInTheDocument();
});
