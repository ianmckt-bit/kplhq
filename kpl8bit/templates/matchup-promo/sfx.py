"""Crisp sound effects for templates/matchup-promo, timed from data['scenes'] (music.py adds the gritty beat under them).
usage: python3 -I sfx.py data.json out.wav"""
import array, json, math, random, sys, wave
D = json.load(open(sys.argv[1])); SR = 44100; N = int(SR * D['end']); buf = array.array('f', bytes(4 * N)); rnd = random.Random(12)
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
def swish(t, v=.07): tone(t, .16, 500, v, 'sq', .125, f1=2600, decay=9); tone(t, .1, 1, v * .4, 'noise', decay=30)
def slam(t, v=.6): kick(t, v); crash(t, v * .3); tone(t, .08, 1200, v * .15, 'sq', .5, f1=300, decay=30)
def coin(t, v=.1): blip(t, 83, .06, v); blip(t + .06, 88, .25, v)
def ticks(t0, t1, n, base=72, rise=12, v=.035):
    for i in range(n): u = i / n; blip(t0 + (t1 - t0) * (1 - (1 - u) ** (1 / 3)), base + int(rise * u), .025, v)
def glitch(t, v=.05):
    for q in range(6): tone(t + q * .03, .02, rnd.choice((300, 900, 2400)), v, 'sq', .5, decay=40)
for name, a, b, kind, i in D['scenes']:
    if a > 0: swish(a - .18)
    if kind == 'open':
        tone(.15, .45, 1600, .07, 'sq', .5, f1=200, decay=3); slam(.62, .85)
        slam(1.0, .6); blip(1.0, 74, .08, .08); slam(1.3, .55); blip(1.3, 79, .08, .08)
        for j in range(12): blip(2.0 + j * .09, 64 + (j * 5) % 24, .04, .05)
        coin(3.1, .09); glitch(b - .35)
    elif kind == 'm':
        m = D['matchups'][i]
        slam(a + .35, .55); slam(a + .55, .55); blip(a + .6, 70, .05, .06); blip(a + .8, 75, .05, .06)
        slam(a + .95, .9); tone(a + .95, .5, 90, .2, 'tri', f1=40, decay=5)
        ticks(a + 1.2, a + 2.3, 18, 62, 20)
        tone(a + 1.7, 1.0, 220, .05, 'sq', .25, f1=440 + 4 * max(m['a']['win'], m['b']['win']), decay=2); coin(a + 2.7, .09)
        for j in range(2): blip(a + 2.4 + j * .1, 84, .04, .06); swish(a + 2.6 + j * .2, .04)
        if m['tag'] == 'COIN FLIP':
            for q in range(6): blip(a + 3.0 + q * .25, 91 if q % 2 else 86, .05, .07)
        elif m['tag']:
            tone(a + 3.0, .5, 300, .07, 'tri', f1=900, decay=3)
            for q in range(14): tone(a + 3.1 + q * .06 + rnd.random() * .02, .02, 1, .03, 'noise', decay=80)
        glitch(b - .32)
    elif kind == 'outro':
        slam(a + .6, .8)
        for q, n in enumerate((72, 76, 79, 84, 88)): blip(a + 1.0 + q * .09, n, .1, .08)
        coin(a + 1.5, .08)
pk = max(1e-6, max(abs(x) for x in buf)); s = array.array('h', (int(32000 * .9 * x / pk) for x in buf))
w = wave.open(sys.argv[2], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(s.tobytes()); w.close()
