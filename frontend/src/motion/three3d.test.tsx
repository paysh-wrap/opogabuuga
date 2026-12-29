import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Orbit3D from "./Orbit3D";
import World3D from "./World3D";
import GlassCard from "./GlassCard";
import MotionToggle from "./MotionToggle";
import ChartStory from "./ChartStory";
import MobileDock from "../components/MobileDock";
import { _resetFx, computeTier, installFx, setMotion } from "./fx";
import { reducedMotion } from "./prefs";
import { clampTilt, lowPass, orientationToTilt, GYRO_MAX } from "./useGyro";
import { useVault, vaultTargets, NEUTRAL_VAULT } from "./vault";

type MQ = { matches: boolean; addEventListener: (t: string, f: () => void) => void; removeEventListener: () => void };
const listeners: Record<string, (() => void)[]> = {};
const state: Record<string, boolean> = {};
function stubMatchMedia(init: Record<string, boolean>) {
  Object.assign(state, init);
  window.matchMedia = ((q: string) => {
    const m: MQ = {
      get matches() { return !!state[q]; },
      addEventListener: (_t, f) => { (listeners[q] ??= []).push(f); },
      removeEventListener: () => undefined,
    };
    return m;
  }) as unknown as typeof window.matchMedia;
}
const REDUCE = "(prefers-reduced-motion: reduce)";

afterEach(() => {
  _resetFx();
  for (const k of Object.keys(listeners)) delete listeners[k];
  for (const k of Object.keys(state)) delete state[k];
  delete document.documentElement.dataset.motion;
  delete document.documentElement.dataset.fx;
  try { localStorage.clear(); } catch { /* ignore */ }
  vi.restoreAllMocks();
});

describe("D228 fx tier", () => {
  const base = { reduced: false, motionOff: false, webgl: true, saveData: false, phone: false };
  it("full on desktop, phone on small screens", () => {
    expect(computeTier(base)).toBe("full");
    expect(computeTier({ ...base, phone: true })).toBe("phone");
  });
  it("static for reduced motion, Motion: off, no WebGL or Data Saver", () => {
    expect(computeTier({ ...base, reduced: true })).toBe("static");
    expect(computeTier({ ...base, motionOff: true })).toBe("static");
    expect(computeTier({ ...base, webgl: false })).toBe("static");
    expect(computeTier({ ...base, saveData: true, phone: true })).toBe("static");
  });
  it("html[data-fx] follows a live reduced-motion change (jsdom has no WebGL → static either way, but the listener re-applies)", () => {
    stubMatchMedia({ [REDUCE]: false });
    installFx();
    expect(document.documentElement.dataset.fx).toBe("static");   // no WebGL in jsdom
    expect(listeners[REDUCE]?.length).toBeGreaterThan(0);          // live listener installed
    state[REDUCE] = true;
    listeners[REDUCE]!.forEach((f) => f());
    expect(document.documentElement.dataset.fx).toBe("static");
  });
});

describe("D228 fx tier with WebGL", () => {
  it("full → static (reduced motion) → phone, live; the WebGL probe context is released", () => {
    const lose = vi.fn();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation((() => ({ getExtension: () => ({ loseContext: lose }) })) as never);
    stubMatchMedia({ [REDUCE]: false, "(max-width: 767px)": false });
    installFx();
    expect(document.documentElement.dataset.fx).toBe("full");
    expect(lose).toHaveBeenCalledTimes(1);
    state[REDUCE] = true; listeners[REDUCE]!.forEach((f) => f());
    expect(document.documentElement.dataset.fx).toBe("static");
    state[REDUCE] = false; state["(max-width: 767px)"] = true; listeners["(max-width: 767px)"]!.forEach((f) => f());
    expect(document.documentElement.dataset.fx).toBe("phone");
    act(() => setMotion(false));
    expect(document.documentElement.dataset.fx).toBe("static");
  });
});

describe("D228 Motion toggle (WCAG 2.2.2)", () => {
  it("sets html[data-motion], persists it and makes every unit treat motion as reduced", () => {
    stubMatchMedia({ [REDUCE]: false });
    render(<MotionToggle />);
    const b = screen.getByTestId("motion-toggle");
    expect(b).toHaveTextContent("Motion: on");
    expect(b).toHaveAttribute("aria-pressed", "true");
    expect(reducedMotion()).toBe(false);
    fireEvent.click(b);
    expect(document.documentElement.dataset.motion).toBe("off");
    expect(localStorage.getItem("paytience.motion")).toBe("off");
    expect(b).toHaveTextContent("Motion: off");
    expect(reducedMotion()).toBe(true);
    fireEvent.click(b);
    expect(document.documentElement.dataset.motion).toBe("on");
    expect(reducedMotion()).toBe(false);
  });
  it("survives blocked storage", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    expect(() => act(() => setMotion(false))).not.toThrow();
    expect(document.documentElement.dataset.motion).toBe("off");
  });
  it("is in the phone More sheet", () => {
    render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><MobileDock nav={[{ to: "/risk", label: "Risk" }]} /></MemoryRouter>);
    fireEvent.click(screen.getByTestId("dock-more"));
    expect(screen.getByTestId("dock-more-sheet")).toHaveAttribute("data-modal-sheet");
    expect(screen.getByTestId("motion-toggle")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Risk" })).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("dock-scrim"));
    expect(screen.queryByTestId("dock-more-sheet")).toBeNull();
  });
});

