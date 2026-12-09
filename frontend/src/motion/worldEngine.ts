// D228 World3D engine (lazy chunk: three + postprocessing never reach the main bundle).
// Three parallax particle layers (far stars, galaxy disc, near dust) drawn as soft round additive points with size attenuation,
// gold when near / blue when far, drifting in the vertex shader. Desktop: UnrealBloomPass at half resolution.
// Phones: a second, larger, low-alpha copy of the disc fakes the bloom. Adaptive governor: slow frames → half the particles,
// then no bloom. The vault core (MLL room / DLL left / eval / state) is driven only by real values (vault.ts); unknown = neutral.
import * as T from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { theme, mission } from "../lib/theme";
import { tiltInput } from "./tilt";
import { vaultTargets, type VaultValues } from "./vault";

export interface WorldCtl { setVault(v: VaultValues): void; setPaused(p: boolean): void; dispose(): void }
export interface WorldOpts { tier: "full" | "phone"; dolly: boolean }

const POINT_VS = /* glsl */ `
uniform float uTime; uniform float uPix; uniform float uScale; uniform float uAlpha; uniform float uDrift;
uniform vec3 uGold; uniform vec3 uBlue;
attribute float aSeed; attribute float aSize;
varying vec3 vColor; varying float vAlpha;
void main() {
  vec3 p = position;
  float t = uTime * 0.06 + aSeed * 6.2831;
  // curl-ish drift: three phase-shifted sines, divergence-free enough to read as a slow current
  p.x += sin(t + p.y * 0.31) * uDrift;
  p.y += cos(t * 1.27 + p.z * 0.29) * uDrift * 0.7;
  p.z += sin(t * 0.83 + p.x * 0.27) * uDrift;
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  float depth = clamp((-mv.z - 5.0) / 30.0, 0.0, 1.0);
  vColor = mix(uGold, uBlue, smoothstep(0.12, 0.7, depth + (aSeed - 0.5) * 0.35));
  vAlpha = uAlpha * (1.0 - depth * 0.6);
  gl_PointSize = aSize * uPix * uScale / max(0.5, -mv.z);
  gl_Position = projectionMatrix * mv;
}`;
const POINT_FS = /* glsl */ `
varying vec3 vColor; varying float vAlpha;
void main() {
  float d = length(gl_PointCoord - 0.5);
  float a = smoothstep(0.5, 0.0, d);
  a = a * a;
  gl_FragColor = vec4(vColor * a * vAlpha, a * vAlpha);
}`;
const SHELL_VS = /* glsl */ `
varying vec3 vN; varying vec3 vV;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz);
  gl_Position = projectionMatrix * mv;
}`;
const SHELL_FS = /* glsl */ `
uniform float uRoom; uniform float uState; uniform vec3 uGold; uniform vec3 uBlue; uniform float uFade;
varying vec3 vN; varying vec3 vV;
void main() {
  float rim = pow(1.0 - abs(dot(vN, vV)), 2.2);
  vec3 c = mix(uBlue, uGold, smoothstep(0.15, 0.8, uRoom));
  float k = (0.25 + 0.75 * uRoom) * rim;
  // stopped (blocked / paused): flat gold, no rim glow
  float stopped = step(1.5, uState);
  c = mix(c, uGold, stopped);
  k = mix(k, 0.22, stopped);
  gl_FragColor = vec4(c * k * uFade, k * uFade);
}`;

interface Layer { pts: T.Points; geo: T.BufferGeometry; mat: T.ShaderMaterial; par: number; n: number; group: T.Group }

