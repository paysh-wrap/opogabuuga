import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { UpdateGate } from "./UpdatePanel";

// A5: after login, a desktop build with a newer desktop-latest is walled until it installs; blocked / non-desktop / up-to-date are let through.
function mockUpdates(u: { desktop: boolean; available: boolean; blocked?: string | null; failed?: string | null; log?: string[]; channel?: string; commit?: string }) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
    const j = (o: unknown) => new Response(JSON.stringify(o));
    if (String(url).startsWith("/api/updates"))
      return j({ version: { commit: "aaaaaaa", built_at: "2026-01-01T00:00:00Z", ...(u.channel ? { channel: u.channel } : {}) }, desktop: u.desktop, token_set: true,
        last_check: { available: u.available, commit: u.commit ?? "bbbbbbb", error: "" }, failed_update: u.failed ?? null, failed_log: u.log ?? [], blocked: u.blocked ?? null });
    return j({});
  });
}
function wrap() {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>
    <UpdateGate><p>APP BODY</p></UpdateGate></MemoryRouter></QueryClientProvider>);
}
afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); });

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

test("the wall shows why the last install rolled back", async () => {
  mockUpdates({ desktop: true, available: true, failed: "Update failed - files in use", log: ["_internal busy, retrying"] });
  wrap();
  const f = await screen.findByTestId("update-gate-failed");
  expect(f).toHaveTextContent("files in use");
  expect(f).toHaveTextContent("_internal busy, retrying");
  expect(f).toHaveTextContent("Close NinjaTrader");
});

test("D264: Later opens the app, holds on the next page, and a newer version asks again", async () => {
  mockUpdates({ desktop: true, available: true });
  wrap();
  await userEvent.click(await screen.findByTestId("update-gate-later"));
  expect(screen.getByText("APP BODY")).toBeInTheDocument();
  cleanup();
  wrap();
  expect(await screen.findByText("APP BODY")).toBeInTheDocument();
  cleanup();
  mockUpdates({ desktop: true, available: true, commit: "ccccccc" });
  wrap();
  expect(await screen.findByTestId("update-gate")).toHaveTextContent("ccccccc");
});

test("D264: the members' app has no Later button and stays forced", async () => {
  sessionStorage.setItem("update-later", "bbbbbbb");
  mockUpdates({ desktop: true, available: true, channel: "client" });
  wrap();
  expect(await screen.findByTestId("update-gate")).toHaveTextContent("Update required");
  expect(screen.queryByTestId("update-gate-later")).toBeNull();
  expect(screen.queryByText("APP BODY")).toBeNull();
});
