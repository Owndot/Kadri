# Nachweise zum [H1-Abschlussaudit](../INDEPENDENT-REVIEW-H1-FINALIZATION.md)

[Messwerte](messwerte.txt) sind ein bereinigter Auszug. Die beiden Zusatzprüfer reproduzieren den Befund am festen Stand. Sie erwarten die beobachteten Antworten und melden am Ende jeweils Exit 1 für die Vertragsabweichungen. Eine abgebrochene Assertion ohne Abschlusszählung ist kein Nachweis. Nach einer Korrektur die alten Beobachtungen als historische Referenz behalten und die neue Sollmatrix separat prüfen.

## Aufbau

Ab Repositorywurzel des Auditcommits. Dessen Elterncommit ist der Prüfstand. Benötigt werden Node 24, Python 3.12 mit Playwright, OpenSSL, Linux mit isoliertem Loopback, eine lokale Chrome-for-Testing-Binärdatei als `BROWSER` und für den Resettest der bereits gebaute lokale Helper-Harness `HELPER_HOST_DIR` zu `6e553fc`. Alle Hostnamen einschließlich der PSL-Beispiele werden ausschließlich lokal aufgelöst. Keine fremden Konten, externen Dienste oder persönlichen Browserprofile verwenden.

```bash
D=$(mktemp -d)
A=docs/handoffs/audit-h1-finalization-review
git archive eb50d217fb77d02f10e130a70867fba03c77e242:docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer | tar -x -C "$D"
mkdir "$D/certs"
export BROWSER KADRI_CHROMIUM="$D/chrome" KADRI_EXT="$PWD/dist/test"
export A2_EXT="$KADRI_EXT" A2_CERTS="$D/certs" PYTHONPATH="$D"
unset H1_RELAY_N HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
cat > "$D/chrome" <<'SH'
#!/bin/sh
exec "$BROWSER" --headless=new --disable-background-networking --no-proxy-server "$@"
SH
chmod 700 "$D/chrome"
sed -i "s|/opt/pw-browsers/chromium|$D/chrome|" "$D/a2_common.py"
loopback_test() {
  unshare -Urn bash -c 'python3 "$PYTHONPATH/netns_lo.py" && exec "$@"' bash "$@"
}
node tools/build.js --test --test-firefox
cmp dist/test/background.js dist/chrome/background.js
(cd dist && find test -type f ! -path '*/_metadata/*' | LC_ALL=C sort | xargs sha256sum | sha256sum)
```

Testbaum wie im Handoff `e337c0c871fc3dd10dc6bfd75b6b579cde21f78b359df757980cf2687964941b`. Zwischen Chrome-Produkt und Test unterscheidet sich ohne Browser-Metadaten nur content.js. Am historischen Treiber wurde ausschließlich der Browserstarter angepasst. Die alten Prüfer und ihre Ergebnisse bleiben unverändert.

## Einzelaufrufe mit getrennten Exitcodes

```bash
loopback_test python3 "$D/g1_psl_e2e.py"
loopback_test python3 "$D/g1b_target_creds_e2e.py"
loopback_test python3 "$A/vertrag.py"
node "$A/download.js"
loopback_test python3 tests/h1_relay_series.py
loopback_test python3 tests/test_h1_trusted_tap_ext.py
loopback_test python3 tests/test_h1f_bfcache_ext.py
loopback_test python3 tests/test_h1f_diag_reset_ext.py
loopback_test python3 tests/test_h1_cookie_context_ext.py
node tests/psl_release_check.js
node tests/h1p_psl_boundary_check.js
node tests/h1_bridge_context_check.js chrome/background.js
node tests/h1n_bridge_boundary_check.js chrome/background.js
node tests/type_probe_bridge_check.js chrome/background.js
```

