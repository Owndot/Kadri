# Architekturentscheidung zur Diagnose in Kadri

**Entwicklungsstand** auf `dev/privacy-lifecycle`, ausgehend von `8108afd866edf2d180d373acc0c4a64568a9bc70`.
Code und Prüfer liegen in `b67624e`. Diese Bewertung gilt für Owndot/Kadri. Sie ist keine Freigabe.

## Befund und Priorität

Die höchste Priorität in diesem Änderungssatz hat der Weg vom Inhaltsskript in die Zwischenablage.
Am Ausgangsstand erzeugt `openDiag` im Modul `src/280` beim Öffnen beide Berichte. Die Vollfassung
bleibt in einer Ereignisfunktion erhalten, auch wenn der Nutzer sie nie auswählt. Bei einem
Seitenwechsel im selben Dokument kann sie dann den vorherigen Zustand zeigen. Die URL-Maskierung
auf zusammengebautem Text erkennt etwa eine Abfrage ohne Gleichheitszeichen nicht zuverlässig.
Bei fehlender Clipboard-API stellt `copyText` aus `src/090` den Text in ein kurzlebiges Feld im
DOM der Website. Ein lokaler Test mit MutationObserver wies dieses zusätzliche Feld nach.
Der Test misst die Sichtbarkeit des Feldes. Er liefert keinen Hinweis auf eine Übertragung an Dritte.

### Bewertung der bestehenden Architektur

| Bereich | Was trägt | Schwäche und Konsequenz |
|---|---|---|
| Browsergrenze | `chrome/page.js` beobachtet im Seitenkontext, das isolierte Inhaltsskript und der Hintergrund übernehmen eigene Aufgaben. Die Rechteprüfung bleibt beim Hintergrund. | Die weitreichenden Hostrechte machen jede Übergabe ins Seitendokument relevant. Der Dialog verwendet ausschließlich das bestehende geschlossene Shadow-DOM. |
| Netzwerk | Der Chrome-Hintergrund serialisiert die Kopfphase mit `headerGate`. Das begrenzt gleichzeitig wirksame Ausnahmen. Die Antwortkörper können parallel eintreffen. | Änderungen an der Warteschlange hätten Auswirkungen auf viele Abrufzwecke. Für die Diagnose genügt der bereits vorliegende Zustand. An Regeln, Abrufen und Warteschlange wurde nichts geändert. |
| Quellen | `src/045` und `src/065` unterscheiden Medientyp, Bindung und Lebensdauer eines Elements. | Die Anzeige wertete separat nur Dateiendungen aus. So erschien eine korrekt abgespielte HLS-Liste als unbekannt. Die Anzeige fragt jetzt `mediaTypeOf` mit der ursprünglichen Adresse ab. |
| Helfer | `channel/channel-service.js` trennt Bedienung, Kopplung und Downloads. Das begrenzte Auftragsjournal speichert die URL als Hash. | Auftragsname und Hash bleiben potenziell zuordenbar. Eine Änderung der Aufbewahrung braucht eigene Tests für Neustart und Wiederaufnahme. Die Android-Implementierung liegt außerhalb dieses Checkouts. |
| Wartung | Die gemeinsamen Skriptteile erlauben denselben Dialog für beide Browser. Das Bauskript prüft die Produktartefakte. | `tools/sync-src.sh` ersetzt die lokalen Skriptteile vollständig. Änderungen aus diesem Branch vor der nächsten Synchronisation abgleichen. Ein künftiger Prüfmodus mit Vorschau der Unterschiede würde versehentliche Verluste verhindern. |

Ein weiterer offener Punkt ist die Kopplung von Diagnose und Quellenauswahl.
`diagFrameSources` verwendet `pageDlOptions`, das über `playerSources` auch Beobachtungen in
der Registry aktualisieren kann. Das bleibt für diesen Schritt erhalten, damit die Diagnose die
tatsächlichen Auswahlgründe zeigt. Für eine spätere Trennung empfiehlt sich eine gemeinsame
Auswertung eines unveränderlichen Schnappschusses. Die Prüfungen zu Bindung, Frische und
Medienwechsel müssen dann dieselben Ergebnisse liefern. Die anonymisierte Diagnose kann also
weiterhin Quellen lokal auswerten, obwohl sie keine Vollfassung mehr vorbereiten muss.

