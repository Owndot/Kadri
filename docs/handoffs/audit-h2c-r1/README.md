# R1 · Reproduktion mit synthetischen Daten

[Auditbericht](../INDEPENDENT-REVIEW-H2C-R1.md) · [Bereinigte Messwerte](messwerte.txt) · [Entwickleranleitung §9](../H2C-R1-SESSION-CONTINUITY.md)

Linux, Chrome for Testing 158.0.8127.88 mit H.264/AAC und neuem Headless-Modus, Playwright, ffmpeg, ffprobe und Node. Desktop-Browser mit dem Touch-Profil von `tests/common.py`. Jeder Prozess läuft in einem eigenen Netzwerk-Namespace mit ausschließlich Loopback, ohne Proxy und ohne externe Dienste. Die Testprogramme starten jeweils ein frisches Browserprofil. Für die folgenden Befehle ab Wurzel des Auditbranches drei absolute Verzeichnispfade setzen. `B` ist ein eigener Arbeitsbaum bei 06e486f, `O` ein weiterer bei 772cdce, `TMPDIR` ein privates Arbeitsverzeichnis. Das ausführbare Skript `NS_WRAP` muss für jeden Aufruf den isolierten Namespace mit aktivem Loopback erzeugen und den übergebenen Befehl ausführen. `KADRI_CHROMIUM` zeigt auf den lokalen Browser-Wrapper. Hülle und Medienrezept stehen unter `$O/docs/handoffs/audit-h2c-controlled-mp4/README.md`. Dort Rot, Blau, 46 s AV1 und die große MP4 im gemeinsamen TMPDIR vorbereiten. Die neuen Tests erzeugen ihre eigenen zusätzlichen Medien.

```bash
R="$PWD"
A="$R/docs/handoffs/audit-h2c-r1"
P="$O/docs/handoffs/audit-h2c-controlled-mp4/produkt.py"
export TMPDIR KADRI_CHROMIUM PYTHONDONTWRITEBYTECODE=1
git rev-parse 3cbfe6e
git diff --exit-code fce7867 3cbfe6e -- . ':!docs'
(cd "$B" && node tools/build.js)
node tools/build.js
sha256sum "$B/dist/chrome/content.js" dist/chrome/{content,background}.js
produkt() {
  local ext="$1"
  shift
  "$NS_WRAP" env KADRI_EXT="$ext/dist/chrome" PYTHONPATH="$PWD/tests" python3 -u "$@"
}
for ext in "$B" "$R"; do
  (cd "$O" && produkt "$ext" "$P" guest identity cross return)
  produkt "$ext" tests/test_h2c_session_ext.py
done
(cd "$O" && produkt "$R" "$P" fast)
H2C_ONLY=G1 produkt "$R" tests/test_h2c_mp4_ext.py
H2B_ONLY=K1,K7,N6,N7 produkt "$R" tests/test_h2c_no_native_ext.py
(cd "$O" && produkt "$R" "$P" appW appF appB save fast reject hidden late)
node tests/h2c_mp4_ctl_check.js
node "$A/qualitaet.js"
for fall in probe cors late retry; do
  produkt "$R" "$A/wechsel.py" "$fall"
done
produkt "$R" "$A/wechsel.py" single plain hidden retryLater direct
NS_WRAP="$NS_WRAP" MUT_PAR=1 python3 docs/handoffs/h2c-r1-session-continuity/werkzeuge/mut_r1.py R-M7 S-M1 R-M1
```

Die Befehle einzeln auswerten. Rote Basis und die vier Gegenproben liefern erwartbar Exit 1. Der Mutationstreiber bearbeitet nur temporäre Kopien. Sein Exit 0 steht für den Treiber, die einzelnen Prüfer müssen benannte Fehler melden. Im Kandidatenlauf war `fast` an die vier Vor-Audit-Fälle angehängt. Für die Gegenproben ist kein externer Server nötig. Der eigene Prüfer verwendet Port 8794 auf Loopback.

**SHA-256 der Builds**

| Datei | SHA-256 |
|---|---|
| Basis content.js | `8365854ad396a382fd91ea044ac21fc3dedb7faa3d28c99ee3ecb303e18992e9` |
| Kandidat content.js | `c6724dce567c46eae9f372405696eb611f776c0b97ad1afd2030a0f6e3055672` |
| beide background.js | `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` |

## Leseschlüssel

- Kopfzeilen enthalten Commit und Elterncommit. `rotalt/neualt` bezeichnen den unveränderten Vor-Audit, `rot/neu` den neuen Sitzungsprüfer. In seinen Tabellen steht C für eine mitgeschickte Sitzung. Die Hostnummern des Vor-Audits sind 0 für die Seite W, 1 für die Subdomain und 2 für B. NET zählt nach Rolle, Hostnummer, Endpunktflag, Cookie vorhanden und Phase nach Sprung. PRIV zeigt Treffer in Speicher, Hinweisen, Menü, anonymer und vollständiger Diagnose. OUT unterscheidet ursprüngliches und aufgelöstes Ziel. SAVE enthält Vollabrufe, Gleichheit mit MediaSource-URL, Dateigleichheit und Speichertreffer.
- `wechsel` enthält den ersten gemeinsamen Suchlauf ohne Zusatzbeobachter. Danach wurden die vier Abweichungen einzeln mit CDP wiederholt und die Kontrollen um eine ausdrückliche Farbprüfung bei `hidden` ergänzt. `einzeln-*` und `kontrollen` entsprechen dem beigelegten Prüfer. Das Kürzel `late` des älteren Datenschutzprüfers bezeichnet einen anderen Fall.
- SERVER gruppiert aufeinanderfolgende Anfragen nach Host, Pfadkürzel, Rolle, Cookie vorhanden und Antwortstatus. Es folgen Anzahl, erste Ankunft in ms ab Fallstart, erster Range und gegebenenfalls Zeitpunkt des verspäteten Antwortversuchs. Ein Status belegt serverseitige Verarbeitung. Bei Abbruch ist die Zustellung der Antwort offen. `page` kennzeichnet über einen eigenen Header die Seite. `probe` steht für 4096 Bytes, `ctl` für Controllerbereiche. TRACE enthält den eigenen MSE-Start, die gemessene Bildfarbe und die Zähler vor und nach dem Tipp. CDP nennt Browserereignisse und CORS-Fehler. `other` fasst übrige Ladeabbrüche zusammen. Für Cookies und Versand ist das Serverprotokoll maßgeblich.
- `qualitaet.js` verwendet die echten Funktionen für Menüwahl, Quellenwechsel und Controllerkonstruktion. Medienfähigkeit, vorhandener Dateibeleg, Zulässigkeit und Umgebung werden simuliert. Die zweite Prüfung vergleicht die zusätzliche Zielprüfung mit dem unveränderten Modus für Start und festgelegtes Ziel. Sie prüft weder Browser-Cookies noch reale Menüverfügbarkeit.
