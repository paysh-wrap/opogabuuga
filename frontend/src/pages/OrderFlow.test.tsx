import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import OrderFlow from "./OrderFlow";
import { casperSummary, fmtVol, footprintWindow, profileWidths, signed, lossStepsText, sizesText, snapSignals, type FlowBar, type OrderFlowData } from "../lib/orderflow";

vi.mock("lightweight-charts", () => {
  const series = { setData: vi.fn(), createPriceLine: vi.fn(), setMarkers: vi.fn(), priceScale: () => ({ applyOptions: vi.fn() }) };
  const chart = {
    addCandlestickSeries: () => series, addHistogramSeries: () => series, addLineSeries: () => series,
    timeScale: () => ({ fitContent: vi.fn(), subscribeVisibleLogicalRangeChange: vi.fn(), setVisibleLogicalRange: vi.fn() }),
    applyOptions: vi.fn(), remove: vi.fn(),
  };
  return { createChart: () => chart, ColorType: { Solid: "solid" }, LineStyle: { Solid: 0, Dotted: 1, Dashed: 2 } };
});

const bar = (t: number, c: string, delta: string, cvd: string, levels: FlowBar["levels"]): FlowBar =>
  ({ time_ms: t, o: "100", h: "102", l: "100", c, v: "30", delta, cvd, zone: "premium", source: "estimated", levels });

const DATA: OrderFlowData = {
  symbol: "MNQ", symbols: ["MNQ", "MGC"], source: "estimated", estimated: true, note: "ESTIMATED from bars — not true order flow",
  method: "close location", tick: "0.25", row_size: "1.00", sessions: ["2026-11-04", "2026-11-05"], session: "2026-11-05",
  bars: [bar(60_000, "101", "5", "5", [{ p: "100.00", bid: "5", ask: "10" }, { p: "101.00", bid: "5", ask: "10" }]),
    bar(120_000, "102", "-3", "2", [{ p: "101.00", bid: "8", ask: "5" }, { p: "102.00", bid: "8", ask: "5" }])],
  profile: { rows: [{ p: "100.00", v: "15" }, { p: "101.00", v: "28" }, { p: "102.00", v: "13" }], poc: "101.00", vah: "102.00", val: "100.00", hvn: [], lvn: [] },
  prior: { session: "2026-11-04", rows: [], poc: "98.00", vah: "99.00", val: "97.00", hvn: [], lvn: [] },
  round_levels: ["100"], signals: [{ time_ms: 130_000, kind: "ABSORPTION", label: "Absorption", direction: "LONG",
    ar: { env: "EXPANSION", location_zone: "F0788", fib: "0.79", value_side: "BELOW_VAL", path_zone: "AVR", path_side: "BELOW", delta_source: "real", confirm_time: 70_000 } }],
  ar: { enabled: false, paper_only: false, verified: false, layers: [
    { key: "ENVIRONMENT", on: true, rule: "trade only in EXPANSION / ROTATION" }, { key: "LOCATION", on: true, rule: "fib" },
    { key: "PATH", on: false, rule: "Asia" }, { key: "CONFIRMATION", on: true, rule: "absorption" }],
    casper: [{ key: "PRICE_CONFIRMS", on: true, rule: "close away from the trapped side" }, { key: "CVD", on: false, rule: "CVD moves with the trade" }] },
  skips: [{ time_ms: 125_000, direction: "SHORT", code: "OF_COMPRESSION", layer: "ENVIRONMENT", label: "Environment: compression", detail: null,
    ar: { env: "COMPRESSION", location_zone: null, fib: null, value_side: null, path_zone: null, path_side: null, delta_source: "est", confirm_time: null } }],
};

function wrap(data: unknown) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify(data)));
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><OrderFlow /></MemoryRouter></QueryClientProvider>);
}
afterEach(() => vi.restoreAllMocks());

