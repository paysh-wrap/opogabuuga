#!/usr/bin/env python3
"""Paytience 3D marketing video v3: writes the HyperFrames compositions for both cuts.

    python3 gen.py h   -> h/index.html          (1920x1080)
    python3 gen.py v   -> v/index.html          (1080x1920)

One CSS 3D world (glass panels in HTML/CSS/SVG) inside a perspective stage, driven by one GSAP camera rig (object CAM),
over a canvas sky (seeded points, gold grid floor, far glows) projected with the same camera. Deterministic: seeded PRNG,
no clock, no network, local GSAP only. Copy is only the copy allowed by the brief.
"""
import json, os, re, sys, html

V = len(sys.argv) > 1 and sys.argv[1] == "v"
W, H = (1080, 1920) if V else (1920, 1080)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "v" if V else "h", "index.html")
DUR = 93
P = 1200  # perspective distance (px)

def esc(s):
    return html.escape(s, quote=False)

def words(s, cls="wd"):
    """Split a line into word spans for per-word reveals (keeps punctuation with its word)."""
    return " ".join(f'<span class="{cls}">{esc(w)}</span>' for w in s.split(" "))

def letters(s):
    return "".join(f'<span class="lt">{esc(c)}</span>' for c in s)

def place(x=0, y=0, z=0, ry=0, rx=0, extra=""):
    t = f"translate3d({x}px,{y}px,{z}px)"
    if ry: t += f" rotateY({ry}deg)"
    if rx: t += f" rotateX({rx}deg)"
    if extra: t += " " + extra
    return f'style="transform:{t}"'

def box(w, h):
    return f"width:{w}px;height:{h}px;left:{-w/2}px;top:{-h/2}px"

# ---------------------------------------------------------------- icons (stroke SVG, 2px, code-drawn)
def ico(name, s=64, col="#93C5FD"):
    p = {
        "dd":   '<path d="M6 14h52"/><path d="M10 22l12 14 10-8 22 24"/><path d="M48 52h8v-8"/>',
        "dll":  '<rect x="8" y="10" width="48" height="44" rx="6"/><path d="M8 22h48"/><path d="M20 36h24"/><path d="M20 44h14"/>',
        "cons": '<path d="M10 54V30"/><path d="M24 54V18"/><path d="M38 54V36"/><path d="M52 54V26"/><path d="M6 14h52" stroke-dasharray="4 4"/>',
        "news": '<rect x="10" y="12" width="44" height="42" rx="6"/><path d="M10 24h44"/><path d="M22 6v12M42 6v12"/><path d="M24 34l16 12M40 34L24 46"/>',
        "hedge":'<path d="M8 22h40l-8-8"/><path d="M56 42H16l8 8"/><path d="M14 56L50 8"/>',
        "one":  '<rect x="18" y="18" width="28" height="28" rx="6"/><path d="M32 6v6M32 52v6M6 32h6M52 32h6"/>',
        "bell": '<path d="M16 44V28a16 16 0 0132 0v16l6 6H10z"/><path d="M26 56h12"/>',
        "chip": '<rect x="14" y="14" width="36" height="36" rx="6"/><path d="M24 4v10M40 4v10M24 50v10M40 50v10M4 24h10M4 40h10M50 24h10M50 40h10"/><path d="M26 32h12"/>',
        "plug": '<path d="M22 6v14M42 6v14"/><path d="M14 20h36v10a18 18 0 01-36 0z"/><path d="M32 48v10"/>',
        "acct": '<circle cx="32" cy="22" r="10"/><path d="M12 56a20 20 0 0140 0"/>',
        "shield":'<path d="M32 6l22 8v16c0 14-10 24-22 28C20 54 10 44 10 30V14z"/><path d="M22 32l7 7 13-14"/>',
        "sync": '<path d="M52 24A22 22 0 0014 20"/><path d="M12 40a22 22 0 0038 4"/><path d="M14 8v12h12"/><path d="M50 56V44H38"/>',
        "power":'<path d="M32 6v24"/><path d="M18 14a22 22 0 1028 0"/>',
        "clock":'<circle cx="32" cy="32" r="24"/><path d="M32 18v14l10 6"/>',
        "flat": '<path d="M8 32h48"/><path d="M8 20h48M8 44h48" stroke-dasharray="3 6"/>',
        "gauge":'<path d="M10 44a22 22 0 0144 0"/><path d="M32 44l12-14"/><path d="M8 52h48"/>',
        "key":  '<circle cx="20" cy="32" r="12"/><path d="M32 32h26M48 32v10M56 32v8"/>',
        "phone":'<rect x="18" y="4" width="28" height="56" rx="6"/><path d="M28 52h8"/>',
        "check":'<path d="M14 34l12 12 24-26"/>',
    }[name]
    p = re.sub(r'<(path|rect|circle)(?![^>]*dasharray)', r'<\1 pathLength="1"', p)
    return (f'<svg class="ico" width="{s}" height="{s}" viewBox="0 0 64 64" fill="none" stroke="{col}" '
            f'stroke-width="3" stroke-linecap="round" stroke-linejoin="round">{p}</svg>')

# ---------------------------------------------------------------- layout per cut
if not V:
    L = dict(
        hudHead=64, hudBody=40, hudSmall=28, kick=24,
        s2=dict(R=P, step=32, y=60, cw=580, ch=330, yaw0=-40, yaw1=144, lab=50),
        s3=dict(gap=900, nw=600, nh=330, rail=230, dist=300, yaw=-22, lab=50),
        s4=dict(sp=1400, fw=1000, fh=700, fx=330, fy=40, stop=1150, plate=40),
        s5=dict(cols=3, tw=520, th=270, gx=40, gy=40, y=70, d0=1300, d1=230, t=34),
        s6=dict(pw=470, ph=820, ox=420, oy=10, dist=110),
        s7=dict(),
        s8=dict(cw=404, chh=470, gap=24, y=30, num=60, unit=30, sec=37, rate=25, lab=34, cap=24),
        s9=dict(cw=660, chh=400, x=380, y=40, num=112, unit=44),
    )
