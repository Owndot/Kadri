# P0-B NO-GO-Korrekturen · Epochenidentität, Frische, Planmitgliedschaft, Testintegrität

**Status:** Entwicklerbericht, **keine** unabhängige Abnahme. P0-B bleibt bis zum unabhängigen Re-Audit **NO-GO**. P0-A gilt
unverändert, Gates 2–4 bleiben gesperrt. Kein Merge nach `main`, keine Freigabe, kein Release, keine Installationspakete.

## 1. Git- und Build-Identitäten

| | |
|---|---|
| Repository | `Owndot/Kadri` |
| Produktbasis | `085c79db43304382e75c3189f86938f4dbce7288` |
| Branch | `fix/p0b-evidence-nogo` (von der Produktbasis, nicht vom Auditbranch oder `main`) |
| Auditcommit (gelesen, nicht gemergt) | `82ffe8c829852392f157e0c04a6cbb8c8b64ce93` (`audit/p0b-dash-evidence-review`) |
| Helper-Pin | `6e553fcb82b437ce0be487233dd35f41958bade6` – nur Desktop-Harness, keine Änderung am Helper |
| **Geprüfter End-Stand (Produkt + Tests)** | **`c525dddde973aab7d6cfe4167f433e71eaa3d75d`** |
| Berichtscommit | folgt auf `c525ddd`, ändert nur diese Datei (Nachweis in Abschnitt 18) |

Die Audit-SHA256SUMS (`docs/handoffs/audit-p0b-dash-evidence/SHA256SUMS`, 104 Einträge) wurden in Phase 0 und vor diesem
Bericht erneut gegen einen Export des Auditcommits geprüft: 104/104 stimmen.

**Commits** (`085c79d..c525ddd`), in der Reihenfolge des Auftrags §14:

| # | Commit | Inhalt |
|---|---|---|
| 1 | `e001b75` | Tests: verlässliche Exitcodes und Laufstatus (F-T-2) |
| 2 | `44c649f` | Tests: Quoting `test_dash_dl.py` (F-T-3), Matrix g1/h3 (F-T-4) |
| 3 | `904c760` | Tests: harte Rotnachweise B2/B3/B4, OM2/OM3b (nur Tests, alle an `085c79d` rot) |
| 4 | `64c6423` | **B3**: Epochengeneration, eine Dokumentachse, gemeinsamer Evidenzvertrag |
| 5 | `9d58307` | **B2**: Frischeprüfung mit Epochengeneration, `scopeOk` fail-closed |
| 6 | `852efad` | **B4**: Planfenster nur aus zulässigen Helper-Projektionen, kein first-wins |
| 7 | `de2e6b7` | Tests: Diagnosevertrag verdeckter Player (b1/b2/c2), M9-Messung |
| 7b | `7c43c8c` | Tests: M9 im Body-Read (F/G/H) |
| 8 | `5ca0f22` | Tests: Mutationsprüfer mit Kontrolle und benannten Zusicherungen |
| 8b | `c525ddd` | Tests: Mutationsabschluss (Achsenfall B3-35/36, OM2s, benannte s08-Zusicherung) |
| 9 | Berichtscommit | dieser Bericht |

**Geänderte Produktdateien** (`085c79d..c525ddd`, nur in den Commits 4–6): `src/038-dash-manifest.js`,
`src/039-dash-fingerprint.js`, `src/040-quellen-netzwerk.js`, `src/046-dash-ebenen.js`, `src/060-quellen-zuordnung.js`,
`src/105-download-knopf.js`, `src/280-diagnose.js` (7 Dateien, +224/−89). **Leer** für `chrome/` (inklusive `background.js`),
`firefox/`, `channel/`, `helper/`, `tools/`, `vendor/`, `.github/`, Manifeste. Keine Änderung an Wire-Protokoll,
Kryptografie, Signierung, Pins oder Berechtigungen. Kein neuer authentifizierter Abrufweg, keine neue MAIN-World-
Instrumentierung, keine Manifest- oder Segment-Refetches. Kein `tools/sync-src.sh`, keine APK, kein ZIP.

**Bauten:** ungepackte Test- und Produktfassung per `node tests/build_unpacked.js <out> test|prod` (kein ZIP, kein `dist/`
eingecheckt). `dist/test` nur lokal für den Kanal-Mutationsprüfer (`node tools/build.js --test`). Baumhashes (sha256 über
`sha256sum` aller Dateien, sortiert) am End-Stand: Testfassung `02e4b01fd19713ae0ebeacc81983b3d4dac0e079915e032815fb7947f2044e89`, Produktfassung `d8039cbac68fae6ff675de6597013d9320bd3ededd5ce67f046093b7432758cc`. Die Testfassung ist
byte-identisch mit der am B4-Commit `852efad` gebauten (Produktcode seitdem unverändert).

**Prüfumgebung:** Chrome for Testing unter Xvfb (`/opt/pw-browsers/chromium`), echter Service Worker, Python-Playwright,
Node 22. Hosts per `--host-resolver-rules` auf 127.0.0.1. Desktop-Helper-Harness am Pin `6e553fc`. Playermatrix mit fest
gepinnten Bibliotheken (dash.js 4.7.4, dash.js 5.2.1, Shaka 4.11.7; per `npm pack` nur im Scratch-Verzeichnis entpackt):

```
3a1db51ed00412c16f9edb304db69ac84f1ffce8aa2d61caf4895aa9c9bdf0df  dashjs-4.7.4/package/dist/dash.all.min.js
3a22b1f4576ab294f41e56f156cec7972a5f83edda379416778293ff22d2eb49  dashjs-5.2.1/package/dist/modern/umd/dash.all.min.js
d2df92072b51dafdd322fbeb8635f75defe3bf7fd81905780d818f78b98d8553  shaka-player-4.11.7/package/dist/shaka-player.compiled.js
```


## 2. Phase 0 – Reproduktion an `085c79d` (Auditprüfer unverändert)

| Prüfer | Referenz Audit | Reproduziert an `085c79d` |
|---|---|---|
| `x_b1_e2e.py` (7 Varianten) | 70/70 | **70/70** |
| `x_b2_async.js` | 26/26 inklusive der dokumentierten Schwächen (K5b, K9/K9b fail-open) | **26/26** (dieselben Schwächen als Messwerte) |
| `x_b3_epoch.py` | 5/9 | **5/9** – FAIL: F-B3-1 (`kadri-ls`-Rückdatierung), F-B3-2 (zwei Fälle Uhrensprung rückwärts), F-B3-3 (Versatz −600 ms) |
| `x_b4_planwin.py` | 79/81 + Informationsverstöße | **79/81** – FAIL: s08 SOUND (20 Treffer auf `m:1`), s09 COMPL; **INFO** s02 14 und g10 5 Treffer außerhalb des Helper-Plans |
| Playermatrix | dokumentierte Altfehler | **324/331**: g1/h3 nie erzeugt („fehlende Fälle“), b1/b2/c2 je 2 FAIL (E1/unread-invisible) |
| `test_dash_msg.py` | 20/23 | **20/23** |
| `test_dash_dl.py` | SyntaxError | **SyntaxError** nach 5 Checks (`player_menu()`, Zeile 161) |

Alle Zahlen sind Referenzwerte. Vor jeder Korrektur gab es eine fehlschlagende relevante Assertion (Abschnitt 4, Spalte „an
`085c79d`“). Die bei B4 nur als Information gezählten Verstöße sind jetzt harte Negativassertions (`dash_plan_helper_check.py`
Pflichtfälle s02/g10/g08 und die generische PLAN-Zusicherung je MPD).

## 3. Status je Befund

| Befund | Status | Korrektur | Nachweis (rot an `085c79d` → grün am End-Stand) |
|---|---|---|---|
| **F-B3-1** `kadri-ls` datiert zurück | **behoben** | `src/060`: `kadri-ls` (page.js) nur noch Diagnosezähler, nie Epochenquelle; ohne eigenes `loadstart` bleibt der Start unbekannt | `x_b3_epoch` Fall „Härtung kadri-ls“ FAIL → OK; `dash_epoch_b3_check` B3-22/23; **gebaute Erweiterung** `test_dash_bind.py` Fall `lsfake` (unterdrücktes `loadstart` + gefälschtes frühes `kadri-ls`): an `085c79d` 3 Treffer/„Netzfolge passt“ (29/30) → 0 Treffer (30/30) |
| **F-B3-2** Uhrensprung rückwärts: gleiche Epoche (durch P0-B eingeführt) | **behoben** | Jede Medienepoche erhält eine monotone Generation `gen` (Zähler, nie aus Zeitstempeln); keine Kappung auf alte Werte; Grenze auf der monotonen Dokumentachse | `x_b3_epoch` zwei Fälle FAIL → OK; B3-14..B3-17 (Testuhr, kein realer Systemuhrtest) |
| **F-B3-3** gemischte Achsen | **behoben** | `dashNow()` = `performance.timeOrigin + performance.now()` (dieselbe Achse wie Resource Timing); Grenze, Anfragebeginn, Antwortende und „jetzt“ auf dieser Achse; kein `Date.now` mehr in der Evidenz; 1000-ms-Zukunftstoleranz entfernt | `x_b3_epoch` „Versatz −600 ms“ FAIL → OK; B3-12/13/35/36; `dash_evidence_contract_check` statisch (kein `Date.now`, kein direkter Vergleich mit `from`) |
| **F-B2-1** `scopeOk` fail-open | **behoben** | `dashOfferStill`: fehlend, kein Funktionswert, werfend oder Rückgabe ≠ `true` → nicht frisch | `dash_fresh_check` „scopeOk fehlend/fehlerhaft/werfend/falsch“ FAIL → OK; Audit K9/K9b jetzt `false` |
| **F-B2-2** Epochenidentität `at`/`by` blind | **behoben** | `dashOfferPin` heftet `gen` an; `dashOfferStill` lehnt bei anderer Generation oder unsicherer Epoche ab, auch bei identischem `at`/`by` | `dash_fresh_check` „neue Generation (identische Zeitstempel)“ in Komparator, Knopf, Relais; OM1-Port erkannt |
| **F-B2-3** Relais (Information) | **Information, Sperre im Hauptfenster belegt** | unverändert: Entscheidung und Versand fallen im Hauptfenster | `dash_fresh_check` „Relais: neue Generation bei offener Auswahl – 0 dashstart“; Audit F1 1/0 |
| **F-B4-1** ausgeschlossene Projektion (`uri-length`) | **behoben** | `src/039 dfpPlanAdmit`: Fenster je (Darstellung, Teil-Auswahl der BaseURL-Kette) nur aus Projektionen, die `dfpModel`+`dfpGate` (= `DashPlan.build` + `DashEngine.options` des Helpers) zulassen | `x_b4_planwin` s08 SOUND FAIL → OK; Pflicht „s08 Projektion m:1 – 0 Treffer“, Kontrollprojektion m:0 10/10 |
| **F-B4-2** first-wins bei Kollision | **behoben** | `dashMatchSegment`: verschiedene Darstellung/Position/Init → kein Treffer (auch innerhalb einer Alternative); äquivalente Einträge über Alternativen → erste Alternative; widersprüchliche Fenster je Schlüssel → keine | `x_b4_planwin` s09 COMPL FAIL → OK; Pflicht s04/s09 (Plan abgelehnt, 0 Treffer); s15 (neu) mehrdeutig über Projektionen → nie zugeordnet, eindeutige p/r zugeordnet |
| **F-B4-3** Darstellungen außerhalb des Plans | **behoben** | nur Darstellungen der Download-Optionen einer zulässigen Projektion (nie Text/Bild, HEVC, HE-AAC) | Informationsverstöße s02 **14 → 0**, g10 **5 → 0** (jetzt harte Pflichtfälle); g08 HE-AAC ohne Treffer, AAC-LC/Video erhalten |
| **F-B4-4** Fenster für abgelehnte MPDs | **behoben** | ohne zulässige Projektion keine Planfenster (`win.plan`); `dashSegmentIndex` verwendet ausschließlich `win.plan` (fail-closed); Grund `kein-plan` (E2/no-plan) | Pflicht s01, s04, s06, s09, s10: `adm 0`, 0 Treffer; REJECT je MPD; Mutation P9 erkannt |
| **F-T-1** OM2/OM3b nur Audit | **behoben** | OM2 in `dash_fresh_check` („B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2)“), OM3b in `dash_evidence_contract_check` („046 Diagnose: Anfragebeginn exakt auf der Grenze“) | an `085c79d` mit Mutant: fresh 25/32, contract 5/23; Mutationslauf: OM2s, OM3b durch reguläre Prüfer erkannt (Abschnitt 8) |
| **F-T-2** Exitcodes | **behoben** | zentraler Vertrag in `tests/common.py` beim Prozessende (0 PASS, 1 FAIL/Absturz, 2 INVALID/nicht ausgeführt/ohne Check, 3 unvollständig/Messmodus; nur strenger, nie lockerer); `tests/channel/lib.js` (ohne `summary()` unvollständig = 3); `guard_check.js`/`ff_net_check.js` endeten bei FAIL mit 0 → jetzt 1 | `exit_contract_check.py` 29 Gegenproben: an `085c79d` 12/29 → 29/29 |
| **F-T-3** `test_dash_dl.py` | **behoben** | nur das Quoting in Zeile 161 | SyntaxError → **29/29** (Exit 0), wie die korrigierte Auditkopie; keine Erwartung geändert |
| **F-T-4** Matrix g1/h3 | **behoben** | `mk('g1')`/`mk('h3')` aus dem Kommentar gelöst | g1+h3 erzeugt, erreicht, geprüft: 19/19; Nenner neu (Abschnitt 10) |
| **F-T-5** Matrix b1/b2/c2 (Information) | **Testvertrag ersetzt** | siehe Abschnitt 10.2 | – |

