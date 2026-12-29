import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import Dashboard from "./Dashboard";

const acct = (id: number, x: object = {}) => ({ id, label: `Acct ${id}`, stage: "FUNDED", paper: true, armed: true, paused: null, balance: "25000", open_pnl: "0",
  today_pnl: "100", mll: "24000", to_mll: "800", max_loss: "1000", kill_at: "50", dll_left: "300", dll_limit: "600", trades_today: 1, ...x });
function show(accounts: object[], over: Record<string, () => Response> = {}) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
    const u = String(url);
    if (over[u]) return over[u]!();
    if (u === "/api/dashboard") return new Response(JSON.stringify({ session: "s", mode: "OFF", bias: {}, accounts }));
    return new Response("{}");
  });
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Dashboard /></MemoryRouter></QueryClientProvider>);
}
afterEach(() => vi.restoreAllMocks());

test("opens the account with least room; choosing another card switches the details; no canvas without 3D", async () => {
  show([acct(1), acct(2, { to_mll: "300" })]);
  expect(await screen.findByTestId("tower-2")).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByTestId("dash-2")).toBeInTheDocument();
  fireEvent.click(screen.getByTestId("tower-1"));
  expect(screen.getByTestId("dash-1")).toBeInTheDocument();
  expect(screen.queryByTestId("dash-2")).toBeNull();
  expect(screen.getByTestId("vault-pnl")).toHaveTextContent("▲ +$200.00");
  expect(screen.queryByTestId("vault-canvas")).toBeNull();
});
test("broker offline: unknown values are dashes, not zero, and it is listed under Needs you", async () => {
  show([{ id: 1, label: "A", stage: "EVAL", paper: true, armed: true, paused: null, error: "broker not connected" }]);
  expect(await screen.findByTestId("tower-1")).toHaveTextContent(/No data.*today —.*Drawdown room—.*Daily loss left—/);
  expect(screen.getByTestId("vault-pnl")).toHaveTextContent("—");
  expect(screen.getByTestId("need-error-1")).toHaveTextContent("broker not connected");
});
test("Needs you never says all clear when a source fails", async () => {
  show([acct(1)], { "/api/automation": () => new Response("{}", { status: 500 }) });
  await waitFor(() => expect(screen.getByTestId("needs-you")).toHaveTextContent("Could not check approvals"));
  expect(screen.getByTestId("needs-you")).not.toHaveTextContent("Nothing right now");
});
test("no accounts: tells the owner where to add one", async () => {
  show([]);
  expect(await screen.findByRole("link", { name: "Add one on Automation" })).toHaveAttribute("href", "/automation");
});
