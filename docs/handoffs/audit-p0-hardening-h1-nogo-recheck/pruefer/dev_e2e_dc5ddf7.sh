#!/bin/bash
# Entwickler-E2E-Prüfer (unverändert, aus dem Endstand-Arbeitsbaum) im isolierten Netz gegen dist/test des Endstands.
A=${AUD:?Auditordner in AUD setzen}; W=$A/wt-end; X=$A/wt-dc5ddf7
cd $W/tests
timeout 2400 $A/tools/run_ns.sh "env KADRI_CHROMIUM=/opt/pw-browsers/chromium KADRI_EXT=$X/dist/test H1N_ACCEPT_NO_IPV6=1 $A/venv165/bin/python -u $W/tests/test_h1n_redirect_boundary_ext.py" > $A/logs/dev/test_h1n_redirect_boundary_ext-dc5ddf7.txt 2>&1
echo "boundary exit=$?" >> $A/logs/dev/dev_e2e_summary-dc5ddf7.txt
timeout 1200 $A/tools/run_ns.sh "env KADRI_CHROMIUM=/opt/pw-browsers/chromium KADRI_EXT=$X/dist/test $A/venv165/bin/python -u $W/tests/test_h1n_redirect_ui_ext.py" > $A/logs/dev/test_h1n_redirect_ui_ext-dc5ddf7.txt 2>&1
echo "ui exit=$?" >> $A/logs/dev/dev_e2e_summary-dc5ddf7.txt
echo DEV-E2E-FERTIG >> $A/logs/dev/dev_e2e_summary-dc5ddf7.txt
