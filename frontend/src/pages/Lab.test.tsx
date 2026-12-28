import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { OrderFlowLab, type OfLab } from "./Lab";

afterEach(() => vi.restoreAllMocks());

const row = (value: string, group?: string) => ({ group, value, trades: 24, wins: 9, avg_r: "0.20", se_r: "0.17", total_r: "4.8" });
const EMPTY: OfLab = { signals: 0, taken: 0, sessions: 0, need: { trades: 20, sessions: 10 }, breakdown: [], skipped: [], exits: [], findings: [] };
const show = (d: OfLab, onPropose = vi.fn(), proposed = new Set<string>()) => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify(d)));
  render(<QueryClientProvider client={new QueryClient()}><OrderFlowLab onPropose={onPropose} proposed={proposed} /></QueryClientProvider>);
  return onPropose;
};

test("Order Flow Lab: no finished signals = plain empty state, no invented numbers", async () => {
  show(EMPTY);
  expect(await screen.findByText(/No finished Order Flow signals yet/)).toBeInTheDocument();
});

test("Order Flow Lab: winners / losers, exits, and a finding only becomes a proposal on click", async () => {
  const d = { ...EMPTY, signals: 30, taken: 24, sessions: 12, breakdown: [row("London", "Session")], exits: [row("Now"), row("Half off at 1.5R")], skipped: [row("OF_PATH")], findings: ["Finding A", "Finding B"] };
  const onPropose = show(d, vi.fn(), new Set(["Finding B"]));
  const s = await screen.findByTestId("lab-order-flow");
  await screen.findByText(/24 trades taken in 12 sessions/);
  for (const t of ["London", "Half off at 1.5R", "OF_PATH", "at least 20 trades from 10 sessions", "Nothing here changes a trade"]) expect(s).toHaveTextContent(t);
  expect(screen.getAllByRole("button", { name: "Propose" })).toHaveLength(1);
  await userEvent.click(screen.getByRole("button", { name: "Propose" }));
  expect(onPropose).toHaveBeenCalledWith("Finding A");
});
