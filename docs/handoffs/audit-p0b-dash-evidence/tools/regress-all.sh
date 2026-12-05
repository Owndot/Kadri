#!/bin/bash
export AUDIT_DIR=${AUDIT_DIR:?}
${AUDIT_DIR:?}/tools/regress.sh end ${AUDIT_DIR:?}/end ${AUDIT_DIR:?}/ext/end-test ${AUDIT_DIR:?}/ext/end-prod
${AUDIT_DIR:?}/tools/regress.sh basex ${AUDIT_DIR:?}/basex ${AUDIT_DIR:?}/ext/basex-test ${AUDIT_DIR:?}/ext/basex-prod
