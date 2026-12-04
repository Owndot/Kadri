# Unabhängiges Security-Re-Audit P0-A nach den NO-GO-Korrekturen

**Datum:** 2026-12-04
**Rolle:** unabhängiger Security-Reviewer (nicht Implementierer)
**Gegenstand:** `fix/p0a-auth-probe-nogo` @ `f6a0d75efb3b60aecdb8b8e2d348daa27574abe6` gegenüber der Basis `85aac7bfa4616a9945b7e9f507c2db2fbd0bea6c`
**Bezug:** Voraudit `audit/p0a-auth-type-probe-review` @ `4f99cb8` (`docs/handoffs/INDEPENDENT-REVIEW-P0A-AUTH-TYPE-PROBE.md`, Gate 1: NO-GO), Entwicklerbericht `docs/handoffs/P0A-AUTH-PROBE-NOGO-FIXES.md`
**Ausgangslage:** Gate 1 = NO-GO.

> Grenzen dieses Audits: keine Produktcodeänderung, kein Merge, kein Force-Push, kein Release, kein Beginn von P0-B. Alle Mutationen liefen ausschließlich in Wegwerf-Worktrees außerhalb des Repositorys. Dieser Branch enthält nur den Bericht und die Auditprüfer (`docs/handoffs/audit-p0a-nogo-recheck/`). In den Protokollen stehen nur Cookie-**Namen** der Testserver (`sess`, `lax`, `strict` …) und keine Cookie-Werte oder Zugangsdaten.

---

## 1. Executive Summary

**Gate-1-Entscheidung: GO, mit Auflagen.** Das GO erlaubt ausschließlich die isolierte interne P0-B-Entwicklung. Es erlaubt weder einen Merge noch eine Produktfreigabe. Gates 2–4 bleiben gesperrt.

Begründung in Kürze:

- **B-1 (Lebensdauer des Dateibelegs): behoben.** Ein angemeldetes `file` liegt nur noch in `st.authFile` des Öffnungsvorgangs, der die Probe ausgelöst hat. Der Beleg wird nie dokumentweit gespeichert. Der Hintergrund merkt sich nur einschränkende Typen (`hls`/`dash`). Eigene E2E-Messungen zeigen 0 native Master- und Variantenabrufe bei Dokumentwechsel, Abmeldung und Wiederöffnen; an der Basis waren es 4 bzw. 2. Ein Restrisiko bleibt als prinzipielle Grenze getrennter HTTP-Abrufe (TOCTOU, **P2-1**). Es wurde nicht neu eingeführt.
- **B-2 (Cookie-Vertrauensgrenze): behoben für Typprobe und `player-resolve`.** Neu nachgewiesen ist auch das opake Hauptfenster über `CSP: sandbox`. An der Basis schlug dieser Fall in beiden Varianten fehl, am Endstand bestehen beide. Für alle **anderen** Brückenzwecke bleibt die Klasse offen: Untertitel, Browser-Download, Anhangprobe, Helper-Pull und Diagnose senden aus iframes und opaken Hauptfenstern weiterhin `credentials: 'include'` (**P2-2**). Das ist vorbestehend. P0-B erweitert es nach dem Plan nicht, vor Gate 2 muss es aber geschlossen werden.
- **B-3 (echte Nutzerinteraktion): Die Entfernung von `isTrusted` (`d773fc2`) ist im Produkt hinreichend ersetzt, als Einzelkontrolle aber zu schwach.** In einer produktnahen Fassung lösen Seitenskripte keinen Öffnungsvorgang und keine angemeldete Probe aus. Geprüft wurden geschlossenes Shadow-DOM, Host-`click()`, `elementFromPoint`, synthetische Zeiger- und Tastaturereignisse sowie Videoereignisse. Ein echter Browser-Tipp über CDP erzeugt dagegen genau eine angemeldete Probe. Die Mutation MA4 (Produktfassung mit offenem Shadow-DOM) zeigt, dass die gesamte Grenze an einer einzigen Eigenschaft hängt. **Empfehlung: `isTrusted` als zweite Linie wieder einführen und die Prüfstände auf echte Eingaben umstellen (P3-1, vor Gate 2).** Das ist keine Gate-1-Bedingung, weil die Grenze im ausgelieferten Bau nachweislich trägt.
- **B-4 (Drosselung im Sitzungsspeicher): behoben.** Ein SW-Stopp während der Anfrage führt nicht zu einem zweiten Abruf; an der Basis waren es 2 Abrufe und danach 1 weiterer. Zwei Tabs gleichzeitig ergeben einen Abruf. Eine volle Tabelle mit 256 echten Einträgen ergibt keinen Abruf. Aus Inhaltsskript und Seite ist kein Zugriff möglich. Rest: Bei ungültigen Daten und Uhrsprüngen öffnet die Sperre (fail-open). Der Schlüssel ist pseudonym, nicht anonym. Die globale Tabelle kann unabhängige Sites sperren (**P3-3**).
- **B-5 (DNR-Regel 80): behoben.** Nach SW-Neustart und nach hartem Browserabsturz in der Kopfphase hat Regel 80 keine Ausnahme mehr. Die Ausnahme gilt nur für Kadris eigene Anfragen (`tabIds:[-1]` und Initiator = Erweiterung). Seitenanfragen kann sie nicht begünstigen.
- **Regression (eigene Läufe):**
  - `test_mp4.py` unverändert 143/143.
  - Chromium-Komponenten 31 Programme, 602/602.
  - Node 39/39 Programme mit Exitcode 0 (27 unter `tests/`, 12 unter `tests/channel/`; der Entwicklerbericht nennt 32 Programme, ohne die Zusammensetzung anzugeben), `type_probe_bridge_check.js` 52/52, DASH-Dispatcher 104/104.
  - Erweiterung und Helper vollständig grün.
  - Die Altbefunde bestehen unverändert und gelten nicht als PASS: `test_dash_msg.py` 20/23, `test_dash_dl.py` SyntaxError.
- **Basisvergleich mit identischen Prüfdateien:** Alle Basiszahlen des Entwicklers wurden reproduziert (Bindung 4/9, Typprobe 20/21, Erweiterung 31/33, Node 40/52, DNR 4/4). Einzige Ausnahme ist der NO-GO-E2E mit **6/19 bzw. 6/18 statt 5/20**; die Erklärung steht in §7.
- **Mutationen:** 22 Mutationen, jeweils mit Diff-SHA-256, Aktivierungsnachweis im gebauten Artefakt und Aufräumnachweis. 15 sind Entwicklermutationen (rekonstruiert), dazu die schärfere Variante M9b und 6 eigene (MA1–MA6). **21 wurden durch einen echten FAIL eines relevanten Prüfers erkannt.** Kein Fall gilt allein wegen eines Timeouts oder Absturzes als erkannt. M9 in meiner Rekonstruktion wird nicht erkannt; sie ist sicherheitlich äquivalent (§8). **Drei eigene Mutationen erkennen nur die Auditprüfer:**
  - MA4: offenes Shadow-DOM in der Produktfassung;
  - MA5: Regel 80 wird beim Neustart nicht bereinigt;
  - MA6: keine Serialisierung der Reservierung.

  Diese Lücken in den Entwicklerprüfern stehen unter **P3-7**.

**Kein bestätigter P0. Kein offener P1, den P0-B berührt.** Die Auflagen für GO stehen in §12.

---

## 2. Commit-Identitäten und Testumgebung

### 2.1 Commits (frischer Klon von `github.com/Owndot/Kadri`, `git ls-remote` am 2026-12-04)

| Ref | SHA | Eltern |
|---|---|---|
| `refs/heads/fix/p0a-auth-probe-nogo` | `f6a0d75efb3b60aecdb8b8e2d348daa27574abe6` | `3ab45ea` |
| `refs/heads/audit/p0a-auth-type-probe-review` | `4f99cb8bfd61628f5846fa994033606189b3e814` | `85aac7b` |
| `refs/heads/main` (unverändert, nur Referenz) | `cd00ded7d68b3d2e8af9d2724cee03e7d351f091` | – |

Kette `85aac7b..f6a0d75`, linear, 8 Commits:

| Commit | Eltern | Inhalt |
|---|---|---|
| `19eee76` | `85aac7b` | B-1: angemeldeter Dateibeleg nur für den eigenen Öffnungsvorgang |
| `d5304de` | `19eee76` | B-3: angemeldete Typprobe an echten Öffnungsvorgang binden (mit `isTrusted`) |
| `8849a56` | `d5304de` | B-2: Sitzung nur aus dem Erstkontext (Typprobe, `player-resolve`) |
| `d773fc2` | `8849a56` | B-3: **`isTrusted` entfernt**, Bindung an Kadris Knopf |
| `318589e` | `d773fc2` | B-4: Drosselung in `chrome.storage.session` |
| `6488888` | `318589e` | Test: DNR-Regel 80 bei Tab-Schließen und hartem SW-Stopp |
| `3ab45ea` | `6488888` | Test: B-3-Budget gegen Mehrfachauslösung |
| `f6a0d75` | `3ab45ea` | Doku: Handoff |

