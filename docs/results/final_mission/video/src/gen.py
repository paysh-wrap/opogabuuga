import sys
V = sys.argv[1] == "v"
W,H = (1080,1920) if V else (1920,1080)
D = 40
# scenes: id,start,dur
S = [("s1",0,5),("s2",5,7.5),("s3",12.5,11),("s4",23.5,8),("s5",31.5,[0][0] or 0),("s6",0,0)]
S = [("s1",0,5),("s2",5,7.5),("s3",12.5,10),("s4",22.5,8),("s5",30.5,6.5),("s6",37,5)]
D = 42
def scene(i,t,d,eyebrow,head,sub,img,chips=None):
    ch = "".join(f'<li class="chip">{c}</li>' for c in (chips or []))
    shot = f'<div class="shot"><img src="assets/{img}"></div>' if img else ""
    return f'''<div id="{i}" class="clip scene" data-start="{t}" data-duration="{d}" data-track-index="1">
 <div class="txt"><div class="eb">{eyebrow}</div><h1>{head}</h1><p class="sub">{sub}</p><ul class="chips">{ch}</ul></div>{shot}</div>'''
sc = []
sc.append(scene("s1",0,5,"The problem","Prop-firm rules are easy to break by hand.","One oversized trade, one missed news window, one hedge. Rules like these are easy to miss when you trade manually.",None))
sc.append(scene("s2",5,7.5,"Connect","Link your own NinjaTrader&nbsp;8 add-on. Pick your own account.","Paytience trades only accounts you own and connect yourself.","accounts_c.png"))
sc.append(scene("s3",12.5,10,"Guardrails","Firm rules, checked before every order.","Limits come from an editable rule file, shown live in the app.","gauges.png",["Max drawdown","Daily loss limit","Consistency cap","News blackout","No hedging","One position at a time"]))
sc.append(scene("s4",22.5,8,"Safe by default","Paper mode first.","Live trading needs a readiness checklist and a typed confirmation.","live.png"))
sc.append(scene("s5",30.5,6.5,"Always in control","Kill switch and Flatten, one tap away.","Close everything and turn automation off at any moment.","kill_top.png"))
end = f'''<div id="s6" class="clip scene end" data-start="37" data-duration="5" data-track-index="1"><div class="endin"><div class="logo">Paytience</div><div class="disc">Trading futures involves substantial risk of loss. Software, not advice.</div><div class="na">Not affiliated with Lucid Trading or NinjaTrader.</div></div></div>'''
fs = 1.0
css = f'''
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#050b1a}}
#root{{position:relative;width:{W}px;height:{H}px;overflow:hidden;background:radial-gradient(ellipse at 30% 20%,#0f2147 0%,#07102a 55%,#040918 100%);font-family:Inter,Arial,sans-serif;color:#93C5FD}}
.scene{{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:{60 if V else 36}px;padding:{'140px 70px' if V else '70px 130px'}}}
.txt{{flex:0 0 auto;width:100%;text-align:{'left' if V else 'center'}}}
.eb{{color:#D4AF37;letter-spacing:.2em;text-transform:uppercase;font-size:{34 if V else 28}px;font-weight:700;margin-bottom:26px}}
h1{{color:#F2D27A;font-size:{76 if V else 62}px;line-height:1.12;font-weight:800;margin-bottom:18px}}
.sub{{color:#93C5FD;font-size:{40 if V else 34}px;line-height:1.35}}
.chips{{list-style:none;display:flex;flex-wrap:wrap;gap:16px;margin-top:26px;justify-content:{'flex-start' if V else 'center'}}}
.chip{{color:#93C5FD;border:2px solid #3B82F6;border-radius:40px;padding:10px 24px;font-size:{34 if V else 28}px;background:#0b1a3d}}
.shot{{flex:0 0 auto;width:{'100%' if V else '1560px'};border:3px solid #3B82F6;border-radius:18px;overflow:hidden;box-shadow:0 0 60px #3B82F655;background:#050b1a}}
.shot img{{display:block;width:100%}}
.end{{justify-content:center;text-align:center}}
.endin{{width:100%}}
.logo{{color:#F2D27A;font-size:{150 if V else 170}px;font-weight:800;margin-bottom:50px}}
.disc{{color:#93C5FD;font-size:{46 if V else 44}px;line-height:1.35;max-width:{900 if V else 1400}px;margin:0 auto 34px}}
.na{{color:#D4AF37;font-size:{34 if V else 30}px}}
'''
js = '''
const tl=gsap.timeline({paused:true});
const T=%s;
T.forEach(([id,t,d])=>{
 tl.fromTo("#"+id,{opacity:0},{opacity:1,duration:.5,ease:"power2.out"},t);
 tl.fromTo("#"+id+" .txt > *",{opacity:0,y:30},{opacity:1,y:0,duration:.6,stagger:.12,ease:"power3.out"},t+.1);
 tl.fromTo("#"+id+" .shot",{opacity:0,y:50,scale:.96},{opacity:1,y:0,scale:1,duration:.8,ease:"power3.out"},t+.5);
 tl.fromTo("#"+id+" .chip",{opacity:0,scale:.8},{opacity:1,scale:1,duration:.35,stagger:.45,ease:"back.out(1.6)"},t+1.5);
 tl.fromTo("#"+id+" .endin > *",{opacity:0,y:30},{opacity:1,y:0,duration:.7,stagger:.35,ease:"power3.out"},t+.2);
 tl.to("#"+id,{opacity:0,duration:.4,ease:"power1.in"},t+d-.45);
});
window.__timelines["main"]=tl;
''' % [[i,t,d] for i,t,d in S]
html = f'''<!doctype html><html><head><meta charset="utf-8"><title>Paytience demo</title><style>{css}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{D}" data-width="{W}" data-height="{H}">
{"".join(sc)}{end}</div>
<script src="assets/gsap.min.js"></script><script>window.__timelines=window.__timelines||{{}};{js}</script></body></html>'''
open("index.html" if not V else "vertical/index.html","w").write(html)
