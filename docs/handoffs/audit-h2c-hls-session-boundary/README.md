# Nachweise zum [H2-C-Audit](../INDEPENDENT-REVIEW-H2C-R1-HLS-SESSION-BOUNDARY.md)

## Identität und Umfang

Die vier geforderten Spitzen wurden frisch mit GitHub abgeglichen. Getrennte Arbeitsbäume, jeweils absoluter Pfad in der angegebenen Bash-Variablen. Für die Wiederholung kann K auch dieser Auditbaum sein. Der Auditcommit ergänzt nur Dokumentation und Prüfnachweise.

| Kürzel | Git-Stand | Rolle |
|---|---|---|
| K | `5b15ea68fde679ce0c8a8307d0ffe93e1e495cf8` | fix/h2c-hls-session-boundary |
| B | `4a75f9759ad1fc9d4a444a6306a591916f8f75e7` | fix/h2c-session-lifecycle |
| O | `97a9dd2142627eabecdcfbb64ccc246a43eb6919` | audit/h2c-session-lifecycle-review |
| V | `b43d2c2593651bf0e897044eda97c25ea3251f12` | audit/h2c-session-continuity-review, Produktstand 3cbfe6e |
| P | `772cdce5717e5ab69c273c332c63ff92ce01715b` | zusätzlicher Prüfer für Ausgabeaktionen |

Vollständiger Vergleich B..K von src und tests, sieben Dateien +450/−21. 7e4d59e ändert HLS-Hauptplayer, Vorschau, gemeinsamen Loader und Prüfungen, 603fda9 den MP4-Probenspeicher und P8/P9, 438f8fc die Manifestweiterleitung. 5b15ea6 dokumentiert. Geprüft mit Entwicklerübergabe einschließlich §7 und unabhängigem Bericht aus O. Unveränderte H1-Brückenverträge und übrige Regressionen aus der Übergabe wurden für unveränderte Wege übernommen.

| Getrennt erzeugter Produktbau | SHA-256 |
|---|---|
| B content.js | `8a111ef59a2913921939649516aeb129a1d2c81d703c6796785389d4dc0a9381` |
| K content.js | `7861672fc35f174c234b69f1809fb2960bb94fd0dcad9f84373020c76e7e77c8` |
| beide background.js | `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` |

## Reproduktion

Linux, Chrome for Testing 158.0.8127.88 mit frischen Profilen, Playwright 1.62.0, Node 24.22.3, Python 3, ffmpeg und OpenSSL. KADRI_CHROMIUM zeigt auf den lokalen Chrome-Starter mit `--headless=new --disable-background-networking --no-proxy-server` und Weitergabe aller Argumente. NS_WRAP ist eine ausführbare Bash-Datei, die ausschließlich Loopback aktiviert. Beispiel mit iproute2, im Lauf gleichwertig per ioctl.

```bash
#!/bin/bash
set -eu
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
exec unshare --user --map-root-user --net bash -ec 'ip link set lo up && exec "$@"' bash "$@"
```

Start im Auditbaum. Pfade B, O, V, P wie oben setzen. Jeder Aufruf separat, auch bei erwarteten Fehlern fortsetzen. Bei Parallelbetrieb getrennte temporäre Verzeichnisse mit eigenen Kopien der vorbereiteten Medien verwenden.

