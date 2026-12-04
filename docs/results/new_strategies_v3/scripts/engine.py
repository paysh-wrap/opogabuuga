"""New-strategy screen v3 (research only, UNVERIFIED: Yahoo continuous unrolled NQ=F / GC=F, 60m bars, ~2.4 y).
Session = hourly bars starting 09:00..15:00 ET (NQ) / 08:00..15:00 ET (GC); flat at 16:00 ET (close of the 15:00 bar).
Costs per repo rule yamls: MNQ fee $1.00 RT + 1 tick slippage per side (market/stop fills; limit TP no slippage); MGC fee $1.60 RT + 1 tick per side.
1 micro (NQ x2 $/pt, GC x10 $/pt). Same-bar stop and target: stop first. Entry bar: stop is live in the entry bar, target only from the next bar.
Entries only on bars starting <= 14:00. One trade per day per rule."""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = HERE + "/../data/"
MK = {"NQ": dict(mult=2.0, tick=0.25, fee=1.00, h0=9), "GC": dict(mult=10.0, tick=0.10, fee=1.60, h0=8)}
LAST_ENTRY_H = 14


def load(mkt):
    d = pd.read_csv(DATA + f"{mkt}_60m.csv", index_col=0)
    d.index = pd.to_datetime(d.index, utc=True).tz_convert("America/New_York")
    d = d[["Open", "High", "Low", "Close"]].dropna()
    h0 = MK[mkt]["h0"]
    d = d[(d.index.hour >= h0) & (d.index.hour <= 15) & (d.index.dayofweek < 5)]
    days = {}
    for dt, g in d.groupby(d.index.date):
        if len(g) < (16 - h0) - 1 or g.index.hour.min() != h0 or g.index.hour.max() != 15: continue   # skip short / broken sessions
        days[pd.Timestamp(dt).strftime("%Y-%m-%d")] = dict(h=g.index.hour.values, o=g.Open.values, hi=g.High.values, lo=g.Low.values, c=g.Close.values)
    D = sorted(days)
    for i, k in enumerate(D):
        s = days[k]; s["O"] = s["o"][0]; s["H"] = s["hi"].max(); s["L"] = s["lo"].min(); s["C"] = s["c"][-1]; s["R"] = s["H"] - s["L"]
    return D, days


def minute_idx(hour):                 # 1-minute index since 09:30 (NOISE/CANDACE scale) of the START of an hourly bar
    return (hour - 9) * 60 - 30


def execute(mkt, s, i0, side, mode, level, stop, target, tag=""):
    """side +1/-1. mode: 'open' (market at open of bar i0), 'stop' (stop order at `level`, may trigger inside bar i0), 'close' (market at close of bar i0).
    returns dict or None (stop on the wrong side etc.)."""
    m = MK[mkt]; tk = m["tick"]; n = len(s["o"])
    if mode == "open": ep = s["o"][i0] + side * tk; ent_in = True
    elif mode == "close": ep = s["c"][i0] + side * tk; ent_in = False
    else:
        ep = (max(level, s["o"][i0]) if side > 0 else min(level, s["o"][i0])) + side * tk; ent_in = True
    if (side > 0 and stop >= ep) or (side < 0 and stop <= ep): return None
    risk_pts = abs(ep - stop)
    if target is not None and ((side > 0 and target <= ep) or (side < 0 and target >= ep)): target = None
    exit_i = n - 1; xp = s["c"][-1] - side * tk; out = "TIME"
    # entry bar: if entered at close, nothing happens in it; if open/stop-trigger: stop live in the bar, target not
    start_j = i0 if ent_in else i0 + 1
    for j in range(start_j, n):
        o, hi, lo = s["o"][j], s["hi"][j], s["lo"][j]
        in_bar = (j == i0 and ent_in)
        if side > 0:
            if (o <= stop and not in_bar) or lo <= stop:
                xp = (min(o, stop) if not in_bar else stop) - tk; exit_i = j; out = "STOP"; break
            if target is not None and not in_bar and hi >= target:
                xp = target; exit_i = j; out = "TP"; break
        else:
            if (o >= stop and not in_bar) or hi >= stop:
                xp = (max(o, stop) if not in_bar else stop) + tk; exit_i = j; out = "STOP"; break
            if target is not None and not in_bar and lo <= target:
                xp = target; exit_i = j; out = "TP"; break
    gross = side * (xp - ep) * m["mult"]
    net = gross - m["fee"]
    risk = risk_pts * m["mult"] + m["fee"]
    return dict(side=side, i0=i0, exit_i=exit_i, ep=ep, xp=xp, net=net, risk=risk, out=out,
                m_in_start=minute_idx(s["h"][i0]), m_in_end=minute_idx(s["h"][i0]) + 60, m_out=minute_idx(s["h"][exit_i]) + 60, tag=tag)


