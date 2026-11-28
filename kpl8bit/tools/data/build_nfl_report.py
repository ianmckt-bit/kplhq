"""Build data.json for templates/nfl-report (8-bit Gridiron: NFL-only series, no league branding).
usage: python3 -I tools/data/build_nfl_report.py RAWDIR WEEK OUT.json [--top 12]
RAWDIR comes from tools/data/fetch_nfl.sh. Every number is read from ESPN; nothing is typed in.
Each slide gets a palette derived from a featured team's ESPN colours (leader's team, division leader, power #).
"""
import colorsys, json, os, sys

RAW, WEEK, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
TOP = int(sys.argv[sys.argv.index('--top') + 1]) if '--top' in sys.argv else 12
J = lambda f: json.load(open(os.path.join(RAW, f)))
SB, ST, LD, FP, TM = J('scoreboard.json'), J('standings.json'), J('leaders.json'), J('fpi.json'), J('teams.json')
FETCHED = open(os.path.join(RAW, 'fetched_at.txt')).read().strip()

# ---------- team colours -> slide palettes ----------
TEAMS = {}
for t in TM['sports'][0]['leagues'][0]['teams']:
    t = t['team']; TEAMS[t['abbreviation']] = dict(abbr=t['abbreviation'], name=t['displayName'].upper(), nick=t['name'].upper(),
                                                     c1='#' + t.get('color', '333333'), c2='#' + t.get('alternateColor', 'ffffff'))
hx = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
hs = lambda c: '#' + ''.join(f'{round(max(0, min(1, v)) * 255):02x}' for v in c)
def lum(c):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = map(f, c); return .2126 * r + .7152 * g + .0722 * b
mix = lambda a, b, k: tuple(x + (y - x) * k for x, y in zip(a, b))
def bright(c, target=.32):
    """lighten keeping hue until relative luminance >= target (grey/black stays white-ish)"""
    h, l, s = colorsys.rgb_to_hls(*c); k = 0
    while lum(colorsys.hls_to_rgb(h, l, s)) < target and k < 60: l = min(1, l + .02); k += 1
    return colorsys.hls_to_rgb(h, l, s)
def sat(c): return colorsys.rgb_to_hls(*c)[2] * (1 - abs(colorsys.rgb_to_hls(*c)[1] - .5) * 2)
def palette(abbr):
    T = TEAMS[abbr]; p, a = hx(T['c1']), hx(T['c2']); K = (0, 0, 0); Wh = (1, 1, 1)
    # base colour = the more saturated of the two, unless it is near-black
    base = p if (sat(p) >= sat(a) * .6 and lum(p) > .01) or lum(a) < .01 or sat(a) < .08 else a
    other = a if base is p else p
    acc = bright(base, .30) if lum(base) < .30 else base
    acc2 = bright(other, .30) if sat(other) > .12 else (1, 1, 1)
    if sum(abs(x - y) for x, y in zip(acc, acc2)) < .35: acc2 = (1, 1, 1)
    dark = mix(base, K, .55) if lum(base) > .05 else mix(bright(base, .06), K, .3)
    return {'--bg': hs(mix(dark, K, .72)), '--bg2': hs(mix(dark, K, .5)), '--panel-a': hs(mix(base, K, .25) if lum(base) > .02 else mix(bright(base, .05), K, .1)),
            '--panel-b': hs(mix(dark, K, .45)), '--edge': hs(acc2 if acc2 != (1, 1, 1) else mix(acc, Wh, .55)), '--bar': hs(acc), '--bye': hs(mix(dark, K, .3)),
            '--grid': 'rgba(255,255,255,.09)', '--art': hs(mix(base, K, .1)), '--best': hs(acc2), '--text': '#ffffff', '--muted': hs(mix(Wh, acc, .25)),
            '--accent': hs(acc), '--accent2': hs(acc2), '--hot': hs(acc), '--shade': hs(mix(dark, K, .2)), '--good': '#35f377', '--drop': hs(mix(dark, K, .55)),
            'c1': T['c1'], 'c2': T['c2']}

