#!/bin/bash
# v3 is 9:16 only (owner scope). Render the vertical cut, then encode the final MP4 (CRF 20, AAC 192k) with the soundtrack.
set -e
export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1
D=$(cd "$(dirname "$0")" && pwd)
(cd "$D/v" && npx hyperframes render -o out.mp4 --quiet)
ffmpeg -hide_banner -loglevel error -y -i "$D/v/out.mp4" -i "$D/soundtrack.wav" -map 0:v -map 1:a \
  -c:v libx264 -pix_fmt yuv420p -crf 20 -preset slow -c:a aac -b:a 192k -shortest -movflags +faststart "$D/v/final.mp4"
echo DONE
