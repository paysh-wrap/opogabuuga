# Paytience 3D marketing video v2: storyboard

Two cuts from one code base: **16:9** (1920x1080) and **9:16** (1080x1920), 30 fps, **93 s**. Pure code: a CSS 3D
world (glass panels, built in HTML/CSS/SVG) inside a `perspective` stage, driven by one GSAP camera rig, over a
canvas sky (seeded gold and blue points, a gold grid floor and far glow planes) projected with the same camera.
No footage, no AI images, no logos.

Craft notes taken from the persona files:
- Visual storyteller: one arc, problem (rules are easy to break) -> mechanism (pipeline, gates, protection) ->
  control (paper first, license) -> outcome, with the required disclaimer -> offer -> sign-off. The viewer is the
  hero; Paytience is the guide. Progressive disclosure: one idea per shot.
- Content creator: the copy is only the copy the brief allows. No extra performance, win-rate, pass-rate or income
  claims, no testimonials, no third-party logos. Plain-text names only.
- Video optimisation: the hook is on screen from frame 0 (gold field + kicker "AUTOMATED PROP-FIRM TRADING"), the
  problem lands by 8 s, a pattern interrupt (new camera language) every scene, no dead air; frame 0 and the 9:16
  stills work as thumbnails (high contrast gold on navy, under 3 words in the hero line).
- Short-video editing coach: every move eased (push-ins power2/expo, exits power3.in), transitions caused by
  something on screen (dive through the core, whip, the pulse becoming the gate tunnel, crane, blur swap, rack
  focus); readable type (16:9 body >= 28 px, 9:16 body >= 32 px), 10-15 % safe margins; sound follows the moves.

Camera rig: `world.transform = translateZ(-dist) rotateZ(roll) rotateX(pitch) rotateY(yaw) translate3d(-x,-y,-z)`
under `perspective: 1200px`. Roll never exceeds 4 deg. Every scene uses a different move.

| # | Time | Scene | Camera move | Hook |
|---|------|-------|-------------|------|
| 1 | 0.0-7.0 | Cold open | Push-in / fly-through gold points to a glowing core; dive through the core | Gold field + kicker on frame 0 |
| 2 | 7.0-15.0 | The problem | Orbit: camera sits inside a ring of six rule cards and turns (184 deg in 16:9, 230 deg in 9:16) | "easy to break by hand" |
| 3 | 15.0-29.0 | How it works | Tracking shot following a gold pulse along a 3D pipeline, then pull-back reveal | The pulse: the eye follows it |
| 4 | 29.0-40.0 | Eight gates | Fly-through eight translucent layers, each lights as passed | Counter 1/8 -> 8/8 |
| 5 | 40.0-51.0 | Protection | Crane-down over a 3D dashboard (pitch -58 -> -9 deg) | Tiles switch on one by one |
| 6 | 51.0-59.0 | You stay in control | Orbit around a code-built phone (yaw -32 -> +24 deg) | READY chip flips on |
| 7 | 59.0-65.0 | Your license | Rack-focus across three depth planes | Focus pulls with each phrase |
| 8a | 65.0-74.0 | Weekly outcome | Slow push-in with a small arc; four cards swing in, count-ups | Numbers counting |
| 8b | 74.0-81.5 | Disclaimer | Locked-off frame, sky drifts at constant speed far behind | Full-screen, 7.5 s hold |
| 9 | 81.5-87.0 | Pricing | Truck + swing: two cards rotate in from the sides | Two prices |
| 10 | 87.0-93.0 | End card | Pull-back / crane-up from the lockup; last line holds 3 s | Wordmark recall |

## Shot list

### 1. Cold open (0.0-7.0)
- 0.0-3.2 Fly-through: sky dolly accelerates through seeded gold/blue points (bokeh when close); a glowing core
  (gold centre, blue rim) grows from the vanishing point. Roll 3 deg -> 0.
- 0.3 kicker in (mono, blue, letter-spaced): **AUTOMATED PROP-FIRM TRADING**.
- 2.6-4.6 wordmark **Paytience** (gold) assembles letter by letter (blur 10 -> 0, 0.08 s apart); 4.4-5.0 gold rule
  draws left to right. Hold dead still 5.0-6.2 while the world keeps drifting.
- 6.2-7.0 transition: camera dives through the core (power3.in), core blooms, whoosh.
- 16:9: lockup centred. 9:16: same lockup, wordmark 150 px, kicker wraps to two lines if needed, centred at y 900.

### 2. The problem (7.0-15.0)
- Ring of six glass rule cards, radius = perspective distance, facing the camera at the ring centre:
  **Max drawdown · Daily loss limit · Consistency cap · News blackout · No hedging · One position at a time**
  (each with a code-drawn line icon and a tiny red status dot).
- Camera turns (power2.inOut, 7.25 s; 184 deg in 16:9, 230 deg in 9:16), pitch drifts +3 -> -3 deg; the centred card brightens (gold hairline).
- Headline (screen space): **Prop-firm rules are easy to break by hand.** in at 7.4 (per-word blur-in), held.
- 16:9: headline top third, cards centre-low, ~2 cards visible. 9:16: headline in two lines at y 300-480, one card
  at a time, cards larger (760 px wide).