```bash
K="$PWD"
A="$K/docs/handoffs/audit-h2c-hls-session-boundary"
L="$O/docs/handoffs/audit-h2c-session-lifecycle"
export TMPDIR="$(mktemp -d)" PYTHONDONTWRITEBYTECODE=1 KADRI_CHROMIUM NS_WRAP
for tree in "$B" "$K"; do
  (cd "$tree" && "$NS_WRAP" node tools/build.js --test && sha256sum dist/chrome/{content,background}.js)
done
export PYTHONPATH="$K/tests"
python3 -c 'import h2c_media as m; assert m.colors() and m.large_tc()'
for c in red blue; do
  ffmpeg -v error -i "$TMPDIR/kadri-h2c-$c-v1.mp4" -t 20 -c copy -f mpegts "$TMPDIR/$c.ts"
done
file="$TMPDIR/kadri-h2c-red-v1.mp4"
ffmpeg -v error -i "$file" -map 0:v -c copy "$TMPDIR/picture.ts" -map 0:a -c copy "$TMPDIR/sound.ts"
ffmpeg -v error -i "$file" -map 0 -c copy -hls_time 2 -hls_list_size 0 -hls_segment_type fmp4 \
  -hls_segment_filename "$TMPDIR/unit%d.m4s" "$TMPDIR/live.m3u8"
produkt() {
  local build="$1"
  shift
  "$NS_WRAP" env PYTHONPATH="$PWD/tests" KADRI_EXT="$build/dist/chrome" python3 -u "$@"
}
# Schnellster Nachweis des Blockers, jeweils im Produktbau
for f in range range label mixed suffix direct; do produkt "$K" "$A/folge.py" "$f"; done
for f in range mixed; do produkt "$B" "$A/folge.py" "$f"; done
for f in preview quality audio live ll key jump retry cors error wait close; do
  produkt "$K" "$A/folge.py" "$f"
done
for tree in "$B" "$K"; do
  for f in segment master variant fresh full; do
    (cd "$O" && produkt "$tree" "$L/bedienung.py" "$f")
  done
  (cd "$tree" && H2C_ONLY=B1,G1 produkt "$tree" tests/test_h2c_mp4_ext.py)
done
produkt "$K" tests/test_h2c_hls_session_ext.py
for f in repeat open; do (cd "$O" && produkt "$K" "$L/bedienung.py" "$f"); done
(cd "$V" && produkt "$K" docs/handoffs/audit-h2c-r1/wechsel.py probe cors late retry)
H2B_ONLY=K1,K7,N6,N7 produkt "$K" tests/test_h2c_no_native_ext.py
node tests/h2c_session_gate_check.js
node "$L/referenz.js"
node tests/type_probe_bridge_check.js
"$NS_WRAP" python3 "$A/lebensdauer.py"
AUDIT_ROOT="$O" MUT_PAR=1 python3 docs/handoffs/h2c-r1-hls-session-boundary/werkzeuge/mut_hb.py HB-M5 HB-M6 HB-M7
```

Für den zusätzlichen App-/Speicherprüfer die vier synthetischen MP4-Dateien aus P gemäß dortigem README in TMPDIR bereitstellen. Für den Auth-Vergleich Java und HELPER_HOST_DIR aus dem lokalen Kanal-Helper-Bau gemäß tests/common.py setzen. `auth_prod_ext` baut seine eigene Produktfassung. Nur die entsprechenden Erweiterungstests nutzen dist/test.

```bash
(cd "$P" && produkt "$K" docs/handoffs/audit-h2c-controlled-mp4/produkt.py appW appF appB save)
export HELPER_HOST_DIR
for tree in "$V" "$B" "$K"; do
  transport=xhr
  calls=0
  if [ "$tree" = "$K" ]; then transport=fetch; fi
  if [ "$tree" = "$V" ]; then calls=1; fi
  (cd "$tree" && "$NS_WRAP" env PYTHONPATH="$tree/tests" python3 "$A/pruefstand.py" "$transport" "$calls")
done
"$NS_WRAP" env KADRI_EXT="$K/dist/test" python3 tests/test_p0a_source_type.py
for tree in "$B" "$K"; do
  for f in p0a_auth_prod_ext p0a_auth_nogo_ext p0a_auth_type_probe_ext p0a_auth_type_probe h1n_redirect_ui_ext; do
    (cd "$tree" && "$NS_WRAP" env PYTHONPATH="$tree/tests" KADRI_EXT="$tree/dist/test" python3 -u "tests/test_$f.py")
  done
done
```

