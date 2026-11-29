"""N64-style gritty beat engine (an opt-in music bed; KPL default is still effects only unless a video asks for it).
Boom-bap in D minor: saturated kick, crunchy snare, swung hats, filtered saw bass, detuned pad, orchestra hits.
Grit: sample-and-hold down-sampling, 12-bit crush, tape echo, hiss (and vinyl crackle when grit > 1.2).
usage: python3 -I tools/music_n64.py data.json out.wav
data['music'] = {bpm, grit (1.0 clean-ish .. 2.0 filthy), drums_on (s), outro (s), breaks: [[a,b],...], hits: [t,...], intro_filter}"""
import json, sys, wave
import numpy as np

def lp(x, fc, sr):
    a = np.exp(-2 * np.pi * fc / sr); y = np.empty_like(x); s = 0.0
    for i, v in enumerate(x): s = (1 - a) * v + a * s; y[i] = s
    return y

def render(cfg, end, sr=44100, seed=64):
    N = int(sr * end); rng = np.random.default_rng(seed)
    BPM = cfg.get('bpm', 92); BEAT = 60 / BPM; BAR = 4 * BEAT; SW = .58; G = cfg.get('grit', 1.0)
    out = {k: np.zeros(N) for k in ('drums', 'bass', 'pad', 'hit')}
    tt = lambda d: np.arange(int(d * sr)) / sr
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    saw = lambda f, d, det=0.0: 2 * ((tt(d) * f * (1 + det)) % 1) - 1
    def put(bus, t, x):
        i = int(t * sr)
        if i >= N or i + len(x) <= 0: return
        a, b = max(0, i), min(N, i + len(x)); out[bus][a:b] += x[a - i:b - i]
    t = tt(.42); f = 45 + 95 * np.exp(-t * 28); KICK = np.tanh((2.6 + G) * np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 7.5)) * .9
    KICK[:60] += rng.uniform(-1, 1, 60) * .5
    t = tt(.3); sn = rng.uniform(-1, 1, len(t)) * np.exp(-t * 16) * .8 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 24) * .7
    SNARE = np.tanh((1.4 + G) * (sn - lp(sn, 900, sr) * .6))
    t = tt(.06); n = rng.uniform(-1, 1, len(t)); HAT = (n - lp(n, 6000, sr)) * np.exp(-t * 70) * .5
    t = tt(.25); n = rng.uniform(-1, 1, len(t)); OHAT = (n - lp(n, 5000, sr)) * np.exp(-t * 14) * .35
    on, outro = cfg.get('drums_on', 0), cfg.get('outro', end); brk = cfg.get('breaks', [])
    inbreak = lambda x: any(a <= x < b for a, b in brk)
    CH = [(50, [62, 65, 69]), (46, [58, 62, 65]), (41, [57, 60, 65]), (48, [55, 60, 64])]   # Dm Bb F C
    BASS = [(0, 0, .55), (1.5, 0, .3), (2.5, 7, .3), (3, 0, .45), (3.75, 12, .2)]
    bar = 0; t0 = 0.0
    while t0 < end:
        root, chord = CH[(bar // 2) % 4]; pd = BAR + .05
        x = sum(saw(hz(m), pd, d) for m in chord for d in (-.004, .004)) / 6
        env = np.minimum(1, tt(pd) / .25) * np.minimum(1, (pd - tt(pd)) / .2)
        put('pad', t0, lp(x * env, 600 if (cfg.get('intro_filter') and t0 < on) else 1400, sr) * .55)
        for b in range(4):
            bt = t0 + b * BEAT
            if bt < on - 1e-6 or bt >= outro + BAR or inbreak(bt): continue
            if b in (0, 2): put('drums', bt, KICK)
            if b == 2 and bar % 2: put('drums', bt + BEAT * .75, KICK * .7)
            if b in (1, 3): put('drums', bt, SNARE * (.95 if b == 3 else .85))
            for k in range(4):
                put('drums', bt + (k + (SW - .5) * 2 * (k % 2)) * BEAT / 4, (OHAT if (b == 3 and k == 2) else HAT) * (1 if k % 2 == 0 else .6))
        if on - BAR <= t0 < outro + BAR:
            for beat, semi, ln in BASS:
                bt = t0 + beat * BEAT
                if inbreak(bt) or bt < on: continue
                d = ln * BEAT; f = hz(root - 12 + semi); x = saw(f, d) * .6 + np.sign(np.sin(2 * np.pi * f / 2 * tt(d))) * .4
                put('bass', bt, np.tanh((1.4 + .6 * G) * lp(x, 380, sr)) * np.minimum(1, (d - tt(d)) / .03) * .8)
        bar += 1; t0 += BAR
    for at in cfg.get('hits', []):
        d = .9; x = sum(saw(hz(m), d, dt) for m in (50, 57, 62, 65, 69, 74) for dt in (-.006, .006)) / 8
        x = lp(x + rng.uniform(-1, 1, len(x)) * np.exp(-tt(d) * 30) * .6, 3000, sr) * np.exp(-tt(d) * 4.5)
        put('hit', at, np.tanh((1.5 + G) * x) * .7)
    mix = out['drums'] * .9 + out['bass'] * .7 + out['pad'] * .45 + out['hit'] * .8
    mix *= np.minimum(1, np.arange(N) / (sr * .8)) * np.clip((end - np.arange(N) / sr) / 1.6, 0, 1)
    hold = 3 if G > 1.3 else 2; mix = np.repeat(mix[::hold], hold)[:N]                 # sample-and-hold: 22 kHz (or 14.7 kHz when grittier)
    bits = 2047 if G <= 1.3 else 1023; mix = np.round(np.tanh((1.2 + .2 * G) * mix) * bits) / bits
    d1, d2 = int(.27 * sr), int(.41 * sr); echo = np.zeros(N); echo[d1:] += mix[:-d1] * .22; echo[d2:] += mix[:-d2] * .12
    mix = mix + lp(echo, 2500, sr) + rng.normal(0, .004 * G, N)
    if G > 1.2:                                                                          # vinyl crackle
        pops = rng.random(N) < 6 / sr; mix[pops] += rng.uniform(-.35, .35, pops.sum())
    return mix / np.max(np.abs(mix)) * .89

if __name__ == '__main__':
    D = json.load(open(sys.argv[1])); SR = 44100; x = render(D['music'], D['end'], SR)
    w = wave.open(sys.argv[2], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes()); w.close()
    m = D['music']; print(f"music {D['end']:.1f}s, {m.get('bpm', 92)} bpm, grit {m.get('grit', 1)}, drums in at {m.get('drums_on', 0)}s")
