// The Vault 3D scene (lazy chunk). Decorative twin of the HTML account cards: every number here is also real text there.
// Strong PC: ~30 frames a second while the scene is on screen and the tab is open. Small PC (4 GB or 4 threads, often also running
// the chart app): moves for a few seconds after a touch or a change, then rests. Phone: frames only while something eases.
import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree, type ThreeEvent } from "@react-three/fiber";
import { Edges, Environment, Grid, Lightformer, MeshReflectorMaterial, RoundedBox, Sparkles } from "@react-three/drei";
import type { Group, Mesh, PointLight } from "three";
import { mission, theme } from "../../lib/theme";
import type { Tower } from "../../lib/vaultTowers";
import { Beam, CoreMaterial, Halo, Pulse } from "./glow";

const H = 3, NEUTRAL = 0.5, FLOOR = "#14224A", HAZE = "#0B1530";
const nav = navigator as Navigator & { deviceMemory?: number };
const SMALL_PC = (nav.deviceMemory ?? 8) <= 4 || (nav.hardwareConcurrency ?? 8) <= 4;
const REST_MS = 6000;
export interface SceneProps { towers: Tower[]; ribbon: { id: number; h: number }[]; selected: number | null; onSelect: (id: number) => void; phone: boolean }

function spot(i: number, n: number, perRow: number, gap: number): [number, number, number] {
  const row = Math.floor(i / perRow), inRow = Math.min(perRow, n - row * perRow);
  const x = (i % perRow - (inRow - 1) / 2) * gap;
  return [x, 0, -Math.abs(x) * 0.18 - row * 2.1];
}

/** Ease `cur` to `to`; asks for another frame until it arrives. */
function step(cur: number, to: number, dt: number, again: () => void): number {
  const next = cur + (to - cur) * (1 - Math.exp(-6 * Math.min(dt, 0.3)));
  if (Math.abs(to - next) < 0.001) return to;
  again();
  return next;
}

function TowerMesh({ t, at, on, i, onSelect }: { t: Tower; at: [number, number, number]; on: boolean; i: number; onSelect: (id: number) => void }) {
  const shell = useRef<Mesh>(null), fill = useRef<Mesh>(null), ring = useRef<Group>(null), root = useRef<Group>(null), gem = useRef<Group>(null);
  const v = useRef({ h: 0.02, f: 0.02, lift: 0, wait: i * 0.09 });
  const [hover, setHover] = useState(false);
  const invalidate = useThree((s) => s.invalidate);
  const known = t.room != null, stopped = t.state === "stopped", armed = t.state === "armed";
  const height = Math.max(0.06, (t.room ?? NEUTRAL) * H);
  const tone = stopped ? mission.line : armed ? theme.gold : theme.blue;
  useFrame(({ clock }, dt) => {
    const s = v.current;
    if (s.wait > 0) { s.wait -= Math.min(dt, 0.3); invalidate(); return; }   // towers rise one after another
    s.h = step(s.h, height, dt, invalidate);
    s.f = step(s.f, t.dll ?? 0, dt, invalidate);
    s.lift = step(s.lift, on ? 0.22 : hover ? 0.1 : 0, dt, invalidate);
    if (root.current) root.current.position.y = s.lift;
    if (shell.current) { shell.current.scale.y = s.h; shell.current.position.y = s.h / 2 + 0.12; }
    if (fill.current) { const f = Math.max(0.001, s.h * s.f * 0.96); fill.current.scale.y = f; fill.current.position.y = f / 2 + 0.13; }
    if (ring.current) ring.current.position.y = s.h + 0.5;
    if (gem.current) {
      gem.current.position.y = s.h + 0.5 + (stopped ? 0 : Math.sin(clock.elapsedTime * 1.3 + i) * 0.05);
      if (!stopped) gem.current.rotation.y = clock.elapsedTime * 0.7 + i;
    }
  });
  const click = (e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); if (e.delta < 6) onSelect(t.id); };
  return (
    <group position={at} onClick={click} onPointerOver={(e) => { e.stopPropagation(); setHover(true); document.body.style.cursor = "pointer"; }} onPointerOut={() => { setHover(false); document.body.style.cursor = ""; }}>
      {on && <><Pulse color={theme.gold} /><Beam color={stopped ? theme.blue : theme.goldLight} /></>}
      <group ref={root}>
        {known && !stopped && <Halo color={tone} size={height * 1.1 + 2.2} y={height / 2} k={on ? 0.5 : hover ? 0.4 : 0.22} />}
        <RoundedBox args={[1.2, 0.14, 1.2]} radius={0.05} position={[0, 0.05, 0]}>
          <meshStandardMaterial color={on ? theme.gold : mission.navOn} emissive={on ? theme.gold : "#000000"} emissiveIntensity={0.35} metalness={0.8} roughness={0.3} />
        </RoundedBox>
        <mesh ref={shell}>
          <boxGeometry args={[0.92, 1, 0.92]} />
          <meshPhysicalMaterial color={tone} transparent opacity={!known ? 0.04 : stopped ? 0.5 : 0.2} metalness={0.2} roughness={0.08} clearcoat={1} depthWrite={false} />
          <Edges color={stopped ? mission.lineStrong : armed ? theme.goldLight : theme.blueLight} />
        </mesh>
        <mesh ref={fill} visible={t.dll != null}>
          <boxGeometry args={[0.6, 1, 0.6]} />
          <CoreMaterial color={stopped ? mission.lineStrong : tone} hot={stopped ? mission.lineStrong : armed ? theme.goldLight : theme.blueLight} live={!stopped} />
        </mesh>
        {known && (
          <group ref={gem} scale={[1, 1.35, 1]}>
            <mesh><octahedronGeometry args={[0.17, 0]} /><meshStandardMaterial color={stopped ? mission.lineStrong : armed ? theme.goldLight : theme.blueLight} emissive={tone} emissiveIntensity={stopped ? 0 : 0.5} metalness={0.9} roughness={0.12} flatShading /></mesh>
          </group>
        )}
        {t.evalp != null && (
          <group ref={ring} rotation={[Math.PI / 2 - 0.55, 0, 0]}>
            <mesh><torusGeometry args={[0.52, 0.018, 8, 64]} /><meshBasicMaterial color={mission.lineStrong} /></mesh>
            {t.evalp > 0 && <mesh key={t.evalp}><torusGeometry args={[0.52, 0.05, 12, 64, Math.PI * 2 * t.evalp]} /><meshBasicMaterial color={theme.goldLight} toneMapped={false} /></mesh>}
          </group>
        )}
      </group>
    </group>
  );
}

