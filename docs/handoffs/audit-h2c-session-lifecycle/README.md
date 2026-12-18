# Reproduktion zur [Nachabnahme](../INDEPENDENT-REVIEW-H2C-R1-SESSION-LIFECYCLE.md)

## Herkunft

Vier GitHub-Spitzen frisch abgerufen und vollständig verglichen. Je ein getrennter Git-Arbeitsbaum. Die beiden früheren Prüfer blieben unverändert.

| Kürzel | Commit | Verwendung |
|---|---|---|
| R | `4a75f9759ad1fc9d4a444a6306a591916f8f75e7` | fix/h2c-session-lifecycle, Elternstand des Auditbranches |
| B | `3cbfe6e9edfc8f2ca708893d8b54fe7fdfcd3aba` | fix/h2c-session-continuity |
| O | `b43d2c2593651bf0e897044eda97c25ea3251f12` | audit/h2c-session-continuity-review |
| P | `772cdce5717e5ab69c273c332c63ff92ce01715b` | audit/h2c-controlled-mp4-review |

Vollständiger Produkt- und Testvergleich B..R, sieben Dateien, +440/−20. fb43623 ändert 040, 127, 130 und 170 sowie beide JS-Modelle. a257ff3 erweitert den Browserprüfer. 4a75f97 ergänzt ausschließlich die Übergabe mit [Bericht und §7](../H2C-R1-SESSION-LIFECYCLE.md). `qualitaet.js` liest relativ zum aktuellen Verzeichnis. Deshalb aus B und R aufgerufen. Der Aufruf aus O in §7 liest die Basis. Beide PASS inklusive 108 Kombinationen.

| Artefakt | SHA-256 |
|---|---|
| B content.js | `c6724dce567c46eae9f372405696eb611f776c0b97ad1afd2030a0f6e3055672` |
| R content.js | `8a111ef59a2913921939649516aeb129a1d2c81d703c6796785389d4dc0a9381` |
| beide background.js | `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` |
| O wechsel.py | `4faaa853f9d20fc8cfa5c9d29ae10a45cb2c9e290527d85d0293e64a763652b2` |

## Lokaler Ablauf

Bash ab diesem Auditbaum, inklusive der unveränderten Produktquellen von R. B, O und P als absolute Pfade auf die obigen Arbeitsbäume setzen. Linux, Chrome for Testing 158.0.8127.88, Playwright 1.62.0, Node 24.22.3, ffmpeg 7.1.5, Desktop-Chromium mit Touch-Profil aus common.py. Nur dist/chrome für Browsermessungen. KADRI_CHROMIUM ist eine ausführbare Hülle um den lokalen Browser mit `--headless=new --disable-background-networking --no-proxy-server` und Weitergabe aller Argumente. NS_WRAP ist eine ausführbare Bash-Datei. Gleichwertige Variante mit iproute2 für den ausschließlich lokalen Betrieb (im Lauf Loopback per ioctl aktiviert).

```bash
#!/bin/bash
set -eu
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
exec unshare --user --map-root-user --net bash -ec 'ip link set lo up && exec "$@"' bash "$@"
```

Frisches privates TMPDIR. Die Seite besteht nur aus Testdaten. Ein synthetisches Hostlabel erfüllt den Kennwert des Qualitätsadapters. Chromium löst alle Namen auf Loopback auf. Der neue Prüfer verweigert den Start mit weiteren Netzschnittstellen. Die Adapterdaten simulieren die Qualitätsliste, ohne den Player zu verändern. Keine Messung an einem realen Dienst.

```bash
R="$PWD"
A="$R/docs/handoffs/audit-h2c-session-lifecycle"
W="$O/docs/handoffs/audit-h2c-r1"
export TMPDIR="$(mktemp -d)" PYTHONDONTWRITEBYTECODE=1
export KADRI_CHROMIUM NS_WRAP
for repo in "$B" "$R"; do
  (cd "$repo" && node tools/build.js --test && sha256sum dist/chrome/{content,background}.js && node "$W/qualitaet.js")
done
PYTHONPATH="$R/tests" python3 -c 'import h2c_media as m; print(m.colors())'
for c in red blue; do
  file="$TMPDIR/kadri-h2c-$c-v1.mp4"
  ffmpeg -v error -xerror -i "$file" -f null -
  ffmpeg -v error -i "$file" -t 20 -c copy -f mpegts "$TMPDIR/$c.ts"
  ffmpeg -v error -xerror -i "$TMPDIR/$c.ts" -f null -
done
produkt() {
  local build="$1"
  shift
  "$NS_WRAP" env PYTHONPATH="$PWD/tests" KADRI_EXT="$build/dist/chrome" python3 -u "$@"
}
for build in "$B" "$R"; do
  for f in probe cors late retry single plain hidden retryLater direct; do
    (cd "$O" && produkt "$build" "$W/wechsel.py" "$f")
  done
  H2C_ONLY=L-sesslate,L-double,L-anew produkt "$build" tests/test_h2c_session_ext.py
  for f in master variant full; do produkt "$build" "$A/bedienung.py" "$f"; done
done
for f in initial guest open overlap same repeat cache segment segment fresh; do
  produkt "$R" "$A/bedienung.py" "$f"
done
H2C_ONLY=L-probe,L-cors,L-503 produkt "$R" tests/test_h2c_session_ext.py
H2C_ONLY=L-late produkt "$R" tests/test_h2c_session_ext.py
H2B_ONLY=K1,K7,N6,N7 produkt "$R" tests/test_h2c_no_native_ext.py
node "$A/referenz.js"
for m in h2c_session_gate h2c_mp4_ctl type_probe_bridge h1_bridge_context h1n_bridge_boundary h2_probe_throttle; do
  node "tests/${m}_check.js"
done
AUDIT_ROOT="$O" MUT_PAR=1 python3 docs/handoffs/h2c-r1-session-lifecycle/werkzeuge/mut_l.py L-M1 L-M4 L-M6
```

