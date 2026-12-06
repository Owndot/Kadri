#!/bin/bash
# r2 unter hoher Last: 3 CPU-Brenner + je Runde 4 gleichzeitige r2-Läufe (2× end, 2× base, je eigener Netz-Namespace), 3 Runden
S=${AUDIT_DIR:?}
for k in 1 2 3; do ( end=$((SECONDS+400)); while [ $SECONDS -lt $end ]; do :; done ) & done
for i in 1 2 3; do
  $S/tools/matrix2.sh r2stress-$i-a end r2 & $S/tools/matrix2.sh r2stress-$i-b end r2 & $S/tools/matrix2.sh r2stress-$i-a base r2 & $S/tools/matrix2.sh r2stress-$i-b base r2 & wait %4 %5 %6 %7 2>/dev/null; wait
done
