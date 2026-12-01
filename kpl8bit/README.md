# KPL 8-bit video kit

Everything needed to make KPL HQ videos in one consistent 8-bit NFL/KPL art style: shared styles and pixel art, data builders, a frame renderer, synthesized sound effects, and the finishing pipeline through the repo's ffmpeg-skill.

Read **[STYLE.md](STYLE.md)** before designing anything new.

```
kpl8bit/
  lib/kpl8.css        theme tokens + components (frames, chips, holo card, bug, logos, scanlines)
  lib/kpl8.js         window.K8: easing/timeline, pixel art (leaf, turkey, bat, moon, feast table, wreath),
                      backgrounds (bgKPL, bgHaunted), holo card choreography, charts, slash wipe
  assets/fonts        Press Start 2P, VT323
  assets/logos        KPL HQ site sprite sheets + logos.json (ESPN team slot -> logo letter)
                      teams/<id>.png + colors.json: CURRENT team logos as 8-bit tiles (tools/team_logos.py)
  assets/players      8-bit player sprites (<espnId>.png small, <espnId>_hero.png large)
  templates/          data-driven starting points: copy one per new video
    player-card/      holo stat card: open -> card -> box score -> season chart -> matchup -> outro
    funfact-card/     1080x1350 still: holo player card + a verified fun fact chart + stat line + KPL fantasy breakdown
    scoreboard/       live scoreboard: all matchups, top performers, top + lowest score (modern 8-bit: Jersey 10 numerals, .card8)
    gameday-show/     the combined gameday video: matchup intros shrink into a 3x2 game slate, then power / race / last-year graphics, outro (multi-page)
    league-graphics/  1080x1350 feed graphics (?v=power | race | lastyear): live power rankings, power rank by week, last year at this point -> rank now
    matchup-promo/    weekly KPL matchup promo, gritty: each matchup split into its two teams' colours, current team logos, win %, projections, live score, TO WATCH / SO FAR players, N64 beat
    nfl-report/       8-BIT GRIDIRON (NFL-only series, no KPL branding): stat-leader holo cards, 8 division tables, ESPN FPI power rankings; every slide in a team's colours; ships music.py (N64 gritty beat)
  examples/           every video made so far, as reference (index.html + data.json + sfx.py)
  tools/
    render.js         page -> PNG frames (Playwright)
    make_video.sh     frames + sound -> finished, checked MP4
    pixelate.py       ESPN headshot -> 8-bit sprite
    data/             fetch_weeks.sh + builders (player card, Thanksgiving slate, season graphics, rivalries)
```

## How a video works

A video is one HTML page plus a `data.json`. The page exposes two functions:

- `setData(d)` builds the DOM from the data.
- `render(t)` draws the frame at time `t` in seconds.

It has to be a pure function of `t`: no timers, no unseeded randomness. `tools/render.js` steps `t` at 30 fps and screenshots each frame, and `tools/make_video.sh` adds the sound and exports.

## Make a player card (about 10 minutes)

```bash
cd kpl8bit
# 1. data: ESPN weekly files (needs lm-api-reads.fantasy.espn.com allowed in the environment)
tools/data/fetch_weeks.sh /tmp/kplraw 12
# 2. sprite: if assets/players/<id>_hero.png is missing (needs a.espncdn.com allowed)
curl -o /tmp/head.png https://a.espncdn.com/i/headshots/nfl/players/full/<ESPN_ID>.png
mkdir -p /tmp/px && python3 -I tools/pixelate.py /tmp/head.png /tmp/px 76 18 && cp /tmp/px/sprite.png assets/players/<ESPN_ID>_hero.png
# 3. a folder for this video, from the template
cp -r templates/player-card examples/<name>       # must sit two levels under kpl8bit/
python3 -I tools/data/build_player_card.py /tmp/kplraw <ESPN_ID> 12 examples/<name>/data.json            # base KPL blue
#   holiday: --theme thanksgiving --copy templates/player-card/copy.thanksgiving.json
#   House of Heck feast: --theme feast --copy templates/player-card/copy.feast.json
# 4. preview frames, look, then build
W=1080 H=1920 node tools/render.js examples/<name> /tmp/prev 30 31.5 3,8,14,20,26,30
tools/make_video.sh examples/<name> 31.5 reels
```

