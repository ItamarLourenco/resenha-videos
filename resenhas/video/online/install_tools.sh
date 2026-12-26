#!/bin/bash
# On GitHub: ffmpeg, ffprobe, Remotion and its browser. No apt-get: its mirror took from 1 to over 40 minutes.
# ffmpeg comes inside the imageio-ffmpeg wheel (requirements.txt), ffprobe inside Remotion.
set -euo pipefail
cd "$(dirname "$0")/.."
again() { for _ in 1 2 3; do timeout 180 "$@" && return; sleep 5; done; return 1; }
BIN=${TOOLS_BIN:-$HOME/.local/bin}
mkdir -p "$BIN"
ln -sf "$(python3 -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')" "$BIN/ffmpeg"
again npm ci --no-audit --no-fund
printf '#!/bin/bash\nexec "%s/node_modules/.bin/remotion" ffprobe "$@"\n' "$PWD" > "$BIN/ffprobe"
chmod +x "$BIN/ffprobe"
again npx remotion browser ensure
[ -z "${GITHUB_PATH:-}" ] || echo "$BIN" >> "$GITHUB_PATH"
"$BIN/ffmpeg" -version | head -1