Gesamtdiff `85aac7b..f6a0d75`: 15 Dateien, +1092/−72. Der vollständige Diff wurde gelesen. Produktdateien: `chrome/background.js`, `src/040`, `src/125`, `src/130`, `src/170`, `src/230`, `src/260`. Der Rest sind Prüfdateien und Doku. `src/100` ist netto unverändert: `d5304de` führte `isTrusted` ein, `d773fc2` nahm es wieder heraus.

### 2.2 Umgebung

| Komponente | Stand |
|---|---|
| Browser | Google Chrome for Testing 158.0.8127.36 (`/opt/pw-browsers/chromium`), unter Xvfb, nicht headless |
| Python / Playwright | 3.13.18 / 1.58.0 |
| Node | v22.23.5 |
| Helper (gepinnt) | `Owndot/video-assistent-helper` @ `6e553fcb82b437ce0be487233dd35f41958bade6`, Desktop-Harness daraus gebaut (`libkadri_pairing_poc.so` SHA-256 `c6b63848…ce040`, `…_testinit.so` `ed0152c1…5d5863`) |
| Erweiterungsfassungen | ungepackt über `tools/buildext.js` (ruft `write(dir,'chrome',test)` aus `tools/build.js` auf, ohne `dist/` und ohne ZIP) |
| | Endstand **Produkt** `content.js` SHA-256 `0d013378…`, **Test** `f67c57a4…` |
| | Basis **Produkt** `4f18a5db…`, **Test** `a8e3c2c5…` |
| | `background.js` Endstand `de137bda…`, Basis `5b2e4fd4…` |
| Basisvergleich | Worktree `85aac7b` mit den **endgültigen** Prüfdateien aus `f6a0d75` (`auth_probe_servers.py`, `test_p0a_auth_*`, `type_probe_bridge_check.js`) |
| Hosts | `*.kadri-a.test`/`*.kadri-b.test` per `--host-resolver-rules` auf 127.0.0.1 (wie in `tests/auth_probe_servers.py` beschrieben) |

Produktfassung = `write(…,'chrome',false)`: geschlossenes Shadow-DOM, kein `data-kadri-test`, keine Brücke von der Seite zu `GM_xmlhttpRequest`. Die Testfassung öffnet das Shadow-DOM und enthält Test-Hooks. **Alle B-3-Aussagen in diesem Bericht stützen sich auf die Produktfassung.**

---

## 3. Befunde nach Schweregrad

### P0 – keine

### P1 – keine

### P2

**P2-1 · TOCTOU zwischen angemeldeter Typprobe und nativem Wiedergabeabruf (B-1, prinzipiell, Klasse H-2 vorbestehend).**
Die Probe (`bytes=0-4095`, mit Cookie) und der anschließende native Abruf durch `vid.src = u` sind zwei getrennte HTTP-Anfragen. Ein Server, der auf die Probe MP4 und auf den Medienabruf einen HLS-Master liefert, bringt Kadris eigenes Element dazu, HLS nativ zu laden. Messung am Endstand mit `x_audit_ext.py toctou` (Pfad `/toc/`): eigenes natives Laden ja, **4 native Masterabrufe, 2 native Abrufe einer als MPD bekannten Variante**. Kein Dateibeleg wird dabei unzulässig wiederverwendet: Probe und Wiedergabe gehören zum selben Öffnungsvorgang und zur selben Adresse. Die zentrale Invariante (keine *Wiederverwendung*) bleibt daher gewahrt. Es handelt sich um eine prinzipielle Grenze getrennter Abrufe, die schon an der Basis bestand (dort ebenfalls 4/2). Den Server, der so umschaltet, kontrolliert der Medienanbieter selbst. **Abhängigkeit:** P0-B darf diesen Pfad nicht als „gebundenen DASH-Beleg“ werten. Mögliche Minderung, ohne Implementierung in diesem Audit: nach `loadedmetadata` prüfen, dass das Element tatsächlich eine progressive Datei dekodiert (kein `m3u8`-Pfad in `currentSrc`/Netzwerk); alternativ die Wiedergabe über einen Abruf mit derselben Antwort (Blob/MSE) statt eines zweiten nativen Abrufs.

**P2-2 · B-2-Restklasse: andere Brückenzwecke senden Cookies aus Drittkontexten (vorbestehend).**
Der neue Guard `firstPartyContext` wirkt nur für `media-type-probe` und `player-resolve`. Alle übrigen Zwecke laufen in `background.js` mit `credentials: m.anonymous ? 'omit' : 'include'` und erzwingen außerhalb des Erstkontexts nicht `anonymous`. Mit dem Node-Prüfer `x_bridge_audit.js` und echtem `background.js` gemessen: Zweck `''` und unbekannter Zweck aus einem iframe unter fremder Hauptseite → `include`; aus einem opaken Hauptfenster → `include`. Betroffene Aufrufer (Inventar in §4.2): Untertitel (`src/210:158`), Anhangprobe und Browser-Download (`src/090:67`, `:138`), Diagnose (`src/080:224`, mit `confirm`), Helper-Pull (`src/080:325`). Folge: Lax- und Strict-Cookies einer eingebetteten Site gehen in deren eigene Anfragen ein, obwohl der Browser sie dem eingebetteten Dokument verweigern würde. Das ist eine CSRF-artige Umgehung von SameSite und Third-Party-Cookie-Blockierung. Gemildert wird das dadurch, dass Cookies nur zu einer Ziel-Adresse derselben Site wie der Absender gehen (`guard` setzt sonst `anonymous`, erlaubt nur GET/HEAD), die Antwort nur in die isolierte Welt des eingebetteten Dokuments geht und meist ein Nutzerschritt nötig ist. **Bewertung P2**, nicht P1: kein Lesen über Sitegrenzen hinweg, kein Seitenzugriff ohne Nutzerschritt. Der Plan (`P0-SANIERUNGSPLAN-SOL.md`, A1/A2 und B1–B4) ändert für P0-B nur Bindungs- und Freigabeentscheidungen für DASH und sieht keine neue Berechtigung vor. Ein neuer authentifizierter Abrufweg ist nicht vorgesehen; P0-B erweitert diese Klasse also nicht, solange §12.2 eingehalten wird. **Vor Gate 2** (Downloads und Helper-Auslieferung) ist sie zu schließen, weil der Helper-Pull und der Browser-Download dort produktiv werden.

### P3

**P3-1 · B-3 hängt an einer einzigen Kontrolle (geschlossenes Shadow-DOM).** Siehe §4.3. `isTrusted` ist wieder einzuführen; die Prüfstände sollen echte Eingaben verwenden (CDP `Input.dispatchMouseEvent` bzw. die Playwright-Maus auf Knopfkoordinaten aus `DOM.getBoxModel`). Zusätzlich gilt: Die Testfassung (`--test`) öffnet das Shadow-DOM und baut eine Brücke von der Seite zu `GM_xmlhttpRequest` ein. Sie darf nie verteilt werden. Ein Build-Schutz, etwa eine Prüfung im Release-Workflow, dass `content.js` kein `mode: 'open'` enthält, wird empfohlen.

**P3-2 · `firstPartyContext` ist fail-open bei fehlenden Senderangaben.** Ohne `sender.origin`, ohne `documentLifecycle` oder ohne `sender.url` (Rückfall auf `tab.url`) lässt der Guard ein Hauptfenster durch (`x_bridge_audit.js` B2a–B2c: je 1 Abruf). Gleiches gilt für `sender.origin`, das nicht zur Site von `sender.url` passt (B2k, Origin wird nicht gegen die URL abgeglichen). Chrome 158 liefert alle Felder, praktisch ist das daher nur für ältere Chromium-Versionen und Firefox relevant, die **nicht geprüft** wurden. Empfehlung: Fehlt ein Feld, `false` zurückgeben; `sender.origin` mit der Origin von `from` vergleichen.

**P3-3 · B-4 Grenzfälle der Drossel.**
- Fail-open bei ungültigen gespeicherten Daten (`"kaputt"` → 1 erneuter Abruf, E2E und Node).
- Fail-open bei Uhr-Rücksprung bzw. Zeitpunkten in der Zukunft (Filter `now - at >= 0`: Einträge aus der Zukunft gelten als abgelaufen → 1 erneuter Abruf, E2E und Node).
- Der Browserneustart setzt die Drossel zurück (1 → 1). Das ist bei `storage.session` erwartbar und dokumentiert.
- Keine URL-Normalisierung im Hintergrund: Von 8 Schreibvarianten derselben Ressource ergeben 6 einen eigenen Abruf. Nur Fragmentvarianten werden zusammengeführt (Node).
- Die **globale** Tabelle mit 256 Plätzen sperrt bei Vollstand unabhängige Sites (Node: `other.test` → `unknown`, kein Abruf; E2E mit 256 echten Einträgen: 0 Abrufe, kein eigener Start). Ausnutzbar ist das praktisch nicht, weil jeder Eintrag einen echten Tipp verlangt.
- Der Schlüssel `SHA-256('kadri-media-type-probe\n'+url)[0:40]` ist deterministisch und ungesalzen. Eine bekannte Kandidatenadresse lässt sich offline bestätigen (Node-Gegenprobe). Er ist **pseudonym, nicht anonym**. Er liegt nur im Sitzungsspeicher und nur in vertrauenswürdigen Kontexten (E2E: isolierte Welt → `Access to storage is not allowed from this context`, Seite → nicht vorhanden).

