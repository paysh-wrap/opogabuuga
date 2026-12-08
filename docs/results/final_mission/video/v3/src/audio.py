#!/usr/bin/env python3
"""Code-generated soundtrack for the Paytience 3D video (numpy only, no samples).
Low ambient pad + filtered-noise whooshes on the v3 3D transitions + warm low chimes (v3: owner feedback, the v2
bells/ticks were too high and harsh): sine tones with a soft 2nd partial, fundamentals 220-660 Hz, 25 ms raised-cosine
attack (15 ms on count-up tocks), smooth exponential decay, the whole chime bus low-passed at 2.5 kHz and 5-6 dB quieter.
Writes soundtrack_raw.wav (48 kHz stereo); master with ffmpeg loudnorm (see README)."""
import numpy as np, wave, sys
SR, DUR = 48000, 93.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(20261208)
L = np.zeros(N); R = np.zeros(N)

def env_seg(t0, t1, fade):
    e = np.clip((t - t0) / fade, 0, 1) * np.clip((t1 - t) / fade, 0, 1)
    return 0.5 - 0.5 * np.cos(np.pi * e)

# ---- pad: chord per section, detuned sine pairs, slow movement
chords = [  # (start, end, freqs)
    (-2, 30, [110.0, 164.81, 220.0, 261.63, 329.63]),        # Am
    (28, 52, [87.31, 130.81, 174.61, 220.0, 261.63]),        # F
    (50, 66, [130.81, 196.0, 261.63, 329.63, 392.0]),        # C
    (64, 82.5, [110.0, 164.81, 220.0, 261.63, 329.63]),      # Am
    (80.5, 88, [98.0, 146.83, 196.0, 246.94, 293.66]),       # G
    (86, 95, [110.0, 164.81, 220.0, 246.94, 329.63]),        # Am(add9)
]
for (a, b, fs) in chords:
    e = env_seg(a, b, 2.2)
    for i, f in enumerate(fs):
        amp = 0.05 / (1 + 0.35 * i)
        lfo = 0.75 + 0.25 * np.sin(2 * np.pi * (0.05 + 0.013 * i) * t + i)
        for det, side in ((-0.6, 0), (0.6, 1)):
            ph = 2 * np.pi * (f + det) * t
            s = (np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)) * amp * lfo * e
            if side == 0: L += s
            else: R += s
master_env = np.clip(t / 2.5, 0, 1) * np.clip((DUR - t) / 2.0, 0, 1)
dip = 1 - 0.35 * env_seg(74.0, 81.4, 0.6)        # quieter under the disclaimer
L *= master_env * dip; R *= master_env * dip

# ---- spectral shaping helper (moving gaussian band on noise): whooshes
def shaped_noise(dur, fc_path, bw_oct=0.9, seed=0):
    n = int(SR * dur); fr, hop = 2048, 512
    x = np.random.default_rng(seed).standard_normal(n + fr)
    out = np.zeros(n + fr); win = np.hanning(fr)
    freqs = np.fft.rfftfreq(fr, 1 / SR)
    lf = np.log2(np.maximum(freqs, 1))
    for s in range(0, n, hop):
        u = s / n
        fc = fc_path(u)
        g = np.exp(-0.5 * ((lf - np.log2(fc)) / (bw_oct / 2)) ** 2)
        spec = np.fft.rfft(x[s:s + fr] * win) * g
        out[s:s + fr] += np.fft.irfft(spec) * win
    out = out[:n]; return out / (np.max(np.abs(out)) + 1e-9)

WHOOSH_DB = -5.0          # whooshes 5 dB lower relative to the pad (owner feedback: too sharp)
WHOOSH_LP = 2500.0        # low-pass corner (Hz)
WHOOSH_ATTACK = 0.2       # minimum raised-cosine fade-in (s)
WHOOSH_TAIL = 1.4         # tails 40% longer

def whoosh(t0, dur, f0, f1, f2, gain, pan=0.0, seed=1):
    rise = max(WHOOSH_ATTACK, 0.6 * dur); tail = 0.4 * dur * WHOOSH_TAIL; tot = rise + tail
    path = lambda u: min(WHOOSH_LP * .9, f0 * (f1 / f0) ** min(1, u * tot / rise) if u * tot < rise
                         else f1 * (f2 / f1) ** ((u * tot - rise) / tail))
    w = shaped_noise(tot, path, seed=seed)
    n = len(w)                                     # soft low-pass (4th-order magnitude roll-off)
    fq = np.fft.rfftfreq(n, 1 / SR)
    w = np.fft.irfft(np.fft.rfft(w) / np.sqrt(1 + (fq / WHOOSH_LP) ** 8), n)
    w /= np.max(np.abs(w)) + 1e-9
    tt = np.arange(n) / SR
    e = np.where(tt < rise, 0.5 - 0.5 * np.cos(np.pi * np.clip(tt / rise, 0, 1)),
                 (1 - np.clip((tt - rise) / tail, 0, 1)) ** 2)
    w *= e * gain * 10 ** (WHOOSH_DB / 20)
    i0 = int(t0 * SR); i1 = min(N, i0 + n)
    L[i0:i1] += w[:i1 - i0] * (1 - pan) ; R[i0:i1] += w[:i1 - i0] * (1 + pan)