## Auswertung und Grenzen

[Originalausgaben](original.txt) enthalten die historischen Prüfer einschließlich FAIL ohne die Startmeldung des Netz-Namespace. [Messwerte](messwerte.txt) enthalten verdichtete Ereignisse. I zeigt Serverzeilen als Origin, Pfadende, Rolle, Cookie vorhanden (+) oder abwesend (−), Status und Zeiten in ms. Mehrere Zeiten bedeuten mehrere Ankünfte. Hinter ~ steht der Antwortversuch. `page` und `adapter` gehören zum Aufbau. `native` bei close ist das von der Testseite zwischen Schließen und Neuwahl gesetzte Original. `probe` fordert 4096 Bytes an, `resolve` zwei, `ctl` Controllerbereiche. Der Worker-Eintrag nennt Dateiname und Übereinstimmung der Range. CDP zählt aufeinanderfolgende gleichartige Starts mit /n. Fehlerereignisse beziehen sich auf das Seitentarget. Zeitabstände stammen vom Server.

Rot bezeichnet das Gastbild, Blau die erlaubte Sitzung bei farbabhängigen Antworten. Bei Audio, Live und LL ist das Medium immer rot. Maßgeblich ist der Cookie-Eingang am Server. Die positive Seitenkontrolle und die frischen W-Sitzungen sichern die Messbarkeit. `quality` kontrolliert den realen Abruf nach Menüwahl, keine gemessene Auflösungsänderung. Beide Stufen benutzen dasselbe Testvideo. Die Audiospur wurde abgerufen, die Lautsprecherausgabe wurde nicht gemessen. Die Live-Listen gleiten, LL verwendet getrennte Teil-URLs für synthetische fMP4-Stücke. Keine Aussage über sämtliche LL-Varianten, blockierende Aktualisierungen, reale CDNs, DRM, Firefox oder Userscript.

II gibt den regulären HLS-Prüfer wieder. III trennt Serverbytes und Controllerzähler, ferner Modelle und Kontrollen. `psl` bezeichnet hier type_probe_bridge_check, `native` K1/K7/N6/N7, `app` die vier Ausgabeaktionen. IV enthält die ausgelösten Fehler der isolierten Rückbauten. HB-M5 lässt nur die Vorschau angemeldet senden, trotz roten Hauptbilds. HB-M6 erzeugt den zweiten Abruf und bricht P8/P9. HB-M7 macht die Rückkehr über B wieder blau. Die unveränderten Kontrollen stehen in I–III bzw. original.txt.

### Ungültige Vorläufe und Grenzen

 Ohne Segment in B-range fehlt die Voraussetzung für den Worker-Vergleich. Erste LL-Liste nur mit Teilen am Rand erzeugte keine Teilanfrage. Erst die Liste mit Teilen auch vor vollständigen Segmenten belegt diesen Weg. Vereinzelte Verbindungsabbrüche ohne CDP-Fehler belegen keinen Anwendungsretry. In new-error sah der Server drei angemeldete Verbindungsversuche innerhalb eines einzelnen anfänglichen Fetch bis ERR_EMPTY_RESPONSE. Der erste neue Fetch ging anonym ab. Bei close ist nur ein später Antwortversuch belegt. Die separate Modellprobe liefert tatsächlich einen späten erfolgreichen Abschluss. Vorläufe des Hook-Modells ohne registrierte Assertions wurden verworfen. Der erste Basislauf von auth_nogo_ext verfehlte den Bedienknopf B-2 (12/19, 7 FAIL, 1 INVALID). Die vollständige Wiederholung erreichte 13/19 ohne INVALID.

## Ladewege und Testannahmen