Jede Probe verlangt weiterhin genau einen echten Öffnungsvorgang. Deshalb ist keiner dieser Punkte ohne Nutzerschritt verstärkbar. Empfehlung: Bei ungültigen Daten und bei Zukunftszeitpunkten sperren statt öffnen, mit einem Salz pro Sitzung (`crypto.getRandomValues`, ebenfalls in `storage.session`) und mit Plätzen pro Site.

**P3-4 · `authFile` gilt für die ganze Lebensdauer des Vorgangs.** `st.authFile` wird nach `file` gesetzt und erst mit dem Player verworfen. Innerhalb desselben Vorgangs nutzen es auch Qualitätswechsel und Fallback auf dieselbe Adresse, die Vorschau (`src/230:41`) und die Übergabe an das Original nach dem Schließen (`handBack` → `hlsNativeStartAllowed`, `src/125:163`). Ein restriktiver Beleg sticht `authFile` immer (`mediaTypeFor`: nur bei `claimed-file`/`''`); die Mutation MA1 belegt, dass die Prüfer das bewachen. Formal bleibt die Invariante gewahrt. Zusammen mit P2-1 verlängert sich das Zeitfenster aber. Empfehlung: `authFile` nach dem ersten erfolgreichen `loadedmetadata` an die Element-Epoche binden.

**P3-5 · Testintegrität K5, E1, E13.**
- **K5** (`test_p0a_auth_type_probe.py`): Die verschärfte Erwartung setzt `__auth.type = ''` **vor** der verzögerten Antwort des ersten Vorgangs. Dadurch liefert auch die erste Antwort `''`. Die erklärte Invariante („Die Antwort des ersten Vorgangs autorisiert den zweiten nicht“) wird mit K5 also **nicht** geprüft. Den Nachweis liefern der neue Bindungstest `test_p0a_auth_probe_binding.py` und der E2E-Fall „verzögerte positive Antwort“. Die Erwartungsänderung selbst ist durch B-1 gerechtfertigt.
- **E1/E13** (`test_p0a_auth_type_probe_ext.py`): Die neuen Negativerwartungen („kein Start mit dem früheren Beleg“) sind durch B-1 und die Drossel gerechtfertigt. Sie wären aber auch bei jedem unabhängigen Ladefehler grün. Eine Positivkontrolle besteht nur für den ersten Vorgang. Empfehlung: im selben Lauf nach Ablauf der Drossel (oder mit einer neuen Adresse) einen positiven Wiederöffnungsfall ergänzen.

**P3-6 · Zwei angemeldete Abrufe je Öffnung mit Anmeldung.** Bestätigt (E2E, Produktfassung, echter Tipp): Typprobe `bytes=0-4095` mit Cookie, dann `player-resolve` `bytes=0-1` mit Cookie, danach der native Abruf durch den Browser. Siehe §5.

**P3-7 · Lücken in den Entwicklerprüfern (durch eigene Mutationen belegt).**
- **MA5** (Regel 80 wird in `netGuard` beim Neustart nicht zurückgesetzt): `test_p0a_auth_dnr_ext.py` meldet trotzdem 4/4. Nur `x_bridge_audit.js` erkennt die Mutation: `afterInit: ["example.com"]`.
- **MA6** (Reservierung nicht serialisiert): Der Fall „vier gleichzeitige Anfragen“ in `type_probe_bridge_check.js` meldet trotzdem 52/52, weil sein Speicher-Mock sofort antwortet und sich das Rennfenster schließt. Erst mit 15 ms Speicherlatenz, wie bei IPC in Chrome, ergeben sich **4 angemeldete Abrufe**.
- **MA4** (offenes Shadow-DOM in der Produktfassung): Kein Entwicklerprüfer läuft mit der Produktfassung.

Empfehlung: Die drei Fälle in die Entwicklerprüfer übernehmen, also einen asynchronen Speicher-Mock, eine Prüfung der Neustart-Bereinigung und einen B-3-Lauf mit der Produktfassung.

---

## 4. Nachweise

Alle Prüfer liegen unter `docs/handoffs/audit-p0a-nogo-recheck/` (§11). „E2E“ heißt echte Erweiterung mit echtem Service Worker in Chrome 158. „Produktfassung“ heißt geschlossenes Shadow-DOM ohne Test-Hooks.

### 4.1 B-1 – Lebensdauer des Dateibelegs

**Codeinventar (Endstand).**

| Stelle | Funktion | Bewertung |
|---|---|---|
| `src/170:142` | `tryNext` → `mediaTypeFor(st,u)`. `vid.src = u` nur bei `file` (bzw. HLS über hls.js) | `authFile` nur aus diesem `st` |
| `src/170:158-166` | `viaSession`: Budget `st.authProbe.left` wird **vor** der asynchronen Arbeit auf 0 gesetzt. Schlüsselvergleich mit `ap.key` (beim Tipp festgehalten). `st.authFile` wird nur gesetzt, wenn `current()` (gleicher Player, gleiche Revision, gleiche Quelle, Modus `own`) | korrekt. Eine verspätete Antwort eines alten Vorgangs schreibt nichts |
| `src/040:504` | `mediaAuthProbe`: kein Zwischenspeicher, kein geteiltes Versprechen. Nur `hls`/`dash` werden dokumentweit notiert (`noteMediaType`) | korrekt (MB1b erkennt die Umkehr) |
| `src/040:520` | `mediaTypeFor`: `file` nur, wenn der dokumentweite Typ `claimed-file`/`''` ist **und** `st.authFile === key` | Ein restriktiver Beleg sticht `authFile` (MA1 erkennt die Umkehr) |
| `src/125:163` | `hlsNativeStartAllowed(st,url)` → `mediaTypeFor` | P3-4 (Übergabe nach dem Schließen) |
| `src/230:41` | Vorschau `prevDirectOk` → `mediaTypeFor(st,u)` | gleicher Vorgang |
| `src/260:100,152` | `origSourceAllowed`/`handBack` → `hlsNativeStartAllowed` bzw. `mediaTypeOf` (ohne `st`) | Der zweite Aufruf sieht kein `authFile` |
| `src/130` | `st.authProbe = userTap && !IN_FRAME ? {key, left:1} : null`, je `openBrowserPlayer` neu | neuer Vorgang = neues Budget, `authFile` leer |
| `chrome/background.js` | `typeProbeNote` speichert nur `hls`/`dash`. Ein Treffer liefert nie `file` | MB1a erkennt die Umkehr |

**E2E-Messungen** (`test_p0a_auth_nogo_ext.py` des Entwicklers, Testfassung, identische Datei an Basis und Endstand):

| Fall | Basis `85aac7b` | Endstand |
|---|---|---|
| T2D Dokument B abgemeldet (HLS, Variante als MPD bekannt) | **FAIL** – eigenes natives Laden, 4 Master-, 2 Variantenabrufe | OK – 0/0 |
| gleiches Dokument, zweiter Vorgang nach Abmelden | **FAIL** – eigenes natives Laden | OK – 0/0 |
| verzögerte positive Antwort während Dokumentwechsel | OK | OK |

Abgedeckte Teilaufträge aus Auftrag §3: Wechsel zwischen Dokumenten und Tabs, Abmelden und erneutes Anmelden, Wiederöffnen im selben Dokument, späte Antworten und Schließen während einer Probe (K5/K6 Komponente, E13 E2E), restriktiver Beleg vor oder nach dem Dateibeleg (K1b, K4, MA1), Wechsel von Adresse oder Revision (`current()`, Bindungstest „Rotation/Fragment/umgeschrieben“), Wechsel des Medientyps zwischen Probe und Abruf (TOCTOU, P2-1). Hauptplayer, Vorschau, Qualitätsstufen und Fallbacks sind per Code-Inventar und Komponententest K4 (Alternativquelle, Vorschau) geprüft. E2E wurden sie nicht einzeln geprüft.

**TOCTOU-Einordnung:**
- *Neu eingeführt:* keiner.
- *Bestehend:* `authFile` über die volle Vorgangsdauer (P3-4).
- *Prinzipiell:* getrennte Abrufe (P2-1).

### 4.2 B-2 – Cookie-Vertrauensgrenze

**Randfälle `firstPartyContext`** (Node, echter Hintergrund, `x_bridge_audit.js`; gesamter Prüfer Endstand 14/14, Basis 4/14):

| Fall | Endstand | Basis |
|---|---|---|
| iframe ohne `sender.url` (Rückfall `tab.url`) | kein Abruf | Abruf `include` |
| `frameId` fehlt | kein Abruf | Abruf |
| opakes Hauptfenster (`origin:'null'`) | kein Abruf | Abruf |
| `documentLifecycle` `prerender`/`cached`/`pending_deletion` | kein Abruf | Abruf |
| http-Hauptfenster bei https-Tab (inkonsistent) | kein Abruf | Abruf |
| PSL `a.github.io` → `b.github.io` | kein Abruf | kein Abruf |
| PSL positiv (eigene Adresse) | Abruf | Abruf |
| ohne `origin` / ohne `documentLifecycle` / ohne `sender.url` im Hauptfenster | **Abruf (fail-open, P3-2)** | Abruf |
| `origin` ≠ Site von `url` | **Abruf (P3-2)** | Abruf |
| `player-resolve` aus iframe bzw. opakem Hauptfenster | `omit` | `include` |