## Abgewogene Lösungen

| Ansatz | Vorteil | Kosten und Grenze |
|---|---|---|
| Weitere reguläre Ausdrücke auf dem fertigen Bericht | Kleiner Eingriff | Unvollständige oder bereits gekürzte Adressen bleiben mehrdeutig. Vorberechnung und Ersatzfeld bleiben bestehen. |
| Vollfassung entfernen | Geringste Datenmenge | Support verliert die Zuordnung von Hosts, Pfaden und Reihenfolge der Kandidaten. |
| **Gewählt** – getrennte Berichte, explizite Auswahl, Adressfelder vor der Ausgabe reduzieren | Anonyme Standardansicht, aktuelle Vollfassung, direkte Tests der Ausgabefelder | Die Vollfassung kann noch personenbezogene Pfade und IDs enthalten. Bei gesperrter Zwischenablage ist ein manueller Schritt erforderlich. |

## Verhalten nach der Änderung

- Beim Öffnen, bei langem Druck und im Relais für eingebettete Videos liefert `diagAnon` technische Angaben.
  Bei einem Fehler bleibt die Meldung fest. Ausnahmenamen, Meldungen und Stapelspuren werden an diesen
  Stellen nicht angehängt. Auch in den geänderten Protokollfeldern für Videoquellen entfallen freie Fehlertexte
  und die Textausschnitte vor einer gefundenen URL.
- Nur ein vom Browser als echt gemeldeter Klick auf den verbundenen Volltextknopf erzeugt den Bericht.
  Die Eingabetaste auf dem fokussierten Knopf funktioniert ebenfalls. Die Erzeugung erfolgt beim Klick.
  Scheitert sie, leert Kadri das Feld und meldet den Fehler, ohne den alten Text zu kopieren.
- `diagUrl` setzt HTTP(S)-Felder aus Herkunft und Pfad zusammen. Benutzerinfo, Abfrage, Fragment
  und mit Semikolon eingeleitete Pfadparameter entfallen vor dem Kürzen. Blob-Adressen erscheinen als
  `blob:`, andere Schemata und ungültige Adressen als `-`. Lange gemischte Kennungen im Pfad werden
  heuristisch gekürzt. Kurze Kennungen, Dateinamen, Seitenpfade und explizite Video-IDs können sichtbar
  bleiben. **Nur die anonymisierte Fassung ist zum regulären Weitergeben gedacht.**
- Im Vollbild liegt der Dialog im Player. Der Text bleibt bei fehlender oder abgelehnter Clipboard-API
  markiert. Ein Status im Dialog weist auf manuelles Kopieren hin. Der Dialog ruft den allgemeinen
  Kopierpfad nicht mehr auf. Die außerhalb des Dialogs verwendeten Kopierwege für Links und
  anonymisierte Kurzbefehle sind unverändert. Bei mehrfacher Auswahl zählt für die Statusanzeige
  nur die letzte Aktion.
- Erneutes Öffnen, Schließen, Aufräumen des Players und `pagehide` entfernen den jeweiligen Dialog
  und leeren sein Feld. Das löscht keine vorher bewusst kopierten Inhalte der Betriebssystem-Zwischenablage.

## Prüfnachweis

Lokale, synthetische Testdaten aus `tests/web` und den Loopback-Testservern. Node 24.22.3,
Python 3.12.14, Playwright 1.62.0, Chrome for Testing 151.0.7922.34 auf Linux.
Der verwaltete Systembrowser lud die Test-Erweiterung nicht. Deshalb lief Playwright mit einem
separaten Testbrowser, frischen Profilen und `--headless=new`. Die Browserrechte der Erweiterung
blieben unverändert. Die Clipboard-Berechtigungen im Test gelten nur für das lokale Testprofil.

Am Ausgangsstand bestand der neue Dialogtest **5 von 13** Prüfungen. Der unveränderte
`test_detect.py` bestand **2 von 3**. Das Video spielte über hls.js, der Bericht zeigte für
`/stream/master` ein Fragezeichen. Beim Umstellen der vier alten Volltexttests auf echte Eingaben
fing außerdem die Gestenfläche des Vollbildplayers drei Klicks ab. Das führte zur Korrektur der
Position des Dialogs. Die ursprünglichen fachlichen Zusicherungen bleiben erhalten.

