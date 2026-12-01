"""Fun-fact holo card (still graphic) -> data.json for templates/funfact-card.
usage: python3 -I tools/data/build_funfact_card.py PLAYER_ID SUMMARY.json GAMELOG.json FANTASY.json OUT.json [--last 5]
  SUMMARY: site.web.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=<EVENT>
  GAMELOG: site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/<ID>/gamelog?season=<Y>
  FANTASY: kplhq.kplredzone.workers.dev/api/fantasy (KPL team + fantasy points)
Fact checked here: the player's catch on the final snap of the 1st half vs his best receiving game in the last N games.
Fantasy points are re-derived from the box score with KPL rules (1/rec, 0.1/yd, 6/TD, +3 at 100 yds, +7 at 200 replaces it) and compared with ESPN."""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kplteams import team_cols
A = sys.argv; PID, SUM, GL, FA, OUT = A[1], *[json.load(open(p)) for p in A[2:5]], A[5]
NLAST = int(A[A.index('--last') + 1]) if '--last' in A else 5
comp = SUM['header']['competitions'][0]; st = comp['status']['type']
score = {c['team']['abbreviation']: c['score'] for c in comp['competitors']}
# ---------- box score line ----------
line, team, jersey, name = {}, None, '', ''
for tm in SUM['boxscore']['players']:
    for cat in tm['statistics']:
        for a in cat['athletes']:
            if a['athlete']['id'] == PID:
                line[cat['name']] = dict(zip(cat['labels'], a['stats'])); team = tm['team']['abbreviation']; jersey = a['athlete'].get('jersey', ''); name = a['athlete']['displayName']
rec = line.get('receiving', {}); rec_n, rec_y, rec_td = int(rec.get('REC', 0)), int(rec.get('YDS', 0)), int(rec.get('TD', 0))
# ---------- the play: last snap of the 1st half ----------
q2 = [p for d in SUM['drives']['previous'] for p in d.get('plays', []) if p.get('period', {}).get('number') == 2]
snaps = [p for p in q2 if p.get('type', {}).get('text') not in ('End Period', 'End of Half', 'Timeout', 'Two-minute warning')]
last = snaps[-1] if snaps else None
play = None
if last and name.split()[-1] in last.get('text', ''):
    play = dict(yds=int(last.get('statYardage', 0)), clock=last['clock']['displayValue'], text=last['text'])
# ---------- last N games before this one ----------
ev = GL.get('events', {}); names = GL['names']; rows = []
for stype in GL.get('seasonTypes', []):
    for cat in stype.get('categories', []):
        for e in cat.get('events', []):
            x = ev.get(e['eventId'], {})
            if e['eventId'] == SUM['header']['id']: continue
            v = dict(zip(names, e['stats'])); rows.append(dict(date=x.get('gameDate', '')[:10], week=x.get('week'), opp=x.get('opponent', {}).get('abbreviation'), at=x.get('atVs'), yds=int(v.get('receivingYards', 0) or 0), rec=int(v.get('receptions', 0) or 0)))
rows.sort(key=lambda r: r['date']); lastN = rows[-NLAST:]; best = max(r['yds'] for r in lastN); seasonBest = max(r['yds'] for r in rows)
fact_true = bool(play) and play['yds'] > best
# ---------- fantasy ----------
kpl = None
for m in FA['matchups']:
    for k in ('home', 'away'):
        for p in m[k]['players']:
            if p['playerId'] == PID: kpl = dict(teamId=m[k]['teamId'], team=m[k]['teamName'].strip().upper(), pts=round(p['points'], 2), started=p['started'], teamScore=round(m[k]['score'], 2))
parts = [['RECEPTIONS', rec_n * 1.0], ['REC YARDS', round(rec_y * .1, 1)]]
if rec_td: parts.append(['REC TD', rec_td * 6.0])
if rec_y >= 200: parts.append(['200-YD BONUS', 7.0])
elif rec_y >= 100: parts.append(['100-YD BONUS', 3.0])
calc = round(sum(p[1] for p in parts), 1)
if kpl and abs(calc - kpl['pts']) > .05: print(f'WARN breakdown {calc} != ESPN {kpl["pts"]} (rushing/fumbles/2pt not modelled)')
t = datetime.datetime.fromisoformat(FA['meta']['fetchedAt'].replace('Z', '+00:00')) - datetime.timedelta(hours=5)
asof = f"AS OF {'MON TUE WED THU FRI SAT SUN'.split()[t.weekday()]} {t.strftime('%-I:%M %p').upper()} ET"
opp = next(k for k in score if k != team)
D = dict(id=PID, name=name.upper(), first=name.split()[0].upper(), last=' '.join(name.split()[1:]).upper(), pos='WR', team=team, jersey=jersey, opp=opp, score=score,
         status=st.get('shortDetail', '').upper(), live=st.get('state') == 'in', week=FA['matchupPeriod'], line=dict(rec=rec_n, yds=rec_y, avg=rec.get('AVG'), td=rec_td, long=int(rec.get('LONG', 0)), tgt=int(rec.get('TGTS', 0))),
         play=play, lastN=lastN, best=best, seasonBestBefore=seasonBest, seasonHigh=rec_y > seasonBest, fact=fact_true, kpl=kpl, parts=parts, calc=calc,
         asof=asof, sprite=f'assets/players/{PID}_hero.png', cols=team_cols(kpl['teamId']) if kpl else None)
json.dump(D, open(OUT, 'w'), indent=1)
print(f"{D['name']} {team} vs {opp} {score} {D['status']}: {rec_n}-{rec_y}-{rec_td}, long {D['line']['long']}; play {play and play['yds']} at {play and play['clock']}; last {NLAST} best {best} {[r['yds'] for r in lastN]} -> fact {'TRUE' if fact_true else 'FALSE'}; KPL {kpl}; calc {calc}")
