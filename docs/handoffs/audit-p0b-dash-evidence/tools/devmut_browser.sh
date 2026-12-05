#!/bin/bash
# Entwicklermutationen mit Browserprüfern, je Mutation eigener Netz-Namespace (sequenziell)
cd ${AUDIT_DIR:?}/../kadri-fresh
for id in M1 M2 M6 M7 MB1a MB1b MB2 MB3a MB3b MB4 MA1 MA2 MA3 MA4 MA5 N6 N7 N8; do
  AUDIT_DIR=${AUDIT_DIR:?} P0B_END=085c79db43304382e75c3189f86938f4dbce7288 HELPER_HOST_DIR=${AUDIT_DIR:?}/harness KADRI_CHROMIUM=/opt/pw-browsers/chromium     ${AUDIT_DIR:?}/tools/ns.sh python3 -u tests/p0b_mutation_check.py $id >> ${AUDIT_DIR:?}/logs/mutdev/browser-part.log 2>&1
  echo "FERTIG $id $(date +%T)" >> ${AUDIT_DIR:?}/logs/mutdev/browser-part.log
done
echo "ALLE FERTIG" >> ${AUDIT_DIR:?}/logs/mutdev/browser-part.log
