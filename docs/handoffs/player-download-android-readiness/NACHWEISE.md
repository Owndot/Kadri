# Prüfgrundlage und Wiederholung

## Verbindlicher Stand

Basis `09d346ae533a967211618a95627543d53ed665e3`, letzter Produktcommit `c6c677c5c9af2febac2ebefd06e13a1be7336da5`, Prüfer und sauber ausgecheckter gemeinsamer Bau `71e74e2790a416c7c6eea35c3e671ac040aa6ce9`. Danach kam ausschließlich der gezielte Nachweis MP4 → HLS hinzu, zuerst auf `3c0abc6ea63fe8727e139be834e1f0eef1a3d14a`, dann mit strengerer Rollentrennung auf `d05515e910001d4b44474dd581d0dcb425d14b42`. Dazu wurden die Produktbau-Zuordnung des Prüfers und ein irreführender Testkommentar korrigiert. Der Übergabecommit ergänzt nur Dokumentation. Seine SHA liefert `git rev-parse dev/player-download-android-readiness`. Der Bau entstand zweimal lokal, einmal in der Entwicklung und einmal in einem leeren separaten Arbeitsbaum. B1 prüft die Produktverzeichnisse gegen den Produktcommit und die unveränderten Dateien vor und nach jedem Programm. Die beiden automatisch von Chromium erzeugten Regelindizes sind wie bisher ausgenommen.

- [Bau](bau.sha256) enthält 80 entpackte Dateien. Der B1-Hash ist SHA-256 über die sortierte kompakte JSON-Zuordnung relativer Pfade zu ihren SHA-256-Werten. Beide ZIPs wurden zusätzlich eintragsweise verglichen, einschließlich Namensliste und aller Bytes. Container-Zeitstempel sind kein Kriterium.
- [Testmedien](medien.sha256) enthält 110 generierte Dateien relativ zum Medienverzeichnis. Die Eingangsmanifeste enthalten diese ausgewählten Dateien unter `fixtures/`, die Skripte und vorhandenen Testmedien unter `tests/`. Abweichende FFmpeg-Versionen können andere Bytes erzeugen. Das kurze MP4, die WebM und das AV-Material für die H2-Gegenproben liegen bereits im Repo. Die unveränderten S4a-Prüfsummen und drei Player-Pins prüft B1 beim Start.
- Für die unabhängigen HTML- und Grenzfälle wird die unveränderte Prüferdatei aus `b5bc2c9460c263a4dc1e8cb85dbdcbc075dc8ca5` entnommen. Ihre Identität steht in der Spalte `checker`. Der frühere Audit ist kein Elterncommit. Volle Historie einschließlich `e044acad5b427ea4a008fed468201e6c6f19cb8a` und Zugriff auf das Auditobjekt lokal vorausgesetzt.

## Reproduktion unter Linux

Gemessen auf zwei CPU-Kernen mit 8 GiB, Chrome for Testing 158.0.8127.88 im neuen Headless-Modus, Python 3.12.14, Node 24.22.3, OpenJDK 21 und FFmpeg 7.1.5. Nur die **Vorbereitung** aus [LAUF.md](../desktop-integration-after-h2/LAUF.md) für Werkzeuge, Playwright, Prüfbrowser, S4a und den gepinnten Desktop-Harness verwenden. Den dort genannten historischen Checkout und Gesamtlauf überspringen. Ein vorhandener unveränderter Harness mit Helper `6e553fcb82b437ce0be487233dd35f41958bade6` genügt. Testmedien einmal erzeugen, keine Geräte oder Konten verwenden. Die Testprogramme benötigen Linux-User- und Netzwerk-Namensräume. Für die Auditobjekte gegebenenfalls zuvor den vorhandenen Auditbranch lesend beziehen.

Aus einer sauberen Kopie mit den gesetzten Umgebungsvariablen aus der Vorbereitung ausführen. Die Shell bleibt im Verzeichnis der geprüften Kopie.

