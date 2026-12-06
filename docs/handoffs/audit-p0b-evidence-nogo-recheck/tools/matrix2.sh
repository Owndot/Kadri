#!/bin/bash
# matrix2.sh <tag> <stand> <args…> – Playermatrix (gepinnte Bibliotheken) einmal in eigenem Netz-Namespace; Zeile in logs/matrix/summary.txt
S=${AUDIT_DIR:?}; T=$1; V=$2; shift 2; mkdir -p $S/logs/matrix
(cd $S/$V && S4A_FIXTURES=$S/s4afx S4A_PLAYERS=$S/players HELPER_HOST_DIR=$S/harness KADRI_EXT=$S/ext/$V-test KADRI_CHROMIUM=/opt/pw-browsers/chromium \
  $S/tools/ns.sh timeout -k 15 5400 xvfb-run -a python3 -u tests/s4a_dash_player_matrix.py "$@" > $S/logs/matrix/$V-$T.log 2>&1
 echo "MATRIX $V $T exit=$? fail=$(grep -c '^FAIL' $S/logs/matrix/$V-$T.log) $(grep ERGEBNIS $S/logs/matrix/$V-$T.log) load=$(cut -d' ' -f1 /proc/loadavg) $(date +%T)" >> $S/logs/matrix/summary.txt)
