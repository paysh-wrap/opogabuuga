// D229: TradingAgents reads each futures market through a stock/ETF proxy (it needs stock-style data): MNQ via QQQ,
// MGC via GLD. Show the market first so the advice reads as "MNQ", not "QQQ".
const MARKET: Record<string, string> = { QQQ: "MNQ", GLD: "MGC", SPY: "MES", DIA: "MYM" };

export function marketLabel(proxy: string): string {
  const base = proxy.split(".")[0] ?? proxy;
  const m = MARKET[base];
  return m ? `${m} (read via ${proxy})` : proxy;
}
