# Ergänzende Messungen am integrierten H1-Stand

Die Ergebnisse gelten für `20681737d56dd74c66ae72759cce17d6ff791cad`. Alle Testnamen ohne Pfad stammen aus `tests/`. Die g-Prüfer und `a2_common` stammen aus `eb50d21:docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer/`. Vor Verwendung stimmten 486/486 Einträge der zugehörigen SHA256SUMS einschließlich des Berichts.

## Reproduktion der Netzentscheidung

1. `node tools/build.js --test --test-firefox`. Chrome for Testing 158.0.8127.88 auf Linux mit frischem Profil je Programm, neuem Headless-Modus, lokaler Hostauflösung und synthetischem Testzertifikat starten. Die Pfade für Browser, Erweiterung, temporäre Daten und das synthetische Video außerhalb des Prüfbaums setzen. Die g-Prüfer verwenden den Aufbau ihres README. Nur den Browserstarter für ausführbare Datei und Headless-Modus anpassen. `g7_ui_psl_e2e.py` erhält das Verzeichnis `ports` und die Produktfassung. Die übrigen g-Browserprüfer verwenden die Testfassung. Keine veränderten Zusicherungen.
2. Bei g1b zuerst die Zielanmeldung durch unabhängige Navigation kontrollieren. g1 prüft im Anschluss die Erreichbarkeit. Bei den beiden g1-Fällen direkt auf der Endung verlangt der Prüfer nur die Ankunft am Start, kein Start-Cookie. Pro Schritt am eigenen Server Anwesenheit von Cookies und Authorization messen. Zielkontrollen der Navigation vom eigentlichen Versuch trennen. Gültige Sperre bei einer Sitzung verlangt einen erfolgreichen ersten Schritt, null Anfragen am gesperrten Ziel und einen Produktfehler ohne Antwortdaten. Bei g7 gilt die Netzbeobachtung.
3. Für die folgenden Fälle wurde jeweils ausdrücklich eine Sitzung angefordert. Die Spalten für Cookies und HTTP-Anmeldung beziehen sich auf die **beobachteten** Schritte. Ein fehlender Schritt liefert keine Headerprobe.

| Originalfall | Start / Ziel | Cookies / HTTP-Anmeldung | Ergebnis beim Aufrufer |
|---|---|---|---|
| g7, beide UI-Ketten | je 1 / 0 | Start mit Cookies, Ziel vor Versand blockiert | UI prüft die Netzseite |
| g1b, darstellbare Site, drei fremde Ziele × drei Zwecke | je 1 / 0 | Zielanmeldung bei Kontrollnavigation vorhanden | Fehler ohne Zielantwort |
| g1, Dokument direkt auf S3-Endung oder github.io, Untertitel | je 1 / 1 | beide Schritte ohne beides | 200, Endadresse und synthetischer Inhalt |
| g1b, Dokument direkt auf S3-Endung, Untertitel und Player-Auflösung | je 1 / 1 | beide Schritte ohne beides | 401, keine geschützte Marke |
| g1b, gleiches Dokument, Sitzungsdiagnose | 0 / 0 | entfällt | Kontextverweigerung, im Original INVALID |

Die vier FAIL je Prüfer entsprechen je zwei verletzten Zusicherungen pro erreichter Zielantwort. Die Berechtigung für eine anonyme Fremdantwort ist eine gesonderte Produktentscheidung. Der Test `test_h1p_psl_boundary_ext.py` prüft dazu unter anderem vorbesetzte Cookies, eine gehaltene Kopfphase und die Sitzungsverweigerung der Diagnose. Der Negativnachweis ohne Regel 85 im Entwicklerbericht zeigt die Grenze der Endadressprüfung. Es gibt hier keinen neuen Mutationslauf.

**PSL-Zählung.** Aus `PSL_LIST` in `vendor/psl.js` je Regel das führende `!` bzw. `*.` entfernen. Alle echten übergeordneten Namen mit mindestens zwei Labels deduplizieren und `pslBoundary` aufrufen. 155 Namen liefern ein nicht leeres `nested`, die Summe der Listenlängen beträgt 1 168. Das zählt die minimalen Sperrteilbäume je Site.

