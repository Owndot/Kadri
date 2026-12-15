#!/bin/bash
# Phase 0 / Regression: unveränderte Original-Auditprüfer (orig/…/pruefer) und selbst erzeugte Ports (ports/) je Stand.
# Aufruf: phase0.sh <stand-name> <arbeitsbaum> <orig|port> <pruefer> [ENV=…]
A=${AUD:?Auditordner in AUD setzen}
st=$1; wt=$2; kind=$3; pr=$4; shift 4
if [ "$kind" = orig ]; then D=$A/orig/docs/handoffs/audit-p0-hardening-h1-cookie-context/pruefer; else D=$A/ports; fi
ext=$A/$wt/dist/test; case $pr in a_auth_redirect_ui_e2e.py|a_prod_ui_e2e.py) ext=$A/$wt/dist/chrome;; esac
out=$A/logs/phase0/$pr-$kind-$st${SUFFIX}.txt
cd $D && timeout 1200 $A/tools/run_ns.sh "env KADRI_EXT=$ext $* $A/venv165/bin/python -u $D/$pr" > $out 2>&1
ec=$?
echo "$st $kind $pr${SUFFIX} exit=$ec $(grep -a 'ERGEBNIS' $out | tail -1)" | tee -a $A/logs/phase0/summary.txt
