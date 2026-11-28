"""N64-style gritty beat for templates/nfl-report (an opt-in music bed; the kit default is still effects only).
92 BPM boom-bap in D minor: saturated kick, crunchy snare, swung hats, filtered saw bass, detuned pad.
Grit comes from a 22 kHz sample-and-hold, 12-bit crush and a short tape echo, like a cartridge sample.
Arranged from data['scenes']: filtered intro, drums in on the first card, breaks on the section headers (orchestra hit), ring-out on the outro.
usage: python3 -I music.py data.json out.wav"""
import json, sys, wave
import numpy as np
D = json.load(open(sys.argv[1])); SR = 44100; END = D['end']; N = int(SR * END); rng = np.random.default_rng(64)
BPM = 92; BEAT = 60 / BPM; BAR = 4 * BEAT; SW = .58                          # 16th swing
out = {k: np.zeros(N) for k in ('drums', 'bass', 'pad', 'hit')}
def put(bus, t, x):
    i = int(t * SR)
    if i >= N or i + len(x) <= 0: return
    a, b = max(0, i), min(N, i + len(x)); out[bus][a:b] += x[a - i:b - i]
tt = lambda d: np.arange(int(d * SR)) / SR
def lp(x, fc):                                                             # one-pole low-pass
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); s = 0.0
    for i, v in enumerate(x): s = (1 - a) * v + a * s; y[i] = s
    return y
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
def saw(f, d, det=0.0):
    t = tt(d); return 2 * ((t * f * (1 + det)) % 1) - 1
# ---------- drum one-shots ----------
t = tt(.42); f = 45 + 95 * np.exp(-t * 28); KICK = np.tanh(3.2 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)) * .9
KICK[:60] += rng.uniform(-1, 1, 60) * .5                                   # beater click
t = tt(.3); SN = (rng.uniform(-1, 1, len(t)) * np.exp(-t * 16) * .8 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 24) * .7)
SNARE = np.tanh(2.2 * (SN - lp(SN, 900) * .6))
t = tt(.06); n = rng.uniform(-1, 1, len(t)); HAT = (n - lp(n, 6000)) * np.exp(-t * 70) * .5
t = tt(.25); n = rng.uniform(-1, 1, len(t)); OHAT = (n - lp(n, 5000)) * np.exp(-t * 14) * .35
# ---------- arrangement from the video timeline ----------
S = D['scenes']; st = lambda k: [s for s in S if s[3] == k]
drums_on = st('lead')[0][1]; outro = st('outro')[0][1]
breaks = [(s[1] - .05, s[2]) for s in S if s[3] in ('divh', 'powh')]
inbreak = lambda x: any(a <= x < b for a, b in breaks)
CH = [(50, [62, 65, 69]), (46, [58, 62, 65]), (41, [57, 60, 65]), (48, [55, 60, 64])]   # Dm Bb F C
BASSPAT = [(0, 0, .55), (1.5, 0, .3), (2.5, 7, .3), (3, 0, .45), (3.75, 12, .2)]          # beat, semitone, length (beats)
bar = 0; t0 = 0.0
while t0 < END:
    root, chord = CH[(bar // 2) % 4]
    # pad: detuned saws, low-passed; brighter once the drums come in
    pd = BAR + .05; x = sum(saw(hz(m), pd, d) for m in chord for d in (-.004, .004)) / 6
    env = np.minimum(1, tt(pd) / .25) * np.minimum(1, (pd - tt(pd)) / .2)
    put('pad', t0, lp(x * env, 1400 if t0 >= drums_on else 600) * .55)
    for b in range(4):
        bt = t0 + b * BEAT
        if bt < drums_on or bt >= outro + BAR or inbreak(bt): continue
        if b in (0, 2): put('drums', bt, KICK)
        if b == 2 and bar % 2: put('drums', bt + BEAT * .75, KICK * .7)          # skip kick
        if b in (1, 3): put('drums', bt, SNARE * (.95 if b == 3 else .85))
        for k in range(4):
            off = (k + (SW - .5) * 2 * (k % 2)) * BEAT / 4
            put('drums', bt + off, (OHAT if (b == 3 and k == 2) else HAT) * (1 if k % 2 == 0 else .6))
    if t0 >= drums_on - BAR and t0 < outro + BAR:
        for beat, semi, ln in BASSPAT:
            bt = t0 + beat * BEAT
            if inbreak(bt) or bt < drums_on: continue
            d = ln * BEAT; f = hz(root - 12 + semi); x = saw(f, d) * .6 + np.sign(np.sin(2 * np.pi * f / 2 * tt(d))) * .4
            put('bass', bt, np.tanh(2 * lp(x, 380)) * np.minimum(1, (d - tt(d)) / .03) * .8)
    bar += 1; t0 += BAR
# orchestra hit on the title slam and each section header: stacked saws + noise burst, crushed
for at in [.85] + [a + .2 for a, b in breaks] + [st('pow')[0][1] + .45, outro + .7]:
    d = .9; x = sum(saw(hz(m), d, dt) for m in (50, 57, 62, 65, 69, 74) for dt in (-.006, .006)) / 8
    x = lp(x + rng.uniform(-1, 1, len(x)) * np.exp(-tt(d) * 30) * .6, 3000) * np.exp(-tt(d) * 4.5)
    put('hit', at, np.tanh(2.5 * x) * .7)
# ---------- mix + N64 grit ----------
mix = out['drums'] * .9 + out['bass'] * .7 + out['pad'] * .45 + out['hit'] * .8
fade_in = np.minimum(1, np.arange(N) / (SR * 1.0)); tail = np.clip((END - np.arange(N) / SR) / 1.6, 0, 1); mix *= fade_in * tail
mix = np.repeat(mix[::2], 2)[:N]                                             # 22 kHz sample-and-hold
mix = np.round(np.tanh(1.4 * mix) * 2047) / 2047                             # 12-bit crush with soft clip
d1, d2 = int(.27 * SR), int(.41 * SR); echo = np.zeros(N); echo[d1:] += mix[:-d1] * .22; echo[d2:] += mix[:-d2] * .12
mix = mix + lp(echo, 2500) + rng.normal(0, .004, N)                          # tape echo + hiss
mix = mix / np.max(np.abs(mix)) * .89
w = wave.open(sys.argv[2], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype('<i2').tobytes()); w.close()
print(f'music {END:.1f}s, {BPM} bpm, drums in at {drums_on:.1f}s, breaks at {[round(a, 1) for a, b in breaks]}')
