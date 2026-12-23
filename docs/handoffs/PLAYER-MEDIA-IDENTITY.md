# Kadri · Medienidentität im Desktop-Chromium

Lokaler Kandidat für die unabhängige Nachprüfung durch Claude Opus. Keine Freigabe. Der Auditcommit dient ausschließlich als Referenz. Alle Nachweise stammen aus isolierten lokalen Versuchen mit synthetischen Medien. Android ist hier eine Testvorbereitung mit Touch-Emulation.

**Entwicklungsurteil** – Bereit für die gezielte Nachprüfung mit den unten genannten Funktionseinbußen und Lastabhängigkeiten. Der [letzte Stand pro Programm](player-media-identity/consolidated.tsv) hat 3.013 PASS, 0 FAIL, 0 INVALID und 0 ausgelassene Kontrollen in 50 Programmen. Das sind gemeldete Einzelurteile, keine Zahl unabhängiger Nutzerszenarien. Die 57 Versuche umfassen vier ursprünglich auffällige Programme. Die Prüfergebnisse sind nach Wiederholungen konsolidiert. Die unabhängigen historischen Fälle und die absichtlichen Mutationen sind separat ausgewiesen.

- **Laufzeit und Bedienung** – 15/15 Kontrollen. Die Wiederholung maß 63,20 s Fortschritt für WebM, 61,08 s für HLS und 61,79 s für MP4. Zweiteiliger Nachweis über steigende Medienzeit in etwa zweisekündigen Stichproben und wachsende dekodierte Bild- und Tonmengen. Das schließt sehr kurze Aussetzer zwischen den Stichproben nicht aus. Position 12/12, Android-Vorbereitung 28/28. Beim synthetischen Reel-Ende zeigte die Uhr 1:00 von 1:00 mit Wiederholung.
- **Kontrollierte Ausgabe** – Guard 41/41 einschließlich E12. E4b brach nach 9.109.504 serverseitig geschriebenen Bytes ohne Folgeabruf ab. E10 erreichte nach 2,01 s die Stelle 110,7 s. E11 beendete die angehaltene Verbindung nach 0,987 s. E2c bleibt eine Messung ohne Identitätsgarantie für inhaltsverschiedene gleich große Objekte ohne Validatoren. MP4-Helper 149/149 mit positiver Kontrolle der laufenden Übertragung, Direktdownload 87/87.
- **Schutz und Regression** – Unter anderem H1N-Oberfläche 31/31, Sitzungsketten 76/76 und HLS-Sitzungen 26/26, Datenschutz 8/8, App-Inhaltsprüfung 95/95, Abschlussverhalten 55/55, historische HTML-Prüfung 6/6 und Grenzen 25/25. Die [S4a-Matrix](player-media-identity/s4a.tsv) enthält alle 43 Szenarien mit 343 Urteilen plus drei Aufbauprüfungen. Alle bestanden.
- **Nachweisbindung** – Für jede der acht B1-Gruppen wurden die jeweils 1.399 Prüfeingaben gegen Git, die unabhängige Prüferdatei und die synthetischen Testmedien abgeglichen. Der Logexport prüfte alle Rohprotokollhashes. Bereinigte Daten liegen im Bericht und den Tabellen, lokale Rohprotokolle bleiben außerhalb von Git.

## Stand und Herkunft

