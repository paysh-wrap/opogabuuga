/** D239: where the Paytience CLIENT app's local add-on helper listens. The client app opens the server page with
 *  #ankh=<port>.<token>; we keep it for this tab only (sessionStorage) and clear the fragment from the address bar. */
const KEY = "pt_ankh_helper";

export function captureHelper(loc: Location = window.location): void {
  const m = loc.hash.match(/^#ankh=(\d{2,5})\.([A-Za-z0-9_-]{16,64})$/);
  if (!m) return;
  try { sessionStorage.setItem(KEY, JSON.stringify({ port: Number(m[1]), token: m[2] })); } catch { /* private mode */ }
  try { history.replaceState(null, "", loc.pathname + loc.search); } catch { /* ignore */ }
}

export function helperInfo(): { port: number; token: string } | null {
  try {
    const v = sessionStorage.getItem(KEY);
    return v ? (JSON.parse(v) as { port: number; token: string }) : null;
  } catch { return null; }
}

export async function helperCall<T>(path: string, init: RequestInit = {}): Promise<T> {
  const h = helperInfo();
  if (!h) throw new Error("open Paytience from the client app on this PC");
  const headers = new Headers(init.headers);
  headers.set("x-helper-token", h.token);
  if (init.body) headers.set("content-type", "application/json");
  const res = await fetch(`http://127.0.0.1:${h.port}${path}`, { ...init, headers });
  const body = (await res.json().catch(() => ({}))) as { detail?: string };
  if (!res.ok) throw new Error(body.detail || `helper HTTP ${res.status}`);
  return body as T;
}
