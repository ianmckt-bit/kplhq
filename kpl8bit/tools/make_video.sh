#!/usr/bin/env bash
# Build a finished video from a kit folder (templates/* or examples/*).
# usage: tools/make_video.sh FOLDER DURATION_S [PRESET] [OUTNAME]
#   PRESET: reels (1080x1920, default) | youtube (1920x1080) | any export.py preset
#   Work files go to $WORK (default /tmp/kpl8bit-work/<folder>); the MP4 lands in $WORK/out/.
# Steps: render frames -> sound effects (FOLDER/sfx.py) -> ffmpeg-skill: sequence, audio, export, check, look.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"; SK="$KIT/../.claude/skills/ffmpeg-skill/scripts"
DIR="$(cd "${1:?folder}" && pwd)"; DUR="${2:?duration seconds}"; PRESET="${3:-reels}"; NAME="${4:-$(basename "$DIR")}"
WORK="${WORK:-/tmp/kpl8bit-work/$(basename "$DIR")}"; FPS="${FPS:-30}"
if [ "$PRESET" = youtube ] || [ "$PRESET" = x ]; then W=1920; H=1080; else W=1080; H=1920; fi
W="${W_OVERRIDE:-$W}"; H="${H_OVERRIDE:-$H}"
mkdir -p "$WORK/out"; export PYTHONDONTWRITEBYTECODE=1
if [ -n "${SEGMENTS:-}" ]; then   # multi-page video: SEGMENTS=1 renders data.segments [{dir,page,data,from,to}] (frames from..to, page time shifted)
  rm -rf "$WORK/frames"; DATA0="$DIR/data.json"; [ -f "$DATA0" ] || DATA0="$DIR/data.example.json"
  python3 -I -c "import json,sys;[print(s['dir'],s['page'],s.get('data') or '-',s['from'],s['to']) for s in json.load(open(sys.argv[1]))['segments']]" "$DATA0" | while read sd pg dt f t; do
    echo "== segment $sd/$pg frames $f-$t"; ( cd "$DIR" && PAGE="$pg" DATA="${dt#-}" FROM=$((f)) TO=$((t)) TSHIFT=$(python3 -c "print($f/$FPS)") W=$W H=$H node "$KIT/tools/render.js" "$sd" "$WORK/frames" "$FPS" "$DUR" ); done
elif [ -z "${SKIP_RENDER:-}" ]; then rm -rf "$WORK/frames"; echo "== render $NAME ($W x $H, ${DUR}s @ ${FPS}fps)"
W=$W H=$H node "$KIT/tools/render.js" "$DIR" "$WORK/frames" "$FPS" "$DUR"; fi
echo "== sound effects"
DATA="$DIR/data.json"; [ -f "$DATA" ] || DATA="$DIR/data.example.json"
python3 -I "$DIR/sfx.py" "$DATA" "$WORK/out/sfx.wav"
if [ -f "$DIR/music.py" ] && [ "${MUSIC:-1}" != 0 ]; then   # opt-in music bed (a video folder that ships music.py); MUSIC=0 skips it
  echo "== music bed"; python3 -I "$DIR/music.py" "$DATA" "$WORK/out/music.wav"
  python3 -I "$KIT/tools/mix.py" "$WORK/out/sfx.wav" "$WORK/out/music.wav" "$WORK/out/mix.wav" "${MUSIC_GAIN:-.55}" && mv "$WORK/out/mix.wav" "$WORK/out/sfx.wav"; fi
cd "$WORK/out"
python3 "$SK/sequence.py" --dir "$WORK/frames" --pattern "frame_%04d.png" --fps "$FPS" -o silent.mp4 --overwrite --json-brief >/dev/null
python3 "$SK/audio.py" silent.mp4 --replace sfx.wav -o with_sfx.mp4 --overwrite --json-brief >/dev/null
python3 "$SK/export.py" with_sfx.mp4 --preset "$PRESET" -o "$NAME.mp4" --overwrite --json-brief | grep -E '"status"|duration_s|"size"' || true
python3 "$SK/check.py" "$NAME.mp4" --platform "$PRESET" | grep -E 'FAIL|WARN|checks' || true
python3 "$SK/look.py" "$NAME.mp4" --tiles 3x2 -o "$NAME.sheet.png" | tail -1
echo "== done: $WORK/out/$NAME.mp4"