| Schritt | Git-Objekt |
|---|---|
| Basis dev/player-download-android-readiness | `a2deb7155091fe179aba7930f87c520dafda443c` |
| Separater Audit | `a32a865789ad6ee558c912545a3b9db132274f4c` |
| Dokument, Lebensdauer, Ton und Reel-Anzeige | `ad08006b59d698e50d9bc9448d2a38deff9dab2c` |
| HLS-Bindung und Gültigkeit von Helper-Plänen | `5109bd990327179152e4934dcffbebee6a0e5b6d` |
| Fehlerantworten bei der App-Auflösung | `0ea5d5cffdf0c8992f84ad4f807e84f6320564ee` |
| Quellenwahl und zweiter Auswahlschritt | `ff99221cf9d8b658c6c458d0c11caa182fdf793d` |
| Bestehende Prüfer, Android-Seite | `805a80d2ed187844587d7fd5220157223ed7bdcf` |
| Letzter Produktcommit, Speichergrenzen und verspätete Ereignisse | `44c4b678dc457210245a4b272b9fa902dda67653` |
| Gemeinsamer Erstlauf, Bild-, Ton- und Langzeitprüfer | `10d900aa41260629175056a34dd1a6fd828a38cb` |
| Zusatzprüfer für die HLS-Übertragung, serielle Zeitmessung | `68bee404436221982bd3fdeb8c444ac520da815e` |
| H2-Prüfmedien und Gegenfall E12 | `b88cbcaaa78a568dc4e770a703a9ede72149171a` |
| Gemeinsame Erzeugung für pausierte Originale | `7a0cbd17d8899c9edcfd466c45281c8d4dfb60d1` |
| Messreihenfolge beim Fehler nach dem Start | `eeb670a4313ce7267b41aabedd0943e314fe1cc3` |
| Laufende Übertragung beim Browserneustart | `6ec88aeb9962663ccd7b266b603404b713925155` |
| E10/E11 mit eindeutiger Zuordnung des stockenden Abrufs | `3a310735bbe789259d17100a73c1731d9521b596` |

Der SHA-256 des entpackten Baus ist `5c1a1453144b158558a7837f8ba26d8fae9d457c44a0cf7e934a2d2e7e7a8d54`. Die [Wiederholungsanleitung](player-media-identity/LAUF.md) enthält die Befehle. Der [Dateinachweis](player-media-identity/bau.sha256) enthält alle Einzelhashes. Den abschließenden Dokumentationscommit liefert `git rev-parse fix/player-media-identity`.

## Entscheidungen und Grenzen

**K1 und F5.** Der bisherige Dokumentenschlüssel hing an Pfad und Query. Beim Wechsel verloren Controller und Downloadmenü ihren Kontext, der offene Player blieb sichtbar. Die Registry verwendet jetzt das wirkliche Dokument. Ein laufender Auftrag prüft zusätzlich Fenster, Eigentümerdokument, Element, Medienepoche, unverändertes src-Attribut, currentSrc und srcObject. Relative Attribute bleiben beim Adresswechsel stabil. Ausgelagerte Registry-Einträge bekommen eine neue Identität. Die DASH-Navigation behält ihren eigenen Schlüssel. Einträge des Seitenverlaufs werden beim Schließen nur dann zurückgenommen, wenn Kadri seinen eigenen Eintrag noch erkennt. Nach einem Seitenwechsel kann ein zusätzlicher Verlaufseintrag bleiben.

Quellenereignisse und pagehide schließen den Player. Eine auf die Öffnung begrenzte Prüfung alle 250 ms erkennt auch entfernte Elemente ohne Medienereignis. Die synchronen Auftragsprüfungen gelten bereits vorher. Beim Helper gelten die Prüfungen für Planung, Rückantwort und endgültige Auswahl. Der zweite Nutzertipp darf einen eigenen Menüvorgang beginnen, muss aber dieselbe Quelle und Revision treffen.

**K2, K3 und F2.** Gleiche Dauer, Nachbarschaft, Verzeichnis und Reihenfolge der Netzabrufe konnten B als Ersatz für A durchlassen. Bei einem HLS-Blob beobachtet der Chromium-Seitenadapter nun die konkrete hls.js-Instanz beim Anhängen und ein gepuffertes Hauptsegment. Die Erweiterung vergleicht Element, angehängte Blob-Adresse, beobachteten Einstieg, exakte Listenbeziehung einschließlich Query und Ressourceneintrag für das Segment. Eine Tonspur allein beweist keine Bildzuordnung. Widersprüchliche Einstiege am selben Blob sperren die Zuordnung. Ein erneut angehängter Player kann mit seiner bereits gelesenen Liste und neuem Segment wieder bestätigt werden. Qualitätswahl, Tonspuren und App-Ziel gehen vom selben Einstieg aus. Kadris eigene Listenabrufe liefern keine neue Seitenbindung.

