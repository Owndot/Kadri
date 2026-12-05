#!/bin/bash
# eigene Mutationen (CTRL + OM*) in eigenem Netz-Namespace
cd ${AUDIT_DIR:?} && AUDIT_DIR=${AUDIT_DIR:?} ${AUDIT_DIR:?}/tools/ns.sh python3 -u ${AUDIT_DIR:?}/auditchecks/x_own_mutations.py ${AUDIT_DIR:?}/../kadri-fresh 085c79db43304382e75c3189f86938f4dbce7288 ALL > ${AUDIT_DIR:?}/logs/omut-all.log 2>&1; echo "exit $?" >> ${AUDIT_DIR:?}/logs/omut-all.log
