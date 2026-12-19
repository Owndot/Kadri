# H2-C R1 · App-Übergabe nach ausdrücklicher Auswahl

**Entwicklerurteil für Desktop-Chromium** — Der im letzten Audit beobachtete Sitzungsversand ist im Produktbau behoben. Der Stand ist bereit für die unabhängige Nachabnahme durch Claude. H2 bleibt bis dahin offen. H3, Plattformgrenzen, Gates 2–4 und alle Freigabesperren bleiben unverändert.

| Stand | Git-Identität |
|---|---|
| Basis B | `5b15ea68fde679ce0c8a8307d0ffe93e1e495cf8` |
| Vor-Audit O mit unverändertem folge.py | `7f81ce49ceb25ff321730acdbd034973df08560d` |
| Produkt und Tests K, dev/h2c-explicit-output | `0d24059add4e573d6428da003eb15dd2c72c55b9` |
| Älterer App-Prüfer P | `772cdce5717e5ab69c273c332c63ff92ce01715b` |

Der Folgecommit enthält nur die Übergabe und [bereinigte Messwerte](h2c-r1-explicit-output/messwerte.txt). Die Auditstände bleiben eigene Arbeitsbäume. Keine Berechtigungs-, Manifest-, Hintergrund- oder Helper-Änderung.

## Entscheidung

Das automatische Vorladen der Endadresse konnte selbst bei korrekter anonymer HLS-Wiedergabe eine neue Sitzung auslösen. Eine Ausnahme für erkannte Playlists würde andere Kandidaten und alternative Adresssuchen offenlassen. Ein anonymer Vorabruf würde weiterhin signierte Adressen verbrauchen und könnte eine ungeeignete Antwort für den späteren ausdrücklichen Auftrag liefern. Deshalb beginnt die App-Auflösung erst bei einer bewussten Auswahl. Das kostet bei Bedarf die Laufzeit einer Anfrage nach dem Klick.

- **Wiedergabe.** src/170 hat keinen App-Aufruf mehr. Es gibt weder einen Vorrat aufgelöster Adressen im Player noch dauerhaft gespeicherte App-Ergebnisse der beiden Beitragsadapter. Die Wiedergabeentscheidung in src/127 und die HLS-Loader bleiben unangetastet.
- **Eingabe.** src/190 bindet die App-Aktion direkt an den sichtbaren Menüeintrag. Der unsichtbare Knopf und sein programmatischer Klick entfallen. Die Menüwahl und der als Standard eingestellte externe Player (src/260) verlangen eine vom Browser bestätigte Eingabe. Das bestehende Verbot der externen Übergabe per Frame-Relais gilt weiter.
- **Gültigkeit.** src/180 bindet die Auswahl an Dokument, Video, Medienepoche, Player, Quellenrevision und bei Bedarf Beitragskennung. Doppelte Auslösung während eines gültigen Auftrags startet keinen zweiten. Schließen vor Abschluss oder Wechsel entwertet die Antwort. Nur eine gültige Übergabe darf selbst schließen und danach den Intent auslösen. Eine neue Öffnung entwertet ältere Aufträge auch bei identischer Adresse. Bereits versandte Anfragen lassen sich dadurch nicht rückgängig machen.
- **Gemeinsamer Ausgang.** src/090 prüft mit mediaOutputFor Ursprung und Ziel bis zur verzögerten Navigation. Nur hier wird für die beiden Videoaktionen finalUrl angefordert. src/080 verlangt in der Erweiterung die Brücke. Bei fehlendem Kanal gibt es keinen Seiten-Fetch. Der explizite H1-Wunsch, die PSL-Prüfung und die Behandlung bestehender Brückenfehler bleiben erhalten. Die Sitzungsberechtigung der Wiedergabe wird durch die App-Aktion nicht erhöht.
- **Nebenwege.** Die beiden Beitragsadapter in src/270 suchen erst auf ausdrückliche Auswahl und prüfen vor jedem Versuch die Gültigkeit. Bei fehlender Datei bleibt man im Player. Teilen bleibt eine separate Aktion. Die HD-Suche in src/060 darf einen vor dem Öffnen begonnenen Versuch auswerten, danach keine weiteren Sitzungsversuche aus der alten Suche starten. Diese Metadatenabrufe bleiben an die eigene Origin gebunden und folgen keinen Weiterleitungen. Dadurch können weniger HD- oder App-Quellen verfügbar sein. Die übrige vorgelagerte Quellenerkennung ist kein neuer Prüfgegenstand.

