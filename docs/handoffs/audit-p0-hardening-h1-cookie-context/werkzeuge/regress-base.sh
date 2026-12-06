#!/bin/bash
# regress-base.sh <worktree-basis> – Vergleichswerte an der Basis e5ec02f (seriell, eigener Netz-Namespace)
S=${AUDIT_DIR:?}; W=$(dirname "$0"); WT=$1; ET=$WT/dist/test; EP=$WT/dist/chrome; L=${OUT:?}/base; mkdir -p $L/ext
export KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness
echo "== base $(git -C $WT rev-parse HEAD) $(date +%T)" | tee $L/summary.txt
(cd $WT && node tools/build.js --test > $L/build.txt 2>&1; echo "Bau exit $?") | tee -a $L/summary.txt
$W/suite.sh $WT $ET $L/ext test_p0a_auth_nogo_ext.py test_p0a_auth_dnr_ext.py test_p0a_auth_type_probe_ext.py test_p0b_m9_header_lifetime_ext.py test_dash_msg.py | tee -a $L/summary.txt
$W/suite.sh $WT $EP $L/ext test_p0a_auth_prod_ext.py | tee -a $L/summary.txt
(cd $WT && node $S/auditchecks/x_bridge_audit.js chrome/background.js > $L/x_bridge_audit.txt 2>&1; echo "x_bridge_audit exit=$? $(grep ERGEBNIS $L/x_bridge_audit.txt)") | tee -a $L/summary.txt
(cd $WT/tests && KADRI_EXT=$EP timeout -k 15 2400 xvfb-run -a python3 -u $S/auditchecks/x_audit_ext.py > $L/x_audit_ext.txt 2>&1; echo "x_audit_ext exit=$? $(grep ERGEBNIS $L/x_audit_ext.txt)") | tee -a $L/summary.txt
(cd $WT && node tests/ff_net_check.js firefox/background.js > $L/ff_net_check.txt 2>&1; echo "ff_net_check exit=$? $(grep -E 'ERGEBNIS|PASS' $L/ff_net_check.txt | tail -1)") | tee -a $L/summary.txt
echo "== FERTIG $(date +%T)" | tee -a $L/summary.txt
