# Kadri · H1-Vertragsabschluss (Audit `619d387`)

| | |
|---|---|
| Branch | `dev/h1-contract-closure` |
| Basis | `f5616285dff023d75cb2e1c36354d4379c5c63ec` (Baum `0354f192…`), geprüft im Audit `619d387` (`audit/h1-finalization-review`, **nicht** gemergt) |
| Getesteter Commit | `f610c721bf263e1634e3f423816fd57225f4fc8b` (Baum `1d845a8e…`): Code, Prüfer, Bau. Darauf folgt ein Doku-Commit mit diesem Bericht, den Nachweisen, den Gegenprüfern und einem Absatz in `docs/PSL-FREIGABEABHAENGIGKEIT.md`; er ändert keinen Code. |
| Bau | `node tools/build.js --test --test-firefox` aus dem Commit ergibt byteweise den getesteten Stand: `dist/{test,chrome,firefox,test-firefox}` ohne Metadaten/ZIP `c0475f4c…`, `dist/test` allein `879fcae6…`. `dist/test/background.js` = `dist/chrome/background.js`. |
| Umgebung | Linux, Chrome for Testing 158 (Playwright), isoliertes Netz (nur Loopback), Testprofile, ausschließlich synthetische Daten und lokale Testdomains |

**Kein Selbstfreigabe-Urteil.** Dieser Bericht beschreibt Umsetzung und Messungen. Ob H1 damit abgeschlossen ist, entscheidet die unabhängige Abnahme des Deltas. H2/H3, P0-C, P1, DASH-Zulassung, Gates 2–4 sowie alle Plattform- und Freigabesperren bleiben geschlossen.

Kennzeichnung: **gemessen** = von einem Prüfer mit Exitcode beim Server, im Browser oder im Modell festgestellt (Nachweis verlinkt). **Schluss** = aus Code und Messungen abgeleitet, nicht eigens gemessen.

---

## 1. Architekturentscheidung

Ein einziger, einfacher Vertrag von der Aufrufstelle bis zur Fehlerbehandlung:

| Ebene | Regel |
|---|---|
| **Bedeutung des Wunsches** | `anonymous === true`: anonymer Vertrag wie bisher (ohne Cookies/Authorization, Weiterleitungen nach bisherigen Regeln). `anonymous === false`: **Sitzungswunsch** – Sitzung im zulässigen Kontext oder **Ablehnung vor dem ersten Abruf**. Jeder andere Wert (fehlt, `null`, `0`, `1`, `"false"`, `"true"`, Objekt): **unklar → Ablehnung** „Sitzungswunsch unklar“. Kein Wert wird gedeutet oder ersetzt. |
| **Aufrufstelle** (Inhaltsskript) | Jeder Produktaufrufer setzt den Wunsch ausdrücklich: `anonymous: !ownSite(u)` (Untertitel, Player-Auflösung, Anhangsprobe, Browser-Download; Diagnose A/B `true`, C `false` nur nach Bestätigung; Helfer-Abruf intern boolesch). `ownSite` nutzt dieselbe PSL wie der Hintergrund (s. u.). |
| **Brücke** (Prelude Chrome/Firefox) | Reicht den Wunsch unverändert weiter: Boolean bleibt Boolean, alles andere wird `null` (unklar). Kein `!!`. Fehlerart des Hintergrunds geht unverändert als `r.kadriError` an den Aufrufer; Verbindung getrennt/nicht herstellbar/Senden gescheitert → `protection` (Ausgang unbekannt). |
| **Netzentscheidung** (Hintergrund, Port-Handler) | Wunsch wird **vor** `guard` erfasst (`const wish = m.anonymous`); `guard` verändert ihn nicht mehr (früher: `m.anonymous = true` für fremde Sites). Dann `sessionContractRefusal(m, wish, sender)`: unklar → „Sitzungswunsch unklar“; `true` → kein Sitzungsvertrag nötig; `false` → Zweck muss in `SESSION_PURPOSES` sein („Zweck ohne Sitzungsvertrag“), Ziel auf der PSL-Site des Dokuments („Ziel außerhalb der Sitzungsgrenze (andere Site)“), danach die bestehenden Kontextregeln (`sessionRefusal`: Erstkontext, documentId, BFCache, darstellbare Grenze, Schema, Zugangsdaten …). Erst danach wird `m.anonymous = !session` gesetzt. Jede Ablehnung: null Anfragen, keine Regeländerung. |
| **Besitz der Site-Entscheidung** | Eine Quelle: `vendor/psl.js`. Der Hintergrund lädt sie (`importScripts`), das Inhaltsskript enthält sie byteweise (`tools/build.js pslInline`, verzögert ausgewertet). Der Aufrufer **wünscht**, der Hintergrund **entscheidet** – ein Auseinanderlaufen führt zur Ablehnung, nie zu stillem anonymem Ersatz. |
| **Fehlerbehandlung** | Stabile Fehlerarten am Fehler selbst: `session` (Sitzungsvertrag), `guard` (Netzschutz), `protection` (Schutzregeln fehlen/unbestätigt/nicht zurückgesetzt, jeder Fehler in der Regelphase vor dem Abruf, Ausgang unbekannt), `boundary` (Weiterleitung/Endadresse gesperrt), `network`, `timeout`, `aborted`. Die Oberfläche bildet Texte aus der Fehlerart (`kadriErrKind`, Textzuordnung nur als Rückfall). |
| **Kein Ersatzweg** | „Hier speichern“ (`directDownload`): Mit Kadri-Brücke endet **jeder** Fehler (Ablehnung, Netzschutz, Schutzfehler, gesperrte Weiterleitung, Netzwerk, Zeit, unbekannter Ausgang, Wurf beim Senden) und jede HTTP-Fehler- oder Kleinstantwort ohne zweiten Netzweg – kein Seitenabruf mit `credentials: 'include'`, kein anonymer Wiederholungsversuch. Der Seitenweg bleibt nur ohne Brücke (Userscript-Manager ohne GM-Anfragen), dort ist er der einzige Weg. |

