# Kadri · H1-Abschluss und Integrationsstand

| | |
|---|---|
| Branch | `dev/h1-finalization`, direkt vom Produktstand `dev/h1-integrated-hardening` @ `20681737d56dd74c66ae72759cce17d6ff791cad` (Baum `d1b617db…`), nicht vom Auditbranch |
| Audit | `audit/h1-integrated-hardening-review` @ `5d4ddac389b2196a83f6329e9b1e98ac134314e5` (gelesen, nicht eingebunden) |
| Helper | unverändert `6e553fcb82b437ce0be487233dd35f41958bade6` |
| Commits | `b608c80150269449887ce5d6134444c67d08015c` (Baum `7d5a7906…`: Vertrag, Prüfer, PSL-Doku; daraus wurde getestet), darauf der Doku-Commit mit dieser Übergabe und den Nachweisen (ändert keinen Code) |
| Testbau | `node tools/build.js --test --test-firefox`; Baumhash `dist/test` `e337c0c871fc3dd10dc6bfd75b6b579cde21f78b359df757980cf2687964941b` (`ergebnisse/regression/build-test-baumhash.txt`) |
| Umgebung | Linux, Chrome for Testing 158 (`/opt/pw-browsers/chromium`), xvfb, **eigener Netz-Namespace nur mit Loopback** (`ergebnisse/werkzeuge/ns.sh`), synthetische Cookies, HTTP-Basic und Hosts |

**Keine Freigabe.** H1 ist nicht freigegeben. Alle Gates und Sperren bleiben geschlossen: H2/H3, DASH-Zulassung, P0-C, P1, Gates 2–4, Firefox und alle Plattformen. Berechtigungen, Manifeste, Kanal, Wire-Vertrag, Signierung und Helper sind unverändert. Es gibt keinen PR, keinen Merge und kein Release.

## 1. Architekturentscheidung: Sitzungsauftrag ablehnen statt anonym ersetzen

Umgesetzt ist die Produktentscheidung: *Ist eine Sitzung ausdrücklich angefordert und ihre Sicherheitsgrenze nicht zuverlässig darstellbar, lehnt Kadri den Auftrag vor dem ersten Netzabruf ab.*

Jede Anfrage am Port `kadri-xhr` wird **vor Regeländerung und Abruf** eingestuft:

| Einstufung | Bedingung | Verhalten |
|---|---|---|
| **Sitzungsauftrag** | Zweck mit Sitzungsvertrag (`SESSION_PURPOSES`), `anonymous === false` und Ziel auf der PSL-Site des Dokuments | Läuft vollständig **mit** Sitzung innerhalb der Grenze, sonst **Ablehnung vor dem ersten Abruf** (`sessionRefusal`). Es gibt keinen anonymen Ersatz und keinen Wiederholungsversuch. Eine begonnene Sitzung bleibt durch die DNR-Sperrgrenze 82–85 (A2-1) begrenzt. |
| **anonym** | `anonymous === true`, Zweck ohne Sitzungsvertrag (leer oder unbekannt) oder Ziel einer fremden Site | Bisheriger, eingeschränkter anonymer Vertrag (`credentials: 'omit'`, Netzschutz unverändert). Bei fremder Site lehnen Zwecke mit `'refuse'` (Typprobe, Diagnose C) weiterhin ab. |
| **unklar** | `anonymous` nicht boolesch bei einem Zweck mit Sitzungsvertrag | Ablehnung „Sitzungswunsch unklar“, damit fehlende oder fremde Felder keine Berechtigung schaffen |

Ablehnungsgründe (`chrome/background.js`, `sessionRefusal`):

- Dokument unbekannt oder kein http(s);
- **Sitzungsgrenze nicht darstellbar**: Dokument direkt auf einer öffentlichen Endung (`github.io`, `s3.amazonaws.com`) oder unter eigener `*.site`-Regel;
- Zugangsdaten in der Adresse;
- anderes Schema;
- Ziel außerhalb der Sitzungsgrenze (eingebetteter fremder Teilbaum oder einer der 165 Platzhalterknoten innerhalb einer Site, z. B. `compute.amazonaws.com`);
- kein aktives Hauptdokument mit vollständigen, stimmigen Absenderangaben (iframe, opak, Dokumentkennung, Lifecycle).

