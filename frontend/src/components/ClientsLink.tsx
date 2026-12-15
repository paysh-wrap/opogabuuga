// Client mode (paysh-wrap/beast): the Clients page is served by beast's relay, not by this app.
// Same host as this app (server or its Tailscale address), port 8620. Opens in a new tab.
export const CLIENTS_PORT = 8620;

export function clientsUrl(loc: { protocol: string; hostname: string } = window.location): string {
  return `${loc.protocol}//${loc.hostname}:${CLIENTS_PORT}/clients`;
}

export default function ClientsLink() {
  return (
    <a href={clientsUrl()} target="_blank" rel="noopener noreferrer" className="text-blue">
      Clients
    </a>
  );
}