## Altprüfer test_redirect

Zusatzlauf mit der unveränderten Testbrücke und dem Servertyp `a2_server.H` auf Loopback. Synthetisches Domain-Cookie über `/setc` setzen, Hauptdokument auf derselben HTTP-Site öffnen. Je Zeile einmal direkt zum Dokumenthost und einmal über `/r` an eine Subdomain gleicher Site gehen. Pro Ziel einen eigenen Messmarker und einen synthetischen Authorization-Header an die Testbrücke übergeben. Felder mit „fehlt“ ganz weglassen. Alle zehn Endpunkte genau einmal erreicht, jeweils HTTP 200.

| kadriPurpose | anonymous am Eingang der Testbrücke | Cookie direkt / nach Weiterleitung | eigener Authorization-Header direkt / nach Weiterleitung |
|---|---|---|---|
| fehlt | fehlt | nein / nein | nein / nein |
| fehlt | false | nein / nein | nein / nein |
| subtitle | fehlt | ja / ja | nein / nein |
| subtitle | false | ja / ja | nein / nein |
| subtitle | true | nein / nein | nein / nein |

`chrome/prelude.js` setzt am Port `anonymous: !!o.anonymous`. Ein fehlendes Feld vor dem Prelude ist deshalb vom fehlenden Feld **am Port** zu unterscheiden. Der Hintergrund verlangt dort strikt `false`, einen zugelassenen Zweck und einen gültigen Kontext. Er entfernt vom Aufrufer gesetzte Anmeldeheader. Die frühere Gegenprobe mit entfernter Regel 80 ist bei anonymer Anfrage und verpflichtender Regelbestätigung keine wirksame Positivkontrolle. g1b prüft die reale Zielanmeldung unabhängig davon.

## Dokumentwechsel

Eigener Prüfer mit `a2_server.H` ohne Cache-Control-Sperre, eigenem synthetischem Cookie, aktivierter BFCache-Unterstützung und frischem Profil. Ein rein beobachtender Listener im Test-Worker erfasste beim Öffnen des Brückenports die Gleichheit der Dokumentkennungen, Lifecycle und Frame. Keine Kennungen gespeichert. Je Messpunkt eine echte Untertitelanfrage mit explizitem Sitzungswunsch, HTTP 200 und Cookie beim lokalen Server als Voraussetzung.

- A → neues B gleicher Origin → Zurück → Reload. Alle vier Anfragen aus aktivem Hauptdokument mit Kennung. A und B verschieden, Reload erneut verschieden. Drei Anläufe mit Abruf in B ergaben jeweils sechs erfüllte Zusicherungen und **einen INVALID** für die Wiederherstellung. Die Browserdiagnose im dritten Lauf meldete `CacheFlushed`.
- Kontrollvariante ohne Abruf in B. Fünf erfüllte Zusicherungen, `pageshow.persisted` wahr, ursprüngliche Kennung bei Rückkehr und neue Kennung beim Reload. Keine kausale Aussage, welche Operation den Cache geleert hat.
- Unabhängig davon `own_bfcache_check.py` aus `75c29bf` in beiden Fassungen mit deaktiviertem Playwright-Schalter `--disable-back-forward-cache`. Bei echter Rückkehr altes Feld getrennt und leer, Dialog wieder zu öffnen. Diese UI-Beobachtung allein würde die Berechtigungsprüfung am Port nicht belegen.

## Grenzen der Durchführung

Ein eigener Netzwerk-Namespace war nicht verfügbar. Die Prüfung verwendete getrennte Testprofile, lokale Server, lokale Namenszuordnung bzw. gesperrte Restauflösung und synthetische Routen. Keine Messung einer systemweiten Netzsperre. Beim ersten Start mit vorinstalliertem Chromium 156 fehlte der Erweiterungs-Worker. g1 brach ab, g1b hatte vier INVALID, g7 vier erfüllte Zusicherungen und zwei INVALID. Diese Läufe liefern keine Abnahme. Erst die oben genannten Läufe mit dem geladenen Worker in Version 158 sind auswertbar. Der erste Node-Bau scheiterte an gesperrten Unterprozessen, der erste Helper-Bau an fehlender Java-17-Compilerunterstützung. Die Nachläufe nutzten den unveränderten Build mit verfügbaren Unterprozessen bzw. JDK 17.

