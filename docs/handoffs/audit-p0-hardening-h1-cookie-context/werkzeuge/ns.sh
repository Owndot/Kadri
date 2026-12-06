#!/bin/bash
# Führt einen Befehl in einem eigenen Netz-Namespace (nur Loopback) aus; Proxy-Variablen werden entfernt.
exec unshare -n bash -c 'ip link set lo up; unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy; cd "$0"; exec "$@"' "$@"
