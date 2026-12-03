import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { EvalModePanel, FirmAndSafety } from "./RiskPanels";

const odds = (text: string) => ({ plan: "p", table: "regular", eod_on: true, text, pass_pct: 1, bust_pct: 1, last12_pass_pct: 1, last12_bust_pct: 1 });

function show(body: unknown) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify(body)));
  render(<QueryClientProvider client={new QueryClient()}><EvalModePanel /></QueryClientProvider>);
}

test("Evaluation Mode panel shows the server's eval odds for the active plan (D137), none hard-coded", async () => {
  show({ enabled: false, has_eval_accounts: true, confirm_phrase: "ENABLE EVALUATION MODE", odds: { regular: odds("pass 71% / bust 29% · last 12 mo 60/40 · EOD toggle ON"), high: odds("not measured yet") } });
  const main = await screen.findByTestId("eval-mode-main");
  await waitFor(() => expect(main).toHaveTextContent("pass 71%"));
  expect(main).toHaveTextContent("Regular, capped table: pass 71% / bust 29% · last 12 mo 60/40 · EOD toggle ON");
  expect(main).toHaveTextContent("High-risk table, grows larger: not measured yet");
  expect(main.textContent).not.toMatch(/83%|75\/24|69\/31|58\/42/); // the old session-19 figures are gone
});

test("without odds from the server the panel says not measured yet", async () => {
  show({ enabled: false, has_eval_accounts: false, confirm_phrase: "x" });
  expect(await screen.findByTestId("eval-mode-main")).toHaveTextContent("Regular, capped table: not measured yet");
});

test("D188: VERIFY values can be confirmed from the Firm rules card (phrase + note, PUT /api/rules)", async () => {
  const rules = { rules: { eval: { drawdown_type: "eod", daily_loss_limit: "600", consistency_max_day_pct: "40", profit_target: "1250", max_loss_limit: "1000" },
    internal: { day_lockin_r: "2.0", kill_switch_mll_distance: "50", pause_below_risk_base: "500" } }, verify_paths: ["session", "behavior.max_total_accounts"], verified_paths: [], firm_version: null };
  const calls: { url: string; init?: RequestInit }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    calls.push({ url: String(url), init });
    const u = String(url);
    return new Response(JSON.stringify(u.startsWith("/api/logs") ? { logs: [] } : u.startsWith("/api/cooldowns") ? { cooldowns: [] } : rules));
  });
  render(<QueryClientProvider client={new QueryClient()}><FirmAndSafety /></QueryClientProvider>);
  fireEvent.click(await screen.findByTestId("verify-open"));
  const save = screen.getByTestId("verify-save");
  expect(save).toBeDisabled();
  fireEvent.click(screen.getByTestId("verify-session"));
  fireEvent.change(screen.getByTestId("verify-note"), { target: { value: "Lucid support" } });
  fireEvent.change(screen.getByTestId("verify-phrase"), { target: { value: "update" } });
  expect(save).toBeDisabled(); // wrong phrase
  fireEvent.change(screen.getByTestId("verify-phrase"), { target: { value: "UPDATE FIRM RULES" } });
  fireEvent.click(save);
  await waitFor(() => expect(calls.some((c) => c.init?.method === "PUT")).toBe(true));
  const put = calls.find((c) => c.init?.method === "PUT")!;
  expect(put.url).toBe("/api/rules");
  expect(JSON.parse(String(put.init!.body))).toEqual({ verify: ["session"], confirm: "UPDATE FIRM RULES", note: "Lucid support" });
});
