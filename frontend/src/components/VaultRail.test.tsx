import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import Layout from "./Layout";

afterEach(() => vi.restoreAllMocks());

async function menu(unlocked: boolean) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (u) => String(u) === "/api/dev/ankhreflect" ? new Response(JSON.stringify({ unlocked })) : new Response("{}", { status: 503 }));
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/risk"]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Layout /></MemoryRouter></QueryClientProvider>);
  return within(screen.getByRole("navigation", { name: "Main" }));
}
test("the menu has four groups and every page is one link, none behind a click", async () => {
  const nav = await menu(true);
  await nav.findByRole("link", { name: "Lab" });
  expect(nav.getAllByRole("group").map((g) => g.getAttribute("aria-label"))).toEqual(["Trade", "Money", "Setup", "Review"]);
  const to = nav.getAllByRole("link").map((a) => a.getAttribute("href"));
  expect(new Set(to).size).toBe(17);
  expect(to).toHaveLength(17);
  expect(nav.getByRole("link", { name: "Risk" })).toHaveAttribute("aria-current", "page");
});