```bash
set -eu
export KADRI_PRODUCT_COMMIT=c6c677c5c9af2febac2ebefd06e13a1be7336da5
git switch --detach 71e74e2790a416c7c6eea35c3e671ac040aa6ce9
git diff --exit-code "$KADRI_PRODUCT_COMMIT" -- src chrome firefox channel vendor tools package.json
test -z "$(git status --porcelain)"
unset KADRI_REPEAT_OF
export OUT="$(mktemp -d)"
export KADRI_HLS_FIXTURES="$OUT/media"
python3 tests/hls_reopen_fixture.py "$KADRI_HLS_FIXTURES"
node tools/build.js --test
rc=0
JOBS=3 python3 tests/desktop_integration.py "$OUT/first" $(cat tests/readiness-programs.txt) || rc=$?
git switch --detach 3c0abc6ea63fe8727e139be834e1f0eef1a3d14a
python3 tests/desktop_integration.py "$OUT/carry" test_mp4_to_hls_ext
git switch --detach d05515e910001d4b44474dd581d0dcb425d14b42
KADRI_REPEAT_OF="$OUT/carry" python3 tests/desktop_integration.py "$OUT/carry2" test_mp4_to_hls_ext
python3 tests/desktop_results.py "$OUT/results" "$OUT/first" "$OUT/carry" "$OUT/carry2"
printf 'Exit %s, lokale Belege %s\n' "$rc" "$OUT"
```

Die beiden Zusatzläufe wurden in einem getrennten sauberen Arbeitsbaum mit einer Kopie desselben Baus durchgeführt. Bei der seriellen Wiederholung oben bleibt der Bau beim Wechsel des Prüferstands liegen. Der zusätzliche Test veranlasst die Seite, zwei dateiförmige Ziele in einer festen Reihenfolge zu melden. Erst die Probe erkennt die zweite Adresse als HLS. In der alten H-seg-Anordnung wurde die explizite Hauptliste zuerst gewählt. Ein Erfolg dort allein wäre kein Nachweis für die Protokollfolge. Beobachtet wurden im Zusatztest die anonyme fremde MP4-Probe (206), der kontrollierte Abruf (401), die anonyme Probe an der eigenen Origin (200) und zweimal Hauptliste, Stufe und Segment (je 200). Der Seitenabruf belegt zuvor ein wirksames Cookie. Alle neun Kadri-Abrufe blieben ohne Cookie. Die Hauptwiedergabe zeigte Rot, das zweite Vorschau-Element hatte ein dekodiertes Bild.

Die [Auswahl](../../../tests/readiness-programs.txt) ist festgehalten. Bei Prüfer-, Build- oder Medienänderungen einen neuen Stand ausweisen. Reine Wiederholung eines Programms mit unverändertem Produkt und Bau bei begründetem Messproblem z. B. über `KADRI_REPEAT_OF="$OUT/first" python3 tests/desktop_integration.py "$OUT/repeat" test_position_ext` und anschließend `python3 tests/desktop_results.py "$OUT/review" "$OUT/first" "$OUT/repeat"`. Jede weitere Wiederholung bezieht sich auf den letzten Lauf des jeweiligen Programms. Die Ausgabe trennt Erstlauf, Versuche und jeweils letzten Stand. Exit 1 kann auch ein Abbruch vor dem Ergebnis sein. Keine PASS aus mehreren Versuchen addieren. Abweichungen am Einzelfall und am Prozessstatus prüfen.

## Leseschlüssel und Entwicklung

[Basis](basis.tsv) ist der saubere Erstlauf von sechs Programmen gegen den Ausgangscommit. [Entwicklungsprotokoll](entwicklung.tsv) dokumentiert die getrennten Vorversuche **außerhalb** der Abschlussmessung. Gleiche Produktdateien können mit unterschiedlichen Prüfern gemessen worden sein. Die Spalten `product`, `commit`, `checker` und `suite` unterscheiden Produkt, damaligen Arbeitsstand, Hauptprüfer und gesamte Eingabemenge. Lokale isolierte Vorversuche enthalten auch Zwischencommits außerhalb der späteren linearen Historie. Deren IDs sind Herkunftsangaben. Maßgeblich für die Wiederholung sind die eingegliederten Dateien des gemeinsamen Prüferstands.