| Prüfung am Entwicklungsstand | Ergebnis | Schwerpunkt |
|---|---:|---|
| `test_diag_privacy.py` | 13/13 | Offen zugängliche Testoberfläche, synthetischer Klick, echte Tastatur, Adresswechsel, Zwischenablage, Ersatzfeld, Aufräumen |
| `test_diag_prod_ext.py` | 4/4 | Geschlossenes Shadow-DOM im Produkt, unveränderte Zwischenablage beim Öffnen, echte Maus |
| `test_detect.py` | 4/4 | HLS ohne Endung, Typ und fehlende Abfrage im Text |
| `test_basic.py`, `test_streams.py`, `test_menu.py` | 7/7, 5/5, 7/7 | Vollbild, Datei, HLS, Wechsel im selben Dokument, Einstellungen |
| `test_guard.py` | 61/61 | Hintergrundprüfungen über simulierte Browser-APIs |
| `test_h1_trusted_tap_ext.py` | 10/10 | Eingaben und Relais mit lokalem Server |
| `h1_artifact_guard_check.js`, `h1n_guard_build_check.js` | 26/26, 28/28 | Produkt- und Testmerkmale, Abbruch des Baus und veraltete Ausgaben |
| `diag_privacy_check.js` | bestanden | URL-Bestandteile, Protokolle, Kürzung, Typabfrage und Fehlerfall |

Die acht ausgewählten Python-Programme meldeten im abschließenden Lauf insgesamt **111/111**.
Alle 35 Programme unter `tests/*check.js` wurden separat mit Exitcode 0 ausgeführt.
Dabei erhielt `guard_check.js` den Pfad `chrome/background.js` und `ff_net_check.js`
den Pfad `firefox/background.js`. Zusätzlich bestanden die Firefox-Simulationen von
`h1_bridge_context_check.js` (200/200) und `h1n_bridge_boundary_check.js` (20/20).

Im ersten H1-Lauf waren neun Prüfungen erfolgreich und die Positivkontrolle für das eingebettete
Video ungültig. Dieser Lauf zählt nicht als bestanden. Der unveränderte Prüfer erreichte bei der
Wiederholung und im abschließenden Lauf beide Relaisfälle. Die Ursache des einmalig verfehlten Vorzustands ist offen.

### Lokal wiederholen

Im Projektverzeichnis mit Playwright und einem für Erweiterungstests geeigneten Chromium ausführen.
`KADRI_CHROMIUM` kann auf das lokale Testprogramm zeigen. Die Tests benutzen eine Zwischenablage,
deshalb eignet sich eine isolierte Testsitzung.

```bash
node tools/build.js --test
TESTS="test_detect.py test_diag_privacy.py test_diag_prod_ext.py test_basic.py test_streams.py test_guard.py test_menu.py test_h1_trusted_tap_ext.py" bash tests/run_all.sh
node tests/diag_privacy_check.js
node tests/download_diag_check.js
node tests/h1_artifact_guard_check.js
node tests/h1n_guard_build_check.js
```

### Grenzen

- Die Zeile für die Volltextauswahl in `test_mp4.py` verwendet nun ebenfalls einen echten Klick.
  Der dort erforderliche Java-Helfer aus dem separaten Android-Repository stand nicht zur Verfügung.
  Es gab keinen Gerätetest, keinen Lauf mit realem Firefox und keinen Komplettlauf der Python-Suite.
- Die Prüfung von `pagehide` löst das Ereignis synthetisch aus. Der Test ohne Clipboard-API
  deckt den manuellen Weg ab. Ein echter Berechtigungsdialog und die physische Android-Tastatur
  wurden nicht geprüft.
- Die Manifeste, Hintergrundskripte, Kanalmodule, Build-Werkzeuge und Workflows sind gegenüber der
  Basis unverändert. Die [H1-Sperre](handoffs/P0-HARDENING-H1-NOGO-FIXES.md), die Firefox-Sperre,
  Gates 2–4 und die [DASH-Grenzen](handoffs/P0-SANIERUNGSPLAN-SOL.md) gelten weiter.