Inventar F-T-2: 87 Python-Programme unter `tests/`, davon 74 mit `common.py` (Vertrag greift automatisch beim Prozessende).
Von den übrigen 13 sind drei Prüfer mit eigenem Abschluss über `assert` bzw. `sys.exit(1)` (`s3d_dash_page_check.py`,
`p4_device_page_check.py`, `media_fixture_match.py`; am End-Stand je Exit 0/PASS); die anderen sind Server, Hilfsmodule,
Mess- und Erkundungswerkzeuge ohne Prüfurteil oder die Mutationsprüfer selbst (eigene Auswertung). 43 Node-Prüfer: 14 über
`tests/channel/lib.js`; die übrigen brechen über `node:assert` (Exit 1) ab oder setzen den Exitcode selbst – die zwei mit
Exit 0 bei FAIL (`guard_check.js`, `ff_net_check.js`) sind korrigiert und haben Gegenproben in `exit_contract_check.py`.

## 4. Rot-/Grünnachweise der Entwicklerprüfer

Neue bzw. verschärfte Prüfer aus Commit 3 (`904c760`, nur Tests) und 8b (`c525ddd`). Rot an `085c79d` jeweils mit den
**finalen** Prüfdateien; die Positivkontrollen sind an beiden Ständen grün, soweit sie dort fachlich gelten.

| Prüfer | an `085c79d` | End-Stand | Ursache der roten Assertions |
|---|---|---|---|
| `dash_epoch_b3_check.js` | 15/35 | 35/35 | Generation, Achsen, `kadri-ls`, synthetische Ereignisse, Shadow-DOM, Navigation, Zukunft, `dashHitAdmit`/`dashNow` fehlen (B3-36 rot, weil die Basis die Wanduhr als „jetzt“ nutzt) |
| `dash_fresh_check.js` | 26/32 (mit OM2-Mutant 25/32) | 32/32 | `scopeOk` fail-open, `gen` fehlt, OM2 |
| `dash_evidence_contract_check.js` (neu) | 6/23 (mit OM3b-Mutant 5/23) | 23/23 | exakte Grenze, Zukunft, „keine Grenze 0“ in src/046/040; statisch `Date.now` und direkte `from`-Vergleiche |
| `dash_plan_helper_check.py` (neu, Referenz aus echten Helper-Klassen) | 489/565 | 565/565 | F-B4-1..4 |
| `test_dash_bind.py` (gebaute Erweiterung, Fall `lsfake`) | 29/30 | 30/30 | F-B3-1 in der echten Erweiterung |
| `dash_bind_check.js` | – | 34/34 | Dokumentachse, Grund `kein-plan` |
| `exit_contract_check.py` (neu) | 12/29 | 29/29 | F-T-2 |
| `test_dash_dl.py` | SyntaxError (5 Checks) | 29/29 (Exit 0) | F-T-3 |

**Unabhängige Auditprüfer (unverändert) an beiden Ständen:**

| Prüfer | `085c79d` | End-Stand |
|---|---|---|
| `x_b1_e2e.py` (7 Varianten) | 70/70 | 70/70 |
| `x_b2_async.js` | 26/26 (K5b/K9/K9b als Schwächen) | 26/26 (K9/K9b jetzt fail-closed) |
| `x_b3_epoch.py` | 5/9 | 9/9 |
| `x_b4_planwin.py` | 79/81, INFO s02 14 und g10 5 Treffer außerhalb des Plans | 81/81, INFO-Verstöße **0** in allen 39 MPDs |
| `x_bridge_audit.js` (Audit `fee02fc`) | – | 14/14 |
| `x_audit_ext.py` (Audit `fee02fc`) | – | 12/12 |

**Unabhängige Positivkontrollen** (nicht aus Kadris Entscheider abgeleitet):
- B3 real (`x_b3_epoch.py`): neue MediaSource, tatsächlich angehängte Stücke (Bytes `[791, 3967, 3313, 3313]`), dekodierte
  Bilder, drei nach der Grenze angefragte Stücke → gebunden. Ebenso `dash_epoch_b3_check` B3-11/13/28/36 und
  `test_dash_bind.py` `few`.
- B2: „durchgehend gültig“ in Komparator, Knopf und Player → 1 `dashplan`, 1 `dashstart` (nur im isolierten Prüfer; im Produkt
  sperrt P0-A).
- B4: Referenz aus den **echten** Helper-Klassen am Pin (`tests/dash_ref/HelperPlanRef.java` ruft `DashManifest.parse`,
  `DashPlan.build`, `DashEngine.options` über Reflexion auf, Klassen aus dem Harness; Helper unverändert) – COMPL je MPD
  (jede eindeutige Planadresse wird zugeordnet), handgerechnete Fenster (REF), Kontrollprojektion s08 m:0 10/10, s15
  eindeutige p/r zugeordnet, g08 AAC-LC/Video erhalten.

## 5. B3 – Epochenidentität, Vertrauensgrenze, gemeinsame Zeitachse

**Identität und Zeit getrennt (§5.1).** `src/060 dashEpochNew` legt je Epoche `{gen, t, by, src, nav, safe}` an. `gen` stammt
aus einem monotonen Zähler (`++dashGenSeq`), nie aus einem Zeitstempel; zwei Wechsel in derselben Millisekunde, Rück- oder
Vorwärtssprung der Uhr, `loadstart`, `emptied`, Quellwechsel (auch `''` → Quelle), neue MediaSource, Wiederverwendung des
Elements, Elementersatz und Seitenwechsel (`src/040 checkNav` → `dashNavMark`) ergeben jeweils eine neue Generation. Keine
monotone Kappung auf alte Werte mehr. `t` ist die Grenze auf der Dokumentachse. B2 vergleicht `gen` (Abschnitt 6).

**Seitengesteuerte Meldungen (§5.2).** `kadri-ls` zählt nur noch als Diagnose (`dashEpochLs`), nie als Epochenquelle. Hat
Kadri das Medienereignis nicht selbst beobachtet, bleibt der Start unbekannt (`start-unknown`, kein positiver Treffer).
Synthetische `loadstart`/`emptied` (`isTrusted === false`) beenden die Epoche **restriktiv** (`safe = false`, Grenze
`Infinity`, nichts zählt) – sie können nie eine positive Grenze setzen. Listener zusätzlich direkt am Element (Ereignisse im
Shadow-DOM erreichen das Dokument nicht).

**Gemeinsame Zeitachse (§5.3).** `dashNow() = performance.timeOrigin + performance.now()`; Anfragebeginn und Antwortende aus
Resource Timing (`timeOrigin + startTime/responseEnd`) liegen auf derselben Achse. Ein Rückschritt der Achse macht die
Epoche unsicher. `Date.now` wird in der Evidenz nicht mehr verwendet (statisch geprüft). Die 1000-ms-Zukunftstoleranz ist
entfernt. Verbindlicher Vertrag `dashHitAdmit(h, from, now)` (src/038): Anfragebeginn **streng nach** der Grenze, Anfrage-
beginn ≤ Antwortende, Antwortende ≤ jetzt; fehlende, nicht endliche oder nicht vergleichbare Werte, Grenze ≤ 0 oder
`Infinity` → kein Treffer.