In vendor/hls.min.js 1.7.3 sind die Suchanker `.pLoader` (Zeichenposition 596072) für Playlist einschließlich Folgeabruf und Nebenspuren, `.fLoader` (97897 und 99551) für Fragmente einschließlich Init und `fragmentLoader.loadPart` (Aufruf bei 154198) für Teile. Schlüssel (593487), Content Steering (360489) und Asset-Listen (458638) verwenden den allgemeinen Loader. Positionen sind nullbasiert und beziehen sich auf den Punkt vor dem Methodennamen oder Feld. EME mit eigenem XHR, CMCD und Interstitial-Wiedergabe sind hier deaktiviert. Untertitelspuren statisch verfolgt, separate Menüsuche außerhalb der Folge. Kein zusätzlicher Live-Transport in den geprüften Pfaden.

src/125 setzt alle drei Klassen für Hauptplayer und Vorschau. Auch vor Wiederholungen prüft loadInternal die Freigabe. fetchSetup ruft take unmittelbar beim Request-Bau auf. Die gebündelte Fetch-Implementierung startet synchron per fetch bzw. ruft direkt then mit der Sendefunktion auf. Nur das Hauptmanifest darf angemeldet folgen. Bis zur Antwort bleibt das Ticket offen. Nur ein eindeutiger Basic-Verlauf bei W erhält die Sitzung. Parallelversand, fremde Herkunft, Ablehnung oder ein unklarer Ausgang senken die Entscheidung. Eine späte positive Antwort hebt sie nicht. Sonstige angemeldete HLS-Anfragen verwenden redirect error, anonyme omit und follow. Die Bindung an interne Methoden der Bibliothek muss bei Versionswechsel neu geprüft werden. Die automatische App-Auflösung läuft außerhalb dieser Kette.

[Hilfsinstanz](lebensdauer.py) misst in leerem Chromium-Dokument eine Konstruktion bei zwei Zugriffen, keine beobachteten globalen DOM-Listener, Timer, Fetch- oder XHR-Starts und nach erzwungener GC keine lebende Instanz trotz gespeicherter Loaderklasse. Momentaufnahme ohne Garantie für andere Browser oder dauerhaftes Speicherverhalten.

[Prüfstand](pruefstand.py) belegt für den erweiterten Haltefilter genau eine HLS-Instanz, XHR auf B und Fetch auf K jeweils ohne Range, danach genau einen Originalstart. Der Filter ist hier sachgerecht. Ohne vorliegenden Typbeleg könnte der erste Fetch derselben Adresse auch eine Probe sein. Der reguläre Prüfer besteht 26/26.

[Auth-Vergleich](auth.txt) enthält pro Programm Ergebnis und SHA-256 der sortierten FAIL- und INVALID-Bezeichnungen einschließlich Dopplungen. B und K sind eigene Läufe, D ist die Entwicklerausgabe unter h2c-r1-hls-session-boundary/ergebnisse/regression. Verglichen werden die Prüfnamen und Zähler, keine Laufzeiten oder dynamischen Diagnosen. Der folgende Python-Ausdruck berechnet den Wert aus den Protokollzeilen.

```python
from hashlib import sha256
names = sorted(line.split('  – ', 1)[0].strip() for line in lines if line.startswith(('FAIL ', 'INVALID ')))
print(sha256('\n'.join(names).encode()).hexdigest())
```

`test_p0a_auth_type_probe.py` setzt über type_evidence_lib Quellteile zusammen und ersetzt authTypeProbeHook. Dabei sind IS_KADRI falsch und NATIVE_NET_START wahr. Der echte Hook verlangt IS_KADRI. In beiden Erweiterungsbauten ist IS_KADRI wahr und authProbeUseful falsch. Im Modell mit künstlichem Hook fällt der K1-Aufruf von eins in V auf null in B und K, da schon die erste fremde Origin die Freigabe senkt. Ohne Ersatz-Hook stets null. Die Abweichung ist älter als das geprüfte Delta. Keine Umwertung der alten FAIL oder INVALID in bestandene Fälle.
