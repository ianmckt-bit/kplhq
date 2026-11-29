"""Current KPL team logos -> 8-bit logo tiles + team colours.
usage: python3 -I tools/team_logos.py SCREENSHOT.png [--cx 51 --cy0 58 --step 108 --d 60] [--hires DIR]
SCREENSHOT is the ESPN league team list (logos in a column, team id order 1..12). ESPN serves custom uploads only to
signed-in users, so the logos are cut from a screenshot. If DIR holds <id>.png/.svg/.webp originals, those win.
Writes assets/logos/teams/<id>.png (round tile, 16-colour pixel art, native size: draw it with image-rendering:pixelated)
and assets/logos/teams/colors.json {id: {"cols": [...3 dominant], "pop": accent}}."""
import colorsys, json, os, sys
from PIL import Image, ImageDraw
A = sys.argv; arg = lambda k, d: type(d)(A[A.index(k) + 1]) if k in A else d
SRC = A[1]; CX, CY0, STEP, DIA = arg('--cx', 51), arg('--cy0', 58), arg('--step', 108), arg('--d', 60); HI = arg('--hires', '')
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); OUT = os.path.join(KIT, 'assets/logos/teams'); os.makedirs(OUT, exist_ok=True)
shot = Image.open(SRC).convert('RGB'); S = 64
def tile(im):
    im = im.convert('RGBA').resize((S, S), Image.LANCZOS)
    m = Image.new('L', (S * 4, S * 4), 0); ImageDraw.Draw(m).ellipse((2, 2, S * 4 - 3, S * 4 - 3), fill=255); m = m.resize((S, S), Image.LANCZOS).point(lambda v: 255 if v > 128 else 0)
    rgb = Image.new('RGB', (S, S), (0, 0, 0)); rgb.paste(im, mask=im.split()[3])
    q = rgb.quantize(16, method=Image.Quantize.MEDIANCUT).convert('RGB')          # pixel-art palette
    out = Image.new('RGBA', (S + 4, S + 4), (0, 0, 0, 0)); ring = Image.new('L', (S + 4, S + 4), 0)
    ImageDraw.Draw(ring).ellipse((0, 0, S + 3, S + 3), fill=255); out.paste((0, 0, 0, 255), mask=ring)  # black outline
    out.paste(q, (2, 2), m); return out
cols = {}
for i in range(12):
    tid = str(i + 1); src = None
    for ext in ('png', 'webp', 'jpg'):
        p = os.path.join(HI, f'{tid}.{ext}') if HI else ''
        if p and os.path.exists(p): src = Image.open(p)
    if src is None:
        cy = CY0 + STEP * i; r = DIA // 2; src = shot.crop((CX - r, cy - r, CX + r, cy + r))
    t = tile(src); t.save(os.path.join(OUT, f'{tid}.png'))
    px = [p[:3] for p in getattr(t,'get_flattened_data',t.getdata)() if p[3] == 255]; n = len(px); bk = {}
    for p in px:
        h, l, s = colorsys.rgb_to_hls(*[v / 255 for v in p]); key = ('g', min(4, int(l * 5))) if s < .25 or l < .08 or l > .93 else ('c', int(h * 12) % 12)
        bk.setdefault(key, []).append(p)
    hl = lambda p: colorsys.rgb_to_hls(*[v / 255 for v in p])
    viv = lambda ps: sorted(ps, key=lambda p: hl(p)[2] * (1 - abs(hl(p)[1] - .5)))[len(ps) * 4 // 5]   # vivid end of the bucket
    med = lambda ps: tuple(sorted(c[k] for c in ps)[len(ps) // 2] for k in range(3))
    ch = [(len(v) * sum(hl(p)[2] for p in v) / len(v), viv(v)) for k, v in bk.items() if k[0] == 'c' and len(v) > .03 * n]
    ch.sort(reverse=True)
    greys = sorted([(len(v), med(v)) for k, v in bk.items() if k[0] == 'g' and 0 < k[1] < 4 and len(v) > .05 * n], reverse=True)
    pick = [c for w, c in ch if w > .012 * n][:3] + [c for _, c in greys][:2]
    pop = next((viv(v) for k, v in sorted(bk.items(), key=lambda kv: -len(kv[1]) * max(hl(p)[2] for p in kv[1])) if k[0] == 'c' and len(v) > .004 * n and (not pick or viv(v) != pick[0])), None)
    hexc = lambda c: '#%02x%02x%02x' % c
    cols[tid] = dict(cols=[hexc(c) for c in pick] or ['#2a2a2a', '#9a9aa4'], pop=hexc(pop) if pop else None)
    print(tid, cols[tid])
json.dump(cols, open(os.path.join(OUT, 'colors.json'), 'w'), indent=1)
sheet = Image.new('RGBA', (12 * 140, 140), (40, 40, 40, 255))
for i in range(12): sheet.paste(Image.open(os.path.join(OUT, f'{i + 1}.png')).resize((136, 136), Image.NEAREST), (i * 140 + 2, 2), Image.open(os.path.join(OUT, f'{i + 1}.png')).resize((136, 136), Image.NEAREST))
sheet.save(os.path.join(OUT, '_sheet.png'))
