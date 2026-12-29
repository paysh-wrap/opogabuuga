import { Suspense, useEffect, useRef } from "react";
import { NavLink, Outlet } from "react-router-dom";
import Header from "./Header";
import SafetyBanners from "./SafetyBanners";
import { UpdateBanner } from "./UpdatePanel";
import MobileDock from "./MobileDock";
import { BuildFooter, StaleUiBanner } from "./BuildGuard";
import { AuroraBackground, World3D } from "../motion";
import { RailIcon } from "./RailIcon";
import { useShell3D } from "../motion/useShell3D";
import { useDeveloperQuery, visibleNav } from "../lib/developer";

const NAV = [
  { to: "/dashboard", label: "Dashboard", group: "Trade" },
  { to: "/today", label: "Today", group: "Trade" },
  { to: "/signals", label: "Signals", group: "Trade" },
  { to: "/trade", label: "Trade", group: "Trade" },
  { to: "/accounts", label: "Accounts", group: "Money" },
  { to: "/strategy", label: "Strategy", group: "Setup" },
  { to: "/backtest", label: "Backtest", group: "Review" },
  { to: "/lab", label: "Lab", group: "Review" },
  { to: "/replay", label: "Replay", group: "Review" },
  { to: "/orderflow", label: "Order Flow", group: "Trade" },
  { to: "/automation", label: "Automation", group: "Setup" },
  { to: "/risk", label: "Risk", group: "Setup" },
  { to: "/payouts", label: "Payouts", group: "Money" },
  { to: "/connections", label: "Connections", group: "Setup" },
  { to: "/journal", label: "Journal & Logs", group: "Review" },
  { to: "/settings", label: "Settings", group: "Setup" },
  { to: "/clients", label: "Clients", group: "Money" },
];
const GROUPS = ["Trade", "Money", "Setup", "Review"];
const NAV_ORDER = GROUPS.flatMap((g) => NAV.filter((n) => n.group === g).map((n) => n.to));   // page-transition direction = menu order

export default function Layout() {
  useShell3D(NAV_ORDER);
  const chrome = useRef<HTMLDivElement>(null);
  useEffect(() => {   // the side rail starts under the header, whose height changes when its chips wrap
    const el = chrome.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => document.documentElement.style.setProperty("--chrome-h", `${el.offsetHeight}px`));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const developer = useDeveloperQuery().data?.unlocked === true;  // fail closed: client view until proven developer
  const nav = visibleNav(NAV, developer);
  return (
    <div className="mission min-h-screen">
      <AuroraBackground />
      <World3D />
      <StaleUiBanner />
      <div className="app-chrome" ref={chrome}><Header /></div>
      <div className="vault-shell">
      <nav aria-label="Main" className="vault-rail hide-phone border-b border-border bg-card/40 px-4">
        <div className="nav-strip mx-auto flex max-w-6xl py-2 text-sm">
          {GROUPS.map((g) => {
            const items = nav.filter((n) => n.group === g);
            return items.length === 0 ? null : (
              <div key={g} className="rail-group" role="group" aria-label={g}>
                <span className="rail-head" aria-hidden>{g}</span>
                {items.map((n) => (
                  <NavLink key={n.to} to={n.to} className={({ isActive }) => `shrink-0 whitespace-nowrap ${isActive ? "font-semibold text-gold" : "text-blue"}`}>
                    <RailIcon to={n.to} />{n.label}
                  </NavLink>
                ))}
              </div>
            );
          })}
        </div>
      </nav>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <SafetyBanners />
        <UpdateBanner />
        <Suspense fallback={<p className="p-6" role="status">Loading…</p>}>
          <Outlet />
        </Suspense>
      </main>
      </div>
      <BuildFooter />
      <MobileDock nav={nav} />
    </div>
  );
}
