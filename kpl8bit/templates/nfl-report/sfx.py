"""Sound effects (no music) for templates/nfl-report, timed from data['scenes']. usage: python3 -I sfx.py data.json out.wav"""
import array, json, math, random, sys, wave
D = json.load(open(sys.argv[1])); SR = 44100; DUR = D['end']; N = int(SR * DUR); buf = array.array('f', bytes(4 * N)); rnd = random.Random(7)
hz = lambda n: 440 * 2 ** ((n - 69) / 12)
def tone(t0, dur, f0, vol, kind='sq', duty=.5, f1=None, decay=6.0):
    s0, n = int(t0 * SR), int(dur * SR); ph = 0.0; f1 = f0 if f1 is None else f1
    for k in range(n):
        i = s0 + k
        if not 0 <= i < N: continue
        f = f0 * (f1 / f0) ** (k / n); ph = (ph + f / SR) % 1
        v = (1 if ph < duty else -1) if kind == 'sq' else (4 * abs(ph - .5) - 1) if kind == 'tri' else rnd.uniform(-1, 1)
        buf[i] += v * vol * math.exp(-decay * k / SR) * min(1, (n - k) / 300)
blip = lambda t, n, d=.05, v=.1: (tone(t, d, hz(n), v, 'sq', .125, decay=22), tone(t, .006, 1, v * .8, 'noise', decay=300))   # bright pulse + click transient
def kick(t, v=.6): tone(t, .14, 180, v, 'tri', f1=45, decay=16); tone(t, .004, 1, v * .6, 'noise', decay=500)
def crash(t, v=.2, d=.7): tone(t, d * .6, 1, v, 'noise', decay=11)
def whoosh(t, v=.08): tone(t, .16, 500, v, 'sq', .125, f1=2600, decay=9); tone(t, .1, 1, v * .4, 'noise', decay=30)   # short bright swish
def coin(t, v=.12): blip(t, 83, .06, v); blip(t + .06, 88, .3, v)
def ticks(t0, t1, n, base=72, rise=12, v=.04):
    for i in range(n): u = i / n; blip(t0 + (t1 - t0) * (1 - (1 - u) ** (1 / 3)), base + int(rise * u), .03, v)
def whistle(t): tone(t, .35, 2900, .05, 'sq', .5, f1=3100, decay=2)
for name, a, b, kind, i in D['scenes']:
    if a > 0: whoosh(a - .2, .07)
    if kind == 'open':
        tone(0, 1.0, 300, .05, 'tri', f1=900, decay=1.5); whistle(.1); kick(.85, .8); crash(.85, .22, 1); kick(1.05, .7); crash(1.05, .15, .5)
        for q, n in enumerate((72, 76, 79, 84)): blip(1.4 + q * .08, n, .08, .08)
    elif kind == 'lead':
        tone(a + .05, .5, 400, .05, 'sq', .125, f1=1200, decay=4); ticks(a + .6, a + 2.0, 26, 64, 22, .04); coin(a + 2.0, .13)
        for j in range(3): blip(a + 2.0 + j * .15, 74 + 3 * j, .05, .06); tone(a + 2.2 + j * .15, .6, 200, .03, 'tri', f1=500, decay=3)
    elif kind in ('divh', 'powh'): kick(a + .2, .7); crash(a + .2, .15, .6); kick(a + .4, .6); blip(a + .4, 79, .1, .08)
    elif kind == 'div':
        for j in range(4): kick(a + .35 + j * .16, .25); blip(a + .4 + j * .16, 76 - 3 * j, .05, .06)
        coin(a + 1.2, .08)
        for j, r in enumerate(D['divisions'][i]['rows']):
            if r['streak'][:1] == 'W' and int(r['streak'][1:] or 0) >= 3:
                for q in range(14): tone(a + 1.2 + q * .07 + rnd.random() * .03, .02, 1, .03, 'noise', decay=80)
    elif kind == 'pow' and i == 0:
        tone(a, .4, 1200, .08, 'sq', .5, f1=150, decay=2); kick(a + .45, .9); crash(a + .45, .25, 1.0)
        for j in range(6): blip(a + 1.0 + j * .14, 72 + 2 * j, .05, .06)
        coin(a + 2.0, .12)
    elif kind == 'pow':
        n = 5 if i == 1 else 6
        for j in range(n): a2 = a + .3 + j * .16; whoosh(a2, .03); ticks(a2 + .3, a2 + 1.2, 8, 66 + j, 8, .025)
    elif kind == 'outro':
        kick(a + .5, .7); kick(a + .7, .6); crash(a + .7, .15, .6)
        for q, n in enumerate((72, 76, 79, 84, 88)): blip(a + 1.0 + q * .1, n, .12, .07)
pk = max(1e-6, max(abs(x) for x in buf)); s = array.array('h', (int(32000 * .9 * x / pk) for x in buf))
w = wave.open(sys.argv[2], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(s.tobytes()); w.close()
