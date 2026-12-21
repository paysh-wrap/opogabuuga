// Client mode (paysh-wrap/beast): the Clients page lives inside this app, developer mode only.
// beast serves it on the server's 127.0.0.1 only; this app passes it through at /beast after checking the login
// and the developer token (backend/app/api/beast_clients.py). The Clients page keeps its own password too.
import { useState } from "react";
import { api } from "../lib/api";

export async function openClients(open: (url: string) => Window | null = (u) => window.open(u, "_blank")): Promise<void> {
  const { url } = await api<{ url: string }>("/api/dev/clients-ticket", { method: "POST" });
  open(url);
}

export default function ClientsLink({ developer }: { developer: boolean }) {
  const [err, setErr] = useState("");
  if (!developer) return null;
  return (
    <button
      type="button"
      className="text-blue"
      onClick={() => openClients().catch((e: Error) => setErr(e.message))}
      title={err || "Your clients (opens in a new tab)"}
    >
      Clients{err ? " (unlock developer mode again)" : ""}
    </button>
  );
}