**E2E** (Produktfassung, `x_audit_ext.py b2`, neue Serverseite `/csp` mit `Content-Security-Policy: sandbox allow-scripts`):

| Fall | Basis | Endstand |
|---|---|---|
| opakes Hauptfenster ohne CORS (Typprobe) | **FAIL** – Probe mit Cookie | OK – keine Kadri-Anfrage mit Cookie |
| opakes Hauptfenster mit CORS (`player-resolve`) | **FAIL** – `resolve` mit Cookie | OK – `resolve` ohne Cookie |

Hinzu kommen die Entwicklerfälle T3, T3P und „verschachtelt A→B→A“ (http/https, SameSite `Lax`/`Strict`/`None`): an der Basis 8 FAIL, am Endstand alle OK (§6, §7).

**Navigation während eines offenen Ports:** Der Guard liest `port.sender` einmal bei `connect`. Navigiert der Frame danach, bleibt `sender.url` beim alten Stand. Ein neuer Port wird aber nach der Navigation aus dem neuen Dokument geöffnet (`prelude.js` öffnet je Anfrage einen Port). Der Fall „Tab-Adresse anderer Site (Navigation)“ ist im Node-Prüfer des Entwicklers abgedeckt und wird abgelehnt. Per E2E wurde eine Navigation zwischen `connect` und `req` **nicht** hergestellt.

**Drittanbieter-Cookie-Blockierung und partitionierte Cookies (CHIPS): nicht geprüft** (§10).

**Inventar aller authentifizierten Brückenzwecke** (`prelude.js` übergibt nur `kadriPurpose: 'player-resolve'` weiter, sonst `''`; `typeProbe` hat einen eigenen Port):

| Zweck | Aufrufer | Vertrauensgrenze | Cookie-Verhalten am Endstand | Schutz | Abweichung |
|---|---|---|---|---|---|
| `media-type-probe` | `src/040:504` über `KADRI_HOOKS.typeProbe` | Hauptfenster, Site = Seite, echter Vorgang | `include` nur bei `firstPartyContext`, sonst abgelehnt | fester Vertrag (`typeProbeRequest`), GET, `Range 0-4095`, `redirect:'error'`, 4096 B, 10 s, Drossel, Regel 80 | P3-2 |
| `player-resolve` | `src/080:546` `finalUrlGM` | wie oben | `include` nur im Erstkontext, sonst `omit` | `guard`, Regel 80, Kopfphase serialisiert | – |
| `''` Untertitel | `src/210:158` `gmText` | jede Seite oder jedes iframe mit Kadri | **`include` auch aus iframe/opak** | `guard` (Cookies nur bei gleicher Site, nur GET/HEAD), Regel 80 | **P2-2** |
| `''` Anhangprobe / Browser-Download | `src/090:67`, `:138` (Blob) | Nutzerschritt im Menü | **`include` auch aus iframe/opak** | `guard`, Regel 80 | **P2-2** |
| `''` Diagnose | `src/080:224` `hdlDiagProbe` | `confirm()` | **`include`** | `guard`, Regel 80 | P2-2 |
| `''` Helper-Pull | `src/080:325` `gmGet`, Erlaubnisliste `ok()` `src/080:460` | Pfade auf der Erlaubnisliste | **`include`** | `guard`, Erlaubnisliste, Regel 80 | P2-2 |
| Kanal zum Helper | `channel/channel-service.js:41` | nur `127.0.0.1:47899`, POST, Regel 40 | ohne Seitencookies (Ziel ist die lokale App) | `netGuard`-Vorbedingung | – |

**Relevanz für P0-B:** P0-B (Plan B1–B4) betrifft Bindung und Freigabe von DASH-Belegen (`dashObserveFor`, `mediaDashState`, `selectDashStreams`, `resolveDash`) und sieht keine neuen Abrufwege vor. Keiner der Zwecke in P2-2 wird durch P0-B erweitert. Die Helper-Auslieferung von DASH, die den Helper-Pull nutzt, ist Gate 2 vorbehalten. Dort muss P2-2 geschlossen sein.

### 4.3 B-3 – echte Nutzerinteraktion

**Aufrufer und Auslöser:**
- `onPlayerTap` → `openBrowserPlayer(v,{userTap:true})`. Das ist der einzige Ort, der `userTap` setzt. Die Mutation `userTap` ist äquivalent, es gibt nur diesen Aufrufer.
- Aufrufer von `onPlayerTap`:
  - der `click`-Listener auf Kadris Knopf (`src/100:383`). Der Host stoppt die Propagation der Seitenereignisse, und der Knopf liegt im geschlossenen Shadow-DOM;
  - `fuiFrameAct` (`src/035`) im iframe nach einem Hintergrund-Relay. Dort gilt `IN_FRAME`, also kein Budget.
- `fuiTopAct('player')` im Hauptfenster löst nur das Relay aus.
- Automatische `openBrowserPlayer`-Aufrufe (Übergabe, Vorschau, Wiederöffnen) erhalten kein `userTap` und damit kein Budget.
- Aus der Seite heraus sind weder `onPlayerTap` noch `openBrowserPlayer` erreichbar: Sie liegen in der isolierten Welt, und in der Produktfassung gibt es keine Brücke von der Seite.

**E2E in der Produktfassung** (`x_audit_ext.py b3`, Knopf über CDP `DOM.getDocument(pierce)` + `DOM.getBoxModel`, Eingabe über die echte Playwright-Maus, d. h. `isTrusted` = true):

| Beleg (Auftrag §5) | Messung Endstand |
|---|---|
| Ohne legitimen Öffnungsvorgang keine angemeldete Probe | Angriffe per Seitenskript: `host.click()`, `elementFromPoint`-Klick, synthetische Pointer-, Maus- und Tastaturereignisse, `play`/`pause`/`seeking` am Video. Ergebnis: 0 Probes, kein Player. Shadow Roots aus Seitensicht: 0 (alle `user-agent` bzw. geschlossen) |
| Höchstens eine angemeldete Probe pro Vorgang | echter Tipp → genau 1 Probe (`Cookie: sess`), eigener Player setzt `src` |
| Kein Erweitern oder Erneuern des Budgets durch Quellenänderungen der Seite | 100 Umschreibungen von `orig.src` nach dem Tipp → 0 weitere Probes |
| Bindung an die beim Öffnen festgehaltene Identität | wie oben; zusätzlich Bindungstest Rotation/Fragment/umgeschrieben (Komponente, 9/9; Basis 4/9) |
| Keine Wiederverwendung abgelaufener Budgets oder Belege | Quellenwechsel nach dem Schließen ohne Tipp → 0 Probes; zweiter echter Tipp (neue Adresse) → genau 1 weitere Probe |

**Kandidatenrotation:** Der Entwickler-E2E „B-3 E2E Rotation“ erreicht nur einen Kandidaten (`tried ≤ 1`) und wertet den Fall deshalb nicht. Auch in diesem Audit ließ sich die Rotation **nicht** E2E mit mehreren Kandidaten herstellen. **Der Rotationsnachweis ist ein Komponentenbeweis** (`test_p0a_auth_probe_binding.py`, MB3a/MB3b), kein E2E-Nachweis.

**Basisvergleich:** Die eigenen B-3-E2E-Fälle bestehen auch an der Basis. Sie unterscheiden die Stände also nicht, denn der B-3-Mangel der Basis war die Rotation auf Komponentenebene. Sie belegen die Vertrauensgrenze der Produktfassung, nicht die Korrektur.

**Bewertung der Entfernung von `isTrusted`:** Für die ausgelieferte Fassung ist sie hinreichend ersetzt. Die Seite erreicht weder Knopf noch Funktion. MA4 (identische Produktfassung, nur `attachShadow({mode:'open'})`) zeigt aber, dass eine einzige Bau-Eigenschaft die gesamte Grenze trägt. → P3-1: `isTrusted` als zweite Linie wieder einführen. Die Prüfstände (`tests/common.py open_player`) sollen auf echte Eingaben umgestellt werden, statt die Prüfung im Produkt zu lockern.

### 4.4 B-4 – Drosselung und Sitzungsspeicher

