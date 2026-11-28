#!/usr/bin/env bash
# Fetch NFL league-wide data for the 8-bit Gridiron series (no fantasy data).
# usage: tools/data/fetch_nfl.sh OUTDIR WEEK [SEASON]
#   needs site.web.api.espn.com allowed in the environment.
set -euo pipefail
OUT="${1:?outdir}"; WK="${2:?week}"; SEASON="${3:-2026}"; mkdir -p "$OUT"
get(){ curl -sS -m 40 --retry 3 -o "$OUT/$1" "$2" -w "$1 %{http_code} %{size_download}\n"; }
get scoreboard.json "https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week=$WK&dates=$SEASON"
get standings.json  "https://site.web.api.espn.com/apis/v2/sports/football/nfl/standings?season=$SEASON&level=3"
get leaders.json    "https://site.web.api.espn.com/apis/site/v3/sports/football/nfl/leaders?season=$SEASON&seasontype=2"
get fpi.json        "https://site.web.api.espn.com/apis/fitt/v3/sports/football/nfl/powerindex?season=$SEASON&limit=50"
get teams.json      "https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/teams"
date -u +%Y-%m-%dT%H:%MZ > "$OUT/fetched_at.txt"
