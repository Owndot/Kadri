# Gesamtaudit Player, Download und Android-Vorbereitung

Geprüft: `a2deb7155091fe179aba7930f87c520dafda443c` (Produkt `c6c677c5c9af2febac2ebefd06e13a1be7336da5`) gegen die Basis `09d346ae533a967211618a95627543d53ed665e3`. Rote Referenz für A1: `6e45330531561f43005d75301b0f0a4932651124`. Alle Browsermessungen: Chromium-Desktop, Loopback, synthetische Medien. Kein Android-Gerät, kein Firefox, keine echten Webseiten.

## Urteil

| Bereich | Urteil | Geltungsbereich |
|---|---|---|
| 1 Quellenwechsel und Position | **NO-GO** | Der historische 10-s-Fehler ist behoben. Neue Rückschritte K1, F1, F4 |
| 2 HLS | **NO-GO** | Normales Wiederöffnen und direkter Beitragswechsel stimmen. Falsches Video samt App-Ziel in K2 |
| 3 MP4 und Helper | **CONDITIONAL** | Dateien bytegleich, ohne Anmeldedaten. Bedingung: K1 beheben, denn das Angebot hängt am selben Kontext |
| 4 WebM | **PASS** | VP9 mit oder ohne Opus, bekannte Größen, Cues am Ende. Alles andere fällt auf den Spiegel zurück |
| 5 Android-Vorbereitung | **PASS** | Nur die Vorbereitung. Keine Geräteaussage |
| A1 HTML bei App-Auflösung | **PASS** | HTML und XHTML nach Typ oder Anfangsbytes. Grenzen unten |
| B1 Belegführung | **PASS** | Neuer Lauf und 745er-Lauf. Historische Erstfassung bleibt unbelegbar |
| Interne Gesamtintegration | **NO-GO** | Drei Blocker. Danach gezielte Nachprüfung, kein neues Gesamtaudit |

Keine Produkt-, Geräte- oder Release-Freigabe.

## Blocker

**K1 · Seite ändert nur ihre Adresse, Kadri-Player bleibt tot stehen (Rückschritt).**
Kleinster Fall: Video in Kadri abspielen, Seite ruft `history.replaceState` mit neuem Pfad oder neuer Abfrage auf, Video und Element bleiben gleich. Danach auf eine ungepufferte Stelle springen (`url-mp4`, `url-gross`).
Wirkung: MP4 steht bei 0 s ohne Bild. HLS steht an der Zielstelle ohne Daten. Kein Hinweis, der Player schließt nicht. Ohne Bedienung lief die MP4 45 s später ebenfalls nicht mehr. Beim Schließen bekommt die Seite Stelle, Ton und Wiedergabe nicht zurück (`zu-url`). Erneutes Öffnen von HLS ergibt nur den Spiegel ohne App-Eintrag (`url-wieder`). Entfernt die Seite das Originalelement, ist die Wirkung gleich (`entfernt-mp4`, `entfernt-gross`). Die Basis spielt alle diese Fälle weiter. Reine `#`-Änderungen sind nicht betroffen.
Ursache: `documentKey` wechselt mit jeder Adresse ohne `#` (`src/065`). `playbackCurrent()` ist dann dauerhaft falsch, Controller und HLS werden gesperrt, aber nur `emptied` oder `loadstart` schließt den Player.
Korrektur: Laufende Wiedergabe an Dokumentinstanz, Element und Medienepoche binden, nicht an die Seitenadresse. Wird der Kontext wirklich ungültig, den Player immer sichtbar beenden. Gegenprobe in einer Wegwerfkopie: mit stabilem Dokumentschlüssel bestehen `url-mp4`, `url-gross`, `zu-url` und `url-wieder`, und der kombinierte Ablauf bleibt grün.

