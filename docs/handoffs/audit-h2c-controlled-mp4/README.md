# Reproduktion · H2-C

[Urteil](../INDEPENDENT-REVIEW-H2C-CONTROLLED-MP4.md) · [Messauszug](messwerte.txt) · [Regression](bilanz.txt)

Alle Befehle ab Repositorywurzel des lokalen Auditbranches. Nur mit synthetischen Daten und isoliertem Chromium ausführen. Verwendet wurden Linux, 2 CPU-Äquivalente, Chrome for Testing 158.0.8127.88, Python 3.12, Playwright 1.62.0, Node 24.22.3 und ffmpeg 7.1.5. `tests/common.py` verwendet Desktop-Chromium mit 400 × 800 CSS-Pixeln, Faktor 2, Mobil- und Touch-Emulation. Das ist kein Android-Nachweis. Für `KADRI_CHROMIUM` einen absoluten Pfad zum lokalen Browser-Wrapper setzen, der Chromium mit `--headless=new --disable-background-networking --no-proxy-server` und den durchgereichten Argumenten startet. Keine externe Verbindung. Für jeden Browserlauf ein eigener Netz-Namespace mit ausschließlich aktivem Loopback und ein neues Profil. Die folgende gleichwertige Hülle braucht iproute2 und aktivierte Benutzer-Namespaces. Die Prüfungen liefen mit der vorhandenen Loopback-Hülle des Vor-Audits. Keine externen Medien und kein Helper-Dienst erforderlich.

```bash
set -eu
export TMPDIR="$(mktemp -d)"
export PYTHONPATH="$PWD/tests" PYTHONDONTWRITEBYTECODE=1
A="$PWD/docs/handoffs/audit-h2c-controlled-mp4"
base=06e486fa1503f1ab9b8f3df32ad0e24ef71c9584
: "${KADRI_CHROMIUM:?Lokalen Chromium-Wrapper setzen}"
loopback_test() {
  unshare --user --map-root-user --net bash -ec 'ip link set lo up && exec "$@"' bash "$@"
}
auspacken() {
  mkdir "$TMPDIR/$1"
  git archive "$2" | tar -xC "$TMPDIR/$1"
}
produkt() {
  loopback_test env KADRI_EXT="$PWD/dist/chrome" python3 -u "$@"
}
testbau() {
  loopback_test env KADRI_EXT="$TMPDIR/test/dist/test" python3 -u "$@"
}
git diff --exit-code a6a60b3 "$base" -- . ':!docs'
git log --reverse --format='%H %P' ad25493.."$base"
node tools/build.js
auspacken test "$base"
(cd "$TMPDIR/test" && node tools/build.js --test)
cmp dist/chrome/content.js "$TMPDIR/test/dist/chrome/content.js"
sha256sum dist/chrome/{content,background}.js
python3 "$A/bilanz.py"
```

## Medien und Gegenprobe zum Sitzungswechsel

```bash
python3 -c 'import h2c_media; print(h2c_media.large())'
for c in red blue; do
  ffmpeg -v error -f lavfi -i color=c=$c:s=320x180:r=25:d=80 \
    -f lavfi -i sine=frequency=440:duration=80 -c:v libx264 -threads 1 \
    -qp 22 -g 25 -bf 0 -sc_threshold 0 -c:a aac -movflags +faststart "$TMPDIR/$c.mp4"
done
ffmpeg -v error -f lavfi -i testsrc2=s=320x180:r=25:d=46 \
  -f lavfi -i sine=frequency=660:duration=46 -c:v libaom-av1 -cpu-used 8 \
  -crf 38 -g 50 -threads 2 -c:a aac -movflags +faststart "$TMPDIR/av1.mp4"
produkt "$A/produkt.py" guest identity cross return slow av1 switch || echo "Vergleich auswerten"
produkt "$A/produkt.py" fast mix late reject hidden cors away
produkt "$A/produkt.py" appW appF appB save preview
produkt "$A/gleichlauf.py"
```

