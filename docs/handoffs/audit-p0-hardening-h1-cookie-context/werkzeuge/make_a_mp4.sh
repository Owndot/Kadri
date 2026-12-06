#!/bin/bash
# make_a_mp4.sh <zielordner> – synthetisches Prüfvideo der Auditprüfer (Testbild + Sinuston, 10 s, H.264 Baseline + AAC).
# Nicht eingecheckt; der Auditlauf verwendete eine Datei mit SHA-256 88f0a4bdd11322f525b383b37fe7c5153270438ea10349e397c34f53356e68ba
# (ffmpeg kann je Version abweichende Bytes erzeugen; die Prüfer hängen nur von „abspielbares MP4“ ab).
set -euo pipefail
cd "${1:?Zielordner}"
ffmpeg -loglevel error -y -f lavfi -i testsrc=size=320x240:rate=25 -f lavfi -i sine=frequency=440 -t 10 -c:v libx264 -pix_fmt yuv420p -profile:v baseline -c:a aac -movflags +faststart a.mp4
sha256sum a.mp4
