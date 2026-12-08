# Paytience 3D marketing video v3 (9:16 only)

Same story, copy, figures, pricing, disclaimer and end card as v2 (word for word), rebuilt with two-scene 3D
transitions, layered motion graphics and a warmer, lower chime palette. Owner scope (2026-12-08): v3 is **9:16 only**;
no 16:9 cut was rendered or reviewed.

| File | Format |
|------|--------|
| `paytience_3d_v3_1080x1920.mp4` | 9:16, 1080x1920, 30 fps, 93 s, H.264 CRF 20 yuv420p + AAC 192k, faststart |
| `stills/9x16-0N.png` | 6 full-resolution frames extracted with ffmpeg from the final MP4 |
| `src/vertical/index.html` | the generated HyperFrames composition (loads `assets/gsap.min.js`) |
| `src/gen.py`, `src/timeline.js` | generator (layout, markup, CSS) and the shared timeline (cameras, transitions, FX) |
| `src/audio.py` | code-generated soundtrack (numpy only) |
| `src/render.sh` | renders the 9:16 cut and encodes the final with the soundtrack |

## What changed from v2
- **Two faces, two cameras.** Odd scenes (1, 3, 5, 7, 9) live on face A, even scenes (2, 4, 6, 8, 10) on face B. Each
  face has its own CSS 3D world, camera rig, canvas sky (seeded stars, gold grid floor, glows) and HUD text, so every
  cut shows both scenes at once in 3D. Face transforms, clip paths and masks are pure functions of time.
- **A different 3D transition at every cut** (table below), each with gold edge light, a code-drawn anamorphic flare
  and a whoosh retimed to peak at the transition's midpoint.
- **Motion-graphics layers:** per-word 3D rise for every headline (rotateX from below, settles flat), 3D letter cascade
  for the "Paytience" wordmark, gold light sweeps and anamorphic lens flares with blue/gold ghosts (FX canvas),
  volumetric light shafts in the sky on the opening, license, pricing and end scenes, icons drawn on as SVG line art,
  the pipeline rail drawing on behind the gold pulse, rack focus into the disclaimer, and the weekly figures counted
  up on 3D drum digits (one 10-face drum per digit, rolling with carry) that rest exactly on the brief's values.
- **Sound:** v2 pad and softened whooshes kept; whooshes retimed to the new transitions. All chimes and count-up
  ticks rebuilt warm and low (owner feedback): sine tones with a soft 2nd partial, fundamentals 220-660 Hz (A3, F4, G4,
  A4, C5, E5; v2 used 880-3200 Hz), 25 ms raised-cosine attack (15 ms on count-up tocks), smooth exponential decay,
  the chime bus low-passed at 2.5 kHz (4th order) and 5.5 dB quieter. Energy above 3 kHz in the count-up passage fell
  from 3.2e-2 to 1.0e-6 of the total (v2 -> v3).

## Transitions (timecodes)
| # | Time (s) | Cut | Transition |
|---|----------|-----|------------|
| 1 | 6.45-7.35 | Cold open -> The problem | Iris through the gold ring: the camera dives into the core while a gold ring opens a circular window onto the rule cards |
| 2 | 14.30-15.20 | The problem -> How it works | Cube rotate (Y axis) with a pull-back, gold edge light on the shared cube edge |
| 3 | 28.25-29.25 | How it works -> Eight gates | Z-tunnel whip: the pipeline zooms past with motion blur and radial gold/blue speed lines; the gate tunnel emerges from a gold-edged portal |
| 4 | 38.50-39.95 | Eight gates -> Protection | Camera dive through a glass panel: a frosted glass pane with a gold rim and light sweep approaches, fills the frame (scene behind blurs) and passes the lens |
| 5 | 50.15-51.30 | Protection -> You stay in control | Card-flip portal: the scene shrinks to a gold-edged card, flips 180 deg in depth (light flash at edge-on) and expands into the phone scene |
| 6 | 58.30-59.80 | You stay in control -> Your license | Voxel shatter: the frame dissolves in gold-lit 40 px voxels while the headline breaks into ~1,300 gold particles that fly along curved paths and re-form "Sign in with your license number." |
| 7 | 64.25-65.20 | Your license -> Weekly outcome | Page fold: the scene swings away on its left edge like a page, shaded, with a gold glint on the moving edge |
| 8 | 73.50-74.30 | Weekly outcome -> Disclaimer | Rack focus: cards and headline blur and recede, the disclaimer pulls into focus (static from 74.3 s to 81.2 s) |
| 9 | 81.20-82.00 | Disclaimer -> Pricing | Prism tilt (X axis): the disclaimer face rolls up and away, pricing rolls in from below, gold edge light on the seam |
| 10 | 86.35-87.35 | Pricing -> End card | Gold light-sweep wipe: a diagonal band of gold light with an anamorphic flare sweeps across and reveals the end card |

