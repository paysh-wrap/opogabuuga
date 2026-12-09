// Paytience 3D backdrop (D228). Three.js particle field in the theme's gold + blue, behind every page.
// Off when the user asks for reduced motion, when WebGL is missing, and paused while the tab is hidden. Decorative only (aria-hidden).
import { useEffect, useRef } from "react";
import { reducedMotion } from "./prefs";
import { theme } from "../lib/theme";

function webgl(): boolean {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

export default function Scene3D() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const host = ref.current;
    if (!host || reducedMotion() || !webgl()) return;
    let stop = () => {};
    let cancelled = false;
    void import("three").then((T) => {
      if (cancelled) return;
      const renderer = new T.WebGLRenderer({ antialias: false, alpha: true, powerPreference: "low-power" });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
      host.appendChild(renderer.domElement);
      const scene = new T.Scene();
      const cam = new T.PerspectiveCamera(60, 1, 0.1, 100);
      cam.position.z = 14;
      const phone = window.innerWidth < 640;
      const N = phone ? 700 : 1800;
      const pos = new Float32Array(N * 3), col = new Float32Array(N * 3);
      const gold = new T.Color(theme.gold), blue = new T.Color(theme.blue);
      for (let i = 0; i < N; i++) {
        // a wide, shallow galaxy disc: radius 2-18, thin in z
        const r = 2 + Math.pow(Math.random(), 0.7) * 16, a = Math.random() * Math.PI * 2 + r * 0.35;
        pos.set([Math.cos(a) * r, (Math.random() - 0.5) * 1.6, Math.sin(a) * r], i * 3);
        const c = Math.random() < 0.35 ? gold : blue;
        col.set([c.r, c.g, c.b], i * 3);
      }
      const geo = new T.BufferGeometry();
      geo.setAttribute("position", new T.BufferAttribute(pos, 3));
      geo.setAttribute("color", new T.BufferAttribute(col, 3));
      const mat = new T.PointsMaterial({ size: phone ? 0.09 : 0.07, vertexColors: true, transparent: true, opacity: 0.55, depthWrite: false, blending: T.AdditiveBlending });
      const pts = new T.Points(geo, mat);
      pts.rotation.x = 1.05;
      scene.add(pts);
      // medium-intensity centrepiece: a slow gold wireframe core with a blue inner shell, fogged into the distance
      scene.fog = new T.FogExp2(0x070b18, 0.045);
      const coreGeo = new T.IcosahedronGeometry(phone ? 2.1 : 2.6, 1);
      const coreMat = new T.MeshBasicMaterial({ color: gold, wireframe: true, transparent: true, opacity: 0.16 });
      const core = new T.Mesh(coreGeo, coreMat);
      const shellGeo = new T.IcosahedronGeometry(phone ? 1.4 : 1.75, 0);
      const shellMat = new T.MeshBasicMaterial({ color: blue, wireframe: true, transparent: true, opacity: 0.22 });
      const shell = new T.Mesh(shellGeo, shellMat);
      const coreGroup = new T.Group(); coreGroup.add(core, shell);
      coreGroup.position.set(phone ? 0 : 5.5, phone ? 3.5 : 1.2, -2);
      scene.add(coreGroup);
      let scrollY = 0;
      const scroll = () => { scrollY = window.scrollY; };
      const size = () => { const w = window.innerWidth, h = window.innerHeight; renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); };
      size();
      let mx = 0, my = 0;
      const move = (e: PointerEvent) => { mx = e.clientX / window.innerWidth - 0.5; my = e.clientY / window.innerHeight - 0.5; };
      let raf = 0, last = performance.now();
      const frameMs = phone ? 33 : 0;   // phones: 30 fps cap (battery); desktop: display rate
      const tick = (t: number) => {
        raf = requestAnimationFrame(tick);
        if (frameMs && t - last < frameMs) return;
        const dt = Math.min(0.05, (t - last) / 1000); last = t;
        pts.rotation.z += dt * 0.025;
        core.rotation.x += dt * 0.08; core.rotation.y += dt * 0.11;
        shell.rotation.x -= dt * 0.12; shell.rotation.z += dt * 0.07;
        coreGroup.position.y += ((phone ? 3.5 : 1.2) + scrollY * 0.004 - coreGroup.position.y) * 0.05;   // scroll depth
        cam.position.x += (mx * 2.2 - cam.position.x) * 0.03;
        cam.position.y += (-my * 1.4 - cam.position.y) * 0.03;
        cam.lookAt(0, 0, 0);
        renderer.render(scene, cam);
      };
      const vis = () => { cancelAnimationFrame(raf); if (!document.hidden) { last = performance.now(); raf = requestAnimationFrame(tick); } };
      window.addEventListener("resize", size);
      window.addEventListener("pointermove", move, { passive: true });
      window.addEventListener("scroll", scroll, { passive: true });
      document.addEventListener("visibilitychange", vis);
      vis();
      stop = () => {
        cancelAnimationFrame(raf);
        window.removeEventListener("resize", size); window.removeEventListener("pointermove", move); window.removeEventListener("scroll", scroll);
        document.removeEventListener("visibilitychange", vis);
        geo.dispose(); mat.dispose(); coreGeo.dispose(); coreMat.dispose(); shellGeo.dispose(); shellMat.dispose(); renderer.dispose(); renderer.domElement.remove();
      };
    }).catch(() => { /* decorative: no 3D if the chunk fails to load */ });
    return () => { cancelled = true; stop(); };
  }, []);
  return <div ref={ref} className="hf-scene3d" aria-hidden data-testid="scene3d" />;
}
