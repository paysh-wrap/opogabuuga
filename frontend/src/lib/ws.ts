// Auto-reconnecting WebSocket (§2). Exponential backoff + jitter (cap 10 s), ping/pong watchdog so a half-open socket
// is dropped within ~15 s, and an onReconnect hook so the UI refetches what it missed (D235).
type Handler = (data: Record<string, unknown>) => void;

export const PING_MS = 5_000;
export const DEAD_AFTER_MS = 15_000; // no frame (event or pong) for this long → treat the socket as dead
export const MAX_BACKOFF_MS = 10_000;

export function backoffMs(retry: number, rnd: () => number = Math.random): number {
  const base = Math.min(MAX_BACKOFF_MS, 500 * 2 ** retry);
  return Math.round(base * (0.5 + rnd() * 0.5)); // 50-100 % of the step: no thundering herd, never above the cap
}

export class LiveSocket {
  private ws: WebSocket | null = null;
  private handlers = new Map<string, Set<Handler>>();
  private retry = 0;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private ping: ReturnType<typeof setInterval> | null = null;
  private stopped = false;
  private lastRx = 0;
  private everUp = false;
  onStatus: (up: boolean) => void = () => {};
  onReconnect: () => void = () => {};

  constructor(private url: string) {}

  start(): void {
    this.stopped = false;
    this.connect();
  }

  stop(): void {
    this.stopped = true;
    if (this.timer) clearTimeout(this.timer);
    if (this.ping) clearInterval(this.ping);
    this.ws?.close();
  }

  on(event: string, h: Handler): () => void {
    if (!this.handlers.has(event)) this.handlers.set(event, new Set());
    this.handlers.get(event)!.add(h);
    return () => this.handlers.get(event)?.delete(h);
  }

  private connect(): void {
    const ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onopen = () => {
      this.retry = 0;
      this.lastRx = Date.now();
      this.onStatus(true);
      if (this.everUp) this.onReconnect(); // missed events while down → refetch
      this.everUp = true;
      if (this.ping) clearInterval(this.ping);
      let lastTick = Date.now();
      this.ping = setInterval(() => {
        if (ws.readyState !== 1) return;
        const now = Date.now();
        const late = now - lastTick > PING_MS * 3; // a hidden tab slows timers to ~1/min: that is not a dead socket
        lastTick = now;
        if (late) {
          ws.send("ping"); // judge on the next on-time tick, after the server had a chance to answer
          return;
        }
        if (now - this.lastRx > DEAD_AFTER_MS) {
          ws.close(); // half-open: the server stopped answering. onclose reconnects.
          return;
        }
        ws.send("ping");
      }, PING_MS);
    };
    ws.onmessage = (m) => {
      this.lastRx = Date.now();
      try {
        const { event, data } = JSON.parse(String(m.data)) as { event: string; data: Record<string, unknown> };
        this.handlers.get(event)?.forEach((h) => h(data));
        this.handlers.get("*")?.forEach((h) => h({ event, ...data }));
      } catch {
        /* pong or malformed frame */
      }
    };
    ws.onclose = () => {
      if (this.ws !== ws) return; // an old socket closing late must not schedule a second reconnect
      this.onStatus(false);
      if (this.ping) clearInterval(this.ping);
      if (this.stopped) return;
      this.timer = setTimeout(() => this.connect(), backoffMs(this.retry++));
    };
  }
}

export function wsUrl(): string {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/api/ws`;
}
