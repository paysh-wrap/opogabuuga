import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { backoffMs, DEAD_AFTER_MS, LiveSocket, MAX_BACKOFF_MS, PING_MS } from "./ws";

class FakeWS {
  static all: FakeWS[] = [];
  readyState = 1;
  onopen: (() => void) | null = null;
  onmessage: ((m: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  sent: string[] = [];
  closed = false;
  constructor(public url: string) { FakeWS.all.push(this); }
  send(x: string) { this.sent.push(x); }
  close() { this.closed = true; this.onclose?.(); }
}

beforeEach(() => { vi.useFakeTimers(); FakeWS.all = []; vi.stubGlobal("WebSocket", FakeWS); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

test("backoff doubles, is jittered, and never exceeds the 10 s cap", () => {
  expect(backoffMs(0, () => 1)).toBe(500);
  expect(backoffMs(1, () => 1)).toBe(1000);
  expect(backoffMs(2, () => 0)).toBe(1000); // 2000 * 0.5
  for (let r = 0; r < 30; r++) expect(backoffMs(r)).toBeLessThanOrEqual(MAX_BACKOFF_MS);
});

test("pings on an interval and a silent (half-open) socket is closed and reconnected within ~20 s", () => {
  const s = new LiveSocket("ws://x/api/ws");
  const up: boolean[] = [];
  s.onStatus = (u) => up.push(u);
  s.start();
  const a = FakeWS.all[0]!;
  a.onopen?.();
  vi.advanceTimersByTime(PING_MS);
  expect(a.sent).toEqual(["ping"]);
  a.onmessage?.({ data: "pong" }); // a pong keeps it alive
  vi.advanceTimersByTime(DEAD_AFTER_MS - 1000);
  expect(a.closed).toBe(false);
  vi.advanceTimersByTime(DEAD_AFTER_MS + PING_MS); // nothing heard any more
  expect(a.closed).toBe(true);
  expect(up.at(-1)).toBe(false);
  vi.advanceTimersByTime(MAX_BACKOFF_MS);
  expect(FakeWS.all.length).toBe(2);
  s.stop();
});

test("refetch hook fires on reconnect, not on the first connect", () => {
  const s = new LiveSocket("ws://x/api/ws");
  const re = vi.fn();
  s.onReconnect = re;
  s.start();
  FakeWS.all[0]!.onopen?.();
  expect(re).not.toHaveBeenCalled();
  FakeWS.all[0]!.close();
  vi.advanceTimersByTime(MAX_BACKOFF_MS);
  FakeWS.all[1]!.onopen?.();
  expect(re).toHaveBeenCalledTimes(1);
  s.stop();
});