def first_cross(s, up, dn, start=0):
    """first bar index (<=14:00 start) whose range touches up and/or dn; returns (i, 'up'|'dn'|'both')"""
    for i in range(start, len(s["o"])):
        if s["h"][i] > LAST_ENTRY_H: break
        u = s["hi"][i] >= up if up is not None else False
        d = s["lo"][i] <= dn if dn is not None else False
        if u or d: return i, ("both" if (u and d) else ("up" if u else "dn"))
    return None, None


# ----------------------------------------------------------------------------- candidate rules (each returns a trade dict or None for day index t)
def rule_vb(mkt, D, S, t, k=0.25, sm=1.0, tm=None):
    """Larry Williams volatility breakout (WHSelfInvest free strategy): buy O + k*prevRange, sell O - k*prevRange; stop sm*D, target tm*D (D=k*prevRange)."""
    if t < 1: return None
    s = S[D[t]]; pr = S[D[t - 1]]["R"]; dist = k * pr
    if dist <= 0: return None
    i, w = first_cross(s, s["O"] + dist, s["O"] - dist)
    if i is None or w == "both": return None
    side = 1 if w == "up" else -1; lvl = s["O"] + side * dist
    ep0 = max(lvl, s["o"][i]) if side > 0 else min(lvl, s["o"][i])
    return execute(mkt, s, i, side, "stop", lvl, ep0 - side * sm * dist, None if tm is None else ep0 + side * tm * dist)


def rule_nrid(mkt, D, S, t, filt="NR7", stop="opp", tm=None):
    """Crabel NR7 / inside-day: next day buy stop prior high, sell stop prior low; stop opposite side or midpoint; target tm*R else flat 16:00."""
    if t < 8: return None
    p, p2 = S[D[t - 1]], S[D[t - 2]]
    nr7 = p["R"] <= min(S[D[t - j]]["R"] for j in range(1, 8))
    idd = p["H"] < p2["H"] and p["L"] > p2["L"]
    if not ({"NR7": nr7, "ID": idd}[filt]): return None
    s = S[D[t]]; i, w = first_cross(s, p["H"], p["L"])
    if i is None or w == "both": return None
    side = 1 if w == "up" else -1; lvl = p["H"] if side > 0 else p["L"]
    ep0 = max(lvl, s["o"][i]) if side > 0 else min(lvl, s["o"][i])
    stp = (p["L"] if side > 0 else p["H"]) if stop == "opp" else (p["H"] + p["L"]) / 2
    r = abs(ep0 - stp)
    return execute(mkt, s, i, side, "stop", lvl, stp, None if tm is None else ep0 + side * tm * r)


def rule_smash(mkt, D, S, t, L=3, stop="low", tm=None):
    """Larry Williams Smash Day (intraday-flat adaptation): day t-1 closes below day t-2 low AND makes a new L-day low -> buy stop at smash-day high on day t
    (mirror for shorts); stop smash low (or midpoint); target tm*R else flat 16:00."""
    if t < L + 3: return None
    p, p2 = S[D[t - 1]], S[D[t - 2]]
    lows = [S[D[t - 2 - j]]["L"] for j in range(L)]; highs = [S[D[t - 2 - j]]["H"] for j in range(L)]
    side = 0
    if p["C"] < p2["L"] and p["L"] < min(lows): side = 1
    elif p["C"] > p2["H"] and p["H"] > max(highs): side = -1
    if not side: return None
    s = S[D[t]]; lvl = p["H"] if side > 0 else p["L"]
    i, w = first_cross(s, lvl if side > 0 else None, lvl if side < 0 else None)
    if i is None: return None
    ep0 = max(lvl, s["o"][i]) if side > 0 else min(lvl, s["o"][i])
    stp = (p["L"] if side > 0 else p["H"]) if stop == "low" else (p["H"] + p["L"]) / 2
    r = abs(ep0 - stp)
    return execute(mkt, s, i, side, "stop", lvl, stp, None if tm is None else ep0 + side * tm * r)