Serielle Wiederholung, Ausgänge einzeln bewerten. Im Audit wurden für parallele Prozesse separate temporäre Ordner, vorab geprüfte Medienkopien, eigene Profile und Protokolle verwendet. Rückbauten nur in temporären Kopien. Für die Überprüfung aus P die vier synthetischen MP4-Dateien nach P, `docs/handoffs/audit-h2c-controlled-mp4/README.md`, Abschnitt „Medien und Gegenprobe zum Sitzungswechsel“, ins TMPDIR legen. Vorhandene synthetische Dateien per ffprobe geprüft (Rot und Blau je 80 s, AV1 46 s, groß 120 s).

```bash
(cd "$P" && produkt "$R" docs/handoffs/audit-h2c-controlled-mp4/produkt.py appW appF appB save fast reject hidden late)
```

## [Messwerte](messwerte.txt) lesen

- W bezeichnet die Seiten-Origin, B die fremde Origin. Nach der Rolle stehen + oder − für vorhandene oder fehlende synthetische Anmeldedaten, dann HTTP-Status und Zeit. `~` markiert den Antwortversuch einer gehaltenen Anfrage. Status 0 bedeutet noch offen. Zeitangaben sind laufabhängig. Die Zeit des Klicks wird nach Rückkehr des Mausklicks gedruckt. Der Versand kann wenige Millisekunden davor liegen.
- I zeigt alle Gruppen aus SERVER. `page` ist per Header markiert. `probe` fordert 4096 Bytes an, `ctl` die Controllerbereiche. 302 leitet zum nächsten Eintrag weiter. Beim ersten und vierten 503 bestätigt der Rohvergleich denselben Bereich vor und nach der Wiederholung. Bei `cors` meldet CDP in beiden Bauten MissingAllowOriginHeader. II enthält die Kadri-Reihenfolge aus MEAS mit Sitzungsanteil je Schritt. Das Seitenoriginal ist dort ausgefiltert. Farben aus dem dargestellten Bild.
- III zeigt die Rollenfolge mit Eingabe- und Bildzeitpunkten. `adapter` und `page` vor der Auswahl dienen dem Aufbau. `native` zwischen Schließen und Neuwahl ist das ausdrücklich von der Testseite gesetzte Original. Der Prüfer trennt es per Sec-Fetch-Dest. `same` gibt die alte Antwort erst nach neuem Controllerstart frei. Wegen der langen Wartezeit kann die alte Probe bereits abgebrochen sein. `overlap` liefert den unabhängigen kurzen Fall mit anderer Qualität innerhalb der Zehnsekundenfrist. Der erste Segmentlauf nutzt die Servermessung, die Wiederholung zusätzlich CDP. Bei `master` und `variant` ist die rote Basis die Positivkontrolle für die Erreichbarkeit der HLS-Kette.
- IV enthält benannte Modell- und Browserergebnisse. Für L-M1, L-M4 und L-M6 jeweils aktiver Rückbau mit Exit 1 und benanntem Fehler gegenüber Exit 0. Die letzten Spalten geben die fehlgeschlagenen Prüfungen an. Mehrfachnennung entspricht mehreren Assertions. Der unabhängige Automat trennt auch offene und bereits erledigte Tickets. Nach dem ersten wirksamen Fehler gibt es kein weiteres offenes Sitzungsticket.
- **INVALID im Vorlauf** war die Bildkontrolle mit einem sechs Sekunden kurzen HLS-Stück. Der Messzeitpunkt lag zu nahe am Wiedergabeende. Mit 20 Sekunden ist die erlaubte Wiedergabe blau. Beim ersten Basisversuch für `full` war zusätzlich eine HLS-Adresse im Seitentext auffindbar. Der isolierte Vergleich entfernt sie. Nur die korrigierten Kontrollen zählen. Ein 200 belegt einen erneuten Abrufversuch, die gelesene Datenmenge bleibt offen.