else:
    L = dict(
        hudHead=72, hudBody=46, hudSmall=32, kick=28,
        s2=dict(R=P, step=40, y=70, cw=720, ch=400, yaw0=-30, yaw1=200, lab=60),
        s3=dict(gap=820, nw=760, nh=300, rail=-430, dist=300, yaw=0, lab=54),
        s4=dict(sp=1400, fw=900, fh=1080, fx=0, fy=140, stop=1150, plate=44),
        s5=dict(cols=2, tw=452, th=320, gx=32, gy=32, y=170, d0=1500, d1=110, t=36),
        s6=dict(pw=500, ph=840, ox=0, oy=240, dist=150),
        s7=dict(),
        s8=dict(cw=476, chh=480, gap=28, y=-10, num=66, unit=34, sec=41, rate=28, lab=38, cap=27),
        s9=dict(cw=840, chh=380, x=0, y=300, num=124, unit=48),
    )

# ---------------------------------------------------------------- copy (only what the brief allows)
RULES = [("Max drawdown", "dd"), ("Daily loss limit", "dll"), ("Consistency cap", "cons"),
         ("News blackout", "news"), ("No hedging", "hedge"), ("One position at a time", "one")]
NODES = [("TradingView alert", "", "bell"), ("Paytience engine", "(owner's server)", "chip"),
         ("Your NinjaTrader 8 add‑on", "", "plug"), ("Your own account", "", "acct")]
GATES = ["Window", "News", "Bias", "Model", "Structure", "Confirmation", "Trade plan R:R 1.75–3",
         "Risk + consistency + hedge lock"]
TILES = [("Stop order verified at the broker", "shield"), ("Broker positions re-checked every 30 s", "sync"),
         ("Kill switch", "power"), ("Flatten at 16:44 ET", "clock"), ("News flat", "news"),
         ("Daily loss limit", "gauge")]
PLANS = [("25K", 485, 302, "62%", "51%"), ("50K", 967, 681, "70%", "44%"),
         ("100K", 1212, 907, "75%", "31%"), ("150K", 1614, 1117, "69%", "3%")]
FOOT = ("Simulated: one license, 10 accounts = 5 funded + 5 live (the household maximum), each plan's own fast-pass "
        "sizes, payout requested at the close of each eligible session, first year, 1,003 start dates, net of the 10% "
        "split, eval fees not subtracted, live-account rules unverified.")
DISC = ("Figures are modelled on historical market data under prop-firm account rules (drawdown, daily loss limit, "
        "consistency, payouts). Hypothetical results have limitations, including the benefit of hindsight, and are not a "
        "promise of future results. Trading futures involves substantial risk of loss.")

def odo(id_, v):
    """3D drum digits (one 10-face drum per digit), rolled by timeline.js; rests exactly on the value."""
    s, out = f"{v:,}", []
    k = len(f"{v}") - 1
    for ch in s:
        if ch == ",":
            out.append('<span class="cm">,</span>')
        else:
            faces = "".join(f'<span class="df" style="transform:rotateX({-36*d}deg) translateZ(1.69em)">{d}</span>' for d in range(10))
            out.append(f'<span class="dg" data-k="{k}"><span class="drum">{faces}</span></span>'); k -= 1
    return f'<span class="odo" id="{id_}">{"".join(out)}</span>'

# ---------------------------------------------------------------- 3D sets
sets = []

# S1: glowing core with two gimbal rings
sets.append(f'''
<div id="s1" class="set w">
  <div class="w" {place(0, -40 if not V else -60, -500)}>
    <div id="s1core" class="core" style="{box(760,760)}"></div>
    <div class="w" style="transform:rotateX(72deg)"><div id="s1ringA" class="ring" style="{box(980,980)}"></div></div>
    <div class="w" style="transform:rotateY(64deg)"><div id="s1ringB" class="ring rb" style="{box(860,860)}"></div></div>
  </div>
</div>''')

# S2: ring of six rule cards around the eye
s2 = L["s2"]
cards = []
for i, (lab, ic) in enumerate(RULES):
    th = -s2["step"] * i
    cards.append(f'''
  <div class="w" style="transform:rotateY({th}deg) translateZ({-s2['R']}px) translateY({s2['y']}px)">
    <div id="s2c{i}" class="pnl glass rule" style="{box(s2['cw'], s2['ch'])}">
      <div class="lit"></div>
      <div class="rule-top"><span class="mono idx">0{i+1}</span><i class="dot red"></i></div>
      {ico(ic, 76 if V else 64)}
      <div class="rule-lab" style="font-size:{s2['lab']}px">{esc(lab)}</div>
    </div>
  </div>''')
sets.append(f'<div id="s2" class="set w">{"".join(cards)}</div>')

# S3: pipeline
s3 = L["s3"]
nodes = []
for i, (t1, t2, ic) in enumerate(NODES):
    if not V:
        x, y = (i - 1.5) * s3["gap"], 0
    else:
        x, y = 70, (i - 1.5) * s3["gap"]
    sub = f'<div class="node-sub">{esc(t2)}</div>' if t2 else ""
    nodes.append(f'''
  <div class="w" {place(x, y, 0)}>
    <div id="s3n{i}" class="pnl glass node" style="{box(s3['nw'], s3['nh'])}">
      <div class="lit"></div>
      <div class="node-row">{ico(ic, 84 if V else 80, "#F2D27A")}<span class="mono idx">STEP 0{i+1}</span></div>
      <div class="node-lab" style="font-size:{s3['lab']}px">{esc(t1)}</div>{sub}
    </div>
  </div>''')
if not V:
    span = s3["gap"] * 3
    rail = f'''
  <div class="w" {place(0, s3['rail'], -10)}><div id="s3rail" class="rail" style="{box(span, 6)}"></div></div>
  {"".join(f'<div class="w" {place((i-1.5)*s3["gap"], (s3["nh"]/2 + s3["rail"])/2, -12)}><div class="stem" style="{box(4, s3["rail"]-s3["nh"]/2)}"></div></div>' for i in range(4))}
  <div class="w" {place(-span/2, s3['rail'], 20)}><div id="s3pulse" class="pulse" style="{box(90,90)}"></div></div>'''
else:
    span = s3["gap"] * 3
    rail = f'''
  <div class="w" {place(s3['rail'], 0, -10)}><div id="s3rail" class="rail v" style="{box(6, span)}"></div></div>
  {"".join(f'<div class="w" {place((s3["rail"] + 70 - s3["nw"]/2)/2, (i-1.5)*s3["gap"], -12)}><div class="stem h" style="{box(abs(70 - s3["nw"]/2 - s3["rail"]), 4)}"></div></div>' for i in range(4))}
  <div class="w" {place(s3['rail'], -span/2, 20)}><div id="s3pulse" class="pulse" style="{box(90,90)}"></div></div>'''
