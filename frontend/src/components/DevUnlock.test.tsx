import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, test, vi } from "vitest";
import DevUnlock from "./DevUnlock";

afterEach(() => vi.restoreAllMocks());

function setup(unlocked: boolean, unlockStatus = 200) {
  const calls: { url: string; body?: string }[] = [];
  let state = unlocked;
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    calls.push({ url, body: init?.body as string | undefined });
    if (url.endsWith("/unlock")) {
      if (unlockStatus !== 200) return new Response(JSON.stringify({ detail: "wrong developer password" }), { status: unlockStatus });
      state = true;
    }
    if (url.endsWith("/lock")) state = false;
    if (url.endsWith("/bridge-test"))
      return new Response(JSON.stringify({ account: "Playback101", passed: true, steps: ["PASS 1. account visible", "ALL 1 STEPS PASSED"] }), { status: 200, headers: { "content-type": "application/json" } });
    return new Response(JSON.stringify({ unlocked: state }), { status: 200, headers: { "content-type": "application/json" } });
  });
  render(<QueryClientProvider client={new QueryClient()}><DevUnlock /></QueryClientProvider>);
  return calls;
}

test("locked: password box; correct password unlocks", async () => {
  const calls = setup(false);
  const box = await screen.findByLabelText("Developer password");
  fireEvent.change(box, { target: { value: "pw" } });
  fireEvent.click(screen.getByText("Unlock"));
  await screen.findByText(/Unlocked/);
  expect(calls.some((c) => c.url.endsWith("/api/dev/ankhreflect/unlock") && c.body?.includes("pw"))).toBe(true);
});

test("wrong password shows the error and stays locked", async () => {
  setup(false, 403);
  fireEvent.change(await screen.findByLabelText("Developer password"), { target: { value: "nope" } });
  fireEvent.click(screen.getByText("Unlock"));
  await waitFor(() => expect(screen.getByTestId("dev-unlock").textContent).toMatch(/wrong developer password|unlock failed/));
  expect(screen.queryByText(/Unlocked/)).toBeNull();
});

test("unlocked: one-click lock", async () => {
  setup(true);
  fireEvent.click(await screen.findByText("Lock"));
  await screen.findByLabelText("Developer password");
});

test("unlocked: bridge test sends account + price and shows the result", async () => {
  const calls = setup(true);
  fireEvent.change(await screen.findByLabelText("MNQ price now"), { target: { value: "27000" } });
  fireEvent.click(screen.getByText("Run bridge test"));
  expect((await screen.findByTestId("bridge-result")).textContent).toMatch(/PASS/);
  const c = calls.find((x) => x.url.endsWith("/api/dev/ankhreflect/bridge-test"));
  expect(c?.body).toContain('"account":"Playback101"');
  expect(c?.body).toContain('"ref_price":"27000"');
});