Die Beobachtung braucht keine Vorabfrage. Sie kostet eine kleine, begrenzte Listenverwaltung (40 Listen, je 65.536 Zeichen für Kanten und höchstens 512 Einträge pro Menge). Verdrängte Listen, fehlendes Resource Timing, abgeschottete Playerbibliotheken oder eine zu frühe Auswahl können Spiegelung oder Ablehnung erfordern. Ein erneuter Tipp nach der Bestätigung kann helfen. Die Integration über die öffentlich erreichbare hls.js-Schnittstelle bleibt versionsabhängig.

Eine vom Browser ausgewählte erste Blob-Quelle mit expliziten weiteren source-Kindern am selben Video gilt als deklarierter Alternativsatz, solange kein direktes src, srcObject oder konkurrierender HLS-Befund vorliegt. Bloßes Vorladen genügt nicht. Seitendeklarationen und Seitensignale sind keine Echtheitsgarantie gegenüber einer absichtlich täuschenden Seite. Sie verleihen keine Berechtigung, Sitzung oder Nutzeraktivierung. Auch ein Server, der unter unveränderter URL andere Bytes liefert, ist durch diese Identität allein nicht erkennbar. Die separaten Site-Adapter bleiben außerhalb einer allgemeinen Echtheitszusage.

**F1 und F4.** Die eigene Stummschaltung wird vor dem Ausstieg aus einem ungültigen Kontext zurückgegeben. War das Original bereits stumm oder wurde die Stummschaltung zwischenzeitlich aufgehoben, bleibt die Entscheidung der Seite erhalten. Ein erneutes Setzen eines schon wahren muted-Werts erzeugt kein unterscheidbares Änderungsereignis. Für das Original gelten die bisherigen Start- und Seek-Sperren. Bei bestätigtem Stufenwechsel innerhalb einer HLS-Familie bleibt die Position erhalten. Eine neue Datei oder Signatur kann auch einen anderen Beitrag bezeichnen. Ohne belastbare Gleichheit schließt Kadri mit Hinweis und gibt den Ton zurück. Die Seite kann pausiert bleiben. Es gibt kein automatisches Übertragen der alten Position, keinen Neustart eines fremden Videos und keine Garantie für nahtlosen Austausch. Beim Erneuern einer MediaSource ist die Wiederöffnung nach erneuter Bindung belegt, keine unterbrechungsfreie Migration eines laufenden Controllers.

**F3.** Der Hintergrund beurteilt MIME-Typ und die bereits angeforderte Antwort bis 65.536 Bytes. JSON einschließlich +json, Markup, Leerraum vor Fragmenten sowie erkennbare Textfehler werden ausgesondert. BOMs für UTF-16 und binäre oder HLS-Anfänge unter unpassendem Texttyp sind berücksichtigt. Ein erkennbares `<!` reicht zur Ablehnung. Zwei Bytes wie `00 00` oder `#E` beweisen kein Medium. Unauffällige binäre Fehler oder kurze falsch als Video deklarierte Wörter können unentdeckt bleiben. Ein gültiger Listenanfang beweist keine spielbare Liste. Die zusätzliche Prüfung erzeugt keinen weiteren Abruf. Eine vorhandene Umleitung kann mehrere HTTP-Schritte pro ausdrücklicher Wahl erfordern.

## Bestehende Prüfer

