#!/bin/bash
# Rotnachweise mit den finalen Prüfdateien des End-Stands gegen die Basis-Testfassung (085c79d), eigener Netz-Namespace
S=${AUDIT_DIR:?}
(cd $S/end/tests && KADRI_EXT=$S/ext/base-test KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness timeout -k 15 900 xvfb-run -a python3 -u test_dash_bind.py) > $S/logs/redgreen/dash_bind-endtests-baseext.log 2>&1
echo "test_dash_bind (End-Prüfdatei, Basis-Fassung) exit=$? $(grep ERGEBNIS $S/logs/redgreen/dash_bind-endtests-baseext.log)" >> $S/logs/redgreen/summary.txt
(cd /tmp/claude-0/s/709607483760/scratchpad/basecopy && python3 tests/exit_contract_check.py) > $S/logs/redgreen/exit_contract-base.log 2>&1
echo "exit_contract_check (Basis) exit=$? $(grep ERGEBNIS $S/logs/redgreen/exit_contract-base.log)" >> $S/logs/redgreen/summary.txt
