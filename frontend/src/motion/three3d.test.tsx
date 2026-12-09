import { render, screen } from "@testing-library/react";
import Orbit3D from "./Orbit3D";
import Scene3D from "./Scene3D";
import GlassCard from "./GlassCard";

describe("D228 3D layer", () => {
  it("Scene3D renders an aria-hidden host and no canvas without WebGL / with reduced motion (jsdom)", () => {
    render(<Scene3D />);
    const host = screen.getByTestId("scene3d");
    expect(host).toHaveAttribute("aria-hidden");
    expect(host.querySelector("canvas")).toBeNull();
  });
  it("Orbit3D draws only rings with a value and labels real percentages", () => {
    render(<Orbit3D rings={[{ label: "MLL room", frac: 0.5, tone: "gold" }, { label: "DLL left", frac: null, tone: "blue" }]} center="READY" />);
    const o = screen.getByTestId("orbit3d");
    expect(o).toHaveAttribute("aria-label", "MLL room 50%");
    expect(o.querySelectorAll("svg")).toHaveLength(1);
  });
  it("Orbit3D renders nothing when no value is known (no mock data)", () => {
    const { container } = render(<Orbit3D rings={[{ label: "x", frac: null, tone: "gold" }]} />);
    expect(container).toBeEmptyDOMElement();
  });
  it("Orbit3D clamps out-of-range fractions", () => {
    render(<Orbit3D rings={[{ label: "Eval target", frac: 1.7, tone: "goldLight" }]} />);
    expect(screen.getByTestId("orbit3d")).toHaveAttribute("aria-label", "Eval target 100%");
  });
  it("GlassCard does not tilt without a fine pointer (touch / jsdom)", () => {
    render(<GlassCard data-testid="g">x</GlassCard>);
    expect(screen.getByTestId("g").className).not.toContain("hf-tilt");
  });
});
