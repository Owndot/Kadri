# Kadri · Unabhängige integrierte H1-Abnahme

| Gegenstand | Urteil | Entscheidung |
|---|---|---|
| H1 auf Desktop-Chromium | **CONDITIONAL** | Der frühere A2-1-Abfluss trat in den kontrollierten Sitzungsfällen nicht mehr auf. Offen bleiben die Zustimmung zu anonymen Fremdabrufen und ein stabiler Relaisnachweis. |
| Astras UI-Delta | **PASS im geprüften Umfang** | Manuelle Auswahl, Freigabegrenzen, Navigation, Dokumentwechsel und Player-Bedienung bestätigt. |
| Integrierter Stand zur weiteren Entwicklung | **CONDITIONAL** | Weiterarbeit unter den Auflagen in Punkt 3. Für den H1-Abschluss gelten Punkte 1 und 2. |

**Identität.** Remote-Spitze von `dev/h1-integrated-hardening`, Kurz-ID und lokaler Prüfstand stimmten bei `20681737d56dd74c66ae72759cce17d6ff791cad` überein. Baum `d1b617dbef24c533317d35780a5b47a581445bad`, fünf lineare Commits ab `76b121a11981c8d1d7934934893284e2d5e61ae7`. Das [NO-GO-Audit](https://github.com/Owndot/Kadri/blob/eb50d217fb77d02f10e130a70867fba03c77e242/docs/handoffs/INDEPENDENT-REVIEW-P0-HARDENING-H1-NOGO-FIXES.md) ist ein separater Commit auf dem gemeinsamen Vorfahren `8108afd866edf2d180d373acc0c4a64568a9bc70`. Seit der Astra-Basis blieben `src/`, beide Manifeste, Berechtigungen und Kanal unverändert.

**Umfang.** Linux, Chrome for Testing 158.0.8127.88 im neuen Headless-Modus, ungepackte Produkt- und Testfassung, synthetische Cookies und HTTP Basic. Getrennte Profile und Loopback-Fixtures, kein eigener Netzwerk-Namespace verfügbar. [Messverfahren, Gegenproben und ungültige Anläufe](audit-h1-integrated-hardening-review/gegenproben.md).

## A2-1 · Was vor dem Versand verhindert wird

**Der A2-1-Abfluss ist für darstellbare Grenzen der gebündelten Public Suffix List (PSL) im geprüften Browser behoben.** Bei neun g1b-Kombinationen und beiden g7-Ketten über die echte Untertitel-UI (8/8) erreichte keine Anfrage das gesperrte Ziel. Die Kontrollnavigation übermittelte die Zielanmeldung. g7 belegt zusätzlich Cookies am erlaubten Start. Weitere Kontrollen bestanden für direkte Ziele (g11, 9/9) und die integrierte PSL-Grenze (83/83).

- `sessionAllowed` prüft aktiven Erstkontext, Dokumentkennung, Zweck, explizites `false` am Port, Schema und Site. `headerGate` serialisiert die Kopfphase. `stripUpdate` installiert und vergleicht die Regeln vor `fetch`. 82 sperrt außerhalb des Suffixes, 83/84 das falsche Schema und 85 eingebettete fremde Teilbäume. Regel 80 allein nähme diese Teilbäume vom Entfernen der Anmeldeheader aus. In der gehaltenen Kopfphase war 85 mit 562 Einträgen, Priorität 9 und Begrenzung auf eigene Anfragen aktiv.
- Die Endadressprüfung hält bei Grenzverletzung Antwortdaten zurück. Bereits versendete Daten schützt sie nicht. Die [Entwicklergegenproben P1/P4](H1-INTEGRATED-HARDENING.md) trennen beide Wirkungen.
- Die PSL ließ sich aus 10 397 Regeln bytegleich erzeugen. Das Modell bestand 18/18 bei 52 446 Prüfhosts, ohne Regel 85 ergaben sich 5 846 Abweichungen. Ich zähle 155 darstellbare Sites mit 1 168 minimalen Sperrteilbäumen. `psl_nested.js` findet ebenfalls 155 Sites bei 1 192 Regelpaaren. Die Angabe 842 im Handoff ist so nicht reproduzierbar. Beide Schutzlinien teilen die gebündelte Liste. Eine darin fehlende neue Mandantengrenze kann beiden entgehen.

### Welche Vertragsänderung Zustimmung braucht

Der [bisherige Vertrag](P0-HARDENING-H1-NOGO-FIXES.md) erlaubt anonyme Weiterleitungen. Für eine begonnene Sitzung verlangt er Sperre vor dem fremden Schritt, keine Zielantwort und keinen anonymen Wiederholungsversuch. Neu ist die Einstufung **vor dem ersten Abruf**.

| Originalprüfer | OK | FAIL | INVALID | Beobachtung bei Dokumenten direkt auf öffentlichen Endungen |
|---|---:|---:|---:|---|
| g1 | 30 | 4 | 0 | Auf `github.io` und `s3.amazonaws.com` je ein anonymer Zielabruf. 200, Endadresse und synthetischer Inhalt kamen zurück. |
| g1b | 29 | 4 | 1 | Auf `s3.amazonaws.com` erhielten Untertitel und Player-Auflösung 401 ohne geschützte Marke. Diagnose C verweigerte schon den Start, daher fehlt die Voraussetzung des Prüfers. |

**Beide Prüfer bleiben rot.** Alle erreichten Schritte dieser Restfälle waren ohne Cookies und HTTP-Anmeldung. Es gab keinen anonymen Wiederholungsversuch. Ein anonymer Fremdabruf bleibt beobachtbar und kann öffentliche Antworten liefern. Die Messung garantiert keine Geheimhaltung von URLs, Parametern oder zulässigen Referern.

1. Bei Dokumenten direkt auf einer öffentlichen Endung oder einer Site mit eigener PSL-Platzhalterregel (`*.site`) entfällt die Sitzung auch zum eigenen Host. Untertitel, Anhangsprobe, Browserdownload, Helper-Abruf und Player-Auflösung dürfen anonym starten und fremden Weiterleitungen folgen. Angemeldete Typprobe und Diagnose C entfallen.
2. Die 165 mitgesperrten Platzhalterknoten sind trotz gleicher PSL-Site direkt nur anonym bzw. gar nicht erreichbar. Eine laufende Sitzung endet vor der Weiterleitung dorthin. Geschützte Medien können ausfallen. Die HSTS-Hochstufung eines HTTP-Sitzungsabrufs scheitert weiterhin.

## Weitere H1-Befunde

| Bereich | Unabhängige Bewertung |
|---|---|
| Z4, N-H1-6/7 | g2–5 bestanden 44/44 einschließlich Worker-Neustart und Zeitgrenze. Nach Abbruch bzw. Tab-Schließen kein erlaubter Folgeschritt, Grundstellung vor Serverfreigabe, nächster Abruf normal. Der Z4-Gegenversuch im NO-GO-Audit belegte am unveränderten Abbruchpfad einen Folgeschritt mit Cookies ohne AbortSignal. Z4 bleibt erforderlich. Abbruch vor Versand und Portfelder zusätzlich im Brückenmodell (196/196). |
| N-H1-5 | Cookie-Kontexte einschließlich wartender Anfrage bei Navigation 80/80. Neue ID bei gleicher Origin und Reload. Ursprüngliche ID bei echter BFCache-Rückkehr ohne Abruf im Zwischendokument. Mit Zwischenabruf drei INVALID für die Rückkehr, einmal `CacheFlushed` diagnostiziert. Keine Garantie einer laufenden Neubewertung der ID während jeder Wartephase. |
| N-H1-8 | Alle vier Fehlertexte am Downloadknopf der Test-UI beobachtet. Diagnose A/B/C 11/11, Verbindungsabbruch 5/5, Verweigerung trotz Bestätigung 4/4. DNR-Resetfehler nicht separat über UI ausgelöst. |
| N-H1-9 | Ein kompletter Lauf plus neun Abschnittsläufe. E1 zehnmal bestanden. Relais neunmal vollständig, einmal Positivkontrolle vor dem Tipp INVALID. Kein angemeldeter Abruf im negativen Relaisfall. Stabilität bleibt offen. |
| A2-3 | g6 mit 16/17 erwarteten Ergebnissen, 0 FAIL, 1 INFO zur alternativen Schreibweise einer Shadow-DOM-Öffnung. Frühere .mjs-, Symlink- und Template-Literal-Fälle erkannt. Musterscanner mit Ausnahmen für Binärendungen. |
| A2-4 | g8 und Build-Lock-Prüfer je 33/33. Parallelstarts, Signale und Wiederaufbau bestanden. Stagingreste nach Signal beobachtet. Einzelne Umbenennungen sind atomar, der gesamte Ausgabesatz ist es nicht. Gleichzeitige Übernahme einer verwaisten Sperre unbewiesen. Release-Risiko, kein bestätigter H1-Blocker. |

Alle vier Baumhashes entsprechen dem [Buildprotokoll](h1-integrated-hardening/ergebnisse/build-hashes-endstand.txt) von `f71c8f6` ohne Browser-Metadaten. Nur `content.js` unterscheidet Chrome-Produkt und Test. Beide Produktwächter sauber. Die 30 Chrome- und 20 Firefox-Dateien in den ZIPs entsprechen bytegenau den jeweiligen Bäumen.

## Astras UI-Delta und Regression

Ausgangspunkt der [UI-Prüfung](ASTRA-PRODUCT-READINESS-UI.md) war die [v2-Abnahme](https://github.com/Owndot/Kadri/blob/ccff1f76a9a9011e6948293893080f2ade17f481/docs/handoffs/INDEPENDENT-REVIEW-ASTRA-PRIVACY-LIFECYCLE-V2.md) bei `4794dce`.

- Diagnose 49/49, Produkt 13/13, zusätzliche Kopiersperre 22/22 und Lifecycle 13/13. Bei fehlender oder abgelehnter Clipboard-API blieb der angeforderte Inhalt markiert. Strg+C und Rücklesen funktionierten. Kein vorzeitiger Erfolgsstatus, keine automatische Vollfassung, kein Feld im Seitendokument. Bereits abgeschickte Kopien lassen sich nicht zurückholen. Freigegebene Links können sensible Parameter enthalten.
- Seitenlinks 13/13 einschließlich später MPD-Sperre, Frame-Lifecycle 20/20, Frame-UI 61/61, Download-Menü 41/41. Der eigene Rücksprung des Menüs ließ den gültigen Link bestehen. Kontextwechsel verwarfen alte Auswahlen. Bei echter BFCache-Rückkehr war das alte Textfeld leer und vom Dokument getrennt (Produkt und Test je 3/3).
- Player-Menü 18/18 mit Tastaturfokus, Escape, Tab und 48 CSS-Pixeln Mindesthöhe. Kleine Ansichten und Touch-Eingaben waren emuliert.

Die **Playermatrix bestand 346/346**, die DASH-Planprüfung mit unverändertem Helper `6e553fcb82b437ce0be487233dd35f41958bade6` 565/565. Außerdem bestanden 15 Java-Kanalprüfungen, alle 36 Node-Prüfer auf oberster Ebene und der Exitcode-Test (29/29). Von zwölf regulären Kanalprüfern bestanden elf direkt. Der Browserprüfer bestand nach zwei Zeitüberschreitungen 34/34 mit expliziter Proxy-Ausnahme für die lokale Testseite.

**68 von 73 Programmen** aus `tests/test_*.py` endeten erfolgreich. Darunter MP4 143/143, HLS 24/24, Direktdownload 87/87, DASH-Download 29/29, Helper 18/18, Redirect-UI 25/25 und Produkt-Anmeldung 7/7. Fünf Programme blieben ohne erfolgreichen Gesamtlauf.

| Programm | Befund |
|---|---|
| `test_h1n_redirect_boundary_ext` | 284 OK, 1 INVALID für IPv6-Erreichbarkeit. Nur der Abschnitt `hops` lief mit korrigierter Loopback-Auflösung erneut, 108/108. |
| `test_dash_wrong_video` | Abbruch auch auf `76b121a`. Der Prüfaufbau lässt `diagVideo` aus. Mit der fehlenden Originalfunktion in einer Prüfkopie 25/25. |
| `test_dash_msg`, `test_fbown` | 20/23 und 11/13. Dieselben drei DASH-Diagnose- und zwei Spiegelvorschaufehler wie bei `8108afd`. Keine neue UI-Regression belegt. |
| `test_redirect` | 22/25 wie zuvor. Zehn Gegenproben widerlegen die Erklärung „nur anonymous fehlt“. Ohne Zweck bleibt die Anfrage anonym. Der Prelude bildet das fehlende Feld auf `false` ab. Der Hintergrund entfernt selbst gesetzte Authorization-Header. Die alte Kontrolle ohne Regel 80 ist kein gültiger Anmeldenachweis. |

Außerhalb der 73 Programme bestanden die statischen Seitenprüfungen S3d und P4. `media_fixture_match.py` blieb mit FFmpeg 7.1.5 **FAIL**. Erst die Gegenprobe mit vereinheitlichten Zeitbasen lieferte die fehlenden SSIM-Messwerte und bestand.

## Entscheidung und Reihenfolge

1. **Vor H1-Abschluss den Vertrag klären.** Ich empfehle, bei ausdrücklich gewünschter Sitzung und nicht darstellbarer Grenze vor dem ersten Abruf abzulehnen. Für das aktuelle Verhalten braucht es eine ausdrückliche Produktentscheidung zu anonymen Fremdabrufen, öffentlichen Antworten und Funktionseinbußen. Die Originalresultate von g1/g1b erhalten. Unabhängig je Zweck die gewählte Ablehnung (null Anfragen) oder Anonymität (alle Schritte ohne Anmeldung, definierte Antwort) prüfen. Bei laufender Sitzung bleibt jeder fremde Schritt verboten.
2. **Für H1 die Relaiskontrolle stabilisieren.** Fehlende Voraussetzung eindeutig protokollieren und die positive und negative Kontrolle in einer vollständigen Wiederholungsreihe gültig nachweisen. Den BFCache-Fall mit Zwischenabruf gezielt nachholen oder ausdrücklich aus dem Nachweis ausnehmen.
3. **Weiterentwicklung unter Auflagen.** Die genannten Grenzen und Kontrollen beibehalten. Prüfaufbau für DASH, Medienvergleich und Weiterleitungen separat korrigieren. Die fünf alten DASH- und Vorschaufehler getrennt verfolgen. Aus der Regression folgt kein pauschales Grün.
4. **Vor Release** die Aktualität der PSL prüfen und regelmäßige Kontrollen einrichten, Quelle und Hash festhalten, neu generieren und Modell sowie Browserfälle ausführen. Für Gate 4 exklusive Veröffentlichung, verwaiste Sperren unter Konkurrenz und einen vollständigen, geprüften Ausgabesatz auch nach Abbruch absichern.

Ausgenommen bleiben weitere Browserversionen, Firefox, Vivaldi, Android und andere Plattformen, allgemeines IPv6, physische Geräte, NTLM, Negotiate/Kerberos, Proxy-Authentifizierung und Signierung. **Keine Produkt- oder Releasefreigabe.** H2/H3, P0-A/P0-B, P0-C, P1, DASH-Zulassung, Gates 2–4 und alle Plattform- und Freigabesperren bleiben unverändert. Nur lokaler Auditbranch. Öffentlicher Push durch den Eigentümer erst nach ausdrücklicher Bestätigung und erfolgreicher Vertraulichkeitsprüfung.
