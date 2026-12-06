#!/bin/bash
# Vollmatrix seriell: End, Basis, dann p1 je 5x pro Stand
export AUDIT_DIR=/home/user/audit/w
T=$AUDIT_DIR/tools/matrix2.sh
$T full end; $T full base
for i in 1 2 3 4 5; do $T p1-$i end p1; $T p1-$i base p1; done
echo "MATRIXALL FERTIG $(date +%T)" >> $AUDIT_DIR/logs/matrix/summary.txt
