"""KPL power rankings + "how the league looked last year" -> data.json for templates/league-graphics.
usage: python3 -I tools/data/build_power.py LEAGUE_THIS.json LEAGUE_LAST.json FANTASY_LIVE.json OUT.json [--through N]
  LEAGUE_*.json: lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/<Y>/segments/0/leagues/404068?view=mMatchupScore&view=mTeam&view=mSettings
  FANTASY_LIVE.json: kplhq.kplredzone.workers.dev/api/fantasy (live week: scores, ESPN win probability)
  --through N: last completed week to rank on (default: current week - 1). Last year is ranked at the same point.
KPL POWER SCORE (0-100) = 40% all-play win% + 30% points per game (scaled min..max in the league) + 20% last-3-week PPG (scaled) + 10% win%.
Cross-check these numbers against Flaim get_standings / get_matchups (same ESPN source)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kplteams import team_cols
A = sys.argv; THIS, LAST, LIVE, OUT = A[1:5]
T, L, F = (json.load(open(p)) for p in (THIS, LAST, LIVE))
CUR = F['matchupPeriod']; THRU = int(A[A.index('--through') + 1]) if '--through' in A else CUR - 1
W = dict(allplay=.40, ppg=.30, form=.20, win=.10)

def weekly(lg, upto):
    """{week: {teamId: points}} and results for regular-season weeks 1..upto"""
    pts, res = {}, []
    for m in lg['schedule']:
        w = m['matchupPeriodId']
        if w > upto or 'away' not in m: continue
        h, a = m['home'], m['away']; pts.setdefault(w, {})[h['teamId']] = h['totalPoints']; pts[w][a['teamId']] = a['totalPoints']
        res.append((w, h['teamId'], a['teamId'], m['winner']))
    return pts, res

def power(lg, upto):
    pts, res = weekly(lg, upto); ids = sorted({t for w in pts.values() for t in w}); n = len(ids)
    rec = {i: [0, 0, 0] for i in ids}
    for w, h, a, win in res:
        if win == 'HOME': rec[h][0] += 1; rec[a][1] += 1
        elif win == 'AWAY': rec[a][0] += 1; rec[h][1] += 1
        else: rec[h][2] += 1; rec[a][2] += 1
    ap = {i: [0, 0] for i in ids}
    for w, sc in pts.items():
        for i in ids:
            for j in ids:
                if i != j: ap[i][0] += sc[i] > sc[j]; ap[i][1] += sc[i] < sc[j]
    pf = {i: sum(pts[w][i] for w in pts) for i in ids}; ppg = {i: pf[i] / len(pts) for i in ids}
    last3 = sorted(pts)[-3:]; form = {i: sum(pts[w][i] for w in last3) / len(last3) for i in ids}
    sc = lambda d: (lambda lo, hi: {i: (d[i] - lo) / (hi - lo) if hi > lo else .5 for i in d})(min(d.values()), max(d.values()))
    apw = {i: ap[i][0] / max(1, sum(ap[i])) for i in ids}; wp = {i: (rec[i][0] + .5 * rec[i][2]) / max(1, sum(rec[i])) for i in ids}
    P, F3 = sc(ppg), sc(form)
    score = {i: 100 * (W['allplay'] * apw[i] + W['ppg'] * P[i] + W['form'] * F3[i] + W['win'] * wp[i]) for i in ids}
    order = sorted(ids, key=lambda i: (-score[i], -pf[i]))
    return {i: dict(rank=order.index(i) + 1, score=round(score[i], 1), rec=rec[i], allplay=ap[i], apw=round(apw[i], 3), pf=round(pf[i], 2), ppg=round(ppg[i], 1),
                    form=round(form[i], 1), wins_vs_allplay=round(wp[i] - apw[i], 3)) for i in ids}, order

names = lambda lg: {t['id']: t['name'].strip() for t in lg['teams']}
NT, NL = names(T), names(L)
# ---------- this season: power now, a week ago, and the weekly race ----------
now, order = power(T, THRU); prev, _ = power(T, THRU - 1)
race = {i: [] for i in now}
for w in range(3, THRU + 1):                                    # from week 3 so form/all-play mean something
    p, _ = power(T, w)
    for i in p: race[i].append(p[i]['rank'])
live = {}
for m in F['matchups']:
    for me, op in (('home', 'away'), ('away', 'home')):
        t = m[me]; o = m[op]; live[int(t['teamId'])] = dict(opp=int(o['teamId']), score=round(t['score'], 1), oppScore=round(o['score'], 1), win=round(100 * (t.get('winProbability') or 0)), proj=round(t['totalProjectedPoints'], 1))
teams = []
for i in order:
    tc = team_cols(str(i))
    teams.append(dict(id=i, name=NT[i].upper(), logo=f'assets/logos/teams/{i}.png', **now[i], move=prev[i]['rank'] - now[i]['rank'], race=race[i], live=live.get(i),
                      oppName=NT[live[i]['opp']].upper() if i in live else None, c1=tc['c1'], c2=tc['c2'], dark=tc['dark']))
# ---------- last year at the same point ----------
ly, lorder = power(L, THRU)
lst = {s['id']: s for s in L['teams']}
fin = {}
for t in L['teams']:   # final finish: kept only for the 6 playoff teams (Flaim and ESPN agree there; the consolation order 7-12 differs between them)
    fin[t['id']] = t.get('rankCalculatedFinal') or t.get('rankFinal')
last = []
for i in lorder:
    tc = team_cols(str(i))
    last.append(dict(id=i, then=NL[i].upper(), now=NT[i].upper(), logo=f'assets/logos/teams/{i}.png', **ly[i], final=fin.get(i) if (fin.get(i) or 99) <= 6 else None, nowRank=now[i]['rank'], c1=tc['c1'], c2=tc['c2']))
champ = next((x for x in last if x['final'] == 1), None)
# ---------- last year's DIVISIONAL STANDINGS at the same point (records through week THRU) ----------
divname = {d['id']: d['name'].upper() for d in L['settings']['scheduleSettings']['divisions']}
ldiv = {t['id']: t['divisionId'] for t in L['teams']}
nowst = {int(s_['teamId']): s_ for s_ in F['standings']}
allrank = sorted(ly, key=lambda i: (-(ly[i]['rec'][0] + .5 * ly[i]['rec'][2]), -ly[i]['pf']))   # league table: win %, then points for
divisions = []
for d in sorted(divname):
    rows = sorted([i for i in ly if ldiv[i] == d], key=lambda i: (-(ly[i]['rec'][0] + .5 * ly[i]['rec'][2]), -ly[i]['pf']))
    divisions.append(dict(name=divname[d], rows=[dict(id=i, then=NL[i].upper(), now=NT[i].upper(), logo=f'assets/logos/teams/{i}.png', rec=ly[i]['rec'], pf=ly[i]['pf'],
        overall=allrank.index(i) + 1, final=fin.get(i) if (fin.get(i) or 99) <= 6 else None, nowRec=f"{nowst[i]['record']['wins']}-{nowst[i]['record']['losses']}",
        nowSeed=nowst[i]['standing'], c1=next(x['c1'] for x in last if x['id'] == i)) for i in rows]))
fetched = F['meta']['fetchedAt']
D = dict(season=T['seasonId'], lastSeason=L['seasonId'], current=CUR, through=THRU, weights=W, fetched=fetched,
         asof=f"THROUGH WEEK {THRU} · LIVE WEEK {CUR} AS OF {fetched[:16].replace('T', ' ')}Z", teams=teams, race_weeks=list(range(3, THRU + 1)), last=last, lastDivisions=divisions,
         lastChamp=dict(then=champ['then'], now=champ['now'], id=champ['id'], rankThen=champ['rank']) if champ else None)
# two monochrome (grey) logos would draw identical lines: the later one switches to its secondary (white)
mono = [t for t in teams if team_cols(str(t['id']))['mono']]
for t in mono[1:]:
    c2 = team_cols(str(t['id']))['c2']; t['c1'] = c2
    for x in last:
        if x['id'] == t['id']: x['c1'] = c2
json.dump(D, open(OUT, 'w'), indent=1)
print(f'power through week {THRU} ({T["seasonId"]}) and {L["seasonId"]} at the same point -> {OUT}')
for t in teams: print(f"  {t['rank']:2} {t['name']:24} {t['score']:5} {t['rec'][0]}-{t['rec'][1]} AP {t['allplay'][0]}-{t['allplay'][1]} PF {t['pf']:8} form {t['form']:5} move {t['move']:+d} race {t['race']}")
print(' last year divisions:')
for d in divisions: print('  ', d['name'], ' | '.join(f"{r['then']} {r['rec'][0]}-{r['rec'][1]} {r['pf']} #{r['overall']} fin {r['final']} now {r['nowRec']} #{r['nowSeed']}" for r in d['rows']))
print(' last year (power):')
for t in last: print(f"  {t['rank']:2} {t['then']:22} -> {t['now']:24} {t['score']:5} {t['rec'][0]}-{t['rec'][1]} PF {t['pf']:8} final {t['final']} now #{t['nowRank']}")