- **Themes:** `--theme kpl` (default, KPL HQ blue) `|thanksgiving|hoh|feast`. The builder sets `style` and `background`: the blue themes get the starfield and turf, the KPL badge with the leaf wreath and turkey, and the harvest-sun card. `hoh`/`feast` get the haunted castle, the team logo and feast table, and the blood-moon card. `templates/player-card/data.example.json` is the blue Thanksgiving card; `data.feast.json` is the House of Heck feast version (preview it with `DATA=data.feast.json`).
- **Wording:** put wording overrides (titles, kickers, footers) in a small `copy.*.json` and pass it with `--copy`. Numbers always come from ESPN.
- **Breakdown check:** the builder verifies that the scoring breakdown adds up to ESPN's fantasy total and warns if not. Passing, fumbles and 2-point plays aren't modelled yet, so for QBs the breakdown needs extending in `build_player_card.py`.
- **Paths:** pages load `../../lib` and `../../assets`, so a video folder must sit two levels under `kpl8bit/` (for example `examples/<name>`).

## Fun-fact holo card (still JPG)

```bash
curl -o /tmp/s.json "https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=<EVENT>"
curl -o /tmp/g.json "https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/<ID>/gamelog?season=2026"
python3 -I tools/data/build_funfact_card.py <ID> /tmp/s.json /tmp/g.json <fantasy.json> templates/funfact-card/data.example.json
W=1080 H=1350 node tools/render.js templates/funfact-card /tmp/ff 30 5 4.6     # then convert the PNG to JPG
```

The builder checks the fact against the play-by-play and the game log, and prints TRUE or FALSE. It also re-derives the fantasy points under KPL rules and compares them with ESPN's.

## Live scoreboard

```bash
curl -o /tmp/f.json https://kplhq.kplredzone.workers.dev/api/fantasy; curl -o /tmp/n.json https://kplhq.kplredzone.workers.dev/api/nfl
python3 -I tools/data/build_scoreboard.py /tmp/f.json /tmp/n.json templates/scoreboard/data.example.json [--season <ESPN league mMatchupScore json>]
tools/make_video.sh templates/scoreboard 27.2 reels kpl-week12-scoreboard
```

"Left to play" counts starters whose NFL game hasn't kicked off, taken from `/api/nfl`. `--season` checks whether the top score is a season high; the crown only appears when it is.

## Gameday show (matchups -> slate -> power -> last year)

Build the matchup data and the power data first (sections below), then:

```bash
python3 -I tools/data/build_gameday_show.py templates/matchup-promo/data.example.json templates/league-graphics/data.example.json templates/gameday-show/data.example.json
SEGMENTS=1 tools/make_video.sh templates/gameday-show 45 reels kpl-week12-gameday-show
```

- Each matchup plays full screen for 2.4 s, then shrinks into its slot on the slate. Every card has a full layer and a tile layer built to read at 28% scale.
- **Multi-page videos:** `data.segments` lists which page renders which frames (`{dir, page, from, to}`). `SEGMENTS=1` makes `make_video.sh` render each one with `TSHIFT`, so its page time starts at 0, into one shared frame sequence. The league graphics join as `?tall=1&dur=6`: centred at 1080x1920, with grit, a flash in and a glitch out.
- `SKIP_RENDER=1` reuses existing frames, for example to remix audio only.

## League graphics (power rankings, last year)

```bash
for y in 2025 2026; do curl -o /tmp/l$y.json "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/$y/segments/0/leagues/404068?view=mMatchupScore&view=mTeam&view=mSettings"; done
curl -o /tmp/f.json https://kplhq.kplredzone.workers.dev/api/fantasy
python3 -I tools/data/build_power.py /tmp/l2026.json /tmp/l2025.json /tmp/f.json templates/league-graphics/data.example.json
for v in power race lastyear; do PAGE="index.html?v=$v" W=1080 H=1350 node tools/render.js templates/league-graphics /tmp/g_$v 30 4 4; done
```

- **KPL Power Score (0-100):** 40% all-play win % + 30% points per game + 20% last-3-week PPG (both scaled min..max across the league) + 10% win %, through the last completed week. Last year is scored the same way at the same week.
- Cross-check against Flaim (`get_standings`, `get_matchups`): same ESPN source. The 2026 records and points matched exactly, as did 2025 week 12.
- Last year's finish tags cover only the 6 playoff teams: Flaim and ESPN disagree on the consolation order for places 7–12.
- Each page settles by t=3, so `render(4)` is the still. Render t 0..6 for a short animated clip.