sets.append(f'<div id="s3" class="set w">{rail}{"".join(nodes)}</div>')

# S4: eight gate frames in depth
s4 = L["s4"]
gates = []
for k, g in enumerate(GATES):
    gates.append(f'''
  <div class="w" {place(0, s4['fy'], -k * s4['sp'])}>
    <div id="s4g{k}" class="pnl gate" style="{box(s4['fw'], s4['fh'])}">
      <div class="gate-lit"></div>
      <div class="plate glass" style="font-size:{s4['plate']}px"><span class="mono pidx">GATE {k+1}</span><span class="plab">{esc(g)}</span>
        <span class="pchk">{ico("check", 44, "#F2D27A")}</span><i class="dot green"></i></div>
    </div>
  </div>''')
sets.append(f'<div id="s4" class="set w">{"".join(gates)}</div>')

# S5: dashboard tiles
s5 = L["s5"]
tiles = []
rows = (len(TILES) + s5["cols"] - 1) // s5["cols"]
gw = s5["cols"] * s5["tw"] + (s5["cols"] - 1) * s5["gx"]
gh = rows * s5["th"] + (rows - 1) * s5["gy"]
for i, (lab, ic) in enumerate(TILES):
    c, r = i % s5["cols"], i // s5["cols"]
    x = -gw / 2 + s5["tw"] / 2 + c * (s5["tw"] + s5["gx"])
    y = -gh / 2 + s5["th"] / 2 + r * (s5["th"] + s5["gy"]) + s5["y"]
    extra = ""
    if ic == "sync":
        extra = ('<svg class="tile-viz" width="74" height="74" viewBox="0 0 74 74"><circle cx="37" cy="37" r="30" '
                 'stroke="rgba(147,197,253,.2)" stroke-width="5" fill="none"/><circle id="s5ring" cx="37" cy="37" r="30" '
                 'stroke="#D4AF37" stroke-width="5" fill="none" stroke-linecap="round" stroke-dasharray="188.5" '
                 'stroke-dashoffset="188.5" transform="rotate(-90 37 37)"/></svg>')
    elif ic == "clock":
        extra = '<div class="tile-viz mono clockface">16:44 ET</div>'
    elif ic == "power":
        extra = '<div class="tile-viz toggle"><i id="s5knob"></i></div>'
    tiles.append(f'''
  <div class="w" {place(x, y, 0)}>
    <div id="s5t{i}" class="pnl glass tile" style="{box(s5['tw'], s5['th'])}">
      <div class="lit"></div>
      <div class="tile-row">{ico(ic, 60, "#F2D27A")}<i class="dot green tdot"></i></div>
      <div class="tile-lab" style="font-size:{s5['t']}px">{esc(lab)}</div>{extra}
    </div>
  </div>''')
sets.append(f'''<div id="s5" class="set w">
  <div class="w" {place(0, s5['y'], -40)}><div id="s5base" class="pnl dashbase" style="{box(gw + 120, gh + 120)}"></div></div>
  {"".join(tiles)}</div>''')

# S6: phone mockup (Today screen hero)
s6 = L["s6"]
pw, ph = s6["pw"], s6["ph"]
k6 = pw / 430
f = lambda v: round(v * k6, 1)
phone = f'''
<div id="s6" class="set w">
  <div class="w" {place(0, 0, 0)}>
    <div id="s6phone" class="pnl phone" style="{box(pw, ph)};border-radius:{f(64)}px;padding:{f(18)}px">
      <div class="screen" style="border-radius:{f(50)}px;padding:{f(72)}px {f(28)}px {f(28)}px">
        <div class="notch" style="width:{f(120)}px;height:{f(30)}px;top:{f(18)}px;border-radius:{f(16)}px"></div>
        <div class="ph-head" style="font-size:{f(19)}px">PAYTIENCE · TODAY</div>
        <div class="ph-row" style="margin-top:{f(26)}px;gap:{f(12)}px">
          <span class="badge" style="font-size:{f(21)}px;padding:{f(8)}px {f(16)}px">PAPER</span>
          <span class="chipwrap" style="font-size:{f(21)}px">
            <span id="s6blk" class="badge st" style="padding:{f(8)}px {f(16)}px"><i class="dot red" style="width:{f(10)}px;height:{f(10)}px"></i>BLOCKED</span>
            <span id="s6rdy" class="badge st rdy" style="padding:{f(8)}px {f(16)}px"><i class="dot green" style="width:{f(10)}px;height:{f(10)}px"></i>READY</span>
          </span>
        </div>
        <div class="ph-card" style="margin-top:{f(30)}px;padding:{f(24)}px;border-radius:{f(22)}px">
          <div class="ph-lab" style="font-size:{f(24)}px"><span>Cushion</span><b>—</b></div>
          <div class="bar" style="height:{f(14)}px;margin-top:{f(14)}px"><i id="s6bar1"></i></div>
          <div class="ph-lab" style="font-size:{f(24)}px;margin-top:{f(30)}px"><span>Daily loss limit</span><b>—</b></div>
          <div class="bar" style="height:{f(14)}px;margin-top:{f(14)}px"><i id="s6bar2"></i></div>
          <div class="ph-lab dim" style="font-size:{f(21)}px;margin-top:{f(14)}px"><span>Limit</span><b>DLL $600</b></div>
        </div>
        <div class="ph-btns" style="margin-top:{f(30)}px;gap:{f(14)}px">
          <span class="btn gold" style="font-size:{f(22)}px;padding:{f(20)}px 0;border-radius:{f(18)}px">Kill switch</span>
          <span class="btn" style="font-size:{f(22)}px;padding:{f(20)}px 0;border-radius:{f(18)}px">Flatten</span>
        </div>
      </div>
    </div>
  </div>
</div>'''
sets.append(phone)

# S7: license, one device, ten accounts (three depth planes)
if not V:
    p7 = dict(card=(-450, 80, 300), dev=(330, 230, 0), acc=(330, -180, -500), accCols=5)
else:
    p7 = dict(card=(0, 480, 200), dev=(0, 150, 0), acc=(0, -300, -900), accCols=5)
