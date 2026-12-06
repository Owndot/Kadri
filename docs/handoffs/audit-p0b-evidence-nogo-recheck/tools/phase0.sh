#!/bin/bash
# phase0.sh: originale Auditprüfer 82ffe8c unverändert gegen base (085c79d) und end (e5ec02f)
S=${AUDIT_DIR:?}; L=$S/logs/p0; mkdir -p $L
export KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness
for v in base end; do
  node $S/auditchecks/x_b2_async.js $S/$v > $L/x_b2-$v.log 2>&1; echo "x_b2 $v exit=$? $(grep -E '^ERGEBNIS' $L/x_b2-$v.log)"
  $S/tools/ns.sh timeout -k 15 1800 xvfb-run -a python3 -u $S/auditchecks/x_b3_epoch.py $S/$v $S/fx/b1 > $L/x_b3-$v.log 2>&1; echo "x_b3 $v exit=$? $(grep -E '^ERGEBNIS' $L/x_b3-$v.log)"
  $S/tools/ns.sh timeout -k 15 3600 xvfb-run -a python3 -u $S/auditchecks/x_b4_planwin.py $S/$v $S/harness $S/auditchecks/java $S/auditchecks/b4mpd > $L/x_b4-$v.log 2>&1; echo "x_b4 $v exit=$? $(grep -E '^ERGEBNIS' $L/x_b4-$v.log)"
done
for v in base end; do
  (cd $S/$v/tests && KADRI_EXT=$S/ext/$v-test $S/tools/ns.sh timeout -k 15 3600 xvfb-run -a python3 -u $S/auditchecks/x_b1_e2e.py $S/fx/b1) > $L/x_b1-$v.log 2>&1; echo "x_b1 $v exit=$? $(grep -E '^ERGEBNIS' $L/x_b1-$v.log)"
done
echo FERTIG