# ---------- as-of stamp ----------
ev = SB['events']; fin = [e for e in ev if e['status']['type']['completed']]
mo = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
fy, fm, fd = FETCHED[:10].split('-'); asof_date = f'{mo[int(fm) - 1]} {int(fd)}'
done = len(fin) == len(ev)
asof = f'THROUGH WEEK {WEEK}' if done else f'AS OF {asof_date} · WEEK {WEEK}: {len(fin)} OF {len(ev)} GAMES FINAL'
tag = f'THROUGH WEEK {WEEK}' if done else f'WEEK {WEEK} · AS OF {asof_date}'

# ---------- stat leaders ----------
CATS = [('passingYards', 'PASSING YARDS', 'PASS YDS'), ('passingTouchdowns', 'PASSING TDS', 'PASS TD'), ('rushingYards', 'RUSHING YARDS', 'RUSH YDS'),
        ('receivingYards', 'RECEIVING YARDS', 'REC YDS'), ('sacks', 'SACKS', 'SACKS'), ('interceptions', 'INTERCEPTIONS', 'INT')]
cats = {c['name']: c for c in LD['leaders']['categories']}
leaders = []
for key, label, short in CATS:
    L = cats[key]['leaders']; top = L[0]; v0 = top['value']
    def row(x):
        tm = x['teams'][0]['abbreviation'] if x.get('teams') else x['team']['abbreviation']
        rank = 1 + sum(1 for y in L if y['value'] > x['value'])
        tied = sum(1 for y in L if y['value'] == x['value']) > 1
        return dict(name=x['athlete']['displayName'].upper(), short=x['athlete']['shortName'].upper(), team=tm, value=x['value'], disp=x['displayValue'],
                    rank=('T-' if tied else '') + str(rank), c1=TEAMS[tm]['c1'], c2=TEAMS[tm]['c2'], acc=palette(tm)['--accent'])
    a = top['athlete']; r0 = row(top); tm = r0['team']
    sprite = f"assets/players/{a['id']}_hero.png"
    if not os.path.exists(os.path.join(os.path.dirname(__file__), '..', '..', sprite)): print('WARN missing sprite', sprite); sprite = None
    leaders.append(dict(cat=key, label=label, short=short, id=a['id'], name=r0['name'], first=a['firstName'].upper(), last=a['lastName'].upper(),
                        pos=a['position']['abbreviation'], jersey=a.get('jersey', ''), team=tm, teamName=TEAMS[tm]['name'], value=v0, disp=top['displayValue'],
                        rank=r0['rank'], sprite=sprite, runners=[row(x) for x in L[1:4]], pal=palette(tm)))
    if r0['rank'].startswith('T'): print('NOTE tie at the top of', key)

# ---------- division standings ----------
STAT = lambda e, n: next((s for s in e['stats'] if s['name'] == n), {})
divisions = []
for conf in ST['children']:
    for dv in conf['children']:
        rows = []
        for e in dv['standings']['entries']:
            ab = e['team']['abbreviation']
            g = lambda n, k='displayValue': STAT(e, n).get(k)
            rows.append(dict(team=ab, name=TEAMS[ab]['name'], nick=TEAMS[ab]['nick'], w=int(g('wins', 'value')), l=int(g('losses', 'value')), t=int(g('ties', 'value') or 0),
                             pct=g('winPercent'), diff=int(g('pointDifferential', 'value')), streak=g('streak') or '-', div=g('divisionRecord') or '-',
                             seed=int(g('playoffSeed', 'value') or 99), c1=TEAMS[ab]['c1'], c2=TEAMS[ab]['c2'], acc=palette(ab)['--accent']))
        rows.sort(key=lambda r: (-(r['w'] + .5 * r['t']) / max(1, r['w'] + r['l'] + r['t']), r['seed']))
        lead = rows[0]; gb = lambda r: ((lead['w'] - r['w']) + (r['l'] - lead['l'])) / 2
        for r in rows: r['gb'] = gb(r)
        divisions.append(dict(name=dv['name'].upper(), conf=conf['abbreviation'], rows=rows, leadBy=rows[1]['gb'], pal=palette(lead['team'])))

