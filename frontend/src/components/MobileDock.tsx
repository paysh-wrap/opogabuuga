import { useState } from "react";
import { NavLink } from "react-router-dom";

/** D93: phone-only bottom dock: 5 items + "More" (sheet with every page the top strip has, which is hidden on phones). */
const DOCK = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/today", label: "Today" },
  { to: "/strategy", label: "Strategy" },
  { to: "/trade", label: "Trade" },
  { to: "/automation", label: "Safety" },
];

export default function MobileDock({ nav = [] }: { nav?: { to: string; label: string }[] }) {
  const [open, setOpen] = useState(false);
  const rest = nav.filter((n) => !DOCK.some((d) => d.to === n.to));
  return (
    <>
      {open && (
        <div className="mission-more" data-testid="dock-more-sheet">
          {rest.map((n) => <NavLink key={n.to} to={n.to} onClick={() => setOpen(false)}>{n.label}</NavLink>)}
        </div>
      )}
      <nav aria-label="Quick" className="mission-dock">
        {DOCK.map((d) => (
          <NavLink key={d.to} to={d.to} onClick={() => setOpen(false)} className={({ isActive }) => (isActive ? "on" : "")}>{d.label}</NavLink>
        ))}
        <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)} data-testid="dock-more">More</button>
      </nav>
    </>
  );
}
