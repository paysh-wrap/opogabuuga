// Menu glyphs, drawn for this app (24x24 strokes). Decorative: the link text is the name.
const D: Record<string, string> = {
  "/dashboard": "M4 20V11h4v9M10 20V4h4v16M16 20v-7h4v7", "/today": "M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8",
  "/signals": "M12 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2M8.5 15.5a5 5 0 0 1 0-7M15.5 8.5a5 5 0 0 1 0 7M5.6 18.4a9 9 0 0 1 0-12.8M18.4 5.6a9 9 0 0 1 0 12.8",
  "/trade": "M4 8h14l-4-4M20 16H6l4 4", "/orderflow": "M4 6h10M4 10h16M4 14h7M4 18h13",
  "/accounts": "M3 7h18v12H3zM3 11h18M7 15h4", "/payouts": "M12 3v18M16.5 7.5C15.5 6 14 5.5 12 5.5c-2.500 0-4.500 1.200-4.500 3.200 0 4.300 9 2.300 9 6.600 0 2-2 3.200-4.500 3.200-2 0-3.700-.7-4.700-2.200",
  "/clients": "M9 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7M2.500 20c0-3.600 2.900-6 6.500-6s6.500 2.400 6.500 6M16 4.500a3.500 3.500 0 0 1 0 6.300M18 14.500c2.200.8 3.500 2.700 3.500 5.500",
  "/strategy": "M12 3 21 12 12 21 3 12zM12 8l4 4-4 4-4-4z", "/automation": "M13 2 5 13h6l-1 9 9-12h-6z", "/risk": "M12 3l8 3v6c0 4.500-3.200 7.800-8 9-4.800-1.200-8-4.500-8-9V6zM9 12l2 2 4-4",
  "/connections": "M9 15l6-6M8 11l-2.500 2.500a3.500 3.500 0 0 0 5 5L13 16M11 8l2.500-2.500a3.500 3.500 0 0 1 5 5L16 13", "/settings": "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
  "/backtest": "M4 12a8 8 0 1 0 2.500-5.800M4 4v4h4M12 8v4l3 2", "/lab": "M9 3h6M10 3v6L4.500 19a1.500 1.500 0 0 0 1.300 2h12.400a1.500 1.500 0 0 0 1.300-2L14 9V3M7.500 15h9",
  "/replay": "M4 5v14M20 5 8 12l12 7z", "/journal": "M6 3h12v18H6zM9 8h6M9 12h6M9 16h3",
};
export function RailIcon({ to }: { to: string }) {
  return <svg className="rail-icon" aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={D[to] ?? "M12 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2"} /></svg>;
}
