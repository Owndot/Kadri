# H2-C · Unabhängige Nachabnahme von MP4 und HLS

Desktop-Chromium 158 · Produktstand `5b15ea68fde679ce0c8a8307d0ffe93e1e495cf8` · [Aufbau und Reproduktion](audit-h2c-hls-session-boundary/README.md)

| Gegenstand | Urteil | Evidenz |
|---|---|---|
| R1 durchgängige Sitzungsgrenze | **NO-GO** | Der alte Segmentfehler ist geschlossen. Eine automatische Adressauflösung hebt die Anonymität wieder auf. |
| HLS-Funktion | **PASS im geprüften Umfang** | Hauptplayer, Vorschau, Qualitätswechsel, Live, Teilsegmente, Audio und AES-128 mit den unten genannten Einschränkungen |
| MP4-Regression | **PASS** | Ignorierte Range nur einmal angefragt, 206 mit Sprüngen stabil, Modi getrennt |
| Datenschutz / H1 in der Medienfolge | **NO-GO** | Unangeforderter Sitzungsabruf an der Seiten-Origin. Kein Beleg für einen Übertritt zur fremden Origin oder einen Fehler im separaten expliziten H1-Auftrag. |
| H2 intern | **NO-GO** | Ein reproduzierbarer Versand reicht für die Ablehnung. H3, Gates 2–4 und sämtliche Plattform- und Freigabesperren bleiben unverändert. |

## Blocker · Automatischer Abruf nach anonymer Wiedergabe

[Messreihe I](audit-h2c-hls-session-boundary/messwerte.txt), `last-range`. W ist die angemeldete Seiten-Origin, B eine fremde Origin. Die Seite markiert ihre eigenen Abrufe. W empfängt dabei das synthetische Cookie. Ein einziger echter Tipp öffnet den Player. Die Adresse `list.mp4` liefert eine gültige HLS-Playlist. Kadri erkennt und spielt sie. Es gab weder eine zweite Auswahl noch einen Auftrag zum Öffnen in einer App.

| ms ab Versuchsbeginn | Serverereignis | Sitzung |
|---:|---|---|
| 3701 / 3721 | B MP4-Probe 206, Controller 401 | nein |
| 3727 | W Typprüfung 206 | nein |
| 3842 / 3902 / 3998 | W Manifest, Variante und erstes Segment, jeweils 200 | nein |
| **4227** | **W dieselbe Manifestadresse, Service Worker, Range bytes=0-1, 206** | **ja** |
| 5670 / 5716 / 5736 | W erneute HLS-Kette der Vorschau | nein |

Der Server sah das Cookie **229 ms nach dem ersten Segment**. Das Browserkontext-Ereignis ordnet genau die passende Range dem Service Worker zu. Das Seiten-CDP sieht die Fetch-Kette, keinen nativen Medienersatz. Wer nur das rote Gastbild, die hls.js-Abrufe oder das Seiten-CDP prüft, übersieht den Versand. Wiederholung `z-range` mit 222 ms Abstand und `label` bei ignorierter Range bestätigen ihn.

`mixed` kommt ohne MP4-Vorlauf aus. Nach W-Manifest und anonymer B-Variante gehen beide W-Segmente anonym ab, die automatische Auflösung dazwischen mit Cookie. Schon die Basis sendet hier sowohl Segment als auch Auflösung angemeldet. Bei `range` sperrt die Basis vor dem HLS-Start, daher **INVALID** für diesen Folgeschritt. Der Kandidat macht ihn zusätzlich erreichbar. Bei regulärer Endung `.m3u8` in `suffix` fehlt der Worker-Abruf. Die frische reine W-Kontrolle `direct` spielt blau mit Sitzung.

**Ursache.** `src/170-player-laden.js:347` ruft nach den Metadaten automatisch `prefetchExt` auf. `src/180-player-bedienung.js:668–678` schließt Controller und Einmalbeleg aus, berücksichtigt aber weder die aktive HLS-Instanz noch die gesunkene Berechtigung. `src/070-extern-ytdlnis.js:90` nutzt für den Playlist-Ausschluss die URL-Schreibweise. `src/080-helper-app.js:580–606` fordert für `player-resolve` mit `anonymous: !ownSite(u)` erneut Sitzung an. Die Brücke erfüllt diesen Wunsch. Seine automatische Entstehung innerhalb der Öffnung verletzt R1.

