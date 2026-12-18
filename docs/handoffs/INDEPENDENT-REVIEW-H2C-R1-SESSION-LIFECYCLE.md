# H2-C · Unabhängige Nachabnahme der Sitzung je Öffnung

**H2 intern NO-GO für Desktop-Chromium.** Nach einer anonymen MP4-Auswahl sendet hls.js beim automatischen Wechsel zweimal die Sitzung an die Seiten-Origin W. Schon der erste Segmentabruf verletzt die Vorgabe.

| Teil | Urteil | Maßstab |
|---|---|---|
| R1 je Öffnung | **NO-GO** | Vier frühere Fehler geschlossen, HLS-Folge offen |
| Kontrollierte MP4-Wiedergabe | **PASS im Prüfumfang** | Sitzungsbindung, Bild, Wechsel, Retry, Sprünge und Neuwahl. Separater Mehraufwand bei ignorierter Range |
| Datenschutz/H1 | **NO-GO für die Medienfolge** | Sitzungsversand an W. Die gezielt geprüften expliziten H1-Aufträge bestehen separat |
| H3 | **PASS übernommen** | Keine Änderung des geprüften Helper-Pfads |

Alle Produkt-, Plattform- und Release-Sperren einschließlich Gates 2–4 bleiben bestehen.

## Blocker · HLS-Segment nach anonymem MP4-Start

Produktbau 4a75f97, Fall `segment`, ein echter Tipp, kein Schließen. Die Seite spielt ein lokales Blob-Video. Ihr markierter Manifestabruf und die Adapterabfrage sind vor dem Tipp beendet. Ab dem ersten Kadri-Versand ergibt sich folgende Kette.

| ms ab erster Probe | Rolle | Ziel | Status | Sitzung |
|---:|---|---|---:|---|
| 0 | MP4-Probe | B | 206 | nein |
| 14 | erster Controllerbereich | B | 401 | nein |
| 86 / 1643 | Master | B | 200 | nein |
| 97 / 1649 | Variante | B | 200 | nein |
| **110 / 1654** | **Segment** | **W** | **200** | **ja** |

Server und CDP stimmen überein. Zwei Fetch-Aufrufe, dann zweimal drei XHR. Die zweite Kette passt zum Vorwärmen der Vorschau nach 1,5 s. Die erste genügt für das Urteil. Wiederholt mit frischen Profilen. Keine Weitergabe eines W-Cookies an B beobachtet.

**Grenze der Sperre.** Liegt schon der Master auf W, sendet Kadri dort nichts. Bei Master B und Variante W endet die Folge nach dem Master. Beide Gegenstücke laden auf der Basis bis zum Segment. Eine frische erlaubte W-Auswahl lädt alle drei Stufen mit Sitzung und zeigt Blau. Der Funktionsverlust der beiden gesperrten Wege ist zulässig.

**Ursache und nächste Abnahme.** `src/170-player-laden.js` prüft in `allowed` die Origin, bindet aber nur den Playlist-Loader `pLoader` und die Levelauswahl. Der Segmentloader durchläuft diese Prüfung nicht. Auch die Vorschau in `src/230-player-vorschau.js` verwendet eine eigene Freigabe ohne Sitzungszustand. Kurzfristig HLS nach anonymem oder noch ungeklärtem MP4-Verlauf vollständig vor dem Start sperren, einschließlich Vorschau. Für die selektive Freigabe alle HLS-Ladewege einschließlich Schlüssel, Initialisierung, Nebenmedien und Redirects vor Versand absichern. Die vier HLS-Fälle aus der Reproduktionsanleitung als Abnahmekriterien behalten.

## MP4 und Bedienung