Die bestehenden strengeren Grenzen bleiben unverändert: `guard`, `typeProbeRefusal`, `firstPartyContext`, Dokumentkennung, `headerGate`, Regeln 80–85 und Firefox-Sperre.

**UI-Rückmeldung** (`src/080-helper-app.js`, `sessionRefusalText`; nie mit Adresse):

- „nicht zulässig (Anmeldegrenze dieser Seite nicht darstellbar – kein Abruf)“
- „nicht zulässig (Ziel außerhalb der Anmeldegrenze – kein Abruf)“
- „nicht zulässig (in diesem Kontext – kein Abruf)“

Diese Texte erscheinen in der Diagnose (`hdlDiagErr`), bei der Endadressprüfung (`finalUrlGM`) und beim Download (`src/090-oeffnen-download.js`). Beim Download kommt nach einer Sitzungsablehnung nur der Hinweis „Download nicht zulässig (…)“; der frühere Ersatzabruf über die Seite entfällt.

**N-H1-8:** Scheitert das Zurücksetzen der Schutzregeln nach dem Abruf, meldet der Hintergrund „Schutzregeln konnten nicht zurückgesetzt werden“ und verwirft das Ergebnis. Die UI zeigt „Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)“; früher erschien das als Netzwerkfehler.

**Bewusst hingenommene Funktionseinbußen.** Es gibt keine neuen Berechtigungen. Folgende Sitzungsaufträge werden jetzt abgelehnt; vorher liefen sie anonym:

- von Dokumenten auf öffentlichen Endungen und `*.site`-Sites, auch zum eigenen Host;
- zu Platzhalterknoten innerhalb einer Site;
- aus iframes und opaken Dokumenten, auch an dieselbe Site; das betrifft u. a. die Player-Auflösung im Relaisfall;
- bei http↔https innerhalb derselben Site;
- in **Firefox alle**, weil dort `documentLifecycle` fehlt (Firefox bleibt gesperrt).

Wer anonym laden will, muss es ausdrücklich verlangen (`anonymous: true`).

## 2. Zuordnung zu den offenen Punkten des Audits `5d4ddac`

| Auditpunkt | Stand | Nachweis |
|---|---|---|
| 1 Vertrag (anonyme Fremdabrufe bei Dokumenten auf Endungen, g1/g1b rot) | **umgesetzt**: Ablehnung vor dem ersten Abruf | §3.1. Originalprüfer g1/g1b am Endstand: **0 Anfragen an Start und Ziel**, Ablehnung „Sitzungsgrenze nicht darstellbar“. Die früheren FAIL werden zu **INVALID**, weil die Voraussetzung „erster Schritt mit Sitzung“ entfällt; nicht umetikettiert, siehe §3.1. g7 (Produkt-UI) unverändert 8/8. |
| 2 N-H1-9 Relaisstabilität | **erbracht** | Vorab festgelegte Reihe N=10: 10/10 gültige Positiv- und 10/10 gültige Negativkontrollen, jeder Versuch protokolliert (§3.2) |
| 2 N-H1-5 BFCache mit Zwischenabruf | **teilweise**: Zwischenabruf der Seite selbst erbracht; mit Zwischenabruf über Kadri **nicht messbar** | §3.3. Jede DNR-Regeländerung leert in Chrome 158 den BFCache (`CacheFlushed`, auch ohne Abruf); diese Fälle sind INVALID, kein Bestehen |
| N-H1-8 DNR-Resetfehler über die UI | **erbracht** | §3.3, echter Helper-Harness, 8/8 |
| 3 Weiterentwicklung unter Auflagen, alte DASH- und Vorschaufehler | Backlog (§6), nicht angefasst | — |
| 4 PSL als Freigabeabhängigkeit | **dokumentiert**; Prüfung und Kennzahlenwerkzeug neu; Daten unverändert | `docs/PSL-FREIGABEABHAENGIGKEIT.md`, `tests/psl_release_check.js`, `tools/psl-stats.js` |
| Zahl „842“ | **zurückgezogen**: 155 Sites und 1 168 minimale Teilbäume (deckt sich mit dem Audit) | Korrekturvermerk in `H1-INTEGRATED-HARDENING.md` §1 |

