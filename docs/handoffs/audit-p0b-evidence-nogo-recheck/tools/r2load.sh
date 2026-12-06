#!/bin/bash
# r2 unter paralleler Last (Regression + Mutationslauf laufen gleichzeitig): je Stand 3×
for i in 1 2 3; do for v in end base; do ${AUDIT_DIR:?}/tools/matrix2.sh r2load-$i $v r2; done; done