- **MP4** beobachtet nichtleere Hinweise ab Öffnung auch in Unterfenstern und nach Neustarts. Gezählt werden Beobachtungen einschließlich möglicher Mehrfachmeldungen. Null Beobachtungen sind kein Erfolg. Die verzögerte Quelle wird wirklich geladen und nur der kontrollierte Abruf zurückgehalten. Die Prioritätsprobe verwendet binäre Testbytes, da ein Klartext-Erfolg wie „ok“ kein Medienbeleg ist.
- **Facebook** misst beim VP8-Fall ohne lesbaren Content-Range die Probe nur für A, Spiegelung und Zeitanzeige ohne spekulative Vorschau. Die Uhr des gespiegelten Live-MediaStream begann bei null. Für die Endanzeige liest Kadri nun die Dauer und Position des Originals, ohne zusätzliche Steuerrechte zu erhalten. Die alte Enderwartung bleibt. Keine Aussage über die reale Webseite.
- **H1N U1/U3** fordern jeweils genau eine anonyme Seitenprobe (Range 0–4095, 302), keine Anmeldedaten und null Ersatz- oder Zielproben. Die alte Erwartung verlangte einen entfallenen angemeldeten Versuch. **Privacy P4** misst die begründete Ablehnung, beobachtete Hinweise, Diagnose, Speicher und Abwesenheit des Menüs. Ein aktives Menü ist bei sofortiger Ablehnung nicht messbar. P4C kontrolliert es separat mit CORS.
- **H2** behält die Sitzungsketten einschließlich anonymer Absenkung und Folgeprotokoll bei. Die früheren Testseiten verbanden ein unabhängiges Blob-Video allein über vorausgehende Netzaktivität mit den Kandidaten. Jetzt deklarieren sie die Alternativen am Element. Das testet die Ketten unter der neuen Eingangsvoraussetzung. Der Gegenfall ohne solche Bindung muss spiegeln und darf kein App-Ziel anbieten. Zusätzlich läuft ein echter hls.js-Seitenplayer mit zwei gleich langen Filmen.
- **Android und Position** schalten beim Beitragswechsel nicht selbst laut. Auf der Testseite A starten, „Nur Adresse in 8 s“ wählen, Kadri öffnen und nach dem Wechsel spulen, schließen, Ton prüfen und wieder öffnen. Separat „B in 8 s“ auslösen. Vor erneuter Bedienung den Ton und die Stelle prüfen. Desktop- und Touch-Vorlauf ersetzen keine physische Abnahme.

## Basis und Gegenproben

Die [unabhängigen Einzelurteile](player-media-identity/audit.tsv) enthalten die ursprünglichen Sollwerte. Ein rotes Urteil bei einer bewusst geänderten Produkterwartung ist hier ausdrücklich sichtbar.

| Befund | Basis a2deb715 | Kandidat |
|---|---|---|
| K1 | Nach dem Sprung MP4 bei 0, HLS bei 84,2 s ohne Bildfortschritt | Beide spielten im unabhängigen Versuch ab 84,2 s weiter. Erstes Bild des ergänzenden Sprungs auf 122,233 s bei 122,24 s (WebM) bzw. 122,344 s (MP4 und HLS). |
| K2, K3 | Beide Male blau und App-Ziel B | Rot und Ziel A ohne neuen Seitenabruf der Hauptliste A. Auch nach Vorladen von B mit Bild- und Tonliste ausschließlich Segmente von A beim Helper. Echter Wechsel zu B ergibt blau und Ziel B. |
| F1 | Folgebeitrag lief stumm | Ton im automatischen Wechsel wieder an. Getrennte Nachweise für manuelles Schließen, vorher stumm und Nutzeränderung. |
| F2 | Rotes Spiegelbild, App-Eintrag fehlte und damit ein INVALID | Eigene Wiedergabe und richtiges App-Ziel nach recoverMediaError. |
| F3 | Alle vier Fehlerantworten an die App durchgelassen | [Alle vier](player-media-identity/app.tsv) ohne Intent, bedienbarer Player. Acht historische FAIL für Ziel und Player sind genau die Umkehr der alten Charakterisierung. |
| F4 | Player zu, Original stumm, kein Hinweis | Kontrolliertes Schließen mit Tonrückgabe und sichtbarem Hinweis. Der alte Fall datei-tausch bleibt FAIL, da er automatisches Weiterspielen an der Kadri-Stelle verlangt. Bewusste Einschränkung. |
| F5 | Kein Angebot bei endungsloser MP4 | Vor Wahl kein Auftrag, anschließend genau eine bytegleiche Datei. Alle 39 Kombinationskontrollen bestanden, darunter späte Antworten in beiden Richtungen, alter Menüeintrag, Blob und Speicher. |

