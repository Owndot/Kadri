#!/bin/bash
# ns.sh <cmd…> – Befehl in eigenem Netz-Namespace (nur Loopback) ausführen: feste Testports kollidieren nicht mit parallelen Läufen
exec unshare -n bash -c 'python3 '"$(dirname "$0")"'/lo_up.py >/dev/null && exec "$@"' ns "$@"