# ---------- power rankings (ESPN FPI) ----------
fl = FP['categories'][0]['names']; pl = FP['categories'][1]['names']
pw = []
for t in FP['teams']:
    ab = t['team']['abbreviation']; c = {x['name']: x for x in t['categories']}
    f = dict(zip(fl, c['fpi']['values'])); p = dict(zip(pl, c['projections']['values']))
    pw.append(dict(team=ab, name=TEAMS[ab]['name'], fpi=round(f['fpi'], 1), fpiRaw=f['fpi'], rank=int(f['fpirank']), w=int(f['numwins']), l=int(f['numlosses']), t=int(f['numties']),
                   off=round(f['epaoffense'], 1), dfn=round(f['epadefense'], 1), projW=round(p['projectedw'], 1), projL=round(p['projectedl'], 1),
                   playoffs=p['probmakeplayoffs'], sb=p['probwintitle'], c1=TEAMS[ab]['c1'], c2=TEAMS[ab]['c2'], acc=palette(ab)['--accent']))
pw.sort(key=lambda r: r['rank'])
assert [r['rank'] for r in pw[:TOP]] == list(range(1, TOP + 1)), 'FPI ranks not 1..N'
fpi_upd = FP.get('lastUpdated', '')[:10].split('-'); fpi_asof = f'{mo[int(fpi_upd[1]) - 1]} {int(fpi_upd[2])}' if len(fpi_upd) == 3 else asof_date
# record cross-check: FPI W-L vs standings
st_rec = {r['team']: (r['w'], r['l']) for d in divisions for r in d['rows']}
stale = [r['team'] for r in pw if st_rec.get(r['team']) != (r['w'], r['l'])]
if stale: print('NOTE FPI record differs from standings for', stale, '(FPI updated', FP.get('lastUpdated'), ') -> showing standings record')
for r in pw: r['w'], r['l'] = st_rec.get(r['team'], (r['w'], r['l']))
power = dict(top=pw[:TOP], asof=f'ESPN FPI · UPDATED {fpi_asof}', pal1=palette(pw[0]['team']), pal2=palette(pw[1]['team']), pal3=palette(pw[6]['team']) if TOP >= 7 else None)

# ---------- timeline (shared by page + sfx) ----------
S, t = [], 0.0
def add(kind, dur, i=0): global t; S.append([kind + (str(i) if kind in ('lead', 'div', 'pow') else ''), round(t, 2), round(t + dur, 2), kind, i]); t += dur
add('open', 3.6)
for i in range(len(leaders)): add('lead', 4.8, i)
add('divh', 1.8)
for i in range(len(divisions)): add('div', 3.8, i)
add('powh', 1.8)
add('pow', 4.6, 0); add('pow', 5.2, 1)
if TOP >= 7: add('pow', 5.2, 2)
add('outro', 4.0)

NEUTRAL = {'--bg': '#04091c', '--bg2': '#0b1a3e', '--panel-a': '#13306e', '--panel-b': '#0b1a3e', '--edge': '#ffffff', '--bar': '#d50a0a', '--bye': '#0b1a3e', '--grid': 'rgba(255,255,255,.09)',
           '--art': '#13306e', '--best': '#ffd23a', '--text': '#ffffff', '--muted': '#c9d3e8', '--accent': '#ffd23a', '--accent2': '#ff3b3b', '--hot': '#ff3b3b', '--shade': '#7a0010',
           '--good': '#35f377', '--drop': '#081129', 'c1': '#13306e', 'c2': '#d50a0a'}
D = dict(series='8-BIT GRIDIRON', episode=f'WEEK {WEEK} REPORT', week=WEEK, season=int(fy), asof=asof, tag=tag, final=done, fetched=FETCHED,
         neutral=NEUTRAL, leaders=leaders, divisions=divisions, power=power, scenes=S, end=round(t, 2))
json.dump(D, open(OUT, 'w'), indent=1)
print(f'wrote {OUT}: {len(leaders)} leaders, {len(divisions)} divisions, top {TOP} power, {t:.1f}s; {asof}')
for L in leaders: print(f"  {L['label']:16} {L['name']:22} {L['team']:4} {L['disp']:>6}  pal {L['pal']['--accent']} / {L['pal']['--accent2']}")
for d in divisions: print(f"  {d['name']:10} " + '  '.join(f"{r['team']} {r['w']}-{r['l']}{'-'+str(r['t']) if r['t'] else ''}" for r in d['rows']))
print('  FPI', ' '.join(f"{r['rank']}.{r['team']} {r['fpi']}" for r in pw[:TOP]))
