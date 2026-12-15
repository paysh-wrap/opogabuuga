import { Suspense } from "react";
import { NavLink, Outlet } from "react-router-dom";
import Header from "./Header";
import SafetyBanners from "./SafetyBanners";
import { UpdateBanner } from "./UpdatePanel";
import MobileDock from "./MobileDock";
import ClientsLink from "./ClientsLink";
import { BuildFooter, StaleUiBanner } from "./BuildGuard";
import { AuroraBackground, World3D } from "../motion";
import { useShell3D } from "../motion/useShell3D";
import { useDeveloperQuery, visibleNav } from "../lib/developer";

const NAV = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/today", label: "Today" },
  { to: "/signals", label: "Signals" },
  { to: "/trade", label: "Trade" },
  { to: "/accounts", label: "Accounts" },
  { to: "/strategy", label: "Strategy" },
  { to: "/backtest", label: "Backtest" },
  { to: "/lab", label: "Lab" },
  { to: "/replay", label: "Replay" },
  { to: "/orderflow", label: "Order Flow" },
  { to: "/automation", label: "Automation" },
  { to: "/risk", label: "Risk" },
  { to: "/payouts", label: "Payouts" },
  { to: "/connections", label: "Connections" },
  { to: "/journal", label: "Journal & Logs" },
  { to: "/settings", label: "Settings" },
];
const NAV_ORDER = NAV.map((n) => n.to);   // page-transition direction (D228)

export default function Layout() {
  useShell3D(NAV_ORDER);
  const developer = useDeveloperQuery().data?.unlocked === true;  // fail closed: client view until proven developer
  const nav = visibleNav(NAV, developer);
  return (
    <div className="mission min-h-screen">
      <AuroraBackground />
      <World3D />
      <StaleUiBanner />
      <div className="app-chrome">
      <Header />
      <nav aria-label="Main" className="hide-phone border-b border-border bg-card/40 px-4">
        <ul className="nav-strip mx-auto flex max-w-6xl py-2 text-sm">
          {nav.map((n) => (
            <li key={n.to} className="shrink-0 whitespace-nowrap">
              <NavLink to={n.to} className={({ isActive }) => (isActive ? "font-semibold text-gold" : "text-blue")}>
                {n.label}
              </NavLink>
            </li>
          ))}
          {developer && (
            <li className="shrink-0 whitespace-nowrap">
              <ClientsLink developer={developer} />
            </li>
          )}
        </ul>
      </nav>
      </div>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <SafetyBanners />
        <UpdateBanner />
        <Suspense fallback={<p className="p-6" role="status">Loading…</p>}>
          <Outlet />
        </Suspense>
      </main>
      <BuildFooter />
      <MobileDock nav={nav} />
    </div>
  );
}