**K2 · Zurück zum vorigen Beitrag: Kadri spielt und übergibt das falsche Video (Rückschritt).**
Kleinster Fall: HLS A in Kadri öffnen und schließen. Seite zeigt B, dann wieder A über den behaltenen Player, ohne die Liste neu zu laden. Kadri erneut öffnen (`zurueck-app`, viermal gemessen).
Wirkung: Die Seite zeigt A (rot). Kadri spielt B (blau), und „In App öffnen“ sendet die Hauptliste von B. Das ist eine unzulässige externe Übergabe. Die Basis spielt und übergibt A.
Ursache: Die Bindung von A gehört zur alten Medienepoche und wird verworfen (`src/060`). Das ungebundene B bleibt als einziger Kandidat übrig.
Korrektur: Ist die Familie des sichtbaren Videos veraltet, nicht auf eine fremde ausweichen. Entweder A anhand aktueller Segmente oder der Hls-Quelle neu bestätigen oder spiegeln und kein App-Ziel anbieten.

**K3 · Vorgeladener nächster Beitrag plus Adressänderung: ebenfalls falsches Video (Altfehler).**
Kleinster Fall: A wie oben öffnen und schließen, Seite lädt die Hauptliste von B vor und ändert ihre Adresse. Erneut öffnen (`url-wieder-vorgeladen`).
Wirkung: Kadri spielt und übergibt B, obwohl A läuft. Basis und Kandidat verhalten sich gleich. Vorladen ohne Adressänderung ist in Ordnung (`nur-vorgeladen`).
Korrektur: Dieselbe Regel wie K2. Die Korrektur für K1 allein genügt hier nicht (gemessen).

## Weitere Produktbefunde

| Nr. | Befund | Basis | Einstufung |
|---|---|---|---|
| F1 | Beitragswechsel schließt Kadri, das Video der Seite bleibt stumm (`naechster`). `handBack` kehrt vor der Tonrückgabe zurück. Eine frühe Tonrückgabe behebt es in der Wegwerfkopie. | Ton nach Schließen wieder an, neuer Beitrag blieb aber pausiert | Rückschritt, hoch, mit K1 beheben |
| F2 | Seite erneuert nur ihre MediaSource (`recoverMediaError`). Danach nur Spiegel, App-Eintrag fehlt (`recover-app`). | eigene Wiedergabe und App-Ziel richtig | Rückschritt, mittel, mit K2 beheben |
| F3 | App-Auflösung mit JSON-Fehlertext, `<p>…` oder HTML hinter 1.100 Leerzeichen, jeweils Status 200, öffnet die App. 2 Bytes mit 206 ohne Typ ebenso. | unverändert | Altgrenze außerhalb von A1, mittel. `application/json` und Texttypen ohne Medienbeleg ablehnen |
| F4 | Seite tauscht nur die Datei desselben Videos, etwa Qualität oder neue Signatur. Kadri schließt ohne Hinweis, die Seite bleibt pausiert, stumm und an der alten Stelle (`datei-tausch`). | spielt weiter | Rückschritt, mittel. Schließen ist vertretbar, dann aber mit Ton und Hinweis |
| F5 | Nach Adressänderung fehlt im offenen Player das Helper-Angebot für endungslose MP4 (`url-menue`). | Angebot fehlte dort generell | Folge von K1 |

## Was belegt funktioniert

- **Kombinierter Ablauf** (Produktbau, echte Tipps, Helper): Wechsel MP4 A → HLS B und HLS A → MP4 B bei angehaltener Antwort. Danach stimmen Bild, Stelle, Ton, Hauptliste und App-Ziel. Der Helper speichert genau eine Datei, bytegleich mit B. Kein Abruf von A nach dem Wechsel, kein automatischer Auftrag, keine automatische App-Auflösung.
- **MP4:** Endungslose und spät geladene Quelle, Wechsel bei offenem Downloadmenü, Seite mit eigenem Blob. Der alte Menüeintrag startet nichts. Der Helper erhielt nie eine Blob-Adresse, Cookies, Authorization oder Referer. Adressen mit doppelten Parametern bleiben unverändert.
- **WebM:** Zwei Encoder-Varianten und eine Datei ohne Ton spielen mit eigenem Bild und richtigem Sprungziel. Beschädigte Fortsetzung und geänderte Dateigröße beenden den Player mit Grund. Die Seite erhält den Ton zurück und bleibt pausiert. Nach Seitenwechsel oder Schließen kein weiterer Abruf. Fremde Quelle mit Umleitung zurück zur angemeldeten Seite: alle Abrufe ohne Cookie. Cues vorn, unbestimmte Größe und VP8/Vorbis werden vor dem Start abgelehnt. Neuer Prüfer: Basis 6/2, Kandidat 13/0.
- **Android:** Sauberer Klon, Anleitung wörtlich befolgt: Vorprüfung und Start gelingen, 113 Dateien, fremder Host 403, ungültige Adresspaare abgelehnt. Zusätzlich an einer privaten Testadresse ohne Sicherheitsausnahme gemessen: MP4, HLS und WebM spielen. Fall L unterscheidet wirklich, denn die HTML-Probe läuft und die Kontrolle mit echter MP4 öffnet die App. Alles Emulation.

