# Reproduktion der [H1-Abnahme](../INDEPENDENT-REVIEW-H1-TENANT-BOUNDARIES.md)

Im Wurzelverzeichnis des Auditbranches mit vollständiger Git-Historie. Linux, Node 24, Python 3.12 mit Playwright, OpenSSL und lokales Chrome for Testing 151.0.7922.34. Für BROWSER den absoluten Pfad zur lokalen Chrome-Binärdatei exportieren. Die Browserprüfer dürfen nur im isolierten Netzwerk mit Loopback laufen. Die Namen aus der Schutzliste dienen ausschließlich als lokale Testeingaben.

## Aufbau

Die zwei älteren Testfassungen wurden anhand der Prüfsummen des Vor-Audits verifiziert. Sie lassen sich separat aus Git bauen. Die UI-Referenz f5616285 ist älter als die Delta-Basis f39e466.

```bash
set -eu
: "${BROWSER:?Lokalen Chrome-Pfad setzen}"
A=docs/handoffs/audit-h1-tenant-boundaries-review
M=docs/handoffs/h1-tenant-boundaries/gegenproben/mandanten_soll.py
D=$(mktemp -d)
mkdir "$D/certs" "$D/old" "$D/ui"
git archive f39e466d8454ac4153a49b2356b9d8015ebca27c | tar -xC "$D/old"
git archive f5616285dff023d75cb2e1c36354d4379c5c63ec | tar -xC "$D/ui"
git archive eb50d217fb77d02f10e130a70867fba03c77e242:docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer | tar -xC "$D"
P=41c610ef49fd8e411a5773322da1725063873e68
git show "$P:docs/handoffs/audit-h1-contract-closure-review/vergleich.py" > "$D/vergleich.py"
export BROWSER D KADRI_CHROMIUM="$D/chrome" KADRI_EXT="$PWD/dist/test"
export BASE_EXT="$D/ui/dist/test" A2_EXT="$KADRI_EXT" A2_CERTS="$D/certs"
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
cat > "$D/chrome" <<'SH'
#!/bin/sh
exec "$BROWSER" --headless=new --disable-background-networking --no-proxy-server "$@"
SH
chmod 700 "$D/chrome"
sed -i "s|/opt/pw-browsers/chromium|$D/chrome|" "$D/a2_common.py"
loopback_test() {
  unshare -Urn bash -c 'python3 "$D/netns_lo.py" && exec "$@"' bash "$@"
}
(cd "$D/old" && loopback_test node tools/build.js --test --test-firefox)
(cd "$D/ui" && loopback_test node tools/build.js --test --test-firefox)
loopback_test node tools/build.js --test --test-firefox
cmp dist/chrome/background.js dist/test/background.js
(cd dist && find chrome firefox test test-firefox -type f ! -path '*/_metadata/*' | LC_ALL=C sort | xargs sha256sum | sha256sum)
```

Für die Einzelhashes denselben Befehl unter dem jeweiligen dist nur mit dem Verzeichnis test ausführen.

## Prüfungen

```bash
loopback_test node "$A/vergleich.js"
loopback_test node tests/psl_release_check.js
loopback_test node tests/h1p_psl_boundary_check.js
loopback_test node tests/h1t_tenant_boundary_check.js
loopback_test env PYTHONPATH="$D" python3 -u "$M"
loopback_test env PYTHONPATH="$PWD/tests" python3 -u "$D/vergleich.py" sites
rc=0
loopback_test env PYTHONPATH="$D" A2_EXT="$D/old/dist/test" python3 -u "$M" glitch.me,wordpress.com,tumblr.com,neocities.org,b-cdn.net,github.io || rc=$?
test "$rc" -eq 1
```

- [vergleich.js](vergleich.js) liest die Basis aus Git und prüft Regeln und Unterbäume. Nur der Generator läuft zusätzlich mit geänderten Daten in temporären Kopien. Für die Portprüfung stellt die vorhandene Browserattrappe eine andere Antwortadresse bereit. Der Hintergrund bleibt unverändert. Erwartet werden 102 Ablehnungen und 34 erfolgreiche Antworten.
- [Messwerte](messwerte.txt) enthalten die Node-Ausgaben, UI-Zählungen und die verdichteten Serverergebnisse ohne individuelle Anfragemarken. UI-Paare 0 bis 6 sind abc.de, eu.org, wordpress.com, neocities.org, tumblr.com, glitch.me und b-cdn.net. Die Zählung gilt pro vollständigem Brückenabruf. Der Vergleich erfasst Untertitel und Speichern.
- D1 bis D3 prüfen fremde Sitzung, ausdrücklich anonymen Abruf und eigenes CDN. W1 bis W4 prüfen Weiterleitungen zu Geschwister, Endung und eigenem CDN sowie anonym zum Geschwister. E1 prüft die Endung selbst. Nur der letzte Lauf soll scheitern. Zusätzlich zum Exitcode müssen genau die 20 markierten Einzelfälle der Basis und die Nachzählung fehlschlagen, bei null INVALID. Ein abgebrochener Lauf zählt nicht.
