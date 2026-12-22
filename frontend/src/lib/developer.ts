import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

/**
 * Developer mode = the existing dev lock (same password as AnkhReflect, GET /api/dev/ankhreflect).
 * In the client view these tabs/routes are hidden; in developer mode they are shown. UI visibility only —
 * server-side authorization by tier (Plan 2 Part B) is the real restriction. Fail closed: locked until proven open.
 */
export const DEV_ONLY_PATHS = ["/orderflow", "/lab", "/journal", "/backtest", "/clients"]; // D199: Backtest too; clients = owner only

export function useDeveloperQuery() {
  return useQuery({
    queryKey: ["dev-ankh"],
    queryFn: () => api<{ unlocked: boolean }>("/api/dev/ankhreflect"),
    retry: false,
  });
}

export function visibleNav<T extends { to: string }>(nav: readonly T[], developer: boolean): T[] {
  return developer ? [...nav] : nav.filter((n) => !DEV_ONLY_PATHS.includes(n.to));
}