Scene timings, copy and camera moves inside each scene are v2's (see `../v2/STORYBOARD.md`); incoming scenes start their
cameras during the transition so nothing pops.

## Re-render
Needs Node 22, ffmpeg, Python 3 + numpy, and in the build folder `npm i hyperframes@0.10.23 gsap` (the composition
loads `assets/gsap.min.js`, copied from `node_modules/gsap/dist/gsap.min.js`). From a build folder holding `src/`'s files
and `v/assets/gsap.min.js`:
```
python3 gen.py v                                   # writes v/index.html (timeline.js is inlined)
python3 audio.py soundtrack_raw.wav
ffmpeg -i soundtrack_raw.wav -af "volume=3.9dB,alimiter=limit=0.83:attack=4:release=120:level=false" soundtrack.wav
./render.sh                                        # npx hyperframes render -o out.mp4 in v/, then
# ffmpeg -i v/out.mp4 -i soundtrack.wav -map 0:v -map 1:a -c:v libx264 -pix_fmt yuv420p -crf 20 -preset slow \
#        -c:a aac -b:a 192k -shortest -movflags +faststart v/final.mp4
```
Deterministic: seeded PRNG (mulberry32), no `Date`, no unseeded `Math.random`, no network, local GSAP only.

## Brand-guardian review (9:16)
Method: after each full render, one frame every 2 s (`select='not(mod(n\,60))'`, 47 frames) was pulled from the final MP4
into contact sheets and read. Transition frames were spot-checked with `hyperframes snapshot --at ...`, and every fix
was re-rendered and the 2 s review run again.

| Check | Rule | Result |
|-------|------|--------|
| Clipping | No text or resting panel cut by the frame edge | PASS (rule cards touch the edge only while the scene-2 orbit carries them out of frame, as in v2) |
| Overlap | Headlines, HUD text and panels never collide at rest | PASS |
| Legibility / hold | Text still while it must be read (settles >= 1.5 s before it leaves); type sizes unchanged from v2 (headline 72 px, body 46 px, small 32 px, disclaimer 52 px) | PASS |
| Motion | Eased camera and transitions (power2/power3/expo, sine drifts only), no pops between scenes, deterministic frames | PASS |
| Brand colour | Navy; text blue (#93C5FD family) / gold (#D4AF37, #F2D27A); light FX gold and blue only; red/green only as tiny dots | PASS |
| Wordmark | "Paytience" on the opening and end cards | PASS |
| Copy | v2 copy word for word, no new claims; weekly figures rest exactly on $485/$302, $967/$681, $1,212/$907, $1,614/$1,117, "(simulated)", "if all 10 accounts get paid", footnote on screen | PASS |
| Disclaimer | Verbatim, full screen, 52 px, fully static 74.3-81.2 s (same readable hold as v2) | PASS |
| End lines | Risk line + non-affiliation line held from ~89.9 s to 93 s | PASS |
| 9:16 | Re-laid out (vertical pipeline, 2x3 tiles, 2x2 outcome cards, stacked pricing), not cropped | PASS |
| Audio | about -18 LUFS, true peak <= -1 dBTP, chimes warm and low | PASS (-18.1 LUFS, -1.6 dBTP measured on the final MP4) |

Fixes made during review (all re-rendered or re-snapshotted):
1. The faces share their HUD layer across scenes, so earlier headlines stayed on screen under later ones. Each HUD
   block is now shown only inside its own scene's time window.
2. Scene blocks set to `visibility: visible` leaked through a hidden face during the card flip. Inactive faces now
   use `display: none`.
3. The card-flip edge-on light bar read as a grey slab. It is now a narrower gold bar at half the strength.
4. At 74.0 s the disclaimer faded in over the blurred outcome cards. The rack focus is now sequenced: cards and
   headline out from 73.4 to 73.95 s, disclaimer in from 73.98 to 74.3 s (re-rendered, re-checked at 2 s).

Stills (`stills/9x16-01..06.png`) at 4.5 / 14.75 (cube transition) / 30.5 / 58.9 (voxel shatter + particles) / 71 / 91 s.

Final pass: FINAL_PASS

## Licences
Rendered with HyperFrames (HeyGen, Apache-2.0) and GSAP (standard no-charge GSAP licence). Everything on screen and the
soundtrack are generated by code in `src/`; no footage, samples, music, stock or AI images, no third-party logos.
Craft guidance from the agency-agents persona files (MIT: design-visual-storyteller, design-whimsy-injector,
design-ui-designer, marketing-short-video-editing-coach, design-brand-guardian for the review) was read only; nothing
from that repo is included.