Begründung der Einfachheit: Eine Wunschsemantik, eine Site-Quelle, eine Fehlerartliste. Neue Funktion, Berechtigung, Host-Zugriff oder Netzgrenze kommt nicht hinzu. Manifest, Helper, Wire-Protokoll, Signierung und Release-Gates sind unverändert (Diff §2).

Firefox: Der Hintergrund setzt denselben Vertrag um, lehnt Sitzungswünsche aber weiterhin immer ab (kein `documentLifecycle`; unverändert seit H1-Abschluss).

## 2. Tatsächlicher Diff (`f5616285..f610c72`)

Produkt und Bau (9 Dateien, +210/−124):

| Datei | Änderung |
|---|---|
| `chrome/background.js` | `guard` ohne Mutation des Wunsches; `SESSION_PURPOSES` als Set; neu `sessionContractRefusal(m, wish, sender)`; `sessionAllowed(m, wish, sender)`; Port-Handler erfasst `wish` vor `guard`; `typeProbeRefusal` prüft `anonymous !== false`; jede Fehlermeldung mit `code`; Rücksetzfehler trägt `kadriCode: 'protection'` am Fehler (ein zweiter, gelingender Rücksetzversuch im `catch` machte sonst `network` daraus); Kennzeichen `sent`: Fehler vor dem Abruf → `protection`. |
| `firefox/background.js` | Derselbe Vertrag (ohne `sessionRefusal`, Sitzung bleibt gesperrt); Fehlerarten; `sent`. |
| `chrome/prelude.js`, `firefox/prelude.js` | Wunsch unverändert/`null`; `fail(kind, msg, code)` setzt `r.kadriError`. |
| `src/070-extern-ytdlnis.js` | `baseDomain` delegiert an `pslBase`, wenn vorhanden (Kadri); Heuristik nur noch fürs Userscript; neu `ownSite(u)`. |
| `src/080-helper-app.js` | `kadriErrKind`, `kadriErrText`, `sessionRefusalText(r)`, `protectionErrText(r)`, `hdlDiagErr(r)` nach Fehlerart; Diagnose-`sameSite` = `ownSite`; Player-Auflösung sendet `anonymous: !ownSite(u)` (fehlte). |
| `src/090-oeffnen-download.js` | Anhangsprobe und Download mit `anonymous: !ownSite(u)`; `directDownload` ohne Ersatzabruf über die Seite, `refused(r)` mit wahrheitsgemäßem Hinweis. |
| `src/210-player-untertitel.js` | `const anon = !ownSite(u)`. |
| `tools/build.js` | `pslInline()` bettet `vendor/psl.js` in jedes Inhaltsskript ein (`content.js` 852 832 → 1 011 456 Byte); Testbrücke (nur Testfassung) reicht `code` mit zurück. |

Prüfer (20 Dateien), neu `tests/test_h1c_download_contract_ext.py`. Wichtig für die Bewertung: Erwartungen wurden **nur** dort umgestellt, wo der alte Vertrag den Befund enthielt (Ablehnung statt stiller anonymer Ausführung), und jeweils um eine ausdrücklich anonyme Gegenprobe ergänzt. Brückenhelfer der älteren Prüfer senden jetzt ausdrücklich, was bisher implizit wirkte: ohne Zweck `anonymous: true` (bisher still anonym), mit Zweck `false` (bisher implizit `false`).

