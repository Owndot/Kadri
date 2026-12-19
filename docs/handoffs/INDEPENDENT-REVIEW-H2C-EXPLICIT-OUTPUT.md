# Unabhängige Abnahme H2-C – ausdrückliche App-Übergabe (Desktop-Chromium)

## Urteil

| Bereich | Urteil |
|---|---|
| R1 (keine automatische Auflösung nach anonymem Beginn) | **PASS** |
| App-Funktion (am beobachtbaren Übergabepunkt `intent://`, keine externe App installiert) | **PASS** |
| Datenschutz der Medienfolge | **PASS** |
| H2 gesamt, interne Desktop-Chromium-Abnahme | **PASS** |

Es gibt keine verbotene Sendung und keine unerwünschte App-Übergabe. H3 und alle Produkt-, Plattform- und Release-Sperren einschließlich der Gates 2–4 bleiben unverändert.

## Identität

- Der Kandidat d84cc60 hat den Elter 0d24059, dieser den Elter 5b15ea6.
- Der Voraudit 7f81ce4 hat ebenfalls den Elter 5b15ea6 und liegt nicht in der Kandidatenhistorie.
- d84cc60 gegenüber 0d24059 ändert nur Dokumente. Der Bau ist identisch: `content.js` 0cda3b06f371e59f… (Produkt) und 85815643d3886aec… (Test), `background.js` unverändert 51ab11ff….
- 0d24059 gegenüber der Basis ändert 16 Dateien:
  - Quellen: src/040, 060, 080, 090, 110, 130, 170, 180, 190, 260 und 270;
  - Tests: zwei neue Prüfer und drei angepasste.
- Unverändert sind Hintergrund, Manifest, vendor, `tests/common.py`, `h2c_ui.py` und `test_h2c_hls_session_ext.py`.

## Entscheidende Messungen

Messbedingungen: Produktbau, Chrome for Testing 158, frische Profile, nur Loopback, synthetische Daten. Server, Hintergrund und `intent://`-Navigationen werden getrennt beobachtet. Alle Zahlen stehen in [messwerte.txt](audit-h2c-explicit-output/messwerte.txt).

**1. Originalfehler.** Der Ablauf umfasst Start, Wiedergabe, Vorschau, 12 s Leerlauf, Menü ohne Aktion, Schließen und weitere 4 s.

| Stand | Ergebnis |
|---|---|
| Basis | **rot.** 79 ms nach dem ersten anonymen Segment kommt eine Auflösung `W/list.mp4` (Range 0-1) **mit Cookie** über den Hintergrund. Das ist 1 Auftrag, 1 Einzelanfrage, 0 Weiterleitungen. Der unveränderte `folge.py` des Voraudits gibt range/label/mixed je 2/3, FAIL „keine neue Sitzung“ (dort 172 ms). |
| Kandidat | **grün.** 0 Auflösungen, 0 Hintergrundabrufe, 0 Übergaben. Vorschau und Wiedergabe bleiben nach dem anonymen Beginn anonym. `folge.py` range (2×), label, mixed, suffix, direct, quality und close sind alle grün. |

Herkunft der Kandidatenzahlen:
- **2/5 → 5/5:** `test_h2c_app_output_ext.py`. Auf der Basis scheitern die drei Prüfungen vor der Aktion.
- **20/20:** `folge.py` 3+3+3+3+2+3+3. Im eigenen Lauf ergaben range (2×), label, mixed, suffix und direct 17/17, quality und close 6/6.

**2. Positivkontrolle**, ausgelöst mit einem echten Mausklick auf „In App öffnen“:

| Fall | Ergebnis |
|---|---|
| Auflösung nötig, Weiterleitung innerhalb W | Genau 1 logischer Auftrag, 23–27 ms nach dem Klick, mit Sitzung an W (eigene Site). Das sind 2 Einzelanfragen und 1 Weiterleitung (302 → `W/end.mp4`). Übergeben wird genau `W/end.mp4`, danach ist der Player geschlossen. Es gibt eine logische Übergabe: Weg 1 nach 20 ms und, weil keine App reagiert, Weg 2 nach 900 ms mit demselben Ziel. |
| Ohne Weiterleitung | 1 Auftrag, Übergabe `W/list.mp4`. |
| Direkte Playlist (`master.m3u8`) | 0 Aufträge, direkte Übergabe. |
| Synthetischer Klick (`isTrusted` false) | 0 Aufträge, 0 Übergaben, Player bleibt offen. Ein anschließender echter Klick im selben Player gibt 1 Auftrag. **Auf der Basis** löste der synthetische Klick eine Übergabe aus. Das ist am Kandidaten behoben. |
| Von H1 abgelehnt (W → 302 → B) | B erreicht den Server nie (0 Abrufe, 0 Cookies). Es gibt keinen Seitenabruf und keine anonyme Wiederholung. Siehe offenen Punkt 1. |
| Antwort bleibt aus | Nach der 4-s-Frist folgt eine Übergabe. Die späte Antwort nach 6 s bewirkt nichts mehr. |

