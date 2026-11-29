"""Build data.json for templates/matchup-promo (KPL weekly matchup promo, every matchup in its two teams' colours).
usage: python3 -I tools/data/build_matchup_promo.py FANTASY.json NFL.json OUT.json [--order close|feed]
  FANTASY.json = kplhq.kplredzone.workers.dev/api/fantasy, NFL.json = /api/nfl (same week).
Team logos + colours come from assets/logos/teams/ (current ESPN team logos, built by tools/team_logos.py).
Per team: record, seed, projection, live score, win probability, a TO WATCH player (top projection whose NFL game
has not started) and a SO FAR player (top scorer whose game has started). Every number comes from the feeds."""
import colorsys, datetime, json, os, sys
FA, NF, OUT = sys.argv[1:4]; ORDER = sys.argv[sys.argv.index('--order') + 1] if '--order' in sys.argv else 'close'
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
F, N = json.load(open(FA)), json.load(open(NF)); LOGO = json.load(open(os.path.join(KIT, 'assets/logos/logos.json')))['slots']
TCOL = json.load(open(os.path.join(KIT, 'assets/logos/teams/colors.json')))
# ---------- colour helpers ----------
hx = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)); hs = lambda c: '#' + ''.join(f'{round(max(0, min(1, v)) * 255):02x}' for v in c)
hls = lambda c: colorsys.rgb_to_hls(*c)
def lum(c):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = map(f, c); return .2126 * r + .7152 * g + .0722 * b
def bright(c, target):
    h, l, s = hls(c); k = 0
    while lum(colorsys.hls_to_rgb(h, l, s)) < target and k < 60: l = min(1, l + .02); k += 1
    return colorsys.hls_to_rgb(h, l, s)
mix = lambda a, b, k: tuple(x + (y - x) * k for x, y in zip(a, b))
def team_cols(tid):
    """from assets/logos/teams/colors.json (sampled from the current ESPN team logos by tools/team_logos.py):
    primary = first chromatic colour (else steel grey for monochrome logos), secondary = next distinct colour"""
    e = TCOL[tid]; cs = [hx(c) for c in e['cols'] + ([e['pop']] if e.get('pop') else [])]
    chrom = [c for c in cs if hls(c)[2] > .25 and hls(c)[1] > .08]
    p = chrom[0] if chrom else max(cs, key=lambda c: hls(c)[1])
    rest = [c for c in cs if c != p and sum(abs(x - y) for x, y in zip(c, p)) > .35]
    s2 = rest[0] if rest else mix(p, (1, 1, 1), .6)
    acc = bright(p, .20) if lum(p) < .20 else p; acc2 = bright(s2, .24) if lum(s2) < .24 else s2
    if sum(abs(x - y) for x, y in zip(acc, acc2)) < .3: acc2 = (1, 1, 1)
    dark = mix(p, (0, 0, 0), .5)
    return dict(c1=hs(acc), c2=hs(acc2), dark=hs(dark), deep=hs(mix(dark, (0, 0, 0), .6)), mono=not chrom)
# ---------- NFL game status per pro team ----------
status = {}
for e in N['events']:
    st = e['status']['type']['state']                                                    # pre / in / post
    for c in e['competitions'][0]['competitors']: status[c['team']['abbreviation']] = st