- [vertrag.py](vertrag.py) verwendet den unabhängigen a2-Server, eigene Messmarken je Schritt, getrennte Kontrollnavigation und eine abschließende Nachzählung. 36 Kettenfälle, 16 Direktfälle, zwei Fälle mit abweichender Site-Zuordnung und drei Eingaben vor dem Prelude. Die 11 Antworten auf `false` zählen nur die drei Direktgruppen. Der historische g1b-Fall hat vorab Cookies und HTTP Basic am Ziel. Die Meldung „anonymous“ setzt eine beobachtete Anfrage ohne Cookie, Authorization oder Proxy-Authorization voraus.
- [download.js](download.js) liest Originalfunktionen aus vier Quelldateien. Für die aktive gültige Auswahl ersetzt es Netzwerk und UI durch Zähler. Die Fehler stammen aus dem Hintergrund, der Prelude reicht sie über das Feld error weiter. Die Beobachtung endet beim Aufruf der Seitenfunktion.
- Beim Relais liegt der gemeinsame Bereitschaftszeitraum jetzt bei 25 Sekunden, früher gab es zwei getrennte Zeitgrenzen von 20 Sekunden. Im eigenen Lauf lagen die Messwerte bei 793–887 ms. Die Seite erreichte in allen 20 Fällen die Probe nach dem Tipp. Zusätzlich die Felder tap, afterTap, bridge und probes mit der [Entwicklerreihe 2](../h1-finalization/ergebnisse/relais/relay-reihe2-nachweis.txt) verglichen.
- BFCache-Kürzel K ohne Zwischenabruf, P mit Seitenabruf, S mit Sitzungsabruf, N mit anonymem Abruf, R mit Regeländerung allein. Bei S/N/R sind die Kontrollen für das neu geladene Dokument gültig. Die Wiederherstellung bleibt INVALID.

## Mutationen und übernommene Nachweise

Die letzte Tabelle der [Messwerte](messwerte.txt) nennt je Mutation den Prüfer, dessen Exitcode, die Zahl fehlgeschlagener Zusicherungen und ein Beispiel. Für die Reproduktion je ID in einem leeren temporären Verzeichnis die Dateien chrome/background.js, src/080-helper-app.js und vendor/{psl.js,public_suffix_list.dat} unter ihren relativen Pfaden kopieren. Die Daten aus `tests/h1n_mutation_check.py` nach Import verwenden (`P.M[ID][0]`, einschließlich der Portierungen). C1, C3 und C5 stammen aus der [Vertragsmatrix](../h1-finalization/ergebnisse/gegenproben/mut_vertrag.py). Je Ersetzung genau einen Treffer verlangen. Den unveränderten Node-Prüfer aus der Repositorywurzel mit dem absoluten Pfad zur kopierten background.js aufrufen. Keine mutierte Erweiterung installieren.

- h1ctx entspricht h1_bridge_context_check.js (209 Kontrollen), h1nb entspricht h1n_bridge_boundary_check.js (330). Gewertet wurde ein Wechsel von OK zu FAIL bei gleichem Nenner. Die Tests lesen die kopierten Dateien direkt. Keine allgemeine Aussage zur Aktivierung in gebauten Browserartefakten.
- G2 und R1 passen im h1n-Treiber je einmal, im älteren h1-Treiber fehlen die passenden Texte. G3 und S1 blieben im alten Kontextmodell grün. Vorab ergänzte h1nb-Zusicherungen zur Fremddiagnose und zum Platzhalterknoten erkannten sie. Bei H1-C1 passte der alte iframe-Name nicht mehr. Drei Kopfprüfungen schlugen fehl. Ein separater Wiederholungslauf mit dem aktualisierten Namen „iframe, ausdrücklich anonym“ bestätigte den Befund. Diese Zuordnung erfolgte nach Sichtung des ersten Laufs.
- Übernommen aus den [Entwicklerprotokollen](../h1-finalization/ergebnisse/) wurden g7 (8/8), PSL-Browser (143/143), Weiterleitungsgrenze (298/298, IPv6 ausgenommen), Weiterleitungs-UI (25/25), C8 sowie die gezielte Regression. Unveränderte Abbruch- und Neustartpfade stützen sich zusätzlich auf das Vor-Audit. Die vollständige Regression, Player- und Helper-Matrix wurden nicht wiederholt. Keine Aussage zu anderen Plattformen, allgemeinem IPv6, NTLM/Negotiate oder Proxy-Authentifizierung.
