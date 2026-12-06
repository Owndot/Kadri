#!/bin/bash
# eigene Mutationen Y1–Y9 (CTRL zuerst) in eigenem Netz-Namespace
cd ${AUDIT_DIR:?} && AUDIT_DIR=${AUDIT_DIR:?} HELPER_HOST_DIR=${AUDIT_DIR:?}/harness ${AUDIT_DIR:?}/tools/ns.sh python3 -u ${AUDIT_DIR:?}/auditchecks/y_own_mutations.py ${AUDIT_DIR:?}/end c525dddde973aab7d6cfe4167f433e71eaa3d75d ALL > ${AUDIT_DIR:?}/logs/ymut-all.log 2>&1; echo "exit $? $(date +%T)" >> ${AUDIT_DIR:?}/logs/ymut-all.log
