# Kadri am Testgerät prüfen

**Vorbereitung, keine Gerätefreigabe.** Ziel ist ein Samsung Galaxy S26 Ultra mit Android 17, One UI 9 und Vivaldi. Modell und Versionen erst beim Test ablesen. Ein Prüfgerät mit bereits freigegebenem Testprofil und vorhandenem Kandidaten ist Voraussetzung für Erweiterungstests. Ohne diese Voraussetzungen nur die Medienseite prüfen. Keine Installation oder Signierung, keine produktive APK. Keine persönlichen Konten, synchronisierten Profile, echten Medien oder Zugangsdaten.

## Start auf dem Testrechner

Aus dem Repository mit Python 3.10 oder neuer und FFmpeg samt ffprobe, libx264 und AAC starten. Der Start erzeugt zwei Videos im temporären Verzeichnis und prüft Listen, Segmente und Codecs. Dauer je Beitrag 36 Sekunden. Die vorhandene WebM enthält VP9 und Opus. Lautstärke vor dem ersten Tipp reduzieren.

```bash
python3 tests/android_readiness.py
```

Der Standard bindet nur an Loopback. Am Rechner die ausgegebene Adresse mit Port 8791 aufrufen. Alternativ prüft `python3 tests/android_readiness.py --check` nur die Voraussetzungen. Scheitert der Lauf, zuerst Portbelegung, FFmpeg-Encoder und vollständige Testdateien prüfen. Kein allgemeiner Dateiserver erforderlich.

**Erst für den Gerätetest** den ersten Server mit Strg+C beenden. Rechner und Testgerät in ein isoliertes privates WLAN ohne Internet und ohne fremde Teilnehmer aufnehmen. Zwei freie bzw. zugewiesene private IPv4-Adressen im selben Subnetz prüfen. Keine Portweiterleitung, kein Gastzugang oder Tunnel. Nur den Gerätezugriff auf TCP 8791 zulassen. Beispieladressen durch die tatsächlichen Testadressen ersetzen.

```bash
python3 tests/android_readiness.py --bind 192.168.50.10 --device 192.168.50.11
```

In Vivaldi auf dem Gerät die gedruckte HTTP-Adresse öffnen. Der Server akzeptiert nur den eingestellten Host mit Port und die beiden IP-Adressen. Er prüft den privaten Adressblock, keine Netzmaske oder Geräteidentität. HTTP ist unverschlüsselt. Bei Netzwechsel, unerwartetem Zugriff, Anmeldeaufforderung oder fremdem App-Ziel abbrechen. Keine Sicherheitsausnahme für HTTP, fehlende APIs oder gesperrte private Ziele einrichten. Nach dem Test Server stoppen, Zwischenablage und lokale Testdaten leeren.

## Durchführung

Pro Zeile eine Messung in [der Vorlage](geraet.tsv) erfassen. Vor jedem Bereich Seite neu laden. Original mit Ton laufen lassen, bis der Kadri-Knopf erscheint. Bei fehlender Erweiterung, Plattformfunktion oder Prüfbarkeit **UNGEPRÜFT** eintragen. Bei gestörtem Aufbau **INVALID** und Ursache festhalten. Nur tatsächlich Beobachtetes mit **PASS** oder **FAIL** bewerten. Wiederholungen in neuen Zeilen, keine Überschreibung. Keine URLs, Gerätekennungen, Kopplungscodes, Diagnosetexte oder Bildschirmfotos in die Tabelle übernehmen.