## UI und Altvergleiche

- Für `own_v2_checks.py` aus `ccff1f7` wurden nur die Abschnitte `prod/clip` und `prod/life` ausgeführt. Die BFCache- und UI-Zusatzläufe nutzten zwei andere Loopback-Ports für die gemeinsame Seitenfixture und den unbenutzten Altport-Zähler. Die Testprofile durften den synthetischen Clipboard-Inhalt zur Kontrolle zurücklesen. Manifest und Produktberechtigungen blieben unverändert.
- `a_diag_ui_e2e.py` aus dem Re-Audit wurde mit dem echten Desktop-Harness und dem UI-Weg der Testfassung ausgeführt. Lokaler HTTP-Fehler beim Helper, nativer Dialog bestätigt bzw. abgelehnt, dritte Variante mit anderer Site. Diagnose aus dem UI-Zustand des Downloadknopfs abgelesen und mit Ankünften beim Server abgeglichen. Der Fremdfall meldete A und B als Netzschutz und C als „andere Seite“. Letzteres ist eine Vorprüfung, keine Ausführung des Kontextzweigs von `hdlDiagErr`.
- Zusätzliche Fehlerfixture auf Basis des bestätigten Erstkontexts. Beim Browser-Vergleich ohne Range schließt der lokale Server die Verbindung vor den Antwortköpfen. Tatsächlich erreichten ihn sowohl anonyme als auch angemeldete Abrufe. A und B meldeten Netzwerkfehler, C die Möglichkeit einer gesperrten Weiterleitung ohne Adresse (5/5). Damit ist die Fehleranzeige bei einem Netzfehler geprüft. Der Versandnachweis der Redirect-Sperre kommt aus g1b/g7.
- Vierter Diagnosezweig mit derselben Testoberfläche. Dokument und MP4 auf der ausschließlich lokal aufgelösten Site `sch.uk` mit Platzhalterregel. Der erste Versuch war INVALID, da die HTTP-Fixture den Browser ohne Fetch-Metadaten nicht erkannte. Nach ergänzender Erkennung des lokalen Testbrowsers im Server kamen ein anonymer Helper-Abruf und zwei anonyme Browservergleiche an. A und B erhielten HTTP 200. Trotz bestätigtem Dialog kein dritter Vergleich, C meldete „nicht zulässig (in diesem Kontext)“ (4/4).
- Für `test_redirect`, `test_dash_msg` und `test_fbown` wurden die Namen sämtlicher FAIL-Zeilen vor der jeweiligen Messausgabe mit `75c29bf:docs/handoffs/audit-astra-privacy-lifecycle-review/ergebnisse/30-regression/basis-8108afd/` verglichen. Alle acht stimmen überein. Auch die drei Prüferdateien sind seit `8108afd` unverändert.
- `media_fixture_match.py` scheiterte mit FFmpeg 7.1.5 bei beiden MP4-Alternativen. Ein Einzelaufruf zeigte bei einem Ausgabeframe unterschiedliche Zeitbasen und keine SSIM-Zeile, vom Prüfer als −1 ausgewertet. In einer Prüfkopie wurden ausschließlich beide Filterketten nach `format=gray` um `settb=AVTB,setpts=PTS-STARTPTS` ergänzt. Bei unveränderten Schwellwerten bestanden beide 60-s-Alternativen einschließlich der zeitversetzten Kontrollen und der Ablehnung des kurzen Ausschnitts. Das Original bleibt FAIL.
- `test_h1n_redirect_boundary_ext.py` im Hauptlauf mit zusätzlicher Sperre der restlichen Namensauflösung. 284 erfüllte Zusicherungen, ein INVALID bei der Erreichbarkeitskontrolle für IPv6-Loopback. Separater Lauf `only=hops` nach Ausnahme für IPv6-Loopback und mit eigenen Ports für die gemeinsame Seitenfixture und den unbenutzten Altport-Zähler. 108/108, Erreichbarkeit bestätigt, null gesperrte Zielschritte. Kein allgemeiner Nachweis für IPv6.
- `test_dash_wrong_video.py` brach auch bei `76b121a` mit `ReferenceError: diagVideo is not defined` ab. Der Test setzt JavaScript aus Ausschnitten zusammen. Er übernimmt aus Teil 280 ab `const anonKind` die Funktion `diagFrameSources`, lässt aber deren seit `4fb898d` benötigte Funktion `diagVideo` aus. In der isolierten Gegenprobe wurde dem Abschnitt nur `cut(mod('280'), '  function diagVideo()', '  function videoReport()')` vorangestellt. Beide Vergleichsläufe nutzten dieselben abweichenden Fixture-Ports. Alle 25 unveränderten Zusicherungen bestanden in der ergänzten Prüfkopie. Keine Änderung am Repository-Test oder Produkt.