## Entscheidende Nachweise

Linux, Chrome for Testing 158.0.8127.88, Playwright 1.62.0, Node 24.22.3. Synthetische Medien und frische Profile in separaten Netz-Namespaces mit ausschließlich Loopback. Keine realen Anmeldedaten, kein Kontakt zu Mediendiensten.

| SHA-256 | Artefakt |
|---|---|
| `7861672fc35f174c234b69f1809fb2960bb94fd0dcad9f84373020c76e7e77c8` | B dist/chrome/content.js |
| `0cda3b06f371e59fea3f8f3e303ef35388158c0fdbc15f75586adb64eff760aa` | K dist/chrome/content.js |
| `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` | beide dist/chrome/background.js |

**Produktvergleich.** Die Seite macht nur die Adresse list.mp4 bekannt. Die Typprüfung erkennt HLS. W ist die angemeldete Seiten-Origin, B in den Serverzeilen die fremde Origin. Cookie am ersten W-Abruf, dann anonyme B-Variante und zwei anonyme W-Segmente mit rotem Gastbild. Der Browserkontext beobachtet den Service Worker separat. Auf der Basis kam zwischen Hauptplayer und Vorschau ein angemeldeter Zwei-Byte-Abruf an. Beim Klick wurde sein Ergebnis wiederverwendet (2/5). Auf K blieben Öffnen, Wiedergabe, Vorschau und Menüaufbau ohne Worker-Auftrag. Erst nach dem Klick kam genau ein angemeldeter W-Abruf mit HTTP 206 an (5/5). Eine erste Testseite lieferte bereits beim Seitenaufbau das Manifest. Dadurch war die Playlist vorab bekannt und die Auflösung blieb auf beiden Ständen aus. Dieser Vorlauf (je 4/5) ist für den Vergleich ungültig. Der endgültige Test verlangt die Typprüfung als Vorbedingung.

| Weitere Gegenproben auf K | Ergebnis |
|---|---|
| Unverändertes folge.py aus O, range, label, mixed, suffix, direct, close, quality | 20/20, keine Worker-Anfrage |
| HLS-Produktprüfer einschließlich Weiterleitungen, AES, Wechsel und Neuwahl | 26/26 |
| K1/K7/N6/N7 | 4/4 |
| produkt.py aus P, appW, appF, appB, save | 28/28, gesperrtes Ziel ohne weiteren Schritt |
| H1-Oberfläche im Testbau | 27 bestanden, 0 FAIL, 2 INVALID für unverändert ausgebliebene angemeldete Typproben |
| Chromium-Komponenten für Herkunft, externe Übergabe, Manifestidentität und Typ | 29/29, 7/7, 13/13, 26/26 |
| Lokale Funktionsmodelle für Adapter, fehlenden Kanal und späte HD-Wiederholung | 6/6 |
| H1-Brückenkontext, Weiterleitung, Typprobe, Sitzung und nativer Start | 213/213, 374/374, 59/59, 11/11, 34/34 |
| Priorität, Download-Diagnose, Drossel | PASS, 102/102, 27/27 |

Die H1-Oberfläche löst die drei zuvor fehlenden App-Aktionen jetzt nach Untertiteln und Speichern per Menü aus. Die bisherigen Positiv- und Sperrbedingungen gelten weiter. Die alten Auth-Fehler werden durch diese Arbeit nicht geschlossen. Keine pauschale Wiederholung der Projektregression. Die Modelle für Beitragsadapter ersetzen keine Tests gegen reale Dienste. Die Browserprüfer belegen die Übergabe bis zur Ausgabeabsicht, keine Annahme durch eine Android-App.