| Prüfer | Art der Änderung |
|---|---|
| `guard_check`, `h1_bridge_context_check`, `h1p_psl_boundary_check`, `ff_net_check`, `type_probe_bridge_check`, `header_context_check`, `player_priority_check`, `download_diag_check` | Wunsch ausdrücklich; fremde Site/leerer Zweck bei `false` → Ablehnung + anonyme Gegenprobe; Typprobe ohne Wunsch → „Sitzungswunsch unklar“ |
| `h1n_bridge_boundary_check` | wie oben; neu: Fehlerart-Zuordnung (`kadriErrKind` u. a. echt extrahiert), Rücksetzfehler genau einmal, Regelphasenfehler = `protection`, Prelude-Vertrag der eigenen Plattform (9 Wunsch-Eingaben, 6 Fehlerarten, Zeitüberschreitung, ohne Fehlerart, Trennung) |
| `psl_release_check` | neu: `dist/*/content.js` enthält `vendor/psl.js` byteweise genau einmal |
| `test_h1_cookie_context_ext` | Sitzungswunsch ausdrücklich; Zweck ohne Vertrag → Ablehnung + anonym; neu: unklare Eingaben (fehlt, `"false"`, `0`, `null`) im echten Prelude; Tabwechsel B→A mit Sitzungswunsch → Ablehnung + anonym |
| `test_h1n_redirect_boundary_ext` | `send()` ohne Angabe = `false`; Fall „Ziel fremde Site (automatisch anonym)“ → Ablehnung „andere Site“ + ausdrücklich anonyme Kette |
| `test_abort`, `test_dnr_scope`, `test_redirect`, `test_scheduling`, `test_worker_restart`, `mess_validation`, `privacy_browser`, `firefox_dnr_scope` | Brückenhelfer: `anonymous: !o.kadriPurpose` (bzw. fest `true`/`false`) – bisheriges wirksames Verhalten, jetzt ausdrücklich |
| **neu** `test_h1c_download_contract_ext.py` | echter Browsernachweis „Hier speichern“ (§3.2) |

Nicht geändert: `manifest.json` (beide), Helper, Wire-Protokoll, Signierung, Release-Gates, Regeln/Prioritäten der DNR-Grundstellung.

## 3. Testergebnisse (gemessen)

### 3.1 Zuordnung zu den Befunden aus `619d387`

| Befund | Status | Nachweis (gemessen) |
|---|---|---|
| **#1a** `guard` setzt `anonymous = true` vor der Ablehnungsprüfung; fünf Zwecke liefen an fremder Site anonym | geschlossen | Sollmatrix im Browser (§3.3): je Zweck fremde Site + `false` → „andere Site“, Fehlerart `session`, **0 Anfragen**; `true` → anonym mit Antwort. Am alten Stand dieselbe Matrix: 5 Zwecke anonym ausgeführt. Mutation V1 (Fehler wiederhergestellt) erkannt. |
| **#1b** Inhaltsskript-Heuristik ≠ Hintergrund-PSL (a.eu.org/b.eu.org) | geschlossen | „Hier speichern“ a.eu.org → b.eu.org über die echte UI: Aufrufer wünscht anonym, 1 Anfrage ohne Cookies (Cookie `euck` am Ziel nicht gesendet), gespeichert (§3.2 Fall 3). Mutation D4/B-heuristic (Heuristik zurück) → Ablehnung „andere Site“, Fall 3 FAIL. Modell: 7 Paare inkl. Gegenrichtung `www.abc.de`/`cdn.abc.de`. |
| **#1c** Leerer/unbekannter Zweck mit `false` lief anonym | geschlossen | Browser-Sollmatrix: Zweck `unknown`/leer, eigene und fremde Site → „Zweck ohne Sitzungsvertrag“, 0 Anfragen; `true` → anonym. Cookie-Kontext-Prüfer: Zwecke `""`/`irgendwas` in 2 Erstkontexten → Ablehnung + anonym. Mutation V4 erkannt. |
| **#1d** Prelude `!!o.anonymous`; Player-Auflösung ohne Feld | geschlossen | Browser-Sollmatrix: fehlt, `0`, `1`, `"false"`, `"true"` → „Sitzungswunsch unklar“, 0 Anfragen; `false` → Sitzung, `true` → anonym. Modell: Prelude Chrome und Firefox je 9 Eingaben. `player_priority_check`: Player-Auflösung sendet `anonymous: true` an fremdes Ziel. Mutationen P1, P2, D5 erkannt. |
| **#2** Zweiter Abruf nach Schutzfehlern („Hier speichern“) | geschlossen | Echter Browser (§3.2): Schutzfehler vor dem Abruf → **0** Anfragen; Rücksetzfehler → genau **1** (die geschützte), Ergebnis verworfen; gesperrte Weiterleitung → Start 1, Ziel 0; je kein Seitenabruf (`page = 0`), wahrheitsgemäßer Hinweis, kein Download. Am alten Stand: Seitenabruf mit Cookies in allen drei Fällen. Modell: 19 Fehlerfälle + HTTP-Fehler + Wurf → 0 Seitenabrufe. Mutationen D1–D3 erkannt. |
| Fehlerarten bis zur Oberfläche | umgesetzt | Hintergrund → Prelude → `r.kadriError` → Hinweis im Browser für `session`, `protection` (zwei Varianten), `boundary` gemessen (§3.2). Zwei eigene Fehler dabei gefunden und behoben (§6.2). Mutationen P3, E1, E2, D6 erkannt. |