function RibbonBar({ x, h, w, i }: { x: number; h: number; w: number; i: number }) {
  const g = useRef<Group>(null), s = useRef({ k: 0.01, wait: 0.5 + i * 0.05 });
  const invalidate = useThree((st) => st.invalidate);
  useFrame((_, dt) => {
    if (s.current.wait > 0) { s.current.wait -= Math.min(dt, 0.3); invalidate(); return; }
    s.current.k = step(s.current.k, 1, dt, invalidate);
    if (g.current) g.current.scale.y = s.current.k;
  });
  const up = h >= 0, len = Math.max(0.05, Math.abs(h) * 0.5);
  return (
    <group ref={g} position={[x, 0.62, 0]} scale={[1, 0.01, 1]}><RoundedBox args={[w, len, 0.14]} radius={0.02} position={[0, up ? len / 2 : -len / 2, 0]}>
      <meshStandardMaterial color={up ? theme.gold : theme.blue} emissive={up ? theme.gold : theme.blue} emissiveIntensity={0.4} metalness={0.5} roughness={0.25} />
    </RoundedBox></group>
  );
}

function Rig({ focus, width, depth }: { focus: number; width: number; depth: number }) {
  const cur = useRef({ x: 0, y: 5.4, z: 18, look: 0 });
  const invalidate = useThree((s) => s.invalidate);
  useFrame(({ camera, pointer, size }, dt) => {
    const c = cur.current, aspect = size.width / Math.max(1, size.height);
    const dist = Math.max(7.4, (width / 2 + 1.1) / (Math.tan((19 * Math.PI) / 180) * aspect)) + depth * 0.5;
    c.x = step(c.x, focus * 0.35 + pointer.x * 1.1, dt, invalidate);
    c.y = step(c.y, 4.1 + depth * 0.6 - pointer.y * 0.5, dt, invalidate);
    c.z = step(c.z, dist, dt, invalidate);
    c.look = step(c.look, focus * 0.25, dt, invalidate);
    camera.position.set(c.x, c.y, c.z);
    camera.lookAt(c.look, 1.3, -depth * 0.4);
  });
  return null;
}

