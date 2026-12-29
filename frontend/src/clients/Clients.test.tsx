import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { visibleNav } from "../lib/developer";
import Clients from "./Clients";
import { makeSample } from "./sample";

let qc: QueryClient;
type Reply = [number, unknown];
function start(reply: (method: string, path: string, body: string) => Reply) {
  const calls: { method: string; path: string; body: string }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (u, init) => {
    const c = { method: init?.method ?? "GET", path: String(u), body: String(init?.body ?? "") };
    calls.push(c);
    const [status, body] = reply(c.method, c.path, c.body);
    return new Response(JSON.stringify(body), { status });
  });
  qc = new QueryClient();
  render(<QueryClientProvider client={qc}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Clients /></MemoryRouter></QueryClientProvider>);
  return calls;
}
const off: Reply = [502, { detail: "off" }];
const tab = (name: RegExp) => userEvent.click(within(screen.getByRole("navigation", { name: "Clients sections" })).getByRole("button", { name }));
beforeEach(() => { vi.spyOn(window, "confirm").mockReturnValue(true); });
afterEach(() => vi.restoreAllMocks());

test("the tab is developer only", () => {
  const nav = [{ to: "/today" }, { to: "/clients" }];
  expect(visibleNav(nav, false)).toEqual([{ to: "/today" }]);
  expect(visibleNav(nav, true)).toHaveLength(2);
});

test("no server: sample clients, and buttons never reach a server", async () => {
  const calls = start(() => off);
  expect(await screen.findByTestId("preview-note")).toHaveTextContent("nothing is saved or sent");
  const ann = () => within(screen.getByTestId("client-1"));
  await userEvent.click(ann().getByRole("switch", { name: "Gets new trades" }));
  expect(ann().getByText("PAUSED")).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Client name"), "Dee");
  await userEvent.click(screen.getByRole("button", { name: "Issue key" }));
  expect(screen.getByTestId("issued-key")).toHaveTextContent(/Key for DeeSAMPLE-/);
  await userEvent.click(screen.getByRole("switch", { name: "All clients get new trades" }));
  expect(screen.getByText(/All clients are PAUSED/)).toBeInTheDocument();
  expect(calls.every((c) => c.method === "GET")).toBe(true);
});

test("every section opens in the preview", async () => {
  start(() => off);
  await screen.findByTestId("preview-note");
  await tab(/Payments/); await userEvent.click(screen.getAllByRole("button", { name: "Confirm payment" })[0]!);
  expect(screen.getByText(/check and confirm \(1\)/)).toBeInTheDocument();
  await tab(/Referrals/); await userEvent.click(screen.getByRole("button", { name: "Pay by Stripe" }));
  expect(screen.getByText("Pay today (1)")).toBeInTheDocument();
  await tab(/Strategies/); await userEvent.click(within(screen.getByTestId("feed-NOISE")).getByRole("button", { name: "Publish to clients" }));
  expect(screen.getByText("NOISE: version 4 is live for clients.")).toBeInTheDocument();
  await tab(/Order flow/); await userEvent.click(screen.getByRole("switch"  , { name: /Order flow trades/ }));
  expect(screen.getByRole("alert")).toHaveTextContent("Not switched on");
  await tab(/Settings/); expect(screen.getByLabelText("Cashtag")).toHaveValue("$YourCashtag");
  await tab(/Client app/); expect(screen.getByAltText("Client app: Dashboard")).toBeInTheDocument();
});

test("with a server: password first, then real data and real buttons", async () => {
  let open = false;
  const d = { ...makeSample().d, csrf: "tok" };
  const calls = start((m, p) => {
    if (p.endsWith("/login")) { open = true; return [200, { message: "" }]; }
    if (!open) return [401, { detail: "login" }];
    return m === "GET" ? [200, d] : [200, { message: "" }];
  });
  await userEvent.type(await screen.findByLabelText(/Clients page password/), "pw");
  await userEvent.click(screen.getByRole("button", { name: "Open" }));
  const ann = within(await screen.findByTestId("client-1"));
  expect(screen.queryByTestId("preview-note")).toBeNull();
  await userEvent.click(ann.getByRole("button", { name: "Cancel key" }));
  expect(window.confirm).toHaveBeenCalled();
  expect(calls.find((c) => c.path === "/api/beast/keys/1/cancel")?.body).toBe("confirm=yes&csrf=tok");
});

test("saying no to the question does nothing", async () => {
  vi.mocked(window.confirm).mockReturnValue(false);
  const calls = start((m) => (m === "GET" ? [200, makeSample().d] : [200, {}]));
  await userEvent.click(within(await screen.findByTestId("client-1")).getByRole("button", { name: "Cancel key" }));
  expect(calls.some((c) => c.method === "POST")).toBe(false);
});

