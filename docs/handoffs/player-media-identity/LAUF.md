# Wiederholung für Claude Opus

## Lokale Voraussetzungen

Aus einer separaten sauberen Kopie mit vollständiger Produkthistorie arbeiten. Die Auditobjekte `a32a865789ad6ee558c912545a3b9db132274f4c` und `b5bc2c9460c263a4dc1e8cb85dbdcbc075dc8ca5` müssen lokal lesbar sein. Die Auditbranches bleiben außerhalb der Abstammung. Aus [LAUF.md zur Integration](../desktop-integration-after-h2/LAUF.md) nur die Vorbereitung für Werkzeuge, Playwright, S4a einschließlich Prüfsummen, Browser und Helper übernehmen. Hier liefen Linux mit zwei CPU-Kernen, Python 3.12.14, Node 24.22.3, FFmpeg 7.1.5, OpenJDK 21, Chrome for Testing 158.0.8127.88 und der unveränderte Desktop-Harness mit Helper `6e553fcb82b437ce0be487233dd35f41958bade6`. HLS-Remux im Desktop-Harness ist eine Nachbildung. Für reproduzierbare Segment- und Dateinachweise zählen die wirklichen Anfragen und bei MP4 zusätzlich die gespeicherten Bytes.

Pro Programm ein eigenes temporäres Profil, unshare mit User- und Netzwerk-Namensraum, ausschließlich Loopback. Der hier gesperrte Bind-Mount der Hosts-Datei wurde durch eine private JVM-Hostsdatei ersetzt. Die Browser benutzen ihre lokalen Resolver-Regeln. Keine realen Sitzungen oder Medien einsetzen. Alle Rohdaten außerhalb der Arbeitskopie halten.

## Gemeinsamer Stand

Die folgenden Befehle setzen die vorbereitete Shell voraus. Das Verzeichnis der Übergabe wird vor dem Checkout außerhalb der Arbeitskopie gesichert, damit die Skripte bei jedem Stand verfügbar bleiben.

```bash
set -eu
export OUT="$(mktemp -d)"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/tests"
export KADRI_PRODUCT_COMMIT=44c4b678dc457210245a4b272b9fa902dda67653
export KADRI_HLS_FIXTURES="$OUT/fixtures"
export GA_LANG="$OUT/lang"
unset KADRI_REPEAT_OF
AUDIT=a32a865789ad6ee558c912545a3b9db132274f4c
git archive fix/player-media-identity docs/handoffs/player-media-identity | tar -x -C "$OUT"
E="$OUT/docs/handoffs/player-media-identity"
git switch --detach 10d900aa41260629175056a34dd1a6fd828a38cb
test -z "$(git status --porcelain)"
git diff --exit-code "$KADRI_PRODUCT_COMMIT" -- src chrome firefox channel vendor tools package.json
python3 tests/hls_reopen_fixture.py "$KADRI_HLS_FIXTURES"
git show "$AUDIT:docs/handoffs/audit-player-download-android-readiness/medien.sh" > "$OUT/medien.sh"
bash "$OUT/medien.sh" "$GA_LANG" .
(cd "$GA_LANG" && sha256sum --quiet -c "$E/audit-medien.sha256")
(cd "$KADRI_HLS_FIXTURES" && sha256sum --quiet -c "$OLDPWD/docs/handoffs/player-download-android-readiness/medien.sha256")
node tools/build.js --test
sha256sum --quiet -c "$E/bau.sha256"
JOBS=4 python3 tests/desktop_integration.py "$OUT/first" $(cat tests/identity-programs.txt) || echo 'Einzelurteile prüfen'
git switch --detach 68bee404436221982bd3fdeb8c444ac520da815e
sha256sum --quiet -c "$E/bau.sha256"
python3 tests/desktop_integration.py "$OUT/extra" test_hls_identity_download_ext
python3 tests/desktop_results.py "$OUT/initial" "$OUT/first" "$OUT/extra"
```

Für einen neuen Lauf mit weniger Last auf zwei Kernen den Prüferstand 3a31073 bereits vor dem gemeinsamen Lauf auschecken und JOBS=2 verwenden. Dort läuft die 60-Sekunden-Messung seriell. Dadurch ändert sich der Prüferstand. Die 144-Sekunden-Medien entstehen in einem temporären Verzeichnis aus dem versionierten Rezept und synthetischen Quellen. Unterschiedliche FFmpeg-Versionen können unterschiedliche Bytes liefern.

