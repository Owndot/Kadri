#!/bin/bash
# Playermatrix allein (nach Ende von Regression und Browsermutationen): je Stand 1× vollständig, danach p1 4× zusätzlich
S=${AUDIT_DIR:?}
while pgrep -f regress-all.sh >/dev/null || pgrep -f devmut_browser.sh >/dev/null; do sleep 30; done
mkdir -p $S/logs/matrix
run() { # stand wt ext tag args
  (cd $S/$2 && S4A_FIXTURES=$S/s4afx S4A_PLAYERS=$S/players HELPER_HOST_DIR=$S/harness KADRI_EXT=$S/ext/$3 KADRI_CHROMIUM=/opt/pw-browsers/chromium \
    $S/tools/ns.sh timeout -k 15 3600 xvfb-run -a python3 -u tests/s4a_dash_player_matrix.py $5 > $S/logs/matrix/$1-$4.log 2>&1
   echo "MATRIX $1 $4 exit=$? $(grep -c '^FAIL' $S/logs/matrix/$1-$4.log) $(grep ERGEBNIS $S/logs/matrix/$1-$4.log) $(date +%T)" >> $S/logs/matrix/summary.txt)
}
echo "start $(date +%T) load $(cut -d' ' -f1-3 /proc/loadavg)" >> $S/logs/matrix/summary.txt
run basex basex basex-test full ""
run end end end-test full ""
for i in 2 3 4 5; do run basex basex basex-test p1-$i p1; run end end end-test p1-$i p1; done
echo "MATRIX FERTIG $(date +%T)" >> $S/logs/matrix/summary.txt
