import { useState } from "react";
import { Card, gold, plain } from "./ui";
import dashboard from "./shots/dashboard.jpg";
import trades from "./shots/trades.jpg";
import accounts from "./shots/accounts.jpg";
import strategies from "./shots/strategies.jpg";
import connections from "./shots/connections.jpg";
import license from "./shots/license.jpg";
import opportunity from "./shots/opportunity.jpg";
import updates from "./shots/updates.jpg";
import profit from "./shots/profit.jpg";
import support from "./shots/support.jpg";

const PAGES: [string, string, string][] = [
  ["Dashboard", dashboard, "Today's profit, open trades and recent trades."],
  ["Trades", trades, "Every trade the app placed for them."],
  ["Accounts", accounts, "They pick which NinjaTrader account to trade."],
  ["Strategies", strategies, "The strategy their key includes, and for Pro up to two of their own. No settings or rules are shown."],
  ["Connections", connections, "NinjaTrader, your server, and Telegram updates they can switch on or off."],
  ["License", license, "Time left on their key, their locked price, the seats left, and how to pay you."],
  ["Opportunity", opportunity, "Their invite link and what they earned from referrals."],
  ["Updates", updates, "They update their own app here."],
  ["Profit calculator", profit, "Rough weekly numbers, with a warning."],
  ["Support", support, "How to reach you."],
];

/** Pictures of the real client app with sample data. */
export default function ClientApp() {
  const [i, setI] = useState(0);
  const [name, src, text] = PAGES[i]!;
  return (
    <Card title="What your clients see" note="Pictures of the separate client app, with sample data.">
      <div className="mb-3 flex flex-wrap gap-2">{PAGES.map(([n], j) => <button key={n} type="button" aria-pressed={i === j} className={i === j ? gold : plain} onClick={() => setI(j)}>{n}</button>)}</div>
      <p className="mb-2 text-sm">{text}</p>
      <img src={src} alt={`Client app: ${name}`} className="w-full rounded-lg border border-border" />
    </Card>
  );
}
