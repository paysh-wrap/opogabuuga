// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
afterEach(() => vi.useRealTimers());
import CountUp from "./CountUp";
import ChartStory from "./ChartStory";
import TitleLockup from "./TitleLockup";
import Assemble from "./Assemble";

const mm = (reduce: boolean) => { window.matchMedia = (() => ({ matches: reduce })) as unknown as typeof window.matchMedia; };

test("CountUp: reduced motion changes instantly", () => {
  mm(true);
  const { rerender } = render(<CountUp value={10} />);
  expect(screen.getByText("10.00")).toBeInTheDocument();
  rerender(<CountUp value={250.5} />);
  expect(screen.getByText("250.50")).toBeInTheDocument();
});

test("CountUp: tweens from the old value and lands exactly on the new one", async () => {
  mm(false);
  vi.useFakeTimers({ toFake: ["requestAnimationFrame", "cancelAnimationFrame", "performance", "setTimeout"] });
  const fmt = (n: number) => `$${n.toFixed(2)}`;
  const { rerender } = render(<CountUp value={0} format={fmt} />);
  rerender(<CountUp value={1234.56} format={fmt} />);
  await act(async () => { await vi.advanceTimersByTimeAsync(300); });
  const mid = document.querySelector(".hf-count")!.textContent;
  expect(mid).not.toBe("$0.00");
  expect(mid).not.toBe("$1234.56");  // mid-tween
  await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
  expect(document.querySelector(".hf-count")!.textContent).toBe("$1234.56");
});

test("CountUp: an unchanged value never animates (refetch safe)", () => {
  mm(false);
  const { rerender } = render(<CountUp value={5} />);
  rerender(<CountUp value={5} />);
  expect(screen.getByText("5.00")).toBeInTheDocument();
});

test("ChartStory renders the supplied values (bars, line, donut, progress)", () => {
  render(<>
    <ChartStory type="bars" data={[10, -5, 20]} labels={["Mon", "Tue", "Wed"]} format={(n) => `${n >= 0 ? "▲ +" : "▼ −"}${Math.abs(n)}`} />
    <ChartStory type="line" data={[1, 3, 2]} />
    <ChartStory type="donut" data={[30, 70]} />
    <ChartStory type="progress" data={[1500, 3000]} title="MLL room" labels={["of $3,000"]} />
  </>);
  expect(screen.getByText("Mon ▲ +10")).toBeInTheDocument();
  expect(screen.getByText("Tue ▼ −5")).toBeInTheDocument();
  expect(document.querySelectorAll("rect.hf-bar")).toHaveLength(3);
  expect(screen.getByTestId("chart-line")).toBeInTheDocument();
  expect(document.querySelectorAll("circle.hf-arc")).toHaveLength(2);
  const p = screen.getByRole("progressbar", { name: "MLL room" });
  expect(p).toHaveAttribute("aria-valuenow", "1500");
  expect(p).toHaveAttribute("aria-valuemax", "3000");
});

test("TitleLockup keeps the product name and uses the page name as the h1", () => {
  render(<TitleLockup wordmark="Strategy" label="live" />);
  expect(screen.getByText("Sabali's P.F")).toBeInTheDocument();
  expect(screen.getByRole("heading", { level: 1, name: "Strategy" })).toBeInTheDocument();
  expect(screen.getByText("live")).toBeInTheDocument();
});

test("Assemble staggers children without wrapping them", () => {
  render(<ul><Assemble step={100}><li>a</li><li>b</li></Assemble></ul>);
  const li = screen.getAllByRole("listitem");
  expect(li[0]).toHaveClass("hf-assemble");
  expect(li[1]!.style.getPropertyValue("--hf-delay")).toBe("100ms");
});
