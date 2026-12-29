/* Paytience 3D v3 timeline. Two faces (A: scenes 1,3,5,7,9 / B: scenes 2,4,6,8,10), each with its own camera rig, sky
   canvas, 3D world and HUD, so every cut is a real two-scene 3D transition. One paused GSAP timeline for the DOM
   (registered), one paused camera timeline (rigs, ambience, count-ups) seeked from hf-seek; face transforms, masks and
   the FX canvas (particles, flares, light sweeps) are pure functions of time. Seeded PRNG, no clock, no network. */
(function () {
  const LAYO = window.LAY, V = LAYO.V, W = LAYO.W, H = LAYO.H, P = LAYO.P, L = LAYO.L;
  window.__timelines = window.__timelines || {};

  // ------------------------------------------------------------ seeded PRNG (mulberry32) + helpers
  function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const rnd = mulberry32(20261208);
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const seg = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
  const E = n => gsap.parseEase(n);
  const eIO2 = E("power2.inOut"), eIO3 = E("power3.inOut"), eIn2 = E("power2.in"), eIn3 = E("power3.in"),
    eOut2 = E("power2.out"), eOut3 = E("power3.out"), eExpo = E("expo.out"), eSine = E("sine.inOut");
  const bell = u => Math.sin(Math.PI * clamp(u, 0, 1));

  // ------------------------------------------------------------ camera rigs (one per face)
  function mkRig() {
    const CAM = { x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 3, dist: 4200, ox: 0, oy: 0, syo: 0, spo: 0 };
    return { CAM, cur: Object.assign({}, CAM), SKY: { a: 1 }, FLOOR: { a: 0 }, SHAFT: { a: 0 }, vals: { SKY: 1, FLOOR: 0, SHAFT: 0 } };
  }
  const RA = mkRig(), RB = mkRig();
  let RG = RA;
  const camTL = gsap.timeline({ paused: true });
  function cam(t, d, to, ease) {
    const r = RG, from = {}; for (const k in to) from[k] = r.cur[k];
    Object.assign(r.cur, to);
    camTL.fromTo(r.CAM, from, Object.assign({}, to, { duration: d, ease: ease || "power2.inOut", immediateRender: false }), t);
  }
  function cut(t, to) {
    const r = RG, s = Object.assign({}, to);
    if ("yaw" in to) { r.cur.syo += r.cur.yaw - to.yaw; s.syo = r.cur.syo; }
    if ("pitch" in to) { r.cur.spo += r.cur.pitch - to.pitch; s.spo = r.cur.spo; }
    Object.assign(r.cur, s);
    camTL.set(r.CAM, s, t);
  }
  function amb(name, t, d, a, ease) {
    const r = RG;
    camTL.fromTo(r[name], { a: r.vals[name] }, { a: a, duration: d, ease: ease || "sine.inOut", immediateRender: false }, t);
    r.vals[name] = a;
  }
  // ------------------------------------------------------------ sky dolly D(t): integral of a smooth speed profile
  const knots = [[0, 3600], [1.0, 3000], [3.4, 520], [4.6, 170], [6.1, 200], [6.6, 4200], [7.15, 2600], [7.9, 170],
    [14.2, 170], [14.75, 1700], [15.3, 1400], [16.1, 150], [28.0, 150], [28.6, 3400], [29.3, 2600], [30.0, 300],
    [38.4, 300], [39.1, 2000], [39.8, 1400], [40.8, 120], [50.3, 120], [50.8, 1100], [51.4, 900], [52.0, 110],
    [58.3, 110], [58.8, 950], [59.4, 800], [60.0, 100], [64.3, 100], [64.8, 1150], [65.4, 900], [66.0, 90],
    [73.4, 90], [73.9, 900], [74.4, 40], [81.1, 40], [81.5, 1300], [82.2, 1000], [82.9, 90], [86.4, 90],
    [86.9, 1300], [87.6, 900], [88.6, 70], [93.5, 60]];
  function speed(t) {
    if (t <= knots[0][0]) return knots[0][1];
    for (let i = 1; i < knots.length; i++) {
      if (t <= knots[i][0]) { const a = knots[i - 1], b = knots[i], u = (t - a[0]) / (b[0] - a[0]);
        const s = (1 - Math.cos(Math.PI * u)) / 2; return a[1] + (b[1] - a[1]) * s; }
    }
    return knots[knots.length - 1][1];
  }
  const DT = 1 / 240, DTAB = [0];
  for (let i = 1; i <= 94 * 240; i++) { const t = (i - .5) * DT; DTAB.push(DTAB[i - 1] + speed(t) * DT); }
  function Dof(t) { const f = Math.max(0, t) / DT, i = Math.min(DTAB.length - 2, Math.floor(f)), u = f - i;
    return DTAB[i] + (DTAB[i + 1] - DTAB[i]) * u; }

  // ------------------------------------------------------------ canvas sky
  const LS = 9000, NS = V ? 520 : 560;
  const stars = [];
  for (let i = 0; i < NS; i++) {
    const gold = rnd() < .7;
    stars.push({ x: (rnd() * 2 - 1) * (V ? 2300 : 3300), y: (rnd() * 2 - 1) * (V ? 3300 : 2300), z: -rnd() * LS,
      r: 1.1 + Math.pow(rnd(), 3) * 4.6, a: .45 + .55 * rnd(), g: gold });
  }
  function sprite(rgb) {
    const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d");
    const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    gr.addColorStop(0, "rgba(255,248,230,1)"); gr.addColorStop(.18, `rgba(${rgb},.95)`);
    gr.addColorStop(.45, `rgba(${rgb},.28)`); gr.addColorStop(1, `rgba(${rgb},0)`);
    g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return c;
  }
  const SPG = sprite("242,210,122"), SPB = sprite("147,197,253");
  const glows = [[-.55, -.25, -1, 1000, "59,130,246", .16], [.62, -.1, -1, 900, "212,175,55", .10],
    [.1, .35, -1, 1200, "29,58,138", .22], [-1, .1, .3, 1000, "212,175,55", .08], [1, -.2, .4, 1100, "59,130,246", .13],
    [.2, -.3, 1, 1100, "59,130,246", .12], [-.4, .2, 1, 900, "212,175,55", .08]];
  const SHAFTS = [];
  for (let i = 0; i < 8; i++) SHAFTS.push({ a: .18 + (rnd() - .5) * 1.0, w: 50 + rnd() * 170, o: .035 + .045 * rnd(),
    c: rnd() < .75 ? "242,210,122" : "147,197,253" });
  let R = null;
  function rot(x, y, z) {
    const r = R; let t;
    t = x * r.cy + z * r.sy; z = -x * r.sy + z * r.cy; x = t;          // rotateY
    t = y * r.cx - z * r.sx; z = y * r.sx + z * r.cx; y = t;           // rotateX
    t = x * r.cz - y * r.sz; y = x * r.sz + y * r.cz; x = t;           // rotateZ
    return [x, y, z];
  }
  function drawSky(t, r, ctx) {
    const CAM = r.CAM, SKY = r.SKY, FLOOR = r.FLOOR, GLOW = { a: 1 };
    const yaw = (CAM.yaw + CAM.syo) * Math.PI / 180, pit = (CAM.pitch + CAM.spo) * Math.PI / 180, rol = CAM.roll * Math.PI / 180;
    R = { cy: Math.cos(yaw), sy: Math.sin(yaw), cx: Math.cos(pit), sx: Math.sin(pit), cz: Math.cos(rol), sz: Math.sin(rol) };
    const cxs = W / 2 + CAM.ox, cys = H / 2 + CAM.oy;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, W, H);
    // far glows (parallax at infinity)
    ctx.globalCompositeOperation = "lighter";
    for (const g of glows) {
      const p = rot(g[0] * 30000, g[1] * 30000, g[2] * 30000), d = -p[2]; if (d <= 0) continue;
      const sx = cxs + p[0] * P / d, sy = cys + p[1] * P / d, rr = g[3];
      if (sx < -rr || sx > W + rr || sy < -rr || sy > H + rr) continue;
      const gr = ctx.createRadialGradient(sx, sy, 0, sx, sy, rr);
      gr.addColorStop(0, `rgba(${g[4]},${g[5] * GLOW.a})`); gr.addColorStop(1, `rgba(${g[4]},0)`);
      ctx.fillStyle = gr; ctx.fillRect(sx - rr, sy - rr, rr * 2, rr * 2);
    }
    // volumetric light shafts from a high source, slow drift (seeded wedges)
    const sa = r.SHAFT.a * SKY.a;
    if (sa > .003) {
      const sx = W * (V ? .74 : .7) + CAM.ox * .2, sy = -H * .1, len = Math.hypot(W, H) * 1.3;
      for (let i = 0; i < SHAFTS.length; i++) {
        const s = SHAFTS[i], ang = s.a + .06 * Math.sin(t * .21 + i * 1.7);
        ctx.save(); ctx.translate(sx, sy); ctx.rotate(ang);
        const g = ctx.createLinearGradient(0, 0, 0, len);
        g.addColorStop(0, `rgba(${s.c},${s.o * sa})`); g.addColorStop(.5, `rgba(${s.c},${s.o * sa * .4})`); g.addColorStop(1, `rgba(${s.c},0)`);
        ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(-s.w * .06, 0); ctx.lineTo(s.w * .06, 0); ctx.lineTo(s.w, len); ctx.lineTo(-s.w, len);
        ctx.closePath(); ctx.fill(); ctx.restore();
      }
    }
    ctx.globalCompositeOperation = "source-over";
    // floor grid (eye-relative plane, y = FY below the eye), fogged
    const fa = FLOOR.a * SKY.a;
    if (fa > .003) {
      const FY = 640, cell = 260, D = Dof(t), DMAX = 9000, xs = CAM.x * .5;
      const fog = d => Math.pow(Math.max(0, 1 - d / DMAX), 1.7) * Math.min(1, d / 260);
      ctx.lineCap = "round";
      const seg = (a, b, alpha, w) => {
        const NZ = -30;
        if (a[2] > NZ && b[2] > NZ) return;
        if (a[2] > NZ || b[2] > NZ) { const u = (NZ - a[2]) / (b[2] - a[2]); const c = [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, NZ];
          if (a[2] > NZ) a = c; else b = c; }
        const ax = cxs + a[0] * P / -a[2], ay = cys + a[1] * P / -a[2], bx = cxs + b[0] * P / -b[2], by = cys + b[1] * P / -b[2];
        if ((ax < -50 && bx < -50) || (ax > W + 50 && bx > W + 50) || (ay < -50 && by < -50) || (ay > H + 50 && by > H + 50)) return;
        ctx.strokeStyle = `rgba(212,175,55,${alpha})`; ctx.lineWidth = w;
        ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke();
      };
      const NL = 24, NSEG = 26;
      const dk = []; for (let k = 0; k <= NSEG; k++) dk.push(40 * Math.pow(DMAX / 40, k / NSEG));
      const xoff = ((xs % cell) + cell) % cell;
      for (let i = -NL; i <= NL; i++) {
        const x = i * cell - xoff; let prev = rot(x, FY, -dk[0]);
        for (let k = 1; k <= NSEG; k++) {
          const p = rot(x, FY, -dk[k]), dm = (dk[k] + dk[k - 1]) / 2;
          seg(prev, p, .34 * fa * fog(dm), Math.max(1, Math.min(2.6, 520 / dm))); prev = p;
        }
      }
      const zoff = ((D % cell) + cell) % cell;
      for (let j = 0; j < DMAX / cell; j++) {
        const d = j * cell + (cell - zoff); if (d < 40) continue;
        const al = .34 * fa * fog(d), w = Math.max(1, Math.min(2.6, 520 / d)); if (al < .004) continue;
        let prev = rot(-NL * cell, FY, -d);
        for (let k = 1; k <= 48; k++) { const p = rot(-NL * cell + k * (2 * NL * cell / 48), FY, -d); seg(prev, p, al, w); prev = p; }
      }
      // horizon haze
      const hz = rot(0, 0, -100000);
      if (hz[2] < 0) {
        const hy = cys + hz[1] * P / -hz[2];
        if (hy > -300 && hy < H + 300) {
          ctx.save(); ctx.translate(cxs, hy); ctx.rotate(rol);
          const gr = ctx.createLinearGradient(0, -160, 0, 160);
          gr.addColorStop(0, "rgba(59,130,246,0)"); gr.addColorStop(.5, `rgba(59,130,246,${.10 * fa / .6})`); gr.addColorStop(1, "rgba(59,130,246,0)");
          ctx.fillStyle = gr; ctx.fillRect(-W * 1.5, -160, W * 3, 320); ctx.restore();
        }
      }
    }
    // stars (streak along their own motion when the dolly is fast)
    const D = Dof(t), v = speed(t), dl = v / 30 * 1.1;
    const sx0 = CAM.x * .22, sy0 = CAM.y * .22;
    for (const s of stars) {
      const z = ((s.z + D) % LS + LS) % LS - LS;
      const d0 = -z; if (d0 < 60) continue;
      const p = rot(s.x - sx0, s.y - sy0, z), d = -p[2]; if (d < 50) continue;
      const k = P / d, X = cxs + p[0] * k, Y = cys + p[1] * k;
      if (X < -60 || X > W + 60 || Y < -60 || Y > H + 60) continue;
      let al = s.a * SKY.a * Math.min(1, (LS - d0) / 1800) * Math.min(1, (d0 - 60) / 400);
      if (al <= .01) continue;
      const rs = Math.min(18, s.r * k);
      const q = rot(s.x - sx0, s.y - sy0, z - dl), dq = -q[2];
      if (dq > 50 && dl > 2) {
        const Xq = cxs + q[0] * P / dq, Yq = cys + q[1] * P / dq, len = Math.hypot(X - Xq, Y - Yq);
        if (len > 2.5) {
          ctx.globalAlpha = al * .8; ctx.strokeStyle = s.g ? "#F2D27A" : "#93C5FD"; ctx.lineWidth = Math.max(.8, rs * .7);
          ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(Xq, Yq); ctx.lineTo(X, Y); ctx.stroke();
        }
      }
      ctx.globalAlpha = al; const sz = Math.max(2.2, rs * 4);
      ctx.drawImage(s.g ? SPG : SPB, X - sz / 2, Y - sz / 2, sz, sz);
    }
    ctx.globalAlpha = 1;
  }


  // ------------------------------------------------------------ faces
  const FACES = {};
  for (const k of ["A", "B"]) {
    const el = document.getElementById("face" + k);
    FACES[k] = { el, edge: el.querySelector(".fedge"), shade: el.querySelector(".fshade"),
      ctx: document.getElementById("sky" + k).getContext("2d"), world: document.getElementById("world" + k),
      stage: document.getElementById("stage" + k), rig: k === "A" ? RA : RB, shown: k === "A" };
  }
  const glass = document.getElementById("glass"), gsw = glass.querySelector(".gsw"), iris = document.getElementById("iris");
  const fxc = document.getElementById("fx"), fx = fxc.getContext("2d");
  const FXS = {};

  // ------------------------------------------------------------ voxel mask + particles (scene 6 -> 7)
  const CELL = 40, NCX = Math.ceil(W / CELL), NCY = Math.ceil(H / CELL);
  const mc = document.createElement("canvas"); mc.width = NCX * 4; mc.height = NCY * 4; const mx = mc.getContext("2d");
  function sampleText(sel, step) {
    const oc = document.createElement("canvas"); oc.width = W; oc.height = H; const g = oc.getContext("2d"), pts = [];
    let cx = 0, cy = 0, n = 0;
    document.querySelectorAll(sel).forEach(el => {
      const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
      g.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`; g.fillStyle = "#fff"; g.textBaseline = "middle";
      g.fillText(el.textContent, r.left, r.top + r.height / 2); cx += r.left + r.width / 2; cy += r.top + r.height / 2; n++;
    });
    const d = g.getImageData(0, 0, W, H).data;
    for (let y = 0; y < H; y += step) for (let x = 0; x < W; x += step) if (d[(y * W + x) * 4 + 3] > 140) pts.push([x, y]);
    return { pts, cx: cx / Math.max(1, n), cy: cy / Math.max(1, n) };
  }
  const SRC = sampleText("#h6 .wd", 4), TGT = sampleText("#h7a .wd", 3);
  const VTH = new Float32Array(NCX * NCY);
  { const md = Math.hypot(W, H);
    for (let j = 0; j < NCY; j++) for (let i = 0; i < NCX; i++) {
      const d = Math.hypot((i + .5) * CELL - SRC.cx, (j + .5) * CELL - SRC.cy) / md;
      VTH[j * NCX + i] = .62 * clamp(d * 1.5, 0, 1) + .38 * rnd();
    } }
  const VX0 = 58.3, VX1 = 59.2, pOf = t => -.12 + 1.24 * seg(t, VX0, VX1);
  const cellA = (i, p) => clamp((VTH[i] - p) / .1, 0, 1);
  function maskURL(p) {
    mx.clearRect(0, 0, mc.width, mc.height);
    for (let j = 0; j < NCY; j++) for (let i = 0; i < NCX; i++) {
      const a = cellA(j * NCX + i, p); if (a <= 0) continue;
      mx.fillStyle = `rgba(255,255,255,${a})`; mx.fillRect(i * 4, j * 4, 4, 4);
    }
    return `url(${mc.toDataURL("image/png")})`;
  }
  const PARTS = [];
  { const NP = 1300, sp = SRC.pts, tp = TGT.pts;
    for (let k = 0; k < NP && sp.length && tp.length; k++) {
      const s = sp[Math.floor(rnd() * sp.length)], g = tp[Math.floor(rnd() * tp.length)];
      const ci = clamp(Math.floor(s[1] / CELL), 0, NCY - 1) * NCX + clamp(Math.floor(s[0] / CELL), 0, NCX - 1);
      const te = VX0 + (VX1 - VX0) * clamp((VTH[ci] + .12) / 1.24, 0, 1);
      const ta = Math.max(te + .45, 59.05 + .35 * rnd());
      PARTS.push({ sx: s[0], sy: s[1], tx: g[0], ty: g[1], te, ta,
        cx: (s[0] + g[0]) / 2 + (rnd() - .5) * (V ? 620 : 800), cy: (s[1] + g[1]) / 2 - (120 + 260 * rnd()) * (rnd() < .5 ? 1 : -.6),
        r: 1.6 + 2.6 * Math.pow(rnd(), 2), b: rnd() < .82 });
    } }

  // ------------------------------------------------------------ face state per transition (pure functions of u)
  const ID = () => ({ vis: 0, tx: 0, ty: 0, tz: 0, rx: 0, ry: 0, cz: 0, s: 1, op: 1, blur: 0, br: 1, rad: 0, ox: 50, oy: 50,
    z: 1, clip: "", edge: 0, shade: 0, mask: null });
  const PF = V ? 2400 : 2200;
  function iris_(u, o, i) {
    const r = Math.hypot(W, H) * .56 * eIO3(u);
    i.clip = `circle(${r.toFixed(1)}px at 50% 48%)`; i.z = 2; i.s = 1.1 - .1 * eOut3(u); i.br = .75 + .25 * u;
    o.s = 1 + .3 * eIn2(u); o.br = 1 + .45 * u; o.blur = 6 * eIn2(u);
    FXS.iris = { r, a: 1 - seg(u, .78, 1) };
  }
  function cubeY(u, o, i) {
    const th = 90 * eIO3(u), c = W / 2, pull = -W * .38 * bell(u);
    o.cz = i.cz = c; o.ry = -th; i.ry = 90 - th; o.tz = i.tz = pull;
    o.blur = i.blur = 2.2 * bell(u); o.br = 1 - .5 * eIO2(u); i.br = .5 + .5 * eIO2(u); o.edge = i.edge = .9 * bell(u);
    const p = th * Math.PI / 180, z = c * (Math.sin(p) + Math.cos(p)) - c + pull, k = PF / (PF - z);
    FXS.edgeLine = { x1: W / 2 + c * (Math.cos(p) - Math.sin(p)) * k, y1: H / 2 - H / 2 * k, x2: W / 2 + c * (Math.cos(p) - Math.sin(p)) * k, y2: H / 2 + H / 2 * k, a: bell(u) };
  }
  function prismX(u, o, i) {
    const th = 90 * eIO3(u), c = H / 2, pull = -H * .3 * bell(u);
    o.cz = i.cz = c; o.rx = th; i.rx = th - 90; o.tz = i.tz = pull;
    o.blur = i.blur = 2 * bell(u); o.br = 1 - .5 * eIO2(u); i.br = .5 + .5 * eIO2(u); o.edge = i.edge = .9 * bell(u);
    const p = th * Math.PI / 180, z = c * (Math.sin(p) + Math.cos(p)) - c + pull, k = PF / (PF - z), y = c * (Math.cos(p) - Math.sin(p));
    FXS.edgeLine = { x1: W / 2 - W / 2 * k, y1: H / 2 + y * k, x2: W / 2 + W / 2 * k, y2: H / 2 + y * k, a: bell(u) };
  }
  function tunnel(u, o, i) {
    const a = seg(u, 0, .7), v = seg(u, .38, 1);
    o.s = 1 + 2.4 * eIn3(a); o.blur = 16 * eIn2(a); o.op = 1 - eIn2(seg(u, .35, .75)); o.br = 1 + .4 * a;
    i.s = .28 + .72 * eExpo(v); i.blur = 12 * (1 - eOut2(v)); i.op = clamp(v * 3, 0, 1); i.z = 2;
    i.rad = 44 * (1 - eOut2(v)); i.edge = (1 - eOut2(v)) * clamp(v * 4, 0, 1);
    if (v <= 0) i.vis = 0;
    FXS.speed = { u, a: bell(u) };
  }
  function glassDive(u, o, i) {
    const a = seg(u, 0, .46), b = seg(u, .54, 1);
    let s, op;
    if (u < .5) { s = .16 + .84 * eIn2(a); op = seg(u, 0, .14); } else { s = 1 + 1.7 * eIn3(b); op = 1 - seg(u, .62, .96); }
    FXS.glass = { s, op, ry: 22 * (1 - eOut2(seg(u, 0, .5))), rx: -9 * (1 - eOut2(seg(u, 0, .5))), sw: seg(u, .2, .8) };
    if (u < .5) { i.vis = 0; o.blur = 12 * eIn2(seg(u, .28, .5)); o.br = 1 - .15 * seg(u, .28, .5); }
    else { o.vis = 0; i.blur = 12 * (1 - eOut2(seg(u, .5, .88))); i.s = 1.06 - .06 * eOut3(seg(u, .5, 1)); }
  }
  function flip(u, o, i) {
    const a = seg(u, 0, .28), b = seg(u, .22, .78), c = seg(u, .72, 1), sh = .78;
    const sc = 1 - (1 - sh) * eIO2(a) + (1 - sh) * eIO2(c), ph = 180 * eIO3(b), card = eIO2(a) * (1 - eIO2(c));
    o.s = i.s = sc; o.rad = i.rad = 52 * card; o.edge = i.edge = card;
    o.ry = ph; i.ry = ph - 180; o.tz = i.tz = -520 * bell(b);
    o.br = 1 - .3 * bell(b); i.br = 1 - .3 * bell(b);
    if (ph < 90) i.vis = 0; else o.vis = 0;
    FXS.flash = { a: Math.pow(bell(b), 6) };
  }
  function voxel(u, o, i) {
    o.z = 2; i.z = 1; o.mask = pOf(VX0 + u * (VX1 - VX0));
    i.s = 1.04 - .04 * eOut2(u); i.br = .6 + .4 * u;
  }
  function page(u, o, i) {
    const a = eIO3(u), th = 102 * a;
    o.ox = 0; o.oy = 50; o.ry = th; o.z = 2; o.shade = .9 * a; o.edge = .8 * bell(u);
    i.z = 1; i.br = .45 + .55 * a; i.s = .94 + .06 * eOut2(u);
    if (th >= 90) o.vis = 0;
    const p = th * Math.PI / 180, z = -W * Math.sin(p), k = PF / (PF - z), x = W / 2 + (W * Math.cos(p) - W / 2) * k;
    FXS.edgeLine = { x1: x, y1: H / 2 - H / 2 * k, x2: x, y2: H / 2 + H / 2 * k, a: bell(u) };
  }
  function wipe(u, o, i) {
    const e = eIO3(u), k = V ? .42 * W : .16 * W, xe = -1.3 * k + (W + 2.6 * k) * e;
    i.clip = `polygon(-10px -10px, ${(xe + k).toFixed(1)}px -10px, ${(xe - k).toFixed(1)}px ${H + 10}px, -10px ${H + 10}px)`;
    i.z = 2; i.s = 1.05 - .05 * eOut2(u); o.s = 1 + .05 * u; o.br = 1 + .2 * bell(u);
    FXS.wipe = { xe, k, a: bell(u) };
  }
  const TR = [
    { t0: 6.45, t1: 7.35, from: "A", fn: iris_, name: "Iris through the gold ring" },
    { t0: 14.3, t1: 15.2, from: "B", fn: cubeY, name: "Cube rotate (Y)" },
    { t0: 28.25, t1: 29.25, from: "A", fn: tunnel, name: "Z-tunnel whip with motion blur" },
    { t0: 38.5, t1: 39.95, from: "B", fn: glassDive, name: "Camera dive through a glass panel" },
    { t0: 50.15, t1: 51.3, from: "A", fn: flip, name: "Card-flip portal" },
    { t0: VX0, t1: VX1, from: "B", fn: voxel, name: "Voxel shatter into gold particles" },
    { t0: 64.25, t1: 65.2, from: "A", fn: page, name: "Page fold" },
    { t0: 81.2, t1: 82.0, from: "B", fn: prismX, name: "Prism tilt (X)" },
    { t0: 86.35, t1: 87.35, from: "A", fn: wipe, name: "Gold light-sweep wipe" },
  ];
  function faceStates(t) {
    const S = { A: ID(), B: ID() }; let act = "A", T = null;
    for (const tr of TR) { if (t >= tr.t1) act = tr.from === "A" ? "B" : "A"; else { if (t >= tr.t0) T = tr; break; } }
    if (T) { const o = S[T.from], i = S[T.from === "A" ? "B" : "A"]; o.vis = i.vis = 1; T.fn((t - T.t0) / (T.t1 - T.t0), o, i, t); }
    else S[act].vis = 1;
    return S;
  }
  function applyFace(F, s) {
    const el = F.el;
    // display:none (not visibility) so scene blocks switched visible inside a hidden face cannot leak through
    if (!s.vis || s.op <= .002) { el.style.display = "none"; F.shown = false; return false; }
    el.style.display = "block"; el.style.visibility = "visible"; F.shown = true;
    let tf = "";
    if (s.tx || s.ty || s.tz) tf += `translate3d(${s.tx}px,${s.ty}px,${s.tz.toFixed(2)}px) `;
    if (s.cz) tf += `translateZ(${-s.cz}px) `;
    if (s.rx) tf += `rotateX(${s.rx.toFixed(3)}deg) `;
    if (s.ry) tf += `rotateY(${s.ry.toFixed(3)}deg) `;
    if (s.cz) tf += `translateZ(${s.cz}px) `;
    if (Math.abs(s.s - 1) > 1e-4) tf += `scale(${s.s.toFixed(4)})`;
    el.style.transform = tf || "none";
    el.style.transformOrigin = `${s.ox}% ${s.oy}%`;
    let f = "";
    if (s.blur > .05) f += `blur(${s.blur.toFixed(2)}px) `;
    if (Math.abs(s.br - 1) > .005) f += `brightness(${s.br.toFixed(3)})`;
    el.style.filter = f || "none";
    el.style.opacity = s.op >= .999 ? "1" : String(s.op);
    el.style.zIndex = String(s.z);
    el.style.borderRadius = s.rad > .2 ? s.rad.toFixed(1) + "px" : "0px";
    el.style.clipPath = s.clip || "none";
    const m = s.mask != null ? maskURL(s.mask) : "none";
    el.style.webkitMaskImage = m; el.style.maskImage = m;
    F.edge.style.opacity = s.edge.toFixed(3); F.shade.style.opacity = s.shade.toFixed(3);
    return true;
  }
  function applyCam(F, t) {
    const C = F.rig.CAM;
    F.world.style.transform = `translateZ(${-C.dist}px) rotateZ(${C.roll}deg) rotateX(${C.pitch}deg) rotateY(${C.yaw}deg) translate3d(${-C.x}px,${-C.y}px,${-C.z}px)`;
    F.stage.style.transform = `translate(${C.ox}px,${C.oy}px)`;
    drawSky(t, F.rig, F.ctx);
  }

  // ------------------------------------------------------------ odometer drums
  const CNT = { n0: 0, n1: 0, n2: 0, n3: 0, m0: 0, m1: 0, m2: 0, m3: 0 };
  const ODO = [];
  for (let i = 0; i < 4; i++) for (const [key, id] of [["n" + i, "s8n" + i], ["m" + i, "s8m" + i]]) {
    const el = document.getElementById(id); if (!el) continue;
    ODO.push({ key, dg: [...el.querySelectorAll(".dg")].map(d => ({ el: d, drum: d.firstElementChild, k: +d.dataset.k })),
      cm: [...el.querySelectorAll(".cm")] });
  }
  function drawDrums() {
    for (const o of ODO) {
      const n = Math.max(0, CNT[o.key]);
      for (const d of o.dg) {
        const Pk = Math.pow(10, d.k);
        let p;
        if (d.k === 0) p = n % 10;
        else { p = Math.floor(n / Pk) % 10; const r = (n % Pk) - (Pk - 1); if (r > 0) p += r; }
        d.drum.style.transform = `translateZ(-1.69em) rotateX(${(36 * p).toFixed(3)}deg)`;
        const op = d.k === 0 ? 1 : clamp((n - (Pk - 1)) / (Pk * .06), 0, 1);
        d.el.style.opacity = op.toFixed(3); d.el.style.width = (.6 * op).toFixed(4) + "em";
      }
      const oc = clamp((n - 999) / 60, 0, 1);
      for (const c of o.cm) { c.style.opacity = oc.toFixed(3); c.style.width = (.28 * oc).toFixed(4) + "em"; }
    }
  }

  // ------------------------------------------------------------ FX canvas (flares, sweeps, speed lines, particles)
  function fsprite(rgb) {
    const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d");
    const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    gr.addColorStop(0, "rgba(255,248,230,1)"); gr.addColorStop(.2, `rgba(${rgb},.95)`);
    gr.addColorStop(.5, `rgba(${rgb},.25)`); gr.addColorStop(1, `rgba(${rgb},0)`);
    g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return c;
  }
  const FSG = fsprite("242,210,122"), FSB = fsprite("147,197,253");
  const SPEED = [];
  for (let i = 0; i < 170; i++) SPEED.push({ a: rnd() * Math.PI * 2, r0: 60 + rnd() * 520, k: 2.4 + rnd() * 1.6, w: .8 + rnd() * 2.2, g: rnd() < .72, o: .25 + .75 * rnd() });
  function rectOf(sel) {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    document.querySelectorAll(sel).forEach(el => { const r = el.getBoundingClientRect(); x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); });
    return { x0, y0, x1, y1, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
  }
  const LK1 = rectOf("#lk1 .lt"), LK10 = rectOf("#lk10 .lt");
  // anamorphic flare: streak + core + blue/gold ghosts mirrored through the frame centre
  function flare(x, y, a, len) {
    if (a <= .003) return;
    fx.globalCompositeOperation = "lighter";
    const L2 = len || W * .9;
    let g = fx.createLinearGradient(x - L2 / 2, 0, x + L2 / 2, 0);
    g.addColorStop(0, "rgba(212,175,55,0)"); g.addColorStop(.42, `rgba(242,210,122,${.35 * a})`); g.addColorStop(.5, `rgba(255,244,214,${.85 * a})`);
    g.addColorStop(.58, `rgba(242,210,122,${.35 * a})`); g.addColorStop(1, "rgba(212,175,55,0)");
    fx.fillStyle = g; fx.fillRect(x - L2 / 2, y - 2.5, L2, 5);
    g = fx.createLinearGradient(x - L2 / 3, 0, x + L2 / 3, 0);
    g.addColorStop(0, "rgba(147,197,253,0)"); g.addColorStop(.5, `rgba(147,197,253,${.22 * a})`); g.addColorStop(1, "rgba(147,197,253,0)");
    fx.fillStyle = g; fx.fillRect(x - L2 / 3, y - 9, L2 * 2 / 3, 18);
    fx.globalAlpha = Math.min(1, a); const cs = 150 + 60 * a; fx.drawImage(FSG, x - cs / 2, y - cs / 2, cs, cs); fx.globalAlpha = 1;
    const dx = W / 2 - x, dy = H / 2 - y;
    for (const [f, rr, col, al] of [[.6, 26, "147,197,253", .16], [1.25, 60, "212,175,55", .10], [1.7, 110, "147,197,253", .08], [2.1, 36, "242,210,122", .14]]) {
      const gx = x + dx * f, gy = y + dy * f, gr = fx.createRadialGradient(gx, gy, rr * .55, gx, gy, rr);
      gr.addColorStop(0, `rgba(${col},${al * a * .4})`); gr.addColorStop(.85, `rgba(${col},${al * a})`); gr.addColorStop(1, `rgba(${col},0)`);
      fx.fillStyle = gr; fx.beginPath(); fx.arc(gx, gy, rr, 0, Math.PI * 2); fx.fill();
    }
    fx.globalCompositeOperation = "source-over";
  }
  // diagonal light sweep, optionally confined to a rect (wordmark glint)
  function sweep(u, a, R, bw) {
    if (a <= .003 || u <= 0 || u >= 1) return;
    const x0 = R ? R.x0 - 260 : -W * .5, x1 = R ? R.x1 + 260 : W * 1.5, y0 = R ? R.y0 - 30 : 0, y1 = R ? R.y1 + 30 : H;
    const x = x0 + (x1 - x0) * u, w = bw || (R ? 120 : W * .22), sk = (y1 - y0) * .35;
    fx.save(); fx.globalCompositeOperation = "lighter";
    if (R) { fx.beginPath(); fx.rect(R.x0 - 40, y0, R.x1 - R.x0 + 80, y1 - y0); fx.clip(); }
    const g = fx.createLinearGradient(x - w, 0, x + w, 0);
    g.addColorStop(0, "rgba(242,210,122,0)"); g.addColorStop(.5, `rgba(255,236,190,${a})`); g.addColorStop(1, "rgba(242,210,122,0)");
    fx.fillStyle = g; fx.beginPath(); fx.moveTo(x - w + sk, y0); fx.lineTo(x + w + sk, y0); fx.lineTo(x + w - sk, y1); fx.lineTo(x - w - sk, y1); fx.closePath(); fx.fill();
    fx.restore();
  }
  function edgeGlow(e) {
    if (!e || e.a <= .003) return;
    fx.save(); fx.globalCompositeOperation = "lighter"; fx.lineCap = "round";
    for (const [w, al] of [[26, .10], [10, .25], [3, .9]]) {
      fx.strokeStyle = `rgba(242,210,122,${al * e.a})`; fx.lineWidth = w;
      fx.beginPath(); fx.moveTo(e.x1, e.y1); fx.lineTo(e.x2, e.y2); fx.stroke();
    }
    fx.restore();
    flare((e.x1 + e.x2) / 2, (e.y1 + e.y2) / 2, .55 * e.a, W * .6);
  }
  const SWEEPS = [[8.5, 1.2], [30.4, 1.2], [41.2, 1.2], [52.4, 1.2], [66.6, 1.3], [83.1, 1.3]];
  function drawFX(t) {
    fx.setTransform(1, 0, 0, 1, 0, 0); fx.clearRect(0, 0, W, H);
    // S1 / S10 core streak and wordmark glints
    flare(W / 2, LK1.cy - (V ? 10 : 6), .55 * seg(t, .2, 1.3) * (1 - seg(t, 2.2, 2.9)) + .9 * bell(seg(t, 6.05, 6.95)), W * 1.1);
    sweep(seg(t, 4.45, 5.45), .42, LK1); flare(LK1.x0 - 120 + (LK1.x1 - LK1.x0 + 240) * eIO2(seg(t, 4.45, 5.45)), LK1.cy - 10, .7 * bell(seg(t, 4.45, 5.45)), W * .7);
    flare(W / 2, LK10.cy - 6, .5 * seg(t, 87.2, 87.9) * (1 - seg(t, 88.0, 88.6)), W * 1.1);
    sweep(seg(t, 88.95, 89.95), .42, LK10); flare(LK10.x0 - 120 + (LK10.x1 - LK10.x0 + 240) * eIO2(seg(t, 88.95, 89.95)), LK10.cy - 10, .7 * bell(seg(t, 88.95, 89.95)), W * .7);
    for (const [s, d] of SWEEPS) sweep(eIO2(seg(t, s, s + d)), .085, null);
    // transitions
    if (FXS.iris && FXS.iris.r > 1 && FXS.iris.a > 0) {
      const r = FXS.iris.r; iris.style.visibility = "visible"; iris.style.opacity = FXS.iris.a.toFixed(3);
      iris.style.width = iris.style.height = (2 * r).toFixed(1) + "px"; iris.style.left = (W / 2 - r).toFixed(1) + "px"; iris.style.top = (H * .48 - r).toFixed(1) + "px";
      flare(W / 2 + r * .707, H * .48 - r * .707, .6 * FXS.iris.a, W * .5);
    } else iris.style.visibility = "hidden";
    if (FXS.glass && FXS.glass.op > .002) {
      const G = FXS.glass; glass.style.visibility = "visible"; glass.style.opacity = G.op.toFixed(3); glass.style.zIndex = "5";
      glass.style.transform = `rotateX(${G.rx.toFixed(3)}deg) rotateY(${G.ry.toFixed(3)}deg) scale(${G.s.toFixed(4)})`;
      gsw.style.transform = `translateX(${(-60 + 440 * G.sw).toFixed(1)}%) skewX(-18deg)`;
      if (G.s > .7 && G.s < 1.6) flare(W * (.15 + .7 * G.sw), H * .3, .5 * G.op * bell(G.sw), W * .8);
    } else glass.style.visibility = "hidden";
    if (FXS.speed) {
      const u = FXS.speed.u, a = FXS.speed.a; fx.save(); fx.globalCompositeOperation = "lighter"; fx.lineCap = "round";
      for (const s of SPEED) {
        const r = s.r0 * Math.exp(s.k * u), l = 40 + r * .45 * u;
        const ca = Math.cos(s.a), sa = Math.sin(s.a);
        fx.strokeStyle = s.g ? `rgba(242,210,122,${.55 * a * s.o})` : `rgba(147,197,253,${.45 * a * s.o})`; fx.lineWidth = s.w * (1 + u);
        fx.beginPath(); fx.moveTo(W / 2 + ca * r, H / 2 + sa * r); fx.lineTo(W / 2 + ca * (r + l), H / 2 + sa * (r + l)); fx.stroke();
      }
      fx.restore(); flare(W / 2, H / 2, .5 * a, W);
    }
    if (FXS.flash) {
      const a = FXS.flash.a; fx.save(); fx.globalCompositeOperation = "lighter";
      const g = fx.createLinearGradient(W / 2 - 70, 0, W / 2 + 70, 0);
      g.addColorStop(0, "rgba(242,210,122,0)"); g.addColorStop(.5, `rgba(242,210,122,${.38 * a})`); g.addColorStop(1, "rgba(242,210,122,0)");
      fx.fillStyle = g; fx.fillRect(W / 2 - 90, H * .1, 180, H * .8); fx.restore(); flare(W / 2, H / 2, .8 * a, W);
    }
    edgeGlow(FXS.edgeLine);
    if (FXS.wipe) {
      const { xe, k, a } = FXS.wipe; fx.save(); fx.globalCompositeOperation = "lighter";
      for (const [w, al] of [[160, .16], [50, .35], [8, .9]]) {
        const g = fx.createLinearGradient(xe - w, 0, xe + w, 0);
        g.addColorStop(0, "rgba(242,210,122,0)"); g.addColorStop(.5, `rgba(255,236,190,${al * a})`); g.addColorStop(1, "rgba(242,210,122,0)");
        fx.fillStyle = g; fx.beginPath(); fx.moveTo(xe - w + k, -10); fx.lineTo(xe + w + k, -10); fx.lineTo(xe + w - k, H + 10); fx.lineTo(xe - w - k, H + 10); fx.closePath(); fx.fill();
      }
      fx.restore(); const yf = H * .4; flare(xe + k - 2 * k * (yf + 10) / (H + 20), yf, .9 * a, W);
    }
    // voxel glints + particles (scene 6 -> 7)
    if (t > VX0 && t < VX1 + .1) {
      const p = pOf(t); fx.save(); fx.globalCompositeOperation = "lighter";
      for (let j = 0; j < NCY; j++) for (let i = 0; i < NCX; i++) {
        const a = cellA(j * NCX + i, p); if (a <= 0 || a >= 1) continue;
        const g = 4 * a * (1 - a);
        fx.fillStyle = `rgba(242,210,122,${.22 * g})`; fx.fillRect(i * CELL + 2, j * CELL + 2, CELL - 4, CELL - 4);
        fx.strokeStyle = `rgba(255,236,190,${.5 * g})`; fx.lineWidth = 1.5; fx.strokeRect(i * CELL + 2, j * CELL + 2, CELL - 4, CELL - 4);
      }
      fx.restore();
    }
    if (t > VX0 && t < 60.1) {
      fx.save(); fx.globalCompositeOperation = "lighter";
      for (const q of PARTS) {
        if (t < q.te) continue;
        const u = clamp((t - q.te) / (q.ta - q.te), 0, 1), e = eIO3(u), a = clamp((t - q.te) / .08, 0, 1) * (1 - seg(t, q.ta + .05, q.ta + .5));
        if (a <= .01) continue;
        const pos = v => { const w = 1 - v; return [w * w * q.sx + 2 * w * v * q.cx + v * v * q.tx, w * w * q.sy + 2 * w * v * q.cy + v * v * q.ty]; };
        const [x, y] = pos(e);
        if (u > 0 && u < 1) {
          const [x2, y2] = pos(eIO3(Math.max(0, u - .07)));
          fx.strokeStyle = q.b ? `rgba(242,210,122,${.45 * a})` : `rgba(147,197,253,${.4 * a})`; fx.lineWidth = q.r * .7;
          fx.beginPath(); fx.moveTo(x2, y2); fx.lineTo(x, y); fx.stroke();
        }
        const sz = q.r * 5; fx.globalAlpha = a; fx.drawImage(q.b ? FSG : FSB, x - sz / 2, y - sz / 2, sz, sz); fx.globalAlpha = 1;
      }
      fx.restore();
    }
  }

  function renderAt(t) {
    camTL.seek(t, true);
    for (const k in FXS) delete FXS[k];
    const S = faceStates(t);
    for (const k of ["A", "B"]) if (applyFace(FACES[k], S[k])) applyCam(FACES[k], t);
    drawDrums();
    drawFX(t);
  }

  // ------------------------------------------------------------ DOM timeline helpers
  const tl = gsap.timeline({ paused: true });
  function fi(sel, t, d, from, to, ease) {
    tl.fromTo(sel, from, Object.assign({ duration: d, ease: ease || "power3.out", immediateRender: false }, to), t);
  }
  function vis(sel, a, b) { tl.set(sel, { visibility: "visible" }, a); if (b != null) tl.set(sel, { visibility: "hidden" }, b); }
  // kinetic type: per-word 3D rise (rotateX from below, settles flat)
  function wIn(sel, t, st) {
    fi(sel + " .wd", t, .65, { opacity: 0, rotationX: -82, yPercent: 45, filter: "blur(8px)" },
      { opacity: 1, rotationX: 0, yPercent: 0, filter: "blur(0px)", stagger: st || .07 }, "power3.out");
  }
  function wOut(sel, t) { fi(sel + " .wd", t, .24, { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(8px)", stagger: .015 }, "power2.in"); }
  function fadeIn(sel, t, d, st) { fi(sel, t, d || .7, { opacity: 0, filter: "blur(14px)" }, { opacity: 1, filter: "blur(0px)", stagger: st || 0 }, "power2.out"); }
  function fadeOut(sel, t, d) { fi(sel, t, d || .4, { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(14px)" }, "power2.in"); }
  function draw(sel, t, d, st) { fi(sel, t, d || 1.1, { "--d": 1 }, { "--d": 0, stagger: st || 0 }, "power2.inOut"); }
  function kick(sel, t) { fi(sel, t, .8, { opacity: 0, letterSpacing: "0.62em" }, { opacity: 1, letterSpacing: "0.3em" }, "expo.out"); }
  function letters(sel, t, st) {
    fi(sel, t, .95, { opacity: 0, rotationY: -100, y: 34, filter: "blur(12px)" }, { opacity: 1, rotationY: 0, y: 0, filter: "blur(0px)", stagger: st }, "expo.out");
  }
  function invEase(name, q) { const e = gsap.parseEase(name); let lo = 0, hi = 1;
    for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (e(m) < q) lo = m; else hi = m; } return (lo + hi) / 2; }

  // HUD blocks live on their scene's face: show each only while its scene is on screen
  for (const [sel, a, b] of [["#lk1", 0, 7.4], ["#h2", 6.4, 15.25], ["#h3,#h3s", 14.25, 29.3], ["#h4,#h4list,#h4pips", 28.2, 40.0],
    ["#h5", 39.0, 51.3], ["#h6", 50.1, 59.25], ["#h7", 58.25, 65.25], ["#h8,#h8f", 64.2, 74.35], ["#h8d", 73.8, 82.05],
    ["#h9", 81.15, 87.4], ["#lk10,#h10", 86.3, 93.1]]) {
    const els = [...document.querySelectorAll(sel)];
    if (els.length) { if (a > 0) tl.set(els, { visibility: "hidden" }, 0); vis(els, a, b); }
  }

  // ============================================================ S1 cold open 0-7 (face A)
  RG = RA;
  vis("#s1", 0, 7.4);
  cam(0, 3.8, { dist: 0, roll: 0 }, "power3.out");
  cam(0, 6.2, { yaw: 5 }, "sine.inOut");
  cam(3.8, 2.4, { dist: -160 }, "sine.inOut");
  cam(6.2, .9, { dist: -1150 }, "power3.in");
  amb("FLOOR", 2.2, 2.4, .6);
  amb("SHAFT", 1.0, 2.6, 1); amb("SHAFT", 5.9, .8, 0);
  fi("#s1core", 0, 1.4, { opacity: .45, scale: .55 }, { opacity: 1, scale: 1 }, "power2.out");
  fi("#s1core", 3.0, 1.2, { opacity: 1 }, { opacity: .5 }, "sine.inOut");
  fi("#s1core", 6.2, .7, { opacity: .5, scale: 1 }, { opacity: 1, scale: 2.3 }, "power3.in");
  fi("#s1ringA,#s1ringB", .5, 1.2, { opacity: 0 }, { opacity: 1 }, "power2.out");
  tl.fromTo("#s1ringA", { rotation: 0 }, { rotation: 140, duration: 7.4, ease: "none", immediateRender: false }, 0);
  tl.fromTo("#s1ringB", { rotation: 0 }, { rotation: -110, duration: 7.4, ease: "none", immediateRender: false }, 0);
  fi("#lk1 .lk-kick", 0, 1.2, { opacity: .6, letterSpacing: "0.62em" }, { opacity: 1, letterSpacing: "0.34em" }, "expo.out");
  fi("#lk1 .lk-back", 2.2, 1.0, { opacity: 0 }, { opacity: 1 }, "sine.inOut");
  letters("#lk1 .lt", 2.6, .08);
  fi("#lk1 .lk-rule", 4.2, .8, { opacity: 0, scaleX: 0 }, { opacity: 1, scaleX: 1 }, "power3.out");
  fi("#lk1", 6.2, .5, { opacity: 1, scale: 1, filter: "blur(0px)" }, { opacity: 0, scale: 1.22, filter: "blur(10px)" }, "power2.in");

  // ============================================================ S2 problem 7-15 (face B)
  RG = RB;
  const s2 = L.s2, T2S = 6.6, T2D = 7.6;
  vis("#s2", 6.4, 15.25);
  cut(6.4, { x: 0, y: 0, z: 0, dist: -P, yaw: s2.yaw0, pitch: 3, roll: 0 });
  cam(T2S, T2D, { yaw: s2.yaw1 }, "power1.inOut");
  cam(T2S, 7.8, { pitch: -3 }, "sine.inOut");
  cam(14.2, 1.0, { yaw: s2.yaw1 + 28 }, "power2.in");
  amb("SHAFT", 6.4, .1, .35);
  fadeIn("#s2 .pnl", 6.5, .8, .05);
  draw("#s2 .ico", 6.8, 1.3, .1);
  {
    const thr = V ? 24 : 34, e = "power1.inOut";
    for (let i = 0; i < 6; i++) {
      const q = (s2.step * i + thr - s2.yaw0) / (s2.yaw1 - s2.yaw0);
      if (q > 0 && q < 1) fadeOut(`#s2c${i}`, T2S + T2D * invEase(e, q) - .2, .4);
    }
  }
  for (let i = 0; i < 6; i++) {
    const q = (s2.step * i - s2.yaw0) / (s2.yaw1 - s2.yaw0);
    if (q <= 0) continue;
    const tc = q >= 1 ? 13.6 : T2S + T2D * invEase("power1.inOut", q);
    fi(`#s2c${i} .lit`, tc - .35, .3, { opacity: 0 }, { opacity: 1 }, "power2.out");
    if (q < 1 && tc + .5 < 13.9) fi(`#s2c${i} .lit`, tc + .5, .4, { opacity: 1 }, { opacity: 0 }, "power2.in");
  }
  wIn("#h2", 7.4);

  // ============================================================ S3 how it works 15-29 (face A)
  RG = RA;
  const s3 = L.s3, gap = s3.gap;
  vis("#s3", 14.25, 29.3);
  const nodePos = i => (i - 1.5) * gap;
  if (!V) {
    cut(14.25, { x: nodePos(0) + 160, y: 20, z: 0, dist: s3.dist, yaw: 0, pitch: -6, roll: 0 });
    cam(14.9, 1.3, { yaw: 22 }, "power3.out");
  } else {
    cut(14.25, { x: 0, y: nodePos(0) + 60, z: 0, dist: s3.dist, yaw: 0, pitch: 14, roll: 0, oy: 30 });
    cam(14.9, 1.3, { pitch: 8 }, "power3.out");
    cam(14.9, 9.0, { yaw: -6 }, "sine.inOut");
  }
  amb("SHAFT", 14.25, .1, 0); amb("FLOOR", 14.25, .1, .6);
  fadeIn("#s3 .node", 14.35, .7, .08);
  draw("#s3 .ico", 14.6, 1.2, .15);
  const railAx = V ? "scaleY" : "scaleX", railO = V ? "50% 0%" : "0% 50%";
  tl.set("#s3rail", { [railAx]: 0, transformOrigin: railO }, 14.25);
  fi("#s3rail,#s3 .stem", 14.6, .8, { opacity: 0 }, { opacity: 1 }, "power2.out");
  fi("#s3pulse", 15.7, .6, { opacity: 0, scale: .3 }, { opacity: 1, scale: 1 }, "expo.out");
  fi("#s3n0 .lit", 16.0, .4, { opacity: 0 }, { opacity: 1 });
  for (let i = 0; i < 3; i++) {
    const ts = 16.6 + i * 2.6;
    const ax = V ? "y" : "x";
    fi("#s3pulse", ts, 2.0, { [ax]: i * gap }, { [ax]: (i + 1) * gap }, "power2.inOut");
    fi("#s3rail", ts, 2.0, { [railAx]: i / 3 }, { [railAx]: (i + 1) / 3 }, "power2.inOut");
    if (!V) cam(ts + .12, 2.1, { x: nodePos(i + 1) + 160 }, "power2.inOut");
    else cam(ts + .12, 2.1, { y: nodePos(i + 1) + 60 }, "power2.inOut");
    fi(`#s3n${i + 1} .lit`, ts + 1.85, .4, { opacity: 0 }, { opacity: 1 });
  }
  if (!V) cam(24.05, 3.0, { x: 0, y: 40, yaw: 0, pitch: -3, dist: 1130 }, "power2.inOut");
  else cam(24.05, 3.0, { y: 0, yaw: 0, pitch: 0, dist: 1350, oy: -20 }, "power2.inOut");
  cam(28.2, .9, { dist: -650 }, "power3.in");
  kick("#h3 .kick", 15.3);
  if (V) fi("#h3 .kick", 16.3, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  else fi("#h3 .kick", 28.3, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  wIn("#h3s", 25.5); wOut("#h3s", 28.3);

  // ============================================================ S4 eight gates 29-40 (face B)
  RG = RB;
  const s4 = L.s4;
  vis("#s4", 28.2, 40.0);
  const gz = k => -k * s4.sp + s4.stop - P;
  cut(28.2, { x: 0, y: s4.fy, z: gz(0) + 2650, dist: 0, yaw: 0, pitch: 0, roll: -2, ox: s4.fx, oy: V ? 150 : 0 });
  cam(28.7, 1.2, { z: gz(0) }, "expo.out");
  cam(28.7, 9.7, { roll: 2 }, "sine.inOut");
  amb("SHAFT", 28.2, .1, 0); amb("FLOOR", 28.2, .1, .35);
  for (let k = 0; k < 8; k++) fi(`#s4g${k}`, 28.6 + k * .06, .7, { opacity: 0 }, { opacity: 1 }, "power2.out");
  for (let k = 0; k < 8; k++) {
    const tlit = 29.65 + k * 1.1;
    if (k > 0) {
      const tm = 29.9 + (k - 1) * 1.1;
      cam(tm, .7, { z: gz(k) }, "power2.inOut");
      fi(`#s4g${k - 1}`, tm + .18, .3, { opacity: 1 }, { opacity: 0 }, "power1.in");
    }
    fi(`#s4g${k} .gate-lit`, tlit, .35, { opacity: 0 }, { opacity: 1 }, "power2.out");
    fi(`#s4g${k} .pchk`, tlit, .35, { opacity: 0, scale: .4 }, { opacity: 1, scale: 1 }, "expo.out");
    fi(`#s4g${k} .plate .dot`, tlit + .05, .3, { opacity: 0 }, { opacity: 1 }, "power2.out");
    if (!V) {
      fi(`#h4i${k} .gname`, tlit, .3, { color: "#93C5FD" }, { color: "#F2D27A" }, "power2.out");
      fi(`#h4i${k} .gck svg`, tlit, .3, { opacity: 0, scale: .4 }, { opacity: 1, scale: 1 }, "expo.out");
    } else {
      fi(`#h4p${k}`, tlit, .3, { "--on": 0 }, { "--on": 1 }, "power2.out");
    }
  }
  cam(38.4, 1.1, { z: gz(7) - 1700, pitch: -40 }, "power2.in");
  wIn("#h4", 29.3);
  if (!V) fi("#h4list .gi", 29.5, .5, { opacity: 0, x: -20 }, { opacity: 1, x: 0, stagger: .06 }, "expo.out");
  else fi("#h4pips i", 29.5, .5, { opacity: 0 }, { opacity: 1, stagger: .05 }, "power2.out");

  // ============================================================ S5 protection 40-51 (face A)
  RG = RA;
  const s5 = L.s5;
  vis("#s5", 39.0, 51.3);
  cut(39.0, { x: 0, y: s5.y, z: 0, dist: s5.d0, yaw: -10, pitch: -58, roll: 0, ox: 0, oy: V ? 120 : 0 });
  cam(39.3, 7.3, { pitch: -12, dist: s5.d1, yaw: 0 }, "power2.inOut");
  cam(46.6, 3.6, { pitch: -9, dist: s5.d1 - 40 }, "sine.inOut");
  amb("FLOOR", 39.0, 1.2, .6);
  fi("#s5base", 39.2, .9, { opacity: 0 }, { opacity: 1 }, "power2.out");
  fadeIn("#s5 .tile", 39.3, .7, .07);
  draw("#s5 .ico", 39.6, 1.2, .1);
  for (let i = 0; i < 6; i++) {
    const t = 41.6 + i * .6;
    fi(`#s5t${i} .lit`, t, .4, { opacity: 0 }, { opacity: 1 }, "power2.out");
    fi(`#s5t${i} .tdot`, t + .05, .3, { opacity: 0, scale: .3 }, { opacity: 1, scale: 1 }, "expo.out");
  }
  fi("#s5ring", 42.2, 2.2, { attr: { "stroke-dashoffset": 188.5 } }, { attr: { "stroke-dashoffset": 0 } }, "power2.inOut");
  fi("#s5knob", 42.8, .45, { x: 0 }, { x: 40 }, "power3.out");
  wIn("#h5", 40.3);

  // ============================================================ S6 control 51-59 (face B)
  RG = RB;
  const s6 = L.s6;
  vis("#s6", 50.1, 59.25);
  cut(50.1, { x: 0, y: 0, z: 0, dist: s6.dist + 320, yaw: -32, pitch: 4, roll: 0, ox: s6.ox, oy: s6.oy });
  cam(50.9, 7.7, { yaw: 24 }, "power2.inOut");
  cam(50.9, 2.2, { dist: s6.dist }, "expo.out");
  cam(50.9, 7.7, { pitch: -3 }, "sine.inOut");
  amb("FLOOR", 50.1, .1, .45);
  fadeIn("#s6phone", 50.4, .7);
  fi("#s6bar1", 52.4, 1.1, { scaleX: 0 }, { scaleX: .64 }, "power3.out");
  fi("#s6bar2", 52.7, 1.1, { scaleX: 0 }, { scaleX: .2 }, "power3.out");
  fi("#s6blk", 54.0, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  fi("#s6rdy", 54.05, .35, { opacity: 0, scale: .85 }, { opacity: 1, scale: 1 }, "expo.out");
  kick("#h6 .kick", 51.4);
  wIn("#h6a", 51.7); wIn("#h6b", 54.4, .06);

  // ============================================================ S7 license 59-65 (face A, rack focus)
  RG = RA;
  vis("#s7", 58.25, 65.25);
  cut(58.25, { x: 0, y: 0, z: 0, dist: 440, yaw: V ? 0 : -7, pitch: V ? 4 : 0, roll: 0, ox: 0, oy: V ? 60 : 0 });
  cam(58.6, 6.4, V ? { dist: 200, pitch: -2 } : { dist: 150, yaw: 6 }, "sine.inOut");
  amb("FLOOR", 58.25, .1, .4); amb("SHAFT", 58.25, 1.5, .45);
  const B = (a) => `blur(${a}px)`;
  fi("#s7card", 58.55, .8, { opacity: 0, filter: B(16) }, { opacity: 1, filter: B(0) }, "power2.out");
  fi("#s7dev", 58.55, .8, { opacity: 0, filter: B(16) }, { opacity: .6, filter: B(8) }, "power2.out");
  fi("#s7acc", 58.55, .8, { opacity: 0, filter: B(16) }, { opacity: .5, filter: B(14) }, "power2.out");
  fi("#s7card", 61.2, .6, { opacity: 1, filter: B(0) }, { opacity: .55, filter: B(10) }, "power2.inOut");
  fi("#s7dev", 61.2, .6, { opacity: .6, filter: B(8) }, { opacity: 1, filter: B(0) }, "power2.inOut");
  fi("#s7acc", 61.2, .6, { opacity: .5, filter: B(14) }, { opacity: .6, filter: B(8) }, "power2.inOut");
  fi("#s7card", 62.9, .6, { opacity: .55, filter: B(10) }, { opacity: .45, filter: B(14) }, "power2.inOut");
  fi("#s7dev", 62.9, .6, { opacity: 1, filter: B(0) }, { opacity: .55, filter: B(8) }, "power2.inOut");
  fi("#s7acc", 62.9, .6, { opacity: .6, filter: B(8) }, { opacity: 1, filter: B(0) }, "power2.inOut");
  kick("#h7 .kick", 59.3);
  fi("#h7a .wd", 59.35, .5, { opacity: 0, filter: "blur(6px)" }, { opacity: 1, filter: "blur(0px)", stagger: .03 }, "power2.out");
  wIn("#h7b", 61.3); wIn("#h7c", 63.0);

  // ============================================================ S8a outcome 65-74 (face B)
  RG = RB;
  vis("#s8", 64.2, 74.35);
  cut(64.2, { x: 0, y: 0, z: 0, dist: 360, yaw: 8, pitch: 2, roll: 0, ox: 0, oy: 0 });
  cam(64.6, 8.8, { dist: 30, yaw: -1.5, pitch: 0 }, "power2.out");
  amb("FLOOR", 64.2, .1, .3);
  fi("#s8 .pnl", 64.75, 1.2, { opacity: 0, rotationY: 70, transformOrigin: "0% 50%" }, { opacity: 1, rotationY: 0, stagger: .12 }, "expo.out");
  for (let i = 0; i < 4; i++) {
    camTL.fromTo(CNT, { ["n" + i]: 0 }, { ["n" + i]: LAYO.n8[i], duration: 2.2, ease: "power2.out", immediateRender: false }, 66.2 + i * .15);
    camTL.fromTo(CNT, { ["m" + i]: 0 }, { ["m" + i]: LAYO.m8[i], duration: 2.0, ease: "power2.out", immediateRender: false }, 67.0 + i * .15);
    fi(`#s8c${i} .lit`, 68.7 + i * .1, .5, { opacity: 0 }, { opacity: 1 }, "power2.out");
  }
  wIn("#h8", 64.95);
  fi("#h8f", 66.0, .8, { opacity: 0 }, { opacity: 1 }, "power2.out");
  // rack focus into the disclaimer
  fi("#h8 .wd", 73.4, .45, { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(14px)" }, "power2.in");
  fi("#h8f", 73.4, .45, { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(14px)" }, "power2.in");
  fi("#s8 .pnl", 73.4, .55, { opacity: 1, z: 0, filter: "blur(0px)" }, { opacity: 0, z: -500, filter: "blur(16px)", stagger: .02 }, "power2.in");

  // ============================================================ S8b disclaimer 74-81.5 (face B, static)
  amb("SKY", 73.8, .6, .32);
  amb("FLOOR", 73.8, .6, .12);
  cut(74.3, { dist: 0, x: 0, y: 0, z: 0, pitch: 0, oy: 0 });
  cam(74.3, 7.7, { yaw: RB.cur.yaw + 5 }, "none");
  fi("#h8d", 73.98, .32, { opacity: 0, filter: "blur(14px)" }, { opacity: 1, filter: "blur(0px)" }, "power2.out");

  // ============================================================ S9 pricing 81.5-87 (face A)
  RG = RA;
  const s9 = L.s9;
  vis("#s9", 81.15, 87.4);
  cut(81.15, { x: V ? 0 : -260, y: V ? -160 : 0, z: 0, dist: 280, yaw: 10, pitch: V ? 6 : 0, roll: 0 });
  cam(81.3, 1.9, { x: 0, y: 0, yaw: 0, pitch: 0, dist: 120 }, "expo.out");
  cam(83.2, 3.4, { dist: 60 }, "sine.inOut");
  amb("FLOOR", 81.15, .1, .5); amb("SHAFT", 81.15, 1.5, .6);
  fi("#s9a", 81.35, 1.3, { opacity: 0, rotationY: -75, x: -260 }, { opacity: 1, rotationY: 0, x: 0 }, "expo.out");
  fi("#s9b", 81.53, 1.3, { opacity: 0, rotationY: 75, x: 260 }, { opacity: 1, rotationY: 0, x: 0 }, "expo.out");
  kick("#h9 .kick", 81.6);

  // ============================================================ S10 end card 87-93 (face B)
  RG = RB;
  vis("#s10", 86.3, 93.1);
  amb("SKY", 86.3, .1, 1);
  cut(86.3, { x: 0, y: 0, z: 0, dist: -280, yaw: -4, pitch: 0, roll: 0 });
  cam(86.5, 6.5, { dist: 520, yaw: 0, pitch: -4 }, "power2.out");
  amb("FLOOR", 86.3, 1.5, .4); amb("SHAFT", 86.3, 2.0, .8);
  fi("#s10core", 86.45, 1.5, { opacity: 0, scale: .7 }, { opacity: .7, scale: 1 }, "power2.out");
  fi("#s10ring", 86.6, 1.3, { opacity: 0 }, { opacity: 1 }, "power2.out");
  tl.fromTo("#s10ring", { rotation: 0 }, { rotation: 75, duration: 6.7, ease: "none", immediateRender: false }, 86.3);
  fi("#lk10 .lk-back", 86.8, .9, { opacity: 0 }, { opacity: 1 }, "sine.inOut");
  fi("#lk10 .lk-kick", 87.1, .9, { opacity: 0, letterSpacing: "0.62em" }, { opacity: 1, letterSpacing: "0.34em" }, "expo.out");
  letters("#lk10 .lt", 87.3, .06);
  fi("#lk10 .lk-rule", 88.2, .8, { opacity: 0, scaleX: 0 }, { opacity: 1, scaleX: 1 }, "power3.out");
  wIn("#h10 .body", 88.45, .045); wIn("#h10 .small", 89.0, .04);

  // ------------------------------------------------------------ finish
  tl.set({}, {}, 93); camTL.set({}, {}, 93);
  window.addEventListener("hf-seek", e => renderAt(e.detail.time));
  tl.eventCallback("onUpdate", () => renderAt(tl.time()));
  renderAt(0);
  window.__timelines["main"] = tl;
  window.__TR = TR.map(x => [x.t0, x.t1, x.name]);
})();