| Pflichtfall | Nachweis | Ergebnis Endstand | Basis |
|---|---|---|---|
| gleichzeitige Anfragen aus mehreren Tabs | E2E, 2 Tabs, echte Tipps | 1 Abruf | – (1) |
| Worker-Stopp und Neustart | Entwickler-E2E T5 | 1 → 0 → 0 | **1 → 0 → 1** |
| Worker-Stopp nach Reservierung / während der Anfrage | E2E `ServiceWorker.stopWorker` während einer verzögerten Antwort | erster Abruf 1, danach 0 | **2, danach 1** |
| Abbruch, Timeout, HTTP-Fehler | Node des Entwicklers (nach 403 bzw. Netzfehler genau ein Abruf; 10 s Zeitgrenze, Regeln zurückgesetzt) und E2E des Entwicklers (401/500/Abbruch/Verzögerung) | gesperrt, kein zweiter Abruf | – |
| volle Tabelle (256) | E2E: 256 eindeutige Einträge eingespeist (vorher/nachher 256) | 0 Abrufe, kein Start | n/a (Basis ohne Sitzungsspeicher) |
| | Node: 256 Abrufe von example.com | `other.test` → `unknown` | |
| Speicherfehler | Node des Entwicklers | kein Abruf | – |
| ungültige Daten | E2E und Node | **1 Abruf (fail-open, P3-3)** | – |
| TTL 9:59 / 10:01 | Node des Entwicklers | gesperrt / neu | – |
| Uhrzeit-Sprung | E2E (Zeitpunkte 2 min in der Zukunft) und Node (−60 s) | **1 erneuter Abruf (P3-3)** | – |
| URL-Normalisierung / Fragment | Node | Fragment zusammengeführt; 6 von 8 Varianten getrennt | – |
| Browserneustart (gleiches Profil) | E2E | 1 → 1 (zurückgesetzt, erwartet) | 1 → 1 |
| Zugriff aus nicht vertrauenswürdigen Kontexten | E2E | isolierte Welt verweigert, Seite: kein API | gleich |
| Inhalt | E2E | 40-stellige Hex-Schlüssel, Wert nur `{at}`; keine Adresse, Query, Cookie oder `file` | – |

Prüferkorrektur, kein Produktbefund: Die erste Messung der vollen Tabelle war ungültig. Die eingespeisten Schlüssel kollidierten (Auffüllzeichen war eine Hex-Ziffer), dadurch standen nur 231 bzw. 240 Einträge in der Tabelle. Nach der Korrektur auf eindeutige Schlüssel (`("k"+i).padStart(40,"0")`, vorher/nachher 256) ergab sich 0 Abrufe. Ebenso war eine frühe Messung zum Wiederöffnen ungültig, weil das Schließen in der Produktfassung nicht wirkte. Sie wurde durch ein verifiziertes Schließen ersetzt (§5).

Die Basis-Einträge „–“ bedeuten: Die Basis hatte nur eine Drossel im Arbeitsspeicher, und die Speicher-Einspeisung hat dort keine Wirkung. Die Werte sind nicht vergleichbar.

**Globaler Funktionsausfall:** Eine volle Tabelle sperrt alle Sites bis zum Ablauf der TTL (10 min). Dafür sind 256 echte Öffnungen in 10 Minuten nötig. Ein Seitenskript kann keinen Eintrag erzeugen (B-3), deshalb ist der Ausfall nicht von außen auslösbar. Empfehlung: Plätze pro Site oder Verdrängung des ältesten Eintrags *nur* für Sites mit eigenem Eintrag.

**Datenschutz des Hashs:** deterministisch, ungesalzen, auf 160 Bit gekürzt. Eine Umkehr ohne Kandidaten ist praktisch ausgeschlossen. Wer Zugriff auf `storage.session` hat (nur die Erweiterung selbst), kann aber bekannte Adressen bestätigen. Daher **pseudonym, nicht anonym**. Die Lebensdauer ist auf die Browsersitzung begrenzt.

### 4.5 B-5 – DNR-Regel 80

- **Geltungsbereich:** Bedingung `OWN()` = `tabIds:[-1]` + `initiatorDomains:[<Erweiterungs-ID>]`, ohne `resourceTypes`, d. h. alle Typen außer `main_frame`. Die Ausnahme (`excludedRequestDomains: [site]`) hebt nur die *Entfernung* von `cookie`/`authorization`/`proxy-authorization` für Kadris **eigene** Anfragen auf. Seitenanfragen sind von Regel 80 nie betroffen. Eine verwaiste Ausnahme kann deshalb nur Kadris eigenen Abrufen Cookies lassen.
- **Erweiterungsabrufpfade:** Es gibt nur zwei `fetch`-Aufrufe in der Chrome-Fassung: die Brücke (`background.js:391`) und den Kanal (`channel-service.js:41`, nur `127.0.0.1:47899`, nach `netGuard`). Die Kopfphase der Brücke ist über `headerGate` serialisiert. Während einer Ausnahme startet keine zweite Brückenanfrage ihre Kopfphase. Die Typprobe nutzt `redirect:'error'`. Andere Zwecke folgen Weiterleitungen; eine Weiterleitung auf eine andere Site trifft auf die Entfernungsregel, eine auf eine Subdomain derselben Site nicht (gewollt).
- **Parallele Browseranfragen:** nicht betroffen (nicht `OWN`).
- **Neustartreihenfolge:** `netGuard()` läuft beim Laden des Hintergrunds auf oberster Ebene. Es entfernt Regel 80 und alle temporären Regeln (1000–900000), setzt Regel 80 ohne Ausnahme neu und prüft das Ergebnis. Jeder Brückenabruf wartet auf `await netGuard()`, der Kanal auf `precondition()`. Node: Die Ausnahme steht während der Kopfphase und unmittelbar nach dem synchronen Laden des neuen Hintergrunds noch (`rightAfterLoad: ["example.com"]`); nach dem Start-`netGuard` ist sie leer. Es gibt keinen Erweiterungsabruf vor abgeschlossener Bereinigung, weil alle Pfade auf `netGuard` warten. MA5 entfernt Regel 80 aus der Neustart-Bereinigung; das wird erkannt (§8).
- **Harter Browserabsturz in der Kopfphase:** E2E mit SIGKILL auf den Browserprozess während einer verzögerten angemeldeten Anfrage. Vorher Ausnahme `["kadri-a.test"]`, nach dem Neustart des Profils Regeln `40, 51–58, 70, 80` ohne Ausnahme. Das gilt an Basis und Endstand, weil Sitzungsregeln einen Browserneustart nicht überleben.
- **Natürlicher Leerlauf-Stopp des Workers:** **nicht prüfbar**. Unter CDP bleibt der Worker wach. Hilfsweise wurde `ServiceWorker.stopWorker` verwendet.

---

## 5. Weitere offene Punkte (Auftrag §8)

- **4096-Byte-Grenze vs. übertragene Menge:** Der Hintergrund *wertet* höchstens 4096 B aus und bricht den Leser nach dem ersten Stück ab. Der Node-Prüfer des Entwicklers bestätigt das (32 MiB ohne Range: Abbruch nach dem ersten 64-KiB-Stück, kein Vollpuffer); M3 erkennt die Umkehr. Die **übertragene** Menge bestimmen Server und Netzwerkstack. Ignoriert der Server `Range`, können vor dem Abbruch mehr Bytes ankommen, typischerweise ein bis wenige TCP-Fenster. Im Node-Prüfer wird genau ein 64-KiB-Stück gelesen. Die tatsächliche Netzübertragung bei ignorierter Range wurde im Browser **nicht** gemessen. Übertragen werden die Bytes in jedem Fall mit Cookie.
- **Große Antworten, Abbruch, Ressourcen:** zeitbegrenzt (10 s), `ac.abort()`, kein Vollpuffer. Beim Abbruch werden `resetHeaders` und Regel 80 zurückgesetzt (M9b erkennt das Gegenteil).
- **Einmal-URLs und signierte URLs:** Die Probe verbraucht einen Abruf. Eine nur einmal gültige URL ist danach für die native Wiedergabe verbraucht, und die Wiedergabe scheitert. Das ist kein Sicherheitsfehler, sondern ein Funktionsverlust. Mit Cookie gehen bis zu drei Abrufe an dieselbe URL: Probe, `player-resolve`, nativer Abruf.
- **Zwei angemeldete Abrufe je Login-Öffnung** (P3-6, gemessen): Probe `bytes=0-4095` mit Cookie (Ursprung Erweiterung) und `player-resolve` `bytes=0-1` mit Cookie (ohne Origin). Zusätzlich ruft die Seite selbst (`page`, ohne Cookies) und danach der Browser nativ ab. Bewertung: Die zweite Anfrage ist im Erstkontext zulässig. Sie verdoppelt aber die Spuren in Serverprotokollen und verbraucht Einmal-URLs. Eine spätere sichere Lösung wäre, das Weiterleitungsziel aus der Probe zu übernehmen, die dann `redirect:'manual'` statt `'error'` mit begrenzter Zielprüfung bräuchte, oder `player-resolve` nach einer `file`-Probe auszulassen.
- **Funktionsverlust beim Wiederöffnen** (gemessen, Produktfassung): Wird dieselbe angemeldete Adresse innerhalb von 10 Minuten wiedergeöffnet, öffnet sich kein Player und es gibt keinen weiteren Abruf (`ext 0, ownSrc false, playerOpen false`). Ein 401/403 oder Timeout sperrt die Adresse ebenfalls für 10 Minuten (Entwickler B-6). **Mögliche spätere sichere Lösungen (nicht umgesetzt):**
  1. Die Drossel um eine nutzerbestätigte Freigabe pro echtem Tipp ergänzen. Ein zweiter echter Tipp auf dieselbe Adresse darf neu prüfen, wenn seit dem letzten Versuch ein Mindestabstand (z. B. 30 s) vergangen ist und der Versuch aus einem neuen Vorgang stammt.
  2. Die Sperre nach Erfolg kürzer halten als nach Fehler, und sie nach einer Navigation des Hauptdokuments derselben Site zurücksetzen.
  3. Den Player bei Sperre trotzdem öffnen und den Ladeweg über hls.js/MSE versuchen, statt still nichts zu tun. Dazu gehört ein sichtbarer Hinweis.

