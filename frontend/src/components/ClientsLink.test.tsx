import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import ClientsLink, { clientsUrl } from "./ClientsLink";

describe("Clients link (beast admin page)", () => {
  it("points at the Clients page on the same host, port 8620", () => {
    expect(clientsUrl({ protocol: "http:", hostname: "100.64.0.7" })).toBe("http://100.64.0.7:8620/clients");
  });
  it("shows Clients link opening a new tab", () => {
    render(<ClientsLink />);
    const a = screen.getByRole("link", { name: "Clients" });
    expect(a.getAttribute("href")).toMatch(/:8620\/clients$/);
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toContain("noopener");
  });
});
