import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, test, vi } from "vitest";
import AnkhSetup from "./AnkhSetup";

afterEach(() => vi.restoreAllMocks());

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

function setup(final: "pass" | "fail", startStatus = 200) {
  const calls: { url: string; method?: string }[] = [];
  let polls = 0;
  let started = false;
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    calls.push({ url, method: init?.method });
    if (url.endsWith("/setup/secret")) return json({ secret: "S".repeat(48) });
    if (url.endsWith("/api/dev/ankhreflect/setup")) {
      if (startStatus !== 200) return json({ detail: "the one-tap setup only runs on the Windows PC" }, startStatus);
      started = true;
      return json({ started: true });
    }
    if (!started) return json({ state: "idle", steps: [], last_lines: [], result: "", started_at: null, finished_at: null, server_url: "ws://127.0.0.1:8000/api/ankh/ws" });
    polls += 1;
    const running = polls < 2;
    return json({
      state: running ? "running" : final,
      steps: [
        { n: "1", name: "find-nt", state: "PASS", message: "found" },
        { n: "2", name: "self-test", state: running ? "WAIT" : final === "pass" ? "PASS" : "FAIL", message: "sim" },
      ],
      last_lines: ["STEP 1 find-nt PASS found", "token=••••"],
      result: final === "pass" ? "all good" : "self-test failed",
      started_at: "t", finished_at: running ? null : "t2",
    });
  });
  render(<QueryClientProvider client={new QueryClient()}><AnkhSetup /></QueryClientProvider>);
  return calls;
}

test("one click runs, shows per-step badges and a clear PASS", async () => {
  const calls = setup("pass");
  fireEvent.click(await screen.findByText("Install & test AnkhReflect on this PC"));
  await screen.findByText("Installing…");
  const res = await screen.findByTestId("ankh-setup-result", {}, { timeout: 5000 });
  expect(res.textContent).toMatch(/PASS.*installed and working.*all good/);
  expect(screen.getByTestId("ankh-setup-steps").textContent).toMatch(/2\. self-test/);
  expect(calls.filter((c) => c.method === "POST").length).toBe(1);
  expect(screen.getByText("Install & test AnkhReflect on this PC")).not.toBeDisabled();
});

test("failure is shown; diagnostics show redacted lines", async () => {
  setup("fail");
  fireEvent.click(await screen.findByText("Install & test AnkhReflect on this PC"));
  const res = await screen.findByTestId("ankh-setup-result", {}, { timeout: 5000 });
  expect(res.textContent).toMatch(/FAIL.*self-test failed/);
  fireEvent.click(screen.getByText("Copy diagnostics"));
  await waitFor(() => expect(screen.getByTestId("ankh-setup-diag").textContent).toContain("token=••••"));
});

test("server refusal message is shown", async () => {
  setup("pass", 400);
  fireEvent.click(await screen.findByText("Install & test AnkhReflect on this PC"));
  await screen.findByText(/only runs on the Windows PC/);
});

test("after completion the pairing secret is copied to the clipboard (never shown)", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.assign(navigator, { clipboard: { writeText } });
  setup("pass");
  fireEvent.click(await screen.findByText("Install & test AnkhReflect on this PC"));
  await screen.findByTestId("ankh-setup-result", {}, { timeout: 5000 });
  fireEvent.click(screen.getByText("Copy pairing secret"));
  await screen.findByText(/Pairing secret copied/);
  expect(writeText).toHaveBeenCalledWith("S".repeat(48));
  expect(document.body.textContent).not.toContain("S".repeat(48));
});

test("server address is shown and copied with one click", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.assign(navigator, { clipboard: { writeText } });
  setup("pass");
  fireEvent.click(await screen.findByText("Copy server address"));
  await screen.findByText("Server address copied.");
  expect(writeText).toHaveBeenCalledWith("ws://127.0.0.1:8000/api/ankh/ws");
});
