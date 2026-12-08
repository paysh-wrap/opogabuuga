# Paytience 3D marketing video v2

Pure-code, 3D-camera marketing film in two cuts. Storyboard: `STORYBOARD.md`.

| File | Format |
|------|--------|
| `paytience_3d_1920x1080.mp4` | 16:9, 1920x1080, 30 fps, 93 s, H.264 CRF 20 yuv420p + AAC 192k |
| `paytience_3d_1080x1920.mp4` | 9:16, 1080x1920, 30 fps, 93 s, H.264 CRF 20 yuv420p + AAC 192k |
| `stills/16x9-0N.png`, `stills/9x16-0N.png` | 6 full-resolution frames per cut, extracted with ffmpeg from the final MP4s |
| `src/index.html` (16:9), `src/vertical/index.html` (9:16) | the HyperFrames compositions (generated) |
| `src/gen.py`, `src/timeline.js` | generator (layout + markup + CSS per cut) and the shared camera/animation timeline |
| `src/audio.py` | code-generated soundtrack (numpy only) |
| `src/render.sh` | renders both cuts and encodes the finals with the soundtrack |

## How it is built
- One CSS 3D world (`#world`, `transform-style: preserve-3d`) in a `perspective: 1200px` stage. The camera is one object
  `CAM` (target x/y/z, yaw, pitch, roll, dist, lens shift) tweened on its own paused GSAP timeline and applied as
  `translateZ(-dist) rotateZ(roll) rotateX(pitch) rotateY(yaw) translate3d(-x,-y,-z)`; it is seeked from the
  HyperFrames `hf-seek` event, so every frame is a pure function of time.
- Behind the world a `<canvas>` sky is projected with the same camera: 520-560 seeded gold/blue points (mulberry32),
  streaking when the sky dolly is fast, a fogged gold grid floor clipped against the near plane, far glow planes and a
  horizon haze. The sky dolly is the integral of a smooth speed curve (no clock).
- Panels (rule cards, pipeline nodes, gates, dashboard tiles, phone, license, outcome and pricing cards) are HTML/CSS/SVG
  glass panels using the app tokens from `frontend/src/motion/hyperframes.css` (navy glass, gold hairline, blue/gold
  type; red/green only as tiny status dots). Headlines and small print are screen-space HUD text for crisp type.
- Deterministic: seeded PRNG, no `Date`, no unseeded `Math.random`, no network, local `assets/gsap.min.js` only.