**Abnahmekriterium.** Die Auflösung vorzugsweise bis zur ausdrücklichen App-Aktion aufschieben. Das kann den App-Start um einen Netzabruf verzögern. Bei Beibehaltung des Vorladens mindestens erkannte HLS-Quellen und jeden anonymen oder ungeklärten Zustand vor dem Auftrag ausschließen. Explizite H1-Wünsche unverändert erfüllen oder ablehnen. Für die Nachprüfung `range`, `label`, `mixed`, `suffix`, `direct`, echte App-Aktion und Schließen samt Worker-Verkehr beobachten. Gastwiedergabe muss funktionieren und ab der ersten anonymen Anfrage muss die Cookie-Zahl null bleiben.

## Was die Korrektur leistet

- [Unveränderte Prüfer](audit-h2c-hls-session-boundary/original.txt) bestätigen bei `segment` zweimal W mit Sitzung per XHR auf der Basis, zweimal ohne per Fetch im Kandidaten. `segment/master/variant` wechseln von 0/2, 2/2, 2/2 auf je 1/2. Für die letzten beiden weicht die Basistabelle im [Entwicklerbericht](H2C-R1-HLS-SESSION-BOUNDARY.md) ab. Nur „Sperre W vor Versand“ bleibt rot. Alle drei W-Ziele sind zulässige synthetische Medienziele ohne weitere Sperre. Anonyme Ankunft ist hier erlaubt. `fresh` ergibt beidseits 1/1, sechs angemeldete HLS-Abrufe und blaues Bild.
- Der HLS-Produktprüfer erreicht 26/26. Bei H-seg und H-key beginnt Kadri direkt mit dem B-Master. Die vorherige MP4-Adresse gehört dort zum Seitenaufbau. Den echten Wechsel belegt der historische Prüfer. AES-Schlüssel und verschlüsselte Segmente kommen anonym an. Unabhängig davon zeigen unterschiedliche Segmentnamen erst Hauptplayer, dann Vorschau und nach Menüwahl 144p einen weiteren Abruf der niedrigen Stufe. Auch separate Audiospur, fMP4-Initialisierung, Live-Aktualisierungen und 16 Teilsegmentabrufe bleiben anonym.
- H-mredir folgt innerhalb W angemeldet, H-mhop über B zurück zu W trägt genau beim ersten von zehn Abrufen ein Cookie. Bei offenem W-Manifest beginnen MP4-Probe und Controller schon vor dem Antwortversuch anonym. Nach CORS-Fehler oder endgültigem Fetch-Fehler bleibt der neue Versuch anonym, ebenso die Segmentwiederholung nach 503. Beim Schließen und Neuwählen im selben Dokument spielt die neue W-Quelle blau. Nach Freigabe der alten Antwort folgen weitere angemeldete Controllerbereiche und kein altes HLS. Die Zustellung an einen bereits abgebrochenen Fetch ist damit nicht bewiesen.
- **Funktionsverluste.** Angemeldete Segment- und Schlüsselweiterleitungen enden am 302, ohne Zielabruf oder Bild. Beim Schlüssel gab es neun Versuche am Ausgangspunkt. Die angemeldete Vorschau endet schon am umgeleiteten Manifest. Fremde CDN-Ziele und parallele Abrufe bei offener Entscheidung können eine Sitzung dauerhaft entfallen lassen. Die hls.js-Hilfsinstanz blieb im lokalen GC-Versuch nicht erhalten.
- **MP4.** `full` wechselt von Probe plus Controller (beide 200) auf eine Probe. Daraus folgt keine bestimmte gelesene Bytezahl. B1/G1 je Stand 9/9, maximale Sprungabweichung 0,033 s. G1 beidseits eine Probe und 45 Controlleranfragen, 29 825 432 Controllerbytes gelesen. Die gesendete Menge schwankt. P8/P9 und `repeat` bestätigen die Modustrennung. Die gezielten Rückbauten HB-M5, M6 und M7 werden für Vorschau, Cache und Umleitung jeweils erkannt.
- [Altprüfer](audit-h2c-hls-session-boundary/auth.txt) zeigen auf beiden Ständen dieselben **36 FAIL und 9 INVALID** nach Prüfnamen und Zählern. Fünf INVALID entfallen auf die H1-UI, davon drei ohne ausgelösten `player-resolve` und zwei ohne angemeldete Typprobe. Diese Fälle entlasten den neuen Befund nicht. Die ausgefallene Hook-Erwartung von `auth_type_probe` stammt aus einem künstlichen Quelltextmodell. „Nur Testbau“ ist unpräzise. Der reguläre Erweiterungsbau und der Erweiterungstestbau deaktivieren diese Brückenprobe. Das erklärt keine automatische Adressauflösung. Grenzen und ungültige Vorläufe stehen in der Reproduktion.
