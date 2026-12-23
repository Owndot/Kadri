#!/usr/bin/env bash
# lauf.sh <gebauter Baum> <Kandidatenbaum> <Medienordner> <Pruefer> <Fall,Fall>
# Voraussetzungen wie NACHWEISE.md: HELPER_HOST_DIR, KADRI_CHROMIUM, PLAYWRIGHT_BROWSERS_PATH. Eigener Netz-Namensraum je Lauf.
# BAU=test fuer fb_variante.py, sonst Produktbau (dist/chrome).
set -eu
T=$(cd "$1" && pwd); K=$(cd "$2" && pwd); M=$(cd "$3" && pwd); H=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d)
printf '127.0.0.1 localhost www.kadri-a.test www.kadri-b.test\n' > "$W/hosts"
export HOSTS="$W/hosts" TMPDIR="$W" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$K/tests" KADRI_EXT="$T/dist/${BAU:-chrome}" GA_ONLY="$5" GA_LANG="$M" GA_ANDRO="$M/geraet" GA_HLSJS="$K/vendor/hls.min.js"
unset HTTPS_PROXY HTTP_PROXY ALL_PROXY https_proxy http_proxy all_proxy JAVA_TOOL_OPTIONS || true
exec unshare -Urnm bash -c 'mount --bind "$HOSTS" /etc/hosts && exec python3 "$0" --isolated python3 -u "$1"' "$K/tests/desktop_integration.py" "$H/$4"
