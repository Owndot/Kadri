# Unabhängige R1-Nachabnahme · Desktop-Chromium

**H2 bleibt NO-GO.** Die ursprüngliche Rückleitung spielt jetzt korrekt die Gastfassung. Vier Gegenproben belegen jedoch, dass Kadri nach einer anonymen Anfrage ohne erneute Auswahl wieder ein Cookie an die Seiten-Origin W sendet. Maßgeblich ist der Versand. Keine der Messungen zeigt eine Cookie-Übermittlung an die fremde Site B.

| Gegenstand | Urteil | Entscheidungsgrund |
|---|---|---|
| R1 | **NO-GO** | Die Bindung greift zu spät bei Typprobe, fehlenden oder späten Antwortdaten und erstem 503. |
| Sprungtest | **PASS** | Zwei unabhängige Bildmessungen treffen in beiden Richtungen. S-M1 fällt zweimal namentlich durch. |
| H2-Hauptplayer | **NO-GO** | Der automatische Quellenwechsel zeigt in drei Fällen die angemeldete blaue Fassung. |
| Datenschutz/H1 | **NO-GO** | Sitzungswechsel im direkten Medienpfad. Geprüfte Brücken, Speicherung und anonyme Diagnose bestanden separat. |
| H2 insgesamt | **NO-GO** | Ein durchgängiger Sitzungsvertrag ist Voraussetzung für die interne Übernahme. |

H3 bleibt PASS. Produkt- und Plattformfreigaben, Gates 2–4 und Release bleiben gesperrt. Nur lokale Auditdateien.

## Prüfstand und Vergleich

`fix/h2c-session-continuity` bei `3cbfe6e9edfc8f2ca708893d8b54fe7fdfcd3aba`. Die fünf direkten Nachfolger von `06e486f` sind 2573087 (Controller und Diagnose), 6db17c9 (Wiederverwendung), e364c86 (Sprünge), fce7867 (Sitzungsprüfer) und 3cbfe6e (Übergabe). Seit `fce7867c22e8e19cdcc974bd3cf25a3d9883a8f0` nur Änderungen unter docs/handoffs. Gegenüber der Basis ändern sich drei Produktdateien und fünf reguläre Prüfdateien. [Entwicklerbericht einschließlich §9](H2C-R1-SESSION-CONTINUITY.md) gegen Diff und reguläre, getrennt gebaute Erweiterungen geprüft.

- Unveränderter Vor-Audit 772cdce in eigenem Arbeitsbaum. Die Basis erreicht 19/23. Bei `identity` kommt nach einem anonymen Teilabruf 14-mal das Cookie bei W an, Bild blau. Beim Kandidaten bleiben alle 15 anonym, Bild rot wie bei `guest`. Auch `cross` und `return` bestehen. Zusammen mit `fast` 36/36.
- Neuer Sitzungsprüfer 33/54 → 54/54. Gleiches Verhalten mit und ohne starken ETag, andere Subdomain und anderer Port bleiben anonym. Bei W → B → W sind die anfängliche Probe und der erste Controllerabruf bei W berechtigt. Nach erfolgreichem 206 bleibt der weitere Pfad auch beim Spulen anonym. Direkte W-Auswahl spielt blau. Modelle 96/96.
- `R-fallback` erreicht zweimal anonym W/end mit 401. Ohne zweiten Kandidaten zählt die unabhängige Kontrolle `single` genau einen Abruf, mit zweitem Kandidaten `plain` zwei. Beide ohne neue Probe an W. Der zweite Abruf gehört zur zweiten Quelle. Die Bedingung „mindestens zwei“ im regulären Prüfer allein trennt das nicht von einem unerwünschten Wiederholungsversuch.

## Blockierende Abweichungen

Alle vier Fälle waren im gemeinsamen Lauf und einzeln in neuen Profilen reproduzierbar. Die Serverdaten trennen markierten Seitenverkehr vor dem Tipp, native Medien, Probe (0–4095) und Controller (erster Bereich 0–65535). Das Browserprotokoll ergänzt die Servermessung. Ein Klick genügt jeweils.

**R1a · Automatischer Wechsel ohne wirksame Bindung.** Wie bei `R-fallback` spielt die Seite ein lokales Blob-Video und hat W/end und danach B/film als Quellen angemeldet. Kadri probiert zuerst B. W/end liefert anonym 401 und mit Cookie eine blaue MP4. Jeweils nur eine Bedingung verändern.

| Variante | Kleinste Änderung | Versand nach der ersten anonymen Ankunft an W/end |
|---|---|---|
| `probe` | Bereits Bs Typprobe leitet auf W/end um. Die 401 ist lesbar. | Nach 6 ms dieselbe Probe mit Cookie, dann 17 angemeldete Controllerabrufe. |
| `cors` | Nur der anonymen 401 nach dem Controller-Redirect fehlt Access-Control-Allow-Origin. | CDP meldet MissingAllowOriginHeader. Nach 8 ms Probe mit Cookie, dann 17 angemeldete Controllerabrufe. |
| `late` | Antwortheader der anonymen 401 um 10,7 s verzögern. | Nach 8,991 s Probe mit Cookie, dann 16 angemeldete Controllerabrufe. Der Server versuchte die 401 erst 1,709 s nach der Probe zu senden. |

Alle drei Einzelläufe zeigen Blau. Fehlt lediglich die Freigabe von Content-Range bei einer lesbaren 206, bleibt die Adresse bekannt und `hidden` spielt über die zweite Quelle anonym Rot.

