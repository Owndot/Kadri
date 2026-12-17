# Lokale Wiederholung

[Urteil](../INDEPENDENT-REVIEW-H2-H3-INTEGRATED-HARDENING.md) · [Bereinigte Beobachtungen](messwerte.txt)

Aus der Wurzel des Auditbranches. Linux mit User- und Netzwerk-Namespaces, Node 24, Python 3.12 mit Playwright, FFmpeg, OpenSSL, JDK 21 und Chrome for Testing 158.0.8127.88. Absolute Pfade BROWSER und HELPER_HOST_DIR setzen. Letzterer ist der vorhandene Desktop-Testbau aus Owndot/video-assistent-helper bei `6e553fcb82b437ce0be487233dd35f41958bade6` mittels `tests/java/channel/build.sh`. Die 46 Klassen aus dash und dashdl waren nach separater Neuübersetzung mit javac --release 17 bytegleich. Benötigte frühere Auditobjekte aus Kadri sind unten gepinnt.

## Aufbau

```bash
set -eu
: "${BROWSER:?}" "${HELPER_HOST_DIR:?}"
export HELPER_HOST_DIR BROWSER
D=$(mktemp -d)
A=docs/handoffs/audit-h2-h3-integrated-hardening
P=docs/handoffs/h2-h3-integrated-hardening/gegenproben
mkdir "$D/base"
git archive 9f0502fe22b7f0ccd5994f4b842df95ad3c64356 | tar -xC "$D/base"
git archive 4d39227d997ee87a13a2d54c73aa689ef63f09c9:docs/handoffs/audit-p0b-evidence-nogo-recheck | tar -xC "$D"
git show eb50d217fb77d02f10e130a70867fba03c77e242:docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer/netns_lo.py > "$D/lo.py"
git show 82ffe8c829852392f157e0c04a6cbb8c8b64ce93:docs/handoffs/audit-p0b-dash-evidence/auditchecks/make_b1_fixtures.sh > "$D/b1.sh"
export D PYTHONPATH="$PWD/tests" KADRI_CHROMIUM="$D/chrome" KADRI_EXT="$PWD/dist/test"
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
cat > "$D/chrome" <<'SH'
#!/bin/sh
exec "$BROWSER" --headless=new --disable-background-networking --no-proxy-server "$@"
SH
chmod 700 "$D/chrome"
loopback_test() {
  unshare -Urn bash -c 'python3 "$D/lo.py" && exec "$@"' bash "$@"
}
(cd "$D/base" && loopback_test node tools/build.js --test --test-firefox)
loopback_test node tools/build.js --test --test-firefox
loopback_test ffmpeg -loglevel error -f lavfi -i color=c=red:s=352x198:r=25:d=16 -c:v libvpx-vp9 -speed 6 -movflags +faststart "$D/other.mp4"
```

## H2 und MP4

```bash
for root in "$PWD" "$D/base"; do
  loopback_test env KADRI_EXT="$root/dist/chrome" python3 -u "$A/produkt.py" "$D/other.mp4" normal auth-ok own-swap auth-swap own-list auth-list redirect changed pair twin auth-tenant
done
node "$A/kontext.js"
node "$A/drossel.js"
loopback_test python3 -u "$A/speicher.py"
for t in h2_probe_throttle h2_scope_bg h2_scope_hook type_probe_bridge h1t_tenant_boundary; do
  loopback_test node tests/${t}_check.js
done
loopback_test env KADRI_PROD_EXT="$PWD/dist/chrome" python3 tests/test_p0a_auth_prod_ext.py
for t in h2_media_scope_ext h1n_redirect_ui_ext p0a_auth_type_probe p0a_auth_probe_binding dl_sheet; do
  loopback_test python3 -u tests/test_${t}.py
done
```

