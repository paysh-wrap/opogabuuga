import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import Login from "./Login";

function mock(required: boolean, calls: string[] = []) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    const u = String(url);
    calls.push(`${init?.method ?? "GET"} ${u}${init?.body ? " " + String(init.body) : ""}`);
    const j = (o: unknown) => new Response(JSON.stringify(o));
    if (u === "/api/updates/required") return j({ required, commit: "bbbbbbb", blocked: null, desktop: required });
    if (u === "/api/auth/login") return j({ username: "PayDay", csrf: "x" });
    return j({});
  });
}
function wrap() {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><Login /></MemoryRouter></QueryClientProvider>);
}
afterEach(() => vi.restoreAllMocks());

test("A5: login requires a developer password and sends it", async () => {
  const calls: string[] = [];
  mock(false, calls);
  wrap();
  const dev = await screen.findByLabelText("Developer password");
  await userEvent.type(screen.getByLabelText("Password"), "pw");
  await userEvent.type(dev, "devpw");
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await waitFor(() => expect(calls.some((c) => c.startsWith("POST /api/auth/login") && c.includes('"dev_password":"devpw"'))).toBe(true));
});

test("A5: a required update replaces the login form with the install wall", async () => {
  mock(true);
  wrap();
  expect(await screen.findByTestId("login-update-wall")).toBeInTheDocument();
  expect(screen.getByTestId("login-update-install")).toBeInTheDocument();
  expect(screen.queryByLabelText("Developer password")).toBeNull();
});