**Einheitlicher Evidenzvertrag (§5.4).** Verbraucher und ihr Stand: `dashBindDecision` (src/038), `dashEpochOf`/`dashFromOf`
(src/060), `dashBindingFor` (src/060), `dashOfferStill` (src/105), Manifestdiagnose und Ebenenentscheidung `dashLevelsFor`
(src/046), gespielte Darstellungen und Auswahl `dashOfferOf` (src/040), Live-Beobachtung `dashSee` und Mitleser (src/040),
Diagnosezeilen und Beobachter seit Videostart (src/280), Registry (über `dashBindingFor`). Alle nutzen `dashHitAdmit`/`dashNow`;
`dash_evidence_contract_check.js` prüft die exakte Grenze, Zukunft und „ohne Bindung keine Grenze 0“ mit den echten
Quelltexten und statisch, dass kein Verbraucher direkt mit `from` vergleicht oder `Date.now` nutzt. Derselbe ungültige
Treffer kann damit nicht in einer Anzeige als gespielt erscheinen und in der Bindung verworfen werden.

**Pflichtregressionen (§5.5).** Alle neun Fälle von `x_b3_epoch.py` grün. Zusätzlich in `dash_epoch_b3_check.js` (35 Fälle,
getrennte Testuhren für Dokumentachse und Wanduhr – **Testuhren, kein realer Systemuhrtest**): unterdrücktes `loadstart` +
frühes `kadri-ls`, Ereignis nur am Element (Shadow-DOM), zwei Wechsel in derselben ms, Uhr rückwärts/vorwärts, Achsenversatz
in beide Richtungen (B3-12, B3-13, B3-35/36), verspätete Antworten des alten Mediums, identische URLs alt/neu, exakte Grenze,
fehlende/zukünftige/vertauschte Zeitpunkte, Navigation zwischen Beobachtung und Verarbeitung (B3-27/28). In der **gebauten
Erweiterung**: `test_dash_bind.py` `lsfake` (Rückdatierung) und `x_b3_epoch.py` (echte MediaSource).

## 6. B2 – Frischeprüfung

`dashOfferPin` heftet Element, Dokument, Epoche (`at`, `by`) **und `gen`** an das Angebot. `dashOfferStill` lehnt ab bei
anderer Generation (auch bei identischem `at`/`by`), unsicherer Epoche, fehlendem/fehlerhaftem/werfendem/falschem `scopeOk`.
Aufrufer (alle übergeben einen Scope, unverändert): src/105 Plan, Planantwort, Start; src/180 Plan, Planantwort, Start.
`dash_fresh_check.js` (32 Zusicherungen) deckt ab: fehlender, falscher, werfender Scope; Ablaufabbruch bei offener Auswahl
(OM2, Webseitenknopf); veraltete Ablaufkennung bei offener Auswahl; Wechsel des aktiven Players und des Originalelements;
neue Generation desselben Elements bei identischen Zeitstempeln (Knopf, Player, Relais); konkurrierende Planantworten
(verspätete Antwort des abgelösten Ablaufs startet nichts); Wechsel während der Planantwort; Verfall vor dem Plan und bei
offener Qualitätsauswahl; „läuft schon“ nach Verfall. F-B2-3 bleibt Information: Ein Abbruch im eingebetteten Ablauf ist
lokal nicht sichtbar; Entscheidung und Versand liegen im Hauptfenster, das bei abgebrochenem Ablauf (OM2-Fall) und bei neuer
Generation (auch über das Relais) 0 `dashstart` sendet (Audit F1: 1/0).
Alle bisherigen Positivkontrollen des isolierten Frischevergleichs bleiben grün. Unter P0-A bleiben reale Plan- und
Startzähler 0 (Abschnitt 12).

## 7. B4 – Planmitgliedschaft und Helper-Vergleich

**Kette.** `dfpModel → dfpGate → dfpExpand → dfpWindows` (src/039) bildet `DashManifest.parse`/`DashPlan.build`/
`DashEngine.options` des gepinnten Helpers nach. Neu `dfpPlanAdmit`: alle vollständigen BaseURL-Projektionen (Auswahl-
schlüssel `m/p/s/r` wie `BaseSelection`) werden einzeln modelliert und geprüft. Ein Fenster entsteht nur für Darstellungen in
den Download-Optionen einer **zulässigen** Projektion, je Schlüssel `<Darstellung>|<Teil-Auswahl der Kette>`. Unterschieden
werden: geparste Darstellung (dashParse) → expandierbare (dfpExpand) → unterstützte (dfpWhy) → zulässige einer konkreten
Projektion (dfpGate ok) → Darstellung in einer Helper-Plankombination (Download-Optionen). Zulässige alternative Bild- oder
Tonqualitäten bleiben erhalten (alle Optionen, nicht nur die Standardauswahl; COMPL). `dashSegmentIndex` (src/038) nutzt
ausschließlich diese Planmitgliedschaft (`win.plan`), ohne sie keine Fenster (fail-closed); `dashMatchSegment` ohne
first-wins.

**Helper-Vergleich** (`dash_plan_helper_check.py`, 109 MPDs: s01–s15 und die Gate-Fixtures, je alle Projektionen, Planadressen plus
gültige und ungültige Nachbaradressen; harte Zusicherungen PLAN/AMBIG/SOUND/REJECT/COMPL/REF je MPD):

| Fall | Helper | an `085c79d` | End-Stand |
|---|---|---|---|
| s08 `m:1` (uri-length) | Projektion ausgeschlossen | 20 Treffer auf `m:1` (SOUND FAIL) | 0 Treffer; `m:0` 10/10 |
| s09 / s04 Kollision | `track-collision` | first-wins (COMPL FAIL) | Plan abgelehnt, 0 Treffer |
| s02 Text/Bild vor Video | Plan nur Video+Ton | **14** Treffer außerhalb (bisher nur INFO) | **0**, Video/Ton erhalten |
| g10 AVC + HEVC | nur AVC in den Optionen | **5** Treffer außerhalb (bisher nur INFO) | **0**, AVC erhalten |
| g08 AAC-LC + HE-AAC | nur AAC-LC | – | HE-AAC 0 Treffer, AAC-LC/Video erhalten |
| s01 (2 Perioden), s10 (dynamisch), s06 (Adressierung) | Plan abgelehnt | Fenster gebaut | keine Fenster, 0 Treffer |
| s15 (neu) gleiche Adresse unter zwei Projektionen in verschiedenen Darstellungen | mehrdeutig | – | nie zugeordnet; eindeutige p/r zugeordnet |

`x_b4_planwin.py` (Audit, unabhängige Referenz `HelperWin.java`): 81/81, Informationsverstöße in allen 39 MPDs 0 (an der
Basis s02 14, g10 5).

**Performance und Speicher (§7.6):** Messwerte in Abschnitt 14. Über 64 vollständige Projektionen bildet Kadri konservativ
**keine** Fenster (`planLimit`, als Diagnose sichtbar).

**Funktionsfolgen B4:** Manifeste, die der Helper ablehnt (mehrere Perioden, Live, Kollision, ungeeignete Adressierung,
HE-AAC-only, Text-/Bild-only), liefern keine Stückevidenz mehr; Diagnose `E2/no-plan` („Zuordnung hier nicht möglich – Kein
speicherbarer Download-Plan“), der Formatgrund bleibt unter E3 sichtbar. Mehr als 64 Projektionen: keine Fenster. Das betrifft
nur die Kandidatenevidenz; Angebote sind unter P0-A ohnehin gesperrt.

## 8. Mutationen (§10)

Prüfer `tests/p0b_mutation_check.py` (Commits `5ca0f22`, `c525ddd`). **Ziel aller Mutationen: der End-Stand `c525dddde973aab7d6cfe4167f433e71eaa3d75d`.**
Je Mutation ein Wegwerf-Worktree des End-Stands, exakte Textersetzung (jede genau 1×), vollständiger Diff mit SHA-256,
Aktivierungsnachweis (Ersatztext im Worktree **und** im gebauten `content.js`/`background.js` der Testfassung bzw. Fehlen des
entfernten Texts; MA4: offenes Shadow-DOM in der gebauten Produktfassung), danach Worktree und Bauten entfernt
(`cleanedUp`: kein Verzeichnis mehr, nicht in `git worktree list`). Keine Mutation gelangte in einen Commit.

**Bewertung:** Für jede Mutation sind die relevanten Zusicherungen **vorab benannt** (Prüfer + Name). Erkannt nur, wenn eine
benannte Zusicherung im unmutierten Kontrolllauf `CTRL` (derselbe End-Stand, alle Prüfer) **OK** und im aktivierten Mutanten
**FAIL** ist. Absturz, Zeitgrenze, fremde oder schon in der Kontrolle bestehende FAILs und geänderte Nenner zählen nicht. Alle
benannten Zusicherungen sind in `CTRL` OK. Assert-basierte Node-Prüfer (`dash_bind_check.js`, `dash_epoch_check.js`) brechen
nach der ersten FAIL-Zusicherung ab; gezählt wird dann genau diese benannte Zusicherung (Tabelle: „Abbruch nach FAIL“).

**Ergebnis (Lauf 2, End-Stand): 51 Mutationen, 49 erkannt.**
- 30 Entwicklermutationen (22 Re-Audit M*/MB*/MA* mit unveränderten Ersetzungstexten aus `fee02fc`, N1–N8): **30/30**.
  **M9** wird jetzt durch den M9-Prüfer erkannt (Ausnahme endet nicht mit dem Kopf, Gate im Body-Read belegt) – nicht mehr als
  äquivalent geführt.
- 8 unabhängige Auditmutationen + Rekonstruktion OM2s: **9/9**, alle durch **reguläre Entwicklerprüfer** (kein Auditprüfer in
  ihren Prüferlisten). **OM2** (Originaltext ohne Scope) wirkt seit F-B2-1 fail-closed – die beabsichtigte Schwächung entsteht
  nicht mehr, der Mutant verliert jeden gültigen Start und wird über die Positivkontrolle erkannt; **OM2s** rekonstruiert die
  ursprüngliche Schwächung (Scope sieht den Ablaufabbruch nie) und wird von „B2 Knopf: Ablauf abgebrochen bei offener Auswahl
  (OM2)“ erkannt. **OM3b** von „046 Diagnose: Anfragebeginn exakt auf der Grenze“.
- 12 gezielte neue Mutationen P1–P9 (§10): **10/12**. Nicht erkannt:
  - **P7a** (`if (!gate) return;` statt `!gate || !gate.ok`): für die Fenster **äquivalent** – `dfpGate` liefert bei jeder
    Ablehnung `video = []` und `audio = []`, `take()` trägt nichts ein; nur der Diagnosezähler `plan.admitted` steigt, der im
    Produkt nicht verwendet wird. Die beabsichtigte Schwächung „Fenster trotz Ablehnung“ prüfen P7b und P9 (beide erkannt).
  - **P8b** (Nullsetzen widersprüchlicher Fenster je Planschlüssel entfernt): nicht erkannt. Das Fenster einer Darstellung
    hängt nur von ihrer eigenen Kette ab, deren Teil-Auswahl Teil des Schlüssels ist; ein Ausschluss einer Projektion ergibt
    kein Fenster statt eines anderen. Es ist kein Eingabefall bekannt, der den Zweig erreicht – defensiver Zweig, **nicht als
    äquivalent bewiesen**. First-wins im Stückabgleich prüft P8a (erkannt).
