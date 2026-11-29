"""Crisp sound effects for templates/gameday-show, timed from data['scenes'] (music.py adds the N64 beat under them).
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
def swish(t, v=.07, up=True): tone(t, .16, 500 if up else 2600, v, 'sq', .125, f1=2600 if up else 400, decay=9); tone(t, .1, 1, v * .4, 'noise', decay=30)
def slam(t, v=.6): kick(t, v); crash(t, v * .3); tone(t, .08, 1200, v * .15, 'sq', .5, f1=300, decay=30)
def coin(t, v=.1): blip(t, 83, .06, v); blip(t + .06, 88, .25, v)
def glitch(t, v=.05):
    for q in range(6): tone(t + q * .03, .02, rnd.choice((300, 900, 2400)), v, 'sq', .5, decay=40)
for name, a, b, kind, i, page in D['scenes']:
    if kind == 'open':
        tone(.1, .5, 1600, .07, 'sq', .5, f1=200, decay=3); slam(.62, .85); slam(1.0, .6); blip(1.0, 74, .08, .08); slam(1.3, .55); blip(1.3, 79, .08, .08); glitch(b - .35)
    elif kind == 'mi':
        m = D['matchups'][i]; swish(a - .05, .06)
        slam(a + .28, .5); slam(a + .43, .5); blip(a + .5, 72, .04, .05); blip(a + .6, 76, .04, .05)
        slam(a + .62, .85); tone(a + .62, .4, 90, .18, 'tri', f1=40, decay=6)
        tone(a + .85, .6, 220, .05, 'sq', .25, f1=440 + 4 * max(m['a']['win'], m['b']['win']), decay=3)
        swish(a + 1.65, .05, up=False); kick(a + 2.28, .35); blip(a + 2.3, 84, .04, .06)
    elif kind == 'slate':
        slam(a + .1, .6); coin(a + .4, .1)
        for q, n in enumerate((72, 76, 79, 84)): blip(a + .7 + q * .08, n, .08, .07)
        if any(m['tag'] == 'COIN FLIP' for m in D['matchups']):
            for q in range(6): blip(a + 1.3 + q * .25, 91 if q % 2 else 86, .04, .05)
        glitch(b - .3)
    elif kind == 'g':
        tone(a, .3, 1400, .07, 'sq', .5, f1=300, decay=6); kick(a + .02, .5)
        if page == 'power':
            for j in range(12): blip(a + .5 + j * .07, 60 + j, .04, .05)
            coin(a + 2.3, .08)
        elif page == 'race':
            tone(a + .3, 2.1, 200, .05, 'sq', .25, f1=800, decay=.5)
            for j, n in enumerate((79, 74)): blip(a + 2.6 + j * .15, n, .08, .08)
        else:
            for j in range(12): blip(a + .3 + j * .06, 76 - j, .04, .04)
            tone(a + 1.2, 1.2, 300, .05, 'tri', f1=700, decay=1); coin(a + 2.6, .09)
        glitch(b - .3)
    elif kind == 'outro':
        slam(a + .6, .8)
        for q, n in enumerate((72, 76, 79, 84, 88)): blip(a + 1.0 + q * .09, n, .1, .08)
        coin(a + 1.5, .08)
pk = max(1e-6, max(abs(x) for x in buf)); s = array.array('h', (int(32000 * .9 * x / pk) for x in buf))
w = wave.open(sys.argv[2], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(s.tobytes()); w.close()