---

## 6. Baseline-/Endstand-Vergleich (identische endgültige Prüfdateien)

Basis = `85aac7b`-Produktcode mit den Prüfdateien aus `f6a0d75`. Die Fassungen wurden je Stand frisch gebaut.

| Prüfer | Entwickler Basis | **Audit Basis** | Entwickler Ende | **Audit Ende** |
|---|---:|---:|---:|---:|
| `test_p0a_auth_nogo_ext.py` (E2E, Testfassung) | 5/20 | **6/18** (Lauf 1, 1 Zeile ungültig) · **6/19** (Lauf 2) | 19/19 | **19/19** |
| `test_p0a_auth_probe_binding.py` (Komponente) | 4/9 | **4/9** | 9/9 | **9/9** |
| `type_probe_bridge_check.js` (Node) | 40/52 | **40/52** | 52/52 | **52/52** |
| `test_p0a_auth_dnr_ext.py` | 4/4 | **4/4** | 4/4 | **4/4** |
| `test_p0a_auth_type_probe.py` | 20/21 | **20/21** (K5) | 21/21 | **21/21** |
| `test_p0a_auth_type_probe_ext.py` | 31/33 | **31/33** (E1, E13) | 33/33 | **33/33** |
| eigener `x_bridge_audit.js` (Node) | – | **4/14** | – | **14/14** |
| eigener `x_audit_ext.py` (E2E, **Produktfassung**) | – | **9/12** | – | **12/12** |

Die FAIL-Zeilen des eigenen E2E-Prüfers an der Basis sind B-2 CSP-Sandbox ohne CORS (Probe mit `lax`, `sess`, `strict`), B-2 CSP-Sandbox mit CORS (`resolve` mit Cookies) und B-4 SW-Stopp (2 Abrufe, danach 1). Die B-3-Fälle bestehen auch an der Basis und trennen die Stände nicht (§4.3). Auch der Fall mit zwei Tabs besteht an der Basis, weil sich die Tipps zeitlich nicht überlappen.

`test_mp4.py` und `tests/common.py` sind zwischen Basis und Endstand byte-identisch (`git diff --stat 85aac7b f6a0d75` leer); `test_mp4.py` MD5 `8fc23308…`.

---

## 7. Nenner 5/20 (Entwickler, Basis) vs. 19/19 (Endstand) vs. 6/18 (dieses Audit, Basis)

`test_p0a_auth_nogo_ext.py` zählt nicht pro Fall fest, sondern pro *erreichtem* Fall:
- B-1: 5 Prüfungen.
- B-2: je erreichtem Drittkontextfall **2** Prüfungen (Lax/Strict und „ohne Cookies“). Ein nicht erreichter Fall zählt **1** Ungültigkeitszeile („Kadri-Knopf … erreicht (sonst ungültig)“ bzw. „Ladeweg … erreicht“) als FAIL. Der Sandbox-iframe-Fall wird nur protokolliert und nie gezählt.
- 2 Positivkontrollen.
- B-3-Rotation: wird nur gezählt, wenn mehr als ein Kandidat geprüft wurde. Das ist nie der Fall.
- B-4 T5: 1 Prüfung.
- Bereinigung: 1 Prüfung.

Endstand: 5 + 5×2 + 2 + 1 + 1 = **19**.

Basis in diesem Audit: Der Fall „T3P http“ erreichte den Knopf nicht (1 Ungültigkeitszeile statt 2 Prüfungen), daher **18**. Davon sind 6 OK und 12 FAIL. Unter den 12 FAIL ist **1 ungültig** (nicht erreicht, kein Produktbefund). **11 FAIL sind echte Befunde:** B-1 ×2, B-2 ×8 (T3 http/https, T3P https, verschachtelt, je 2), B-4 T5 ×1. Gültig sind damit 6 OK aus 17 gültigen Prüfungen.

In einem zweiten Basislauf wurden alle Fälle erreicht: **6/19**, 13 echte FAIL, keine ungültige Zeile.

Die 6 OK-Zeilen der Basis sind in beiden Läufen dieselben: B-1 Dokument A (positiv), B-1 Kontrolle, B-1 verzögerte Antwort, beide B-2-Positivkontrollen und die Bereinigung.

Der Entwickler meldet für die Basis **5/20**. Mit dem Code von `f6a0d75` ist ein Nenner von 20 nur möglich, wenn eine Zeile hinzukommt. Dafür gibt es zwei Wege:
- Die Rotationsprüfung wird gezählt. Sie wurde in allen drei eigenen Läufen nie gezählt, weil `candidatesProbed` immer 1 war.
- Ein Fall erzeugt seine Prüfzeilen und zusätzlich eine Ungültigkeitszeile. Das ist nach dem Code ausgeschlossen, weil `framed()` nach einer Ungültigkeitszeile `None` zurückgibt.

Die Entwicklerangabe 5/20 ist daher **mit den veröffentlichten Prüfdateien nicht reproduzierbar**. Wahrscheinlich lief der Entwickler mit einem Zwischenstand der Prüfdatei. Sicherheitlich ist das ohne Belang, weil alle echten Basis-FAIL reproduziert sind. Sicher ist: **Die Nenner schwanken, weil ungültige oder nicht erreichte Fälle als zusätzliche FAIL-Zeilen gezählt werden.** Die Abweichung 5 vs. 6 OK passt zu einer Positivkontrolle, die im Entwicklerlauf ausfiel. Ungültige Zeilen werden in diesem Bericht getrennt ausgewiesen. Empfehlung: Ungültige Fälle als `SKIP/INVALID` ausgeben und den Lauf bei jeder ungültigen Positivkontrolle insgesamt als ungültig werten, statt sie in den Nenner aufzunehmen.

---

## 8. Mutationen

Verfahren (`mutate.py`): Für jede Mutation wird ein Wegwerf-Worktree von `f6a0d75` angelegt. Darin werden exakte Textersetzungen vorgenommen; jede Ersetzung muss genau einmal greifen, sonst bricht der Lauf ab. Danach folgen `git diff` mit SHA-256 und der Bau der Test- und Produktfassung. Die **Aktivierung** wird im gebauten Artefakt geprüft: Der neue Text steht in `content.js`/`background.js`, bzw. bei Löschungen fehlt der alte. Anschließend laufen die Prüfer, und Worktree und Fassungen werden entfernt (`cleanedUp: true`). „Erkannt“ heißt: mindestens eine `FAIL`-Zeile eines relevanten Prüfers. Ein Exitcode ≠ 0 ohne `FAIL` oder ein Timeout zählt **nicht**; dieser Fall kam nicht vor. Die Diffs liegen als `diff.patch` mit Protokoll in den Auditläufen. Die Ersetzungen selbst stehen in `mutate.py`, Dict `M`, und sind damit vollständig nachvollziehbar.

