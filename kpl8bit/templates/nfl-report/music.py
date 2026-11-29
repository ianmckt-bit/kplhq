"""Music bed for templates/nfl-report: the shared N64 gritty beat (tools/music_n64.py), arranged from data['scenes']:
filtered intro, drums in on the first card, breaks on the section headers (orchestra hit), ring-out on the outro. usage: python3 -I music.py data.json out.wav"""
import json, os, runpy, sys, tempfile
D = json.load(open(sys.argv[1])); S = D['scenes']; first = lambda k: next(s for s in S if s[3] == k)
brk = [[s[1] - .05, s[2]] for s in S if s[3] in ('divh', 'powh')]
D['music'] = dict(bpm=92, grit=1.0, drums_on=first('lead')[1], outro=first('outro')[1], breaks=brk, intro_filter=True,
                  hits=[.85] + [a + .25 for a, b in brk] + [first('pow')[1] + .45, first('outro')[1] + .7])
tmp = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump(D, tmp); tmp.close()
sys.argv = [sys.argv[0], tmp.name, sys.argv[2]]
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'music_n64.py'), run_name='__main__'); os.unlink(tmp.name)
