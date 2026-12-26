#!/bin/bash
# The files of a video whose script and voice are ready (REGRAS.md, "Formato").
# Usage: online/make_files.sh <name> <composition> <folder>
#   reels.mp4     9:16, 1:15
#   story.mp4     9:16, up to 60 s, without the scenes marked "extra"
#   feed.mp4      4:5, the middle of reels.mp4
#   capa.txt      moment of reels.mp4 used as the cover, in ms (capa.png shows it)
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=$1 COMPOSITION=$2 OUT=$3
SILENT=out/times/$NAME-silent.mp4 PROPS=out/times/$NAME-props.json
python3 -c "
import json, sys
t = sys.argv[1]
json.dump({'script': json.load(open(f'src/times/{t}.json')), 'voice': json.load(open(f'src/times/{t}.voice.json'))}, open(sys.argv[2], 'w'))" "$NAME" "$PROPS"
npx remotion render src/index.ts "$COMPOSITION" "$SILENT" --props="$PROPS" --muted --log=error
python3 online/mix.py "$NAME" "$SILENT" "$OUT/reels.mp4"
# the reel is what matters most: a failure from here on doesn't stop the day's post
python3 online/story_cut.py "$NAME" "$SILENT" "$OUT/story.mp4" || { rm -f "$OUT/story.mp4"; echo "NO STORY today"; }
ffmpeg -v error -y -i "$OUT/reels.mp4" -vf crop=1080:1350:0:285 -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p \
  -c:a copy -movflags +faststart "$OUT/feed.mp4" || echo "no feed.mp4 today"
ffmpeg -v error -y -ss "$(cat "$OUT/capa.txt")ms" -i "$OUT/reels.mp4" -frames:v 1 "$OUT/capa.png"
rm "$SILENT" "$PROPS"