| ID | Inhalt | Diff-SHA-256 (12) | aktiv | Prüfer: Ergebnis | erkannt |
|---|---|---|---|---|---|
| M1 | `claimed-file` freigegeben (`src/170`, `src/125`) | `cff270221a4d` ≙ Entw. | ja | `test_p0a_nocors_type.py` 5/16 | **ja** |
| M2 | Same-Site-Grenze aus (Hintergrund + Inhaltsskript) | `2b4228059e87` (Entw. `d08dc172747e`) | ja | Node 48/52 · `test_p0a_auth_type_probe_ext.py` 31/33 (E5) | **ja** |
| M3 | Bytegrenze 4096 aufgehoben | `d255f05f45b4` (Entw. `749d4af1b7b1`) | ja | Node 50/52 (Range ignoriert) | **ja** |
| M4 | Probe folgt Weiterleitungen | `3064421fa447` ≙ Entw. | ja | Node 51/52 | **ja** |
| M6 | Drosseltreffer und Tabellengrenze entfernt | `3bcc8d2c89f4` (Entw. `a58d6ecda16a`) | ja | Node 44/52 · NO-GO-E2E 17/19 | **ja** |
| M7 | nur Site-Prüfung im Inhaltsskript aus | `ebfc660d7928` ≙ Entw. | ja | `test_p0a_auth_type_probe.py` 20/21 (K4) | **ja** |
| M8 | Site-Grenze im Hintergrund aus + `include` für die Probe erzwungen | `f5cdc0a4cafc` (Entw. `6570f30b7d5b`) | ja | Node 48/52 | **ja** |
| M9 | `resetHeaders` erst nach dem Lesen des Körpers (Probe) | `503f5af6e3e3` (Entw. `7e46e7b37cdb`) | ja | Node 52/52 | **nein** – siehe unten |
| M9b | Regel 80 nach dem Abruf nie zurückgesetzt (schärfere Variante) | `05e0d16393c4` | ja | Node 47/52 | **ja** |
| M10 | Schema-Prüfung aus | `96eae49ecb3d` (Entw. `9e20172c83c5`) | ja | Node 50/52 (Herabstufung https→http) | **ja** |
| MB1a | Hintergrund speichert und liefert `file` | `33527fecfd13` (Entw. `bc8d124a3f25`) | ja | Node 49/52 · NO-GO-E2E 17/19 (T2D B, gleiches Dokument) | **ja** |
| MB1b | `file` dokumentweit notiert | `3fd0fbd94adf` (Entw. `835250f5cf2c`) | ja | Bindung 7/9 | **ja** |
| MB2 | `firstPartyContext` → `true` | `c9d3783cdf65` ≙ Entw. | ja | Node 45/52 · NO-GO-E2E 13/19 | **ja** |
| MB3a | Budget nicht verbraucht | `d1c4af25da8d` ≙ Entw. | ja | Bindung 8/9 (Fragmentvarianten) | **ja** |
| MB3b | alte Bindung `srcOf(orig)` ohne Budget | `f4aa7db74e3a` (Entw. `9f60c3185492`) | ja | Bindung 6/9 (Rotation) | **ja** |
| MB4 | Drossel nur im Arbeitsspeicher | `93d03a50e8ba` (Entw. `70693fb3d5cb`) | ja | Node 50/52 · NO-GO-E2E 18/19 (T5) | **ja** |
| **MA1** (B-1, eigen) | `authFile` sticht den restriktiven Beleg | `40f464b8d6d5` | ja | `test_p0a_auth_type_probe.py` 20/21 (K1) · Bindung 9/9 | **ja** |
| **MA2** (B-1, eigen) | `authFile` wird an den nächsten Vorgang im Dokument weitergegeben | `08b7509e2b9e` | ja | Bindung 8/9 · NO-GO-E2E 18/19 (gleiches Dokument) | **ja** |
| **MA3** (B-2, eigen) | Prüfung `origin === 'null'` entfernt | `cca68de01f5e` | ja | Node 50/52 · `x_bridge_audit.js` 12/14 · `x_audit_ext.py b2` 0/2 (CSP-Sandbox, E2E) | **ja** |
| **MA4** (B-3, eigen) | Produktfassung mit offenem Shadow-DOM (`attachShadow({mode:'open'})` im gebauten `content.js`; der Repo-Diff ist nur eine Markierung) | `ec1e48eac1ed` | ja (`prodOpenShadow: true`) | `x_audit_ext.py b3` (Produktfassung) 3/5: Ein Seitenskript löst eine angemeldete Probe aus (`authProbes: 1`) | **ja** (nur Auditprüfer) |
| **MA5** (B-5, eigen) | `netGuard` setzt Regel 80 beim Start nicht zurück | `04aea0791164` | ja | `x_bridge_audit.js` 13/14 (`afterInit: ["example.com"]`) · `test_p0a_auth_dnr_ext.py` **4/4** | **ja** (nur Auditprüfer) |
| **MA6** (B-4, eigen) | Reservierung nicht serialisiert | `932d2a2c32b8` | ja | Node **52/52** · `x_bridge_audit.js` 13/14 (**4 Abrufe** bei 15 ms Speicherlatenz) · `x_audit_ext.py b4` 4/4 | **ja** (nur Auditprüfer) |

„≙ Entw.“: Der Diff-Hash ist identisch mit dem Entwicklerbericht, die Mutation also exakt reproduziert. Die übrigen Entwicklermutationen sind aus der Beschreibung im Handoff §8 rekonstruiert, weil das Mutationsskript des Entwicklers nur in dessen Scratchpad lag. Die Hashes weichen deshalb ab; Ziel und Prüfer stimmen überein. Zur Zuordnung: Die Entwicklermutationen M1–M10 (ohne M5) liefen auf `3ab45ea`, die Audit-Rekonstruktionen auf `f6a0d75`. Zwischen beiden Ständen hat sich nur die Doku geändert.

**M9 nicht erkannt, Bewertung äquivalent:** In meiner Rekonstruktion wird die Ausnahme erst nach dem Lesen der höchstens 4096 B zurückgenommen. Während des Körperlesens hält die Anfrage weiterhin das `headerGate`, und keine andere Kadri-Anfrage kann in ihre Kopfphase eintreten. Weiterleitungen sind für die Probe verboten (`redirect:'error'`). Die längere Ausnahme kann deshalb von keinem anderen Abruf genutzt werden; die Mutation ist sicherheitlich äquivalent. Die schärfere Variante **M9b** (nie zurücksetzen) wird erkannt. Die Entwicklerangabe „M9 erkannt (Node 50/52)“ ist mit meiner Rekonstruktion nicht reproduziert. Der Entwickler-Diff war nicht verfügbar.

**Äquivalente Mutation `userTap`:** Den Aufrufer `openBrowserPlayer(v,{userTap:true})` gibt es nur in `onPlayerTap`. Eine Mutation „`userTap` immer wahr“ ändert das Verhalten nicht und wurde nicht als Gegenprobe gezählt.

---

## 9. Regression (Endstand `f6a0d75`, frische Testfassung, Helper `6e553fc`)

| Bereich | Entwickler | **Audit** |
|---|---|---|
| `tests/test_mp4.py` (unverändert) | 143/143 | **143/143** |
| Chromium-Komponenten (31 Programme) | 602/602 | **602/602** |
| davon frühere P0-Gegenproben: `test_p0a_nocors_type.py` (P0-1) | 16/16 | **16/16** |
| `test_p0a_type_eviction.py` / `test_p0a_type_overflow.py` (P0-2) | 13/13 · 7/7 | **13/13 · 7/7** |
| `test_p0a_preview_alternative.py` (P0-3) | 5/5 | **5/5** |
| `test_p0a_source_type.py` · `native_hls_completeness` · `hls_variant_guard` · `manifest_identity` | 26 · 30 · 13 · 13 | **26 · 30 · 13 · 13** |
| `test_p0a_auth_probe_binding.py` · `test_p0a_auth_type_probe.py` | 9/9 · 21/21 | **9/9 · 21/21** |
| Node-Programme | 32/32 | **39/39** (27 unter `tests/`, 12 unter `tests/channel/`). `channel_mutation_check.js` brach zunächst mit `ENOENT dist/test` ab. Die im Dateikopf genannte Vorbedingung (`node tools/build.js --test`) war nicht erfüllt; mit erfüllter Vorbedingung erkennt er 53/53 Mutanten. Ein Produktfehler ist das nicht. |
| `type_probe_bridge_check.js` | 52/52 | **52/52** |
| DASH-Dispatcher (`tests/channel/dash_unit_check.js`) | 104/104 | **104/104** |
| Vertraulichkeit (`confidential_names_check.js`) | PASS (1333) | **PASS (1334 getrackte Dateien)**; mit diesem Bericht und den Auditprüfern erneut **PASS (1343)** |
| `test_p0a_auth_nogo_ext.py` · `test_p0a_auth_dnr_ext.py` · `test_p0a_auth_type_probe_ext.py` | 19/19 · 4/4 · 33/33 | **19/19 · 4/4 · 33/33** |
| `test_p0a_nocors_extension.py` | 2/2 | **2/2** |
| basic · HLS · frame_ui · direct_dl · dash_bind · helper | 7 · 24 · 61 · 87 · 28 · 18 | **7/7 · 24/24 · 61/61 · 87/87 · 28/28 · 18/18** |
| Kanal mit Browser (`channel_browser`, `channel_integration`, `dash_integration`, `hls_integration`, `download_integration`) | – | **34/34 · 74/74 · 26/26 · 109/109 · 44/44** |
| eigene Auditprüfer | – | `x_bridge_audit.js` **14/14**, `x_audit_ext.py` (Produktfassung) **12/12** |

**Altbefunde, getrennt ausgewiesen, nicht als PASS gewertet:**
- `test_dash_msg.py` **20/23 – FAIL**. Es sind dieselben drei Diagnosefälle: `dash:manifest` mit Bindung `ambiguous(start-timing)`, die Manifest-Einordnung und die Netzwerk-/Registry-Zeile. Offener Gate-2-Altbefund.
- `test_dash_dl.py` **Abbruch** vor den Assertions: `Page.evaluate: SyntaxError: missing ) after argument list`. Offener Gate-2-Altbefund.

Eine neue Regression gibt es nicht.

---

## 10. Nicht geprüfte Bereiche

**Nicht bestanden, nicht geprüft:**
- **Android, Samsung Internet, Vivaldi, Firefox:** nicht geprüft und **nicht als bestanden zu werten**. Die Firefox-Fassung (`firefox/background.js`) hat andere Senderangaben (P3-2).
- **Geräteprüfungen:** keine durchgeführt.
- **Drittanbieter-Cookie-Blockierung, partitionierte Cookies (CHIPS), Inkognito, Cookie-Voreinstellungen:** nicht geprüft.
- **Natürlicher Leerlauf-Stopp des Service Workers:** unter CDP nicht herstellbar; ersetzt durch `ServiceWorker.stopWorker`.
- **Echte Änderung der Systemuhr:** nicht durchgeführt; ersetzt durch eingespeiste Zeitpunkte in der Zukunft (E2E) und eine verschobene Uhr (Node).
- **Kandidatenrotation E2E mit mehreren Kandidaten:** nicht hergestellt; nur Komponentenbeweis.
- **Navigation zwischen `connect` und `req` desselben Ports:** E2E nicht hergestellt; nur Node (Tab-Adresse einer anderen Site).
- **Qualitätsstufen und Fallbacks** im B-1-Kontext: E2E nicht einzeln, nur Code-Inventar und Komponente.
- **Firefox-Fassung** (`firefox/background.js`): Nur `ff_net_check.js` lief (Node, Exitcode 0). Es gab keinen Browserlauf, also auch **kein Bestehen**.

