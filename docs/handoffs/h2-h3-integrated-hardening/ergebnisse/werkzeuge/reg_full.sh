#!/bin/bash
# vollständige Browserregression; $1 Ausgabeordner (absolut), $2 Repo (Standard Kadri); je Prüfer eigenes Netz, 3 parallel
S=<scratch>; O=$1; R=${2:-<repo>}; mkdir -p $O
one() {
  t=$1; s=$(date +%s)
  cd $R/tests
  timeout -k 15 1500 env KADRI_EXT=$R/dist/test HELPER_HOST_DIR=$S/helperbuild H1N_ACCEPT_NO_IPV6=1 $S/ns.sh python3 -u $t > $O/${t%.py}.txt 2>&1; c=$?
  echo "$c $t $(grep -E '^(ERGEBNIS|SUMMARY|RESULT)' $O/${t%.py}.txt | tail -1) FAIL=$(grep -cE '^ *FAIL' $O/${t%.py}.txt) INVALID=$(grep -cE '^ *(INVALID|UNGÜLTIG)' $O/${t%.py}.txt) $(( $(date +%s)-s ))s"
}
export -f one; export O S R
cat ${3:-$S/reg_full.list} | xargs -P3 -I{} bash -c 'one {}'
echo FERTIG
