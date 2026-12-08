/* Paytience 3D v2 timeline. One paused GSAP timeline for the DOM (registered), one paused camera timeline (CAM, SKY,
   FLOOR) that is seeked from hf-seek and drives the CSS world transform + the canvas sky. Pure function of time. */
(function () {
  const LAYO = window.LAY, V = LAYO.V, W = LAYO.W, H = LAYO.H, P = LAYO.P, L = LAYO.L;
  window.__timelines = window.__timelines || {};

  // ------------------------------------------------------------ seeded PRNG (mulberry32)
  function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const rnd = mulberry32(20261208);

  // ------------------------------------------------------------ camera state
  const CAM = { x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 3, dist: 4200, ox: 0, oy: 0, syo: 0, spo: 0 };
  const SKY = { a: 1 }, FLOOR = { a: 0 }, GLOW = { a: 1 };
  const camTL = gsap.timeline({ paused: true });
  const cur = Object.assign({}, CAM);
  function cam(t, d, to, ease) {
    const from = {}; for (const k in to) from[k] = cur[k];
    Object.assign(cur, to);
    camTL.fromTo(CAM, from, Object.assign({}, to, { duration: d, ease: ease || "power2.inOut", immediateRender: false }), t);
  }
  function cut(t, to) {
    const s = Object.assign({}, to);
    if ("yaw" in to) { cur.syo += cur.yaw - to.yaw; s.syo = cur.syo; }
    if ("pitch" in to) { cur.spo += cur.pitch - to.pitch; s.spo = cur.spo; }
    Object.assign(cur, s);
    camTL.set(CAM, s, t);
  }
  const vals = { SKY: { a: 1 }, FLOOR: { a: 0 } };
  function amb(name, obj, t, d, a, ease) {
    camTL.fromTo(obj, { a: vals[name].a }, { a: a, duration: d, ease: ease || "sine.inOut", immediateRender: false }, t);
    vals[name].a = a;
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
  const cv = document.getElementById("sky"), ctx = cv.getContext("2d");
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
  let R = null;
  function rot(x, y, z) {
    const r = R; let t;
    t = x * r.cy + z * r.sy; z = -x * r.sy + z * r.cy; x = t;          // rotateY
    t = y * r.cx - z * r.sx; z = y * r.sx + z * r.cx; y = t;           // rotateX
    t = x * r.cz - y * r.sz; y = x * r.sz + y * r.cz; x = t;           // rotateZ
    return [x, y, z];
  }
  function drawSky(t) {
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

  const world = document.getElementById("world"), stage = document.getElementById("stage");
  function applyCam(t) {
    world.style.transform = `translateZ(${-CAM.dist}px) rotateZ(${CAM.roll}deg) rotateX(${CAM.pitch}deg) rotateY(${CAM.yaw}deg) translate3d(${-CAM.x}px,${-CAM.y}px,${-CAM.z}px)`;
    stage.style.transform = `translate(${CAM.ox}px,${CAM.oy}px)`;
    drawSky(t);
  }
  function renderAt(t) { camTL.seek(t, true); applyCam(t); }

  // ------------------------------------------------------------ DOM timeline helpers
  const tl = gsap.timeline({ paused: true });
  function fi(sel, t, d, from, to, ease) {
    tl.fromTo(sel, from, Object.assign({ duration: d, ease: ease || "power3.out", immediateRender: false }, to), t);
  }
  function vis(sel, a, b) { tl.set(sel, { visibility: "visible" }, a); if (b != null) tl.set(sel, { visibility: "hidden" }, b); }
  function wIn(sel, t, st) { fi(sel + " .wd", t, .28, { opacity: 0, filter: "blur(10px)" }, { opacity: 1, filter: "blur(0px)", stagger: st || .07 }, "power2.out"); }
  function wOut(sel, t) { fi(sel + " .wd", t, .24, { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(8px)", stagger: .015 }, "power2.in"); }
  function fadeIn(sel, t, d, st) { fi(sel, t, d || .7, { opacity: 0, filter: "blur(14px)" }, { opacity: 1, filter: "blur(0px)", stagger: st || 0 }, "power2.out"); }
  function fadeOut(sel, t, d) { fi(sel, t, d || .4, { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(14px)" }, "power2.in"); }
  function invEase(name, q) { const e = gsap.parseEase(name); let lo = 0, hi = 1;
    for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (e(m) < q) lo = m; else hi = m; } return (lo + hi) / 2; }
  const fmt = n => Math.round(n).toLocaleString("en-US");

  // ============================================================ S1 cold open 0-7
  vis("#s1", 0, 7.1);
  cam(0, 3.8, { dist: 0, roll: 0 }, "power3.out");
  cam(0, 6.2, { yaw: 5 }, "sine.inOut");
  cam(3.8, 2.4, { dist: -160 }, "sine.inOut");
  cam(6.2, .8, { dist: -1150 }, "power3.in");
  amb("FLOOR", FLOOR, 2.2, 2.4, .6);
  fi("#s1core", 0, 1.4, { opacity: .45, scale: .55 }, { opacity: 1, scale: 1 }, "power2.out");
  fi("#s1core", 3.0, 1.2, { opacity: 1 }, { opacity: .5 }, "sine.inOut");
  fi("#s1core", 6.2, .7, { opacity: .5, scale: 1 }, { opacity: 1, scale: 2.3 }, "power3.in");
  fi("#s1core", 6.88, .2, { opacity: 1 }, { opacity: 0 }, "power1.in");
  fi("#s1ringA,#s1ringB", .5, 1.2, { opacity: 0 }, { opacity: 1 }, "power2.out");
  fi("#s1ringA,#s1ringB", 6.3, .4, { opacity: 1 }, { opacity: 0 }, "power2.in");
  tl.fromTo("#s1ringA", { rotation: 0 }, { rotation: 140, duration: 7, ease: "none", immediateRender: false }, 0);
  tl.fromTo("#s1ringB", { rotation: 0 }, { rotation: -110, duration: 7, ease: "none", immediateRender: false }, 0);
  fi("#lk1 .lk-kick", 0, 1.2, { opacity: .6, letterSpacing: "0.62em" }, { opacity: 1, letterSpacing: "0.34em" }, "expo.out");
  fi("#lk1 .lk-back", 2.2, 1.0, { opacity: 0 }, { opacity: 1 }, "sine.inOut");
  fi("#lk1 .lt", 2.6, .6, { opacity: 0, filter: "blur(12px)", y: 26 }, { opacity: 1, filter: "blur(0px)", y: 0, stagger: .08 }, "expo.out");
  fi("#lk1 .lk-rule", 4.2, .7, { opacity: 0, scaleX: 0 }, { opacity: 1, scaleX: 1 }, "power2.out");
  fi("#lk1", 6.2, .5, { opacity: 1, scale: 1, filter: "blur(0px)" }, { opacity: 0, scale: 1.22, filter: "blur(10px)" }, "power2.in");

  // ============================================================ S2 problem 7-15
  const s2 = L.s2;
  vis("#s2", 6.9, 15.05);
  cut(6.95, { x: 0, y: 0, z: 0, dist: -P, yaw: s2.yaw0, pitch: 3, roll: 0 });
  cam(6.95, 7.25, { yaw: s2.yaw1 }, "power1.inOut");
  cam(6.95, 7.6, { pitch: -3 }, "sine.inOut");
  cam(14.2, .8, { yaw: s2.yaw1 + 45 }, "power2.in");
  fadeIn("#s2 .pnl", 6.95, .7, .05);
  {
    const thr = V ? 24 : 34, e = "power1.inOut";
    for (let i = 0; i < 6; i++) {
      const q = (s2.step * i + thr - s2.yaw0) / (s2.yaw1 - s2.yaw0);
      if (q > 0 && q < 1) fadeOut(`#s2c${i}`, 6.95 + 7.25 * invEase(e, q) - .2, .4);
      else fadeOut(`#s2c${i}`, 14.55, .4);
    }
  }
  for (let i = 0; i < 6; i++) {
    const q = (s2.step * i - s2.yaw0) / (s2.yaw1 - s2.yaw0);
    if (q <= 0) continue;
    const tc = q >= 1 ? 13.6 : 6.95 + 7.25 * invEase("power1.inOut", q);
    fi(`#s2c${i} .lit`, tc - .35, .3, { opacity: 0 }, { opacity: 1 }, "power2.out");
    if (q < 1 && tc + .5 < 13.9) fi(`#s2c${i} .lit`, tc + .5, .4, { opacity: 1 }, { opacity: 0 }, "power2.in");
  }
  wIn("#h2", 7.4); wOut("#h2", 14.45);

  // ============================================================ S3 how it works 15-29
  const s3 = L.s3, gap = s3.gap;
  vis("#s3", 14.95, 29.05);
  const nodePos = i => (i - 1.5) * gap;
  if (!V) {
    cut(15.0, { x: nodePos(0) + 160, y: 20, z: 0, dist: s3.dist, yaw: 0, pitch: -6, roll: 0 });
    cam(15.0, 1.0, { yaw: 22 }, "power3.out");
  } else {
    cut(15.0, { x: 0, y: nodePos(0) + 60, z: 0, dist: s3.dist, yaw: 0, pitch: 14, roll: 0, oy: 30 });
    cam(15.0, 1.0, { pitch: 8 }, "power3.out");
    cam(15.0, 9.0, { yaw: -6 }, "sine.inOut");
  }
  fadeIn("#s3 .node", 15.0, .7, .08);
  fi("#s3rail,#s3 .stem", 15.2, .8, { opacity: 0 }, { opacity: 1 }, "power2.out");
  fi("#s3pulse", 15.7, .6, { opacity: 0, scale: .3 }, { opacity: 1, scale: 1 }, "expo.out");
  fi("#s3n0 .lit", 16.0, .4, { opacity: 0 }, { opacity: 1 });
  for (let i = 0; i < 3; i++) {
    const ts = 16.6 + i * 2.6;
    const ax = V ? "y" : "x";
    fi("#s3pulse", ts, 2.0, { [ax]: i * gap }, { [ax]: (i + 1) * gap }, "power2.inOut");
    if (!V) cam(ts + .12, 2.1, { x: nodePos(i + 1) + 160 }, "power2.inOut");
    else cam(ts + .12, 2.1, { y: nodePos(i + 1) + 60 }, "power2.inOut");
    fi(`#s3n${i + 1} .lit`, ts + 1.85, .4, { opacity: 0 }, { opacity: 1 });
  }
  if (!V) cam(24.05, 3.0, { x: 0, y: 40, yaw: 0, pitch: -3, dist: 1130 }, "power2.inOut");
  else cam(24.05, 3.0, { y: 0, yaw: 0, pitch: 0, dist: 1350, oy: -20 }, "power2.inOut");
  cam(28.2, .8, { dist: -650 }, "power3.in");
  fi("#h3 .kick", 15.3, .6, { opacity: 0, letterSpacing: "0.6em" }, { opacity: 1, letterSpacing: "0.3em" }, "expo.out");
  if (V) fi("#h3 .kick", 16.3, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  else fi("#h3 .kick", 28.3, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  wIn("#h3s", 25.6); wOut("#h3s", 28.3);
  fadeOut("#s3 .node,#s3rail,#s3 .stem,#s3pulse", 28.45, .45);

  // ============================================================ S4 eight gates 29-40
  const s4 = L.s4;
  vis("#s4", 28.95, 40.0);
  const gz = k => -k * s4.sp + s4.stop - P;
  cut(29.0, { x: 0, y: s4.fy, z: gz(0) + 2650, dist: 0, yaw: 0, pitch: 0, roll: -2, ox: s4.fx, oy: V ? 150 : 0 });
  cam(29.0, .9, { z: gz(0) }, "power3.out");
  cam(29.0, 9.4, { roll: 2 }, "sine.inOut");
  amb("FLOOR", FLOOR, 29.0, 1.0, .35);
  for (let k = 0; k < 8; k++) fi(`#s4g${k}`, 29.0 + k * .06, .7, { opacity: 0 }, { opacity: 1 }, "power2.out");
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
  fi("#s4g7", 38.7, .35, { opacity: 1 }, { opacity: 0 }, "power1.in");
  wIn("#h4", 29.3);
  if (!V) fi("#h4list .gi", 29.5, .5, { opacity: 0, x: -20 }, { opacity: 1, x: 0, stagger: .06 }, "expo.out");
  else fi("#h4pips i", 29.5, .5, { opacity: 0 }, { opacity: 1, stagger: .05 }, "power2.out");
  wOut("#h4", 39.2);
  if (!V) fi("#h4list .gi", 39.2, .3, { opacity: 1 }, { opacity: 0, stagger: .02 }, "power2.in");
  else fi("#h4pips i", 39.2, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");

  // ============================================================ S5 protection 40-51
  const s5 = L.s5;
  vis("#s5", 39.55, 51.05);
  cut(39.6, { x: 0, y: s5.y, z: 0, dist: s5.d0, yaw: -10, pitch: -58, roll: 0, ox: 0, oy: V ? 120 : 0 });
  cam(39.6, 7.0, { pitch: -12, dist: s5.d1, yaw: 0 }, "power2.inOut");
  cam(46.6, 3.8, { pitch: -9, dist: s5.d1 - 40 }, "sine.inOut");
  cam(50.3, .7, { dist: s5.d1 + 600 }, "power2.in");
  amb("FLOOR", FLOOR, 39.6, 1.2, .6);
  fi("#s5base", 39.6, .9, { opacity: 0 }, { opacity: 1 }, "power2.out");
  fadeIn("#s5 .tile", 39.7, .7, .07);
  for (let i = 0; i < 6; i++) {
    const t = 41.6 + i * .6;
    fi(`#s5t${i} .lit`, t, .4, { opacity: 0 }, { opacity: 1 }, "power2.out");
    fi(`#s5t${i} .tdot`, t + .05, .3, { opacity: 0, scale: .3 }, { opacity: 1, scale: 1 }, "expo.out");
  }
  fi("#s5ring", 42.2, 2.2, { attr: { "stroke-dashoffset": 188.5 } }, { attr: { "stroke-dashoffset": 0 } }, "power2.inOut");
  fi("#s5knob", 42.8, .45, { x: 0 }, { x: 40 }, "power3.out");
  wIn("#h5", 40.3); wOut("#h5", 50.35);
  fadeOut("#s5 .tile,#s5base", 50.4, .45);

  // ============================================================ S6 control 51-59
  const s6 = L.s6;
  vis("#s6", 50.95, 59.05);
  cut(51.0, { x: 0, y: 0, z: 0, dist: s6.dist + 320, yaw: -32, pitch: 4, roll: 0, ox: s6.ox, oy: s6.oy });
  cam(51.0, 7.6, { yaw: 24 }, "power2.inOut");
  cam(51.0, 2.0, { dist: s6.dist }, "expo.out");
  cam(51.0, 7.6, { pitch: -3 }, "sine.inOut");
  amb("FLOOR", FLOOR, 51.0, 1.0, .45);
  fadeIn("#s6phone", 51.0, .7);
  fi("#s6bar1", 52.4, 1.1, { scaleX: 0 }, { scaleX: .64 }, "power3.out");
  fi("#s6bar2", 52.7, 1.1, { scaleX: 0 }, { scaleX: .2 }, "power3.out");
  fi("#s6blk", 54.0, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  fi("#s6rdy", 54.05, .35, { opacity: 0, scale: .85 }, { opacity: 1, scale: 1 }, "expo.out");
  fi("#h6 .kick", 51.4, .6, { opacity: 0, letterSpacing: "0.6em" }, { opacity: 1, letterSpacing: "0.3em" }, "expo.out");
  wIn("#h6a", 51.7); wIn("#h6b", 54.4, .06);
  fi("#h6 .kick", 58.45, .25, { opacity: 1 }, { opacity: 0 }, "power2.in");
  wOut("#h6a", 58.45); wOut("#h6b", 58.45);
  fadeOut("#s6phone", 58.5, .45);

  // ============================================================ S7 license 59-65 (rack focus)
  vis("#s7", 58.95, 65.05);
  cut(59.0, { x: 0, y: 0, z: 0, dist: 420, yaw: V ? 0 : -7, pitch: V ? 4 : 0, roll: 0, ox: 0, oy: V ? 60 : 0 });
  cam(59.0, 6.0, V ? { dist: 200, pitch: -2 } : { dist: 150, yaw: 6 }, "sine.inOut");
  amb("FLOOR", FLOOR, 59.0, 1.0, .4);
  const B = (a) => `blur(${a}px)`;
  fi("#s7card", 59.0, .7, { opacity: 0, filter: B(16) }, { opacity: 1, filter: B(0) }, "power2.out");
  fi("#s7dev", 59.0, .7, { opacity: 0, filter: B(16) }, { opacity: .6, filter: B(8) }, "power2.out");
  fi("#s7acc", 59.0, .7, { opacity: 0, filter: B(16) }, { opacity: .5, filter: B(14) }, "power2.out");
  fi("#s7card", 61.2, .55, { opacity: 1, filter: B(0) }, { opacity: .55, filter: B(10) }, "power2.inOut");
  fi("#s7dev", 61.2, .55, { opacity: .6, filter: B(8) }, { opacity: 1, filter: B(0) }, "power2.inOut");
  fi("#s7acc", 61.2, .55, { opacity: .5, filter: B(14) }, { opacity: .6, filter: B(8) }, "power2.inOut");
  fi("#s7card", 62.9, .55, { opacity: .55, filter: B(10) }, { opacity: .45, filter: B(14) }, "power2.inOut");
  fi("#s7dev", 62.9, .55, { opacity: 1, filter: B(0) }, { opacity: .55, filter: B(8) }, "power2.inOut");
  fi("#s7acc", 62.9, .55, { opacity: .6, filter: B(8) }, { opacity: 1, filter: B(0) }, "power2.inOut");
  fi("#s7card,#s7dev,#s7acc", 64.5, .45, { filter: B(0) }, { opacity: 0, filter: B(18) }, "power2.in");
  fi("#h7 .kick", 59.3, .6, { opacity: 0, letterSpacing: "0.6em" }, { opacity: 1, letterSpacing: "0.3em" }, "expo.out");
  wIn("#h7a", 59.5); wIn("#h7b", 61.3); wIn("#h7c", 63.0);
  fi("#h7 .kick", 64.45, .25, { opacity: 1 }, { opacity: 0 }, "power2.in");
  wOut("#h7", 64.45);

  // ============================================================ S8a outcome 65-74
  vis("#s8", 64.95, 74.35);
  cut(65.0, { x: 0, y: 0, z: 0, dist: 330, yaw: 7, pitch: 2, roll: 0, ox: 0, oy: 0 });
  cam(65.0, 8.4, { dist: 30, yaw: -1.5, pitch: 0 }, "power2.out");
  amb("FLOOR", FLOOR, 65.0, 1.0, .3);
  fi("#s8 .pnl", 65.2, 1.1, { opacity: 0, rotationY: 70, transformOrigin: "0% 50%" }, { opacity: 1, rotationY: 0, stagger: .12 }, "expo.out");
  for (let i = 0; i < 4; i++) {
    fi(`#s8n${i}`, 66.2 + i * .15, 2.2, { innerText: 0 }, { innerText: LAYO.n8[i], modifiers: { innerText: v => fmt(parseFloat(v)) } }, "power2.out");
    fi(`#s8m${i}`, 67.0 + i * .15, 2.0, { innerText: 0 }, { innerText: LAYO.m8[i], modifiers: { innerText: v => fmt(parseFloat(v)) } }, "power2.out");
    fi(`#s8c${i} .lit`, 68.7 + i * .1, .5, { opacity: 0 }, { opacity: 1 }, "power2.out");
  }
  wIn("#h8", 65.3);
  fi("#h8f", 66.0, .8, { opacity: 0 }, { opacity: 1 }, "power2.out");
  wOut("#h8", 73.55);
  fi("#h8f", 73.55, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  fi("#s8 .pnl", 73.6, .7, { opacity: 1, z: 0 }, { opacity: 0, z: -700, stagger: .04 }, "power2.in");

  // ============================================================ S8b disclaimer 74-81.5
  amb("SKY", SKY, 73.8, .6, .32);
  amb("FLOOR", FLOOR, 73.8, .6, .12);
  cut(74.3, { dist: 0, x: 0, y: 0, z: 0, pitch: 0, oy: 0 });
  cam(74.3, 7.2, { yaw: cur.yaw + 5 }, "none");
  fi("#h8d", 74.0, .3, { opacity: 0 }, { opacity: 1 }, "power2.out");
  fi("#h8d", 81.2, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");
  amb("SKY", SKY, 81.3, .6, 1);

  // ============================================================ S9 pricing 81.5-87
  const s9 = L.s9;
  vis("#s9", 81.45, 87.1);
  cut(81.5, { x: V ? 0 : -260, y: V ? -160 : 0, z: 0, dist: 260, yaw: 10, pitch: V ? 6 : 0, roll: 0 });
  cam(81.5, 1.6, { x: 0, y: 0, yaw: 0, pitch: 0, dist: 120 }, "expo.out");
  cam(83.1, 3.4, { dist: 60 }, "sine.inOut");
  amb("FLOOR", FLOOR, 81.5, 1.0, .5);
  fi("#s9a", 81.6, 1.2, { opacity: 0, rotationY: -75, x: -260 }, { opacity: 1, rotationY: 0, x: 0 }, "expo.out");
  fi("#s9b", 81.78, 1.2, { opacity: 0, rotationY: 75, x: 260 }, { opacity: 1, rotationY: 0, x: 0 }, "expo.out");
  fi("#h9 .kick", 81.8, .6, { opacity: 0, letterSpacing: "0.6em" }, { opacity: 1, letterSpacing: "0.3em" }, "expo.out");
  fi("#s9a", 86.55, .4, { opacity: 1, rotationY: 0 }, { opacity: 0, rotationY: -40 }, "power2.in");
  fi("#s9b", 86.55, .4, { opacity: 1, rotationY: 0 }, { opacity: 0, rotationY: 40 }, "power2.in");
  fi("#h9 .kick", 86.55, .3, { opacity: 1 }, { opacity: 0 }, "power2.in");

  // ============================================================ S10 end card 87-93
  vis("#s10", 86.95, 93.1);
  cut(87.0, { x: 0, y: 0, z: 0, dist: -250, yaw: -4, pitch: 0, roll: 0 });
  cam(87.0, 6.0, { dist: 520, yaw: 0, pitch: -4 }, "power2.out");
  amb("FLOOR", FLOOR, 87.0, 1.5, .4);
  fi("#s10core", 87.0, 1.4, { opacity: 0, scale: .7 }, { opacity: .7, scale: 1 }, "power2.out");
  fi("#s10ring", 87.2, 1.2, { opacity: 0 }, { opacity: 1 }, "power2.out");
  tl.fromTo("#s10ring", { rotation: 0 }, { rotation: 70, duration: 6, ease: "none", immediateRender: false }, 87.0);
  fi("#lk10 .lk-back", 87.0, .8, { opacity: 0 }, { opacity: 1 }, "sine.inOut");
  fi("#lk10 .lk-kick", 87.2, .9, { opacity: 0, letterSpacing: "0.62em" }, { opacity: 1, letterSpacing: "0.34em" }, "expo.out");
  fi("#lk10 .lt", 87.35, .55, { opacity: 0, filter: "blur(12px)", y: 26 }, { opacity: 1, filter: "blur(0px)", y: 0, stagger: .06 }, "expo.out");
  fi("#lk10 .lk-rule", 88.2, .7, { opacity: 0, scaleX: 0 }, { opacity: 1, scaleX: 1 }, "power2.out");
  wIn("#h10 .body", 88.6, .05); wIn("#h10 .small", 89.3, .05);

  // ------------------------------------------------------------ finish
  tl.set({}, {}, 93); camTL.set({}, {}, 93);
  window.addEventListener("hf-seek", e => renderAt(e.detail.time));
  tl.eventCallback("onUpdate", () => renderAt(tl.time()));
  renderAt(0);
  window.__timelines["main"] = tl;
})();
