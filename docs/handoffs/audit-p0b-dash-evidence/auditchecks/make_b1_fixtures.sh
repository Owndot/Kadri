#!/usr/bin/env bash
# Audit P0-B B1/B3: unterscheidbare synthetische Fixtures (nur Farbfläche + Sinuston), nicht eingecheckt, reproduzierbar.
#  a.mp4      MP4 rot  (H.264/AAC, 20 s)          -> Video A
#  b/         DASH blau (H.264/AAC fMP4, 20 s, $Number%05d$, 4 s)   -> MPD B
#  c/         DASH grün (wie b, eigene Pfade)      -> konkurrierendes MPD C
set -euo pipefail
OUT=${1:?Zielordner}; mkdir -p "$OUT/b" "$OUT/c"
ff() { ffmpeg -hide_banner -loglevel error -y "$@"; }
enc() { ff -f lavfi -i "color=c=$1:s=640x360:r=25:d=20" -f lavfi -i "sine=f=$2:sample_rate=48000:d=20" \
   -c:v libx264 -profile:v main -pix_fmt yuv420p -g 100 -keyint_min 100 -sc_threshold 0 -b:v 300k -c:a aac -b:a 64k -fflags +bitexact "${@:3}"; }
enc red 440 -movflags +faststart "$OUT/a.mp4"
for x in b:blue:660 c:green:880; do IFS=: read d col f <<< "$x"
  (cd "$OUT/$d" && enc "$col" "$f" -f dash -seg_duration 4 -use_template 1 -use_timeline 0 \
     -init_seg_name 'init-$RepresentationID$.m4s' -media_seg_name 'chunk-$RepresentationID$-$Number%05d$.m4s' manifest.mpd)
done
(cd "$OUT" && find . -type f ! -name SHA256SUMS | sort | xargs sha256sum > SHA256SUMS)
echo OK