- `position-basis` und `position-one` enthalten die fehlgeschlagenen Messaufbauten. Zuerst verhinderte die Seitenrichtlinie die Wartefunktion. Später traf der Klick nach Pause trotz positivem CDP-Treffertest die Seite. Jetzt wird auf das laufende Video getippt und der Treffertest respektiert deaktivierte Zeigerereignisse. Beim Wechsel zu B schaltet die Testseite den Ton für den neuen Beitrag selbst ein. Kadri startet das neue Original nicht. Bei den frühen Basismessungen waren Prüfdateien lokal ergänzt (`dirty=True`). Abschließend wurden exakt die drei finalen Prüfer für Position, Metadaten und HLS mit unverändertem Basisprodukt in einer sauberen Kopie gemessen (Prüfstand `f5840c0`). Zum Nachstellen nur die neun Prüfdateien übernehmen, siehe unten.
- `hls-base1/2` sind frühe Menüaufbauten mit fehlenden Messungen. `hls-base3` prüft zuerst den Sonderfall einer als Datei benannten Hauptliste, später den Standardwechsel zwischen zwei regulären Hauptlisten. Fehlt das Qualitätsmenü, kann der Prüfer die bedingte Stufenwahl und deren Zeitbeleg nicht zählen. Die Zahl der Vergleiche ist daher auf der Basis geringer.
- Der erste lokale WebM-Aufbau hatte einen Formatierungsfehler im Seiten-Template. Während dieses Versuches änderten sich Prüferdateien. B1 hat die Reihe verworfen (zwei instabile Messungen, ein Abbruch vor Ergebnissen). Sie ist aus der Auswertung ausgeschlossen. `media-base2` ist der korrigierte Basistest. In den ersten Kandidatenläufen waren Blockreihenfolge und Messungen unter Browserlast problematisch. Das Modell prüft jetzt alle Cluster der Fixture. Der Browser prüft Steuerelemente und Präsentationszeiten separat und seriell.
- Die isolierten Download-Versuche enthalten Start-Timeouts und eine zu früh abgeschlossene Abbruch-Fixture. Die gedrosselte Übertragung lässt den Abbruch messbar werden. Beim ersten Zusammenführen beendete das Produkt den alten Player korrekt. Der Prüfer versuchte ihn erneut zu schließen. Der verkettete Nachlauf prüft das automatische Schließen explizit und erreichte 146/147 vor der lokalen Bildvorschau. Der kurze gezielte Vorschauversuch (17/17) war eine Entwicklungsprobe ohne B1-Gesamturteil.
- Die Spalte `previous` beschreibt nur explizite B1-Wiederholungen. Andere Serien mit neuem Aufbau, eigenem Arbeitsbaum oder anderer Produktfassung sind einzeln dokumentiert. Die gemeinsame Abschlussmessung ist ein eigener Erstlauf. Die Logspalten sind Namen und Prüfsummen privater lokaler Dateien. Sie enthalten keine Rohprotokolle, Profile, Serveradressen, Kennungen der synthetischen Sitzungen oder Signaturen. Der historische MP4-Prüfer druckte synthetische Signaturen in seine lokale Ausgabe. Die neue Fassung unterdrückt diese Details.

### Gegenprobe auf dem Basisprodukt

Für die unveränderten sechs Eingangsmessungen im Checkout der Basis die Namen aus `basis.tsv` verwenden. Für die engeren Gegenproben in einem separaten, sauberen Arbeitsbaum auf dieser Basis die neuen Prüfer einspielen und lokal festhalten. Gleiche vorbereitete Umgebung und dieselben Testmedien verwenden.

```bash
C=71e74e2790a416c7c6eea35c3e671ac040aa6ce9
export KADRI_PRODUCT_COMMIT=09d346ae533a967211618a95627543d53ed665e3
git restore --source="$C" --staged --worktree -- tests/{common.py,desktop_evidence.py,desktop_integration.py,android_readiness.py,android_readiness.html,hls_reopen_fixture.py,test_position_ext.py,test_metadata_seek.py,test_hls_reopen_ext.py}
git commit -m 'Isolated comparison on unchanged base product'
node tools/build.js --test
JOBS=1 python3 tests/desktop_integration.py "$OUT/base-check" test_position_ext test_metadata_seek test_hls_reopen_ext
```

Für den WebM-Vergleich entsprechend nur den Prüfer `tests/test_h2c_webm_ext.py` und die Produktregistrierung in `tests/desktop_integration.py` übernehmen. Auf der Basis ist die kontrollierte Wiedergabe dieser Datei absichtlich nicht verfügbar. Ein Seitenspiegel kann Bilder liefern und ist kein eigener Decoderfolg.