### 3.2 Echter Browsernachweis „Hier speichern“ (`tests/test_h1c_download_contract_ext.py`)

Bedienung über die echte Oberfläche (echter Tipp auf den Kadri-Knopf, Player, ⬇, „Hier speichern“), echter Service Worker, echte HTTPS-Server, Cookies `lax`/`strict`/`nonesec` auf `.kadri-a.test`, `bck` auf `.kadri-b.test`, `euck` auf `b.eu.org`. Zähler beim Server **ohne Range** (Wiedergabe fragt mit Range): `start` = geladene Adresse, `target` = Weiterleitungsziel, `page` = davon mit Origin der Seite (= Ersatzabruf). Fehler im Service Worker der Testfassung gezielt eingespeist (Ersatz von `updateSessionRules` zur Laufzeit, nur im Prüfprofil). Endlauf **19/19, Exit 0** ([lauf2-endstand](h1-contract-closure/ergebnisse/hier-speichern/lauf2-endstand.txt)); in der Regression erneut 19/19.

| Fall | start | target | page | Download | Hinweis (letzter) | Antwort des Hintergrunds |
|---|---|---|---|---|---|---|
| 1 Sitzung, Datei cdn.A | 1, Cookies lax/nonesec/strict | – | 0 | 1 | „Gespeichert in Downloads: …“ | head, done |
| 2 anonym, Datei cdn.B | 1, keine Cookies | – | 0 | 1 | „Gespeichert …“ | head, done |
| 3 a.eu.org → b.eu.org | 1, keine Cookies | – | 0 | 1 | „Gespeichert …“ | head, done |
| 4 iframe A unter B (Sitzungswunsch) | **0** | – | 0 | 0 | „Download nicht zulässig (in diesem Kontext – kein Abruf)“ | `nicht erlaubt: keine Sitzung in diesem Kontext` / `session` |
| 5 Schutzfehler in der Regelphase | **0** | – | 0 | 0 | „Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)“ | `protection` |
| 6 Rücksetzfehler nach dem Abruf | **1** (geschützt, mit Sitzung) | – | 0 | 0 | „Download Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)“ | nur `error … / protection`, kein head/done |
| 7 Weiterleitung cdn.A → cdn.B (Sitzung) | 1 | **0** | 0 | 0 | „Download fehlgeschlagen (Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt)“ | `boundary` |

Danach keine temporären Regeln und keine Sitzungsausnahme (Grundstellung). Zu Fall 7: Beim Ziel kam genau eine Anfrage **mit** Range an (`target_any = 1`). Schluss, nicht eigens gemessen: Das ist die Wiedergabe des Video-Elements, das der Weiterleitung als Seite folgt (nicht über Kadri). Gemessen ist: Kadris Download fragt ohne Range und erreichte das Ziel nicht (`target = 0`).

**Gegenproben mit demselben Prüfer** ([hier-speichern/](h1-contract-closure/ergebnisse/hier-speichern/)):

| Stand | Ergebnis | trennt an |
|---|---|---|
| alter Stand `f5616285` | 10/19, Exit 1 | Fälle 5/6/7: je ein **Seitenabruf mit Cookies** (`page = 1`, start 1/2/2), Hinweis „Die Seite sperrt den Download“; Fall 4: keine Fehlerart |
| Mutation `B-heuristic` (Inhaltsskript wieder Heuristik) | 17/19, Exit 1 | Fall 3: Sitzungswunsch, Hintergrund lehnt „andere Site“ ab, 0 Anfragen – Aufrufer und Hintergrund uneins |
| Mutation `B-viapage` (Seitenabruf bei Brückenfehler) | 11/19, Exit 1 | Fälle 4–7: Seitenabruf; in Fall 4 (iframe) sendet der Seitenabruf das Drittanbieter-Cookie `nonesec` |