## 3. Ausgeführte Prüfungen am Endstand

Alle Läufe fanden am Arbeitsbaum des Endstands statt (Baumhash oben). Die Protokolle liegen in `docs/handoffs/h1-finalization/ergebnisse/`, bereinigt: Pfade ersetzt durch `<repo>` und `<scratch>`. Historische Zahlen gelten hier nicht als neue PASS-Ergebnisse.

### 3.1 Vertrag

| Prüfung | Ergebnis | Gegenprobe / Kontrolle |
|---|---|---|
| `h1n_bridge_boundary_check.js` (Modell, Chrome) | **330/330** | Vertragsmatrix: 6 Zwecke × 13 Fälle, unklare Varianten, alle 165 Platzhalterknoten, Rücksetzfehler-Injektion; Positivkontrolle Sitzung, ausdrücklich anonym je Fall |
| dto. Firefox | **20/20** | — |
| `test_h1p_psl_boundary_ext.py` (Chrome, DNR) | **143/143** | Ablehnung je Zweck mit Netzbeobachtung (0 Anfragen) und ausdrücklich anonymer Kontrolle |
| `test_h1n_redirect_boundary_ext.py` | **298/298**, IPv6 „NICHT GEMESSEN“ (quittiert mit `H1N_ACCEPT_NO_IPV6=1`, nie als PASS) | Kontextmatrix N4: abgelehnt plus ausdrücklich anonyme Ketten |
| `test_h1_cookie_context_ext.py` | **107/107** | UI-Fall iframe: Untertitel und „Hier speichern“ erreichen die Brücke, werden abgelehnt, **0 Serveranfragen** (auch kein Ersatzabruf), Hinweis sichtbar |
| `type_probe_bridge_check.js`, `h1_bridge_context_check.js`, `header_context_check.js`, `h1p_psl_boundary_check.js` | 57/57, 209/209, PASS, 18/18 | — |
| Originalprüfer g1 / g1b / g7 aus `eb50d21` (unverändert) | g1: 30 OK, 0 FAIL, **2 INVALID**; g1b: 27 OK, 0 FAIL, **3 INVALID**; g7: 8/8 | siehe unten |

**Genauer Vertragsunterschied zu den Originalresultaten.** Diese bleiben als historischer Nachweis in `docs/handoffs/h1-integrated-hardening/ergebnisse/g1-fix.txt` und `g1b-fix.txt` erhalten.

| Fall (Dokument direkt auf öffentlicher Endung) | Original @ `2068173` | Endstand |
|---|---|---|
| g1 `s3.amazonaws.com → evil.s3…`, `github.io → x.github.io` | je 2 FAIL: anonymer Start und Zielabruf, 200 mit Inhalt beim Aufrufer | je **INVALID** „erster Schritt nicht mit Sitzung gesendet“; Schritt 1 = [], Schritt 2 = [], Antwort „nicht erlaubt: Sitzungsgrenze nicht darstellbar“ |
| g1b `s3.amazonaws.com` Pfad-Bucket, Untertitel und Player-Auflösung | je 2 FAIL (Ziel erreicht, 401) + 1 OK (ohne Anmeldung) | je **INVALID** „erster Schritt fehlt“; 0 Anfragen, gleiche Ablehnung |
| g1b dto., Diagnose | INVALID (Kontextverweigerung) | INVALID, jetzt Grund „Sitzungsgrenze nicht darstellbar“ |

Die Originalprüfer setzen einen gesendeten ersten Schritt voraus. Der neue Vertrag lehnt vorher ab, deshalb bestehen sie nicht und werden auch nicht als PASS gezählt. Die Ablehnung selbst belegen die angepassten eigenen Prüfer, jeweils mit Positivkontrolle.

Dieselben Prüfer mit den **alten Erwartungen** gegen den neuen Code (`ergebnisse/vertrag/*-alte-erwartungen-neuer-vertrag.txt`) zeigen nur Vertragsunterschiede:

- h1p: 69/83, 14 FAIL (anonymer Ablauf erwartet, jetzt Ablehnung; Diagnosetext);
- h1n: 266/282, 16 FAIL (N4 anonym erwartet);
- Cookie: 77/78, 1 FAIL, 2 INVALID (iframe-UI-Pfad).