pre = sorted(e['date'] for e in N['events'] if e['status']['type']['state'] == 'pre')
# ---------- matchups ----------
stand = {s['teamId']: s for s in F['standings']}
fetched = F['meta']['fetchedAt']; t = datetime.datetime.fromisoformat(fetched.replace('Z', '+00:00')) - datetime.timedelta(hours=5)   # ET (EST in Nov)
day = 'MON TUE WED THU FRI SAT SUN'.split()[t.weekday()]
asof = f"AS OF {day} {t.strftime('%-I:%M %p').upper()} ET"
short = lambda n: (n.split()[0][0] + '. ' + ' '.join(n.split()[1:])).upper() if len(n.split()) > 1 else n.upper()
def side(tm):
    tid = tm['teamId']; s = stand[tid]; lg = LOGO[tid]['logo']; r = s['record']
    st = [p for p in tm['players'] if p['started']]
    todo = sorted([p for p in st if status.get(p['proTeam']) == 'pre'], key=lambda p: -p['projection'])
    done = sorted([p for p in st if status.get(p['proTeam']) in ('in', 'post')], key=lambda p: -p['points'])
    w = todo[0] if todo else None; so = done[0] if done and done[0]['points'] > 0 else None
    return dict(id=tid, name=tm['teamName'].strip().upper(), logo=lg, logoImg=f'assets/logos/teams/{tid}.png', rec=f"{r['wins']}-{r['losses']}" + (f"-{r['ties']}" if r['ties'] else ''), seed=s['standing'],
                proj=round(tm['totalProjectedPoints'], 1), live=round(tm['score'], 1), win=round(100 * (tm.get('winProbability') or 0)),
                left=len(todo), played=len(done),
                watch=dict(id=w['playerId'], name=short(w['name']), pos=w['position'], nfl=w['proTeam'], proj=round(w['projection'], 1)) if w else None,
                sofar=dict(name=short(so['name']), pos=so['position'], pts=round(so['points'], 1)) if so else None, **team_cols(tid))
M = []
for m in F['matchups']:
    a, b = side(m['home']), side(m['away'])
    ha, hb = hls(hx(a['c1'])), hls(hx(b['c1']))
    clash = (a['mono'] and b['mono']) or (not a['mono'] and not b['mono'] and min(abs(ha[0] - hb[0]), 1 - abs(ha[0] - hb[0])) < .07)
    if clash:                                                                           # same colour family: the duller side leads with its secondary
        d_ = a if ha[2] < hb[2] else b; d_['c1'], d_['c2'] = d_['c2'], d_['c1']; d_['clash'] = True
    fav = a if a['win'] >= b['win'] else b; gap = abs(a['win'] - b['win'])
    M.append(dict(a=a, b=b, fav=fav['id'], gap=gap, tag='COIN FLIP' if gap <= 10 else 'HEAVY FAVORITE' if gap >= 40 else '', liveLead=round(abs(a['live'] - b['live']), 1)))
if ORDER == 'close': M.sort(key=lambda m: -m['gap'])                                    # biggest favourite first, the closest game closes the show
M[-1]['kicker'] = 'GAME OF THE WEEK' if ORDER == 'close' else ''
for i, m in enumerate(M): m['kicker'] = m.get('kicker') or f'MATCHUP {i + 1} OF {len(M)}'
missing = [p['watch']['id'] for m in M for p in (m['a'], m['b']) if p['watch'] and not os.path.exists(os.path.join(KIT, f"assets/players/{p['watch']['id']}_hero.png"))]
# ---------- timeline (page, sfx and music all read it) ----------
S, tt = [], 0.0
def add(k, d, i=0): global tt; S.append([k + (str(i) if k == 'm' else ''), round(tt, 2), round(tt + d, 2), k, i]); tt += d
add('open', 4.5)
for i in range(len(M)): add('m', 6.0, i)
add('outro', 4.5)
kick = None
if pre: k = datetime.datetime.fromisoformat(pre[0].replace('Z', '+00:00')) - datetime.timedelta(hours=5); kick = f"NEXT KICKOFF {'MON TUE WED THU FRI SAT SUN'.split()[k.weekday()]} {k.strftime('%-I:%M %p').upper()} ET"
music = dict(bpm=96, grit=1.6, drums_on=.62, outro=S[-1][1], breaks=[], hits=[.62] + [s[1] + .95 for s in S if s[3] == 'm'] + [S[-1][1] + .6], intro_filter=True)
D = dict(week=F['matchupPeriod'], season=F['season'], league=F['leagueName'].upper(), fetched=fetched, asof=asof, kickoff=kick, matchups=M, scenes=S, end=round(tt, 2), music=music)
json.dump(D, open(OUT, 'w'), indent=1)
print(f'wrote {OUT}: week {D["week"]}, {len(M)} matchups, {tt:.1f}s, {asof}; {kick}')
for m in M: print(f"  {m['kicker']:18} {m['a']['name']:24} {m['a']['win']:3}% {m['a']['c1']}/{m['a']['c2']}  vs  {m['b']['name']:24} {m['b']['win']:3}% {m['b']['c1']}/{m['b']['c2']}  {m['tag']}")
if missing: print('MISSING SPRITES (fetch + pixelate):', ' '.join(missing))
