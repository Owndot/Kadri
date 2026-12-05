#!/bin/bash
S=${AUDIT_DIR:?}
until grep -q "^exit" $S/logs/x_b1_e2e_h1.v2.log 2>/dev/null; do sleep 10; done
cd $S/end/tests && KADRI_EXT=$S/ext/end-test KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness timeout -k 15 1800 $S/tools/ns.sh xvfb-run -a python3 -u $S/auditchecks/x_b1_e2e.py $S/fx > $S/logs/x_b1_e2e_end.log 2>&1; echo "exit $?" >> $S/logs/x_b1_e2e_end.log
