import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ConnectionSpeed from "./ConnectionSpeed";

function show(body: unknown) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify(body)));
  render(<QueryClientProvider client={new QueryClient()}><ConnectionSpeed /></QueryClientProvider>);
}

test("empty window shows 'no samples yet'", async () => {
  show({ warn_ms: 1000, metrics: {} });
  expect(await screen.findByText("no samples yet")).toBeTruthy();
});

test("gold slow badge only when p95 exceeds the configured threshold", async () => {
  show({ warn_ms: 1000, metrics: {
    webhook_ack_ms: { count: 5, p50: 2, p95: 3, max: 4, last: 2 },
    broker_http_ms: { count: 5, p50: 400, p95: 1500, max: 1600, last: 500 } } });
  const slow = await screen.findAllByTestId("slow-badge");
  expect(slow).toHaveLength(1);
  expect(screen.getByTestId("speed-broker_http_ms").textContent).toContain("slow");
  expect(screen.getByTestId("speed-webhook_ack_ms").textContent).not.toContain("slow");
});
