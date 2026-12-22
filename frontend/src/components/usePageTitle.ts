import { useEffect } from "react";
import { BRAND } from "../lib/brand";

export function usePageTitle(page: string): void {
  useEffect(() => {
    document.title = `${BRAND} · ${page}`;
  }, [page]);
}