`guest` löscht nur die synthetischen Cookies des frischen Profils und setzt sie nach dem Vergleich wieder. Die Dateien Rot und Blau sind mit dem genannten Encoder je 785313 Bytes lang. Das Skript prüft die Größen. Andere Encoder können andere Dateilängen erzeugen. `identity` verwendet dieselbe Serverlogik mit Testcookie. Nur am Endpunkt entscheidet die Sitzung über die Farbe. `cross` und `return` verwenden stattdessen durchgehend dasselbe große Medium mit starkem ETag. `mix` schaltet erst beim Sprung um. `late` liefert ab dann eine gleich lang aufgefüllte HLS-Liste als MP4. Die Markierungen bestehen aus einem lokalen Host, Pfad, Port, Dateinamen und Abfragewert. Es werden nur Trefferflags gespeichert.

Die gemessene Zielzeit folgt aus ffprobe-Dauer und gerundeter Klickposition in der nutzbaren Breite des Balkens mit je 7 px Rand. Der Test liest das erste danach abgetastete Bild per requestVideoFrameCallback, nicht den Sollwert aus dem Player. Toleranz unter 1 s einschließlich Darstellung und Abtastverzug. Ein Treffer im vorherigen Puffer ist ungültig für diesen Nachweis. `gleichlauf.py` nutzt das originale Worklet und die Auswertung unverändert. Über CDP bindet es die Messung direkt an das geschlossene Video und kontrolliert zusätzlich die tatsächliche Landung nach +10 s.

## Bestehende Prüfer und rote Referenzen

Jeden Lauf getrennt auswerten. Exit 1 und 2 kommen in den Referenzen und Altprüfern vor. Bei aktivem `set -e` vor den folgenden Einzelaufrufen auf manuelle Statusauswertung wechseln.

```bash
set +e
git show be274d5:docs/handoffs/audit-h2-h3-integrated-hardening/drossel.js > "$TMPDIR/drossel.js"
for ref in 85cc6d0 638ba06 ad25493; do
  auspacken "$ref" "$ref"
  (cd "$TMPDIR/$ref" && node tools/build.js && cd dist && node "$TMPDIR/drossel.js")
done
(cd dist && node "$TMPDIR/drossel.js")
for k in h2n_throttle_store h2_probe_throttle h2c_mp4_ctl h2b_native_decision; do
  loopback_test node "tests/${k}_check.js"
done
referenz() {
  loopback_test env KADRI_EXT="$TMPDIR/$1/dist/chrome" H2B_ONLY="$2" python3 -u "$A/netz.py"
}
referenz 85cc6d0 K1,N3,N4
referenz 638ba06 K1,N6,N7,K7
referenz ad25493 K1,N3b
H2B_ONLY=K1,N3,N3b,N4,N6,N7,K7,V produkt "$A/netz.py"
H2B_ONLY=K1,N3b,H produkt "$A/netz.py"
produkt tests/test_h2c_no_native_ext.py
produkt tests/test_h2c_mp4_ext.py
produkt tests/test_h2c_guard_ext.py
testbau tests/test_h2c_av_sync_ext.py
testbau tests/test_h2c_mp4_privacy_ext.py
testbau tests/test_h1n_redirect_ui_ext.py
testbau tests/test_p0a_auth_nogo_ext.py
```

`netz.py` ergänzt im Prüfprozess CDP und eine Klassifikation der Hintergrundanfragen. K1 muss mitlaufen. Ein Vorlauf an 638ba06 ohne K1 hatte zwei INVALID und wurde mit K1 und K7 wiederholt. Bei `drossel.js` ist der ausgegebene Wahrheitswert maßgeblich, alle vier Exits sind 0.

## Gegenmutationen

