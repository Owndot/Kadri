# Reproduktion der [Wiederabnahme](../INDEPENDENT-REVIEW-H1-CONTRACT-CLOSURE.md)

Die Messungen beziehen sich auf f39e466 mit unverändertem Produktcode im Auditcommit. Die Basis-Testfassung entsprach f5616285. Lokale Voraussetzungen waren Linux mit User- und Netzwerk-Namespaces, Chrome for Testing 151.0.7922.34, Python 3.12 mit Playwright, OpenSSL und Node 24. Der Prüfer lädt ausschließlich Testdaten von Loopback. Die verwendeten Suffixe sind Testeingaben aus dem Projekt. Die Browserproben erfordern ein isoliertes Netz, in dem es nur das Loopback-Interface gibt.

## Vorbereitung

Aus dem Auditbranch aufrufen. BROWSER auf die lokale Chrome-Binärdatei setzen. Die separate Basis lässt sich aus Git in einem temporären Verzeichnis bauen.

```bash
A=docs/handoffs/audit-h1-contract-closure-review
D=$(mktemp -d)
mkdir "$D/base" "$D/certs"
git archive f5616285dff023d75cb2e1c36354d4379c5c63ec | tar -x -C "$D/base"
git archive eb50d217fb77d02f10e130a70867fba03c77e242:docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer | tar -x -C "$D"
export BROWSER D KADRI_CHROMIUM="$D/chrome" KADRI_EXT="$PWD/dist/test"
export BASE_EXT="$D/base/dist/test" A2_EXT="$KADRI_EXT" A2_CERTS="$D/certs"
export PYTHONPATH="$PWD/tests:$D"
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
(cd "$D/base" && node tools/build.js --test --test-firefox)
node tools/build.js --test --test-firefox
cmp dist/chrome/background.js dist/test/background.js
(cd dist && find test -type f ! -path '*/_metadata/*' | LC_ALL=C sort | xargs sha256sum | sha256sum)
```

## Kontrollläufe

Jedes Programm einzeln mit seinem Exitcode werten. Das Vergleichsprogramm verwendet die UI-Hilfen des Kandidaten für beide Fassungen. Browserprofil pro Fassung neu, Pfad und Ziel-Cookie pro Gruppe separat. Das synthetische Cookie wird gezielt für den Zielhost gesetzt. Erfasst werden nur Anwesenheit und Abrufmerkmale. Der Prüfer vergleicht zusätzlich jede gespeicherte Datei byteweise mit dem lokalen Clip.

```bash
node "$A/modell.js"
loopback_test python3 "$A/vergleich.py" range
loopback_test python3 "$A/vergleich.py" sites
loopback_test python3 tests/test_h1c_download_contract_ext.py
loopback_test python3 docs/handoffs/h1-contract-closure/gegenproben/vertrag_soll.py
node docs/handoffs/h1-contract-closure/gegenproben/download_soll.js
node tests/h1n_bridge_boundary_check.js chrome/background.js
node tests/h1_bridge_context_check.js chrome/background.js
node tests/type_probe_bridge_check.js chrome/background.js
node tests/download_diag_check.js
node tests/player_priority_check.js
node tests/psl_release_check.js
```

- **sites** prüft das Beibehalten der expliziten Trennungen. Gruppe 0 ist die reguläre Gegenkontrolle mit neu zulässiger Sitzung, 1 die PSL-Trennung, 2–6 die fünf bereits ausdrücklich getrennten Gruppen. Nur bei 0 im Kandidaten ist das Ziel-Cookie erwartet. Je Zweck muss genau ein passender Auftrag mit head/done und genau ein vollständiger HTTP-200-Abruf vorliegen. Im geprüften Stand Exit 1 mit 10 fachlichen FAILs. Ein Abbruch ohne Abschlusszählung zählt nicht.
- **range** erfasst alle Zielanfragen über 6,5 Sekunden, auch mit Range. Reihenfolge ohne, mit, mit, ohne Speicherklick. Servermerkmale, Ressourcentyp aus Chrome DevTools Protocol und Anzahl der Brückenaufträge werden getrennt erhoben. Der erste Lauf lieferte dieselben vier Media-Beobachtungen. Für den dokumentierten zweiten Lauf musste zusätzlich mindestens ein Zielereignis je Fall vorliegen und der Modus no-cors sein.
- **modell.js** wertet definierte Teile aus dist/chrome/content.js einmal mit eingebetteter PSL und einmal mit der unveränderten alten Heuristik aus. Der zweite Teil simuliert eine Porttrennung nach Empfang des Antwortkopfes. Der Text ist eine Beobachtung, kein Sollwert.
- **Mutationen** verwenden die vorhandenen Definitionen V1, V2, V4 und V5 aus [mut3.py](../h1-contract-closure/ergebnisse/werkzeuge/mut3.py). Pro ID in einem eigenen leeren Verzeichnis chrome/{background,prelude}.js, src/080-helper-app.js und vendor/{public_suffix_list.dat,psl.js} mit relativen Pfaden kopieren. Je Ersetzung genau einen Treffer verlangen. Den unveränderten h1n-Prüfer mit dem absoluten Pfad zur kopierten background.js aufrufen. Vergleich der vollständigen 374 Zusicherungen mit dem Kontrolllauf. Keine mutierte Erweiterung installiert.

[Ausgewählte Protokolle und Prüfsummen](messwerte.txt)