Die 48 Kontrollen zur Medienidentität umfassen das wirklich dargestellte Bild, 180p-Auswahl, separat geladene Tonspur, Frequenz am dekodierten Wiedergabeelement und das per CDP beobachtete Intent-Ziel. Gemessen wurden 441,43 Hz bei Rückkehr zu A, Vorladen und Erneuerung sowie 882,86 Hz bei B. Das beweist keine physische Lautsprecherausgabe und keine Installation einer externen App. Der zusätzliche HLS-Helper-Versuch maß drei Listen vor der Stufenwahl, danach alle 25 erwarteten Segmente der 180p-Stufe und der Tonspur von A, eine fertige Datei, keine Cookies oder Authorization. Bei allen 31 Anfragen beschränkte sich der Referer auf die Herkunft.

**Wirksamkeit.** In Wegwerfkopien löste die Rückkehr zur zuletzt gesehenen Hauptliste vier Fehler aus (zweimal blau und zweimal B als App-Ziel). Entfernen der Tonrückgabe ließ den Folgebeitrag stumm weiterlaufen. Die Wiederherstellung der URL als Dokumentkennung schloss den Player sofort. Der erste Sprungversuch war dadurch INVALID, weil die Leiste fehlte. Die unveränderte Warteprobe belegte anschließend den fehlenden Player nach 45 Sekunden ausdrücklich als FAIL. Die künstliche Adresse im Hinweis wurde im Pilotversuch 102 von 102 Mal entdeckt. Die abschließende Mutation notice-final ergab 104 Treffer bei 104 Beobachtungen. Die unveränderte Kontrolle ergab null Treffer bei 104 Beobachtungen. Bei der abschließenden Mutation fehlte zusätzlich das Vorschaubild wie im Erstlauf. Die Vorschau bleibt damit ein sporadischer Funktionsbefund, dessen Ursache nicht abschließend geklärt ist.

## Messabweichungen und Einordnung

Die [Erstläufe](player-media-identity/first.tsv) umfassen 49 Programme des gemeinsamen Laufs und einen ergänzenden Helper-Prüfer. Zusammen ergaben sie 2.994 PASS, acht FAIL und sieben INVALID. Die [Versuche](player-media-identity/attempts.tsv) bleiben einschließlich des Prozessabbruchs erhalten. Produktdateien und Bauhash sind in allen Versuchen identisch. [Vorversuche](player-media-identity/vorversuche.tsv) und die unabhängigen Auditfälle werden separat bewertet.

