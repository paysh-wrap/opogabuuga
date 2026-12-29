import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import WhatRunsNow from "./WhatRunsNow";

const wrap = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WhatRunsNow /></QueryClientProvider>);

function serve(routes: Record<string, unknown>) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => new Response(JSON.stringify(routes[String(url)] ?? {})));
}

afterEach(() => vi.restoreAllMocks());

test("shows the strategies, options, automation and accounts that are really on", async () => {
  serve({
    "/api/strategies": {
      strategies: [
        { key: "main", name: "NOISE + CANDACE", enabled: true },
        { key: "gala", name: "GALA PRICE ACTION", enabled: false },
        { key: "mgc", name: "MGC", enabled: true, addon: true, addon_title: "Also trade MGC" },
        { key: "ice", name: "Iceberg", enabled: true, disabled: true },
      ],
      toggles: [
        { key: "fast_pass_100k", title: "100K fast pass (evaluations)", value: true, on_label: "NOISE 3 @ $100 stop" },
        { key: "fast_pass_25k", title: "25K fast pass (evaluations)", value: false, on_label: "NOISE 1" },
      ],
      size_profiles: { active: "high" },
    },
    "/api/automation": { mode: "FULL-AUTO" },
    "/api/live": { live: true },
    "/api/dashboard": { accounts: [{ id: 1, label: "BIG SABALI", stage: "EVAL", paper: false, armed: false, paused: "FLATTEN_FAILED" }] },
  });
  wrap();
  expect(await screen.findByText("NOISE + CANDACE · Also trade MGC")).toBeInTheDocument();
  expect(screen.getByTestId("wrn-options")).toHaveTextContent("100K fast pass (evaluations): NOISE 3 @ $100 stop");
  expect(screen.getByTestId("wrn-options")).not.toHaveTextContent("25K");
  expect(await screen.findByText("FULL-AUTO")).toBeInTheDocument();
  expect(screen.getByTestId("wrn-size")).toHaveTextContent("High risk");
  expect(await screen.findByText(/LIVE allowed/)).toBeInTheDocument();
  expect(await screen.findByText(/Paused: FLATTEN_FAILED/)).toBeInTheDocument();
  expect(screen.getByTestId("wrn-accounts")).toHaveTextContent("BIG SABALI · EVAL · Real · Disarmed");
  expect(screen.queryByText(/Intraday ✓/)).toBeNull();
});

test("no strategy on says nothing will trade", async () => {
  serve({ "/api/strategies": { strategies: [{ key: "main", name: "MAIN", enabled: false }], toggles: [] }, "/api/automation": { mode: "OFF" }, "/api/live": { live: false }, "/api/dashboard": { accounts: [] } });
  wrap();
  expect(await screen.findByText("None — nothing will trade")).toBeInTheDocument();
  expect(await screen.findByText(/PAPER only/)).toBeInTheDocument();
});
