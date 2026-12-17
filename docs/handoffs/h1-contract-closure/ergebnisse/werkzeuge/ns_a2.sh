#!/bin/bash
# isoliertes Netz (nur Loopback), xvfb, a2-Treiber im PYTHONPATH
exec unshare -n bash -c "python3 <scratch>/audit/docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer/netns_lo.py >/dev/null && env -u HTTPS_PROXY -u HTTP_PROXY -u https_proxy -u http_proxy -u NO_PROXY -u no_proxy -u ALL_PROXY PYTHONPATH=<scratch>/audit/docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer A2_EXT=$A2_EXT A2_CERTS=<scratch>/certs xvfb-run -a -s '-screen 0 1280x900x24' $*"
