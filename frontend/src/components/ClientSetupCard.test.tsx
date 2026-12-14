import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import ClientSetupCard from "./ClientSetupCard";
import { captureHelper } from "../lib/clientHelper";

const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { "content-type": "application/json" } });
const SECRET = "S".repeat(48);
const WS = "wss://srv.example/api/ankh/ws";

beforeEach(() => sessionStorage.clear());
afterEach(() => vi.restoreAllMocks());

function setup(withHelper = true) {
  if (withHelper) captureHelper({ hash: "#ankh=5123.abcdefghijklmnopqrst", pathname: "/", search: "" } as Location);
  const calls: { url: string; body?: string; headers?: Headers }[] = [];
  let polls = 0;
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    calls.push({ url, body: init?.body as string | undefined, headers: new Headers(init?.headers) });
    if (url.endsWith("/api/client-setup/unlock")) {
      return JSON.parse(String(init?.body)).password === "right" ? json({ token: "T1" }) : json({ detail: "wrong client setup pass" }, 403);
    }
    if (url.endsWith("/api/client-setup/pair")) return json({ client: "c1", secret: SECRET, server_url: WS });
    if (url.endsWith("/api/client-setup/status")) return json({ server_url: WS, connected: false });
    if (url.endsWith("/api/client-setup/lock")) return json({ locked: true });
    if (url === "http://127.0.0.1:5123/setup") return json({ started: true });
    if (url === "http://127.0.0.1:5123/status") {
      polls += 1;
      return json({ state: polls < 2 ? "idle" : "pass", steps: [{ n: "1", name: "install", state: "PASS", message: "ok" }], last_lines: ["token=••••"], result: "all good" });
    }
    return json({});
  });
  render(<QueryClientProvider client={new QueryClient()}><ClientSetupCard /></QueryClientProvider>);
  return calls;
}

test("hidden unless opened from the client app on this PC", () => {
  setup(false);
  expect(screen.queryByTestId("client-setup")).toBeNull();
});

test("wrong pass refused; right pass shows only this card's steps", async () => {
  setup();
  fireEvent.change(await screen.findByLabelText("Client setup pass"), { target: { value: "nope" } });
  fireEvent.click(screen.getByText("Unlock"));
  await screen.findByText("wrong client setup pass");
  fireEvent.change(screen.getByLabelText("Client setup pass"), { target: { value: "right" } });
  fireEvent.click(screen.getByText("Unlock"));
  expect((await screen.findByTestId("client-setup-howto")).textContent).toMatch(/Copy server address.*Copy pairing secret/);
  expect(sessionStorage.getItem("pt_dev")).toBeNull(); // never developer mode
});

test("install sends the secret only to the local helper; copy buttons copy", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.assign(navigator, { clipboard: { writeText } });
  const calls = setup();
  fireEvent.change(await screen.findByLabelText("Client setup pass"), { target: { value: "right" } });
  fireEvent.click(screen.getByText("Unlock"));
  fireEvent.click(await screen.findByRole("button", { name: "Install & test AnkhReflect on this PC" }));
  const res = await screen.findByTestId("client-setup-result", {}, { timeout: 5000 });
  expect(res.textContent).toMatch(/PASS.*all good/);
  const setupCall = calls.find((c) => c.url === "http://127.0.0.1:5123/setup")!;
  expect(JSON.parse(setupCall.body!)).toEqual({ secret: SECRET, server_url: WS });
  expect(setupCall.headers!.get("x-helper-token")).toBe("abcdefghijklmnopqrst");
  fireEvent.click(screen.getByRole("button", { name: "Copy server address" }));
  await waitFor(() => expect(writeText).toHaveBeenCalledWith(WS));
  fireEvent.click(screen.getByRole("button", { name: "Copy pairing secret" }));
  await waitFor(() => expect(writeText).toHaveBeenCalledWith(SECRET));
  expect(document.body.textContent).not.toContain(SECRET);
});