- **produkt.py** ist eine Messreihe. Exit 0 bedeutet vollständig. Die Gegenbeispiele separat auswerten. CDP liest den Player im geschlossenen Shadow-DOM. Die Testseite läuft vor jedem echten Tipp über eine eigene lokale HLS-Liste. Damit hat Chromium keine identische progressive Datei aus dem Seitenvideo im Mediencache. Das eigene Original hat separate Stücknamen. Nach dem Zählerreset werden Origin, Range und Zielrolle getrennt erfasst. Die Erweiterungsprobe ist am festen Range ohne Seiten-Origin und beim Positivfall zusätzlich am synthetischen Cookie erkennbar. Geprüft wird die Anwesenheit, keine Cookie-Werte. native bezeichnet je Ziel Elementverkehr, keine sichere Zuordnung zu einem einzelnen Element. Die Zeilen zeigen Quelle gesetzt, dekodierte Breite, Zeitfortschritt, aktuelle Regelzahl und Servereingänge. Fehlende Zähler sind null. Die Regelzahl nach einem Abbruch beweist allein keine vorherige Sperre.
- **kontext.js** kombiniert die Portattrappe des Projekts mit echten Ausschnitten des Ladepfads. HLS-Fähigkeit, Regelantwort, Vorschauzustand und Element sind simuliert. **drossel.js** verwendet getrennte VM-Kontexte, eine gemeinsame Speicherattrappe und eine steuerbare Uhr.
- **speicher.py** führt test_mp4 unverändert aus, unterdrückt Rohmeldungen und klassifiziert den bereits von der Originalprüfung gelesenen Wert. Session und Regelanzahl sind gesonderte Stichproben. Unter Last erneut mit eigenem Netzwerk pro Prozess und gleichzeitigem Medien-, Downloadblatt- und DASH-Lauf ausführen. Keine optimierte Python-Ausführung. Rohprotokolle der regulären Prüfer lokal halten.

## H3

```bash
loopback_test bash "$D/b1.sh" "$D/fx"
javac -cp "$HELPER_HOST_DIR/classes" -d "$D" "$D/checks/HelperProj.java"
for r in "$D/base" "$PWD"; do
  loopback_test python3 "$D/checks/y_b3_contract.py" "$r" "$D/fx" || echo "B3 Exit $?"
  loopback_test python3 "$A/browser.py" "$P/h3_kombi_projections.py" "$r" "$HELPER_HOST_DIR" "$D" "$D/mpd" || echo "Projektionen Exit $?"
  loopback_test python3 "$D/checks/y_exit_probe.py" "$r" || echo "Exitprobe $?"
done
loopback_test python3 tests/exit_contract_check.py
for t in dash_epoch_b3 dash_bind; do loopback_test node tests/${t}_check.js; done
for t in dash_bind dash_msg dash_urlparam dash_wrong_video; do loopback_test python3 tests/test_${t}.py; done
loopback_test python3 "$A/browser.py" tests/h3_dash_budget_check.py
loopback_test python3 "$A/laufzeit.py" "$D/base" "$PWD"
```

Die drei Vergleichsprogramme sollen auf der Basis jeweils Exit 1 liefern. Bei y01 ausdrücklich vier Paare und drei Bindungen auf dem Kandidaten verlangen. browser.py wählt für Prüfer ohne Browserparameter denselben lokalen Browser. Die letzten zwei Programme einzeln ohne weitere Last ausführen. laufzeit.py übernimmt die Fixtures und die Reihenfolge der Stufen des Entwicklerprüfers, ergänzt ein kleines Manifest, wechselt die Reihenfolge der Stände und erfasst alle fünf Ergebnisse sowie die Gesamtdauer einschließlich der separaten Vorprüfung.

**Mutationen** nur in einer entpackten Wegwerfkopie von 85cc6d0. Die exakten Ersetzungen H3-9 und H2-11 aus [mut5.py](../h2-h3-integrated-hardening/ergebnisse/werkzeuge/mut5.py) einzeln anwenden. Für H3-9 Testfassung neu bauen und test_dash_bind.py mit KADRI_EXT der Kopie starten. Für H2-11 den temporären Hintergrund als einziges Argument an h2_probe_throttle_check.js geben. Den jeweiligen Fehlernamen gegen die unveränderte Kontrolle prüfen.