test("Order Flow page labels every panel ESTIMATED, shows summary, profile and alerts", async () => {
  wrap(DATA);
  expect(await screen.findByTestId("of-summary")).toHaveTextContent("▲ +2");
  expect(screen.getAllByTestId("estimated-badge").length).toBeGreaterThanOrEqual(4);
  expect(screen.getAllByTestId("estimated-badge")[0]).toHaveTextContent("ESTIMATED from bars — not true order flow");
  expect(screen.getByTestId("of-zone")).toHaveTextContent("PREMIUM");
  expect(screen.getByTestId("of-profile")).toHaveTextContent("POC");
  expect(screen.getByTestId("of-signals")).toHaveTextContent("▲ LONG · Absorption · EXPANSION · F0788 BELOW_VAL · AVR below Asia · delta real");
  // D101: four AR layers, UNVERIFIED label, refused alerts with reason codes
  expect(screen.getByTestId("of-unverified")).toHaveTextContent("UNVERIFIED");
  expect(screen.getByTestId("of-ar")).toHaveTextContent("3. PATH");
  expect(screen.getByTestId("of-ar")).toHaveTextContent("OFF (plan file switch)");
  expect(screen.getByTestId("of-skips")).toHaveTextContent("▼ SHORT · ENVIRONMENT · OF_COMPRESSION");
  expect(screen.getByTestId("of-skips")).toHaveTextContent("COMPRESSION · — · — · delta est");
  // D108: Casper refinements as an extra layer list
  expect(screen.getByTestId("of-casper")).toHaveTextContent("Casper refinements (1 of 2 ON)");
  expect(screen.getByTestId("of-casper")).toHaveTextContent("PRICE_CONFIRMS");
  expect(screen.getByTestId("of-casper")).toHaveTextContent("OFF (plan file switch)");
  expect(casperSummary(undefined)).toBe("none configured");
  expect(screen.getByTestId("of-footprint")).toBeInTheDocument();
  expect(document.title).toBe("Sabali's P.F · Order Flow");
});

test("Order Flow page shows an empty state without bars (no mock data)", async () => {
  wrap({ ...DATA, bars: [], profile: null, prior: null, signals: [], sessions: [], session: null });
  expect(await screen.findByTestId("of-empty")).toHaveTextContent("No recorded 1-minute bars for MNQ");
});

test("D253: real TradingView footprint is labelled REAL, live state and sizes shown", async () => {
  const real = { ...DATA, source: "tick", estimated: false, tf_min: 5, note: "REAL footprint from TradingView (CME volume), 5-minute bars",
    real: { bars: 2, total: 2, last_ms: 130_000, closed: false, live: true },
    ar: { ...DATA.ar!, sizes: { contracts: 2, max_loss_usd: "150", a_plus: { contracts: 3, max_loss_usd: "225" } } } };
  wrap(real);
  expect(await screen.findByTestId("of-live")).toHaveTextContent("● LIVE");
  expect(screen.getByTestId("of-live")).toHaveTextContent("bar still forming");
  expect(screen.queryByTestId("estimated-badge")).toBeNull();
  expect(screen.getAllByTestId("real-badge")[0]).toHaveTextContent("REAL footprint from TradingView");
  expect(screen.getByTestId("of-sizes")).toHaveTextContent("2 micros, max loss $150 · A+ setup 3 micros, max loss $225");
  expect(screen.getByTestId("of-summary")).toHaveTextContent("2 5-min bars");
});

test("D253: an old footprint is shown as NOT LIVE, none at all says what is missing", async () => {
  wrap({ ...DATA, source: "mixed", tf_min: 5, note: "REAL footprint on 1 of 2 bars, the rest ESTIMATED", real: { bars: 1, total: 2, last_ms: 130_000, closed: true, live: false } });
  expect(await screen.findByTestId("of-live")).toHaveTextContent("○ NOT LIVE");
  expect(screen.getAllByTestId("estimated-badge")[0]).toHaveTextContent("1 of 2 bars");
  expect(sizesText(undefined)).toBe("");
  const full = { contracts: 2, max_loss_usd: "175", a_plus: null, london: { symbols: ["MGC", "MNQ"], window: ["03:00", "09:30"] as [string, string] }, fast: { on: false, contracts: 10, max_loss_usd: "350", a_plus_max_loss_usd: "450" }, loss_step_usd: "1100", stop_cushion_usd: "500" };
  expect(sizesText(full)).toBe("2 micros, max loss $175 · London 03:00–09:30 ET (MGC + MNQ)");
  expect(sizesText({ ...full, fast: { ...full.fast, on: true } })).toContain("FAST on evaluation accounts: 10 micros, max loss $350, A+ $450");
  expect(lossStepsText(full)).toBe("Size drops by a third after each full $1,100 lost, nothing in between; no new trade with less than $500 left.");
  expect(lossStepsText({ ...full, loss_step_usd: null })).toBe("");
  expect(sizesText({ contracts: 1, max_loss_usd: "50", a_plus: null })).toBe("1 micro, max loss $50");
});

