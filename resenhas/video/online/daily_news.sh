#!/bin/bash
# An edition of the news videos: script (Claude), photos (Wikimedia Commons), voice (Gemini), images, sound.
# Usage: online/daily_news.sh mundo fofocas bolsa novelas palmeiras-curiosidade    (one or more; <team>-curiosidade for any team)
# There are two editions a day, EDITION=manha (7:00) and EDITION=noite (19:00); without it, the hour decides. What one told,
# the next ones don't repeat (editions.py). One already made is skipped, unless AGAIN=1.
#   -> out/times/<name>-YYYY-MM-DD-<edition>/, with the same files as daily_video.sh
# It only makes the files. The workflow posts those with an account in instagram.py.
set -uo pipefail
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || { echo "usage: daily_news.sh mundo|fofocas|bolsa|novelas ..."; exit 1; }
export EDITION; EDITION=$(python3 online/editions.py now) || exit 1
DAY=$(TZ=America/Sao_Paulo date +%F)
mkdir -p out/times

settings() {
  case $1 in
    mundo) WRITER=write_world.py COMPOSITION=Mundo VOICE=Charon ;;
    brasil) WRITER=write_brazil.py COMPOSITION=Mundo VOICE=Charon ;;
    fofocas) WRITER=write_gossip.py COMPOSITION=Fofocas VOICE=Leda ;;
    bolsa) WRITER=write_market.py COMPOSITION=Bolsa VOICE=Puck ;;
    novelas) WRITER=write_novelas.py COMPOSITION=Novelas VOICE=Leda ;;
    *-curiosidade) WRITER="write_curiosity.py ${1%-curiosidade}" COMPOSITION=Curiosidade VOICE=Puck ;;
    *) echo "unknown: $1"; return 1 ;;
  esac
  OUT=out/times/$1-$DAY-$EDITION
}
prepare() { # script and voice
  settings "$1" && rm -rf "$OUT" && mkdir -p "$OUT" && python3 online/$WRITER "$OUT/legenda.txt" &&
    python3 scripts/narrate_gemini.py "$1" --voice "$VOICE" ${VOICE_MODEL:+--model "$VOICE_MODEL"}
}

failed=0 names=() jobs=()
for name in "$@"; do
  settings "$name" || exit 1
  if [ -z "${AGAIN:-}" ] && python3 online/editions.py made "$name"; then echo "$name: already made"; continue; fi
  # all at once: most of it is waiting for answers
  prepare "$name" > "out/times/$name.log" 2>&1 & names+=("$name") jobs+=($!)
done
left=(${names[@]+"${!names[@]}"})
while [ ${#left[@]} -gt 0 ]; do
  # the first one ready, so that a slow one doesn't hold back the others
  i=
  while [ -z "$i" ]; do
    for k in "${left[@]}"; do kill -0 "${jobs[$k]}" 2>/dev/null || { i=$k; break; }; done
    [ -n "$i" ] || sleep 2
  done
  rest=(); for k in "${left[@]}"; do [ "$k" = "$i" ] || rest+=("$k"); done
  left=(${rest[@]+"${rest[@]}"})
  name=${names[$i]}
  if wait "${jobs[$i]}"; then ok=1; else ok=0; fi
  echo "== $name"; cat "out/times/$name.log"
  settings "$name"
  # one at a time: the images take the whole machine
  if [ $ok = 1 ] && ./online/make_files.sh "$name" "$COMPOSITION" "$OUT" && python3 online/editions.py add "$name"; then echo "$name: done"
  else echo "$name: FAILED"; failed=1; fi
done
exit $failed