def rule_soup(mkt, D, S, t, N=20, buf_ticks=5, tm=None):
    """Raschke Turtle Soup (Street Smarts): new N-day low (prior N-day low >= 4 sessions old) then price recovers back through prior low + buffer -> long
    (mirror short). Stop = extreme of the failed break -1 tick. Target tm*R else flat 16:00. Intraday detection on 60m bars."""
    if t < N + 1: return None
    tk = MK[mkt]["tick"]; s = S[D[t]]; buf = buf_ticks * tk
    lo_prior = [S[D[t - j]]["L"] for j in range(1, N + 1)]; hi_prior = [S[D[t - j]]["H"] for j in range(1, N + 1)]
    pl = min(lo_prior); ph = max(hi_prior)
    ok_l = lo_prior.index(pl) + 1 >= 4; ok_h = hi_prior.index(ph) + 1 >= 4        # j offset of the prior extreme >= 4 sessions ago
    for side, lvl, ok in ((1, pl, ok_l), (-1, ph, ok_h)):
        if not ok: continue
        ext = None
        for i in range(len(s["o"])):
            if s["h"][i] > LAST_ENTRY_H: break
            br = s["lo"][i] < lvl if side > 0 else s["hi"][i] > lvl
            if ext is None and not br: continue
            if br: ext = (min(ext, s["lo"][i]) if side > 0 else max(ext, s["hi"][i])) if ext is not None else (s["lo"][i] if side > 0 else s["hi"][i])
            trig = lvl + side * buf
            if br and ((side > 0 and s["c"][i] >= trig) or (side < 0 and s["c"][i] <= trig)):
                stp = ext - side * tk; ep0 = s["c"][i]; r = abs(ep0 - stp)
                return execute(mkt, s, i, side, "close", None, stp, None if tm is None else ep0 + side * tm * r)
            if not br and ((side > 0 and s["hi"][i] >= trig) or (side < 0 and s["lo"][i] <= trig)):
                ep0 = max(trig, s["o"][i]) if side > 0 else min(trig, s["o"][i]); stp = ext - side * tk; r = abs(ep0 - stp)
                return execute(mkt, s, i, side, "stop", trig, stp, None if tm is None else ep0 + side * tm * r)
    return None


def rule_ibs(mkt, D, S, t, th=0.2, both=False, sm=1.0):
    """IBS mean reversion (Connors / QuantifiedStrategies), intraday-flat adaptation: prior session IBS=(C-L)/(H-L) < th -> long at the open, flat 16:00
    (both=True: IBS > 1-th -> short). Protective stop sm*prior range (published rule has none)."""
    if t < 1: return None
    p = S[D[t - 1]]
    if p["R"] <= 0: return None
    ibs = (p["C"] - p["L"]) / p["R"]; s = S[D[t]]
    if ibs < th: side = 1
    elif both and ibs > 1 - th: side = -1
    else: return None
    ep = s["o"][0]
    return execute(mkt, s, 0, side, "open", None, ep - side * sm * p["R"], None)


GRID = {
    "VB": (rule_vb, [dict(k=k, sm=sm, tm=tm) for k in (0.25, 0.5) for sm in (1.0, 2.0) for tm in (2.0, None)]),
    "NRID": (rule_nrid, [dict(filt=f, stop=st, tm=tm) for f in ("NR7", "ID") for st in ("opp", "mid") for tm in (2.0, None)]),
    "SMASH": (rule_smash, [dict(L=L, stop=st, tm=tm) for L in (3, 8) for st in ("low", "mid") for tm in (2.0, None)]),
    "SOUP": (rule_soup, [dict(N=20, buf_ticks=b, tm=tm) for b in (5, 10) for tm in (1.5, 2.0, None)]),
    "IBS": (rule_ibs, [dict(th=th, both=bo, sm=sm) for th in (0.2, 0.25) for bo in (False, True) for sm in (0.5, 1.0)]),
}


def trades(mkt, cand, params, D, S, d0, d1):
    fn = GRID[cand][0]; out = []
    for t, d in enumerate(D):
        if d < d0 or d > d1: continue
        r = fn(mkt, D, S, t, **params)
        if r: r["day"] = d; out.append(r)
    return pd.DataFrame(out)


def stats(df, months):
    if df is None or len(df) == 0: return dict(n=0, win=np.nan, pf=np.nan, exp=np.nan, tpm=0.0, net=0.0)
    w = df.net[df.net > 0].sum(); l = -df.net[df.net < 0].sum()
    return dict(n=len(df), win=100 * (df.net > 0).mean(), pf=(w / l if l > 0 else np.inf), exp=df.net.mean(), tpm=len(df) / months, net=df.net.sum())
