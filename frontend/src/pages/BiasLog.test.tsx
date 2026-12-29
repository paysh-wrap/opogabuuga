import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import Today from "./Today";

// newest first, as the API returns them: 3 runs of QQQ and 2 of GLD
const decisions = [
  { proxy: "QQQ", raw: "ERROR", mapped: "NO_TRADE", reasoning: "Qwen rejected the key (HTTP 401)\nmore detail" },
  { proxy: "GLD", raw: "ERROR", mapped: "NO_TRADE", reasoning: "newest gld" },
  { proxy: "QQQ", raw: "ERROR", mapped: "NO_TRADE", reasoning: "older qqq 1" },
  { proxy: "GLD", raw: "ERROR", mapped: "NO_TRADE", reasoning: "older gld" },
  { proxy: "QQQ", raw: "ERROR", mapped: "NO_TRADE", reasoning: "older qqq 2" },
];

test("Bias today shows only the latest run per market; the rest is in a closed 'Show full log' drop-down", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
    const u = String(url);
    const j = (o: unknown) => new Response(JSON.stringify(o));
    if (u === "/api/bias") return j({ decisions });
    if (u === "/api/today") return j({ signals: [], trades: [] });
    if (u === "/api/today/plan") return j({ session: "2026-11-05", calendar_loaded: true,
      news: [{ at: "2026-11-05T13:30:00+00:00", title: "CPI", no_entry_from: "2026-11-05T13:15:00+00:00", no_entry_until: "2026-11-05T13:45:00+00:00", flatten_at: "2026-11-05T13:28:00+00:00" }],
      news_rules: { no_entry_before_min: 15, flatten_before_min: 2 }, windows: [{ symbol: "MNQ", label: "Trading hours", windows: [["06:45", "09:30"]] }],
      accounts: [{ id: 1, label: "E1", stage: "EVAL", armed: true, selected: true }], attested_today: true, preflight: { ok: true, at: "2026-11-05T11:40:00+00:00", checks: {}, failures: [] }, cooldowns: [],
      eval_pace: [{ id: 1, label: "E1", profit: "100", target: "1250", profitable_days: 1, min_profitable_days: 3, sessions_used: 2, target_sessions: 10, max_sessions: 20 }] });
    if (u === "/api/signals/skips") return j({ date: "2026-11-05", counts: {}, avg_20: {}, sessions_in_avg: 0 });
    if (u === "/api/automation/preflight") return j({ ok: true, checks: {}, failures: [] });
    if (u === "/api/attestation") return j({ attested_today: true });
    if (u === "/api/dashboard") return j({ session: "2026-12-10", mode: "OFF", bias: {}, accounts: [] });
    return j({ decisions: [], events: [], loaded: true, error: null, markets: [], accounts: [], windows: [], news: [], eval_pace: [], cooldowns: [] });
  });
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Today /></MemoryRouter></QueryClientProvider>);
  const log = await screen.findByTestId("bias-full-log");
  expect(screen.getAllByTestId(/^bias-(QQQ|GLD)$/)).toHaveLength(2);
  expect((log as HTMLDetailsElement).open).toBe(false);
  // the failure reason is visible on the card itself (first line only)
  expect(screen.getByTestId("bias-why-QQQ").textContent).toBe("Why: Qwen rejected the key (HTTP 401)");
  expect(within(log).getByText(/Show full log \(5 runs today\)/)).toBeTruthy();
  expect(within(log).getAllByText(/ERROR/)).toHaveLength(5);
});