### 3.3 Unabhängige Gegenprüfer der Sollmatrix

Neue Prüfer neben den unveränderten Auditskripten (deren alte Beobachtungen bleiben historische Referenz):

| Prüfer | neuer Stand | alter Stand `f5616285` |
|---|---|---|
| [`gegenproben/vertrag_soll.py`](h1-contract-closure/gegenproben/vertrag_soll.py) (a2-Fixtures aus `eb50d21`, echte Brücke, eigene Marken je Schritt, Nachzählung) | **82/82, Exit 0**. 3 Ketten × 6 Zwecke: 18 Ablehnungen „Sitzungsgrenze nicht darstellbar“ mit 0 Start-/0 Zielanfragen + 18 anonyme Gegenkontrollen; direkt 8 Zwecke × eigene/fremde Site × false/true; 5 unklare Prelude-Eingaben → abgelehnt; eu.org 2 Zwecke; Nachzählung 79 Fälle; **Antworten auf `false` ohne Sitzung: 0** | 45 OK / 37 FAIL, Exit 1; Kennzahl **11** (5 Zwecke fremd, unknown/leer eigen/fremd, eu.org ×2) – deckt sich mit den 11 Fällen des Audits. Aufschlüsselung der 37: 11 inhaltlich (wie Kennzahl), 5 unklare Prelude-Eingaben ausgeführt, 18 nur formal (richtige Ablehnung ohne `code`), 1 Diagnose fremd (abgelehnt mit anderem Grund), 2 Summenprüfungen |
| [`gegenproben/download_soll.js`](h1-contract-closure/gegenproben/download_soll.js) (Originalfunktionen aus 070/080/090/210, `pslBase` und `URL` wie im Bau) | **33/33, Exit 0** | nicht anwendbar (Funktionen `kadriErrKind`, `ownSite` fehlen) |

Die **Originalskripte des Audits** am neuen Stand ([gegenproben/](h1-contract-closure/ergebnisse/gegenproben/)): `vertrag.py` Exit 1 an der ersten Zusicherung (die Fehlerantwort trägt jetzt zusätzlich `code`; Altform `{'id','error'}` erwartet); `download.js` Exit 1 per Assertion (der Modellkontext enthält kein `URL`, `ownSite` liefert dort immer „fremd“). Beides ist laut Audit-README **kein Nachweis** (Abbruch ohne Abschlusszählung) und ersetzt keine alte Messung.

### 3.4 Mutationen des neuen Vertrags

[`werkzeuge/mut3.py`](h1-contract-closure/ergebnisse/werkzeuge/mut3.py): je Mutation Kopie des Arbeitsbaums, jede Ersetzung genau einmal, Neubau, 14 Modellprüfer (Exitcode ≠ 0 = erkannt). [Ergebnis](h1-contract-closure/ergebnisse/gegenproben/mutationen.txt): **17 von 18 erkannt**.

| Mutation | erkannt von |
|---|---|
| V1 guard deutet Wunsch, Wunsch nach guard gelesen (alter Fehler) | h1n, guard |
| V2 unklar erlaubt | h1n, typeprobe |
| V3 fremde Site still anonym | h1n, h1ctx, guard |
| V4 Zweck ohne Vertrag still anonym | h1n, h1ctx |
| V5 Zeile `wish === false && !session → Ablehnung` entfernt | **keiner** – äquivalent: dieselben Bedingungen sind in `sessionContractRefusal` bereits geprüft; die Zeile ist eine zweite Auswertung (Verteidigung in der Tiefe), keine unabhängige Prüfung |
| V6 Firefox unklar erlaubt | h1n-ff |
| P1/P2 Prelude Chrome/Firefox `!!o.anonymous` | h1n / h1n-ff |
| P3 Prelude verwirft Fehlerart | h1n |
| E1 Rücksetzfehler ohne Fehlerart | h1n |
| E2 Regelphasenfehler → network | h1n |
| D1/D2/D3 Seitenabruf bei Brückenfehler / Wurf / HTTP-Fehler | download_soll |
| D4 Inhaltsskript ohne PSL | download_soll |
| D5 Player-Auflösung ohne Wunsch | player_priority |
| D6 Oberfläche ohne Sitzungstext | h1n, download_soll |
| B1 Bau ohne PSL-Einbettung | psl_release (4 FAIL) |

