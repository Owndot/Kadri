#!/bin/bash
# isoliertes Netz (nur Loopback), xvfb; KADRI_EXT, BASE_EXT, PYTHONPATH durchreichen
exec unshare -n bash -c "python3 <pruefer>/netns_lo.py >/dev/null && env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u NO_PROXY -u no_proxy -u ALL_PROXY KADRI_EXT=$KADRI_EXT BASE_EXT=$BASE_EXT PYTHONPATH=$PYTHONPATH KADRI_CHROMIUM=<chromium> xvfb-run -a -s '-screen 0 1280x900x24' $*"
