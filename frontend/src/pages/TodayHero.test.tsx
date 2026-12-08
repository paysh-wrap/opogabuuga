import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { TodayHero } from "./Today";

const PLAN = {
  session: "2026-12-08", calendar_loaded: true, news: [], news_rules: { no_entry_before_min: 15, flatten_before_min: 2 },
  windows: [], accounts: [{ id: 1, label: "BIG SABALI", stage: "EVAL", armed: true, selected: true }],
  attested_today: true, preflight: { ok: true, failures: [], at: "2026-12-08T11:40:00Z" }, cooldowns: [], eval_pace: [],
};

function dashboard(accounts: unknown[]) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
    new Response(JSON.stringify(String(url) === "/api/dashboard" ? { accounts } : {})));
}
const wrap = (el: React.ReactElement) =>
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>{el}</MemoryRouter></QueryClientProvider>);
afterEach(() => vi.restoreAllMocks());

test("hero: READY only when nothing blocks; signed P&L with ▲/▼; worst cushion and DLL", async () => {
  dashboard([
    { id: 1, label: "BIG SABALI", stage: "EVAL", armed: true, today_pnl: "-125.5", to_mll: "2874.5", dll_left: "1874.5" },
    { id: 2, label: "B", stage: "EVAL", armed: true, today_pnl: "25", to_mll: "1500", dll_left: "2000" },
  ]);
  wrap(<TodayHero plan={PLAN} net={0} />);
  expect(screen.getByTestId("hero-chip")).toHaveTextContent("BLOCKED");  // still loading: never READY on unknown data
  expect(await screen.findByText("▼ −$100.50")).toBeInTheDocument();
  expect(screen.getByTestId("hero-chip")).toHaveTextContent("READY");
  expect(screen.getByTestId("hero-cushion")).toHaveTextContent("$1,500.00");
  expect(screen.getByTestId("hero-dll")).toHaveTextContent("$1,874.50");
});

test("hero: a paused account, a plan error or no armed account shows BLOCKED with the reason", async () => {
  dashboard([
    { id: 1, label: "BIG SABALI", stage: "EVAL", armed: false, paused: "KILL_SWITCH" },
    { id: 2, label: "B", stage: "EVAL", armed: false, plan_error: "missing plan" },
  ]);
  wrap(<TodayHero plan={PLAN} net={0} />);
  const chip = await screen.findByTestId("hero-chip");
  await screen.findByText(/BIG SABALI paused \(KILL_SWITCH\)/);
  expect(chip).toHaveTextContent("BLOCKED");
  expect(screen.getByText(/B: plan error/)).toBeInTheDocument();
  expect(screen.getByText(/no account armed/)).toBeInTheDocument();
});

test("hero: attestation and failed pre-flight are blocking reasons", async () => {
  dashboard([{ id: 1, label: "BIG SABALI", stage: "EVAL", armed: true, today_pnl: "0" }]);
  wrap(<TodayHero plan={{ ...PLAN, attested_today: false, preflight: { ok: false, failures: ["heartbeat_fresh"], at: "x" } }} net={0} />);
  expect(await screen.findByText("attestation needed")).toBeInTheDocument();  // one list item per reason (Assemble list)
  expect(screen.getByText(/pre-flight failed \(heartbeat_fresh\)/)).toBeInTheDocument();
  expect(screen.getByTestId("hero-chip")).toHaveTextContent("BLOCKED");
});