test("a server that times out is an error, never sample data", async () => {
  start(() => [504, { detail: "did not answer" }]);
  expect(await screen.findByRole("alert")).toHaveTextContent("did not answer");
  expect(screen.queryByTestId("preview-note")).toBeNull();
});

test("checking for the server again never rebuilds the page or loses what was typed", async () => {
  const calls = start(() => off);
  await screen.findByTestId("preview-note");
  const name = screen.getByLabelText("Client name");
  await userEvent.type(name, "half typed");
  let gone = false;
  const watch = new MutationObserver(() => { gone ||= !name.isConnected; });
  watch.observe(document.body, { childList: true, subtree: true });
  await act(async () => { await qc.refetchQueries({ queryKey: ["beast"] }); await qc.refetchQueries({ queryKey: ["beast"] }); });
  watch.disconnect();
  expect(calls.length).toBe(3);
  expect(gone).toBe(false);
  expect(screen.getByLabelText("Client name")).toBe(name);
  expect(name).toHaveValue("half typed");
});

test("a server that stops keeps your real clients on screen, never sample ones", async () => {
  let up = true;
  start(() => (up ? [200, { ...makeSample().d, order_flow: { on: true, checks: [], testers: [] } }] : off));
  const row = await screen.findByTestId("client-1");
  up = false;
  await act(async () => { await qc.refetchQueries({ queryKey: ["beast"] }); });
  expect(await screen.findByRole("alert")).toHaveTextContent("off");
  expect(row.isConnected).toBe(true);
  expect(screen.queryByTestId("preview-note")).toBeNull();
});

test("Pro: plan, prices, referral pay and a member's own strategy, in the preview", async () => {
  start(() => off);
  await screen.findByTestId("preview-note");
  const carla = () => within(screen.getByTestId("client-3"));
  expect(carla().getByText(/\$150 a month, locked/)).toBeInTheDocument();
  await userEvent.click(carla().getByRole("button", { name: "Move to Pro" }));
  expect(carla().getByText("PRO")).toBeInTheDocument();
  expect(carla().getByText(/\$200 a month, locked/)).toBeInTheDocument();
  await tab(/Referrals/); await userEvent.click(screen.getByRole("button", { name: "$60" }));
  expect(screen.getByRole("button", { name: "$60 ✓" })).toBeInTheDocument();
  await tab(/Settings/); const pro = screen.getByLabelText(/Pro, \$ a month/);
  await userEvent.clear(pro); await userEvent.type(pro, "250"); await userEvent.click(screen.getByRole("button", { name: "Save prices" }));
  expect(screen.getByLabelText(/Pro, \$ a month/)).toHaveValue(250);
  await tab(/Pro strategies \(1\)/);
  const mine = (id: number) => within(screen.getByTestId(`personal-${id}`));
  await userEvent.click(mine(2).getByRole("button", { name: "Start building" }));
  await userEvent.click(mine(2).getByRole("button", { name: "Test on Sim101" }));
  expect(mine(2).getByRole("button", { name: "Go live" })).toBeDisabled(); // no test trades yet
  await userEvent.click(mine(1).getByRole("button", { name: "Go live" }));
  expect(mine(1).getByText("Live")).toBeInTheDocument();
});

test("with a server: Pro buttons send what the client server expects", async () => {
  const calls = start((m) => (m === "GET" ? [200, { ...makeSample().d, csrf: "tok" }] : [200, { message: "" }]));
  await userEvent.click(within(await screen.findByTestId("client-3")).getByRole("button", { name: "Move to Pro" }));
  await tab(/Referrals/); await userEvent.click(await screen.findByRole("button", { name: "$45" }));
  await tab(/Pro strategies/); await userEvent.click(within(screen.getByTestId("personal-1")).getByRole("button", { name: "Go live" }));
  const sent = Object.fromEntries(calls.filter((c) => c.method === "POST").map((c) => [c.path, c.body]));
  expect(sent["/api/beast/keys/3/plan"]).toBe("pro=1&csrf=tok");
  expect(sent["/api/beast/ref_rate"]).toBe("dollars=45&csrf=tok");
  expect(sent["/api/beast/personal/1/status"]).toBe("status=live&note=Test+trades+start+at+the+next+open.&csrf=tok");
});

test("an older client server without Pro still works", async () => {
  const old = Object.fromEntries(Object.entries(makeSample().d).filter(([k]) => !["business", "personal", "alerts"].includes(k)));
  start(() => [200, { ...old, order_flow: { on: true, checks: [], testers: [] } }]);
  await screen.findByTestId("client-1");
  expect(screen.queryByRole("button", { name: /Move to/ })).toBeNull();
  await tab(/Referrals/); await tab(/Settings/); expect(screen.queryByText("Seats and prices")).toBeNull();
  await tab(/Pro strategies/); expect(screen.getByText(/older version/)).toBeInTheDocument();
});