## Unabhängige Referenz und Gegenmutationen

```bash
for part in url kombi app document identity mute notice
do
  rc=0
  python3 "$E/nachprobe.py" "$part" > "$OUT/$part.log" 2>&1 || rc=$?
  printf '%s Exit %s\n' "$part" "$rc"
  grep -E '^(STATUS|ERGEBNIS|FAIL|INVALID)' "$OUT/$part.log" || true
done
```

Die Auditdateien werden bytegetreu aus dem separaten Commit gelesen. Sie importieren gemeinsame Prüfhelfer aus der aktuellen Arbeitskopie. Die Hilfsdatei verändert bei den vier Gegenmutationen jeweils genau eine Stelle einer temporären Baukopie. Die Fälle mit alten Sollwerten oder gezielten Defekten **müssen** abweichen. Der Prozessstatus allein genügt nicht. Für die rote Referenz aus demselben Verzeichnis ein separates Produkt bauen und die gemeinsamen Prüfhelfer des Ausgangsstands verwenden.

```bash
git worktree add --detach "$OUT/base" a2deb7155091fe179aba7930f87c520dafda443c
(
  cd "$OUT/base"
  node tools/build.js --test
  python3 "$E/nachprobe.py" url url-mp4,url-gross,zu-url,naechster,datei-tausch > "$OUT/red1.log" 2>&1 || true
  python3 "$E/nachprobe.py" url zurueck-app,url-wieder-vorgeladen,recover-app > "$OUT/red2.log" 2>&1 || true
  python3 "$E/nachprobe.py" kombi url-menue > "$OUT/red3.log" 2>&1 || true
  python3 "$E/nachprobe.py" app > "$OUT/red4.log" 2>&1 || true
)
```

## Auswertung

Die drei B1-Tabellen geben Erstlauf, vollständige Versuchsfolge und jeweils letzten Stand getrennt wieder. Der Export prüft Protokoll- und Eingabehashes, unveränderte Arbeitsstände, gemeinsame Produkt- und Bauidentität sowie Vorgängerbeziehungen. Ohne Log und Einzelurteil ist Exit 0 kein PASS. Eine Wiederholung darf Erstfehler nicht aus der Historie entfernen. Vorversuche und absichtlich rote Gegenproben werden nicht in den gemeinsamen Regressionstotalen mitgezählt.

`bau.sha256` enthält die 80 entpackten Dateien aus chrome, test und firefox, ohne die beiden von Chromium zur Laufzeit erzeugten Regelindizes. Der B1-Bauhash ist SHA-256 über die sortierte kompakte JSON-Abbildung Pfad auf Einzelhash. Beim Vergleich der beiden ZIPs über verschiedene Dateisysteme unterschieden sich Reihenfolge und Containerbytes. Alle 32 Chrome- und 21 Firefox-Einträge stimmen nach Namen und Inhalt überein. Eine bytegenaue Reproduktion der ZIP-Container wird nicht behauptet.

## Nachvollziehbarkeit der Vorversuche

[Vorversuche](vorversuche.tsv) sind lokale Entwicklungsprotokolle ohne Anspruch auf einen sauberen B1-Stand. Die Hashes beziehen sich auf private Rohprotokolle. Die bereinigten Tabellen enthalten keine Profile, Dateiinhalte, Adressen der Medien, Anmeldewerte oder Kopplungsdaten.

