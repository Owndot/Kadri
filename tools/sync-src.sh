#!/usr/bin/env bash
# Nur Vergleich. Ein expliziter Pfad gilt relativ zum Aufrufer und hat keinen Rückfall.
set -eu
invalid() { printf 'Abgleich nicht möglich: %s\n' "$1" >&2; exit 2; }
(( $# <= 1 )) || invalid 'Aufruf: sync-src.sh [Helper-Repository]'
root=$(cd -- "$(dirname -- "$0")/.." && pwd -P) || invalid 'Projektpfad'
local_src=$root/src
if (( $# )); then
  [[ -n $1 ]] || invalid 'Leerer Pfad'
  other=$1/src
elif [[ -d $root/../video-assistent-helper/src ]]; then
  other=$root/../video-assistent-helper/src
else
  other=$root/../helfer/src
fi

shopt -s nullglob dotglob
for dir in "$local_src" "$other"; do
  [[ -d $dir && ! -L $dir && -r $dir && -x $dir ]] || invalid "$dir"
  files=("$dir"/*.js)
  (( ${#files[@]} )) || invalid "Keine Skriptteile in $dir"
  for file in "${files[@]}"; do
    [[ -f $file && ! -L $file && -r $file ]] || invalid "$file"
  done
done

result=0
for file in "$local_src"/*.js; do
  name=${file##*/}
  if [[ ! -e $other/$name ]]; then
    printf 'Nur Kadri: %q\n' "$name"
  elif cmp -s -- "$file" "$other/$name"; then
    continue
  else
    [[ $? == 1 ]] || invalid "$name"
    printf 'Abweichend: %q\n' "$name"
  fi
  result=1
done
for file in "$other"/*.js; do
  name=${file##*/}
  if [[ ! -e $local_src/$name ]]; then
    printf 'Nur Helper: %q\n' "$name"
    result=1
  fi
done
echo 'Nur Vergleich. Änderungen einzeln prüfen und manuell übernehmen.'
exit "$result"
