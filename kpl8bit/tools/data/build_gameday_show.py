"""Gameday show = matchup intros that shrink into a game slate + league graphics (power, race, last year) + outro.
usage: python3 -I tools/data/build_gameday_show.py MATCHUP_DATA.json POWER_DATA.json OUT.json
  MATCHUP_DATA from build_matchup_promo.py, POWER_DATA from build_power.py (it is also read directly by the
  league-graphics segments, so pass the same file that sits in templates/league-graphics/).
Writes scenes (shared with sfx.py + music), segments (which page renders which frames) and the music arrangement."""
import json, sys
M, P, OUT = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]
FPS = 30; S = []; t = 0.0
def add(name, kind, d, i=0, page='gameday'): global t; S.append([name, round(t, 2), round(t + d, 2), kind, i, page]); t += d
add('open', 'open', 4.0)
for i in range(len(M['matchups'])): add(f'mi{i}', 'mi', 2.4, i)
add('slate', 'slate', 4.6)
for v in ('power', 'race', 'lastyear'): add(v, 'g', 6.0, 0, v)
add('outro', 'outro', 4.0)
seg = []
for name, a, b, kind, i, page in S:
    f0, f1 = round(a * FPS), round(b * FPS)
    s = dict(dir='.', page='index.html', data='', **{'from': f0, 'to': f1}) if page == 'gameday' else dict(dir='../league-graphics', page=f'index.html?v={page}&tall=1&dur={b - a:g}', data='', **{'from': f0, 'to': f1})
    if seg and seg[-1]['dir'] == s['dir'] and seg[-1]['page'] == s['page'] and seg[-1]['to'] == f0: seg[-1]['to'] = f1
    else: seg.append(s)
hits = [.62] + [s[1] + .65 for s in S if s[3] == 'mi'] + [s[1] + .1 for s in S if s[3] in ('slate', 'g')] + [S[-1][1] + .6]
D = dict(M, scenes=S, segments=seg, end=round(t, 2), power=dict(top=P['teams'][:3], through=P['through']),
         music=dict(bpm=96, grit=1.6, drums_on=.62, outro=S[-1][1], breaks=[], hits=hits, intro_filter=True))
D.pop('music_old', None)
json.dump(D, open(OUT, 'w'), indent=1)
print(f'show {t:.1f}s:', ' '.join(f'{s[0]}@{s[1]}' for s in S)); print('segments:', [(s['page'], s['from'], s['to']) for s in seg])
