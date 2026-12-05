#!/bin/bash
S=${AUDIT_DIR:-/tmp/kadri-audit}; L=$S/logs
echo "== A eigener E2E an der Basis $(date +%T)"
(cd $S/basex/tests && KADRI_EXT=$S/ext/base-prod KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness timeout -k 15 2400 xvfb-run -a python3 -u $S/auditchecks/x_audit_ext.py) > $L/x-base-prod-all.log 2>&1; echo "exit $? $(grep ERGEBNIS $L/x-base-prod-all.log)"
echo "== B Entwickler-Erweiterungssuiten am Endstand $(date +%T)"
$S/tools/suite.sh $S/audit/kadri $S/ext/kadri-test $L/end-ext test_p0a_auth_dnr_ext.py test_p0a_auth_type_probe_ext.py test_p0a_nocors_extension.py test_basic.py test_hls.py test_frame_ui.py test_direct_dl.py test_dash_bind.py test_helper.py test_mp4.py test_dash_msg.py test_dash_dl.py
echo "== C Basis mit identischen Prüfdateien $(date +%T)"
$S/tools/suite.sh $S/basex $S/ext/base-test $L/base-x test_p0a_auth_dnr_ext.py test_p0a_auth_type_probe_ext.py test_p0a_auth_probe_binding.py test_p0a_auth_type_probe.py
(cd $S/basex && node tests/type_probe_bridge_check.js chrome/background.js > $L/base-x/type_probe_bridge_check.log 2>&1; echo "base node bridge exit $? $(grep ERGEBNIS $L/base-x/type_probe_bridge_check.log)")
echo "== D Node am Endstand $(date +%T)"
$S/tools/nodeall.sh $S/audit/kadri $L/end-node
echo "== E Mutationen $(date +%T)"
cd $S && python3 -u auditchecks/mutate.py M1 M2 M6 M7 MB1a MB1b MB2 MB3a MB3b MB4 MA1 MA2 MA3 MA4 MA5 MA6 > $L/mut-rest.log 2>&1; echo "mut exit $?"
echo "== FERTIG $(date +%T)"