**Gegenproben (Mutationen, je Wegwerfkopie, genau eine Ersetzung).** Protokolle: `ergebnisse/gegenproben/`.

| Mutation | erkannt durch |
|---|---|
| C1 alter anonymer Ersatz (beide Ablehnungszeilen entfernt) | h1n 81 FAIL, type_probe 2 FAIL |
| C2 Prüfung „Grenze darstellbar“ entfernt | h1n 36 FAIL (Ablehnung bleibt über die Zielgrenze; erkannt am exakten Grund) |
| C3 unklarer Wunsch für `'anon'`-Zwecke wieder anonym | h1n 22 FAIL |
| C4 Zielgrenze (Platzhalterknoten, Teilbäume) entfernt | h1n 15 FAIL, h1p 2 FAIL |
| C5 Rücksetzfehler wieder roh weitergereicht | h1n 1 FAIL |
| C6 UI-Zuordnung der Ablehnungstexte entfernt | h1n 9 FAIL |
| C8 Download: Ablehnungszweig entfernt (Ersatzabruf über die Seite) | Browser `test_h1_cookie_context_ext`: 2 FAIL (1 Serveranfrage, Hinweis fehlt) |
| PSL-Liste verändert (eine Regel entfernt) | `psl_release_check.js` 3 FAIL |

### 3.2 N-H1-9 Relais

`tests/h1_relay_series.py` ist vorab festgelegt:

- N=10, frisches Profil je Durchgang, abwechselnde Reihenfolge;
- jeder Versuch mit Bereitschaftsstufen (Frame, Video, Knopf), Tippnachweis und Ergebnis protokolliert;
- **Positivkontrolle** gültig, wenn sich nach echtem Tipp der Player öffnet;
- **Negativkontrolle** (Prüffall: Video ohne CORS im eingebetteten Fenster) nur gültig, wenn Kadris eigene Seitenprobe nach dem Tipp nachweislich lief, und bestanden nur ohne angemeldete Probe;
- **keine Wartezeitverlängerung**: Die frühere INVALID-Ursache (Knopf, Frame und Video nicht unterschieden) ist durch stufengenaue Bereitschaftsprüfung ersetzt.

**Ergebnis (`relais/relay-reihe2-nachweis.txt`):** 20 Versuche, 10 OK positiv, 10 OK negativ, 0 FAIL, 0 INVALID; 21/21; Exitcode 0. Im Positivfall lehnt der neue Vertrag die Player-Auflösung aus dem iframe vor dem Abruf ab („keine Sitzung in diesem Kontext“). Das war erwartet, der Player öffnet trotzdem. `test_h1_trusted_tap_ext.py` zusätzlich 10/10.

### 3.3 N-H1-5 BFCache und N-H1-8 Resetfehler

`tests/test_h1f_bfcache_ext.py` nutzt einen eigenen Server ohne `no-store`. Playwrights `--disable-back-forward-cache` ist entfernt, `go_back(wait_until='commit')`. Die Wiederherstellung wird per CDP `Page.backForwardCacheNotUsed` und documentId-Vergleich festgestellt (nur im Speicher). 5 Szenarien × 3 Läufe: **45/45 OK, 9 INVALID**, Exitcode 2, **kein Gesamt-PASS**.

| Szenario | BFCache | Ergebnis |
|---|---|---|
| K ohne Zwischenabruf | 3× wiederhergestellt | gleiche Dokumentkennung, Sitzungsauftrag danach mit Sitzung |
| P Zwischenabruf der Seite selbst | 3× wiederhergestellt | dto. |
| S Zwischenabruf Sitzungsauftrag über Kadri | 3× `CacheFlushed` | Rückkehr ist neues Dokument (neue Kennung): **INVALID** für Wiederherstellung |
| N Zwischenabruf ausdrücklich anonym über Kadri | 3× `CacheFlushed` | **INVALID** |
| R nur Regeländerung der Erweiterung, kein Abruf | 3× `CacheFlushed` | **INVALID**; zeigt die Ursache: jede DNR-Sitzungsregeländerung leert den Cache |