acc = "".join(f'<div class="acc glass"><span class="mono">{i+1:02d}</span><i class="dot green"></i></div>' for i in range(10))
sets.append(f'''
<div id="s7" class="set w">
  <div class="w" {place(*p7['acc'])}><div id="s7acc" class="pnl accgrid" style="{box(5*220+4*24, 2*170+24)}">{acc}</div></div>
  <div class="w" {place(*p7['dev'])}><div id="s7dev" class="pnl device" style="{box(440, 300)}">
     <div class="dev-screen">{ico("key", 70, "#F2D27A")}<div class="dev-lab">One device</div></div><div class="dev-base"></div></div></div>
  <div class="w" {place(*p7['card'])}><div id="s7card" class="pnl glass lic" style="{box(560, 330)}">
     <div class="lic-top"><span class="mono">LICENSE</span>{ico("key", 48, "#F2D27A")}</div>
     <div class="lic-num mono">PT-••••-••••-••••</div>
     <div class="lic-line"></div><div class="lic-foot mono">PAYTIENCE</div></div></div>
</div>''')

# S8: four outcome cards
s8 = L["s8"]
c8 = []
for i, (lab, wk, np, ever, bust) in enumerate(PLANS):
    if not V:
        x, y = (i - 1.5) * (s8["cw"] + s8["gap"]), s8["y"]
    else:
        x, y = (i % 2 - 0.5) * (s8["cw"] + s8["gap"]), (i // 2 - 0.5) * (s8["chh"] + s8["gap"]) + s8["y"]
    c8.append(f'''
  <div class="w" {place(x, y, 0)}>
    <div id="s8c{i}" class="pnl glass out" style="{box(s8['cw'], s8['chh'])}">
      <div class="lit"></div>
      <div class="out-lab mono" style="font-size:{s8['lab']}px">{lab}</div>
      <div class="out-num" style="font-size:{s8['num']}px">${odo(f"s8n{i}", wk)}<small style="font-size:{s8['unit']}px">/week</small></div>
      <div class="out-cap" style="font-size:{s8['cap']}px">if all 10 accounts get paid</div>
      <div class="out-rule"></div>
      <div class="out-sec" style="font-size:{s8['sec']}px">Counting accounts never paid: <b class="nw">${odo(f"s8m{i}", np)}</b></div>
      <div class="out-rate" style="font-size:{s8['rate']}px"><span class="nw">Ever paid {ever} ·</span> <span class="nw">busted in year 1 {bust}</span></div>
    </div>
  </div>''')
sets.append(f'<div id="s8" class="set w">{"".join(c8)}</div>')

# S9: pricing cards
s9 = L["s9"]
if not V:
    pos9 = [(-s9["x"], s9["y"]), (s9["x"], s9["y"])]
else:
    pos9 = [(0, -250), (0, 220)]
sets.append(f'''
<div id="s9" class="set w">
  <div class="w" {place(pos9[0][0], pos9[0][1], 0)}><div id="s9a" class="pnl glass price" style="{box(s9['cw'], s9['chh'])}">
    <div class="lit on"></div><div class="pr-num" style="font-size:{s9['num']}px">$150</div><div class="pr-unit" style="font-size:{s9['unit']}px">/ month</div></div></div>
  <div class="w" {place(pos9[1][0], pos9[1][1], 0)}><div id="s9b" class="pnl glass price" style="{box(s9['cw'], s9['chh'])}">
    <div class="lit on"></div><div class="pr-num" style="font-size:{s9['num']}px">$10,000</div><div class="pr-unit" style="font-size:{s9['unit']}px">one time</div>
    <div class="pr-sub" style="font-size:{round(s9['unit']*0.78)}px">(lifetime license)</div></div></div>
</div>''')

# S10: core glow behind the end lockup
sets.append(f'''
<div id="s10" class="set w">
  <div class="w" {place(0, -40 if not V else -80, -900)}><div id="s10core" class="core" style="{box(900,900)}"></div>
    <div class="w" style="transform:rotateX(74deg)"><div id="s10ring" class="ring" style="{box(1200,1200)}"></div></div></div>
</div>''')

# ---------------------------------------------------------------- HUD (screen space, crisp type)
hh, hb, hs, kk = L["hudHead"], L["hudBody"], L["hudSmall"], L["kick"]
lock_word = 200 if not V else 176
def lockup(idx, y):
    return f'''
<div id="lk{idx}" class="lockup" style="top:{y}px">
  <div class="lk-back"></div>
  <div class="lk-kick mono" style="font-size:{kk + 2}px">{"AUTOMATED<br>PROP-FIRM TRADING" if (V and idx == 1) else "AUTOMATED PROP-FIRM TRADING"}</div>
  <div class="lk-word" style="font-size:{lock_word}px">{letters("Paytience")}</div>
  <div class="lk-rule"></div>
</div>'''

if not V:
    hud = f'''
{lockup(1, 360)}
<div id="h2" class="hblock center" style="top:120px"><div class="hl" style="font-size:{hh}px">{words("Prop-firm rules are easy to break by hand.")}</div></div>
<div id="h3" class="hblock center" style="top:120px"><div class="kick mono" style="font-size:{kk + 4}px">HOW IT WORKS</div></div>
<div id="h3s" class="hblock center" style="top:900px"><div class="small" style="font-size:{hs + 2}px">{words("You connect only accounts you own.")}</div></div>
<div id="h4" class="hblock" style="top:110px;left:110px;width:620px;text-align:left"><div class="hl" style="font-size:{hh - 4}px;line-height:1.1">{words("Eight gates before every order.")}</div></div>
<div id="h4list" class="glist" style="left:110px;top:330px;font-size:30px">{"".join(f'<div class="gi" id="h4i{k}"><span class="gck">{ico("check", 30, "#F2D27A")}</span><span class="gnum mono">{k+1}</span><span class="gname">{esc(g)}</span></div>' for k, g in enumerate(GATES))}</div>
<div id="h5" class="hblock center" style="top:96px"><div class="hl" style="font-size:{hh - 4}px">{words("Protection while a trade is live.")}</div></div>
<div id="h6" class="hblock" style="top:330px;left:150px;width:760px;text-align:left">
  <div class="kick mono" style="font-size:{kk}px">YOU STAY IN CONTROL</div>
  <div class="hl" id="h6a" style="font-size:{hh + 8}px">{words("Paper mode first.")}</div>
  <div class="body" id="h6b" style="font-size:{hb + 2}px;margin-top:28px">{words("Live needs a readiness checklist and a typed confirmation.")}</div></div>
<div id="h7" class="hblock center" style="top:108px"><div class="kick mono" style="font-size:{kk}px">YOUR LICENSE</div>
  <div class="hl" style="font-size:{hh - 6}px"><span class="ph blk" id="h7a">{words("Sign in with your license number.")}</span><span class="ph" id="h7b">{words("One device.")}</span> <span class="ph" id="h7c">{words("Up to 10 accounts.")}</span></div></div>
<div id="h8" class="hblock center" style="top:92px"><div class="hl" style="font-size:{hh - 8}px">{words("Average week with 10 accounts (simulated)")}</div></div>
<div id="h8f" class="hblock center foot" style="top:902px;width:1640px;left:140px"><div class="small" style="font-size:24px">{esc(FOOT)}</div></div>
<div id="h8d" class="disc" style="left:150px;width:1620px;top:0;height:1080px;font-size:46px"><p>{esc(DISC)}</p></div>
<div id="h9" class="hblock center" style="top:150px"><div class="kick mono" style="font-size:{kk + 2}px">PRICING</div></div>
{lockup(10, 300)}
<div id="h10" class="hblock center" style="top:700px">
  <div class="body" style="font-size:{hb - 4}px">{words("Trading futures involves substantial risk of loss. Software, not advice.")}</div>
  <div class="small gold" style="font-size:{hs}px;margin-top:22px">{words("Not affiliated with Lucid Trading, NinjaTrader or TradingView.")}</div></div>
'''
else:
    hud = f'''
{lockup(1, 690)}
<div id="h2" class="hblock center" style="top:300px;left:90px;width:900px"><div class="hl" style="font-size:{hh + 4}px">{words("Prop-firm rules are easy to break by hand.")}</div></div>
<div id="h3" class="hblock center" style="top:260px;left:90px;width:900px"><div class="kick mono" style="font-size:{kk + 4}px">HOW IT WORKS</div></div>
<div id="h3s" class="hblock center" style="top:1650px;left:90px;width:900px"><div class="small" style="font-size:{hs + 4}px">{words("You connect only accounts you own.")}</div></div>
<div id="h4" class="hblock center" style="top:270px;left:90px;width:900px"><div class="hl" style="font-size:{hh}px">{words("Eight gates before every order.")}</div></div>
<div id="h4pips" class="pips" style="top:480px">{"".join(f'<i id="h4p{k}"></i>' for k in range(8))}</div>
<div id="h5" class="hblock center" style="top:270px;left:90px;width:900px"><div class="hl" style="font-size:{hh}px">{words("Protection while a trade is live.")}</div></div>
<div id="h6" class="hblock center" style="top:250px;left:80px;width:920px">
  <div class="kick mono" style="font-size:{kk}px">YOU STAY IN CONTROL</div>
  <div class="hl" id="h6a" style="font-size:{hh + 4}px">{words("Paper mode first.")}</div>
  <div class="body" id="h6b" style="font-size:{hb}px;margin-top:20px">{words("Live needs a readiness checklist and a typed confirmation.")}</div></div>
<div id="h7" class="hblock center" style="top:250px;left:90px;width:900px"><div class="kick mono" style="font-size:{kk}px">YOUR LICENSE</div>
  <div class="hl" style="font-size:{hh - 8}px;line-height:1.18"><span class="ph blk" id="h7a">{words("Sign in with your license number.")}</span><span class="ph blk" id="h7b">{words("One device.")}</span><span class="ph blk" id="h7c">{words("Up to 10 accounts.")}</span></div></div>
<div id="h8" class="hblock center" style="top:250px;left:90px;width:900px"><div class="hl" style="font-size:{hh - 10}px">{words("Average week with 10 accounts (simulated)")}</div></div>
<div id="h8f" class="hblock center foot" style="top:1470px;left:90px;width:900px"><div class="small" style="font-size:27px">{esc(FOOT)}</div></div>
<div id="h8d" class="disc" style="left:80px;width:920px;top:0;height:1920px;font-size:52px"><p>{esc(DISC)}</p></div>
<div id="h9" class="hblock center" style="top:390px;left:90px;width:900px"><div class="kick mono" style="font-size:{kk + 4}px">PRICING</div></div>
{lockup(10, 600)}
<div id="h10" class="hblock center" style="top:1060px;left:90px;width:900px">
  <div class="body" style="font-size:{hb - 2}px">{words("Trading futures involves substantial risk of loss. Software, not advice.")}</div>
  <div class="small gold" style="font-size:{hs + 2}px;margin-top:26px">{words("Not affiliated with Lucid Trading, NinjaTrader or TradingView.")}</div></div>
'''

# faces: odd scenes on face A, even scenes on face B (two cameras, so transitions can show both scenes at once)
setsA = "".join(sets[i] for i in (0, 2, 4, 6, 8))
setsB = "".join(sets[i] for i in (1, 3, 5, 7, 9))
HUD_A = {"lk1", "h3", "h3s", "h5", "h7", "h9"}
hudA, hudB = [], []
for blk in re.split(r'\n(?=<div id=")', hud):
    m = re.match(r'\s*<div id="([^"]+)"', blk)
    if not m: continue
    (hudA if m.group(1) in HUD_A else hudB).append(blk)
hudA, hudB = "\n".join(hudA), "\n".join(hudB)

# ---------------------------------------------------------------- CSS
PLATEV = '.plate{top:44px;bottom:auto;flex-wrap:wrap;justify-content:center;max-width:840px;row-gap:6px} .plate .pidx{flex-basis:100%;text-align:center}' if V else ''
css = f'''
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{background:#030817}}
#root{{position:relative;width:{W}px;height:{H}px;overflow:hidden;font-family:Inter,Arial,sans-serif;color:#93C5FD}}
.mono{{font-family:"JetBrains Mono","IBM Plex Mono",monospace}}
#void{{position:absolute;inset:0;background:radial-gradient(ellipse 70% 55% at 50% 50%,#0a1636 0%,#040a1c 60%,#010409 100%)}}
#faces{{position:absolute;inset:0;perspective:{2200 if not V else 2400}px;perspective-origin:50% 50%}}
.face{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;overflow:hidden;visibility:hidden;backface-visibility:hidden;-webkit-backface-visibility:hidden;
  -webkit-mask-size:100% 100%;mask-size:100% 100%}}
#faceA{{visibility:visible}}
.fbg{{position:absolute;inset:0;background:radial-gradient(ellipse 80% 60% at 50% 42%,#0d1d42 0%,#081331 45%,#040a1c 78%,#02060f 100%)}}
.sky{{position:absolute;left:0;top:0;width:{W}px;height:{H}px}}
.stage{{position:absolute;inset:0;perspective:{P}px;perspective-origin:50% 50%}}
.world,.w{{position:absolute;left:0;top:0;width:0;height:0;transform-style:preserve-3d}}
.world{{left:50%;top:50%}}
.fedge{{position:absolute;inset:0;border-radius:inherit;border:2px solid rgba(242,210,122,.9);opacity:0;pointer-events:none;
  box-shadow:inset 0 0 60px rgba(212,175,55,.28),inset 0 0 0 1px rgba(255,244,214,.25)}}
.fshade{{position:absolute;inset:0;background:linear-gradient(90deg,rgba(1,4,12,.0),rgba(1,4,12,.85));opacity:0;pointer-events:none}}
#glass{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;border-radius:44px;visibility:hidden;overflow:hidden;
  border:2px solid rgba(242,210,122,.85);
  background:linear-gradient(135deg,rgba(191,219,254,.16),rgba(147,197,253,.05) 38%,rgba(212,175,55,.04) 62%,rgba(242,210,122,.14));
  box-shadow:inset 0 0 140px rgba(147,197,253,.16),inset 0 0 0 10px rgba(147,197,253,.05),0 0 90px rgba(212,175,55,.35)}}
#glass .gsw{{position:absolute;top:-20%;height:140%;width:30%;left:0;
  background:linear-gradient(90deg,rgba(242,210,122,0),rgba(255,244,214,.28) 45%,rgba(242,210,122,.10) 60%,rgba(242,210,122,0));transform:skewX(-18deg)}}
#glass .grim{{position:absolute;inset:26px;border-radius:30px;border:1px solid rgba(191,219,254,.25)}}
#iris{{position:absolute;border-radius:50%;visibility:hidden;border:4px solid #F2D27A;
  box-shadow:0 0 40px rgba(212,175,55,.75),0 0 120px rgba(212,175,55,.35),inset 0 0 40px rgba(212,175,55,.45)}}
#fx{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;pointer-events:none}}
.ico [pathLength]{{stroke-dasharray:1 1.05;stroke-dashoffset:var(--d,0)}}
.hl,.body,.small{{perspective:1100px}}
.wd{{transform-origin:50% 90%}}
.lk-word{{perspective:1400px}}
.lk-word .lt{{transform-origin:50% 60%}}
.odo{{display:inline-block;white-space:nowrap}}
.dg{{display:inline-block;position:relative;width:.6em;height:1.12em;overflow:hidden;vertical-align:-.2em;perspective:5em}}
.drum{{position:absolute;left:0;top:0;width:100%;height:100%;transform-style:preserve-3d}}
.df{{position:absolute;left:0;top:0;width:100%;height:1.12em;line-height:1.12em;text-align:center;backface-visibility:hidden;-webkit-backface-visibility:hidden}}
.cm{{display:inline-block;overflow:hidden;vertical-align:bottom}}
.set{{visibility:hidden}}
#s1{{visibility:visible}} #s1core{{opacity:.45}} #lk1 .lk-kick{{opacity:.6}}
.pnl{{position:absolute;opacity:0}}
.vign{{position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse 75% 70% at 50% 50%,rgba(2,6,15,0) 55%,rgba(2,6,15,.55) 100%)}}
.hud{{position:absolute;inset:0}}
/* glass (tokens from frontend/src/motion/hyperframes.css; backdrop blur replaced by denser fill for video) */
.glass{{border-radius:24px;border:1px solid rgba(147,197,253,.20);
  background:linear-gradient(180deg,rgba(255,255,255,.065),rgba(255,255,255,0) 38%),linear-gradient(160deg,rgba(23,36,74,.90),rgba(11,19,42,.86));
  box-shadow:inset 0 1px 0 rgba(255,255,255,.10),inset 0 -30px 60px rgba(2,6,18,.25)}}
.glass::before{{content:"";position:absolute;left:28px;right:28px;top:-1px;height:1px;background:linear-gradient(90deg,rgba(212,175,55,0),#D4AF37,rgba(212,175,55,0))}}
.lit{{position:absolute;inset:-1px;border-radius:inherit;border:2px solid rgba(212,175,55,.85);opacity:0;
  box-shadow:0 0 46px rgba(212,175,55,.30),inset 0 0 34px rgba(212,175,55,.10)}}
.lit.on{{opacity:1}}
.dot{{display:inline-block;width:12px;height:12px;border-radius:50%;flex:none}}
.dot.red{{background:#EF4444;box-shadow:0 0 8px rgba(239,68,68,.7)}}
.dot.green{{background:#22C55E;box-shadow:0 0 8px rgba(34,197,94,.7)}}
.idx{{font-size:22px;letter-spacing:.18em;color:#93C5FD}}
/* lockup */
.lockup{{position:absolute;left:0;width:{W}px;text-align:center}}
.lk-back{{position:absolute;left:50%;top:50%;width:{1500 if not V else 1100}px;height:{560 if not V else 640}px;transform:translate(-50%,-50%);
  background:radial-gradient(ellipse at center,rgba(3,8,23,.72) 0%,rgba(3,8,23,.35) 45%,rgba(3,8,23,0) 70%);opacity:0}}
.lk-kick{{position:relative;color:#93C5FD;letter-spacing:.34em;font-weight:700;line-height:1.5;opacity:0}}
.lk-word{{position:relative;color:#F2D27A;font-weight:700;letter-spacing:-.01em;line-height:1.08;margin-top:{14 if not V else 18}px;
  text-shadow:0 0 50px rgba(212,175,55,.35),0 0 2px rgba(242,210,122,.5)}}
.lk-word .lt{{display:inline-block;opacity:0}}
.lk-rule{{position:relative;margin:{22 if not V else 26}px auto 0;width:{420 if not V else 380}px;height:3px;border-radius:2px;
  background:linear-gradient(90deg,rgba(212,175,55,.1),#D4AF37 30%,#F2D27A 50%,#D4AF37 70%,rgba(212,175,55,.1));transform-origin:50% 50%;opacity:0}}
/* hud */
.hblock{{position:absolute;left:{160 if not V else 90}px;width:{W - 320 if not V else 900}px}}
.hblock.center{{text-align:center}}
.hl{{text-wrap:balance;color:#F2D27A;font-weight:700;line-height:1.14;letter-spacing:-.01em;text-shadow:0 2px 24px rgba(2,6,18,.8)}}
.body{{color:#BFDBFE;font-weight:400;line-height:1.35;text-shadow:0 2px 18px rgba(2,6,18,.9)}}
.small{{color:#93C5FD;line-height:1.4;text-shadow:0 2px 14px rgba(2,6,18,.9)}}
.small.gold{{color:#D4AF37}}
.kick{{color:#93C5FD;letter-spacing:.3em;font-weight:700;margin-bottom:16px;opacity:0}}
.wd{{display:inline-block;opacity:0}}
.ph.blk{{display:block}}
.foot .small{{color:#93C5FD;opacity:.95;line-height:1.38}}
.foot{{opacity:0}}
.disc{{position:absolute;display:flex;align-items:center;justify-content:center;opacity:0}}
.disc p{{color:#BFDBFE;font-weight:400;line-height:1.42;letter-spacing:.01em;text-align:left;text-shadow:0 2px 12px rgba(2,6,18,.9)}}
.glist{{position:absolute;width:640px}}
.gi{{display:flex;align-items:center;gap:16px;height:58px;color:#93C5FD;opacity:0}}
.gi .gnum{{width:30px;color:#93C5FD;font-size:24px}}
.gi .gck{{width:34px;height:34px;display:flex;align-items:center;justify-content:center;border-radius:50%;border:1px solid rgba(147,197,253,.25)}}
.gi .gck svg{{opacity:0}}
.gi.on .gname{{color:#F2D27A}}
.pips{{position:absolute;left:0;width:{W}px;display:flex;justify-content:center;gap:18px}}
.pips i{{display:block;width:70px;height:10px;border-radius:5px;background:rgba(147,197,253,.18);position:relative;overflow:hidden;opacity:0}}
.pips i::after{{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#D4AF37,#F2D27A);opacity:var(--on,0)}}
/* S1/S10 core */
.core{{position:absolute;border-radius:50%;background:radial-gradient(circle,rgba(255,240,200,.95) 0%,rgba(242,210,122,.85) 7%,rgba(212,175,55,.45) 18%,rgba(59,130,246,.26) 38%,rgba(29,58,138,.10) 55%,rgba(8,19,49,0) 70%)}}
.ring{{position:absolute;border-radius:50%;border:2px solid rgba(212,175,55,.55);box-shadow:0 0 24px rgba(212,175,55,.25);opacity:0}}
.ring.rb{{border-color:rgba(147,197,253,.45);box-shadow:0 0 24px rgba(59,130,246,.25)}}
/* S2 rule cards */
.rule{{display:flex;flex-direction:column;justify-content:flex-end;padding:30px 34px;gap:18px;backface-visibility:hidden}}
.rule-top{{position:absolute;left:34px;right:34px;top:28px;display:flex;justify-content:space-between;align-items:center}}
.rule-lab{{color:#F2D27A;font-weight:700;line-height:1.1}}
/* S3 nodes */
.node{{padding:30px 36px;display:flex;flex-direction:column;justify-content:center;gap:10px}}
.node-row{{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px}}
.node-lab{{color:#F2D27A;font-weight:700;line-height:1.08}}
.node-sub{{color:#93C5FD;font-size:{32 if not V else 34}px}}
.rail{{position:absolute;opacity:0;border-radius:3px;background:linear-gradient(90deg,rgba(212,175,55,.15),rgba(212,175,55,.75),rgba(212,175,55,.15));box-shadow:0 0 18px rgba(212,175,55,.35)}}
.rail.v{{background:linear-gradient(180deg,rgba(212,175,55,.15),rgba(212,175,55,.75),rgba(212,175,55,.15))}}
.stem{{position:absolute;opacity:0;background:rgba(212,175,55,.45)}}
.pulse{{position:absolute;border-radius:50%;opacity:0;background:radial-gradient(circle,#FFF4D6 0%,#F2D27A 18%,rgba(212,175,55,.55) 38%,rgba(212,175,55,0) 70%)}}
/* S4 gates */
.gate{{border-radius:34px;border:3px solid rgba(147,197,253,.38);background:linear-gradient(180deg,rgba(59,130,246,.07),rgba(59,130,246,0) 30%,rgba(59,130,246,0) 70%,rgba(59,130,246,.07));
  box-shadow:0 0 40px rgba(59,130,246,.18),inset 0 0 60px rgba(59,130,246,.10)}}
.gate-lit{{position:absolute;inset:-3px;border-radius:34px;border:3px solid #D4AF37;box-shadow:0 0 60px rgba(212,175,55,.45),inset 0 0 60px rgba(212,175,55,.15);opacity:0}}
.plate{{position:absolute;left:50%;bottom:44px;transform:translateX(-50%);white-space:nowrap;display:flex;align-items:center;gap:22px;padding:20px 30px;border-radius:20px}}
{PLATEV}
.pidx{{font-size:.62em;letter-spacing:.2em;color:#93C5FD}}
.plab{{color:#F2D27A;font-weight:700}}
.pchk{{display:flex;opacity:0}}
.plate .dot{{opacity:0}}
/* S5 tiles */
.dashbase{{border-radius:40px;border:1px solid rgba(212,175,55,.25);background:linear-gradient(160deg,rgba(13,25,58,.55),rgba(6,12,30,.35));box-shadow:0 0 80px rgba(59,130,246,.12)}}
.tile{{padding:26px 30px;display:flex;flex-direction:column;gap:14px}}
.tile-row{{display:flex;justify-content:space-between;align-items:flex-start}}
.tile-lab{{color:#F2D27A;font-weight:700;line-height:1.14;max-width:{360 if not V else 380}px}}
.tdot{{opacity:0}}
.tile-viz{{position:absolute;right:28px;bottom:26px}}
.clockface{{font-size:{30 if not V else 30}px;color:#93C5FD;letter-spacing:.06em;border:1px solid rgba(147,197,253,.3);border-radius:12px;padding:6px 12px}}
.toggle{{width:84px;height:44px;border-radius:22px;border:2px solid rgba(212,175,55,.6);background:rgba(212,175,55,.12)}}
.toggle i{{position:absolute;left:4px;top:4px;width:32px;height:32px;border-radius:50%;background:#D4AF37}}
/* S6 phone */
.phone{{background:linear-gradient(160deg,#1d2a4f,#0b1430);border:2px solid rgba(147,197,253,.30);box-shadow:0 40px 90px rgba(1,4,12,.7),inset 0 0 0 1px rgba(255,255,255,.06),0 0 60px rgba(59,130,246,.15)}}
.screen{{position:relative;width:100%;height:100%;overflow:hidden;background:radial-gradient(ellipse at 30% 0%,#13285a 0%,#0a1534 55%,#060d22 100%)}}
.notch{{position:absolute;left:50%;transform:translateX(-50%);background:#02060f}}
.ph-head{{color:#93C5FD;letter-spacing:.22em;font-weight:700}}
.ph-title{{color:#F2D27A;font-weight:700;margin-top:6px}}
.ph-row{{display:flex;align-items:center}}
.badge{{display:inline-flex;align-items:center;gap:8px;border-radius:999px;border:1px solid rgba(147,197,253,.35);color:#93C5FD;font-weight:700;letter-spacing:.08em}}
.chipwrap{{position:relative;display:inline-block}}
.badge.st{{border-color:rgba(212,175,55,.55);color:#F2D27A;background:rgba(212,175,55,.08)}}
.badge.rdy{{position:absolute;left:0;top:0;opacity:0}}
.ph-card{{border:1px solid rgba(147,197,253,.18);background:linear-gradient(160deg,rgba(23,36,74,.75),rgba(15,24,50,.6))}}
.ph-lab{{display:flex;justify-content:space-between;color:#93C5FD}}
.ph-lab b{{color:#F2D27A;font-weight:700}}
.ph-lab.dim{{opacity:.8}}
.bar{{border-radius:99px;background:rgba(34,48,90,.85);overflow:hidden}}
.bar i{{display:block;height:100%;width:100%;border-radius:99px;background:linear-gradient(90deg,#3B82F6,#D4AF37);transform-origin:left center;transform:scaleX(0)}}
.ph-btns{{display:flex}}
.btn{{flex:1;text-align:center;border:1px solid rgba(147,197,253,.4);color:#93C5FD;font-weight:700}}
.btn.gold{{border-color:rgba(212,175,55,.7);color:#F2D27A;background:rgba(212,175,55,.08)}}
/* S7 */
.lic{{padding:34px 40px}}
.lic-top{{display:flex;justify-content:space-between;align-items:center;color:#93C5FD;letter-spacing:.3em;font-size:22px}}
.lic-num{{color:#F2D27A;font-size:40px;letter-spacing:.06em;margin-top:56px;white-space:nowrap}}
.lic-line{{height:1px;margin-top:40px;background:linear-gradient(90deg,#D4AF37,rgba(212,175,55,.1))}}
.lic-foot{{color:#93C5FD;letter-spacing:.3em;font-size:20px;margin-top:20px}}
.device{{}}
.dev-screen{{position:absolute;left:0;top:0;width:440px;height:270px;border-radius:18px;border:2px solid rgba(147,197,253,.4);background:linear-gradient(160deg,rgba(23,36,74,.9),rgba(9,16,38,.9));
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;box-shadow:0 0 50px rgba(59,130,246,.18)}}
.dev-lab{{color:#F2D27A;font-weight:700;font-size:36px}}
.dev-base{{position:absolute;left:-40px;top:276px;width:520px;height:16px;border-radius:0 0 14px 14px;background:linear-gradient(180deg,#24345f,#0f1a38);border:1px solid rgba(147,197,253,.3)}}
.accgrid{{display:grid;grid-template-columns:repeat(5,220px);gap:24px}}
.acc{{height:170px;border-radius:22px;display:flex;align-items:center;justify-content:center;gap:16px;font-size:52px;color:#F2D27A}}
.acc .mono{{font-weight:700}}
.acc .dot{{width:14px;height:14px}}
/* S8 outcome */
.out{{padding:28px 26px;display:flex;flex-direction:column}}
.out-lab{{color:#93C5FD;letter-spacing:.14em;font-weight:700}}
.out-num{{color:#F2D27A;font-weight:700;line-height:1.05;margin-top:14px;white-space:nowrap;font-variant-numeric:tabular-nums}}
.out-num small{{color:#D4AF37;font-weight:700;margin-left:4px}}
.out-cap{{color:#93C5FD;margin-top:8px}}
.out-rule{{height:1px;margin:20px 0 18px;background:linear-gradient(90deg,rgba(212,175,55,.6),rgba(212,175,55,.05))}}
.out-sec{{color:#BFDBFE;font-weight:700;line-height:1.16}}
.out-sec b{{color:#F2D27A;font-weight:700;font-variant-numeric:tabular-nums}}
.nw{{white-space:nowrap}}
.out-rate{{color:#93C5FD;margin-top:22px;line-height:1.3}}
/* S9 pricing */
.price{{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}}
.pr-num{{color:#F2D27A;font-weight:700;line-height:1;letter-spacing:-.02em;text-shadow:0 0 40px rgba(212,175,55,.25)}}
.pr-unit{{color:#BFDBFE;font-weight:400;margin-top:14px}}
.pr-sub{{color:#93C5FD;margin-top:6px}}
'''

# ---------------------------------------------------------------- JS
LAYJ = json.dumps(dict(V=V, W=W, H=H, P=P, L=L, n8=[p[1] for p in PLANS], m8=[p[2] for p in PLANS]))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "timeline.js")) as fh:
    js = fh.read()

