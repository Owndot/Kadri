#!/usr/bin/env bash
# Auch für die Gegenprobe mit einem alten Skript ausschließlich in Wegwerfverzeichnissen.
set -eu
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
repo=$tmp/kadri
helper="$tmp/anderer Stand"
mkdir -p "$repo/tools" "$repo/src" "$helper/src" "$tmp/helfer/src"
cp -- "$(dirname -- "$0")/../tools/sync-src.sh" "$repo/tools/"
cd "$tmp"
printf 'a' > kadri/src/a.js
printf 'a' > helfer/src/a.js
printf 'a' > "$helper/src/a.js"
snapshot() {
  find kadri/src helfer/src "$helper/src" -printf '%p %y %l %T@\n' | sort
  find kadri/src helfer/src "$helper/src" -type f -exec sha256sum -- {} + | sort
}
expect() {
  local before code=0
  before=$(snapshot)
  bash kadri/tools/sync-src.sh "${@:2}" >report 2>&1 || code=$?
  [[ $before == "$(snapshot)" ]] || { echo "FAIL $1: Dateien verändert"; exit 1; }
  [[ $code == "$1" ]] || { cat report; exit 1; }
  echo "OK $code ${2:-Standard}"
}
printf 'Kadri' > kadri/src/eigen.js
expect 1 "$helper"
printf 'Kadri' > "$helper/src/eigen.js"
printf 'Kadri' > helfer/src/eigen.js
expect 0
expect 0 'anderer Stand'
expect 2 fehlt
printf 'b' > "$helper/src/a.js"
printf 'c' > 'kadri/src/nur hier.js'
printf 'd' > "$helper/src/neu.js"
expect 1 "$helper"
for text in 'Abweichend: a.js' 'Nur Kadri: nur\ hier.js' 'Nur Helper: neu.js'; do grep -Fxq "$text" report; done
ln -s a.js "$helper/src/link.js"
expect 2 "$helper"
mkdir -p leer/src
expect 2 leer
mkdir kadri/src/ordner.js
expect 2
