"""Live KPL scoreboard video data -> templates/scoreboard.
usage: python3 -I tools/data/build_scoreboard.py FANTASY.json NFL.json OUT.json [--season LEAGUE_THIS.json]
  FANTASY/NFL: kplhq.kplredzone.workers.dev/api/fantasy and /api/nfl (same moment).
  --season: ESPN league file (mMatchupScore) for this season; used only to say whether the top score is a season high.
Scoreboard (6 matchups, live score, who leads, ESPN win %, players left), top 5 performers, top team score, lowest score."""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kplteams import team_cols
A = sys.argv; F, N, OUT = json.load(open(A[1])), json.load(open(A[2])), A[3]
SEASON = json.load(open(A[A.index('--season') + 1])) if '--season' in A else None
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
state, clock = {}, {}
for e in N['events']:
    for c in e['competitions'][0]['competitors']:
        state[c['team']['abbreviation']] = e['status']['type']['state']; clock[c['team']['abbreviation']] = e['status']['type'].get('shortDetail', '')
stand = {s['teamId']: s for s in F['standings']}
short = lambda n: (n.split()[0][0] + '. ' + ' '.join(n.split()[1:])).upper() if len(n.split()) > 1 and not n.endswith('D/ST') else n.upper()
def side(t):
    tid = t['teamId']; st = [p for p in t['players'] if p['started']]; r = stand[tid]['record']
    left = [p for p in st if state.get(p['proTeam']) == 'pre']; live = [p for p in st if state.get(p['proTeam']) == 'in']
    return dict(id=tid, name=t['teamName'].strip().upper(), logo=f'assets/logos/teams/{tid}.png', score=round(t['score'], 2), proj=round(t['totalProjectedPoints'], 1),
                win=round(100 * (t.get('winProbability') or 0)), rec=f"{r['wins']}-{r['losses']}", left=len(left), playing=len(live),
                leftNames=[short(p['name']) for p in left], **{k: v for k, v in team_cols(tid).items() if k in ('c1', 'c2', 'dark', 'deep')})
M, players = [], []
for m in F['matchups']:
    a, b = side(m['home']), side(m['away']); M.append(dict(a=a, b=b, margin=round(abs(a['score'] - b['score']), 2), lead=a['id'] if a['score'] >= b['score'] else b['id']))
    for t in (m['home'], m['away']):
        for p in t['players']:
            if p['started']: players.append(dict(id=p['playerId'], name=short(p['name']), full=p['name'].upper(), pos=p['position'], nfl=p['proTeam'], pts=round(p['points'], 1),
                                                 team=t['teamName'].strip().upper(), teamId=t['teamId'], status=state.get(p['proTeam'], 'post'), **{k: v for k, v in team_cols(t['teamId']).items() if k in ('c1',)}))
players.sort(key=lambda p: -p['pts']); top = players[:5]
for p in top:
    p['sprite'] = f"assets/players/{p['id']}_hero.png" if os.path.exists(os.path.join(KIT, f"assets/players/{p['id']}_hero.png")) else None
    if not p['sprite']: print('MISSING SPRITE', p['id'], p['full'])
sides = [s for m in M for s in (m['a'], m['b'])]
hi, lo = max(sides, key=lambda s: s['score']), min(sides, key=lambda s: s['score'])
opp = lambda s: next((m['b'] if m['a']['id'] == s['id'] else m['a']) for m in M if s['id'] in (m['a']['id'], m['b']['id']))
seasonHigh = None
if SEASON:
    prev = [x[k]['totalPoints'] for x in SEASON['schedule'] if x['matchupPeriodId'] < F['matchupPeriod'] for k in ('home', 'away') if k in x]
    seasonHigh = dict(prev=max(prev), isHigh=hi['score'] > max(prev))
M.sort(key=lambda m: -max(m['a']['score'], m['b']['score']))
games_left = [e['shortName'] + ' · ' + e['status']['type'].get('shortDetail', '') for e in sorted(N['events'], key=lambda e: e['date']) if e['status']['type']['state'] == 'pre']
t = datetime.datetime.fromisoformat(F['meta']['fetchedAt'].replace('Z', '+00:00')) - datetime.timedelta(hours=5)
asof = f"AS OF {'MON TUE WED THU FRI SAT SUN'.split()[t.weekday()]} {t.strftime('%-I:%M %p').upper()} ET"
S, tt = [], 0.0
def add(k, d): global tt; S.append([k, round(tt, 2), round(tt + d, 2), k, 0]); tt += d
add('open', 3.0); add('board', 7.5); add('perf', 6.5); add('high', 3.6); add('low', 3.6); add('outro', 3.0)
D = dict(week=F['matchupPeriod'], asof=asof, fetched=F['meta']['fetchedAt'], matchups=M, top=top, high=dict(hi, opp=opp(hi)['name'], oppScore=opp(hi)['score'], season=seasonHigh),
         low=dict(lo, opp=opp(lo)['name'], oppScore=opp(lo)['score']), gamesLeft=games_left, scenes=S, end=round(tt, 2))
json.dump(D, open(OUT, 'w'), indent=1)
print(f'scoreboard week {D["week"]} {asof}, {tt:.1f}s -> {OUT}')
for m in M: print(f"  {m['a']['name']:24} {m['a']['score']:7.2f} ({m['a']['left']} left)  {m['b']['name']:24} {m['b']['score']:7.2f} ({m['b']['left']} left)")
print('  top:', [(p['name'], p['pts'], p['team']) for p in top]); print('  high:', hi['name'], hi['score'], seasonHigh); print('  low:', lo['name'], lo['score'], lo['leftNames']); print('  games left:', games_left)