doc = f'''<!doctype html>
<html><head><meta charset="utf-8"><title>Paytience 3D v3</title><style>{css}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="{W}" data-height="{H}">
<div id="void"></div>
<div id="faces">
<div id="faceA" class="face"><div class="fbg"></div><canvas id="skyA" class="sky" width="{W}" height="{H}"></canvas>
<div id="stageA" class="stage"><div id="worldA" class="world">{setsA}</div></div><div class="vign"></div>
<div class="hud">{hudA}</div><div class="fshade"></div><div class="fedge"></div></div>
<div id="faceB" class="face"><div class="fbg"></div><canvas id="skyB" class="sky" width="{W}" height="{H}"></canvas>
<div id="stageB" class="stage"><div id="worldB" class="world">{setsB}</div></div><div class="vign"></div>
<div class="hud">{hudB}</div><div class="fshade"></div><div class="fedge"></div></div>
<div id="glass"><div class="grim"></div><div class="gsw"></div></div>
</div>
<div id="iris"></div>
<canvas id="fx" width="{W}" height="{H}"></canvas>
</div>
<script src="assets/gsap.min.js"></script>
<script>window.LAY={LAYJ};</script>
<script>{js}</script>
</body></html>'''
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as fh:
    fh.write(doc)
print("wrote", OUT)
