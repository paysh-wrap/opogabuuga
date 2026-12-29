"""Add a 1-micro side leg to the BUILT 150K / 100K eval sim (pass_faster_v2/sim150_local.py + final_local.py patches), research only.
Run order: python3 ../../pass_faster_v2/prep.py <scratch>   (needs PKL path inside sim150_local.py)  ->  python3 screen.py  ->  python3 legsim.py
The leg is kind KS: 1 micro, one position per account (skipped if any NOISE/CANDACE position is open at m_in, and while it is open the main signals are skipped:
the sim's `m_in <= free` rule), so a same-side or opposite-side signal alike is skipped (no hedge possible). Per-micro risk, DLL / MLL room, consistency day stop,
kill distance all apply through the existing fixed-micro branch (per = b*2+2 = leg risk $ incl. cost)."""
import sys, os, json, types, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); R = "/home/user/opogabuuga/docs/results/"
SRC = R + "pass_faster_v2/sim150_local.py"
sys.path.insert(0, R + "pass_faster_v2")
REPS = [
    ('KN, KF, KC, KG = 0, 1, 2, 3', 'KN, KF, KC, KG = 0, 1, 2, 3; KS = 4'),
    ('fade=False, nc=0, cwin=1000, ng=0,', 'fade=False, nc=0, cwin=1000, ng=0, leg=False, nbands=(), cbands=(), cgrow=None, dlall=False, ndow=(), cdow=(),'),
    ('                if bb is not None and cush / MLL < bb: q = min(q, bc)\n',
     '                if bb is not None and cush / MLL < bb: q = min(q, bc)\n'
     '                for fb_, fn_ in c["nbands"]:\n'
     '                    if cush / MLL < fb_: q = min(q, fn_)\n'),
    ('                q = nc if kind == KC else ng\n',
     '                q = nc if kind == KC else (1 if kind == KS else ng)\n'
     '                if kind == KC and c["cgrow"]:\n'
     '                    ex_ = int((bal - floor) // c["cgrow"][0]) - 1\n'
     '                    if ex_ > 0: q = min(c["cgrow"][1], nc + ex_)\n'
     '                if kind == KC:\n'
     '                    for fb_, fn_ in c["cbands"]:\n'
     '                        if (bal - floor) / MLL < fb_: q = min(q, fn_)\n'),
    ('    for d in by: by[d].sort(key=lambda x: (x[0], x[2]))\n',
     '    if c.get("leg"):\n'
     '        for d_, ev_ in LEGEV[c["leg"]].items(): by.setdefault(d_, []).extend(ev_)\n'
     '    for d in by: by[d].sort(key=lambda x: (x[0], x[2]))\n'),
]
PLANS = {150: (150000., 9000., 4500., 154600., 150100., 2700., 2250.), 100: (100000., 6000., 3000., 103100., 100100., 1800., 1500.)}
MLL = {100: 3000., 150: 4500.}
BUILT = {150: dict(stop=100, N=5, nc=5, nb=((2250, 2), (1500, 1)), cb=((2700, 4), (1500, 1)), grow=(500., 6), dlock=0.7),
         100: dict(stop=100, N=3, nc=3, nb=((1000, 2),), cb=((600, 2),), dlock=0.5, grow=None)}


def load_sim(k):
    src = open(SRC).read()
    for a, b in REPS:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    m = types.ModuleType("simleg"); m.__file__ = SRC; m.LEGEV = {}
    exec(compile(src, SRC, "exec"), m.__dict__)
    m.DOWL = [m.DOW[d] for d in m.DATES]
    m.SIZE, m.TARGET, m.MLL, m.LOCK_TRIG, m.LOCK_LVL, m.DLL0, m.CAP_TRADE = PLANS[k]
    m.CONS = 40.0; m.DSTOP = 0.38 * m.TARGET
    return m


def mkcfg(S, k, leg=False):
    b = BUILT[k]; f = lambda bands: tuple((d / MLL[k], mm) for d, mm in bands)
    return S.mk(stop=b["stop"], N=b["N"], nc=b["nc"], nbands=f(b["nb"]), cbands=f(b["cb"]), taper=None, grow=b["grow"], dlock=b["dlock"], cwin=1000, lock=100, brake=None, leg=leg)


def leg_events(tr, mode="end"):
    """trade DataFrame (engine.trades output) -> {day: [(m_in, m_out, KS, a, b, 0, 0)]}; a,b encode net $ and risk $ for the sim's fixed-micro branch (COST1=2)"""
    ev = {}
    for r in tr.itertuples():
        m_in = max(r.m_in_end if mode == "end" else r.m_in_start, 0)      # sim starts `free` at -1: events before 09:30 must be clamped to 0 (else silently skipped)
        ev.setdefault(r.day, []).append((float(m_in), float(r.m_out) + 0.5, 4, (r.net + 2.0) / 2.0, (r.risk - 2.0) / 2.0, 0.0, 0.0))
    return ev


def window_stats(S, r, d_from, d_to, last_start_for60=True):
    """paired per-start outcome stats for starts with date in [d_from, d_to]"""
    sl = np.array([i for i, d in enumerate(S.DATES) if d_from <= d <= d_to])
    o, n = r["out"][sl], r["ses"][sl]
    st = {k_: float(v) for k_, v in S.summ(o, n).items() if v is not None}
    ok60 = sl + 60 <= S.L                         # starts with a full 60 sessions of data ahead
    p = (o == S.OUT_PASS)
    st["p60_full"] = float(100.0 * (p & (n <= 60) & ok60).sum() / max(ok60.sum(), 1)); st["n60"] = int(ok60.sum())
    st["pass_full"] = float(100.0 * (p & ok60).sum() / max(ok60.sum(), 1))        # eventual pass among starts that had >=60 sessions ahead
    st["bust"] = float(100.0 * ((o == S.OUT_BUST) | (o == S.OUT_STUCK)).sum() / len(sl))
    return st
