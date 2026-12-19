#!/bin/bash
# Add a music track to the Wrapped video (doesn't re-render the video).
#
#   ./add_music.sh song.mp3                    # keep video timing; music trims/loops to fit, fades out at the end
#   ./add_music.sh song.mp3 --fit [build.py args...]
#                                              # first re-time the slideshow to the song's length, then add it
#   MUSIC_START=10.3 ./add_music.sh song.m4a   # skip the first 10.3s of the track (silent intros, etc.)
#
# Output: build/wrapped_music.mp4
set -euo pipefail
cd "$(dirname "$0")"

MUSIC="${1:?usage: ./add_music.sh <music file> [--fit [build.py args...]]}"
VIDEO=build/wrapped.mp4
OUT=build/wrapped_music.mp4

if [ "${2:-}" = "--fit" ]; then
  python3 build.py --fit-to "$MUSIC" "${@:3}"
fi
[ -f "$VIDEO" ] || { echo "no $VIDEO yet — run python3 build.py first" >&2; exit 1; }

DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VIDEO")
FADE_START=$(python3 -c "print(max(0, $DUR - 3))")

ffmpeg -v error -y -i "$VIDEO" -ss "${MUSIC_START:-0}" -stream_loop -1 -i "$MUSIC" \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
  -af "afade=t=in:d=0.3,afade=t=out:st=$FADE_START:d=3" \
  -t "$DUR" -movflags +faststart "$OUT"

echo "done: $OUT"