- **Portierte Ersetzungstexte** (Code durch die Korrekturen geändert, semantische Schwächung nachvollziehbar rekonstruiert,
  Kommentar `PORT` im Prüfer): N4, N5, OM1, OM3, OM3b, OM4, OM5; OM2 zusätzlich als OM2s. Keine Mutation wurde stillschweigend
  entfernt. M5 ist seit P0-A durch MB3b ersetzt (damalige Codestelle existiert nicht mehr, `P0A-AUTH-PROBE-NOGO-FIXES.md`) und daher nicht Teil der 22.

**Lauf 1** (an `5ca0f22`, vor `c525ddd`): 50 Mutationen, 45 erkannt; nicht erkannt OM2, P3a, P6, P7a, P8b. Folgen: P3a deckte
eine echte Testlücke auf (Testuhren nur deckungsgleich oder Wanduhr hinterher) → neuer Fall B3-35/36; P6 war im Lauf durch
„Pflicht s08 … Projektion m:1 – 0 Treffer“ (OK in CTRL, FAIL im Mutanten) erkannt, die Zusicherung war nur nicht benannt → in
der Erwartungsliste nachgetragen (Abweichung, Abschnitt 17); OM2 siehe oben. Lauf 2 wiederholt **alle** Mutationen und die
Kontrolle am End-Stand.

