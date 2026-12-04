#!/bin/bash
# suite.sh <worktree> <ext-dir> <logdir> <tests...>  – führt Prüfer nacheinander aus, eine Ergebniszeile je Prüfer
S=${AUDIT_DIR:-/tmp/kadri-audit}
WT=$1; EXT=$2; LD=$3; shift 3; mkdir -p $LD
for t in "$@"; do
  t0=$SECONDS
  (cd "$WT/tests" && KADRI_EXT=$EXT KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness timeout -k 15 900 xvfb-run -a python3 -u "$t") > "$LD/${t%.py}.log" 2>&1; code=$?
  res=$(grep -E '^ERGEBNIS' "$LD/${t%.py}.log" | tail -1); nf=$(grep -cE '^\s*FAIL' "$LD/${t%.py}.log")
  printf '%-44s exit=%-3s %5ss fail=%-3s %s\n' "$t" "$code" "$((SECONDS-t0))" "$nf" "$res"
done
