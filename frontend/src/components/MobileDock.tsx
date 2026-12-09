import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import { GyroChip, MotionToggle } from "../motion";

/** D93: phone-only bottom dock: 5 items + "More" (sheet with every page the top strip has).
 *  D228: curved glass shelf; the More sheet is a 3D drawer over a scrim and carries the Motion toggle + "Enable 3D motion". */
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
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [open]);
  return (
    <>
      {open && <div className="mission-scrim" aria-hidden onClick={() => setOpen(false)} data-testid="dock-scrim" />}
      {open && (
        <div className="mission-more" data-testid="dock-more-sheet" data-modal-sheet id="dock-more-sheet">
          {rest.map((n) => <NavLink key={n.to} to={n.to} onClick={() => setOpen(false)}>{n.label}</NavLink>)}
          <div className="mission-more-prefs">
            <MotionToggle />
            <GyroChip />
          </div>
        </div>
      )}
      <nav aria-label="Quick" className="mission-dock">
        {DOCK.map((d) => (
          <NavLink key={d.to} to={d.to} onClick={() => setOpen(false)} className={({ isActive }) => (isActive ? "on" : "")}>{d.label}</NavLink>
        ))}
        <button type="button" aria-expanded={open} aria-controls="dock-more-sheet" onClick={() => setOpen((o) => !o)} data-testid="dock-more">More</button>
      </nav>
    </>
  );
}