| Messung | Befund und Behandlung |
|---|---|
| Adresswechsel | WebM erreichte unter hoher Parallellast nur 57,78 s in der Messfrist. Das ist ein verfehltes Laufzeitziel. Der unveränderte Prüfer wurde mit weniger konkurrierenden Browsern wiederholt. Der erste unabhängige Fall zu-url blieb nach dem Schließversuch offen. Die Klickzustellung ist dort nicht belegt. Bei der Einzelwiederholung war Kadri geschlossen, das Original lief hörbar bei 63,3 s. Die Ursache des ersten Fehlschlags bleibt offen. |
| H2-Guard | Der Testserver spielte zunächst fremdes 60-s-HLS und wechselte für den Controller auf 40 oder 120 s. Kadri spiegelte nach dem Längenwiderspruch. E2, E2b, E5, E7 und L2 scheiterten. E2, E2b, E3, E5, E9, E10 und E11 waren zusätzlich oder ausschließlich INVALID, da Start, Sprung oder Störung fehlten. Jetzt entsteht das native HLS aus derselben MP4 ohne Neukodierung. E12 behält die widersprüchliche Dauer als negative Kontrolle. |
| Wiederholungen des Guards | Bei der ersten Wiederholung entfernte die Fehlerantwort die Leiste zwischen DOM-Abfrage und Koordinatenmessung. Exit 1 ohne Urteile zählt als Abbruch. Die Messung erfolgt jetzt vor dem Aktivieren des Fehlers. Im nächsten Lauf überschritt E4b mit 17.498.112 gesendeten Bytes das 16-MiB-Ziel, obwohl der Abruf abgebrochen wurde und kein Controllerabruf folgte. Der Erstlauf hatte 8.388.608 Bytes gemessen. E11 ordnete über ein 50-ms-Fenster den vorherigen Abruf zu und meldete −1,11 s. E10/E11 beobachten jetzt das konkrete angehaltene Anfrageobjekt ab dem Senden der ersten 64 KiB und verwerfen negative Abbruchzeiten. Die bestehenden Zeit- und Mengengrenzen gelten weiter. |
| Pausiertes Original P | Die Seite blieb sicher pausiert ohne nativen Folgeabruf. Dem Prüfer fehlte die geforderte eigene Wiedergabe, da 60 s gegen 12 s standen. Mit identischem Clip in HLS und MP4 bestand der vollständige Prüfer. |
| MP4 | Die Vorschau war beim ersten Ablesen ausgeblendet. Die ursprüngliche Prüfung bestand bei der Wiederholung. Dabei fehlten nach Browserneustart die Anzeige „Lädt“ und die Fertigmeldung. Ein zweiter Start fand nicht statt. Der Server konnte den Clip schon nach rund 14 s fertig gesendet haben. Der genaue Zeitpunkt war nicht belegt. Der angepasste Prüfer drosselt nur diesen Testtransfer und verlangt zwei zusätzliche Nachweise für die noch laufende Verbindung vor dem Schließen und beim Ablesen. |

## Empfohlene unabhängige Nachprüfung

1. K2 und K3 mit einem nicht globalen Seitenplayer sowie mit später eintreffenden Ereignissen der abgelösten Instanz prüfen. Ohne zuordenbare Hauptliste darf kein fremdes App-Ziel erscheinen. Für weitere Playerbibliotheken künftig gezielte Adapter nur bei nachweisbarer Zuordnung ergänzen.
2. Dieselbe Datei unter neuer Signatur und einen tatsächlich anderen Film mit identischem Pfad gegeneinander prüfen. Für nahtlose Dateimigration wäre ein belastbarer gemeinsamer Medienbeleg nötig. Ein allgemeines Entfernen von Query-Parametern wäre hier riskant.
3. Auf knappen CPU-Budgets parallel und isoliert messen. Besonders relevant bleiben die Schließgeste, Vorschau, Medienzeit und die bis zum Abbruch serverseitig geschriebenen Bytes. Ein Serverzähler ist kein Maß der von Kadri konsumierten Daten.

H1-Sitzungsgrenzen, Mandantentrennung, H2-Kontinuität und die bisherigen H3- und A1-Sperren bleiben bestehen. Kein Eingriff in Berechtigungen, Signierung, Helper oder Wire-Protokoll. Keine Neubewertung unveränderter Freigabesperren. P0-C, P1, produktive DASH-Zulassung, Gates 2–4 sowie sämtliche Plattform- und Release-Sperren bleiben geschlossen. Keine produktive APK und kein physischer Gerätetest.
