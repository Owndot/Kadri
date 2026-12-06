#!/bin/bash
# Entwicklermutationen (tests/p0b_mutation_check.py am End-Stand) – frischer CTRL und alle 51 Mutationen, eigener Netz-Namespace
cd ${AUDIT_DIR:?}/end && AUDIT_DIR=${AUDIT_DIR:?} P0B_END=c525dddde973aab7d6cfe4167f433e71eaa3d75d HELPER_HOST_DIR=${AUDIT_DIR:?}/harness KADRI_CHROMIUM=/opt/pw-browsers/chromium \
  ${AUDIT_DIR:?}/tools/ns.sh python3 -u tests/p0b_mutation_check.py ALL > ${AUDIT_DIR:?}/logs/devmut-all.log 2>&1
echo "exit $? $(date +%T)" >> ${AUDIT_DIR:?}/logs/devmut-all.log
