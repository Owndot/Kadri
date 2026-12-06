#!/bin/bash
# e2e.sh <worktree> <ext-subdir> <test.py> <logname>
S=<S>
W=$1; EXT=$2; T=$3; L=$4
$S/ns.sh $W/tests env KADRI_EXT=$W/dist/$EXT KADRI_PROD_EXT=$W/dist/chrome KADRI_CHROMIUM=/opt/pw-browsers/chromium timeout 3600 xvfb-run -a python3 -u $T > $S/audit/ergebnisse/$L.txt 2>&1
echo "EXIT $?" >> $S/audit/ergebnisse/$L.txt
