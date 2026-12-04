#!/bin/bash
# nodeall.sh <worktree> <logdir> – alle Node-Prüfer (tests/*_check.js, tests/channel/*_check.js), eine Zeile je Programm
S=${AUDIT_DIR:-/tmp/kadri-audit}
WT=$1; LD=$2; mkdir -p $LD; cd $WT
export HELPER_HOST_DIR=$S/harness CHANNEL_DIST_DIR=$S/ext/kadri-test KADRI_CHROMIUM=/opt/pw-browsers/chromium
for f in tests/*_check.js tests/channel/*_check.js; do
  b=$(basename $f .js); args=(); flags=()
  case $b in
    guard_check|type_probe_bridge_check) args=(chrome/background.js);;
    ff_net_check) args=(firefox/background.js);;
    pip_lifecycle_check) flags=(--expose-gc);;
    proxy_memory_check) flags=(--max-old-space-size=32 --expose-gc);;
  esac
  t0=$SECONDS; timeout -k 10 600 xvfb-run -a node "${flags[@]}" $f "${args[@]}" > $LD/$b.log 2>&1; c=$?
  printf '%-40s exit=%-3s %4ss %s\n' "$b" "$c" "$((SECONDS-t0))" "$(grep -E 'ERGEBNIS|PASS|bestanden|[0-9]+/[0-9]+' $LD/$b.log | tail -1 | cut -c1-90)"
done