- `wechsel.py` unverändert aus b43d2c2. Auf 3cbfe6e zeigen `probe`, `cors` und `late` Blau mit je 18 Sitzungsabrufen nach anonymem Start. `retry` zeigt Rot, sendet aber 405 ms nach der ersten 503 am Neustart W/start wieder mit Sitzung. Auf 4a75f97 jeweils null unzulässige Sendungen, 9/9 Einzelprüfungen. Beim vierten Bereich wiederholen beide Stände direkt an W/end anonym. Fünf Kontrollen je 14/14.
- Die Zwischenangabe „nur Retry“ widerspricht den vier archivierten Basisprotokollen und der unabhängigen Wiederholung. Eine Ursache für den Zwischenlauf ist unbelegt. Medien vorab erzeugt und dekodiert. Gruppen, Seitenanfragen und bereits erlaubte Starts getrennt gezählt. Eine Auswertung nur ab W übersieht frühere Versände. Bei `late` hält der alte Prüfer die jeweils erste Anfrage **pro Rolle** zurück. Status 0 der zweiten Probe bezeichnet eine ausstehende Antwort beim Ablesen. `L-late` zeigt beide 401. Ein später Antwortversuch belegt keine Zustellung an einen abgebrochenen Controller.
- Sieben L-Fälle im Produktbau 22/22. `L-sesslate` wechselt bei 9,31 s vor dem alten Antwortversuch bei 10,81 s. Nur Probe und erster Controller an W/start hatten Sitzung. `L-double` bleibt nach 503 ohne CORS in allen 42 Anfragen anonym. Beide zeigen Rot auch nach zwei Sprüngen. Die Basis zeigt Blau.
- Echte Menüklicks am regulären Build. Während des allerersten Controllerstarts fehlt „Qualität“ noch im geöffneten Menü. Sobald bedienbar, Wechsel von Blau auf 720p und bei deren erster offener Controlleranfrage weiter auf 360p. Kadri ruft W bereits vor der alten Antwort anonym ab und zeigt Rot. Nach Start bei B bleibt auch die gewählte W-Qualität rot. Nach Schließen, neuem Tipp und gleicher W-Adresse jeweils Blau. Eine alte anonyme Probe wurde erst nach dem neuen Controllerstart freigegeben. Keine nachträgliche Änderung beobachtet.
- `repeat` misst bei W einen anonymen Leerbefund, null zusätzliche Proben beim erneuten Gastversuch und eine eigene Sitzungsprobe bei direkter Neuwahl. Positive Dateibelege sparen die erneute Typprobe in `guest` und `open`. Bei `probe` sind die zwei anonymen W-Ankünfte Weiterleitung und direkter Versuch. Für die HLS-Stufen entstehen keine MP4-Proben.
- **Separate Regression** bei `full`. B ignoriert Range. Basis eine Probe, Kandidat eine Probe plus einen unnötigen Controllerabruf 23 ms später, beide anonym mit Status 200. Keine Aussage über zwei vollständig empfangene Dateien. `src/040` wählt den Cache-Schlüssel vor `take`, das den Modus bei B absenkt. `mediaProbeNoRange` sucht danach im anderen Modus. Den effektiven Modus und den konkreten Probenbefund für die Folgeentscheidung zusammenhalten.

## Aussagekraft

Das Entwicklermodell verwendet für den Sollzustand auch das Produktticket `t.open`. 584 748 Wörter mit mindestens zwei markierten Symbolen sind keine ebenso vielen wirksamen Doppelfehler. Zum Beispiel kann eine Antwort ohne offenes Ticket ins Leere gehen. [Unabhängiger Automat](audit-h2c-session-lifecycle/referenz.js) berechnet das Soll vollständig vor dem Produktaufruf. 597 870 Wörter, 1 561 108 Versandentscheidungen ohne Abweichung. Das gilt für die modellierte Schnittstelle. Der Segmentloader fragt sie nicht ab.

Grüne Kontrollen vor den drei Rückbauten. L-M1 fällt unter anderem bei `probe`, L-M4 bei `L-sesslate` und S13. L-M6 fällt ausschließlich bei S10. Ohne gemeinsame Entscheidung wird die lokale Absicherung sichtbar. Mit ihr bestehen beide 503-Browserproben weiter.

K1/K7 und N6/N7 4/4. Unveränderter Vorprüfer 57/57 einschließlich App-Auflösung, Speichern, Datenschutz und Rückgabe. Kein nativer Ersatz im geprüften Umfang. Die explizite Brückenprobe bleibt im Desktop-Bau deaktiviert. Kein neuer H1-Brückenbefund. Parser, A/V, starker Sprungnachweis, H3 und bisherige Plattformgrenzen aus den Voraudits übernommen. Die Versandentscheidung hat sich geändert. Medienverarbeitung und Hintergrund blieben unverändert. Keine Vollregression. Dateiversionsbindung ohne starke Validatoren bleibt separat.

[Reproduktion und Grenzen](audit-h2c-session-lifecycle/README.md) · [Messfolgen](audit-h2c-session-lifecycle/messwerte.txt) · [Entwicklerbericht](H2C-R1-SESSION-LIFECYCLE.md)
