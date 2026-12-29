import { expect, test } from "vitest";
import { DEV_ONLY_PATHS, visibleNav } from "./developer";

const NAV = [
  { to: "/dashboard" },
  { to: "/orderflow" },
  { to: "/lab" },
  { to: "/journal" },
  { to: "/settings" },
];

test("client view hides Order Flow, Lab (self-learning) and Journal & Logs", () => {
  const paths = visibleNav(NAV, false).map((n) => n.to);
  expect(paths).toEqual(["/dashboard", "/settings"]);
  for (const p of DEV_ONLY_PATHS) expect(paths).not.toContain(p);
});

test("developer mode shows every tab", () => {
  expect(visibleNav(NAV, true).map((n) => n.to)).toEqual(NAV.map((n) => n.to));
});