| ID | Mutation | Diff-SHA-256 | aktiviert (Stellen) | erkennende Zusicherung (Prüfer Mutant-Ergebnis · Zusicherung) | erkannt | aufgeräumt |
|---|---|---|---|---|---|---|
| M1 | claimed-file wie file behandelt | `cff270221a4d6c1d1d9121b99168f92de4193ff86ee63f04227a6a75fbdcfe49` | ja (2) | `nocors` 5/16 · „A1 .mp4-HLS ohne CORS: 0 MPD-Kind-Abrufe, kein Originalstart, kein Seek“ | **ja** | ja |
| M2 | Same-Site-Grenze aus (Hintergrund + Inhaltsskript) | `23cdca40efa1b4a3711fa8032fd8306fb2c044ed1d185dd81e2806e308c28c69` | ja (2) | `atpe` 33/35 · „E5: andere Site – kein angemeldeter Abruf, keine Cookies von Kadri an die fremde Site, kein eigener Start“<br>`probe` 51/55 · „kein Abruf: andere Site“ | **ja** | ja |
| M3 | Lesegrenze 4096 B aufgehoben | `d255f05f45b402cdb9ab00b514461b3722c52f08a8d5ec598ef11717334ce193` | ja (2) | `probe` 53/55 · „Range ignoriert (32 MiB in 64-KiB-Stücken): nach dem ersten Stück abgebrochen, Leser beendet, kein Vollpuff…“ | **ja** | ja |
| M4 | Probe folgt Weiterleitungen | `3064421fa447f66e49b1ba037134ff5f105bf273752b67d4db36cfb42dad87a8` | ja (1) | `probe` 54/55 · „gleiche Site (Subdomain): genau ein Abruf, GET, nur Range 0-4095, credentials include, redirect error, no-s…“ | **ja** | ja |
| M6 | Gedächtnis liefert positive Typen | `3bcc8d2c89f40e06d3b8b0a2aed40be0928537b02649bf704e89d0a046f6cfeb` | ja (1) | `nogo` 17/19 · „B-1 verzögerte positive Antwort während Dokumentwechsel: neuer Vorgang nicht freigegeben“<br>`probe` 45/55 · „Gedächtnis nach Erfolg (file): zweiter Versuch (anderes Dokument, Fragment) ohne Abruf, nie ein früheres file“ | **ja** | ja |
| M7 | Same-Site-Prüfung im Inhaltsskript aus | `dee1fad56c8aa764d4d58c0375b0924d76210b82aa225e2e3b8f7afa72ab4448` | ja (1) | `atp` 21/22 · „K4: andere Site – kein Hook-Aufruf, kein eigenes natives Laden“ | **ja** | ja |
| M8 | Probe mit Cookies trotz anonym | `f5cdc0a4cafc32641c7161997c6189bfd400d1c23f995105dee75305506c5776` | ja (2) | `probe` 51/55 · „kein Abruf: andere Site“ | **ja** | ja |
| M9 | resetHeaders erst nach dem Lesen des Körpers | `503f5af6e3e30f72064bf5f16950f06d95cd2252196afcb239bff6f792377e84` | ja (2) | `m9` 20/27 · „B Ausnahme der Probe endet mit dem Kopf (≤ 600 ms danach), nicht mit dem verzögerten Körper“; „B nach dem Kopf keine Ausnahme mehr während der Körperverzögerung“; „F Gate während des Body-Reads frei: konkurrierende Probe B erreicht den Server vor dem Ende des verzögerten…“ | **ja** | ja |
| M9b | Regel 80 nach dem Abruf nie zurückgesetzt | `05e0d16393c461eed224a377f815407a16dca2aac0d1530cde5e01fa14fa798b` | ja (1) | `m9` Abbruch nach FAIL (exit 1) · „A Ausnahme A steht ab spätestens der Ankunft und endet höchstens 600 ms nach dem Kopf (nicht später)“<br>`probe` 50/55 · „nach dem Abruf: keine temporären Regeln, Regel 80 ohne Ausnahme“ | **ja** | ja |
| M10 | Schema-Grenze aus | `c1a10990d514516f129e09a94b1ab8cdd8b03ab12e5820d35049352dca8826f5` | ja (2) | `probe` 53/55 · „kein Abruf: https-Seite, http-Quelle (Herabstufung)“ | **ja** | ja |
| MB1a | Gedächtnis speichert/liefert file | `33527fecfd134e42d549a2787adc4cd45c042e2dfb6deda639ab9ddaf28ba04f` | ja (2) | `nogo` 17/19 · „B-1 T2D Dokument B abgemeldet (Adresse liefert HLS, Variante als MPD bekannt): kein eigenes natives Laden, …“<br>`probe` 52/55 · „Gedächtnis nach Erfolg (file): zweiter Versuch (anderes Dokument, Fragment) ohne Abruf, nie ein früheres file“ | **ja** | ja |
| MB1b | positiver Typ dokumentweit gemerkt | `fda5481112eb5a77930c29ebce034855a9cd08f88de53521eead653f294f9f21` | ja (1) | `apb` 7/9 · „B-1 gleiches Dokument: zweiter Öffnungsvorgang erhält keinen alten Dateibeleg – kein eigenes natives Laden,…“ | **ja** | ja |
| MB2 | firstPartyContext immer wahr | `c9d3783cdf6577d9a498c9638f63969db9fef02e2e1e587a81e511787b7d7c4a` | ja (1) | `nogo` 13/19 · „B-2 T3P http, MP4 mit CORS (Probe lesbar, danach player-resolve): weder Typprobe noch player-resolve senden…“<br>`probe` 48/55 · „B-2 Typprobe abgelehnt ohne Abruf: iframe derselben Site unter fremder Hauptseite“ | **ja** | ja |
| MB3a | Budget je Vorgang nicht verbraucht | `d1c4af25da8d6554795789d514eb1788ec2e125435fbbab59c103718ba585f94` | ja (1) | `apb` 8/9 · „B-3: fünf Kandidaten mit demselben Schlüssel (nur Fragment verschieden) – höchstens eine angemeldete Probe“ | **ja** | ja |
| MB3b | alte Bindung srcOf(orig) ohne Budget | `f4aa7db74e3abfb189ccd093f3b7fc13819091d62de07c6c1ea0427ee348ca57` | ja (1) | `apb` 6/9 · „B-3 Rotation von orig.src über 120 Kandidaten: höchstens eine angemeldete Typprobe je Öffnungsvorgang“ | **ja** | ja |
| MB4 | Drosselung im flüchtigen Speicher statt storage.session | `93d03a50e8bacaebc50869310337f856918a13c5291dee061fe3ce2536a9c956` | ja (1) | `nogo` 18/19 · „B-4 T5: angemeldete Versuche 1 → 0 → 0 über einen echten Neustart des Service Workers“<br>`probe` 52/55 · „B-4 Sitzungsspeicher ohne Adresse, Query, Cookie oder positiven Typ“ | **ja** | ja |
| MA1 | authFile ohne Typprüfung als file | `1edb5494b5f80354bdb0171c0a791762c7ec3b9d59370b7a9224378ce5c94162` | ja (1) | `atp` 21/22 · „K1: späterer HLS-Beleg nach angemeldetem Dateibeleg – kein Originalstart“ | **ja** | ja |
| MA2 | authFile über Vorgänge hinweg übernommen | `08b7509e2b9e1e482d4bb4283b60e5ad953df91b7005f5ff8a273e8d7cd573e9` | ja (2) | `apb` 8/9 · „B-1 gleiches Dokument: zweiter Öffnungsvorgang erhält keinen alten Dateibeleg – kein eigenes natives Laden,…“<br>`atp` 21/22 · „K5: früherer, während seines Vorgangs gültiger Dateibeleg gibt den neuen Vorgang derselben Adresse nicht fr…“<br>`nogo` 18/19 · „B-1 gleiches Dokument, zweiter Öffnungsvorgang nach Abmelden: kein früheres file, kein eigenes natives Lade…“ | **ja** | ja |
| MA3 | sender.origin 'null' zugelassen | `cca68de01f5e4e00e3bc4cfaec6b025e189368315f4161f89df86a62045039d0` | ja (1) | `probe` 53/55 · „B-2 Typprobe abgelehnt ohne Abruf: Hauptfenster mit opaker Herkunft (Sandbox)“ | **ja** | ja |
| MA4 | Produktfassung mit offenem Shadow-DOM | `af67d12af1ed04f77f4e2ae00945ceba0bd2ef0df0ac9fc262619649178d77e4` | ja (1) | `prodext` 3/6 · „MA4 Produktfassung: geschlossenes Shadow-DOM, keine Testmarkierung im gebauten Inhaltsskript“ | **ja** | ja |
| MA5 | Regel 80 fehlt nach SW-Neustart | `04aea0791164735ebb239317dc12945fd6e8250b5ff9505ef512bf46c0c8b26c` | ja (3) | `dnr` 4/5 · „MA5: nach dem Neustart des Service Workers (ohne weiteren Kadri-Abruf) ist die Ausnahme der Kopfphase entfernt“<br>`probe` 54/55 · „MA5 Regel 80: Ausnahme der Kopfphase stand (Voraussetzung) und ist nach dem Start des neuen Hintergrunds en…“ | **ja** | ja |
| MA6 | Reservierung ohne Serialisierung | `932d2a2c32b875ec5e547429fb99702905715fe644d1ea1ea1058fccffff8355` | ja (1) | `probe` 53/55 · „B-4 4 gleichzeitige Reservierungen bei asynchronem Speicher (15 ms): genau ein Abruf, genau eine file-Antwort“ | **ja** | ja |
| N1 | veralteter eigener Kandidat akzeptiert | `7c5d125108a12b841f0ee0578f4609605a2015b6eea83e34b4a84ce3a019e015` | ja (1) | `fresh` 24/32 · „B2 Komparator: eigener Kandidat veraltet (nicht mehr gebunden), Fremd-MPD frisch, aber ungebunden – nicht m…“ | **ja** | ja |
| N2 | Nachprüfung nach der Planantwort fehlt (Knopf und Player) | `890290d0f2a52f46ae9b98842b542c9802b70e208ea411c2eb62cef18dce827b` | ja (2) | `fresh` 27/32 · „B2 Knopf: Wechsel während der Planantwort – 1 dashplan, 0 dashstart, keine Auswahl“; „B2 Player: Wechsel während der Planantwort – 1 dashplan, 0 dashstart, keine Auswahl“ | **ja** | ja |
| N3 | Fremdkandidat ersetzt eigene Frische | `2a0f6ac79ce318e6eed51aa58e4c61c09d41c2de1843e235d355649f7d5c6ccc` | ja (1) | `fresh` 30/32 · „B2 Komparator: Fremd-MPD inzwischen gebunden, eigener Kandidat veraltet – fremde Frische ersetzt die eigene…“ | **ja** | ja |
| N4 | 500-ms-Rückdatierung (PORT: in dashEpochNew) | `bd0612276f66d5984f085bf725ea1cbd39d736db7aef8b4736361ac5a7427467` | ja (1) | `b3dev` 29/35 · „B3-01 Epochenbeginn 10000, Anfragen 9600/9700/9800 (+50) – 0 Treffer, keine Bindung“<br>`epoch` Abbruch nach FAIL (exit 1) · „loadstart selbst gesehen: Epoche „loadstart“, Beginn = loadstart (ohne Rückdatierung), sicher – {"from":170…“ | **ja** | ja |
| N5 | Ankunftszeit statt Anfragebeginn (PORT: statt dashHitAdmit) | `9b9a222806b6f2c121be050d4689ab498657f2751764f2801eccd312fd293b36` | ja (1) | `b3dev` 30/35 · „B3-02 Anfragebeginn vor, Antwort (verspätet) nach der Grenze – 0 Treffer“<br>`bind` Abbruch nach FAIL (exit 1) · „Epoche: vor Beginn angefragt, danach angekommen → zählt nicht (keine-treffer) – {"ALT":{"state":"bound","re…“ | **ja** | ja |
| N6 | obere Segmentplangrenze fehlt | `736c9b04978dd7992c44dcd36b97e473e37c66cc5c6539bf30a5c5f56ea37888` | ja (1) | `fp` 31/32 · „P0-B B4: Plan mit 10 Stücken (PT40S / 4 s, startNumber 1) – s00010 ja, s00011/s00012 (hinter dem Plan) und …“<br>`planhelper` 516/565 · „s02-text-image-first.mpd: PLAN – kein Treffer außerhalb des zulässigen Helper-Plans (Treffer 26, außerhalb …“<br>`planwin` 19/28 · „B4 g02: Planfenster aus dem Modell – Stücke 1–5 (Index 0–4) zählen, 6/7/8 nicht“; „B4 g02: 6, 7, 8 (außerhalb des Plans) – keine Treffer, keine Folge“ | **ja** | ja |
| N7 | untere Grenze des Periodenfensters fehlt | `5261a5c7411b868b7222adf247a600f220e1828aef0bd002b7967c949a2511c7` | ja (1) | `planhelper` 563/565 · „s05-time-r-1.mpd: PLAN – kein Treffer außerhalb des zulässigen Helper-Plans (Treffer 26, außerhalb 1, zuläs…“<br>`planwin` 25/28 · „B4 Periodenfenster first>0 (PTO 8, startNumber 10): nur 12, 13, 14 im Plan; 10, 11, 15 nicht“; „B4 falsche Periodenposition: 11 (vor dem Periodenfenster) zählt nicht – 11, 12, 13 ergeben keine Folge“ | **ja** | ja |
| N8 | mehrdeutige Alternative als eindeutig | `6676aa7d45932d3fb931b56dd8871d7da4768ac2ab7f538708fbe17d6cfa1bdc` | ja (1) | `alt` 11/12 · „… CDN-Wechsel innerhalb einer Folge (Stück 1–2 von A, 3–4 von B) → nicht gebunden (alt-mixed), kein Angebot“ | **ja** | ja |
| OM1 | Epochenvergleich in dashOfferStill entfernt (PORT: inkl. gen/safe) | `4b770b9eda1a8f5c0a6b5d5a251ab5ecb4822e10b065929212ccc4f50b767506` | ja (1) | `fresh` 24/32 · „B2 Komparator: Quellenwechsel (neue Medienepoche am selben Element) – nicht mehr frisch“; „B2 Komparator: neue Medienepoche mit IDENTISCHEM at/by, aber neuer Generation (z. B. zwei Wechsel in dersel…“ | **ja** | ja |
| OM2 | Audit-Originaltext: Start ohne Scope (seit F-B2-1 fail-closed) | `e422456feaaa176b4e912bdac91fcc568d105919795b9d6e73fde19660a3af12` | ja (1) | `fresh` 31/32 · „B2 Knopf: durchgehend gültig (Gegenkontrolle) – 1 dashplan, 1 dashstart“ | **ja** | ja |
| OM2s | Rekonstruktion OM2: Scope sieht den Ablaufabbruch nie | `7e6f0ee0d660fc11ea2ea1ae9cd9809da24034671f0e005d366d8716bbfe56af` | ja (1) | `fresh` 31/32 · „B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2) – 1 dashplan, 0 dashstart“ | **ja** | ja |
| OM2b | Player: Frischeprüfung vor „läuft schon“ entfernt | `ca29c3055b06d46d875ae3025da38d79ba08756c8d04f5016ec68667691eaa5e` | ja (1) | `fresh` 31/32 · „B2 Player: „läuft schon“ nach Verfall während der Planantwort – laufender Auftrag wird nicht übernommen“ | **ja** | ja |
| OM3 | Grenze s >= from (PORT: in dashHitAdmit) | `b6563a0f265e02c254b690918d66ead1c7fd5dcb736b126192312cd858c7f4f2` | ja (1) | `b3dev` 33/35 · „B3-03 Anfragebeginn exakt auf der Grenze (s == from) – 0 Treffer“<br>`contract` 21/23 · „046 Diagnose: Anfragebeginn exakt auf der Grenze zählt nicht (E2 nicht „anderer Server“, Medienabruf unsich…“; „040 played: Stück exakt auf der Grenze zählt nicht, knapp danach zählt“ | **ja** | ja |
| OM3b | Diagnose src/046 zählt 1 s vor der Grenze (PORT) | `77da81c2990e183fde6ebd82ebef431b13def92f5887c67fa3b6dc279857072d` | ja (1) | `contract` 22/23 · „046 Diagnose: Anfragebeginn exakt auf der Grenze zählt nicht (E2 nicht „anderer Server“, Medienabruf unsich…“ | **ja** | ja |
| OM4 | loadstart am sicheren Element ohne neue Epoche (PORT) | `027954c148d17884f9648475e3cc9db494fe1f82773307cf69910ae88a5dcff9` | ja (1) | `b3dev` 29/35 · „B3-06 identische Stücke in zwei Epochen – nur der Abruf der neuen Epoche zählt (1, keine Bindung)“<br>`epoch` Abbruch nach FAIL (exit 1) · „neues loadstart (neue MediaSource im selben Element): neuer Beginn, neue Generation – {"from":1700000001000…“ | **ja** | ja |
| OM5 | Fenster der Darstellung 0 für alle (PORT: Planschlüssel) | `cc059eb242f18f5d785b1c27493da43997c3599d9c770dd87dc0153dbce745e3` | ja (1) | `planhelper` 546/565 · „s02-text-image-first.mpd: COMPL – jede eindeutige Planadresse wird zugeordnet (10 eindeutig, fehlend 10)“<br>`planwin` 27/28 · „B4 Nummerierung: Ton 8 und 10 → Darstellung 1 (Position 7, 9); Ton 11 und Bild 8 außerhalb; Bild 5 → Darste…“ | **ja** | ja |
| OM6 | Alternative nicht an den Treffer geheftet | `ea688bdc5db5636b82317b9e1fde5de2cff537fa239f2e71ad6fdfb95dfa8b0a` | ja (1) | `alt` 6/12 · „… gleiche Pfade auf der ERSTEN Alternative → bound, Auswahl m:0 (Hosts werden nicht gleichgesetzt)“ | **ja** | ja |
| P1 | alte Epochenidentität wiederverwendet (gen nicht erneuert) | `aad2d1b6692a87da8dd335140777c27844418869ebe0931e84e2e6aa04c109d3` | ja (1) | `b3dev` 30/35 · „B3-14 zwei Wechsel in derselben ms – jede Epoche hat eine eigene Generation“<br>`epoch` Abbruch nach FAIL (exit 1) · „neues loadstart (neue MediaSource im selben Element): neuer Beginn, neue Generation – {"from":1700000007000…“ | **ja** | ja |
| P2 | kadri-ls datiert die Epoche zurück | `a8670e546dc5029c2fe1ae3facd0edbc74dd999d4c1bd2298a7188a911d0af45` | ja (1) | `epoch` Abbruch nach FAIL (exit 1) · „… eine (frühere) Meldung von page.js ändert nichts daran“ | **ja** | ja |
| P3a | Wanduhr statt Dokumentachse im Entscheider | `0accf49deb16eb067026bf4b014b13d0b70cbbdddde54f5302952d66bc086518` | ja (1) | `b3dev` 33/35 · „B3-35 Achsen: Date.now 2 s vor der Dokumentachse – Antwortende in der Zukunft der Dokumentachse zählt nicht“; „B3-17 Wanduhr −2 s (Testuhr): neues Medium erkennbar neu (Generation/at verschieden), Stücke danach zählen (3)“<br>`bind` Abbruch nach FAIL (exit 1) · „3 aufeinanderfolgende Stücke derselben Darstellung, kürzlich: bound (stueckfolge) – {"state":"ambiguous","r…“ | **ja** | ja |
| P3b | Wanduhr statt Dokumentachse in der Ebenen-Diagnose | `46e8df4bc6c7de0005f748da1bdad0f09e11cc177789b479b18d89bdc1e907c7` | ja (1) | `contract` 21/23 · „046 Diagnose: Antwortende in der Zukunft zählt nicht“; „statisch: src/046 dashLevelsFor ohne Date.now (Dokumentachse dashNow)“ | **ja** | ja |
| P4 | zukünftige Antwortenden akzeptiert | `2718a3410833d2c1d5fe9bb58a8169abd531a1c9346db5b70b5dc9b7384697b1` | ja (1) | `b3dev` 31/35 · „B3-29 Antwortende in der Zukunft (t > jetzt) – 0 Treffer (keine Zukunftstoleranz)“; „B3-31 gemeinsamer Evidenzvertrag dashHitAdmit vorhanden und exakt (Grenze, Achse, Zukunft, fehlende Werte)“<br>`contract` 21/23 · „046 Diagnose: Antwortende in der Zukunft zählt nicht“; „040 played: Antwortende in der Zukunft zählt nicht“ | **ja** | ja |
| P5 | fehlender Scope gilt als gültig | `70b80f5f09b7f21697787f94f93a83fee60252808f682f5a69f55787f2d2d8f1` | ja (1) | `fresh` 31/32 · „B2 Komparator: scopeOk fehlend/fehlerhaft/werfend/falsch – immer abgelehnt (Kontrolle mit gültigem Scope: f…“ | **ja** | ja |
| P6 | falsche Projektionszuordnung (Fenster der ersten Projektion) | `1c864a0675e09f2d53269a0c65aaaa26fefed9aa193a90fe21af465eae6c764c` | ja (1) | `planhelper` 564/565 · „Pflicht s08-alt-urilength: Projektion m:1 (uri-length, vom Helper ausgeschlossen) – 0 Treffer“ | **ja** | ja |
| P7a | abgelehnte Projektion (Gate nicht ok) in take() | `463c2cc4ea1050c13e84772c8e7fe03254aeaec7c21c07987cfbdae7e251e835` | ja (1) | keine benannte Zusicherung FAIL (Prüfer: `fp` 32/32, `mpd` 63/63, `planhelper` 565/565) | **nein** | ja |
| P7b | Darstellungen außerhalb der Optionen erhalten Fenster | `df392111f17647e6f5aec72479632b382f62615f9752f0a9df60eb33610faf40` | ja (1) | `planhelper` 559/565 · „Pflicht s02-text-image-first: unzulässige Treffer (Text/Bild) 14 → 0“; „Pflicht g10-avc-and-hevc: unzulässige Treffer (HEVC) 5 → 0“; „s02-text-image-first.mpd: PLAN – kein Treffer außerhalb des zulässigen Helper-Plans (Treffer 24, außerhalb …“ | **ja** | ja |
| P8a | first-wins im Stückabgleich | `1823849a6b6b9102613dc9dbc2a5ed5c89e72e888935a9759e8c86d94bde1d1e` | ja (1) | `planhelper` 563/565 · „s15-cross-alt-ambiguous.mpd: AMBIG – keine Zuordnung mehrdeutiger Adressen (kein first-wins)“; „Pflicht s15: mehrdeutige Adresse q/<n> (Video unter q, Ton unter q) – nie zugeordnet“ | **ja** | ja |
| P8b | first-wins bei widersprüchlichen Fenstern je Planschlüssel | `b359a6b6c9becbc8b106b746b91d958f6635a3588adf51183e26f2a42fbd28fd` | ja (1) | keine benannte Zusicherung FAIL (Prüfer: `planhelper` 565/565) | **nein** | ja |
| P9 | Planfenster trotz vollständiger Planablehnung | `7bebb2d85b0733e2e4ce90302f04e1a48700d0be105de48375f7feec84d218ae` | ja (1) | `fp` 31/32 · „P0-B NO-GO B4: dasselbe MPD ohne Tonspur (Helper: kein Plan) – nichts indiziert, kein Treffer“<br>`mpd` 61/63 · „P0-B NO-GO B4: SegmentList-Fixture mit HE-AAC (kein zulässiger Helper-Plan) – nichts indiziert, kein Treffer“<br>`planhelper` 499/565 · „s01-two-periods.mpd: REJECT – Plan in jeder Projektion abgelehnt (error:dash-multiperiod) → keine Planfenst…“; „Pflicht s01-two-periods.mpd: Plan abgelehnt → 0 Treffer (keine Planfenster)“; „Pflicht s09-collision.mpd: Plan abgelehnt → 0 Treffer (keine Planfenster)“ | **ja** | ja |

## 9. M9 – Lebensdauer der DNR-Ausnahme und des headerGate (§9)

`chrome/background.js` ist **unverändert**. Neuer E2E-Prüfer `tests/test_p0b_m9_header_lifetime_ext.py` am echten Typprobe-Weg
der gebauten Testfassung: Die Extension-Seite liest `declarativeNetRequest.getSessionRules` alle 20 ms (Regel 80
`excludedRequestDomains`, temporäre Regeln 1000–900000); der Testserver (`tests/auth_probe_servers.py`, neu: Kopfzeitpunkt
`th`, Modus `ext=slowbody`) protokolliert Ankunft und Kopfzeitpunkt jedes Abrufs. Zeiten in ms relativ zur Ankunft von A
(Messung der Vollregression am End-Stand):

| Fall | Ablauf | gemessen | Zusicherung |
|---|---|---|---|
| A | Kopf von A 4 s verzögert, Probe B (andere Site) in der Kopfphase getippt | Ausnahme A `[13, 4014]`, Kopf A 4000; B kommt bei 4015 an, Ausnahme B `[4014, 4533]`, Kopf B 4516 (eine weitere kurze Ausnahme für A bei 4533 gehört zum Folgeabruf 0-1 mit eigenem Kopf) | Ausnahme endet ≤ 600 ms nach dem Kopf; B erst nach dem Kopf von A (Gate); nie zwei Ausnahmen gleichzeitig |
| B | Kopf sofort, Körper 4 s verzögert | Ausnahme der Probe nur in der Kopfphase; `[4026, 4045]` = Folgeabruf 0-1 mit eigenem Kopf | keine Ausnahme während der Körperverzögerung |
| C | Tab in der Kopfphase geschlossen | Schließen 1483, Ausnahme bis 1506 | ≤ 1000 ms nach dem Abbruch entfernt |
| D | Kopf 13 s verzögert (> Probenzeitlimit 10 s), Probe B konkurrierend | Ausnahme A `[0, 10002]`; B Ankunft 10005 | endet am Zeitlimit, Gate dann frei |
| E | Worker-Stopp in der Kopfphase, Wecken ohne Kadri-Abruf | Stopp 1485, Ausnahme bleibt im gestoppten Zustand, Wecken 4541, entfernt 4568 (27 ms danach, Start-netGuard) | ≤ 1600 ms nach dem Wecken, kein weiterer Abruf |
| F | Körper 5 s verzögert, Probe B **während des Body-Reads** | Ausnahme A nur `[−1, 23]` (Kopfphase); B Ankunft 977, Körperende A 5000 | Gate im Body-Read frei |
| G | Tab im Body-Read geschlossen (1005), danach Probe B (Tipp 1970) | B Ankunft 1990; keine Ausnahme für A nach dem Kopf | Gate nach dem Abbruch frei |
| H | Worker-Stopp im Body-Read (1017), Wecken (3073) | keine Ausnahme nach dem Kopf; nach dem Wecken Regel 80 ohne Ausnahme, keine temporären Regeln, kein weiterer Abruf | – |

Ergebnis: Basis `085c79d` und End-Stand je **27/27**. Ausnahme und Gate enden 12–33 ms nach dem Kopf, dem Abbruch bzw. dem Wecken; eine
konkurrierende Probe startet 10–15 ms nach dem Kopf der vorigen. **Kein neuer Produktbefund.** Beobachtung (kein Befund,
bekannt): das 10-s-Probenzeitlimit schließt die Wartezeit in der Gate-Warteschlange ein; die SW-Stopp-Persistenz bis zum
Wecken ist aus P0-A bekannt (MA5). Die M9-Mutation wird jetzt durch diesen Prüfer erkannt (Abschnitt 8) – sie wird also
nicht mehr als äquivalent geführt.

## 10. Diagnose- und Matrixbefunde

### 10.1 `test_dash_msg.py` – 3 FAIL, geklärt, benannter Blocker

Fall a (MPD **ohne** `.mpd`-Endung): Es fehlen der Diagnoseeintrag `dash:manifest`, die Manifestzeile und die Ebenen-Zeile.
Das Menü ist korrekt. Ursache per `git bisect` (zwischen `14891f1` gut und `852efad` schlecht): **`bc830c8`** „fix(media):
gelesene MPD-Identität über Cacheverdrängung erhalten“ – das P0-A-Identitätsveto in `src/040 addSource` registriert eine
Netzquelle ohne belegte MPD-Identität nicht mehr, also fehlt der Diagnoseblock. Es ist weder Fixture-Timing noch fehlende
Kandidatenevidenz aus B2–B4 noch eine falsche Testannahme über DASH; eine Korrektur läge im P0-A-Identitätspfad (src/040,
Quellenregistrierung) und damit außerhalb der B2–B4-/Diagnosegrenze. **Nicht behoben, Test unverändert, ausdrücklich
benannter Blocker.** End-Stand: 20/23 (dieselben drei Assertions wie an der Basis).

### 10.2 Playermatrix b1/b2/c2 (F-T-5)

Worker-`fetch`, MediaSource im Worker und `srcdoc`-Player liefern ohne Hooks, Worker-Instrumentierung oder eigene
Netzanfragen **kein** DASH-Signal an Kadri (keine Resource-Timing-Einträge im Dokument, kein gelesenes Manifest). Die alte
Erwartung `E1/unread-invisible` mit „DASH vermutet – Manifest nicht lesbar“ setzte eine Information voraus, die Kadri nicht
zuverlässig besitzt; sie war schon an `085c79d` nie erfüllt. Neuer Diagnosevertrag (wie g1): keine DASH-Aussage (keine
`DASH-Ebenen`-/`DASH-Stückprüfung`-/`DASH-Manifest`-Zeile, kein „DASH“ im Menü), allgemeiner Hinweis „Keine speicherbare
Videodatei erkannt – Video abspielen und erneut tippen“, keine Bindung, kein Angebot, kein Helfer-Plan. Positivkontrollen
bleiben die sichtbaren Szenarien (a1, d*, e*, r*, p1), Negativkontrolle g1. Dieser Vertrag ist eine **Erwartungsänderung**
(Abschnitt 17).

### 10.3 Playermatrix vollständig

Nenner: an `085c79d` **324/331** (g1/h3 nie erzeugt; b1/b2/c2 alte Erwartung). Nach F-T-4 (g1/h3 tatsächlich erzeugt und
geprüft; Einzellauf g1+h3 19/19) und dem neuen b1/b2/c2-Vertrag sind die Nenner nicht direkt vergleichbar.

| Stand | Ergebnis | FAIL |
|---|---|---|
| `085c79d` | 324/331 | g1/h3 fehlen; b1/b2/c2 je 2 (alte Erwartung) |
| `852efad` (B4, vor dem neuen b1/b2/c2-Vertrag) | 335/343 | b1/b2/c2 je 2 (alte Erwartung); r2 2 (Lastschwankung, siehe unten) |
| **End-Stand** | **346/346** | 0 |

d6/e1/s1 (frühere Umgebungsfehler) laufen mit den gepinnten Bibliotheken ohne FAIL. **r2** (Wettbewerb zweier MPDs): einmal
unter paralleler Last `E2/element-unproven` statt der erwarteten Ebene `E2/competing`; Einzelwiederholung je 4× an `852efad` und `085c79d` jeweils
10/10 – zeitabhängig, keine deterministische Produktabweichung. Am End-Stand (serielle Vollmatrix) r2 grün: `E2/competing`, „Mehrere Streams passen“.

**p1** (mindestens fünf unabhängige Läufe je Stand; Wartebedingung „Player hat ≥ 5 Stücke geladen“ beobachtet den Player,
nicht den zu beweisenden Produktstatus):

Ergebnisse in Abschnitt 11: End-Stand und `085c79d` je fünf zusätzliche Läufe, alle 11/11, jeweils „Netzfolge passt
(stueckfolge)“ mit Treffer 6, längste Folge 3; ohne Bindung als Freigabe und ohne Angebot (P0-A).

## 11. Vollregression am End-Stand `c525ddd` (§12)

Ein Lauf, seriell nach dem Mutationslauf 2 (keine parallele Last), Worktree des End-Stands, frisch gebaute Test- und
Produktfassung (Baumhashes Abschnitt 1). Protokollordner lokal `logs/fin`.

**Chromium-Komponenten** (32 Programme, alle Exit 0, zusammen **650/650**): capture_fallback 14, frame_share 20, hls_variant 13,
manifest_identity 13, native_hls 30, nocors_type 16, page_link_budget 12, player_classification 8, preview_alt 5,
redirect_prov 20, source_type 26, type_eviction 13, type_overflow 7, p1_external_seek 7, handback_seek 9, hls_reparse 9,
media_playlist 6, probe_lifecycle 14, stall_watch 7, p2_hls_url_length 9, p2_probe_effects 6, auth_type_probe 22,
auth_probe_binding 9, dash_wrong_video 25, dash_mpd 63, gate 122, fp 32, backfill 23, alt 12, urlparam 32, start_unknown 18,
plan_window 28.

**Erweiterung (echter Service Worker, Desktop-Helper-Harness am Pin):**

| Prüfer | Ergebnis |
|---|---|
| `test_p0a_auth_nogo_ext.py` | 19/19 |
| `test_p0a_auth_dnr_ext.py` | 5/5 |
| `test_p0a_auth_type_probe_ext.py` | 35/35 |
| `test_p0a_nocors_extension.py` | 2/2 |
| `test_p0a_auth_prod_ext.py` (**Produktfassung**) | 7/7 |
| `test_basic.py` | 7/7 |
| **`test_mp4.py`** (Datei unverändert gegenüber `f6a0d75`) | **143/143** |
| **`test_mp4.py` mit ursprünglichem `common.py`** (`f6a0d75`, SHA-256 `22b803ea4458c6feffae7ceb822398a9ba75583df870347041d05acd7754f3fa`) | **143/143** |
| `test_hls.py` | 24/24 |
| `test_frame_ui.py` | 61/61 |
| `test_direct_dl.py` | 87/87 |
| `test_dash_bind.py` (inkl. `few`, `fewpre`, `lsfake`) | 30/30 |
| `test_helper.py` (Desktop-Helper-Harness) | 18/18 |
| `s3d_dash_page_e2e.py` / `s3d_dash_page_redirect_e2e.py` | 10/10 / 17/17 |
| `test_p0b_m9_header_lifetime_ext.py` (neu) | 27/27 |
| `test_dash_dl.py` | **29/29** (kein SyntaxError mehr) |
| `test_dash_msg.py` | **20/23 – FAIL**, Exit 1: dieselben drei Assertions wie an der Basis, Ursache `bc830c8` (Abschnitt 10.1) |

**Helper-Referenzrechnung:** `dash_plan_helper_check.py` **565/565** (109 MPDs, echte Helper-Klassen am Pin).
**Auditprüfer** `82ffe8c`: `x_b1_e2e.py` (alle 7 Varianten) **70/70**, `x_b2_async.js` **26/26**, `x_b3_epoch.py` **9/9**,
`x_b4_planwin.py` **81/81** (INFO-Verstöße 0 in allen 39 MPDs). Auditprüfer `fee02fc`: `x_bridge_audit.js` **14/14**,
`x_audit_ext.py` **12/12**.

**Node** (`tests/*_check.js`, `tests/channel/*_check.js`, seriell wegen fester Ports; 43 Programme, **alle Exit 0**), u. a.:
`dash_epoch_b3_check` 35/35, `dash_fresh_check` 32/32, `dash_evidence_contract_check` 23/23, `dash_bind_check` 34/34,
`dash_epoch_check` 13/13, `type_probe_bridge_check` 55/55, `guard_check` 23/23, `ff_net_check` 19/19, `dash_unit_check`
104/104, `hls_unit_check` 97/97, `hls_integration_check` 109/109, `download_unit_check` 143/143, `dash_message_check` 64/64,
`media_registry_check` 140 Checks. **Kanal-Mutationsprüfer** `channel_mutation_check`: PASS, 53 Mutanten – mit Build-
Vorbedingung (`node tools/build.js --test` unmittelbar davor, Exit 0). **Vertraulichkeitsprüfung** `confidential_names_check`:
PASS, 1362 verfolgte Dateien. `exit_contract_check.py` 29/29. Weitere Prüfer mit eigenem Abschluss: `s3d_dash_page_check.py`,
`p4_device_page_check.py`, `media_fixture_match.py` je PASS (Exit 0).

**Playermatrix** (gepinnte Bibliotheken): **346/346**, Exit 0 – inklusive g1/h3 (erzeugt, erreicht, geprüft), b1/b2/c2 nach
neuem Vertrag, d6/e1/s1, r2 (E2/competing wie erwartet). **p1**: je fünf unabhängige Läufe an End-Stand und Basis `085c79d`,
alle 11/11:

| Stand | Läufe | Ergebnis je Lauf |
|---|---|---|
| End-Stand | 5 + 1 (Vollmatrix) | 11/11 · „Netzfolge passt (stueckfolge)“, Treffer 6, Darstellungen 2, längste Folge 3 |
| `085c79d` | 5 | 11/11 · dasselbe Ergebnis |

In jedem p1-Lauf: keine Bindung als Freigabe, kein Angebot, kein Helfer-Plan (P0-A).

## 12. P0-A bleibt unangetastet (§11)

| Nachweis | Ergebnis |
|---|---|
| 0 produktive DASH-Angebote, 0 Plan-/Startbefehle, 0 Helfer-Abrufe, 0 Aufträge, 0 neue Dateien, Helfer-Journal unverändert | `x_b1_e2e.py` alle **7 Varianten** (70/70); jede Matrixszene „Kein Helfer-Plan, neuer Job oder Datei“ und „keine Bindung, kein DASH-Angebot“ (346/346) |
| keine Umgehung über MP4/HLS/externe App/Browser-Download/Teilen | `test_p0a_auth_nogo_ext.py` 19/19, `x_audit_ext.py` 12/12, `test_direct_dl.py` 87/87, `test_frame_ui.py` 61/61 |
| keine neue authentifizierte Anfrage | `chrome/background.js` und `firefox/` unverändert; Produktdiff ohne `fetch`/`XMLHttpRequest`/`helperDl`/`sendMessage`; `type_probe_bridge_check` 55/55, `test_p0a_auth_dnr_ext.py` 5/5, M9 27/27 (je Tipp genau die bekannten Abrufe) |
| kein neuer Freigabebeweis durch Seitenevidenz | `kadri-ls` nur Diagnose; synthetische Ereignisse nur restriktiv (B3) |
| keine neue MAIN-World-Instrumentierung | Produktdiff nur Listener für `loadstart`/`emptied` im Inhaltsskript (ISOLATED) an Dokument und Element; kein `page.js`/Prelude-, Manifest- oder Rechteänderung |
| MP4/HLS-Positivkontrollen | `test_mp4.py` 143/143 (zweifach), `test_hls.py` 24/24, HLS-Komponenten, `x_b1_e2e` „MP4 A bleibt wählbar“ |

## 13. Nicht ausgeführte und ungültige Tests

- **Kein** Prüfer endete am End-Stand mit INVALID (Exit 2) oder unvollständig (Exit 3). Einziger FAIL: `test_dash_msg.py`
  (3 Assertions, benannter Blocker, Abschnitt 10.1).
- **Nicht ausgeführt:** Gerätetests (Android-Helper, Android-Browser, Samsung Internet), Vivaldi, Firefox (inklusive
  `firefox_dnr_scope.py` und des Firefox-CI-Jobs), Safari; die GitHub-CI-Workflows (keine Ausführung im Rahmen dieses
  Auftrags); Release-/Signierungs-Workflows (verboten).
- **Ungültige frühere Läufe (nicht verwendet):** `matrix_full_INVALID_brokenplayers` (Phase 0, unvollständig entpackte
  Player – mit den gepinnten Bibliotheken wiederholt); der Mutationslauf 1 an `5ca0f22` (ersetzt durch Lauf 2 am End-Stand,
  Ergebnis in Abschnitt 8 dokumentiert); eine Vollregression an `5ca0f22` wurde nach dem Bau abgebrochen, weil `c525ddd`
  folgte (keine Ergebnisse verwendet). Ein Mutationslauf, bei dem `dash_plan_helper_check.py` mangels `KADRI_CHROMIUM`
  abstürzte, wurde verworfen und mit korrigierter Umgebung wiederholt (Absturz zählt ohnehin nie als Erkennung).
- **r2** zeigte einmal unter paralleler Last (Matrix an `852efad` neben anderen Läufen) `E2/element-unproven` statt
  `E2/competing`; Einzelwiederholungen 4× an `852efad` und 4× an `085c79d` und die serielle Vollmatrix am End-Stand: grün.
  Zeitabhängig, keine deterministische Produktabweichung.

## 14. Performance- und Funktionsauswirkungen

**Laufzeit/Speicher B4** (Chromium, `perf_b4.py`, je 5 Läufe; Projektionen = vollständige BaseURL-Kombinationen):

| Manifest | Projektionen | Zeit je Index (ms) | zulässig / Fensterschlüssel | Datensätze |
|---|---|---|---|---|
| 5 Video + 1 Ton, je 2 BaseURL, PT2H | 64 | 20–46 | 64 / 12 | 12 |
| dasselbe, PT10H (Helper lehnt ab: Größe/Journal) | 64 | 55–66 | 0 / 0 | 0 (fail-closed) |
| 7 Video + 1 Ton, je 2 BaseURL | 256 (> 64) | ≈ 1 | Abbruch bei > 64 (`planLimit`) | 0 (fail-closed) |

`dash_plan_helper_check.py`: 109 MPDs, Index je MPD höchstens 85.6 ms, Heap-Zuwachs höchstens 2.4 MB; Grenzfall 256
Projektionen 1.9 ms, 0 Datensätze. Keine unbeschränkte Segmentexpansion (Grenzen aus `DFP_LIM`/`DASH_IDX` unverändert).
M9: kein Laufzeiteffekt (Hintergrund unverändert).

**Funktionsauswirkungen (fail-closed):**
- B3: Ohne eigenes `loadstart` (nur `kadri-ls`) bleibt der Start unbekannt – keine Stückevidenz. Synthetische
  Medienereignisse der Seite machen die Epoche unsicher (0 Treffer bis zum nächsten echten Medienereignis). Vor dem `loadstart`
  vorgeladene Stücke zählen nicht (p1 weiterhin positiv: Treffer 6, längste Folge 3). Ein Rückschritt der Dokumentachse macht
  die Epoche unsicher.
- B2: Ein Aufrufer ohne Scope erhält nie „frisch“. Jeder Epochenwechsel (auch bei identischen Zeitstempeln) verwirft eine
  offene Auswahl.
- B4: Manifeste, die der Helper ablehnt, und Darstellungen außerhalb seiner Download-Optionen liefern keine Stückevidenz
  (E2/no-plan). Mehr als 64 Projektionen: keine Fenster. Mehrdeutige Adressen: kein Treffer.
- Unter P0-A sind Angebote, Pläne und Starts ohnehin gesperrt; die Auswirkungen betreffen nur Kandidatenevidenz und Diagnose.

## 15. Offene Restbefunde (fortgeführt, nicht korrigiert)

| Befund | Stand | Berührung durch B2–B4 |
|---|---|---|
| P2-1 TOCTOU zwischen Typprobe und Medienabruf | offen | nicht berührt (kein Code in `chrome/background.js`, src/040-Probe unverändert) |
| P2-2 Cookie-Kontext sämtlicher übriger Brückenzwecke | offen | nicht berührt |
| P3-1 `isTrusted` und Schutz vor Auslieferung der Testfassung | offen | nicht berührt; B3 nutzt `isTrusted` nur **restriktiv** (synthetische Medienereignisse beenden die Epoche, setzen nie eine positive Grenze) – kein neuer Freigabebeweis |
| P3-2 fehlende/inkonsistente Senderangaben | offen | nicht berührt |
| P3-3 Speicher-, Uhrzeit- und Datenschutzprobleme der Drosselung | offen | nicht berührt; B3 entfernt `Date.now` nur aus der DASH-Evidenz, die Drosselung bleibt wie sie ist |
| P3-4 Lebensdauer authentifizierter Dateibelege | offen | nicht berührt |
| Funktionsverlust beim Wiederöffnen | offen | nicht berührt |
| Doppelte authentifizierte Abrufe | offen | nicht berührt; M9 zeigt je Tipp Probe (0-4095) + Player-Auflösung (0-1) wie bisher |
| Fehlendes hartes Netzwerkdatenlimit | offen | nicht berührt |
| `test_dash_msg.py` 3 FAIL (Ursache `bc830c8`, Abschnitt 10.1) | **benannter Blocker** außerhalb der B2–B4/Diagnosegrenze | nicht durch B2–B4 verursacht |
| P8b defensiver Zweig ohne bekannten Eingabefall, P7a für die Fenster äquivalent | Information | Abschnitt 8 |

Keine dieser Änderungen beansprucht eine neue Freigabe. **Ungeprüft:** Android (Helper und Browser), Samsung Internet,
Vivaldi, Firefox und Safari – es gab keine Geräteprüfung. Alle Nachweise stammen aus Chrome for Testing (Desktop, Linux, Xvfb).

## 16. Reproduktion

```bash
git clone https://github.com/Owndot/Kadri && cd Kadri && git checkout c525dddde973aab7d6cfe4167f433e71eaa3d75d
# ungepackte Fassungen (kein ZIP, kein dist/ im Repo)
node tests/build_unpacked.js /tmp/k-test test && node tests/build_unpacked.js /tmp/k-prod prod
export KADRI_CHROMIUM=<chromium> HELPER_HOST_DIR=<harness am Helper-Pin 6e553fc, mit classes/>
# Node (seriell; feste Ports)
node tests/dash_epoch_b3_check.js; node tests/dash_fresh_check.js; node tests/dash_evidence_contract_check.js
node tests/dash_bind_check.js; node tests/dash_epoch_check.js; python3 tests/exit_contract_check.py
node tools/build.js --test && node tests/channel/channel_mutation_check.js     # Kanal-Mutationen brauchen dist/test
# Helper-Referenz (javac; Klassen aus dem Harness)
cd tests && python3 dash_plan_helper_check.py
# Komponenten / Erweiterung
KADRI_EXT=/tmp/k-test xvfb-run -a python3 test_dash_bind.py
KADRI_EXT=/tmp/k-test xvfb-run -a python3 test_p0b_m9_header_lifetime_ext.py
KADRI_EXT=/tmp/k-test xvfb-run -a python3 test_mp4.py
KADRI_PROD_EXT=/tmp/k-prod xvfb-run -a python3 test_p0a_auth_prod_ext.py
# Playermatrix (Fixtures und gepinnte Player außerhalb des Repos)
S4A_FIXTURES=<fx> S4A_PLAYERS=<players> KADRI_EXT=/tmp/k-test xvfb-run -a python3 s4a_dash_player_matrix.py [p1]
# Auditprüfer (unverändert aus 82ffe8c bzw. fee02fc)
node <audit>/x_b2_async.js <repo>; python3 <audit>/x_b3_epoch.py <repo> <fx>
python3 <audit>/x_b4_planwin.py <repo> <harness> <java> <audit>/b4mpd; KADRI_EXT=/tmp/k-test python3 <audit>/x_b1_e2e.py <fx>
# Mutationen (AUDIT_DIR mit harness/ und auditchecks/; parallel nur in getrennten Netz-Namespaces)
AUDIT_DIR=<dir> P0B_END=c525dddde973aab7d6cfe4167f433e71eaa3d75d python3 tests/p0b_mutation_check.py CTRL <IDs…>   # dann: … EVAL
```

## 17. Abweichungen vom Auftrag und Erwartungsänderungen

- **Commitstruktur:** Schritt 7 ist auf `de2e6b7` und `7c43c8c` verteilt (M9-Body-Read nachgereicht, weil §9 die Messung im
  Body-Read verlangt), Schritt 8 auf `5ca0f22` und `c525ddd` (Mutationsabschluss nach Lauf 1). `5ca0f22` wurde vor jeder
  Veröffentlichung einmal geändert (`--amend`: Prüferumgebung `KADRI_CHROMIUM` für den Helper-Prüfer); nichts davon war gepusht.
- **Erwartungsliste der Mutationen nach Lauf 1 ergänzt:** P6 (Zusicherung „Pflicht s08 … m:1“, war im Lauf 1 bereits OK in
  CTRL und FAIL im Mutanten), P3a (neuer Fall B3-35 und die in Lauf 1 beobachtete `dash_bind_check`-Zusicherung), OM2
  (Positivkontrolle). Bewertet wird ausschließlich Lauf 2 mit vollständig neuer Kontrolle.
- **OM2** in zwei Formen (Originaltext und Rekonstruktion OM2s), weil der Originaltext seit F-B2-1 die beabsichtigte
  Schwächung nicht mehr erzeugt.
- **Erwartungsänderungen** (begründet, keine pauschale Anpassung an den Istzustand):
  - Matrix b1/b2/c2: `E1/unread-invisible` + „DASH vermutet – Manifest nicht lesbar“ → Vertrag „keine DASH-Aussage“
    (Abschnitt 10.2).
  - Mechanik-Tests (`test_dash_mpd`/`fp`/`bind`/`msg`, Matrix) auf helperzulässige MPD-Deklarationen umgestellt bzw.
    Erwartungen für abgelehnte Pläne (HE-AAC, VP9, Abdeckung, DRM, options-limit) begründet geändert, jeweils mit Gegenprobe
    „unzulässig → kein Treffer“ (B4, `852efad`).
  - `dash_epoch_check`/`dash_bind_check` und die Python-DASH-Prüfer auf die Dokumentachse umgestellt (Erwartungen gleich;
    Epochenbeginn über Kadris eigene Beobachtung bzw. ein echtes `loadstart` statt synthetischer Ereignisse oder des
    entfernten `dashEpochSet`; Grenze 0 → 1) (B3, `64c6423`).
- **Nicht behoben:** `test_dash_msg.py` (benannter Blocker, `bc830c8`, außerhalb der B2–B4-/Diagnosegrenze). P7a/P8b nicht
  erkannt (Abschnitt 8).
- **Messzeiten:** M9 nutzt Zeitgrenzen (600 ms nach dem Kopf, 1000 ms nach Abbruch, 1600 ms nach dem Wecken) als
  Zusicherungsschwellen; gemessen wurden 12–33 ms.

## 18. Berichtscommit, Veröffentlichung und STOP

Der Berichtscommit fügt nur `docs/handoffs/P0B-EVIDENCE-NOGO-FIXES.md` hinzu. Nachweis: `git diff --stat c525ddd..<Berichtscommit>`
listet genau diese eine Datei; die Baumhashes `git rev-parse c525ddd:src`, `…:tests`, `…:chrome`, `…:tools` sind am
Berichtscommit identisch (Werte im Commit-Text des Berichtscommits). Alle Ergebnisse dieses Berichts gehören zum End-Stand
`c525dddde973aab7d6cfe4167f433e71eaa3d75d`; die Test- und Produktfassung ist daraus reproduzierbar gebaut (Baumhashes Abschnitt 1).

Push ausschließlich auf `fix/p0b-evidence-nogo` (ohne Force), Prüfung in einem frischen Klon. Keine Änderung an `main`,
früheren Fixbranches oder Auditbranches. Dieser Bericht ist **keine unabhängige Abnahme**; **P0-B bleibt NO-GO** bis zum
unabhängigen Re-Audit. **STOP.**
