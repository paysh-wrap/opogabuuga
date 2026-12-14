import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";
import App from "./app/App";
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "./index.css";
import "./mission.css";
import "./finish.css"; // D117 refined finish
import "./variants.css"; // optional style variants (html[data-style])
import "./polish.css"; // UI polish 2026-11-24; loaded last
import "./luxe.css"; // luxe depth + motion layer; after polish
import "./fancy.css"; // final polish: gradient borders, glass, nav ink, rings
import "./motion/hyperframes.css"; // HyperFrames design + motion layer; last
import "./motion/mobile3d.css"; // D228: full options on phones + 3D polish
import "./motion/world3d.css"; // D228 max 3D: fx tiers, holographic tiles, 3D nav, page transitions; last
import { installFancy } from "./fancy";
import { installLuxe } from "./luxe";
import { applyStyle } from "./style-switch";
import { installFx } from "./motion/fx";
import { captureHelper } from "./lib/clientHelper";

captureHelper(); // D239: local add-on helper address from the client app (hidden setup card)
installFx(); // D228: html[data-fx] + data-motion before first paint
applyStyle();
installLuxe();
installFancy();

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: true } } });

// PWA: the worker caches the static app shell only (never /api). Needs a secure context (https or localhost).
if ("serviceWorker" in navigator && window.isSecureContext) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  });
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
