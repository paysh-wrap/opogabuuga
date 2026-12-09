import { marketLabel } from "./market";

test("advice shows the futures market first", () => {
  expect(marketLabel("QQQ")).toBe("MNQ (read via QQQ)");
  expect(marketLabel("GLD")).toBe("MGC (read via GLD)");
  expect(marketLabel("XYZ")).toBe("XYZ");
});