test("pure helpers", () => {
  expect(snapSignals(DATA.bars, DATA.signals)[0]!.bar_ms).toBe(120_000);
  expect(snapSignals(DATA.bars, [{ ...DATA.signals[0]!, time_ms: 1 }])).toEqual([]);
  const w = footprintWindow(DATA.bars, 1, 1);
  expect(w.bars).toHaveLength(1);
  expect(w.rows).toEqual([102, 101]);
  expect(footprintWindow([], 5, 1).rows).toEqual([]);
  expect(footprintWindow([bar(1, "1", "0", "0", [])], 5, 1).rows).toEqual([]);
  expect(profileWidths(DATA.profile).map((r) => r.pct)).toEqual([46, 100, 54]);
  expect(profileWidths(null)).toEqual([]);
  expect([fmtVol("2500"), fmtVol("12.5"), fmtVol("2.5"), fmtVol("4")]).toEqual(["2.5k", "13", "2.5", "4"]);
  expect([signed("0"), signed("-3"), signed("4")]).toEqual(["0", "▼ −3", "▲ +4"]);
});

test("D109: TradingAgents advisor panel + TradingView indicator guide (webhook URL, no secret)", async () => {
  const conns = { connections: [{ id: "ngrok", status: "connected", hints: {}, tunnel: { mode: "ngrok", public_url: "https://me.ngrok.app", permanent: true, error: "" } }], indicators: [], summary: { connected: 1, total: 1, required_ready: true }, master_key_set: true };
  const ta = { enabled: true, setting: "strategy.order_flow_cfg.ta_advisor", blocks: false, at: "02:00", advisory: true, session: "2026-11-05",
    advice: { code: "OF_TA_ADVICE", symbol: "MNQ", proxy: "QQQ", side: "SHORT", raw: "SELL", confidence: 55, at: "2026-11-05T07:00:00+00:00" } };
  const calls: string[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const u = String(input);
    calls.push(`${init?.method ?? "GET"} ${u}`);
    if (u.startsWith("/api/connections")) return new Response(JSON.stringify(conns));
    if (u.startsWith("/api/webhook/status")) return new Response(JSON.stringify({ path: "/api/webhook/tradingview", secret_set: true, feeds: [], accepted: {}, rejected: {} }));
    if (u.startsWith("/api/risk/settings")) return new Response(JSON.stringify({ ok: true }));
    return new Response(JSON.stringify({ ...DATA, ta_advisor: ta }));
  });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><OrderFlow /></MemoryRouter></QueryClientProvider>);
  expect(await screen.findByTestId("of-ta-advice")).toHaveTextContent("▼ SHORT · confidence 55%");
  expect(screen.getByTestId("of-ta-advisor")).toHaveTextContent("advisory");
  expect(screen.getByTestId("of-ta-advisor")).toHaveTextContent("02:00 ET");
  expect(await screen.findByText("https://me.ngrok.app/api/webhook/tradingview")).toBeInTheDocument();
  const g = screen.getByTestId("of-guide");
  for (const t of ["Pine Editor", "Add to chart", "MNQ1!", "Volume footprint", "Premium", "delta_source=est", "CME real-time data", "Any alert() function call", "{{alert message}}", "Open-ended", "per symbol"]) expect(g).toHaveTextContent(t);
  expect(g).toHaveTextContent("shown only on the Connections page");
  expect(screen.getByTestId("of-download")).toHaveAttribute("href", "/api/pine/orderflow");
  fireEvent.click(screen.getByTestId("of-ta-toggle"));
  await waitFor(() => expect(calls.some((c) => c.startsWith("PUT /api/risk/settings"))).toBe(true));
  await act(() => new Promise((r) => setTimeout(r, 30))); // let the saved-toggle refresh settle inside act
});