Zusätzlich die zwei Browsermutationen in §3.2. Die vollständigen Mutationsreihen `tests/h1_mutation_check.py`/`h1n_mutation_check.py` wurden nicht wiederholt (§5).

### 3.5 Gezielte Wiederholung

Begründung der Auswahl: Der Diff ändert die Bedeutung jedes Brückenaufrufs (Wunsch, Fehlerart) und alle Produktaufrufer. Deshalb alle Programme mit Brückenzugriff, Diagnose, Download, H1 und Relais. Kein Player-Matrix-, Plattform- oder Helper-Komplettlauf.

**Node** ([node/ZUSAMMENFASSUNG](h1-contract-closure/ergebnisse/node/ZUSAMMENFASSUNG.txt)): alle 37 `tests/*_check.js` Exit 0, dazu Firefox-Varianten `guard_check` 21/21, `h1n_bridge_boundary_check` 44/44, `h1_bridge_context_check` 207/207 und `download_soll` 33/33. Auswahl: `h1n_bridge_boundary_check` 374/374, `h1_bridge_context_check` 213/213, `type_probe_bridge_check` 58/58, `guard_check` 27/27, `h1p_psl_boundary_check` 18/18, `psl_release_check` 13/13, `download_diag_check` 102/102, `confidential_names_check` PASS.

**Browser** (33 Programme, je eigenes isoliertes Netz, 3 parallel; [lauf1](h1-contract-closure/ergebnisse/browser/lauf1/ZUSAMMENFASSUNG.txt), [nachlauf](h1-contract-closure/ergebnisse/browser/nachlauf/)):

- Exit 0: attack 8, basic 7, guard 69, dl_sheet 41, direct_dl 87, dash_dl 29, helper 18, hls 24, mp4 143, p0a_auth_dnr 4, p0a_auth_prod 7, probe_binding 9, type_probe 22, type_probe_ext 35, redirect_provenance 20, nocors_extension 2, p0b_m9 27, scheduling 10, worker_restart 8, diag_prod 13, diag_privacy 49, h1n_redirect_ui 25, **cookie_context 130**, trusted_tap 10, h1p 143, diag_reset 8, **h1c_download_contract 19**.
- Nachlauf nach Prüferkorrektur (§6.1): abort 12/12, dnr_scope 15/15, **h1n_redirect_boundary 300/300** (IPv6 „NICHT GEMESSEN“, quittiert), p0a_auth_nogo 19/19 (einzeln).
- `test_h1f_bfcache_ext` 45 OK / 9 INVALID, Exit 2 – wie bisher (§4).
- `test_redirect` 22/25, **dieselben drei FAIL-Namen** wie am Ausgangsstand (Backlog).
- **Relais** `tests/h1_relay_series.py`: 10 gültige Positiv- und 10 gültige Negativkontrollen, 21/21, Exit 0.
- **Auditprüfer** aus `eb50d21`, unverändert: g1 30 OK / 0 FAIL / 2 INVALID, g1b 27/0/3 (beide Exit 2, identisch mit dem Audit: entfallene Voraussetzung „erster Schritt mit Sitzung“), g7 (Produkt-UI, PSL) 8/8.

## 4. Welche Nachweise weiter tragen

| Nachweis | trägt? | Begründung |
|---|---|---|
| Historische Ergebnisse (H1-Abschluss, Audits `5d4ddac`, `619d387`) | unverändert | nicht neu bewertet, nicht umetikettiert; die alten Auditskripte bleiben Referenz der alten Beobachtung |
| DNR-Sperrgrenze, Weiterleitungen, PSL-Grenze (h1n 300, h1p 143, g1/g1b/g7) | ja, neu gemessen | Regelzyklus unverändert; Wiederholung am neuen Stand |
| Cookie-Kontexte (iframe, opak, Tabwechsel, 3PC/CHIPS) | ja, neu gemessen (130) | Erwartungen um die neuen Ablehnungen erweitert |
| Relais (N=10/10) | ja, neu gemessen | Player-Auflösung sendet jetzt ausdrücklich den Wunsch |
| Rücksetzfehler N-H1-8 über die Diagnose (8/8) | ja, neu gemessen | Fehlerart `protection` jetzt auch beim einmaligen Rücksetzfehler; Text unverändert |
| **BFCache-Ausnahme** | **bleibt begründet** | Das Delta ändert keine DNR-Regel und keinen Regelzyklus (nur Wunsch/Fehlerart/`sent`); Wiederholung 45 OK / 9 INVALID wie in beiden geprüften Versionen. Wiederherstellung nach Kadri-Zwischenabruf bleibt ungemessen (CacheFlushed). |
| PSL-Aktualität | **offen, Freigabebedingung** | unverändert nicht belegt; jetzt zusätzlich im Inhaltsskript – eine Erneuerung braucht Neubau (geprüft durch `psl_release_check`) |
| Ältere Prüfer mit implizitem Wunsch | angepasst | ohne ausdrücklichen Wunsch lehnt der neue Vertrag ab; das ist Absicht, nicht Regression (§6.1) |
| Mutationsreihen `h1_mutation_check`/`h1n_mutation_check` | nicht wiederholt | ersetzt durch gezielte Vertragsmutationen §3.4 |