Ausschließlich in neuen Archivkopien. Die erste Mutation verschiebt den Regler um sechs Sekunden, die zweite öffnet den alten Schalter. Nur in der abgeschotteten Testumgebung ausführen.

```bash
for i in ziel probe; do
  auspacken "$i" "$base"
  (cd "$TMPDIR/$i" && python3 "$A/mutation.py" "$i" && node tools/build.js)
done
grep -Fq 'to = clamp(to - 6' "$TMPDIR/ziel/dist/chrome/content.js"
grep -Fq 'function authProbeUseful() { return true; }' "$TMPDIR/probe/dist/chrome/content.js"
loopback_test env KADRI_EXT="$TMPDIR/probe/dist/chrome" H2C_ONLY=L1 python3 -u tests/test_h2c_guard_ext.py
loopback_test env KADRI_EXT="$TMPDIR/ziel/dist/chrome" H2C_ONLY=G1 python3 -u tests/test_h2c_mp4_ext.py
loopback_test env KADRI_EXT="$TMPDIR/ziel/dist/chrome" python3 -u "$A/produkt.py" fast
```

## Leseschlüssel zum Messauszug

- Auszüge aus separaten Prozessen. `cdp85`, `rot638`, `b`, `cdp` und `achse` bezeichnen die fünf Referenz- und Netzläufe in obiger Reihenfolge. B wurde ohne Zusatzbeobachter gemessen. `native`, `funktion`, `schutz`, `sync`, `privacy`, `ui` und `nogo` sind die sieben regulären Prüfer. `nogo2` wiederholt den letzten. `avprod` ist der CDP-Gleichlauf. `mprobe`, `mreg` und `zielneu` sind die drei Mutationsläufe.
- `original` ist der Produktdurchlauf mit 32 s AV1. `vergleich` ergänzt den Gast, 46 s AV1, ein explizites Farburteil und bis zu 13 s für die Übergabe vom Original. `speichern` und `preview` liefen einzeln. Vorläufe mit zu frühem Umschalttest, künstlichem Diagnoseklick oder irrtümlich erwartetem Autostart der Seite wurden verworfen. Die finale Fassung nutzt echte Klicks und startet das pausierte Original zum Wiederöffnen explizit als Seite.
- `NET` gruppiert nach Rolle, Hostnummer (0 Seite, 1 Subdomain, 2 andere Site), Endpunkt, Cookie vorhanden und Zeitpunkt nach dem ersten Sprung. Danach stehen die CDP-Ereignisse. `writes` zählt erfolgreiche Server-Schreibvorgänge in Bytes, `payload` die von CDP gemeldeten Datenbytes, `complete` die kodierten Größen abgeschlossener Anfragen inklusive Header. CDP filtert bei diesen Summen die Probe und Auflösung per Range. Nur bei reinen Controllerläufen vergleichen. Zeitfenster von Zwischenstand und Endsumme unterscheiden sich.
- `PRIV` enthält Länge der anonymen Diagnose, Anzahlen der Hinweisbeobachtungen und Menüpunkte sowie Treffer in Speicher, Hinweisen, Menü, anonymer und voller Diagnose. `SAVE` erfasst Vollabrufe, Gleichheit mit der MediaSource-URL, Dateigleichheit und Speichertreffer. `OUT` nennt Schema und Endpunktflag. `SWITCH` nennt Breiten alt, neu, nach Freigabe der verspäteten Antwort und die Zahl neuer alter Anfragen. `PREVIEW` nennt Sichtbarkeit, reine Zeitanzeige, leere Videoquelle und Schema des Hauptvideos.
- `solo` wiederholt den A/V-Testbau ohne parallele Browserprüfer. Die Regressionsbilanz gibt je auffälligem Programm Herkunft, Name, Exit, FAIL, INVALID und Abbruchflag an. Die zwölf abweichenden Exits sind aus Abschluss, Fehlern und den Regeln von `tests/common.py` rekonstruiert.