Folgerung: Eine Wiederherstellung nach einem Kadri-Zwischenabruf kommt in Chrome 158 nicht vor und ist deshalb **nicht geprüft**. Das ist kein bestandener Wiederherstellungstest. Für andere Browserversionen bleibt die Dokumentkennungsprüfung die Schutzlinie.

`tests/test_h1f_diag_reset_ext.py` (echter Helper-Harness, eine Rücksetzung im Service Worker injiziert fehlschlagend): **8/8**.

- Kontrolle: A und B HTTP 200.
- Injiziert: A zeigt „Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)“, B HTTP 200, keine Cookies, keine Adresse.
- Am Ende keine temporären Regeln.

### 3.4 Gezielte Regression nach dem tatsächlichen Diff

Der Diff betrifft den Port-Handler und alle Brückenzwecke, `hdlDiagErr`, `finalUrlGM` und `directDownload`. Die Auswahl umfasst deshalb alle Programme mit Brückenzugriff, Diagnose, Download und H1. Der Lauf ging durchgehend mit fester Liste (`werkzeuge/reg3.sh`). Zusammenfassung: `ergebnisse/regression/browser/ZUSAMMENFASSUNG.txt`.

- **30 von 32 Programmen mit Exitcode 0**:
  - abort 12, attack 8, basic 7, guard 61, dnr_scope 15, dl_sheet 41;
  - direct_dl 87, dash_dl 29, helper 18, hls 24, mp4 143;
  - p0a_auth_dnr 4, nogo 19, prod 7, probe_binding 9, type_probe 22, type_probe_ext 35, redirect_provenance 20, nocors_extension 2;
  - p0b_m9 27, scheduling 10, worker_restart 8;
  - diag_prod 13, diag_privacy 49, h1n_redirect_ui 25;
  - cookie_context 107, trusted_tap 10, h1p 143, h1n 298, diag_reset 8.
- `test_h1f_bfcache_ext` mit Exitcode 2 (9 INVALID wie in §3.3).
- `test_redirect` **22/25**, dieselben drei FAIL-Namen wie am Ausgangsstand (Backlog).
- **Node:** alle 37 `tests/*_check.js` mit Exitcode 0 (`ergebnisse/regression/node/ZUSAMMENFASSUNG.txt`); dazu `guard_check` Firefox 17/17, `ff_net_check` 19/19, `psl_release_check` 9/9 und `confidential_names_check` PASS.

## 4. Abgebrochene und ungültige Läufe (vollständig)

1. **BFCache Lauf 1** (`bfcache/bfc1-abgebrochen-go_back-load.txt`): abgebrochen, weil `go_back` auf `load` wartete. Bei einer BFCache-Rückkehr kommt kein `load`. Ergebnis: 23 OK, 10 INVALID, nicht gewertet. Korrektur: `wait_until='commit'`.
2. **Relais-Probelauf** N=1 (`relais/relay-probelauf-N1-kein-nachweis.txt`): nur Prüfung der Mechanik, kein Nachweis.
3. **Relais-Reihe 1** (`relais/relay-reihe1-exitvertrag-verfehlt.txt`): 20 Versuche alle OK, aber das Programm rief `done()` nicht auf. Nach dem Exitcode-Vertrag (`tests/common.py`) endete der Lauf „UNVOLLSTÄNDIG“ mit Exitcode 3 und zählt **nicht**. Das Programm ist korrigiert; der Nachweis ist Reihe 2.
4. **Erster Versuch der Gegenprobe C8**: Die Kopie scheiterte (`rsync` fehlt). Der Prüfer lief gegen einen nicht vorhandenen Erweiterungspfad (Exitcode 1); nicht gewertet und überschrieben. Der zweite Versuch mit gebauter Mutante ist gewertet.
5. **BFCache S/N/R**: 9 INVALID je Lauf, by design (§3.3).
6. **IPv6** in `test_h1n_redirect_boundary_ext`: In dieser Umgebung gibt es kein IPv6. Ein Lauf mit alten Erwartungen ergab INVALID, der Endlauf „NICHT GEMESSEN“ (quittiert).
7. **g1/g1b**: 2 bzw. 3 INVALID wegen der entfallenen Voraussetzung (§3.1).
8. **Entwicklungsläufe** während der Anpassung (Absturz von `test_h1p_psl_boundary_ext` wegen fehlendem Parameter `reason`, falsch eingeordnete Testhosts `os.hedmark.no` und `s3.amazonaws.com` statt Platzhalterknoten): korrigiert und nicht gewertet. Gewertet sind nur die Endläufe in §3.

