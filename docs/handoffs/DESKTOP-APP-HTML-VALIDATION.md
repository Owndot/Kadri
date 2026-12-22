# Keine Anmeldeseite an die App

**A1 im geprüften Chromium-Produktbau bestanden. B1 für neue Läufe umgesetzt, historische Zuordnung teilweise offen.** Die unabhängige Nachprüfung steht aus. Keine erneute H2- oder Gesamtfreigabe.

Lokaler Branch `fix/desktop-app-html-validation` ab `6e45330531561f43005d75301b0f0a4932651124`. Beide GitHub-Referenzen geprüft. Der Audit `b5bc2c9460c263a4dc1e8cb85dbdcbc075dc8ca5` wurde separat gelesen. Seine grenze.py läuft unverändert aus dem Git-Objekt. Kein Auditcommit übernommen.

| Gegenstand | Identität |
|---|---|
| Produktfix | `22adec1465633e3ee0571f1242932ba8893de36b` |
| Geprüfter Stand mit Prüfläufer | `93f8737d763d986bed7d52a0e661da252cfe97f0` |
| SHA-256 dist/chrome/background.js | `9c017e556da7e61ce9bafa404e138eb4376325afd56d6664d33d16aff8c00b76` |
| SHA-256 Bau, 80 Dateien | `ed554ffd8f9270a3e5f127871b1665dcfd74a9c6982fb945bfd637cc9d0871ec` |

[Wiederholung für Claude](desktop-app-html-validation/LAUF.md) · [Dateihashes](desktop-app-html-validation/build.sha256). Ein zweiter lokaler Bau bestätigte alle 80 Dateien. Gegenüber der Basis änderten sich ausschließlich die beiden Chromium-Hintergrunddateien im Produkt- und Testbau.

## Entscheidung vor der Ausgabe

Nur der Hintergrund sieht bei der Zwei-Byte-Auflösung die ursprünglichen Antwortköpfe und den Körper. Sein bisheriges Erfolgssignal übermittelt bereits eine bestätigte Endadresse ohne Typ oder Körper. Deshalb lehnt er vor diesem Signal text/html und application/xhtml+xml unabhängig von Schreibweise und Parametern ab. Das gilt auch für 206 und nach einer Weiterleitung. Bei fehlender, generischer oder widersprüchlicher Deklaration prüft er zusätzlich bis zu 1.024 ohnehin gelesene Anfangsbytes über Chunkgrenzen auf typische HTML-Anfänge. Kein neuer Abruf. Ein Widerspruch genügt zur Ablehnung. Weder Dateiendung noch ein positiver MIME-Typ überstimmen erkennbares HTML.

Die bestehende Fehlerbehandlung von finalUrlGM und sendVideoToApp genügt. Nur ein aktueller Auftrag erhält den Hinweis. Kein Schließen, Ersatzlink oder Intent bei Ablehnung. Unverändert bleiben H1, vollständiger Abschluss vor Erfolg, Vier-Sekunden-Frist und 64 KiB je Antwort. Eine größere 200 bei ignorierter Range bleibt gesperrt. Die Grenze betrifft gelesene Antwortdaten, nicht bereits vom Server gesendete Bytes.

**Grenze.** Zwei Bytes ohne eindeutigen MIME-Typ beweisen keine Medienidentität. Verdecktes oder erst später erkennbares HTML und andere Fehlerformate wie JSON werden nicht zuverlässig erkannt. Das Verfahren erhält zulässige Quellen ohne Endung und vermeidet eine zusätzliche Netzwerkprobe.

## Messungen

| Programm | Basis | Korrektur |
|---|---:|---:|
| test_app_html_ext, gleicher Prüfer | 26/47 | 47/47 |
| Unabhängige HTML-Fälle | 0/6 | 6/6 |
| Bisheriger unveränderter Prüfer | – | 55/55 |
| Unabhängige Grenzen und Lebensdauer | – | 25/25 |
| App-Modell, H1-Kontext, H1-Weiterleitung | – | 25/25, 213/213, 374/374 |

[Echte Bedienung](desktop-app-html-validation/app.tsv) · [Auditmessungen](desktop-app-html-validation/audit.tsv). Bei der Anmeldung ein Auftrag, zwei Worker-Ereignisse und zwei Servereingänge. Bei der direkten HTML-Antwort jeweils einer. Alle sieben negativen Varianten erzeugten vorher je zwei Intent-Versuche, jetzt null. Hinweis sichtbar und „Mehr“ erneut bedienbar. Der unabhängige Serverzähler erfasst nur den Start. Eigene Messung einschließlich Weiterleitungsziel. CDP belegt Browsernavigation, keine Android-Annahme.