| Fall | Schritte und erwartetes Verhalten | Fehlerindikator |
|---|---|---|
| A | „A · Rot“ starten, „Auf 10 s“, Kadri öffnen. Rot mit tiefem Ton läuft ab der aktuellen Stelle. An der Leiste auf etwa 22 s ziehen. Bild und Zeit folgen nach Loslassen. | Neustart bei 0, Rücksprung auf 10 s oder fremdes Bild |
| B1 | A starten, „Auf 10 s“, „Nur Adresse in 8 s“, Kadri öffnen und bis nach dem Adresswechsel offen lassen. Bild und Ton laufen weiter. Auf etwa 22 s ziehen, schließen, Ton des Originals prüfen, wieder öffnen. | Player schließt, Bild steht, Sprung auf 0, Original stumm |
| B2 | A starten, „Auf 10 s“, „B in 8 s“, Kadri öffnen. Beim Wechsel schließt der alte Player mit Hinweis. **Jetzt nichts antippen, auch nicht die Lautstärke.** B muss von selbst hörbar sein (blau, höherer Ton) und bei seiner eigenen Zeit laufen. Das Ergebnis eintragen, erst danach erneut öffnen und A/B/A schnell tippen. | B stumm, altes Bild, zwei Tonspuren, Sprung in B auf die alte Zeit oder alte Dateiauswahl |
| H | Hauptliste A öffnen, unter „Mehr“ die Qualität auf 180p setzen. Zeit bleibt erhalten. Schließen, Original ggf. fortsetzen, wieder öffnen. Automatik, 180p und 360p und Ton vorhanden. Hauptliste B muss blau sein. Einzelliste A hat Ton ohne künstliche Stufen. | Nach Öffnen nur eine Variante, kein Ton oder Beitrag A statt B |
| HG | Seite neu laden, nur „A · gebündelt“ starten, Kadri öffnen. Eigene Wiedergabe in Rot mit tiefem Ton, 180p und 360p wählbar, „In App öffnen“ vorhanden. Der Player der Seite ist hier wie auf vielen echten Seiten nicht global erreichbar. | Keine Qualitätswahl oder kein App-Eintrag (nur Spiegelbild) |
| U | HLS erneut öffnen, „In App öffnen“ bewusst wählen. Nur bei vorhandenem freigegebenem lokalem Empfänger prüfen, ob der passende Beitrag mit Ton ankommt. Den exakten Listentyp nur bei beobachtbarem Ziel bewerten. | Selbsttätige Übergabe, stumme Unterliste, falscher Beitrag |
| M | „Ohne Endung · 2 s“ und sofort Kadri und Downloadmenü öffnen. Die erste kontrollierte 64-KiB-Anfrage wird verzögert. Bei verfügbarem Download-Helper erscheint das Angebot erst mit bestätigter Datei. Während des Ladens auch B über den Timer prüfen. | Automatischer Auftrag, Angebot für ein anderes Video, internes Blob-Ziel oder alte Auswahl bleibt wirksam |
| K0 | Ohne Kopplung „Herunterladen“ wählen, Hinweise und Einstellungen kontrollieren. Kein Helper-Start, keine Gerätesteuerung. | Erfolgsmeldung, Auftrag oder Änderung der Systemhelligkeit |
| K1 | Nur mit bereits autorisierter Testkopplung Fähigkeiten prüfen. Bei unterstütztem Download „Mit Helper herunterladen“ bewusst wählen. Für die private Netzadresse sichere Ablehnung erwarten. Keine Umleitung an einen Ersatzdienst. Bei fehlender Funktion den Hinweis prüfen. | Abruf eines privaten Ziels durch den Geräte-Helper, falsche Erfolgsmeldung oder unaufgeforderter Ersatzweg |
| L | „HTML bei App-Wahl“ spielt B. Bei der App-Auflösung antwortet der Server auf die Zwei-Byte-Probe mit HTML. Keine App-Übergabe, Hinweis und weiter bedienbare Oberfläche. | App startet mit HTML oder unbestätigter URL |
| W | „VP9 mit Opus“ starten. Bild und Ton, Pause, Weiter, an den Anfang und ans Ende spulen, schließen. Bei fehlender Codec-Unterstützung Ablehnung oder Spiegel gesondert melden. | Schwarzbild, eingefrorene Zeit, falscher Ton oder weiterer Ton nach Schließen |
| T | Mit echtem Finger „Mehr“ → „Einstellungen“ bis unten scrollen, zurück. Vollbild, hochkant und quer drehen, Gerätetaste/Geste Zurück. | Letzte Zeile verdeckt, ungewollte Auslösung, doppelter Player oder unbeabsichtigtes Verlassen der Seite |
| R | A und HLS einzeln in den Hintergrund legen und zurückkehren. Bei Bedarf bewusst fortsetzen. | Fremder Beitrag, ungefragter App- oder Downloadstart, doppelter Ton oder falsche Position |
| D | Teilen abbrechen. Bei manuellem Kopieren nur den markierten Testlink lokal vergleichen. Nach langem Druck auf den Kadri-Knopf nur die anonyme Kurzdiagnose prüfen. Auswahl offen lassen, neu laden. | Adressbestandteile in Kurzdiagnose, Erfolg ohne Kopie oder alter Text nach Neuladen |

Die IP-Sperre des Android-Helpers bleibt bestehen. Erfolgreicher Dateitransfer, Abbruch, erneute Auswahl und exakte Parameter werden ausschließlich mit dem gepinnten Desktop-Harness und synthetischer Loopback-Ausnahme gemessen. Desktop-Emulation belegt weder Vivaldi-Unterstützung noch Touchhardware, Systemgesten, Android-Ablage oder App-Empfang. Für weitere Eingabefälle gilt die [ursprüngliche Checkliste](../ASTRA-PRODUCT-READINESS-UI.md#L66).