## Umfang der Regression

- `bash tests/run_all.sh` in zwei disjunkten Gruppen mit 6 und 67 Programmen. Alle 73 Dateien `tests/test_*.py` erfasst. Der Starter vermerkt bei jedem Exitcode ungleich null pauschal „Absturz“. Die Einordnung im Bericht nutzt die einzelnen Protokolle und Abschlusszeilen.
- N-H1-9 mit je einem vollständigen Lauf von `test_p0a_auth_type_probe_ext` (35/35) und `test_h1_trusted_tap_ext` (10/10). Danach neun neue Profile je Abschnitt. Für E1 blieb der Teil bis vor E2 mit Initialisierung und Abschluss erhalten. Beim Relais blieb der Teil ab dem eingebetteten Fenster mit Browserstart, Cookie-Vorbereitung und Abschluss erhalten. Andere Ports für die Seitenfixture und den Altport-Zähler wie bei den UI-Zusatzläufen. Parallel liefen andere Tests auf getrennten Ports.
- E1 neunmal 6/6 einschließlich neuer Medienadresse als Gegenkontrolle. Relais achtmal 2/2. Der zweite Durchlauf insgesamt hatte 1 OK und 1 INVALID vor der Eingabe in der Positivkontrolle. Die Fixture unterschied dabei nicht zwischen fehlendem Knopf, Frame und noch nicht laufendem Video. In den Läufen 4–10 wurde zusätzlich die Ausnahme bei fehlender Voraussetzung protokolliert. Der Fehler trat dort nicht erneut auf. Keine vollständige Wiederholung der historischen Zehnerreihen an alten Ständen.
- Helper aus `Owndot/video-assistent-helper` bei `6e553fcb82b437ce0be487233dd35f41958bade6`, unveränderter Checkout. Desktop-Harness mit Rust 1.97.0 und JDK 17 über `tests/java/channel/run.sh`. Die JVM führt die Kanal- und Downloadlogik aus. Gerätefunktionen, Android-Ablage und Remux im Desktop-Harness sind Testersatz. Die Matrix verwendet die synthetischen Medien aus `tests/make_s4a_fixtures.sh`, dash.js 4.7.4 und 5.2.1 sowie Shaka Player 4.11.7.
- `tests/channel/channel_browser_check.js` wartete zweimal erfolglos auf die beiden Fertigmeldungen der lokalen Testseite (Zeile 183, 20 Sekunden). Für den dritten Lauf wurde ausschließlich der bereits auf Loopback abgebildete synthetische Host in `NO_PROXY` und `no_proxy` ergänzt. Unveränderter Prüfer 34/34. Die ersten beiden Anläufe bleiben abgebrochen.
- Keine neue Serie mit 53 Kanalmutanten. Für die unveränderte Kanalimplementierung gilt der [frühere Nachweis, Abschnitt 10](../P0-HARDENING-H1-NOGO-FIXES.md). Keine separaten p1/r2-Mehrfachreihen und keine vollständige Wiederholung historischer Mutations- oder P0-A/P0-B-Prüfsätze.