Direkte Playlist ohne Auflösung, bestätigte gleiche Adresse und Weiterleitung funktionieren. Erfolgreich waren auch echte MP4-Anfangsbytes an endungslosen Zielen ohne Typ bzw. als Octet-Stream und die synthetische 206 mit zwei Bytes bei ausgewiesenen 5 GB. Abriss, späte Antwort, Schließen und Quellenwechsel führten zu keiner Übergabe. Anonyme HLS-Folge und Zahl der Aufträge separat geprüft.

## Welche Messung zählt

[Basis](desktop-app-html-validation/base.tsv) · [Erstlauf](desktop-app-html-validation/first.tsv) · [alle Versuche](desktop-app-html-validation/attempts.tsv) · [konsolidiert](desktop-app-html-validation/consolidated.tsv).

Maßgeblich ist die vollständige Wiederholung `21ae809299ba4cc3b92470645d99f505` mit 7/7 Programmen und 745 PASS, 0 FAIL, 0 INVALID. Während des ersten Kandidatenlaufs `4b1697589687498b9f95edc1fac23054` habe ich versehentlich zwei Prüfdateien im laufenden Arbeitsbaum für eine Gegenprobe verändert und exakt wiederhergestellt. Die damaligen Momentaufnahmen an Start und Ende zeigten beide einen sauberen Stand. Der erste Lauf bleibt deshalb trotz gleicher Zähler nur als Protokoll erhalten. Zwischen beiden Läufen änderte sich allein desktop_evidence.py. Es prüft nun auch Änderungen der lokalen Dateimetadaten während der Ausführung.

[Separate Werkzeugkontrolle](desktop-app-html-validation/control.tsv) im eigenen lokalen Klon. Ein Kommentar in der Testhilfe ändert den Hash der Prüfumgebung, eine Änderung im Einstiegsskript zusätzlich dessen Hash. Der künstliche Fehler im letzten Versuch bleibt in der Endauswertung rot, der Erstlauf bleibt grün. Zwischenzeitliche Änderung mit Wiederherstellung, fehlender Erstlauf und doppelte Kennung wurden erkannt. [Kontrollprotokoll](desktop-app-html-validation/control.txt).

## Historische Belege und Restpunkte

[Erster Integrationslauf](desktop-app-html-validation/historical-first.tsv) · [16 weitere Messungen](desktop-app-html-validation/historical-repeats-and-additions.tsv). Originalpläne, Fortschrittsdateien, Rohlogs und Exitcodes separat privat gesichert. SHA-256 des lokalen Archivs `ad61673bff9183e68bf77cc7c366584b4261b06addb1375c3e5624b5d14e0a84`.

- 165 Starts und 165 Endstatus im Fortschrittsprotokoll. 136 mit Exit 0, 25 mit 1, drei mit 2, einer mit −15. Die Zählregel erfasst 6.158 positive Aussagen, 98 FAIL und 32 INVALID. Darin sind 60 positive Zeilen aus vier Teilprotokollen enthalten (Diagnose-Timeout, abgebrochener Metadatentest, passive Messung, Browserdownload). Der Lauf endete mit „Bau verändert“. Keine abgeschlossene grüne Regression.
- 154 Einstiegsskripte blieben im Git-Verlauf von 6aeee65 bis fe17bab konstant, elf variierten. Das belegt die versionierten Varianten. Für **keinen** historischen Versuch ist der tatsächlich gelesene Prüfer einschließlich Hilfen per Laufhash gesichert. Plan-Commit und identische Bauhashes ersetzen diesen Beleg nicht. Die damalige Auswahl nachgerechnet ergibt wieder 146/168 Programme mit Exit 0, 6.236 PASS, **92 FAIL und 33 INVALID**. Keine Umwertung.
- **Offen, Quellenwechsel bei 10 s.** Der Audit beobachtete im Testbau teils den Start einer eingesetzten zweiten Quelle bei 10 s. Das ist ein beobachteter Fehlstart. Wird das Element vor dem zweiten Metadatenereignis entfernt, ist die Messung ungültig. Externe Manipulation des Kadri-Elements im Testbau belegt keine Produktregression. Nächster Schritt ist ein Quellenwechsel mit nachweislich gebundenem Element und getrenntem Zeitstempel für den vorgemerkten Sprung.
- HLS-Unterliste, Helper-Angebote, Spiegelhinweise, Standardplayer und Altprüfer bleiben separat. Keine Änderung an Berechtigungen, Helper, Wire-Protokoll oder Freigabesperren. P0-C, P1, produktives DASH, Gates 2–4, Signierung, APK, Plattformen und Release bleiben gesperrt.
