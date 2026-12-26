#!/bin/bash
# The day's Instagram pack of a team: script (Claude), voice (Gemini), images (Remotion), sound.
# Usage: online/daily_video.sh palmeiras   -> out/times/palmeiras-YYYY-MM-DD/
#   reels.mp4     9:16, 1:15; Instagram shows it in the feed too
#   story.mp4     up to 60 s, without the least important news (story_cut.py)
#   feed.mp4      4:5, the middle of the same video, for a post or an ad in the feed
#   legenda.txt   caption
#   capa.txt      moment of the video used as the cover, in ms (capa.png shows it)
# Needs the day's summaries in ../apis/futebol/cache/manual (write_summaries.py) and GEMINI_API_KEY.
set -euo pipefail
cd "$(dirname "$0")/.."
TEAM=${1:?usage: daily_video.sh <team slug>}
OUT=out/times/$TEAM-$(TZ=America/Sao_Paulo date +%F)
mkdir -p out/times
# two runs of the same team would mix one's voice with the other's images
LOCK=out/times/$TEAM.lock
mkdir "$LOCK" 2>/dev/null || { echo "another run is making this video (or delete $LOCK)"; exit 1; }
trap 'rm -rf "$LOCK"' EXIT
rm -rf "$OUT"; mkdir -p "$OUT"
# KEEP_SCRIPT=1: use src/times/<team>.json as it is
if [ -n "${KEEP_SCRIPT:-}" ]; then # the crests, which write_script.py copies
  mkdir -p public/escudos
  grep -oE '"(crest|home|away)": "[^"]+"' "src/times/$TEAM.json" | cut -d'"' -f4 | grep -v '^txt:' | sort -u |
    while read -r c; do
      case $c in x-*) cp "online/escudos/${c#x-}.png" "public/escudos/$c.png" ;; *) cp "../../sites/public/escudos/$c.png" public/escudos/ ;; esac
    done
else
  python3 online/write_script.py "$TEAM"
fi
python3 scripts/narrate_gemini.py "$TEAM" --voice "${RESENHA_VOICE:-Puck}" ${VOICE_MODEL:+--model "$VOICE_MODEL"}
./online/make_files.sh "$TEAM" Time "$OUT"
python3 online/caption.py "$TEAM" > "$OUT/legenda.txt"