export default function TowerScene({ towers, ribbon, selected, onSelect, phone }: SceneProps) {
  const lite = phone || SMALL_PC;
  const perRow = phone ? 4 : 8;
  const gap = phone ? 1.75 : towers.length > 5 ? 1.9 : 2.5;
  const spots = useMemo(() => towers.map((_, i) => spot(i, towers.length, perRow, gap)), [towers, perRow, gap]);
  const at = towers.findIndex((t) => t.id === selected);
  const cols = Math.min(perRow, towers.length), rows = Math.ceil(towers.length / perRow);
  const w = Math.min(0.3, (cols * gap) / Math.max(1, ribbon.length) * 0.7);
  return (
    <Canvas frameloop="demand" dpr={[1, lite ? 1.25 : 1.75]} camera={{ fov: 38, position: [0, 5.4, 18] }} gl={{ alpha: true, antialias: true, powerPreference: phone ? "low-power" : "default" }}
      style={{ touchAction: "pan-y" }}>
      <PointerWake />
      {!phone && <Ambient rest={SMALL_PC} wake={selected} />}
      <Rig focus={at >= 0 ? spots[at]![0] : 0} width={Math.max(cols * gap, 5)} depth={(rows - 1) * 2.1} />
      <fog attach="fog" args={[HAZE, 9 + rows, 24 + rows * 3]} />
      <ambientLight intensity={0.7} />
      <directionalLight position={[4, 8, 6]} intensity={1.6} color={theme.goldLight} />
      <pointLight position={[-7, 4, 3]} intensity={30} color={theme.blue} />
      {!phone && <Orbit />}
      <Environment resolution={64} frames={1}>
        <Lightformer intensity={2.2} color={theme.goldLight} position={[0, 5, 4]} scale={[8, 2, 1]} />
        <Lightformer intensity={1.6} color={theme.blue} position={[-6, 2, 0]} rotation-y={Math.PI / 2} scale={[6, 3, 1]} />
        <Lightformer intensity={1.2} color={theme.blueLight} position={[6, 2, 0]} rotation-y={-Math.PI / 2} scale={[6, 3, 1]} />
      </Environment>
      {towers.map((t, i) => <TowerMesh key={t.id} t={t} i={i} at={spots[i]!} on={t.id === selected} onSelect={onSelect} />)}
      <Sparkles count={lite ? 30 : 90} size={phone ? 2 : 3} speed={0.3} opacity={0.55} color={theme.goldLight} scale={[Math.max(cols * gap, 8) + 3, 4.5, 6]} position={[0, 2.4, -0.5]} />
      {ribbon.length > 0 && (
        <group position={[0, -0.12, 2.5]}>
          <mesh position={[0, 0.62, -0.02]}><boxGeometry args={[ribbon.length * w * 1.4 + 0.3, 0.015, 0.05]} /><meshBasicMaterial color={theme.blueLight} /></mesh>
          {ribbon.map((r, i) => <RibbonBar key={r.id} i={i} h={r.h} w={w} x={(i - (ribbon.length - 1) / 2) * w * 1.4} />)}
        </group>
      )}
      <Grid position={[0, -0.02, 0]} args={[40, 40]} cellSize={0.6} cellThickness={0.5} cellColor={mission.lineStrong} sectionSize={3} sectionThickness={1} sectionColor={theme.blue} fadeDistance={24} fadeStrength={2.2} infiniteGrid />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.03, 0]}>
        <circleGeometry args={[40, 64]} />
        {lite ? <meshStandardMaterial color={FLOOR} metalness={0.1} roughness={0.8} />
          : <MeshReflectorMaterial resolution={512} blur={[260, 80]} mixBlur={1} mixStrength={3} mirror={0.4} roughness={0.8} metalness={0.15} color={FLOOR} depthScale={0.6} />}
      </mesh>
    </Canvas>
  );
}

/** Slow life for the scene. Stops when it is scrolled away or the tab is hidden, so it never burns the GPU unseen. */
function Ambient({ rest, wake }: { rest: boolean; wake: number | null }) {
  const until = useRef(0);
  useEffect(() => { until.current = performance.now() + REST_MS; }, [wake]);
  const slow = useRef(false), late = useRef(0);
  const { gl, invalidate } = useThree();
  useEffect(() => {
    let seen = true;
    const io = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(([e]) => { seen = e?.isIntersecting ?? true; });
    io?.observe(gl.domElement);
    const touch = () => { until.current = performance.now() + REST_MS; };
    gl.domElement.addEventListener("pointermove", touch, { passive: true });
    const id = window.setInterval(() => { if (seen && !document.hidden && !slow.current && (!rest || performance.now() < until.current)) invalidate(); }, 33);
    return () => { window.clearInterval(id); io?.disconnect(); gl.domElement.removeEventListener("pointermove", touch); };
  }, [gl, invalidate, rest]);
  // A PC that is busy (chart app, tests) comes first: 20 slow frames in a row and the scene rests until something changes.
  useFrame((_, dt) => { late.current = dt > 0.07 && dt < 1 ? late.current + 1 : 0; if (late.current >= 20) slow.current = true; });
  return null;
}

/** A light that circles the towers, so glass and gold keep catching it. */
function Orbit() {
  const ref = useRef<PointLight>(null);
  useFrame(({ clock }) => { const a = clock.elapsedTime * 0.35; ref.current?.position.set(Math.sin(a) * 6, 3.2, Math.cos(a) * 4 + 1); });
  return <pointLight ref={ref} intensity={26} color={theme.goldLight} />;
}

/** Pointer moves over the canvas ask for a frame (demand mode does not do this by itself). */
function PointerWake() {
  const { gl, invalidate } = useThree();
  useEffect(() => {
    const el = gl.domElement, wake = () => invalidate();
    el.addEventListener("pointermove", wake, { passive: true });
    return () => { el.removeEventListener("pointermove", wake); document.body.style.cursor = ""; };
  }, [gl, invalidate]);
  return null;
}