## 5. Funktionseinbußen (bewusst, dokumentiert)

1. **Sitzungswunsch an fremde Site, mit leerem/unbekanntem Zweck oder unklarem Wert** wird abgelehnt statt still anonym ausgeführt. Produktaufrufer senden für fremde Ziele selbst `true`; betroffen sind nur Aufrufer, die einen Sitzungswunsch für ein Ziel außerhalb der Grenze stellen (etwa ältere Skripte über die Brücke).
2. **„Hier speichern“ ohne Seitenrückfall:** Bei Brückenfehlern, HTTP-Fehlern oder Kleinstantworten gibt es keinen zweiten Versuch über die Seite mehr. Seiten, auf denen nur der Seitenabruf (mit Seiten-Cookies/Kontext) funktionierte, laden nicht mehr; der Hinweis nennt den Grund bzw. „Die Seite sperrt den Download“.
3. **Site-Entscheidung der Aufrufer folgt der PSL.** Wo die alte Heuristik „gleiche Site“ sagte, die PSL aber „fremd“ (z. B. `eu.org`-Mandanten), fragen Aufrufer anonym (wie es im Ergebnis auch vorher anonym lief). Umgekehrt (Heuristik „fremd“, PSL „gleich“, z. B. `www.abc.de`/`cdn.abc.de`) fragen sie jetzt mit Sitzungswunsch; der Hintergrund erlaubt die Sitzung dort nur innerhalb seiner **unveränderten** Grenze und Kontextregeln. Das ist keine Grenzerweiterung (der Hintergrund hätte denselben Wunsch schon vorher so entschieden), aber eine Verhaltensänderung für solche Sites (Schluss; Modellfall gemessen, Browserfall nicht).
4. Wie seit H1-Abschluss: Sitzungswunsch aus iframe, opakem Kontext, BFCache-Dokument, Suffix-Dokument und in Firefox wird abgelehnt. Die abgelehnte Player-Auflösung gibt die ursprüngliche Medienadresse zur Wiedergabe zurück (Wiedergabe durch das Video-Element, kein Ersatzabruf über die Brücke).
5. `content.js` wächst um die eingebettete PSL (+158 624 Byte, verzögert ausgewertet).
6. Untertitel: Ein Brückenfehler zeigt weiterhin nur „Diese Untertitel lassen sich nicht laden“ (zutreffend, ohne Ersatzabruf, aber ohne Grund). Neue Hinweistexte der Download-Fehlerarten sind nur deutsch (die englische Oberfläche zeigt sie deutsch; wie die Diagnose-Texte aus H1-Abschluss).

## 6. Abgebrochene, ungültige und korrigierte Läufe (vollständig)