- base1 bis base4 liefen wegen des nicht verfügbaren Mounts nicht an. red1 bis red4 sind die tatsächlichen Basisläufe mit der isolierten JVM-Zuordnung. Die vier historischen App-Durchlässe sind als OK des alten Prüfers aufgezeichnet.
- dev1 und dev2 waren frühe Reproduktionen mit der Korrektur, devH der Stufen- und Wiederöffnungstest. devA meldete zwei erwartete Abweichungen für zurückgewiesenes JSON. Der erste Prioritätsprüfer brach wegen des Klartext-Testkörpers ab, prio mit binärer Kurzantwort bestand.
- devD meldete 37 Fehler einschließlich Folgefehlern. Eine Bindung an den ersten Menüvorgang blockierte auch den legitimen zweiten Tipp. Nach Trennung von Medienidentität und Menüvorgang erreichte dl1 87/87. testattach kontrollierte das spätere Ereignis am neuen Blob.
- fb1 und privacy1 waren Teilprüfungen. id1 hatte ein INVALID, weil der Knopf bei vorab stummem Video fehlte. muted setzt die Stummschaltung auf pointerdown vor Übernahme und prüft den Zustand ausdrücklich. q verfehlte die WebM-Bildkontrolle trotz passender Uhr. quick2 verwendet einen zusammenhängend kodierten Clip mit regelmäßigen Schlüsselbildern. Die kurzen Piloten zählen nicht als 60-Sekunden-Nachweis.
- mut war die Hinweismutation am damaligen Entwicklungsbau. Neben dem beabsichtigten Fehler bei der Vertraulichkeit fiel die Hinweiserwartung zur Speicherberechtigung aus. Der separate Kontrolllauf ohne Zusatztext ist maßgeblich. Beim ersten HLS-Zielversuch transfer zählte der Prüfer jeden Referer als Anmeldedatum. Der bestehende HLS-Vertrag erlaubt genau die Herkunft. transfer2 und der zusätzliche B1-Lauf trennen Cookies und Authorization von dieser begrenzten Herkunft. Die MP4-Kontrolle bleibt separat.
- guardpilot prüfte E7 und die Laufzeit-Gegenprobe E12. nativepilot maß den pausierten Fall P. Die ursprünglichen und die späteren vollständigen B1-Programme stehen getrennt in attempts.tsv. notice-final ist die abschließende Mutation mit dem Prüfer aus 3a31073. Sie erkannte die Adresse, beim Ziehen war zusätzlich die Vorschau ausgeblendet.

## Gezielte Wiederholungen auf demselben Produkt

Für eine frische Abnahme genügt die letzte Prüferfassung je Programm. Nach dem obigen Erstlauf lässt sich die historische Kette mit den folgenden Befehlen nachstellen. Beim ersten Guard-Versuch kam es zu einem CDP-Abbruch. Ein solcher Abbruch oder die genauen Zeit- und Transportwerte unter paralleler Last lassen sich nicht deterministisch reproduzieren. Die gemessenen Wiederholungen liefen in separaten sauberen Arbeitskopien. Die Befehle unten verwenden zur leichteren Kontrolle eine Kopie nacheinander.

```bash
repeat_programs() {
  git switch --detach "$1"
  sha256sum --quiet -c "$E/bau.sha256"
  prev="$2"
  dest="$3"
  shift 3
  JOBS=1 KADRI_REPEAT_OF="$OUT/$prev" python3 tests/desktop_integration.py "$OUT/$dest" "$@" || echo "Prüfen $dest"
}
repeat_programs b88cbcaaa78a568dc4e770a703a9ede72149171a first guard test_h2c_guard_ext
repeat_programs eeb670a4313ce7267b41aabedd0943e314fe1cc3 guard guard2 test_h2c_guard_ext
repeat_programs 7a0cbd17d8899c9edcfd466c45281c8d4dfb60d1 first native test_h2c_no_native_ext test_mp4
repeat_programs 6ec88aeb9962663ccd7b266b603404b713925155 first long test_address_playback_ext
repeat_programs 6ec88aeb9962663ccd7b266b603404b713925155 native restart test_mp4
repeat_programs 3a310735bbe789259d17100a73c1731d9521b596 guard2 guard3 test_h2c_guard_ext
python3 tests/desktop_results.py "$OUT/results" "$OUT/first" "$OUT/extra" "$OUT/guard" "$OUT/guard2" \
  "$OUT/native" "$OUT/long" "$OUT/restart" "$OUT/guard3"
python3 "$E/nachprobe.py" url zu-url > "$OUT/close2.log" 2>&1
```

Für eine kompakte Wiederholung mit den letzten Prüfern in einer separaten sauberen Kopie nach Medienaufbau und Build genügen die folgenden Befehle. Sie ersetzen die oben aufgezeichnete Historie nicht.

```bash
git switch --detach 3a310735bbe789259d17100a73c1731d9521b596
unset KADRI_REPEAT_OF
sha256sum --quiet -c "$E/bau.sha256"
JOBS=2 python3 tests/desktop_integration.py "$OUT/review" $(cat tests/identity-programs.txt) test_hls_identity_download_ext
python3 tests/desktop_results.py "$OUT/review-results" "$OUT/review"
```