describe("D228 gyro", () => {
  it("clamps to ±6 deg and ignores NaN", () => {
    expect(GYRO_MAX).toBe(6);
    expect(clampTilt(40)).toBe(6);
    expect(clampTilt(-40)).toBe(-6);
    expect(clampTilt(2.5)).toBe(2.5);
    expect(clampTilt(Number.NaN)).toBe(0);
  });
  it("maps orientation relative to the resting pose, clamped", () => {
    expect(orientationToTilt(40, 0, 40, 0)).toEqual({ x: -0, y: 0 });
    const t = orientationToTilt(140, -90, 40, 0);
    expect(t.x).toBe(-6);
    expect(t.y).toBe(-6);
  });
  it("low-pass moves part of the way", () => {
    expect(lowPass(0, 10, 0.1)).toBeCloseTo(1);
  });
});

describe("D228 vault core values", () => {
  it("unknown values give the neutral pose; real values clamp to 0..1", () => {
    expect(vaultTargets(NEUTRAL_VAULT)).toEqual({ uRoom: 0.75, uDll: 1, uEval: 0, uState: 0 });
    act(() => useVault.getState().setVault({ room: 1.4, dll: -0.2, evalp: 0.5, mode: "blocked" }));
    const v = useVault.getState();
    expect([v.room, v.dll, v.evalp]).toEqual([1, 0, 0.5]);
    expect(vaultTargets(v).uState).toBe(2);
    act(() => useVault.getState().setVault(NEUTRAL_VAULT));
  });
});

describe("D228 3D layer", () => {
  it("World3D renders an aria-hidden host with the static poster and no canvas without WebGL / with reduced motion (jsdom)", () => {
    render(<World3D />);
    const host = screen.getByTestId("scene3d");
    expect(host).toHaveAttribute("aria-hidden");
    expect(host.querySelector("canvas")).toBeNull();
    expect(host.querySelector(".hf-world-poster")).not.toBeNull();
  });
  it("Orbit3D: one role=img stage with the centre state + readings; the legend stays a real list", () => {
    render(<Orbit3D rings={[{ label: "MLL room", frac: 0.5, tone: "gold" }, { label: "DLL left", frac: null, tone: "blue" }]} center="READY" />);
    const stage = screen.getByRole("img");
    expect(stage).toHaveAttribute("aria-label", "READY. MLL room 50%");
    expect(screen.getByTestId("orbit3d")).not.toHaveAttribute("role");
    expect(screen.getByRole("list")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(stage.querySelectorAll("svg")).toHaveLength(1);
    expect(stage.querySelectorAll("svg[aria-hidden]")).toHaveLength(1);
  });
  it("Orbit3D: value arcs are fixed at 12 o'clock; only the dashed track is in the spinning group", () => {
    render(<Orbit3D rings={[{ label: "MLL room", frac: 0.25, tone: "gold" }]} center="BLOCKED" />);
    const arc = document.querySelector(".hf-orbit-arc")!;
    expect(arc.getAttribute("transform")).toBe("rotate(-90 50 50)");
    expect(arc.closest(".hf-orbit-dash")).toBeNull();
    expect(document.querySelector(".hf-orbit-dash .hf-orbit-dashes")).not.toBeNull();
    expect(screen.getByRole("img")).toHaveAttribute("aria-label", "BLOCKED. MLL room 25%");
  });
  it("Orbit3D renders nothing when no value is known (no mock data)", () => {
    const { container } = render(<Orbit3D rings={[{ label: "x", frac: null, tone: "gold" }]} />);
    expect(container).toBeEmptyDOMElement();
  });
  it("Orbit3D clamps out-of-range fractions", () => {
    render(<Orbit3D rings={[{ label: "Eval target", frac: 1.7, tone: "goldLight" }]} />);
    expect(screen.getByRole("img")).toHaveAttribute("aria-label", "Eval target 100%");
  });
  it("GlassCard does not tilt without a fine pointer (touch / jsdom) or with tilt={false}", () => {
    render(<><GlassCard data-testid="g">x</GlassCard><GlassCard data-testid="h" tilt={false}>y</GlassCard></>);
    expect(screen.getByTestId("g").className).not.toContain("hf-tilt");
    expect(screen.getByTestId("h").className).not.toContain("hf-tilt");
  });
  it("ChartStory depth skin keeps one value rect per bar and decorative faces aria-hidden", () => {
    render(<ChartStory type="bars" data={[1, -2, 3]} />);
    expect(document.querySelectorAll("rect.hf-bar")).toHaveLength(3);
    document.querySelectorAll(".hf-bar-face, .hf-floor").forEach((el) => expect(el).toHaveAttribute("aria-hidden"));
  });
});