## Astras Bilanz

- **Identität:** 20 Commits, letzter Produktcommit und 80 Build-Dateien durch eigenen Bau bestätigt, Bauhash `b8a686ea…24c36`.
- **2.860 PASS** enthalten Position 14, HLS 41, MP4 147, WebM 13 und Android 26. **MP4→HLS 5** ist separat (2.865 im konsolidierten Stand, 2.869 über alle Versuche). Dieser Test besteht auch auf der Basis und belegt daher keine Verbesserung.
- **Eigene Läufe:** 23 Programme auf dem Kandidaten mit denselben Zählern wie in der Übergabe, siehe [programme.tsv](audit-player-download-android-readiness/programme.tsv).
- **S4a:** 43 Szenarien stimmen mit der Fallliste überein. 346 Prüfungen sind 343 Szenarioprüfungen und 3 Aufbauprüfungen. Der Prüfer ist seit dem letzten Audit unverändert, daher keine Wiederholung. Aussage der Matrix: Erkennung ohne DASH-Angebot, keine DASH-Wiedergabe durch Kadri.

### MP4 129/143 → 147/147

Alle 143 alten Fallnamen sind noch vorhanden. Vier kamen hinzu: Angebot verschwindet beim Medienwechsel, zurückbehaltener Eintrag startet nichts, Spieler nach Austausch geschlossen, Spieler nach Quellenverlust geschlossen.
Alle 14 früheren Abweichungen scheitern auch mit dem **neuen** Prüfer auf dem Basisprodukt. 13 sind also Produktkorrekturen bei gleicher oder strengerer Erwartung. „Eigener Player spielt die direkte MP4“ hat eine geänderte, gleich strenge Erwartung (Controller, Bild, Netzpfad statt interner Adresse) und ist ebenfalls durch das Produkt grün geworden. Keine entfallene Abdeckung.
**Datenschutzkontrolle mit eingebauten Fehlern:** Cookie und Referer im Helper lassen sechs Fälle scheitern. Der echte Helper verweigert Cookies zusätzlich selbst. Adressen in Speicher und anonymer Diagnose lassen fünf Fälle scheitern. **Nicht erkannt** wird eine Adresse in Hinweistexten: „Hinweise ohne URL oder Token“ prüft am Ende eine leere Liste, auf Basis und Kandidat. Die neue Ausgabemaskierung verdeckt das zusätzlich im Protokoll. `test_h2c_mp4_privacy_ext` deckt Hinweise in P1 bis P3 ab.

### Vier FAIL und drei INVALID

Gleiches Ergebnis mit gleichen Prüfern und Medien auf Basis und Kandidat.

| Fall | Voraussetzung und Ursache | Wirkung | Art |
|---|---|---|---|
| Facebook: eigener Player mit MP4 dieses Videos | Testserver gibt `Content-Range` nicht per CORS frei, Testdatei ist VP8 | Spiegel statt eigener Wiedergabe | bekannte Produktgrenze, Erwartung veraltet |
| Vorschaubild beim Spiegeln | Vorschau nur noch aus schon dekodierten Bildern | beim Spulen nur die Zeit | bewusste Einschränkung |
| Vorschaubild aus der MP4 des Beitrags | wie oben | wie oben | bewusste Einschränkung |
| Anzeige wie fertig am Reel-Ende | Player steuert hier den Spiegel statt des Originals. Tiefere Ursache nicht geklärt | „0:04 / Live“ statt Endzeit und „noch einmal“ | Altfehler, niedrig |
| H1N U1 und U3 | angemeldete Typprobe wurde früher bewusst entfernt | keine | veraltete Tests |
| Privacy P4 | fremde Quelle ohne CORS, kein bleibender Player, Menü nicht messbar | keine belegt. Speicher, Hinweise, Diagnose dort bestanden | fehlender Nachweis |