---

## 11. Reproduktion

Dateien unter `docs/handoffs/audit-p0a-nogo-recheck/`:

| Datei | Zweck |
|---|---|
| `x_bridge_audit.js` | Node, echter `chrome/background.js`. B-2-Randfälle, Zweckinventar, B-4-Speicher, Varianten, ungültige Daten, Uhr, volle Tabelle, B-5-Neustart. `node x_bridge_audit.js <kadri>/chrome/background.js` |
| `x_audit_ext.py` | E2E mit echter Erweiterung. Abschnitte `b3 toctou b2 b4 crash`. Aufruf aus `<kadri>/tests`, nutzt `auth_probe_servers.py` und `common.py` aus `f6a0d75` |
| `mutate.py` | Mutationsläufer (Wegwerf-Worktree von `f6a0d75`, exakte Ersetzung, Diff und SHA-256, Aktivierungsnachweis im gebauten Artefakt, Prüfer, Aufräumen) |
| `buildext.js` | ungepackte Chrome-Fassung `test|prod` aus einem Worktree (`write()` aus `tools/build.js`) |
| `run.sh`, `suite.sh`, `nodeall.sh`, `master.sh` | Läufer (Pfade über `AUDIT_DIR`) |

Ablauf:

```sh
export AUDIT_DIR=/tmp/kadri-audit KADRI_CHROMIUM=<Chrome for Testing 158>
git clone https://github.com/Owndot/Kadri $AUDIT_DIR/audit/kadri && git -C $AUDIT_DIR/audit/kadri checkout f6a0d75
git -C $AUDIT_DIR/audit/kadri worktree add $AUDIT_DIR/basex 85aac7b
# Basis mit identischen Prüfdateien:
git -C $AUDIT_DIR/audit/kadri diff --name-only 85aac7b f6a0d75 -- tests | xargs -I{} cp $AUDIT_DIR/audit/kadri/{} $AUDIT_DIR/basex/{}
# Helper-Harness: video-assistent-helper @ 6e553fc bauen, Ergebnis nach $AUDIT_DIR/harness
for v in kadri:audit/kadri base:basex; do for m in test prod; do
  node buildext.js $AUDIT_DIR/${v#*:} $AUDIT_DIR/ext/${v%%:*}-$m $m; done; done
cd $AUDIT_DIR/audit/kadri/tests && KADRI_EXT=$AUDIT_DIR/ext/kadri-prod HELPER_HOST_DIR=$AUDIT_DIR/harness \
  xvfb-run -a python3 -u <pfad>/x_audit_ext.py            # Basis: cd $AUDIT_DIR/basex/tests, KADRI_EXT=…/base-prod
node <pfad>/x_bridge_audit.js $AUDIT_DIR/audit/kadri/chrome/background.js
python3 mutate.py M1 M2 M3 M4 M6 M7 M8 M9 M9b M10 MB1a MB1b MB2 MB3a MB3b MB4 MA1 MA2 MA3 MA4 MA5 MA6
```

Die Skripte erwarten folgende Ablage: `$AUDIT_DIR/auditchecks/` für `x_*.py`, `x_*.js` und `mutate.py`, `$AUDIT_DIR/tools/` für `buildext.js` und `*.sh`, `$AUDIT_DIR/logs/` für die Protokolle. Mutations-Worktrees liegen unter `$AUDIT_DIR/mut/`, die Fassungen unter `$AUDIT_DIR/mut-ext/`. Der Kanal-Mutationsprüfer braucht vorher `node tools/build.js --test` im Kadri-Worktree (`dist/` ist in `.gitignore`).

Die Prüfer setzen nur synthetische Testcookies (Wert `1`) für die Testdomänen `*.kadri-a.test`. Echte Zugangsdaten oder Cookie-Werte enthalten sie nicht.

Browserläufe nacheinander ausführen, weil Ports 8790/8791/8443/47811 gemeinsam genutzt werden. Die Protokolle enthalten nur Pfade, Cookie-Namen und Zähler.

---

## 12. Empfehlungen und Gate-Entscheidung

### 12.1 Minimale Korrekturen (keine davon ist in diesem Audit umgesetzt)

| Nr. | Befund | Empfehlung | Regressionsprüfung | spätestens |
|---|---|---|---|---|
| 1 | P2-2 | Für **jeden** Brückenzweck außerhalb von `firstPartyContext` erzwingt der Hintergrund `anonymous` (allgemein in `onConnect`, nicht nur für `player-resolve`). Zwecke, die eine Sitzung brauchen, werden ausdrücklich freigegeben. | Erweiterung von `x_bridge_audit.js` (Zweck `''` aus iframe/opak → `omit`); E2E Untertitel und Browser-Download aus iframe unter fremder Hauptseite ohne Lax/Strict-Cookies | **vor Gate 2** |
| 2 | P2-1 | Nach `loadedmetadata` prüfen, dass das Element eine progressive Datei dekodiert, sonst `tryNext()`. Alternativ das native Laden auf die Bytes der Probe stützen (keine zweite Typentscheidung). | `x_audit_ext.py toctou`: 0 native Master- und Variantenabrufe | vor Gate 2 |
| 3 | P3-1 | `isTrusted` als zweite Linie wieder einführen. `tests/common.py open_player` auf echte Eingabe umstellen (CDP `DOM.getBoxModel` + `Input.dispatchMouseEvent`, wie in `x_audit_ext.py real_tap`). Release-Prüfung: Kein `mode: 'open'` in `dist/chrome/content.js`. | `x_audit_ext.py b3` mit Produktfassung; MA4 muss weiter erkannt werden | vor Gate 2 |
| 4 | P3-2 | `firstPartyContext` mit fail-closed bei fehlendem `origin`, `documentLifecycle` oder `url`, Origin-Abgleich mit `from` | `x_bridge_audit.js` B2a–B2c und B2k → kein Abruf | vor Firefox-Freigabe |
| 5 | P3-3 | Ungültige Daten und Zukunftszeitpunkte sperren; Salz pro Sitzung; Plätze pro Site | `x_bridge_audit.js` B4 (kaputt/Uhr → 0 Abrufe; volle Tabelle anderer Site → Abruf) | vor Gate 2 |
| 6 | P3-7 | Entwicklerprüfer um asynchronen Speicher-Mock, Neustart-Bereinigung von Regel 80 und einen B-3-Lauf mit der Produktfassung ergänzen | MA4, MA5 und MA6 müssen von Entwicklerprüfern erkannt werden | mit P0-B |
| 7 | P3-5 | K5 so umbauen, dass die erste verzögerte Antwort `file` liefert. Positiven Wiederöffnungsfall in E1/E13 ergänzen. | K5 rot gegen MA2 | mit P0-B |
| 8 | §7 | Ungültige Fälle als `INVALID` ausgeben, nicht im Nenner zählen; ungültige Positivkontrolle = ungültiger Lauf | – | mit P0-B |
| 9 | Funktion | Wiederöffnen nach Mindestabstand bei neuem echtem Tipp zulassen (§5) | E1 positiv nach Abstand | Produktentscheidung |

### 12.2 Abhängigkeiten für P0-B

- P0-B darf weder die Typprobe noch `player-resolve` noch einen anderen Brückenzweck als Quelle für eine DASH-Bindung oder Freigabe nutzen. `file` aus dem Sitzungsweg bleibt vorgangsgebunden (`st.authFile`) und ist **kein** dokumentweiter Beleg. MB1b und MA2 müssen erkannt bleiben.
- P0-B darf keinen neuen authentifizierten Abrufweg einführen; der Plan sieht keinen vor. Andernfalls wird P2-2 zur Gate-1-relevanten Frage.
- Die Mutationen dieses Audits (insbesondere MB1a, MB1b, MB2, MA1–MA6) sind bei P0-B erneut zu laufen.

### 12.3 Entscheidung

**Gate 1: GO** – ausschließlich für die **isolierte interne P0-B-Entwicklung** auf einem eigenen Branch ab `f6a0d75`.

- Es gibt keinen bestätigten P0-Fehler.
- Die zentrale Vertrauensgrenze von B-3 ist für die ausgelieferte Fassung geklärt und per E2E mit echter Eingabe belegt. Die Härtung (P3-1) ist empfohlen.
- Kein offener P1, den P0-B berührt. Die offenen P2-1 und P2-2 sind vorbestehend und werden von P0-B nach Plan nicht erweitert. Sie sind vor Gate 2 zu schließen.
- Auflagen: §12.2 einhalten; Empfehlungen 6–8 zusammen mit P0-B umsetzen.

**Kein Merge, keine Produktfreigabe, kein Release.** **Gates 2–4 bleiben gesperrt.** Android, Samsung Internet, Vivaldi, Firefox und alle Geräteprüfungen sind **nicht geprüft und nicht bestanden**.