## Scenes, timecodes and camera moves
| # | Time | Scene | Camera move |
|---|------|-------|-------------|
| 1 | 0.0-7.0 | Cold open: fly-through of gold points to a glowing core, "Paytience" lockup assembles | Push-in / fly-through, dive through the core |
| 2 | 7.0-15.0 | The problem: six rule cards, "Prop-firm rules are easy to break by hand." | Orbit inside a ring of cards (16:9 yaw -40 -> 144 deg, 9:16 yaw -30 -> 200 deg; cards fade as they leave frame left), whip out |
| 3 | 15.0-29.0 | How it works: TradingView alert -> Paytience engine (owner's server) -> your NinjaTrader 8 add-on -> your own account | Tracking shot following the gold pulse, pull-back reveal |
| 4 | 29.0-40.0 | Eight gates before every order | Fly-through of eight depth layers, each lights as passed |
| 5 | 40.0-51.0 | Protection while a trade is live (6 tiles) | Crane-down (pitch -58 -> -9 deg) |
| 6 | 51.0-59.0 | You stay in control: phone Today screen, "Paper mode first." / readiness checklist + typed confirmation | Orbit around the phone (yaw -32 -> +24 deg) |
| 7 | 59.0-65.0 | Your license: license number, one device, up to 10 accounts | Rack focus across three depth planes + slow dolly |
| 8a | 65.0-74.0 | Average week with 10 accounts (simulated), four cards with count-ups + assumptions footnote | Slow push-in with a small arc; cards swing in |
| 8b | 74.0-81.5 | Hypothetical-performance disclaimer, full screen, 46 px (16:9) / 52 px (9:16), readable 74.3-81.2 s | Locked off; only the far sky drifts |
| 9 | 81.5-87.0 | Pricing: $150 / month, $10,000 one time (lifetime license) | Truck + swing-in |
| 10 | 87.0-93.0 | End card: lockup, risk line, non-affiliation line (held from ~89.9 s to 93 s) | Pull-back / crane-up |

## Re-render
Needs Node 22, ffmpeg, and in the build folder `npm i hyperframes@0.10.23 gsap` (the compositions load
`assets/gsap.min.js`, copied from `node_modules/gsap/dist/gsap.min.js`).
```
python3 gen.py h && python3 gen.py v          # writes h/index.html and v/index.html (timeline.js is inlined)
python3 audio.py soundtrack_raw.wav
ffmpeg -i soundtrack_raw.wav -af volume=1.9dB soundtrack.wav     # -> about -18.3 LUFS, true peak -1.2 dBTP
./render.sh                                   # npx hyperframes render -o out.mp4 in h/ and v/, then
# ffmpeg -i out.mp4 -i soundtrack.wav -map 0:v -map 1:a -c:v libx264 -pix_fmt yuv420p -crf 20 -preset slow \
#        -c:a aac -b:a 192k -shortest -movflags +faststart final.mp4
```
(`src/` here holds the generated `index.html` files at their delivered paths; `gen.py` writes to `h/` and `v/` next to
itself, so copy them to `index.html` / `vertical/index.html` or run from a build folder.)

## Compliance notes
- Copy is only the copy the brief allows: no other performance, win-rate, pass-rate or income claims, no testimonials,
  no third-party logos (TradingView, NinjaTrader, Lucid Trading appear only as plain text). Section kickers
  (HOW IT WORKS, YOUR LICENSE, YOU STAY IN CONTROL, PRICING) are the brief's own scene names; "STEP 01-04",
  "GATE 1-8", account numbers 01-10 and phone UI labels (Cushion, Daily loss limit, Limit, Kill switch, Flatten,
  PAPER, BLOCKED/READY) are neutral labels.
- Weekly figures are exactly the brief's simulated numbers, labelled "(simulated)", with "if all 10 accounts get paid",
  the never-paid figure at >= 60 % of the headline number size (16:9: 37/60 px = 62 %; 9:16: 41/66 px = 62 %), the
  ever-paid / busted rates, and the full assumptions footnote on screen.
- The hypothetical-performance disclaimer is held full-screen 7.5 s at 46 px (16:9) / 52 px (9:16), sentence case, verbatim:
  "Figures are modelled on historical market data under prop-firm account rules (drawdown, daily loss limit, consistency, payouts). Hypothetical results have limitations, including the benefit of hindsight, and are not a promise of future results. Trading futures involves substantial risk of loss."
- The phone shows no dollar P&L: values are "—"; the only amount is the rule amount "DLL $600".
- End card: "Trading futures involves substantial risk of loss. Software, not advice." and "Not affiliated with Lucid
  Trading, NinjaTrader or TradingView."

## Licences
Rendered with HyperFrames (HeyGen, Apache-2.0) and GSAP (standard no-charge GSAP licence). Everything on screen and the
soundtrack are generated by code in `src/`; no footage, samples, music, stock or AI images. Persona craft guidance from
agency-agents (MIT) was read for the storyboard and review; nothing from that repo is included.

## Brand-guardian review
Method: after each full render, one frame every 2 s (`select='not(mod(n\,60))'`, 47 frames per cut) was extracted from
`final.mp4` into labelled contact sheets and read, and `-ss` frame grabs and `hyperframes snapshot` were used to spot-check
fixes. Each fix was re-rendered and the 2 s review run again.

| Check | Rule | Result |
|-------|------|--------|
| Clipping | No text or resting panel cut by the frame edge, in either cut | PASS_CLIP |
| Overlap | Headlines, HUD text and 3D panels never collide | PASS_OVL |
| Legibility | Headlines 64 / 72 px, HUD body 40 / 46 px, small print 28 / 32 px (16:9 / 9:16); card captions, rates and the assumptions footnote 24-28 px (smallest, read at full resolution); disclaimer 46 / 52 px (brief: >= 34 / >= 40) | PASS_LEG |
| Motion | Eased camera on every move, no stutter or pops between scenes, deterministic frames | PASS_MOT |
| Brand colour | Navy background; text only blue (#93C5FD family) / gold (#D4AF37, #F2D27A); red/green only as tiny dots; Inter | PASS_COL |
| Wordmark | "Paytience" on the opening and end cards | PASS |
| Copy | Only the brief's copy; weekly figures verbatim, "(simulated)", "if all 10 accounts get paid", never-paid at 62 % of headline size | PASS |
| Disclaimer | Full screen, held 7.5 s (>= 6 s) | PASS (41 words, readable in 7.5 s) |
| End lines | Risk line + non-affiliation line, held >= 3 s | PASS |
| 9:16 | Re-laid out (2x3 tiles, 2x2 outcome cards, vertical pipeline, stacked pricing), not cropped | PASS |
| Audio | about -18 LUFS, true peak <= -1 dBTP, AAC 192k | PASS (-18.3 LUFS, -1.2 dBTP) |

Fixes made during review (all re-rendered):
1. Section kickers were visible for the whole film -> start at opacity 0, shown only in their scene.
2. Card drop shadows drew hard dark rectangles in 3D -> outer shadow removed (gold hairline + inner glow only).
3. The floor grid vanished on one side under yaw -> near-plane segment clipping, 48 cross lines.
4. 16:9 gates overlapped the left checklist -> lens shift instead of a target offset; final layout gate frame width
   1000 px at x 330, headline + checklist at x 110 (last 16:9-only fix, re-rendered 2026-12-08 18:05).
5. Invented copy ("From alert to your own account", "1 device") removed -> kicker only, "One device".
6. Outcome rate lines wrapped mid-figure ("1 51%") -> no-wrap spans.
7. 9:16 overlaps: S3 kicker vs nodes (kicker hides while tracking), small print vs last node (overview dist 1350,
   print at y 1650), S4 headline vs frame, S5 headline vs grid, S7 headline vs accounts (lens shift down).
8. Frame 0 was almost empty -> the core, field and kicker are visible from frame 0 (thumbnail hook).
9. S2 end framing cut cards at the edge -> orbit end yaw 144 (16:9) / 200 (9:16); cards fade as they leave frame left.
10. S3 tracking paused on a half-cut node -> pull-back starts at 24.05 s.

Final review (2026-12-08): 16:9 re-rendered with fix 4 and re-checked at 2 s (47 frames) -> clean (cards that touch
the frame edge only do so while the camera orbits or tracks past them, never at rest). 9:16 unchanged since its clean
2 s review. Both finals: 93.0 s, H.264 + AAC. Stills taken at 4.5 / 13 / 30.5 / 47 / 71 / 91 s (9:16 still 02 at 12 s,
so no card is mid-orbit at the edge).

Final pass: FINAL_PASS