### 3. How it works (15.0-29.0)
- Kicker **HOW IT WORKS**. Four glass nodes on a gold path:
  **TradingView alert -> Paytience engine (owner's server) -> your NinjaTrader 8 add-on -> your own account**.
- 15.0-16.0 whip in from scene 2 (yaw continues fast, lands). 16.0-25.5 tracking shot: a gold pulse travels the
  path node to node (power2.inOut per leg, 2.2 s a leg); the camera follows with a small lag at a 22 deg
  three-quarter angle; each node lights as the pulse arrives.
- 25.5-28.8 pull-back reveal of the whole pipeline; small print **You connect only accounts you own.**
- 16:9: path runs left to right. 9:16: path runs top to bottom; the camera pedestals down with the pulse.

### 4. Eight gates before every order (29.0-40.0)
- Headline **Eight gates before every order.** Eight translucent frames stacked in depth (700 px apart):
  **Window · News · Bias · Model · Structure · Confirmation · Trade plan R:R 1.75–3 · Risk + consistency + hedge lock**
- 29.0-29.8 the pulse from scene 3 becomes the tunnel (camera follows it forward). 29.8-38.6 fly-through, about
  1.1 s a gate: approach (ease in-out), the frame's plate turns gold with a tiny green dot, push through.
- Screen-space checklist ticks in step (16:9: left column list; 9:16: counter "GATE n / 8" + current gate name +
  eight progress pips under the headline).
- 38.6-40.0 exit the last gate into open space.

### 5. Protection while a trade is live (40.0-51.0)
- Headline **Protection while a trade is live.** A 3D dashboard plane with six tiles:
  **Stop order verified at the broker · Broker positions re-checked every 30 s · Kill switch ·
  Flatten at 16:44 ET · News flat · Daily loss limit**
- 40.0-46.5 crane-down from high above (pitch -58 -> -9 deg, pedestal down, small truck); tiles switch on in order
  (tiny green dot), the 30 s tile draws a ring, the clock tile shows 16:44 ET.
- 46.5-51.0 slow settle and hold for reading.
- 16:9: 3 x 2 grid. 9:16: 2 x 3 grid, bigger type.

### 6. You stay in control (51.0-59.0)
- A phone mockup built in code: header "Paytience · Today", mode badge PAPER, status chip that flips
  BLOCKED -> READY (tiny red -> green dot), bars "Cushion" and "Daily loss limit · DLL $600" with values "—"
  (no dollar P&L), Kill switch and Flatten buttons.
- Orbit: yaw -32 -> +24 deg around the phone (power2.inOut), slight pedestal.
- Lines: **Paper mode first.** (51.6) then **Live needs a readiness checklist and a typed confirmation.** (54.4).
- 16:9: phone right of centre, lines left. 9:16: lines top, phone centre-low.

### 7. Your license (59.0-65.0)
- Three depth planes: license card (front, number masked), one device (middle), ten account chips (back).
- Rack focus with each phrase: **Sign in with your license number.** (front sharp) -> **One device.** (middle) ->
  **Up to 10 accounts.** (back); the other planes blur 10-14 px. Slow dolly-in throughout.

### 8a. Weekly outcome with 10 accounts (65.0-74.0)
- Heading **Average week with 10 accounts (simulated)**. Four cards swing in (rotateY 70 -> 0, 0.12 s stagger),
  count-ups 66.2-68.6 with soft ticks:
  - **25K $485/week** · if all 10 accounts get paid · **Counting accounts never paid: $302** · Ever paid 62% · busted in year 1 51%
  - **50K $967/week** · **Counting accounts never paid: $681** · Ever paid 70% · busted in year 1 44%
  - **100K $1,212/week** · **Counting accounts never paid: $907** · Ever paid 75% · busted in year 1 31%
  - **150K $1,614/week** · **Counting accounts never paid: $1,117** · Ever paid 69% · busted in year 1 3%
  The never-paid line is set at >= 60 % of the headline number size.
- Footnote (screen space): Simulated: one license, 10 accounts = 5 funded + 5 live (the household maximum), each
  plan's own fast-pass sizes, payout requested at the close of each eligible session, first year, 1,003 start dates,
  net of the 10% split, eval fees not subtracted, live-account rules unverified.
- 16:9: four cards in a row. 9:16: 2 x 2 grid.

### 8b. Disclaimer (74.0-81.5)
- Full screen, flat, 46 px (16:9) / 52 px (9:16), light blue on a dimmed sky, sentence case, verbatim:
  "Figures are modelled on historical market data under prop-firm account rules (drawdown, daily loss limit, consistency, payouts). Hypothetical results have limitations, including the benefit of hindsight, and are not a promise of future results. Trading futures involves substantial risk of loss."
  Held 7.5 s; only the far sky drifts.

### 9. Pricing (81.5-87.0)
- Kicker **PRICING**. Two glass cards swing in from left and right with a truck move:
  **$150 / month** and **$10,000 one time (lifetime license)**.

### 10. End card (87.0-93.0)
- **Paytience** lockup (recall of the opening), then **Trading futures involves substantial risk of loss. Software,
  not advice.** and **Not affiliated with Lucid Trading, NinjaTrader or TradingView.** Camera pulls back and cranes
  up slightly; the last frame holds >= 3 s.

## Sound (code only)
Low ambient pad (A minor colour, slow filter swell), soft filtered-noise whooshes (200 ms+ fade-in, low-passed at 2.5 kHz, 5 dB lower, longer tails) on the big camera moves
(0.0, 6.4, 15.0, 29.0, 40.0, 51.0, 59.0, 65.0, 81.5, 87.0 s), a subtle tick per count-up step, a quiet bell on the
lockups. Mastered to about -18 LUFS, true peak <= -1 dBTP, AAC 192k.
