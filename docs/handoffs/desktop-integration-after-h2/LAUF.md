# Integrationslauf auf Linux

Vollständige Git-Historie einschließlich e044acad (Gegenprobe zum Downloadabbruch), eigener Arbeitsbaum auf fe17bab, zwei CPU-Kerne, 8 GiB RAM, beschreibbarer temporärer Speicher, User- und Netzwerk-Namensräume. Python 3.12.14 mit Playwright 1.62.0 und PyYAML, Node 24.22.3 mit Playwright 1.62.1, JDK 21, FFmpeg/ffprobe 7.1.5 mit H.264, OpenSSL, Git, zip und GNU-Werkzeuge. Python- und Node-Playwright müssen denselben Browser finden, einschließlich Aufrufen ohne executablePath. Gemessen mit Chrome for Testing 158.0.8127.88, neuem Headless-Modus und deaktiviertem Proxy. Keine persönlichen Profile.

## Vorbereitung

Die drei npm-Archive getrennt beschaffen oder aus dem lokalen Cache bereitstellen. Der Helper muss als sauberer Checkout des in vendor/dash-harness/SOURCE bezeichneten Standes vorhanden sein. Eigene lokale Pfade für HELPER_SRC und CHROME_BIN setzen. Der vorhandene unveränderte Desktop-Harness kann anstelle eines erneuten Baus verwendet werden. Der Helper-Bau setzt seine eigenen dokumentierten Build-Abhängigkeiten voraus.

```bash
set -eu
export D="$(mktemp -d)"
export HELPER_HOST_DIR="$D/host" S4A_PLAYERS="$D/players" S4A_FIXTURES="$D/fx"
export FIXTURE_MEDIA="$D/media" PLAYWRIGHT_BROWSERS_PATH="$D/pw" KADRI_CHROMIUM="$D/chrome"
export HELPER_SRC CHROME_BIN
test "$(git -C "$HELPER_SRC" rev-parse HEAD)" = 6e553fcb82b437ce0be487233dd35f41958bade6
(cd "$HELPER_SRC" && bash tests/java/channel/build.sh "$HELPER_HOST_DIR")
mkdir -p "$S4A_PLAYERS" "$FIXTURE_MEDIA"
for spec in dashjs@4.7.4 dashjs@5.2.1 shaka-player@4.11.7; do
  (cd "$S4A_PLAYERS"
   archive="$(npm pack --ignore-scripts --silent "$spec")"
   mkdir "${archive%.tgz}"
   tar xzf "$archive" -C "${archive%.tgz}")
done
bash tests/make_s4a_fixtures.sh "$S4A_FIXTURES"
ffmpeg -v error -f lavfi -i testsrc2=size=320x180:rate=24 -t 8 -c:v libx264 -threads 1 -pix_fmt yuv420p -g 48 -movflags +faststart "$FIXTURE_MEDIA/clip.mp4"
cat > "$KADRI_CHROMIUM" <<'SH'
#!/bin/sh
exec "$CHROME_BIN" --headless=new --disable-background-networking --no-proxy-server "$@"
SH
chmod 700 "$KADRI_CHROMIUM"
for exe in chromium-1234/chrome-linux64/chrome chromium_headless_shell-1234/chrome-headless-shell-linux64/chrome-headless-shell; do
  mkdir -p "$PLAYWRIGHT_BROWSERS_PATH/${exe%/*}"
  ln -s "$KADRI_CHROMIUM" "$PLAYWRIGHT_BROWSERS_PATH/$exe"
done
node tools/build.js --test
```

## Start und Auswertung

```bash
rc=0
JOBS=3 python3 tests/desktop_integration.py "$D/run" || rc=$?
python3 tests/desktop_results.py "$D/auswertung" "$D/run"
echo "Status $rc"
```

Ausgabeverzeichnis jeweils neu wählen. Die Programme laufen in eigenen Netz-Namensräumen mit ausschließlich Loopback. Die Liste folgt tests/run_all.sh (jedes test_*.py genau einmal), den Node- und Kanalprüfern, CI-Ergänzungen, DASH-Harness und vollständiger S4a-Matrix. Releaseprozesse, historische Prüfaufträge aus separaten Auditbäumen, alte Stand-Mutationskampagnen, Geräte-, Firefox-, APK- und Signierläufe sind keine Desktop-Chromium-Regression. Die mitgelieferten Node-Prüfer des Firefox-Adapters sind enthalten. Nur mitgelieferte Mutationen in Wegwerfkopien. Der Läufer prüft Player-Hashes, Fixture-Prüfsummen, Helper-Pin, Klassen, Bibliotheken und Bau vor dem Start. Laufzeitkontrollen der Matrix prüfen die echte Kopplung und DASH-Engine.

Ein Rückgabewert ungleich null ist beim historischen Bestand zu erwarten. Programmfilter als weitere Argumente, etwa `test_app_completion_ext`. Für den Basisvergleich denselben Prüfer aus dem geprüften Arbeitsbaum verwenden und die separat gebaute Basis einhängen.

```bash
export PYTHONPATH="$PWD/tests" KADRI_EXT="$BASIS/dist/chrome"
unshare -Urn python3 tests/desktop_integration.py --isolated python3 -u tests/test_app_completion_ext.py
```

Rohdaten privat halten. Sie können temporäre Pfade, synthetische Sitzungswerte und lokale Kanalangaben enthalten. desktop_results.py nimmt bei mehreren Laufverzeichnissen pro Programm den letzten ausgeführten Stand mit identischem Bau. Einzelurteile folgen den Zählern der Programme, einschließlich expliziter Mutationszahlen. Ohne Zähler wird jede ausgegebene OK- oder PASS-Zeile einmal gezählt. Keine Hochrechnung auf interne Assertions. Die TSV-Dateien enthalten keine Rohantworten.
