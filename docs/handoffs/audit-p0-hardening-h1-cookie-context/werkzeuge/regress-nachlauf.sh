#!/bin/bash
# regress-nachlauf.sh <name> <worktree> – Nachlauf zur Vollregression (über ns.sh aufrufen, gleiche Umgebung wie regress-h1.sh):
#  1. x_b1_e2e.py (P0-B-Auditprüfer, Blob f8a5fe1 aus 82ffe8c) – im Hauptlauf fehlte die Datei im Scratch-Ordner (exit 2, nicht gelaufen);
#  2. test_p0a_auth_type_probe_ext.py dreimal einzeln – im Hauptlauf 31/34 (nur Fall E1, kein einziger Abruf);
#  3. Playermatrix mit S4A_PLAYERS im npm-pack-Aufbau (<player>/package/dist/...) – im Hauptlauf fehlte die Ebene package/,
#     die Matrix meldete selbst „Fixtures und Player vollständig“ = FAIL (ungültiger Lauf, kein Produktbefund).
# Die gebaute Testfassung des Hauptlaufs (dist/test) wird unverändert weiterverwendet.
S=${AUDIT_DIR:?}; W=$(dirname "$0"); N=$1; WT=$2; ET=$WT/dist/test; L=${OUT:?}/$N-nachlauf; mkdir -p $L/ext1 $L/ext2 $L/ext3
export KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness
echo "== $N-nachlauf $(git -C $WT rev-parse HEAD) $(date +%T) dist/test/content.js $(sha256sum $ET/content.js | cut -c1-16)" | tee $L/summary.txt
echo "-- x_b1 (82ffe8c, Blob $(git hash-object $Y/auditchecks/x_b1_e2e.py | cut -c1-7))" | tee -a $L/summary.txt
(cd $WT/tests && KADRI_EXT=$ET timeout -k 15 3600 xvfb-run -a python3 -u $Y/auditchecks/x_b1_e2e.py $Y/fx/b1 > $L/x_b1.log 2>&1; echo "x_b1 exit=$? $(grep -E '^ERGEBNIS' $L/x_b1.log)") | tee -a $L/summary.txt
for i in 1 2 3; do
  echo "-- test_p0a_auth_type_probe_ext.py Wiederholung $i" | tee -a $L/summary.txt
  $W/suite.sh $WT $ET $L/ext$i test_p0a_auth_type_probe_ext.py | tee -a $L/summary.txt
done
echo "-- Playermatrix (voll, npm-pack-Aufbau)" | tee -a $L/summary.txt
(cd $WT && KADRI_EXT=$ET timeout -k 15 5400 xvfb-run -a python3 -u tests/s4a_dash_player_matrix.py > $L/matrix.log 2>&1; echo "matrix exit=$? fail=$(grep -c '^FAIL' $L/matrix.log) $(grep ERGEBNIS $L/matrix.log)") | tee -a $L/summary.txt
echo "== FERTIG $(date +%T)" | tee -a $L/summary.txt
