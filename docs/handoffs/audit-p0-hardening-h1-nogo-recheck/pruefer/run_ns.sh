#!/bin/bash
# Führt einen Prüfer im isolierten Netz-Namespace (nur Loopback) unter xvfb aus; Proxy-Variablen entfernt.
D=$(dirname "$(readlink -f "$0")")
exec unshare -n bash -c "export A2_EXT=$A2_EXT A2_CERTS=$A2_CERTS A2_CLIP=$A2_CLIP A2_FH=$A2_FH A2_ONLY=$A2_ONLY; python3 $D/netns_lo.py >/dev/null && env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u NO_PROXY -u no_proxy -u ALL_PROXY xvfb-run -a -s '-screen 0 1280x900x24' $*"
