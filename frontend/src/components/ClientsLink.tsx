// Client mode (paysh-wrap/beast): the Clients page is served by beast's relay, not by this app.
// Same host as this app (server or its Tailscale address), port 8620. Opens in a new tab.
export const CLIENTS_PORT = 8620;

export function clientsUrl(loc: { protocol: string; hostname: string } = window.location): string {
  return `${loc.protocol}//${loc.hostname}:${CLIENTS_PORT}/clients`;
}

// Developer mode only: hidden until the developer password is entered (the Clients page keeps its own password too).
export default function ClientsLink({ developer }: { developer: boolean }) {
  if (!developer) return null;
  return (
    <a href={clientsUrl()} target="_blank" rel="noopener noreferrer" className="text-blue">
      Clients
    </a>
  );
}