export function startWorld(host: HTMLElement, opts: WorldOpts): WorldCtl {
  const phone = opts.tier === "phone";
  const renderer = new T.WebGLRenderer({ antialias: false, alpha: false, powerPreference: phone ? "low-power" : "high-performance" });
  const dpr = Math.min(window.devicePixelRatio || 1, phone ? 1.25 : 1.75);
  renderer.setPixelRatio(dpr);
  renderer.setClearColor(new T.Color(mission.bg), 1);
  renderer.domElement.setAttribute("aria-hidden", "true");
  host.appendChild(renderer.domElement);

  const scene = new T.Scene();
  scene.background = new T.Color(mission.bg);   // explicit background: correct colour through the bloom composer too
  const cam = new T.PerspectiveCamera(58, 1, 0.1, 200);
  const camZ = 14;
  cam.position.z = opts.dolly ? 24 : camZ;
  const gold = new T.Color(theme.gold), blue = new T.Color(theme.blue), goldLight = new T.Color(theme.goldLight);

  const common = () => ({ uTime: { value: 0 }, uPix: { value: dpr * window.innerHeight * 0.5 }, uGold: { value: gold }, uBlue: { value: blue } });
  const layers: Layer[] = [];
  function layer(n: number, place: (i: number, out: number[]) => void, size: [number, number], alpha: number, drift: number, par: number): Layer {
    const pos = new Float32Array(n * 3), seed = new Float32Array(n), sz = new Float32Array(n), v = [0, 0, 0];
    for (let i = 0; i < n; i++) {
      place(i, v); pos.set(v, i * 3);
      seed[i] = Math.random();
      sz[i] = size[0] + Math.random() * (size[1] - size[0]);
    }
    const geo = new T.BufferGeometry();
    geo.setAttribute("position", new T.BufferAttribute(pos, 3));
    geo.setAttribute("aSeed", new T.BufferAttribute(seed, 1));
    geo.setAttribute("aSize", new T.BufferAttribute(sz, 1));
    const mat = new T.ShaderMaterial({
      uniforms: { ...common(), uScale: { value: 1 }, uAlpha: { value: alpha }, uDrift: { value: drift } },
      vertexShader: POINT_VS, fragmentShader: POINT_FS, transparent: true, depthWrite: false, blending: T.AdditiveBlending,
    });
    const pts = new T.Points(geo, mat);
    const group = new T.Group(); group.add(pts); scene.add(group);
    const l = { pts, geo, mat, par, n, group };
    layers.push(l);
    return l;
  }
  const counts = phone ? { far: 260, disc: 520, dust: 120 } : { far: 900, disc: 1800, dust: 300 };
  // far stars: a shell far behind
  layer(counts.far, (_, o) => {
    const u = Math.random() * 2 - 1, a = Math.random() * Math.PI * 2, r = 45 + Math.random() * 25, s = Math.sqrt(1 - u * u);
    o[0] = Math.cos(a) * s * r; o[1] = u * r * 0.6; o[2] = -Math.abs(Math.sin(a) * s * r) - 10;
  }, [0.35, 0.9], 0.7, 0.4, 0.12);
  // galaxy disc: wide, shallow, spiral-biased
  const disc = layer(counts.disc, (_, o) => {
    const r = 2 + Math.pow(Math.random(), 0.7) * 17, a = Math.random() * Math.PI * 2 + r * 0.35;
    o[0] = Math.cos(a) * r; o[1] = (Math.random() - 0.5) * 1.5 * (1 - r / 22); o[2] = Math.sin(a) * r;
  }, [0.16, 0.42], 0.75, 0.35, 0.45);
  disc.pts.rotation.x = 1.05;
  // near dust: few, big, soft, close to the camera
  layer(counts.dust, (_, o) => {
    o[0] = (Math.random() - 0.5) * 26; o[1] = (Math.random() - 0.5) * 16; o[2] = 2 + Math.random() * 8;
  }, [0.22, 0.55], 0.3, 0.6, 1.0);
  // phones: fake bloom = the disc again, 3x bigger and very faint (shares the geometry)
  let glow: T.Points | null = null, glowMat: T.ShaderMaterial | null = null;
  if (phone) {
    glowMat = disc.mat.clone();
    glowMat.uniforms.uScale!.value = 3.4; glowMat.uniforms.uAlpha!.value = 0.1;
    glow = new T.Points(disc.geo, glowMat);
    glow.rotation.x = disc.pts.rotation.x;
    disc.group.add(glow);
  }

  // ---------- vault core ----------
  const R = phone ? 1.7 : 2.3;
  const U = { uRoom: { value: 0.75 }, uDll: { value: 1 }, uEval: { value: 0 }, uState: { value: 0 }, uFade: { value: 1 }, uGold: { value: gold }, uBlue: { value: blue } };
  const core = new T.Group();
  const latticeGeo = new T.IcosahedronGeometry(R, 1);
  const latticeMat = new T.MeshBasicMaterial({ color: gold.clone(), wireframe: true, transparent: true, opacity: 0.22, blending: T.AdditiveBlending, depthWrite: false });
  const lattice = new T.Mesh(latticeGeo, latticeMat);
  const shellGeo = new T.SphereGeometry(R * 1.04, 48, 32);
  const shellMat = new T.ShaderMaterial({ uniforms: U, vertexShader: SHELL_VS, fragmentShader: SHELL_FS, transparent: true, depthWrite: false, blending: T.AdditiveBlending });
  const shell = new T.Mesh(shellGeo, shellMat);
  const innerGeo = new T.IcosahedronGeometry(R * 0.62, 0);
  const innerMat = new T.MeshBasicMaterial({ color: blue.clone(), wireframe: true, transparent: true, opacity: 0.3, blending: T.AdditiveBlending, depthWrite: false });
  const inner = new T.Mesh(innerGeo, innerMat);
  // DLL used → a gold fill disc rises inside the core (clipped to the sphere by scaling)
  const fillGeo = new T.CircleGeometry(1, 48);
  const fillMat = new T.MeshBasicMaterial({ color: gold.clone(), transparent: true, opacity: 0.22, side: T.DoubleSide, blending: T.AdditiveBlending, depthWrite: false });
  const fill = new T.Mesh(fillGeo, fillMat);
  fill.rotation.x = -Math.PI / 2;
  // eval progress → an orbiting gold ring that closes
  const RING_N = 160;
  const ringPts: number[] = [];
  for (let i = 0; i <= RING_N; i++) { const a = (i / RING_N) * Math.PI * 2 - Math.PI / 2; ringPts.push(Math.cos(a) * R * 1.45, Math.sin(a) * R * 1.45, 0); }
  const ringGeo = new T.BufferGeometry();
  ringGeo.setAttribute("position", new T.Float32BufferAttribute(ringPts, 3));
  const ringMat = new T.LineBasicMaterial({ color: goldLight.clone(), transparent: true, opacity: 0.85, blending: T.AdditiveBlending, depthWrite: false });
  const ring = new T.Line(ringGeo, ringMat);
  const ringPivot = new T.Group(); ringPivot.rotation.x = 1.15; ringPivot.add(ring);
  const spin = new T.Group(); spin.add(lattice, inner);
  core.add(spin, shell, fill, ringPivot);
  core.position.set(phone ? 0 : 6, phone ? -4 : 1.2, -2);
  scene.add(core);

  // eased uniforms: a data change eases over 1.2 s; nothing else moves them
  const from = { uRoom: 0.75, uDll: 1, uEval: 0 }, to = { ...from };
  let easeStart = -1e9, stateTarget = 0;
  const ease = (x: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3);

  // ---------- bloom (desktop) ----------
  let composer: EffectComposer | null = null, bloom: UnrealBloomPass | null = null, useBloom = !phone;
  if (!phone) {
    composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, cam));
    bloom = new UnrealBloomPass(new T.Vector2(256, 256), 0.6, 0.35, 0.3);
    composer.addPass(bloom);
    composer.addPass(new OutputPass());
  }

  const size = () => {
    const w = window.innerWidth, h = window.innerHeight;
    renderer.setSize(w, h, false);
    composer?.setSize(w, h);
    bloom?.setSize(Math.round((w * dpr) / 2), Math.round((h * dpr) / 2));   // half resolution bloom
    cam.aspect = w / h; cam.updateProjectionMatrix();
    for (const l of layers) l.mat.uniforms.uPix!.value = dpr * h * 0.5;
    if (glowMat) glowMat.uniforms.uPix!.value = dpr * h * 0.5;
  };
  size();

  let mx = 0, my = 0;
  const move = (e: PointerEvent) => { if (e.pointerType !== "mouse") return; mx = e.clientX / window.innerWidth - 0.5; my = e.clientY / window.innerHeight - 0.5; };

  // core placement: behind the Today hero P&L when it is on screen ([data-vault-anchor]), else a resting spot.
  const tmp = new T.Vector3(), dir = new T.Vector3(), aim = new T.Vector3(core.position.x, core.position.y, -2);
  function placeCore() {
    const a = document.querySelector<HTMLElement>("[data-vault-anchor]");
    let sx: number, sy: number, show = 1;
    const w = window.innerWidth, h = window.innerHeight;
    if (a) {
      const r = a.getBoundingClientRect();
      sx = r.left + r.width * (phone ? 0.5 : 0.72); sy = r.top + r.height * 0.5;
      if (r.bottom < 0 || r.top > h) show = 0.35;
    } else { sx = phone ? w * 0.5 : w * 0.8; sy = phone ? h * 0.72 : h * 0.42; show = 0.6; }
    if (phone) sy = Math.max(sy, 190);   // keep the bright core clear of the sticky header + nav strip
    tmp.set((sx / w) * 2 - 1, -(sy / h) * 2 + 1, 0.5).unproject(cam);
    dir.copy(tmp).sub(cam.position).normalize();
    const t = (-2 - cam.position.z) / dir.z;
    aim.copy(cam.position).addScaledVector(dir, t);
    U.uFade.value += ((phone ? 0.75 : 1) * show - U.uFade.value) * 0.08;
  }

  // ---------- loop + adaptive governor ----------
  const t0 = performance.now();
  let raf = 0, last = t0, lastDraw = 0, paused = false, disposed = false;
  let govSum = 0, govN = 0, govStart = performance.now(), govStep = 0;
  const frameMs = phone ? 33 : 0;   // phones: 30 fps cap
  const dollyStart = performance.now();
  const tick = (now: number) => {
    raf = requestAnimationFrame(tick);
    const raw = now - last; last = now;
    // governor: average raw frame interval over 2 s windows
    govSum += raw; govN++;
    if (now - govStart > 2000) {
      if (govSum / govN > 20 && govStep < 2) {
        govStep++;
        if (govStep === 1) for (const l of layers) l.geo.setDrawRange(0, Math.floor(l.n / 2));
        if (govStep === 2) { useBloom = false; if (glow) glow.visible = false; }
      }
      govSum = 0; govN = 0; govStart = now;
    }
    if (frameMs && now - lastDraw < frameMs) return;
    const dt = Math.min(0.05, (now - (lastDraw || now)) / 1000); lastDraw = now;
    const time = (now - t0) / 1000;
    for (const l of layers) l.mat.uniforms.uTime!.value = time;
    if (glowMat) glowMat.uniforms.uTime!.value = time;

    // vault easing (1.2 s, data changes only)
    const k = ease((now - easeStart) / 1200);
    U.uRoom.value = from.uRoom + (to.uRoom - from.uRoom) * k;
    U.uDll.value = from.uDll + (to.uDll - from.uDll) * k;
    U.uEval.value = from.uEval + (to.uEval - from.uEval) * k;
    U.uState.value = stateTarget;
    const stopped = stateTarget === 2;
    const room = U.uRoom.value;
    core.scale.setScalar(0.62 + 0.38 * room);
    const c = latticeMat.color.copy(blue).lerp(gold, Math.min(1, Math.max(0, (room - 0.15) / 0.65)));
    if (stopped) c.copy(gold);
    const fade = U.uFade.value;
    latticeMat.opacity = (stopped ? 0.18 : 0.1 + 0.18 * room) * fade;
    innerMat.opacity = (stopped ? 0.12 : 0.3) * fade;
    fillMat.opacity = 0.22 * fade; ringMat.opacity = 0.85 * fade;
    const used = 1 - U.uDll.value;               // DLL used 0..1 → fill plane rises from the bottom
    const y = -R + 2 * R * used, rr = Math.sqrt(Math.max(0, R * R - y * y)) * 0.98;
    fill.position.y = y; fill.scale.setScalar(Math.max(0.001, rr)); fill.visible = used > 0.005;
    ringGeo.setDrawRange(0, Math.round(U.uEval.value * RING_N) + (U.uEval.value > 0.001 ? 1 : 0));
    if (!stopped) {
      spin.rotation.y += dt * 0.16; spin.rotation.x += dt * 0.06; inner.rotation.z -= dt * 0.12;
      ringPivot.rotation.z += dt * 0.22;
      disc.pts.rotation.z += dt * 0.02; if (glow) glow.rotation.z = disc.pts.rotation.z;
    }
    placeCore();
    core.position.lerp(aim, 0.25);

    // camera: dolly-in once per session, then pointer / gyro / touch parallax
    if (opts.dolly) { const d = ease((now - dollyStart) / 1800); cam.position.z = 24 + (camZ - 24) * d; if (d >= 1) opts.dolly = false; }
    const px = tiltInput.active ? tiltInput.x * 0.5 : mx, py = tiltInput.active ? tiltInput.y * 0.5 : my;
    cam.position.x += (px * 2.2 - cam.position.x) * 0.04;
    cam.position.y += (-py * 1.4 - cam.position.y) * 0.04;
    cam.lookAt(0, 0, 0);
    for (const l of layers) { l.group.position.x = -cam.position.x * (l.par - 0.3); l.group.position.y = -cam.position.y * (l.par - 0.3); }
    if (composer && useBloom) composer.render(); else renderer.render(scene, cam);
  };
  const run = () => {
    cancelAnimationFrame(raf);
    if (!paused && !disposed && !document.hidden) { last = performance.now(); govStart = last; govSum = 0; govN = 0; raf = requestAnimationFrame(tick); }
  };
  window.addEventListener("resize", size);
  window.addEventListener("pointermove", move, { passive: true });
  document.addEventListener("visibilitychange", run);
  run();

  return {
    setVault(v) {
      const tg = vaultTargets(v);
      from.uRoom = U.uRoom.value; from.uDll = U.uDll.value; from.uEval = U.uEval.value;
      if (tg.uRoom === to.uRoom && tg.uDll === to.uDll && tg.uEval === to.uEval && tg.uState === stateTarget) return;
      to.uRoom = tg.uRoom; to.uDll = tg.uDll; to.uEval = tg.uEval; stateTarget = tg.uState;
      easeStart = performance.now();
    },
    setPaused(p) { paused = p; run(); },
    dispose() {
      disposed = true;
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", size); window.removeEventListener("pointermove", move);
      document.removeEventListener("visibilitychange", run);
      for (const l of layers) { l.geo.dispose(); l.mat.dispose(); }
      glowMat?.dispose();
      for (const d of [latticeGeo, latticeMat, shellGeo, shellMat, innerGeo, innerMat, fillGeo, fillMat, ringGeo, ringMat]) d.dispose();
      bloom?.dispose(); composer?.dispose();
      renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove();
    },
  };
}
