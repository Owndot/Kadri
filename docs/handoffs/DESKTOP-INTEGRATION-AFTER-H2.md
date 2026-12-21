# Desktop-Chromium nach H2

**App-Übergabe PASS im geprüften Desktop-Umfang. Integration CONDITIONAL.** Die fünf reproduzierten Fehlübergaben sind geschlossen. Das Delta zeigt keinen neuen bestätigten Sicherheitsblocker. 22 Programme enden mit Fehlerstatus. Die Ergebnisse tragen die unabhängige Prüfung des Deltas und der offenen Nachweise. Eine Produktfreigabe lässt sich daraus nicht ableiten.

## Prüfstand

Lokaler Branch `dev/desktop-integration-after-h2` direkt ab `d84cc6039c0321e93ea34afcbbe43e1e857e6a3e`, dessen Elterncommit ist `0d24059add4e573d6428da003eb15dd2c72c55b9`. Produktbasis und unabhängige H2-Abnahme gegen GitHub abgeglichen. [Entwicklerbericht](H2C-R1-EXPLICIT-OUTPUT.md) und Audit `5c52f559ded2de9b46ede6a693d76ac705d48b58` separat ausgewertet. Der Auditcommit ist kein Vorfahr.

Produkt seit `3815422` unverändert. Geprüfter Code- und Teststand **`fe17bab752683a423919e744fb99af0590109779`**. [Umgebung und Start](desktop-integration-after-h2/LAUF.md) mit synthetischen Medien, gepinnten Playern, echtem Desktop-Helper und isoliertem Loopback. Nach der Vorbereitung im Repository ausführen.

```bash
sha256sum --quiet -c docs/handoffs/desktop-integration-after-h2/bau.sha256
JOBS=3 python3 tests/desktop_integration.py "$D/run"
```

| Gruppe | Programme | Exit 0 | PASS | FAIL | INVALID |
|---|---:|---:|---:|---:|---:|
| Python-Regression inkl. Chromium und Erweiterung | 91 | 69 | 2384 | 92 | 33 |
| Node außerhalb Kanal | 46 | 46 | 1834 | 0 | 0 |
| Kanal inkl. Helper | 13 | 13 | 735 | 0 | 0 |
| S4a, 43 Szenarien | 1 | 1 | 346 | 0 | 0 |
| Ergänzungen inkl. DASH-Helper | 17 | 17 | 937 | 0 | 0 |
| **Gesamt** | **168** | **146** | **6236** | **92** | **33** |

[Je Programm](desktop-integration-after-h2/programme.tsv) zählt die letzte Messung auf identischem Bau. Der Lauf begann mit 165 Programmen bei `6aeee65`. Währenddessen wurden Prüfer repariert und drei Kontrollen ergänzt (MP4-Original, Aktivierung, M9-Diagnose). Geänderte Fälle wurden im Hauptlauf oder gezielt danach ausgeführt. Die Tabelle ist eine konsolidierte Auswertung und kein ununterbrochener Durchgang ab dem letzten Commit. Keine Doppelzählung der Vorläufe, der Basis oder der Zusatzkontrolle B-1.

Anfangs meldete der Läufer einen geänderten Bau. Chromium hatte pro Erweiterung einen Regelindex unter `_metadata` ergänzt. Nur diese beiden Pfade sind ausgenommen. Alle ursprünglichen 82 SHA-256 blieben gleich. Ein separater Neubau aus dem Git-Archiv von `fe17bab` bestätigte die [80 entpackten Dateien](desktop-integration-after-h2/bau.sha256) und beide ZIP-Inhalte. Archivzeitstempel können variieren.

| Datei | SHA-256 des Prüflaufs |
|---|---|
| Basis chrome/content.js | `0cda3b06f371e59fea3f8f3e303ef35388158c0fdbc15f75586adb64eff760aa` |
| chrome/content.js | `86827360fcce066453666afb1babdb6eb3054cb33b4ad103d0d642e46b86dc29` |
| test/content.js | `629ef1308be19c4e8d1571393f2f15104cc294b3c52e0fe5d509d418112e91dd` |
| chrome und test, background.js | `88860efbbfb814d5a379c9d9685f074f1ec565d37cdfa20394ff66dd5c440938` |
| kadri-chrome-1.12.18.zip | `5a9991054c6786ddfae5786114769768a5b5d29cc7b0ab7d636dad7bb556747c` |

## Wann die App starten darf

