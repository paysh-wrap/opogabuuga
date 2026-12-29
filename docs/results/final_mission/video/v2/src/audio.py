#!/usr/bin/env python3
"""Code-generated soundtrack for the Paytience 3D video (numpy only, no samples).
Low ambient pad + filtered-noise whooshes on camera moves + soft ticks on count-ups + quiet bells on the lockups.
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
for k, (t0, d, g, p) in enumerate([(0.0, 2.6, .20, 0), (6.1, 1.1, .32, 0), (14.2, 1.2, .24, .4), (24.4, 2.4, .10, 0),
                                   (28.2, 1.2, .28, 0), (29.9, 0.7, .05, 0), (38.3, 1.4, .26, -.2), (50.2, 1.0, .18, .3),
                                   (58.4, 0.9, .16, -.3), (64.4, 1.0, .18, 0), (73.5, 0.9, .14, 0), (81.4, 1.1, .22, .2),
                                   (86.5, 1.0, .20, 0)]):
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

# ---- bells on the lockups / lit moments
def bell(t0, f, gain, decay=2.2):
    n = int(SR * decay * 2.5); tt = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * m * tt) * np.exp(-tt / (decay / m ** .6)) for m, a in ((1, 1), (2.01, .35), (3.0, .16), (4.2, .08)))
    s *= np.clip(tt / 0.004, 0, 1) * gain
    i0 = int(t0 * SR); i1 = min(N, i0 + n); L[i0:i1] += s[:i1 - i0] * .9; R[i0:i1] += s[:i1 - i0]
bell(2.6, 880, .05); bell(4.2, 1318.5, .03); bell(87.35, 880, .05); bell(88.2, 1318.5, .03)
bell(54.0, 1046.5, .025, 1.2)                       # READY chip
for k in range(8): bell(29.65 + k * 1.1, 1318.5 if k < 7 else 1760, .018, .8)   # gates light
for i in range(6): bell(41.6 + i * .6, 1174.7, .015, .7)                         # tiles on

# ---- ticks on the count-ups (eased spacing, power2.out like the numbers)
def ticks(t0, dur, n, gain):
    for k in range(1, n + 1):
        u = k / n; p = 1 - np.sqrt(1 - u)          # inverse of power2.out progress
        tk = t0 + dur * p
        m = int(SR * 0.03); tt = np.arange(m) / SR
        s = np.sin(2 * np.pi * 3200 * tt) * np.exp(-tt / 0.004) * gain
        i0 = int(tk * SR); L[i0:i0 + m] += s * .8; R[i0:i0 + m] += s
for i in range(4):
    ticks(66.2 + i * .15, 2.2, 12, .05)
    ticks(67.0 + i * .15, 2.0, 10, .035)

st = np.stack([L, R], 1)
st /= max(1e-9, np.max(np.abs(st))) / 0.7
out = sys.argv[1] if len(sys.argv) > 1 else "soundtrack_raw.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out)
