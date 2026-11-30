"""Sound effects (no music) for templates/scoreboard, timed from data['scenes']. usage: python3 -I sfx.py data.json out.wav"""
import array, json, math, random, sys, wave
D = json.load(open(sys.argv[1])); SR = 44100; N = int(SR * D['end']); buf = array.array('f', bytes(4 * N)); rnd = random.Random(5)
hz = lambda n: 440 * 2 ** ((n - 69) / 12)
def tone(t0, dur, f0, vol, kind='sq', duty=.5, f1=None, decay=6.0):
    s0, n = int(t0 * SR), int(dur * SR); ph = 0.0; f1 = f0 if f1 is None else f1
    for k in range(n):
        i = s0 + k
        if not 0 <= i < N: continue
        f = f0 * (f1 / f0) ** (k / n); ph = (ph + f / SR) % 1
        v = (1 if ph < duty else -1) if kind == 'sq' else (4 * abs(ph - .5) - 1) if kind == 'tri' else rnd.uniform(-1, 1)
        buf[i] += v * vol * math.exp(-decay * k / SR) * min(1, (n - k) / 200)
click = lambda t, v=.15: tone(t, .005, 1, v, 'noise', decay=500)
def blip(t, n, d=.05, v=.1): tone(t, d, hz(n), v, 'sq', .125, decay=22); click(t, v * .7)
def kick(t, v=.6): tone(t, .14, 180, v, 'tri', f1=45, decay=16); click(t, v * .6)
def crash(t, v=.2, d=.45): tone(t, d, 1, v, 'noise', decay=12)
def swish(t, v=.06): tone(t, .16, 500, v, 'sq', .125, f1=2600, decay=9); tone(t, .1, 1, v * .4, 'noise', decay=30)
def coin(t, v=.1): blip(t, 83, .06, v); blip(t + .06, 88, .25, v)
def ticks(t0, t1, n, base=72, rise=12, v=.03):
    for i in range(n): u = i / n; blip(t0 + (t1 - t0) * (1 - (1 - u) ** (1 / 3)), base + int(rise * u), .025, v)
for name, a, b, kind, _ in D['scenes']:
    if a > 0: swish(a - .2)
    if kind == 'open':
        tone(.05, .5, 1500, .06, 'sq', .5, f1=250, decay=3); kick(.6, .8); crash(.6, .2); kick(.9, .5); blip(.9, 74, .08, .08); kick(1.15, .5); blip(1.15, 79, .08, .08)
    elif kind == 'board':
        for i, m in enumerate(D['matchups']):
            x = a + .3 + i * .18; swish(x, .03); ticks(x + .3, x + 1.6, 10, 66 + i, 10, .02)
            if m['margin'] >= 60: kick(x + 1.6, .6); crash(x + 1.6, .15)
        coin(a + 3.0, .09)
    elif kind == 'perf':
        kick(a + .2, .5); ticks(a + .6, a + 1.8, 20, 64, 22, .035); coin(a + 1.8, .12)
        for k in range(2): kick(a + 1.4 + k * .2, .3); ticks(a + 1.7 + k * .2, a + 2.6, 8, 70, 10, .025)
        for k in range(2): blip(a + 2.6 + k * .15, 76 + 3 * k, .05, .06)
    elif kind == 'high':
        kick(a + .55, .8); crash(a + .55, .2); ticks(a + .8, a + 2.0, 18, 68, 18, .03)
        for q, n in enumerate((72, 76, 79, 84)): blip(a + 2.0 + q * .09, n, .12, .08)
    elif kind == 'low':
        kick(a + .55, .4); ticks(a + .8, a + 2.0, 14, 70, -10, .03)
        for q, n in enumerate((67, 64, 60, 55)): tone(a + 2.0 + q * .16, .18, hz(n), .07, 'sq', .5, decay=6)
    elif kind == 'outro':
        kick(a + .6, .6)
        for q, n in enumerate((72, 76, 79, 84, 88)): blip(a + .8 + q * .09, n, .1, .07)
pk = max(1e-6, max(abs(x) for x in buf)); dr = 6.0; norm = math.tanh(dr)   # soft-clip drive: lowers the crest factor so export reaches -14 LUFS without clipping
s = array.array('h', (int(32000 * .9 * math.tanh(dr * x / pk) / norm) for x in buf))
w = wave.open(sys.argv[2], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(s.tobytes()); w.close()