**Separater Funktionsbefund.** Im ersten Herkunftslauf (28/29) wurde im selben JavaScript-Aufruf geschlossen und sofort wieder geöffnet. Ohne Vollbild entfernt history.back den vorher eingetragenen Verlaufseintrag asynchron. Das alte popstate kann den neuen Player schließen. Ein isolierter Vergleich ohne App-Aktion reproduzierte dies sowohl auf B als auch K. Dazu im Komponentenaufbau mit startFullscreen=false eine laufende MP4 schließen, einmal sofort und einmal nach dem nächsten popstate erneut öffnen und nach 500 ms die Instanz prüfen. Der korrigierte Test öffnet nach dem Ereignis, hält die alte Auflösung weiterhin offen und verlangt nach ihrer Antwort null Intents und einen aktiven neuen Player. Der Sonderfall bleibt als separates Thema der Verlaufssteuerung dokumentiert.

## Reproduktion für die Nachabnahme

B, K, O und P sind absolute Pfade auf die obigen Arbeitsbäume. K darf die dokumentierte Branchspitze sein. NS_WRAP startet seinen Befehl ohne Proxy in einem eigenen Netz-Namespace mit ausschließlich aktivem Loopback. KADRI_CHROMIUM ist der lokale Starter mit `--headless=new --disable-background-networking --no-proxy-server`. Aufbau und Erzeugung der Zusatzmedien für die historischen Prüfer gemäß README der jeweiligen Auditverzeichnisse in O und P. Für den neuen Produktvergleich genügen ffmpeg und OpenSSL. Alle Fälle einzeln auswerten. Die rote Basis hat Exit 1, der H1-Oberflächenlauf wegen der beiden INVALID Exit 2.

```bash
export TMPDIR="$(mktemp -d)" KADRI_CHROMIUM NS_WRAP PYTHONDONTWRITEBYTECODE=1
for tree in "$B" "$K"; do
  (cd "$tree" && "$NS_WRAP" node tools/build.js --test && sha256sum dist/chrome/{content,background}.js)
done
cd "$K"
produkt() {
  local build="$1"
  shift
  "$NS_WRAP" env PYTHONPATH="$PWD/tests" KADRI_EXT="$build/dist/chrome" python3 -u "$@"
}
for tree in "$B" "$K"; do produkt "$tree" tests/test_h2c_app_output_ext.py; done
produkt "$K" tests/test_h2c_hls_session_ext.py
H2B_ONLY=K1,K7,N6,N7 produkt "$K" tests/test_h2c_no_native_ext.py
for f in p0a_redirect_provenance p1_external_seek p0a_manifest_identity p0a_source_type h1n_redirect_ui_ext; do
  "$NS_WRAP" env PYTHONPATH="$K/tests" KADRI_EXT="$K/dist/test" python3 -u "tests/test_$f.py"
done
for f in h2c_app_output h1_bridge_context h1n_bridge_boundary type_probe_bridge h2c_session_gate h2b_native_decision player_priority download_diag h2_probe_throttle; do
  node "tests/${f}_check.js"
done
for f in range label mixed suffix direct quality close; do
  produkt "$K" "$O/docs/handoffs/audit-h2c-hls-session-boundary/folge.py" "$f"
done
(cd "$P" && produkt "$K" docs/handoffs/audit-h2c-controlled-mp4/produkt.py appW appF appB save)
```

Für die unabhängige Entscheidung besonders wichtig sind die vollständige Serverfolge ab dem ersten Abruf, der Worker vor und nach der App-Auswahl, überholte Antworten, Freigaben bei geänderter Quelle und die Trennung von explizitem H1-Auftrag und laufender Wiedergabe.