Die Startadresse kann auch bei Fehlern in einem Ereignis stehen. Der Hintergrund bestätigt die Zwei-Byte-Anfrage für `player-resolve` erst nach den H1-Prüfungen und vollständigem Lesen einer nicht leeren Antwort mit echter Endadresse. Er zählt die Bytes ohne den Film zu puffern. Ich habe die Auflösung auf 64 KiB begrenzt. Das schützt bei ignorierter Range auch ohne Längenangabe. Große 200-Antworten fallen dadurch aus.

Nur das abschließende `onload` nach `done` mit HTTP 200/206, gültiger HTTP(S)-Adresse und ohne Fehlersignal zählt. Zustandsmeldungen genügen nie. Der erste Abschluss gilt, auch bei Abbruch oder nach vier Sekunden. Kein Ersatzabruf bei fehlender Brücke. Der gemeinsame Ausgang prüft Auftrag, Quelle und Ziel erneut. Nur ein aktueller Fehler zeigt den Hinweis. Direktziele und fertige Adapteradressen behalten ihren Weg.

**[Gleicher Prüfer, echte Maus, geschlossener Produktbau](desktop-integration-after-h2/app.tsv)** · Basis 40/55, Kandidat 55/55. Auftrag am Erweiterungsport, Worker-Ereignisse, Servereingang und CDP-Ereignis `Network.requestWillBeSent` für `intent:` getrennt gemessen. Die Messung endet beim Browserversuch. Eine Android-Annahme ist offen.

- Vor Auswahl bei anonymem HLS in allen zehn Fällen null App-Aufträge und null Intents. Zusätzliche HLS-Stichprobe 5/5. Keine Sitzungsaufwertung der Folge.
- Gleiche Adresse bei 206 und kurzem 200 sowie zulässige Weiterleitung erfolgreich. Ein Auftrag, zwei gleich gerichtete Intent-Versuche durch den vorhandenen zweiten Weg nach 900 ms bei aktivem Tab. Direkte Playlist ohne Auflösung mit einem Versuch.
- Fremder Hop, Timeout mit nachträglicher Antwort, abgerissene 206, 403 und zu große 200 führten auf der Basis jeweils zu zwei Versuchen mit dem Ursprung. Jetzt jeweils null, Hinweis und bedienbares Menü. Beim fremden Hop zwei Worker-Ereignisse, kein Eingang am fremden Server. Schließen vor Abschluss auf beiden Ständen ohne Ausgabe.

Node 25/25 deckt unter anderem Zwischenstände, Schutzfehler, Brückenausfall, Frist, veraltete Aktionen und Adapter ab. Der instrumentierte Quelltest zur Herkunft 30/30 prüft auch den externen Standardplayer. Nur die vertrauenswürdige Auslösung führte zur Ausgabe, HTTP-Fehler blieben ohne Ausgabe. Die konfigurierte Vorgabe wurde im Quelltest gesetzt. Eine gespeicherte Einstellung im Produktprofil wurde damit nicht geprüft.

## Offene Arbeit nach Priorität

1. **Quellenbindung und MP4.** [Befunde und Nachweisgrenzen](desktop-integration-after-h2/BEFUNDE.md) einschließlich [36 historischer FAIL und neun INVALID](desktop-integration-after-h2/historie.tsv). Alle 36 bleiben rot. Sechs INVALID wiederholen sich, drei Auflösungen sind neu messbar. Für die 14 MP4-Abweichungen zuerst eine eindeutige Originaldatei ohne Endung mit konkurrierendem Kandidaten prüfen. Kein Start allein aufgrund von Metadaten.
2. **H2-Restpunkt.** Beim Wiederöffnen war teils die Unterliste desselben Videos ausgewählt. Kein beobachteter Wechsel zu einem anderen Beitrag, ungefragter Auftrag oder Sitzungswechsel. Als Nächstes zwei unterscheidbare Beiträge beim Wiederöffnen prüfen. Ein synchron ausgelöstes popstate ist kein echter zweiter Tipp. Bereits vorhandene Adapterabrufe über phMp4 und fetchHD gehören zur Quellensuche. Deren Zuordnung separat prüfen.
3. **Messlücken.** P4 ohne Menü und zwei künstliche MSE-Wechsel mit entferntem Element bleiben ungültig. Hier zuerst eine erreichbare Oberfläche bzw. ein weiter gebundenes Element herstellen. BFCache bleibt separat eingeschränkt. Keine Wiederöffnung abgenommener Pakete.

P0-C, P1, produktives DASH, Gates 2–4, Signierung, APK, Plattform- und Releasefreigaben bleiben gesperrt. Berechtigungen, Helper und Wire-Protokoll unverändert. Keine Rohprotokolle oder Profile im Übergabepaket.