**WebM und Facebook:** Mit CORS-Freigabe und VP9/Opus spielt der Kandidat eigenständig, die Basis lehnt ab. Mit den vorhandenen Testdaten ändert die WebM-Unterstützung nichts. Der Test bliebe auch dann rot, weil er die Beitragskennung in der internen Adresse sucht. Aussagen über das echte Facebook sind daraus nicht ableitbar.

## A1 und B1

**A1:** Rote Referenz: `audit_app_html` 0/6 und `test_app_html_ext` 26/21. Kandidat: 6/0 und 47/0, App-Fälle 55/0, Größen- und Zeitgrenzen 25/0. Zwölf eigene Varianten: Typschreibweise, Typliste, Tab-Parameter, UTF-16 ohne Typ, Kommentar vor Doctype und Status 401 werden abgelehnt, ohne Navigation, ohne Ersatzabruf, Player bedienbar. Endungslose Medien und Medien mit falschem Typ `text/plain` werden weiter übergeben. 65.536 Bytes gehen durch, 65.537 werden abgelehnt.
**B1:** Prüfer-, Eingabe- und Bauhashes beider Läufe aus Git nachgerechnet. Erstlauf, Versuche und letzter Stand sind getrennt und widerspruchsfrei. 13 eigene Protokolle sind bytegleich mit den gemeldeten. Die Prüferdateien der historischen Zahlen (92 FAIL, 33 INVALID) sind nicht rekonstruierbar und hier nicht eingerechnet.

## Reihenfolge der Arbeiten

1. K1 und F1 gemeinsam: Kontext an Dokumentinstanz binden, bei Ungültigkeit immer schließen, Ton zurückgeben.
2. K2, K3 und F2 gemeinsam: keine Ausweichwahl auf eine fremde HLS-Familie. Im Zweifel spiegeln und kein App-Ziel.
3. Prüfer ergänzen: Adressänderung vor, während und nach Kadri, Rückkehr A → B → A, neue MediaSource, entferntes Element. In `test_position_ext` und in der Android-Testseite schaltet die Seite den Ton selbst ein und verdeckt damit F1. Android-Fall B entsprechend ändern und eine Adressänderung aufnehmen.
4. F4 mit Hinweis und Tonrückgabe, dann F3.
5. Leere Hinweiskontrolle in `test_mp4` reparieren. Facebook-Erwartung und H1N U1/U3 aktualisieren.
6. Gerätetest erst mit dem korrigierten Kandidaten.

Nachprüfung: die genannten Fälle, der kombinierte Ablauf sowie Position, HLS, MP4 und App-Fälle.

## Nachweise und Grenzen

[ergebnisse.tsv](audit-player-download-android-readiness/ergebnisse.tsv) enthält die eigenen Proben je Stand, inklusive der fehlgeschlagenen. „Gegenkorrektur“ ist die Wegwerfkopie. Wiederholung:

```bash
A=docs/handoffs/audit-player-download-android-readiness
$A/medien.sh <Medienordner> <Kandidat>
$A/lauf.sh <Baum> <Kandidat> <Medienordner> ga_url.py url-mp4,url-gross,zu-url,zurueck-app,url-wieder-vorgeladen,naechster,recover-app,datei-tausch
$A/lauf.sh <Baum> <Kandidat> <Medienordner> ga_kombi.py mp4-dann-hls,hls-dann-mp4,menue-wechsel,spaet
```

Weitere Prüfer: `ga_webm.py`, `ga_a1.py`, `ga_lan.py`, mit `BAU=test` `fb_variante.py`. Voraussetzungen wie in der Übergabe. K1 bis K3, F1 und F2 wurden mindestens zweimal gemessen, F3, F4 und die 45-s-Messung einmal je Stand. Eigene Aufbaufehler (fehlende Kopfzeile, verfehlter Tipp, Testrichtlinie, unwirksame eingebaute Fehler) wurden korrigiert und zählen nicht als Produktbefund. K1 wurde für WebM nicht eigens gemessen, der Controller ist aber derselbe. FFmpeg 6.1.1 statt 7.1.5, daher weichen 30 der 110 HLS-Testdateien bytegenau ab.
