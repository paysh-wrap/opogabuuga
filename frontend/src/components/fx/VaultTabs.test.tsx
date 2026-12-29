import { fireEvent, render, screen } from "@testing-library/react";
import { NumberTicker } from "./NumberTicker";
import { VaultTabs } from "./VaultTabs";

test("tabs: one panel mounted, arrow keys move and wrap", () => {
  render(<VaultTabs label="Details" tabs={[{ id: "a", label: "One", body: <p>first</p> }, { id: "b", label: "Two", body: <p>second</p> }]} />);
  expect(screen.getByText("first")).toBeInTheDocument();
  expect(screen.queryByText("second")).toBeNull();
  fireEvent.keyDown(screen.getByRole("tablist"), { key: "ArrowLeft" });
  expect(screen.getByRole("tab", { name: "Two" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tab", { name: "Two" })).toHaveFocus();
  expect(screen.getByRole("tabpanel")).toHaveTextContent("second");
});
test("money ticker shows the exact value on first paint and after a change", () => {
  const f = (n: number) => `$${n.toFixed(2)}`;
  const { rerender } = render(<NumberTicker value={112.5} format={f} />);
  expect(screen.getByText("$112.50")).toBeInTheDocument();
  rerender(<NumberTicker value={-38} format={f} />);
  expect(screen.getByText("$-38.00")).toBeInTheDocument();
});