**Ursache und Wiederabnahme.** `src/040-quellen-netzwerk.js:489–505` kehrt bei einer erfolglosen Probe vor der Übernahme der Endadresse zurück. Die Bindung in `src/170-player-laden.js:148–156,199` entsteht erst über den Controller. Bei CORS-Fehler erreicht Fetch dessen `onMode` in `src/127-player-mp4.js:699–709` nicht. Bei später Antwort wechselt der 9-s-Ladetimer in 170:189 schon vorher die Quelle. Die alte Anfrage abzubrechen beseitigt den bereits erfolgten Versand nicht.

Eine anonyme Auswahl muss auch für Probe und Folgekandidaten gelten. Wenn das Endziel unbekannt bleibt, den automatischen Wechsel nur anonym fortsetzen oder vor Versand stoppen. Die drei Fälle müssen ab anonymer Ankunft null Sitzungsabrufe und keine blaue Wiedergabe zeigen. `single`, `plain` und die direkte neue Auswahl als Kontrollen beibehalten.

**R1b · Erster Teilabruf mit 503.** Nur eine Quelle W/start. Die Probe ist erfolgreich. Der Controller folgt W/start → B/film → W/end. Beim ersten anonymen W/end einmalig 503 liefern. Nach 403 ms sendet Kadri den identischen Bereich erneut an W/start mit Cookie. Die erste W-Anfrage war zulässig. Die Wiederholung nach dem anonymen Schritt verletzt den Vertrag trotz rotem Endbild. Ein 503 erst beim vierten Abruf an W/end bleibt für denselben Bereich anonym (`retryLater`).

In 127:709 wird der abgesenkte Modus gemeldet, aber erst hinter der Statusprüfung in 127:719–720 gespeichert. Vorher verwendet die Wiederholung wieder die ursprüngliche Adresse und den alten Modus. Den Modus vor jeder Wiederholungsentscheidung dauerhaft absenken oder abbrechen. Wiederabnahme nur bei null Cookies nach dem Übergang zu B, einschließlich eines erneuten Starts der Kette. Positive Direktwahl und spätere anonyme Wiederholung müssen erhalten bleiben.

## Sprünge und Mutationen

Soll vor dem Klick aus ffprobe-Dauer, gerundeter Klickposition und nutzbarer Breite. Beide Ziele lagen vor der Aktion außerhalb des Puffers. Der unveränderte Prüfer liest die Präsentationszeit des gezeigten Bildes. G1 liest zusätzlich die in das Bild codierte Bildnummer nach dem Sprung.

| Lauf | Vorwärts Soll → Bild (s) | Rückwärts Soll → Bild (s) |
|---|---|---|
| `fast` | 93,488 → 93,640 | 15,814 → 15,880 |
| G1 | 107,907 → 107,920 | 6,047 → 6,080 |
| S-M1 | 107,907 → 101,920 · FAIL | 6,047 → 0,080 · FAIL |

G1 5/5, S-M1 1/5 mit getrennten Fehlern „Sprung vor“ und „Sprung zurück“. `seek_check` addiert für positive Abweichungen die gemessene Callback-Verzögerung zu 0,5 s. Die Dokumentation nennt pauschal ein Bild. Große Verzögerungen künftig als INVALID begrenzen. Die gemessenen Treffer liegen auch innerhalb von 0,5 s. G1 deckte in diesem Lauf 20 923 023 von 45 552 768 Bytes als Vereinigung angeforderter Bereiche ab. Serverseitig wurden insgesamt 30 750 249 Bytes geschrieben. Die rund 46 % sind keine allgemeine Transfergarantie.

R-M1 fällt im Browser und Modell durch. R-M7 sendet nach anonymer 401 mit dem zweiten Controller Cookies und zeigt Blau. **R-M6 ist im aktuellen Zustandsraum redundant.** Vor der ersten akzeptierten Antwort ist das Ziel die Startadresse, für die der Konstruktor den Modus begrenzt. Danach setzt dieselbe synchrone Verzweigung Endadresse und dazu passenden Modus. Die zusätzliche Zielprüfung ändert daher auch bei R1b nichts, denn dort ist das Ziel wieder W/start. Das Modell bestätigt 108 Kombinationen. Ein absichtlich inkonsistenter Zustand wäre unterscheidbar. Es folgt keine allgemeine Äquivalenz für spätere Umbauten.

## Restumfang

- Die Qualitätswahl im selben Vorgang behält bei bekannter anonymer Endadresse `omit`. Geprüft mit den Menü- und Ladefunktionen im Modell, ohne echte plattformspezifische Menübedienung. Nach Schließen und neuem Tipp zeigt der Produktfall C-switch Rot → Blau → Rot. Die strengere Bindung im Vorgang kann eine angemeldete Qualität ausschließen.
- K1/K7 und N6/N7 4/4. Der unveränderte Produktprüfer für App-Auflösung, Speichern, Bedienung und Datenschutz erreicht 57/57. Kein fremder Zielabruf beim gesperrten App-Redirect, Download bytegleich, keine Marker in den geprüften Speichern, Hinweisen, verfügbaren Menüs oder anonymen Diagnosen. Die Vollfassung schlägt als Positivkontrolle an. Kein neuer Befund im H1-Hintergrund. Das gemeinsame NO-GO folgt aus dem direkten MP4-Pfad.
- Unveränderte Drossel-, Parser- und A/V-Nachweise aus 772cdce übernommen. `mix` ohne starke Versionsbindung bleibt eine eigene Produktfrage. Keine Vollregression oder erneute H3-Abnahme.

[Messwerte](audit-h2c-r1/messwerte.txt) · [Reproduktion und Leseschlüssel](audit-h2c-r1/README.md)
