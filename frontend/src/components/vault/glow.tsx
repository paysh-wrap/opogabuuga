// Shaders and glow parts for the Vault scene. All local (no textures or remote files, so the CSP stays 'self').
import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { Billboard } from "@react-three/drei";
import { AdditiveBlending, Color, DoubleSide, type ShaderMaterial } from "three";

const VERT = `varying vec2 vUv; varying vec3 vP; varying vec3 vN; varying vec3 vV;
void main(){ vUv=uv; vP=position; vec4 mv=modelViewMatrix*vec4(position,1.); vN=normalize(normalMatrix*normal); vV=normalize(-mv.xyz); gl_Position=projectionMatrix*mv; }`;

/** The fill: a slab of light with slow bands climbing it and a bright surface line at the real level. */
const CORE = `uniform vec3 a; uniform vec3 b; uniform float t; uniform float live; varying vec3 vP; varying vec3 vN; varying vec3 vV;
void main(){
  float y=vP.y+.5; float rim=pow(1.-abs(dot(vN,vV)),2.);
  float band=smoothstep(.72,1.,sin(y*15.-t*1.5+sin(vP.x*7.+vP.z*5.+t*.6)*.8));
  float side=.55+.45*abs(vN.x)+.25*max(vN.y,0.);
  vec3 c=mix(a*.32,a,smoothstep(0.,1.,y))*side;
  c+=b*band*.38*live; c+=b*smoothstep(.955,1.,y)*.9*live; c+=b*rim*.35;
  gl_FragColor=vec4(c,1.);
  #include <colorspace_fragment>
}`;
const HALO = `uniform vec3 a; uniform float k; varying vec2 vUv;
void main(){ float d=length(vUv-.5)*2.; gl_FragColor=vec4(a,pow(max(0.,1.-d),2.4)*k);
  #include <colorspace_fragment>
}`;
const BEAM = `uniform vec3 a; uniform float t; uniform float k; varying vec2 vUv;
void main(){ float f=pow(1.-vUv.y,1.7); float s=.72+.28*sin(vUv.x*37.7+t*.7)*sin(vUv.x*18.8-t*.4); gl_FragColor=vec4(a,f*s*k);
  #include <colorspace_fragment>
}`;
/** Two rings that travel out from the selected tower, plus a steady one at its foot. */
const PULSE = `uniform vec3 a; uniform float t; varying vec2 vUv;
float ring(float d,float r,float w){ return smoothstep(w,0.,abs(d-r)); }
void main(){ float d=length(vUv-.5)*2.; float p=fract(t*.16), q=fract(t*.16+.5);
  float o=ring(d,.3,.014)*.9+ring(d,.3+p*.7,.02)*(1.-p)*.7+ring(d,.3+q*.7,.02)*(1.-q)*.7+smoothstep(.55,.1,d)*.16;
  gl_FragColor=vec4(a,o);
  #include <colorspace_fragment>
}`;

function useUniforms(a: string, b: string, k: number, live: boolean) {
  const u = useMemo(() => ({ a: { value: new Color() }, b: { value: new Color() }, t: { value: 0 }, k: { value: 1 }, live: { value: 1 } }), []);
  u.a.value.set(a); u.b.value.set(b); u.k.value = k; u.live.value = live ? 1 : 0;
  return u;
}
/** Shared clock for a shader; the frames themselves come from the scene's ambient ticker. */
function useClock() {
  const ref = useRef<ShaderMaterial>(null);
  useFrame(({ clock }) => { const t = ref.current?.uniforms.t; if (t) t.value = clock.elapsedTime; });
  return ref;
}
const glow = { transparent: true, depthWrite: false, blending: AdditiveBlending, toneMapped: false } as const;

export function CoreMaterial({ color, hot, live }: { color: string; hot: string; live: boolean }) {
  return <shaderMaterial ref={useClock()} uniforms={useUniforms(color, hot, 1, live)} vertexShader={VERT} fragmentShader={CORE} />;
}
export function Halo({ color, size, k = 0.5, y = 0 }: { color: string; size: number; k?: number; y?: number }) {
  return (
    <Billboard position={[0, y, 0]}>
      <mesh raycast={() => null} position={[0, 0, -0.8]}><planeGeometry args={[size, size]} /><shaderMaterial uniforms={useUniforms(color, color, k, true)} vertexShader={VERT} fragmentShader={HALO} {...glow} /></mesh>
    </Billboard>
  );
}
export function Beam({ color, height = 6 }: { color: string; height?: number }) {
  return (
    <mesh raycast={() => null} position={[0, height / 2, 0]}>
      <cylinderGeometry args={[0.95, 0.62, height, 40, 1, true]} />
      <shaderMaterial ref={useClock()} uniforms={useUniforms(color, color, 0.2, true)} vertexShader={VERT} fragmentShader={BEAM} side={DoubleSide} {...glow} />
    </mesh>
  );
}
export function Pulse({ color }: { color: string }) {
  return (
    <mesh raycast={() => null} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.012, 0]}>
      <planeGeometry args={[6, 6]} /><shaderMaterial ref={useClock()} uniforms={useUniforms(color, color, 1, true)} vertexShader={VERT} fragmentShader={PULSE} {...glow} />
    </mesh>
  );
}