**3. Sofortiges Wiederöffnen und Mehrfachbedienung.** Die Auflösung wird am Server zurückgehalten.

| Fall | Ergebnis |
|---|---|
| Gleiche Quelle | Klick, nach 0,4 s Schließen, 58 ms später echter Tipp zum Wiederöffnen, danach Freigabe der alten Antwort. 0 Übergaben, der neue Player bleibt offen, kein weiterer Auftrag. Eine neue bewusste Aktion übergibt genau die neue Auswahl. |
| Andere Quelle | Wie gleiche Quelle, die Seite wechselt vor dem Wiederöffnen ihr Video. |
| Doppelklick während des Auftrags | 1 Auftrag, 1 Übergabe. |
| Quellwechsel der Seite während des Auftrags | Der Auftrag verfällt ohne Ausgabe, der Player bleibt offen. Das ist nur eine Oberflächenwirkung. |

Der Sonderfall „Schließen und Öffnen im selben JS-Aufruf“ ist vorbestehend (src/250 und der Schließpfad unverändert). Mit echter Eingabe ist er nicht erreichbar: Schließen und sofortiges Wiederöffnen per Tipp lässt den neuen Player auf **beiden** Ständen offen. Er hätte keine Außenwirkung, weil der Auftrag an `playerGeneration` gebunden ist. Ein Auftrag der Basis kann wegen der 4-s-Frist der Vorab-Auflösung nicht über den Klick hinaus gehalten werden. Die Basisfälle zum Wiederöffnen sind deshalb nur informativ (INVALID beziehungsweise sofortige Übergabe).

**4. Nebenwege und Testqualität.**

Nebenwege:
- Entfernt wurden `prefetchExt`, die IG/TT-Vorabsuche beim Öffnen und `shareLink`. Die IG/TT-Suche läuft nur noch auf Aktion, mit same-origin und `redirect: 'error'`.
- `hdlProbe`/`find` lesen nur den lokalen Helferstand (Digest plus gespeicherte Aufträge, kein Medienabruf).
- Untertitel, Diagnose und Download laufen nur über Menüaktionen.
- `phMp4`/`fetchHD` laufen nie bei offenem Player (`tick` endet bei `vp`). `fetchHD` bricht ab einem Playerstart ab.

Regression und Belege:
- HLS-Sitzungsgrenze 26/26.
- H1-Oberfläche 27/27 + 2 INVALID, App-Ausgabe 5/5, Herkunft 29/29.
- Node-Modelle 46/46.

Die zwei INVALID betreffen die Vorbedingung „angemeldete Typprobe nicht ausgelöst“ (U1, U3). Sie treten auf der Basis identisch auf und folgen aus der in H2-C entfernten angemeldeten Typprobe (H2C-CONTROLLED-MP4 §1.5). Sie berühren das Urteil nicht. Die drei player-resolve-INVALID der Basis sind am Kandidaten echte, grüne Prüfungen der ausdrücklichen Aktion: gesperrtes Ziel 0 Anfragen, gleiche Site mit Sitzung.

Rückbauten in isolierten Kopien, beide erkannt:

| Rückbau | Erkannt durch |
|---|---|
| M1: automatische Vorab-Auflösung wieder aktiv | observe 3/6, Cookie-Abruf nach anonymem Beginn |
| M2: App-Eintrag ohne Wirkung | 0 Aufträge, 0 Übergaben, 3/11 |

## Offene Punkte (nicht blockierend)

1. **Unaufgelöste Übergabe nach Ablehnung oder Frist (vorbestehend, Basis gleich).** `finalUrlGM` liefert dann die Ausgangsadresse. Die App erhält die aktuelle Auswahl `W/list.mp4`. Kadri sendet dabei nichts. Das ist dieselbe Ausgabe wie bei einem direkt verwendbaren Ziel. Ob eine Ablehnung stattdessen ohne Übergabe enden soll, ist eine spätere Produktentscheidung.
2. **Wiederöffnen wählt Kadris eigene frühere Variantenliste `B/level.m3u8` als Quelle (vorbestehend, Basis gleich).** Die Wiedergabe ist anonym, und die Übergabe trifft genau diese Auswahl. Das ist eine Frage der Quellenerkennung, kein Sicherheitsrisiko.
3. **Seitenspezifische Vorab-Erkennung vor dem Öffnen bleibt automatisch.** `phMp4` nutzt `credentials: 'include'`, `fetchHD` nutzt same-origin. Sie laufen außerhalb einer Medienfolge und sind keine App-Adressauflösung. Unverändert außer der Verschärfung von `fetchHD`.

## Prüfumfang

- Wiederholt: R1, App, HLS, H1-Oberfläche und Node-Modelle.
- Übernommen ohne Wiederholung, weil Hintergrund und MP4-Pfad unverändert sind: K1/K7/N6/N7, MP4-Datenschutz und Speicher-Lebensdauer.
- Wiederholung und eingesetzte Werkzeuge stehen in [README](audit-h2c-explicit-output/README.md).
