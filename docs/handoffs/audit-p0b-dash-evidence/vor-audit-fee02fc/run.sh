#!/bin/bash
# run.sh <worktree> <ext-dir> <test.py> [args]  – Erweiterungsprüfer in Xvfb mit Chrome for Testing
S=${AUDIT_DIR:-/tmp/kadri-audit}
WT=$1; EXT=$2; T=$3; shift 3
cd "$WT/tests" && KADRI_EXT=$EXT KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness timeout 1500 xvfb-run -a python3 -u "$T" "$@"
