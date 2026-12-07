import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { UpdateGate } from "./UpdatePanel";

// A5: after login, a desktop build with a newer desktop-latest is walled until it installs; blocked / non-desktop / up-to-date are let through.
function mockUpdates(u: { desktop: boolean; available: boolean; blocked?: string | null }) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
    const j = (o: unknown) => new Response(JSON.stringify(o));
    if (String(url).startsWith("/api/updates"))
      return j({ version: { commit: "aaaaaaa", built_at: "2026-01-01T00:00:00Z" }, desktop: u.desktop, token_set: true,
        last_check: { available: u.available, commit: "bbbbbbb", error: "" }, failed_update: null, blocked: u.blocked ?? null });
    return j({});
  });
}
function wrap() {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>
    <UpdateGate><p>APP BODY</p></UpdateGate></MemoryRouter></QueryClientProvider>);
}
afterEach(() => vi.restoreAllMocks());

test("desktop build with an available update is walled; the app body is hidden", async () => {
  mockUpdates({ desktop: true, available: true });
  wrap();
  expect(await screen.findByTestId("update-gate")).toBeInTheDocument();
  expect(screen.getByTestId("update-gate-install")).toBeInTheDocument();
  expect(screen.queryByText("APP BODY")).toBeNull();
});

test("an available update that is BLOCKED lets the user in to resolve it", async () => {
  mockUpdates({ desktop: true, available: true, blocked: "1 open position(s) — close them before updating" });
  wrap();
  expect(await screen.findByText("APP BODY")).toBeInTheDocument();
  expect(screen.queryByTestId("update-gate")).toBeNull();
});

test("no update available → app body shows", async () => {
  mockUpdates({ desktop: true, available: false });
  wrap();
  expect(await screen.findByText("APP BODY")).toBeInTheDocument();
  expect(screen.queryByTestId("update-gate")).toBeNull();
});

test("a non-desktop (browser) build is never walled", async () => {
  mockUpdates({ desktop: false, available: true });
  wrap();
  expect(await screen.findByText("APP BODY")).toBeInTheDocument();
  expect(screen.queryByTestId("update-gate")).toBeNull();
});
