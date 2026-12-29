import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import TaMgcCard from "./TaMgcCard";
import type { StrategiesResp, TaMgcResp } from "./StrategyButtons";

function show(t: TaMgcResp) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify({ strategies: [], noise_warmup: { sessions: 0, needed: 10, ready: false }, ai_ledger: [], markets: {}, ta_mgc: t } as StrategiesResp)));
  render(<QueryClientProvider client={new QueryClient()}><TaMgcCard /></QueryClientProvider>);
}

test("shows the research setup and the decision per market", async () => {
  show({
    enabled: true, connected: true, message: null,
    markets: [{ symbol: "MNQ",
      research: { day: "2026-11-10", label: "LONG 72", setup: { side: "LONG", confidence: 72, entry_low: 2700, entry_high: 2702, invalidation: 2690, target: 2724, valid_until: "09:00", reasons: ["DXY falling"] }, error: "", report: "x" },
      decision: { day: "2026-11-10", status: "PASS", code: "TAKEN", direction: "LONG", below_preferred_2r: true },
    }],
  });
  expect(await screen.findByTestId("ta-setup-MNQ")).toHaveTextContent("LONG (72%) · zone 2700–2702 · invalidation 2690 · target 2724 · valid until 09:00 ET");
  expect(screen.getByTestId("ta-decision-MNQ")).toHaveTextContent("TRADE LONG · TAKEN · below preferred 2R");
  expect(screen.queryByTestId("ta-mgc-key")).toBeNull();
});

test("no key: says AI key not connected", async () => {
  show({ enabled: true, connected: false, message: "AI key not connected", markets: [] });
  expect(await screen.findByTestId("ta-mgc-key")).toHaveTextContent("AI key not connected");
});