## Weekly matchup promo (gritty)

```bash
curl -o /tmp/f.json https://kplhq.kplredzone.workers.dev/api/fantasy; curl -o /tmp/n.json https://kplhq.kplredzone.workers.dev/api/nfl
python3 -I tools/data/build_matchup_promo.py /tmp/f.json /tmp/n.json templates/matchup-promo/data.example.json   # prints any missing TO WATCH sprites
tools/make_video.sh templates/matchup-promo 45 reels kpl-week12-matchups
```

- Order: biggest favourite first, closest game last ("GAME OF THE WEEK"; `--order feed` keeps the feed order). Tags: COIN FLIP (win % gap 10 or less, flickers), HEAVY FAVORITE (gap 40+, favourite glows and throws embers).
- **Team logos:** ESPN serves the custom uploads only to signed-in users, so `tools/team_logos.py SCREENSHOT.png` cuts them from a screenshot of the league's team list (id order 1–12) into 8-bit tiles plus sampled colours. Put full-size originals in a folder and pass `--hires DIR` for sharper tiles. Re-run it whenever a team changes its logo.
- Colours: each team's primary is the first vivid colour in its logo, or steel grey for monochrome logos. When both teams are the same colour family, the duller one leads with its secondary.

## 8-Bit Gridiron (NFL series, no KPL branding)

```bash
tools/data/fetch_nfl.sh /tmp/nflraw 12                       # standings, leaders, FPI, scoreboard, team colours (site.web.api.espn.com)
python3 -I tools/data/build_nfl_report.py /tmp/nflraw 12 templates/nfl-report/data.example.json
tools/make_video.sh templates/nfl-report "$(python3 -c "import json;print(json.load(open('templates/nfl-report/data.example.json'))['end'])")" reels gridiron-week12
```

- The builder derives each slide's palette from the featured team's ESPN colours and writes the scene timeline into the data (shared by the page, `sfx.py` and `music.py`). Before every game is final it stamps "AS OF ... X OF 16 GAMES FINAL"; rerun after Monday night for a clean "THROUGH WEEK N".
- Leader sprites must exist in `assets/players/<id>_hero.png` (the builder warns).
- **Music:** if a video folder has `music.py`, `make_video.sh` mixes it under the effects with ducking (`tools/mix.py`). `MUSIC=0` turns it off and `MUSIC_GAIN=.4` lowers it. KPL videos remain effects only.

## Data sources

| Source | What | Host / tool |
|---|---|---|
| KPL HQ site | Current matchups, rosters, standings, NFL scoreboard | `kplhq.kplredzone.workers.dev/api/fantasy`, `/api/nfl` |
| ESPN fantasy | Weekly player points, projections, stat lines, schedule, draft ranks | `lm-api-reads.fantasy.espn.com` (2022 on) |
| Flaim connector | Seasons ESPN keeps private (2018–2021); live matchup detail | `get_matchups` (MCP) |
| ESPN athlete API | Season stats, game logs | `site.web.api.espn.com` |
| ESPN headshots | Player sprites | `a.espncdn.com` |

## Examples

| Folder | Video | Size / length |
|---|---|---|
| `week11-gameday-promo` | Week 11 gameday promo (first 8-bit piece); its `sfx.py` is the chiptune generator, run with `--sfx-only` | 1080×1920, 20 s |
| `corum-showcase-8bit` | Blake Corum E-Team showcase with a postgame Baja Blast scene | 1080×1920, 31.6 s |
| `thanksgiving-promo` | KPL Thanksgiving Day promo plus the mid-season report | 1080×1920, 68.4 s |
| `rivalry-week` | Rivalry Week 12, head-to-head records since 2018 | 1920×1080, 60.4 s |
| `gibbs-season-card-hoh` | Jahmyr Gibbs season card in House of Heck colours | 1080×1920, 31.6 s |
| `gibbs-thanksgiving-card` | Gibbs Thanksgiving week 12 card: **the base blue KPL look**, reproduced by the template's default `data.example.json` | 1080×1920, 24.6 s |
| `house-of-heck-feast` | "A Thanksgiving Feast at the House of Heck" (House of Heck variant; `templates/player-card` reproduces it with `data.feast.json`) | 1080×1920, 31.5 s |

The examples are standalone pages, written before the shared library existed. New work should start from `templates/`, and anything reusable from an example belongs in `lib/` first.
