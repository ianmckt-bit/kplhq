"""Shared KPL team helpers for the data builders: colour maths and team_cols(teamId) from the current logos
(assets/logos/teams/colors.json, built by tools/team_logos.py)."""
import colorsys, json, os
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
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
