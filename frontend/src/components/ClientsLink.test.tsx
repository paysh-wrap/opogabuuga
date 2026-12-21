import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ClientsLink, { openClients } from "./ClientsLink";

afterEach(() => vi.unstubAllGlobals());

describe("Clients link (Clients page inside this app, developer mode only)", () => {
  it("is hidden until the developer password is entered", () => {
    const { container } = render(<ClientsLink developer={false} />);
    expect(container.textContent).toBe("");
    expect(screen.queryByRole("button", { name: /Clients/ })).toBeNull();
  });
  it("shows in developer mode", () => {
    render(<ClientsLink developer />);
    expect(screen.getByRole("button", { name: /Clients/ })).toBeInTheDocument();
  });
  it("asks for a one-use ticket with the developer token, then opens /beast", async () => {
    sessionStorage.setItem("pt_dev", "devtok");
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ url: "/beast/enter?ticket=t1" }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const opened: string[] = [];
    await openClients((u) => { opened.push(u); return null; });
    const [path, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(path).toBe("/api/dev/clients-ticket");
    expect(init.method).toBe("POST");
    expect(new Headers(init.headers).get("x-dev-token")).toBe("devtok");
    expect(opened).toEqual(["/beast/enter?ticket=t1"]);
  });
});