### 6.1 Prüferfehler
1. **„Hier speichern“ Lauf 1** ([lauf1-beobachterfehler](h1-contract-closure/ergebnisse/hier-speichern/lauf1-beobachterfehler.txt)) 18/19: Der Beobachter im Service Worker las `anonymous` erst, nachdem der Hintergrund es mit der wirksamen Betriebsart überschrieben hatte, und prüfte in Fall 4 daher den falschen Wert. Feld in `effAnon` umbenannt und Zusicherungen auf die Antwort gestützt; Endlauf 19/19. Messwerte beim Server waren in beiden Läufen gleich (Fall 4: 0 Anfragen).
2. **Regression Lauf 1:** `test_abort` 2/12 und `test_dnr_scope` 13/15 – Brückenhelfer ohne Zweck mit `false` (meine erste Anpassung) → jetzt „Zweck ohne Sitzungsvertrag“. Die Prüfer verließen sich unbewusst auf den alten stillen anonymen Lauf (Befund #1c). Helfer auf `anonymous: !o.kadriPurpose` gestellt; Nachlauf 12/12 bzw. 15/15.
3. **Regression Lauf 1:** `test_h1n_redirect_boundary_ext` 296/298 – Fall „Ziel fremde Site (automatisch anonym)“ erwartete genau den Befund #1a. Umgestellt auf Ablehnung + anonyme Kette; Nachlauf 300/300.
4. **Regression Lauf 1:** `test_p0a_auth_nogo_ext` 17 OK / 1 INVALID (Kadri-Knopf unter dreifacher Last nicht erreicht, Startvoraussetzung); einzeln 19/19.
5. **g7** erster Aufruf ohne Ports-Argument und Prüfvideo (Aufruffehler, kein Lauf); korrekter Aufruf 8/8.

### 6.2 Eigene Produktfehler, im Verlauf gefunden und behoben
1. **Rücksetzfehler als `network`:** Scheiterte das Rücksetzen genau einmal, gelang der zweite Versuch im `catch`, und die Fehlerart blieb `network` – die Oberfläche hätte „Netzwerkfehler“ gemeldet. Jetzt trägt der Fehler selbst `protection` (Modell: „Rücksetzfehler genau einmal“; Browser Fall 6; Mutation E1).
2. **Regelphasenfehler als `network`:** Scheiterte `updateSessionRules` vor dem Abruf (Sitzungsausnahme/Sperrregel), lautete die Fehlerart `network`, obwohl nichts gesendet wurde. Jetzt `protection` über das Kennzeichen `sent` (Modell; Browser Fall 5; Mutation E2).

### 6.3 Weitere
- IPv6 in `test_h1n_redirect_boundary_ext`: Umgebung ohne IPv6, „NICHT GEMESSEN“, ausdrücklich quittiert.
- BFCache S/N/R: 9 INVALID je Lauf, by design (§4).

## 7. Offene Risiken und Backlog

**Offene Risiken**
- **PSL-Aktualität** bleibt Freigabebedingung (Upstream-Stand und Abrufdatum nicht belegt). Eine fehlende neue Mandantengrenze trifft jetzt Aufrufer und Hintergrund gleich – konsistent, aber gemeinsam falsch.
- `sessionContractRefusal` und `sessionAllowed` werten dieselben Regeln aus (V5 äquivalent); keine unabhängige zweite Implementierung.
- Die Fehlerzuordnung der Oberfläche hat einen Textrückfall für Antworten ohne Fehlerart (älterer Hintergrund im selben Bau nicht möglich; Schluss).
- Nicht gemessen: andere Browserversionen, Firefox-Laufzeit, Android/physische Geräte, allgemeines IPv6, NTLM/Negotiate, Proxy-Authentifizierung; Fall 3 aus §5 im Browser.
- Build-Lock-Restpunkte (A2-4) bleiben Release-Risiko.

**Backlog (bekannt, nicht angefasst):** `test_redirect` 22/25 (drei bekannte FAIL), `test_dash_wrong_video`, `test_dash_msg` 20/23, `test_fbown` 11/13, `media_fixture_match.py` mit FFmpeg 7.1.5, IPv6-Messung, veraltete Mutationstexte H1-G2/H1-R1, vollständige Mutationsreihen.

## 8. Reproduktion

Aus der Repositorywurzel des getesteten Commits; Werkzeuge unter [`ergebnisse/werkzeuge/`](h1-contract-closure/ergebnisse/werkzeuge/) (Pfade `<repo>`, `<scratch>` anpassen; `ns.sh` = isoliertes Netz + xvfb, `ns_a2.sh` zusätzlich a2-Fixtures aus `eb50d21` im `PYTHONPATH`).

```
node tools/build.js --test --test-firefox
node tests/h1n_bridge_boundary_check.js chrome/background.js
node tests/h1n_bridge_boundary_check.js firefox/background.js
node tests/psl_release_check.js
node docs/handoffs/h1-contract-closure/gegenproben/download_soll.js
(cd tests && KADRI_EXT=$PWD/../dist/test <ns.sh> python3 -u test_h1c_download_contract_ext.py)
A2_EXT=$PWD/dist/test <ns_a2.sh> python3 -u docs/handoffs/h1-contract-closure/gegenproben/vertrag_soll.py
<reg4.sh> <ausgabe>                       # gezielte Browserregression (33 Programme)
(cd tests && KADRI_EXT=$PWD/../dist/test <ns.sh> python3 -u h1_relay_series.py)
python3 <mut3.py>                         # Vertragsmutationen (ROOT/SP im Kopf anpassen)
python3 <mkmut.py> B-heuristic|B-viapage  # Browsermutationen, danach test_h1c mit KADRI_EXT=<mutante>/dist/test
```
