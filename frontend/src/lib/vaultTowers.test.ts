import { attention, defaultTower, ribbonOf, towersOf, type VaultAcct, nextNews } from "./vaultTowers";

const a = (x: Partial<VaultAcct> = {}): VaultAcct => ({ id: 1, label: "A", stage: "EVAL", armed: true, paused: null, today_pnl: "50",
  to_mll: "750", max_loss: "1000", kill_at: "50", dll_left: "300", dll_limit: "600", ...x });

test("towers use real fractions; eval progress only on EVAL and never below zero", () => {
  expect(towersOf([a()], [{ id: 1, profit: "250", target: "1000" }])[0]).toMatchObject({ room: 0.75, dll: 0.5, evalp: 0.25, pnl: 50, state: "armed" });
  expect(towersOf([a()], [{ id: 1, profit: "-90", target: "1000" }])[0]!.evalp).toBe(0);
  expect(towersOf([a({ stage: "FUNDED" })], [{ id: 1, profit: "250", target: "1000" }])[0]!.evalp).toBeNull();
});
test("a broker error or missing number is unknown, never a height", () => {
  expect(towersOf([a({ error: "broker not connected" })])[0]).toMatchObject({ room: null, dll: null, evalp: null, pnl: null, state: "stopped", status: "No data" });
  expect(towersOf([a({ to_mll: null, dll_limit: "0" })])[0]).toMatchObject({ room: null, dll: null });
});
test("opens a stopped account first, else the least room, else none", () => {
  expect(defaultTower(towersOf([a(), a({ id: 2, to_mll: "100" })]))).toBe(2);
  expect(defaultTower(towersOf([a(), a({ id: 2, to_mll: "100" }), a({ id: 3, paused: "KILL" })]))).toBe(3);
  expect(defaultTower([])).toBeNull();
});
test("ribbon: closed trades only, oldest first, scaled to the biggest", () => {
  expect(ribbonOf([{ id: 3, pnl: "-50", exit: "1" }, { id: 2, pnl: null, exit: null }, { id: 1, pnl: "100", exit: "1" }]))
    .toEqual([{ id: 1, pnl: 100, h: 1 }, { id: 3, pnl: -50, h: -0.5 }]);
});
test("attention lists each problem once and nothing when all is well", () => {
  const plan = { attested_today: true, calendar_loaded: true, preflight: { ok: true, failures: [] } };
  expect(attention({ accounts: [a()], approvals: 0, plan, checks: [] })).toEqual([]);
  const keys = attention({ accounts: [a({ paused: "X", to_mll: "90" })], approvals: 2, plan: { attested_today: false, calendar_loaded: false, preflight: null },
    checks: [{ id: "t", label: "TradingView", state: "fail", detail: "" }, { id: "n", label: "ngrok", state: "fail", detail: "", optional: true }] });
  expect(keys.map((k) => k.key)).toEqual(["paused-1", "kill-1", "approvals", "attest", "calendar", "preflight", "checks"]);
  expect(keys.at(-1)!.text).not.toContain("ngrok");
});

test("next news: past events are skipped and missing data is never 'none'", () => {
  const now = Date.parse("2026-12-28T14:00:00Z"), time = () => "10:00";
  const news = [{ at: "2026-12-28T13:30:00Z", title: "Old" }, { at: "2026-12-28T15:00:00Z", title: "CPI" }];
  expect(nextNews({ calendar_loaded: true, news }, false, now, time)).toBe("10:00 ET CPI");
  expect(nextNews({ calendar_loaded: true, news: [] }, false, now, time)).toBe("none left today");
  expect(nextNews({ calendar_loaded: false, news: [] }, false, now, time)).toBe("calendar not loaded");
  expect(nextNews(undefined, true, now, time)).toBe("could not check");
});
