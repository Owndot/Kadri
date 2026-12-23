#!/usr/bin/env bash
# medien.sh <Zielordner> <Repository>: synthetische Langmedien (a rot 440 Hz, b blau 880 Hz) und WebM-Varianten.
set -eu
Z=$1; R=$(cd "$2" && pwd); mkdir -p "$Z/webm"; Z=$(cd "$Z" && pwd)
python3 "$R/tests/hls_reopen_fixture.py" "$Z/geraet"
gen(){ mkdir -p "$Z/$1"; cd "$Z/$1"
  ffmpeg -v error -nostdin -y -f lavfi -i "color=$2:size=640x360:rate=25:duration=120" -f lavfi -i "sine=frequency=$3:sample_rate=48000:duration=120" -vf "noise=alls=12:allf=t" -c:v libx264 -profile:v main -pix_fmt yuv420p -threads 1 -preset ultrafast -b:v 500k -g 50 -sc_threshold 0 -c:a aac -b:a 64k -movflags +faststart source.mp4
  H="-f hls -hls_time 4 -hls_playlist_type vod"
  ffmpeg -v error -nostdin -y -i source.mp4 -an -c:v copy $H -hls_segment_filename 'hi%02d.ts' hi.m3u8
  ffmpeg -v error -nostdin -y -i source.mp4 -an -vf scale=320:180 -c:v libx264 -preset ultrafast -b:v 150k -g 50 $H -hls_segment_filename 'lo%02d.ts' lo.m3u8
  ffmpeg -v error -nostdin -y -i source.mp4 -vn -c:a copy $H -hls_segment_filename 'audio%02d.ts' audio.m3u8
  cp "$Z/geraet/$1/index.m3u8" index.m3u8; }
(gen a red 440) & (gen b blue 880) & wait
cd "$Z/webm"; X="-v error -nostdin -y"; Q="-f lavfi -i testsrc2=size=640x360:rate=30:duration=60 -f lavfi -i sine=frequency=500:sample_rate=48000:duration=60"
ffmpeg $X $Q -c:v libvpx-vp9 -deadline realtime -cpu-used 8 -row-mt 1 -b:v 500k -c:a libopus vp9opus.webm
ffmpeg $X -i vp9opus.webm -an -c copy vp9stumm.webm
ffmpeg $X -i vp9opus.webm -c copy -cues_to_front 1 cuesvorn-opus.webm
ffmpeg $X -i vp9opus.webm -c copy -live 1 livekopf-opus.webm
ffmpeg $X -i vp9opus.webm -t 30 -c copy fb30.webm
ffmpeg $X $Q -c:v libvpx -deadline realtime -cpu-used 8 -b:v 500k -c:a libvorbis vp8vorbis.webm
ffmpeg $X $Q -c:v libvpx-vp9 -deadline good -cpu-used 5 -auto-alt-ref 1 -lag-in-frames 25 -b:v 400k -threads 2 -c:a libopus altref-opus.webm
