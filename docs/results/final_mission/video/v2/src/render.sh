#!/bin/bash
# Render both cuts, then encode final MP4s (CRF 20) with the soundtrack.
set -e
export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1
D=$(cd "$(dirname "$0")" && pwd)
for c in h v; do
  (cd "$D/$c" && npx hyperframes render -o out.mp4 --quiet)
  ffmpeg -hide_banner -loglevel error -y -i "$D/$c/out.mp4" -i "$D/soundtrack.wav" -map 0:v -map 1:a \
    -c:v libx264 -pix_fmt yuv420p -crf 20 -preset slow -c:a aac -b:a 192k -shortest -movflags +faststart "$D/$c/final.mp4"
done
echo DONE
