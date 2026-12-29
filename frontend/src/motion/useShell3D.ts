// D228 shell wiring, called once from Layout:
//  - fx tier + Motion toggle on <html> (fx.ts), gyro (useGyro.ts)
//  - html[data-modal="on"] while a modal dialog or the More sheet is open (page recedes, world pauses)
//  - 3D page transitions with the View Transitions API for nav / dock / More-sheet links (fallback: CSS m3d-enter)
import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { getTier, installFx, subscribeFx } from "./fx";
import { useGyro } from "./useGyro";

const MODAL = 'dialog[open], [role="dialog"][aria-modal="true"], [role="alertdialog"], [data-modal-sheet]';
const NAV_LINKS = 'nav[aria-label="Main"], .mission-dock, .mission-more';

type VTDoc = Document & { startViewTransition?: (cb: () => Promise<void> | void) => { finished: Promise<void> } };

export function vtAvailable(doc: Document = document): boolean {
  return typeof (doc as VTDoc).startViewTransition === "function" && getTier() !== "static";
}

export function installModalWatch(doc: Document = document): () => void {
  const root = doc.documentElement;
  const check = () => {
    const on = !!doc.querySelector(MODAL);
    if (on) root.dataset.modal = "on"; else delete root.dataset.modal;
  };
  const mo = new MutationObserver(check);
  mo.observe(doc.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["open", "aria-modal", "data-modal-sheet"] });
  check();
  return () => { mo.disconnect(); delete root.dataset.modal; };
}

export function useShell3D(order: string[]): void {
  const navigate = useNavigate();
  const nav = useRef(navigate);   // useNavigate changes identity per route; keep the listeners installed once
  nav.current = navigate;
  useGyro();
  useEffect(() => {
    installFx();
    const root = document.documentElement;
    const mark = () => { if (vtAvailable()) root.dataset.vt = "on"; else delete root.dataset.vt; };
    mark();
    const unFx = subscribeFx(mark);
    const unModal = installModalWatch();
    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as Element | null)?.closest?.<HTMLAnchorElement>("a[href]");
      if (!a || a.target || !a.closest(NAV_LINKS) || !vtAvailable()) return;
      const url = new URL(a.href, window.location.href);
      if (url.origin !== window.location.origin || url.pathname === window.location.pathname) return;
      e.preventDefault();   // capture phase: React Router's Link sees defaultPrevented and leaves the navigation to us
      const from = order.indexOf(window.location.pathname), to = order.indexOf(url.pathname);
      root.dataset.vtDir = to >= from ? "fwd" : "back";
      const title = document.title;
      const vt = (document as VTDoc).startViewTransition!(() => new Promise<void>((resolve) => {
        nav.current(url.pathname + url.search + url.hash);
        const t0 = performance.now();
        // resolve once the new page has rendered (its "Paytience · <Page>" title is set) or after 600 ms.
        // setTimeout, not rAF: rendering (and so rAF) is paused while a view transition waits for its DOM update.
        const wait = () => (document.title !== title || performance.now() - t0 > 600) ? setTimeout(resolve, 16) : setTimeout(wait, 16);
        setTimeout(wait, 16);
      }));
      for (const p of [vt.finished, (vt as unknown as { ready?: Promise<void> }).ready]) p?.catch(() => undefined);   // skipped / aborted: the page still navigated
    };
    document.addEventListener("click", onClick, true);
    return () => { unFx(); unModal(); document.removeEventListener("click", onClick, true); delete root.dataset.vt; };
  }, [order]);
}