# camera moves (start, dur, gain, pan)
# v3: each whoosh peaks (t0 + 0.6*dur) at the middle of its 3D transition
TRANS = [(0.0, 2.6, .20, 0), (6.9, 1.1, .30, 0), (14.75, 1.0, .24, .4), (24.4 + .6 * 2.4, 2.4, .10, 0), (28.75, 1.1, .28, 0),
         (39.2, 1.6, .26, -.2), (50.7, 1.1, .20, .3), (58.75, 1.3, .16, -.3), (64.7, 1.0, .18, -.4), (73.9, 0.9, .12, 0),
         (81.6, 1.0, .20, .2), (86.85, 1.1, .20, 0)]
for k, (mid, d, g, p) in enumerate(TRANS):
    t0 = 0.0 if mid == 0.0 else mid - max(WHOOSH_ATTACK, .6 * d)
    whoosh(t0, d, 180, 1800 if d < 2 else 1200, 400, g, p, seed=10 + k)
# gate pass-throughs: soft airy puffs every 1.1 s
for k in range(1, 8):
    whoosh(29.9 + (k - 1) * 1.1, 0.7, 500, 2600, 900, 0.06, (-1) ** k * 0.3, seed=40 + k)

# ---- low boom on the dive through the core and the end card
def boom(t0, gain):
    n = int(SR * 2.0); tt = np.arange(n) / SR
    f = 70 * np.exp(-tt * 1.2) + 32
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 2.4) * gain
    i0 = int(t0 * SR); i1 = min(N, i0 + n); L[i0:i1] += s[:i1 - i0]; R[i0:i1] += s[:i1 - i0]
boom(6.95, .30); boom(87.0, .18)

# ---- warm low chimes (own bus, low-passed at 2.5 kHz)
CL = np.zeros(N); CR = np.zeros(N)
CHIME_DB = -5.5                                     # 4-6 dB quieter than the v2 bells/ticks
def chime(t0, f, gain, decay=1.6, att=0.025, parts=((1, 1.0), (2, .16), (3, .04))):
    n = int(SR * decay * 3); tt = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * m * tt) * np.exp(-tt / (decay / m ** .7)) for m, a in parts if f * m < 2500)
    s *= (0.5 - 0.5 * np.cos(np.pi * np.clip(tt / att, 0, 1))) * gain * 10 ** (CHIME_DB / 20)
    i0 = int(t0 * SR); i1 = min(N, i0 + n); CL[i0:i1] += s[:i1 - i0] * .9; CR[i0:i1] += s[:i1 - i0]
chime(2.6, 440.0, .05); chime(4.2, 659.25, .03); chime(87.35, 440.0, .05); chime(88.2, 659.25, .03)   # lockups (A4, E5)
chime(54.0, 523.25, .025, 1.2)                                   # READY chip (C5)
chime(59.45, 392.0, .02, 1.4)                                    # particles re-form the headline (G4)
for k in range(8): chime(29.65 + k * 1.1, 440.0 if k < 7 else 523.25, .018, .8)   # gates light (A4, last C5)
for i in range(6): chime(41.6 + i * .6, 349.23, .015, .7)                         # tiles on (F4)
# count-up tocks (eased spacing, power2.out like the numbers): short low sines, 15 ms attack, no click
def ticks(t0, dur, n, f, gain):
    for k in range(1, n + 1):
        u = k / n; p = 1 - np.sqrt(1 - u)
        chime(t0 + dur * p, f, gain, 0.07, 0.015, ((1, 1.0), (2, .08)))
for i in range(4):
    ticks(66.2 + i * .15, 2.2, 12, 329.63, .05)    # E4
    ticks(67.0 + i * .15, 2.0, 10, 220.0, .045)    # A3
nfft = 1 << int(np.ceil(np.log2(N)))
fq = np.fft.rfftfreq(nfft, 1 / SR); lp = 1 / np.sqrt(1 + (fq / 2500.0) ** 8)
CL = np.fft.irfft(np.fft.rfft(CL, nfft) * lp, nfft)[:N]; CR = np.fft.irfft(np.fft.rfft(CR, nfft) * lp, nfft)[:N]
L += CL; R += CR

st = np.stack([L, R], 1)
st /= max(1e-9, np.max(np.abs(st))) / 0.7
out = sys.argv[1] if len(sys.argv) > 1 else "soundtrack_raw.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out)
