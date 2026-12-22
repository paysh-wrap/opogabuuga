import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { visibleNav } from "../lib/developer";
import Clients from "./Clients";
import { makeSample } from "./sample";

type Reply = [number, unknown];
function start(reply: (method: string, path: string, body: string) => Reply) {
  const calls: { method: string; path: string; body: string }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (u, init) => {
    const c = { method: init?.method ?? "GET", path: String(u), body: String(init?.body ?? "") };
    calls.push(c);
    const [status, body] = reply(c.method, c.path, c.body);
    return new Response(JSON.stringify(body), { status });
  });
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Clients /></MemoryRouter></QueryClientProvider>);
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