## 5. Fehlende Pflichtnachweise (ausdrücklich)

- **N-H1-5 Wiederherstellung nach Kadri-Zwischenabruf: FEHLT.** Sie ist in Chrome 158 nicht herstellbar, weil jede DNR-Änderung den Cache leert. Der Nachweis ist entweder auszunehmen oder in einer Browserversion ohne dieses Verhalten nachzuholen.
- **Vollständige Mutationsreihen** `tests/h1_mutation_check.py` und `tests/h1n_mutation_check.py` am Endstand: **NICHT AUSGEFÜHRT**.
  - Portiert sind die Texte von S1, S2, H1-U1, H1N-DIAG und H1N-STALE; ihre einmalige Anwendbarkeit ist geprüft.
  - H1-G2 und H1-R1 waren schon bei `2068173` nicht mehr anwendbar (Backlog).
  - Ausgeführt sind nur die gezielten Vertragsmutationen in §3.1.
- **PSL-Upstream-Stand: nicht belegt.** Die Datei hat keine Versionskennung, und von hier ist kein Zugriff auf publicsuffix.org möglich.
- Ausgeschlossen bleiben andere Browserversionen, Firefox-Laufzeit, Android und physische Geräte, allgemeines IPv6, NTLM/Negotiate und Proxy-Authentifizierung.

## 6. Restrisiken, Backlog, Empfehlung

**Restrisiken**

- PSL-Aktualität: Beide Schutzlinien (Einstufung und DNR) teilen die gebündelte Liste. Eine darin fehlende neue Mandantengrenze entgeht beiden.
- `sessionRefusal` und `sessionAllowed` werten dieselben Regeln aus; die doppelte Prüfung ist **keine** unabhängige zweite Implementierung.
- Funktionseinbußen (§1) können Nutzer treffen, die bisher anonym ein Ergebnis bekamen. Die UI nennt den Grund, bietet aber keinen anonymen Weg an.
- Build-Lock-Restpunkte aus A2-4 (Audit) bleiben ein Release-Risiko.

**Backlog (bekannt, nicht angefasst)**

- `test_redirect` 22/25. Korrigierte Ursache laut Audit: Der Prelude bildet ein fehlendes Feld auf `false` ab; ohne Zweck bleibt die Anfrage anonym; der Hintergrund entfernt eigene Authorization-Header; die alte Kontrolle ohne Regel 80 ist kein gültiger Anmeldenachweis.
- `test_dash_wrong_video` (`diagVideo` fehlt im Prüfaufbau).
- `test_dash_msg` 20/23 und `test_fbown` 11/13 (alte DASH- und Vorschaufehler).
- `media_fixture_match.py` mit FFmpeg 7.1.5.
- IPv6-Messung.
- Mutationstexte H1-G2 und H1-R1 veraltet.

**Empfehlung.** Den Vertrag in dieser Form unabhängig abnehmen: g1/g1b neu mit der Erwartung „0 Anfragen, Ablehnung“, also ein angepasster Auditprüfer statt umgewerteter Originale. Die vollständigen Mutationsreihen nachholen. N-H1-5 mit Zwischenabruf über Kadri formal aus dem H1-Nachweis nehmen oder auf eine weitere Browserversion verschieben. Vor dem Release die PSL nach `docs/PSL-FREIGABEABHAENGIGKEIT.md` erneuern und belegen.

## 7. Reproduktion

```
node tools/build.js --test --test-firefox
node tests/h1n_bridge_boundary_check.js chrome/background.js
node tests/psl_release_check.js
KADRI_EXT=$PWD/dist/test HELPER_HOST_DIR=<helperbau> H1N_ACCEPT_NO_IPV6=1 <ns.sh> bash <reg3.sh> $PWD <ausgabe>
(cd tests && KADRI_EXT=$PWD/../dist/test <ns.sh> python3 -u h1_relay_series.py)
python3 docs/handoffs/h1-finalization/ergebnisse/gegenproben/mut_vertrag.py   # Pfade im Kopf anpassen
```
