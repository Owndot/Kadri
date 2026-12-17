# H1-Wiederabnahme für Desktop-Chromium

**H1 NO-GO · Beginn H2/H3 NO-GO.** Beide Fehler aus dem [Vor-Audit](https://github.com/Owndot/Kadri/blob/619d387bf607e920e08e15a9e1b27edb551169f5/docs/handoffs/INDEPENDENT-REVIEW-H1-FINALIZATION.md) sind im geprüften Umfang behoben. Die gemeinsame Site-Bestimmung erweitert jedoch bei fünf bisher getrennten Hostgruppen, wann Kadri selbst eine Sitzung anfordert. Dieser messbare Rückschritt beim Datenschutz blockiert die Abnahme.

Geprüft wurde `dev/h1-contract-closure` bei `f39e466d8454ac4153a49b2356b9d8015ebca27c`, Baum `f059dc0eeb44c9e816b17c8712b44d441a30d940`. Direkte Folge von `f5616285` über `f610c72`, letzter Commit nur Dokumentation und Nachweise. Der eigene Bau stimmt mit den Hashes des [Entwicklerberichts](H1-CONTRACT-CLOSURE.md) überein. Eigene Messungen mit Chrome for Testing 151.0.7922.34 unter Linux, ausschließlich lokale Server in isolierten Loopback-Netzen. [Reproduktion](audit-h1-contract-closure-review/README.md) und [Messwerte](audit-h1-contract-closure-review/messwerte.txt).

## Entscheidender Versionsvergleich

[Die alte Liste](../../src/070-extern-ytdlnis.js#L62) trennt Unterdomains von 34 ausdrücklich angegebenen Hosting-Suffixen, weil sie unterschiedlichen Betreibern gehören können. Die neue Funktion baseDomain nutzt im Erweiterungsbau vorrangig die Public Suffix List (PSL). Bei 29 Gruppen bleibt die Trennung erhalten. Bei fünf behandelt die gebündelte Liste zwei Geschwisterhosts als eine Site mit darstellbarer Grenze.

Auf jedem lokalen Dokumenthost A öffnete ich mit dem UI-Prüfer den Player, ließ Untertitel von Host B laden und wählte „Hier speichern“. Nur B hatte das synthetische Host-Cookie. Jede Tabellenzelle zählt vollständige Abrufe **mit diesem Ziel-Cookie** gegenüber allen gemessenen Abrufen beider Funktionen. Pro Fall wurden Auftrag, Antwort und Servereingang abgeglichen, die gespeicherten Dateien mit dem Testvideo verglichen.

| Lokales Hostpaar unter | Basis | Kandidat | Bewertung |
|---|---:|---:|---|
| abc.de | 0/2 | 2/2 | Nachvollziehbare Korrektur der alten pauschalen Längenregel |
| eu.org | 0/2 | 0/2 | Getrennte Mandanten, jetzt ausdrücklich anonym |
| glitch.me, wordpress.com, tumblr.com, neocities.org, b-cdn.net | 0/10 | **10/10** | Alle fünf expliziten Trennungen entfallen für beide Funktionen |

**Tragweite.** Das Cookie von B ging an B. Gemessen wurde, dass ein Dokument auf A nun einen angemeldeten Abruf an B über Kadri veranlasst und die Brücke die Antwort liefert. Es gibt keinen Befund, dass Cookies von A an B gesendet wurden. Keine Aussage zu realen Diensten, heutigen Betreibern oder einem Zugriff des Seiten-JavaScripts auf Antworten. Die Suffixe dienten nur als Eingabewerte im lokalen Netz.

**Entscheidungsmaßstab.** Die bisherige explizite Trennung ist eine konkrete Schutzentscheidung des Produkts. Eine gemeinsame registrierbare Domain genügt bei diesen Gruppen allein nicht als Nachweis gemeinsamer Berechtigung. Der Hintergrund hätte den Sitzungswunsch bereits vorher zugelassen. Neu stellen ihn die Aufrufer selbst. Dieser Unterschied ist bei gleicher gebündelter PSL reproduzierbar und unabhängig von der späteren Aktualitätsprüfung. Der Vergleich ergab 18/28, zehn fachliche Fehler und keine ungültigen Fälle.

## Frühere Blocker und Aufrufstellen

- **Wunschsemantik geschlossen.** Der [Prelude](../../chrome/prelude.js#L124) transportiert echte Booleans und setzt unklare Werte auf null. Der [Hintergrund](../../chrome/background.js#L479) erfasst den Wunsch vor guard. Unklare Wünsche und Sitzungswünsche mit fremdem Ziel oder unbekanntem Zweck werden vor Abruf abgewiesen. Ausdrücklich anonym bleibt zulässig. Eigener Browserlauf 82/82 mit abschließender Nachzählung für 79 Fälle. Keine der elf früheren stillen Umstellungen trat erneut auf.
- **Aufrufer.** Untertitel, Download, Anhangsprobe und Player-Auflösung setzen den Wunsch über ownSite. Die Typprobe verwendet dieselbe Basisfunktion, zusätzlich gleichen Protokolltyp, festes Sitzungsprofil und eigene Kontextprüfung. Auch ihre Vorauswahl und needsResolve hängen damit am neuen Site-Begriff. Diagnose A/B bleiben anonym, C braucht Bestätigung und erneute Prüfung je Abruf. Die einzige interne Übergabe an gmGet liefert einen booleschen Wert aus der Freigabeliste. Für proxyLoop fand ich keinen Aufrufer. Die native Downloadoption ist auf dieselbe Origin beschränkt und umgeht dort die Anhangsprobe. Der Browservergleich belegt die Ausweitung direkt für die zwei gemessenen UI-Pfade.
- **Ersatzabruf geschlossen.** [directDownload](../../src/090-oeffnen-download.js#L125) nutzt den Seitenweg nur ohne Brückenfunktion. Im Chrome-Bau existiert diese Funktion auch bei Portfehlern. Fehler, Wurf, Timeout, HTTP-Fehler und Kleinstantwort lösen keinen zweiten Abruf aus. Downloadmodell 33/33, Browser 19/19. Bei fehlgeschlagener Einrichtung null Abrufe, bei Rücksetzfehler ein geschützter Abruf ohne Speichern. Die Wiedergabe darf nach fehlgeschlagener Player-Auflösung weiter die Ausgangsadresse verwenden.
- **Range-Frage geklärt.** Der ursprüngliche Zähler schließt Range aus und belegt allein keine Herkunft. Im eigenen Wechselversuch ohne/mit/mit/ohne Speichern ging je eine Zielanfrage mit `bytes=0-`, `Sec-Fetch-Dest: video` und Modus `no-cors` ein. Chromium klassifizierte alle vier als Media. Nur mit Speichern kam am Start ein weiterer vollständiger Abruf mit Cookie hinzu. In beiden Fällen meldete die Brücke boundary. Kein zusätzlicher Zielabruf des Downloads. Beide Läufe 8/8, zuletzt mit verpflichtendem Zielereignis.

## Nachweisqualität und Restpunkte

**V5 ist für diesen Stand äquivalent.** Bei bisher fehlendem Ablehnungsgrund und Wunsch false garantiert sessionContractRefusal bereits zulässigen Zweck und alle Sitzungsbedingungen. sessionAllowed wertet diese unmittelbar mit denselben Eingaben erneut aus. Dazwischen liegen weder Nachrichtenaustausch noch Zustandswechsel. Die entfernte Zeile ist damit unerreichbar. Kontrolllauf und V5 lieferten bytegleich 374/374. V1, V2 und V4 erzeugten 6, 32 und 4 passende Fehler bei unverändertem Nenner. Ein beliebiger Fehlercode allein wäre als Mutationsnachweis unzureichend. Die doppelte Prüfung ist keine unabhängige Schutzlinie.

**Testerwartungen.** Die Trennung von Ablehnung und anonymer Positivkontrolle ist sachgerecht. Die Testhelfer setzen nun explizite Wünsche. Sie belegen daher allein keine Behandlung fehlender Felder. Diese decken die gesonderten Prelude- und Portfälle ab. Der Beobachter effAnon misst den wirksamen Modus. Ablehnungsgrund und Netzwerkzähler sind für verweigerte Aufträge entscheidend. Die drei alten Fehler in test_redirect bleiben ein Testproblem. Die zusätzliche Site-Matrix oben schließt die Lücke der bisherigen Heuristik-Gegenprobe.

**Übernommene Nachweise.** Aus den [Chrome-158-Protokollen](h1-contract-closure/ergebnisse/browser/) tragen unter anderem die Weiterleitungskontrollen 300/300 ohne allgemeines IPv6, PSL-Grenzen 143/143, Cookie-Kontexte 130/130, Relais 21/21, Diagnose-Reset 8/8 und g7 8/8 weiter. Historische g1/g1b bleiben mit 2 bzw. 3 INVALID getrennt von den neuen Ablehnungsprüfungen. Die BFCache-Ausnahme bleibt bei 45 erfolgreichen Zusicherungen und 9 INVALID begründet. Keine vollständige Regression oder neue Plattformfreigabe.

**Kein weiterer Sicherheitsblocker.** Nach simuliertem Antwortkopf und anschließender Porttrennung meldet die UI fälschlich „kein Abruf“. Es gab keinen Wiederholungsversuch. Bei unbekanntem Ausgang sollte der Hinweis offenlassen, ob ein Versand stattfand. Ausfälle durch entfallene Ersatzwege sind ein Funktionsverlust. Größe und Laufzeit der eingebetteten PSL sind Optimierungsthemen. PSL-Herkunft, Aktualisierungsprozess und Build-Sperren bleiben Release-Aufgaben.

## Enger Abschlussweg

Die expliziten Trennungen mit der PSL in einer gemeinsamen Regelquelle abbilden. Bis zur begründeten Freigabe einzelner Ausnahmen Sitzungen über diese Grenzen ausschließen. Dieselbe Entscheidung muss für Aufrufer, direkte Sitzungsprüfung, Weiterleitungsschutz vor Versand und Endadressprüfung gelten. Die sieben Vergleichspaare sowie direkte und weitergeleitete Sitzungsfälle mit anonymen Gegenkontrollen erneut prüfen. Alle Plattform- und Freigabesperren bleiben bestehen.
