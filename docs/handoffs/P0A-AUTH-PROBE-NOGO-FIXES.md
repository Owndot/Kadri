# P0-A · Korrektur der angemeldeten Typprobe nach unabhängigem NO-GO (B-1 bis B-4)

**Entwicklerstand, keine unabhängige Verifikation. Gate 1 bleibt NO-GO**, bis ein separater Reviewer diesen Produktstand bewertet. Gates 2–4 bleiben gesperrt. Alle Zahlen in diesem Bericht sind eigene Messungen; Zahlen des Audits sind ausdrücklich als solche gekennzeichnet.

| Befund | Status (Entwicklersicht) |
|---|---|
| B-1 (P0) positives `file` aus dem Gedächtnis | **behoben** – gemessen in Komponente und echter Erweiterung (T2D 0/0) |
| B-2 (P1) Cookie-Kontext im Drittkontext | **behoben für Typprobe und `player-resolve`**; andere Brückenzwecke unverändert (vorbestehend, offen) |
| B-3 (P2) Bindung an einen Öffnungsvorgang | **behoben** – Komponente (120 → 1); E2E-Angriff in der Erweiterung **nicht reproduzierbar** (siehe 4) |
| B-4 (P2) Drosselung über SW-Neustart | **behoben** innerhalb der Browsersitzung (1 → 0 → 0); Browserneustart setzt zurück (dokumentiert) |

## 1. Basis, Branch, Commits

- Grundlage: Auditbericht `audit/p0a-auth-type-probe-review` @ `4f99cb8bfd61628f5846fa994033606189b3e814` (Parent `85aac7b`), frisch von GitHub geholt und vollständig gelesen. Er wurde nicht als Produktbasis verwendet.
- Fix-Branch `fix/p0a-auth-probe-nogo`, abgezweigt von Produktstand `85aac7bfa4616a9945b7e9f507c2db2fbd0bea6c`; Kette `85aac7b → addee1f → 057a99f → 6011d74` verifiziert. Kein Merge, kein Force-Push; `main` unverändert.

| # | Befund | SHA | Parent |
|---|---|---|---|
| 1 | B-1 | `19eee761e4a35f5a6ced75a5b58474bc4d0d7a15` | `85aac7b` |
| 2 | B-3 (erste Fassung mit `isTrusted`) | `d5304de50e138363e3e038e2277674f59c9180ee` | `19eee76` |
| 3 | B-2 | `8849a560fe661436de33e4cf958535033aaadcf8` | `d5304de` |
| 4 | B-3 Korrektur (Vertrauensgrenze ohne `isTrusted`, Begründung in 4) | `d773fc2be488a96834ab3b1c2ac7baccd18829e4` | `8849a56` |
| 5 | B-4 + Gegenproben (Node, NO-GO-E2E, Serverpfade) | `318589e87e8951774e9d8de8943a168d6321c10c` | `d773fc2` |
| 6 | Test DNR-Regel 80 bei Tab-Schließen/SW-Stopp | `6488888fd5fee093cb83980160c99fce0e5e2d07` | `318589e` |
| 7 | Test B-3-Budget (Fragmentvarianten) | `3ab45ea3062cc135430f2fdff790eb6fbd966419` | `6488888` |
| 8 | Dieser Bericht | Kopf des Branches | `3ab45ea` |

Abhängigkeiten: B-1 und B-4 betreffen beide das Gedächtnis im Hintergrund. B-1 legt fest, dass es nie `file` liefert; B-4 verlegt es in den Sitzungsspeicher. B-3 nutzt den öffnungsgebundenen Beleg aus B-1.

**Geänderte Dateien** (`git diff --stat 85aac7b..3ab45ea`):
- Produkt: `chrome/background.js`, `src/040-quellen-netzwerk.js`, `src/125-player-hls.js`, `src/130-player-aufbau.js`, `src/170-player-laden.js`, `src/230-player-vorschau.js`, `src/260-player-schliessen.js`.
- Tests: `tests/auth_probe_servers.py`, `tests/test_p0a_auth_dnr_ext.py` (neu), `tests/test_p0a_auth_nogo_ext.py` (neu), `tests/test_p0a_auth_probe_binding.py` (neu), `tests/test_p0a_auth_type_probe.py`, `tests/test_p0a_auth_type_probe_ext.py`, `tests/type_probe_bridge_check.js`.
- Leer für `chrome/manifest.json`, `chrome/rules.json`, `chrome/prelude.js`, `firefox/`, `channel/`, `vendor/`, `tools/`, `.github/`, `package.json`.
- Keine neue Berechtigung (`storage` bestand bereits), keine neue DNR-Regel. Helper `6e553fc` nur als Desktop-Harness.

**Prüfumgebung:** Chrome for Testing 158.0.8127.36 unter Xvfb, echter Service Worker, ungepackte Testfassung über `write(dir,'chrome',true)` (kein ZIP, kein `dist/`). Python-Playwright 1.58, Node 22.23.5, OpenSSL 3.5.9; Testzertifikat nur zur Laufzeit im Temp-Verzeichnis erzeugt, nicht eingecheckt. Hosts per `--host-resolver-rules` auf 127.0.0.1, dazu `--ignore-certificate-errors` und `--no-proxy-server`. Der Umgebungsproxy darf die Testanfragen nicht erhalten.

## 2. B-1 (P0) – kein historisches `file` als Freigabe

**Ursache:**
- Das Hintergrundgedächtnis (`addee1f`) gab einen gespeicherten Typ ohne Bindung an Dokument, Sitzung oder Vorgang zurück.
- Das Inhaltsskript speicherte das angemeldete `file` dokumentweit (`fileTypes`, `authProbes`-Cache mit geteiltem Versprechen).

**Korrektur:**
- **Hintergrund:** Ein Treffer liefert höchstens `hls`/`dash` (einschränkend), nie `file`.
- **Inhaltsskript:** kein Cache und kein geteiltes Versprechen für die angemeldete Probe. Ein `file` wird nicht dokumentweit vermerkt, sondern nur an den Öffnungsvorgang gebunden (`st.authFile`). An allen Freigabestellen gilt `mediaTypeFor(st, u)`: eigenes natives Laden, `hlsNativeStartAllowed` für Originalstart, Seek, Stallwächter und Capture sowie die Vorschau.
- **Einschränkende Belege:** `hls`/`dash` wirken weiter dokumentweit; `dash` wird MPD-Identität. Sie führen nie zu einer nativen Freigabe, `hls` nur auf den bewachten hls.js-Weg.

| Messung (echte Erweiterung, `test_p0a_auth_nogo_ext.py`) | `85aac7b` | Fix |
|---|---|---|
| T2D: Dokument A angemeldet (`file`, dekodiert), abmelden, Dokument B mit derselben Adresse (jetzt HLS-Master, Variante als MPD bekannt) | eigenes natives Laden, **4 native Master-, 2 native Variantenabrufe** (Audit: 5/2) | kein eigenes Laden, **0/0**; angemeldeter Abruf: 0 (gedrosselt) |
| Gleiches Dokument, zweiter Öffnungsvorgang nach Abmelden | eigenes natives Laden mit altem `file` | kein Start, 0/0 |
| Kontrolle: leeres Gedächtnis, abgemeldet | 1 Probe → `hls`, 0/0 | 1 Probe → `hls`, 0/0 |
| Verzögerte positive Antwort (4 s), währenddessen Dokumentwechsel und neuer Tipp | kein Start | kein Start (1 angemeldeter Abruf insgesamt) |
| Positiv: aktueller angemeldeter Dateifall (Dokument A) | dekodiert | dekodiert |

Komponente (`test_p0a_auth_probe_binding.py`): Im gleichen Dokument bekommt der zweite Vorgang keinen alten Beleg, und `mediaTypeOf` sieht das angemeldete `file` nicht dokumentweit (Basis: `file`).

**Verschärfte Entwicklererwartungen** (eigene Prüfer der Vorrunde, keine Originalsuiten): K5 („zweiter Tipp während der Probe startet mit dem Beleg“), E1-Wiederöffnen und E13-zweiter-Tipp verlangten die Freigabe durch den Beleg eines früheren Vorgangs. Das widerspricht der neuen Invariante. Sie verlangen jetzt **keinen** Start und keinen weiteren angemeldeten Abruf (Basis: 20/21 bzw. 31/33). Folge ist ein **Funktionsverlust**: Wiederöffnen derselben angemeldeten Adresse innerhalb von 10 Minuten startet nicht den eigenen Player.

Worker-Neustart: Die Drossel liegt jetzt im Sitzungsspeicher (B-4) und speichert nie `file`. Mehrere Frames: eingebettete Dokumente erhalten keine angemeldete Probe (B-2).

## 3. B-2 (P1) – Cookie-Kontext des Browsers nicht umgehen

**Korrektur:** gemeinsamer Guard `firstPartyContext(sender, from)` aus Browserangaben (`runtime.Port.sender`). Er verlangt Hauptfenster (`frameId === 0`), keine opake Herkunft (`origin !== 'null'`), aktives Dokument (`documentLifecycle`) und dieselbe Site mit demselben Schema wie `sender.tab.url`. Andernfalls wird die Typprobe ohne Abruf abgelehnt, und `player-resolve` (`bytes=0-1`) läuft nur anonym. Kadri bildet keine Cookie-Logik nach; im Zweifel geht keine Sitzung mit. Im Inhaltsskript erhalten eingebettete Fenster zusätzlich kein Probe-Budget (B-3).

| Messung (echte Erweiterung) | Video der Seite im Frame | `85aac7b` Probe / Resolve | Fix Probe / Resolve |
|---|---|---|---|
| T3 http, MP4 ohne CORS, iframe A unter B | keine Cookies | `lax`+`strict` / – | keine Probe / – |
| T3 https | nur `nonesec` | `lax`+`nonesec`+`strict` / – | keine Probe / – |
| T3P http, MP4 mit CORS | keine | – / `lax`+`strict` | – / **ohne Cookies** |
| T3P https | nur `nonesec` | – / `lax`+`nonesec`+`strict` | – / ohne Cookies |
| verschachtelt A→B→A | keine | – / `lax`+`strict` | – / ohne Cookies |
| Sandbox-iframe (`allow-scripts`, opak) | – | **nicht erreichbar** (kein Kadri-Knopf) | nicht erreichbar – **keine Aussage** |
| Positiv: Hauptfenster derselben Site | – | 1 angemeldete Probe, dekodiert | 1 angemeldete Probe, dekodiert |
| Positiv: eingebettet, öffentliche MP4 mit CORS | – | dekodiert | dekodiert, ohne angemeldeten Abruf |

Node (`type_probe_bridge_check.js`): abgelehnt ohne Abruf bei iframe unter fremder Hauptseite, iframe unter gleicher Site (verschachtelt nicht nachweisbar), opakem Hauptfenster, Tab-Adresse anderer Site (Navigation) und nicht aktivem Dokument. `player-resolve` läuft aus iframe und opakem Fenster mit `omit`, aus dem Hauptfenster mit `include`.

**Nicht geprüft und keine Gleichwertigkeit behauptet:** Drittanbieter-Cookie-Blockierung, partitionierte Cookies (CHIPS), Inkognito. Kadri sendet im Drittkontext gar keine Sitzung, also nie mehr als der Browser; dass in solchen Kontexten jede angemeldete Wiedergabe als Funktionsverlust entfällt, ist beabsichtigt.

**Offen (vorbestehende Klasse, nicht in diesem Auftrag):** Andere angemeldete Brückenzwecke aus eingebetteten Dokumenten (Untertitel, „Laden über den Browser“/Helper-Pull, Diagnose) folgen weiter der Regel „gleiche Site wie das *Frame*“. Ihre Absicherung ginge über den eng begrenzten Auftrag hinaus und ist ein **verbleibender P1** dieser Klasse.

## 4. B-3 (P2) – höchstens eine angemeldete Probe je Öffnungsvorgang

**Korrektur:**
- `openBrowserPlayer(orig, { userTap })` legt beim Tipp `st.authProbe = { key: mediaEvidenceKey(srcOf(orig)), left: 1 }` fest, nur im Hauptfenster.
- `tryNext` lässt die angemeldete Probe nur für genau diesen Schlüssel zu und verbraucht das Budget **vor** jeder asynchronen Arbeit.
- Umschreiben von `orig.src`, Quellwechsel, Mehrfachauslösung, verspätete Antworten oder erneuter Dispatch füllen es nicht auf.
- Kein automatischer Wiederholungsversuch.

**Vertrauensgrenze:** `userTap` setzt nur `onPlayerTap`, also Kadris Knopf und dessen vom Hintergrund weitergereichten Tipp für eingebettete Videos, die aber kein Budget haben.
- Im Produkt liegt der Knopf in einem **geschlossenen** Shadow-DOM, sein Listener in der isolierten Welt. Die Seite erreicht weder Knopf noch Funktion; ein Klick auf das Host-Element erreicht den Listener nicht.
- Die erste Fassung (`d5304de`) verlangte zusätzlich `isTrusted`. Das ist verworfen (`d773fc2`): Die **unveränderten** Prüfstände (`tests/common.py`, `test_mp4.py`) lösen den Knopf im Test-Bau programmatisch über den dort geöffneten Shadow-DOM aus, und die Login-Wiedergabe startete gemessen nicht mehr.

| Messung | `85aac7b` | Fix |
|---|---|---|
| Komponente: Rotation von `orig.src` über 120 Kandidaten (wie Audit X1) | **120** Hook-Aufrufe (Audit: 83) | 1 |
| Komponente: statisch | 1 | 1 |
| Komponente: fünf Kandidaten mit gleichem Schlüssel (Fragment) | 1 (damaliger Cache) | 1 – erkennt die Budget-Mutation |
| Komponente: nach dem Tipp umgeschriebenes `orig.src` | Probe der neuen Adresse | keine |
| Komponente: Öffnen ohne Knopf-Tipp | Probe + Start | keine Probe |
| Komponente: zweiter echter Vorgang mit neuer Adresse | 2 Proben, beide dekodiert | 2 Proben, beide dekodiert |
| **E2E** (Erweiterung, Seite mit `<source>`-Kandidaten, die `orig.src` alle 40 ms umschreibt) | 1 Probe, **nur 1 Kandidat geprüft** | 1 Probe, 1 Kandidat |

Der E2E-Angriff war **nicht reproduzierbar**, weil Kadri bei dieser Seite nur einen Kandidaten bildet. Die Gegenprobe wird dann nicht gewertet, nur protokolliert. Für die Erweiterung bleibt die ursprüngliche Ausweitung eine Hypothese; Mehrkandidatenquellen (META-Sites, `localNear`-Qualitäten) wurden nicht E2E nachgestellt.

## 5. B-4 (P2) – Drosselung über Worker-Neustart

**Korrektur:**
- Die Sperre liegt in `chrome.storage.session`. Das ist die bestehende Berechtigung `storage`; der Speicher gilt nur in vertrauenswürdigen Kontexten der Erweiterung und endet mit der Browsersitzung.
- **Gespeichert** wird je Versuch nur ein zweckgebundener SHA-256-Schlüssel (160 Bit) über Adresse ohne Fragment, dazu Zeitpunkt und höchstens `hls`/`dash`. Keine Adresse, keine Query, kein Cookie, kein Inhalt, nie `file`.
- **Reservierung:** serialisiert **vor** dem Abruf. Auch abgebrochene oder fehlgeschlagene Proben zählen.
- **Volle Tabelle:** Bei 256 gültigen Einträgen gibt es keinen neuen Versuch; aktive Einträge werden nicht verdrängt.
- **Fehler:** Jeder Speicher- oder Hashfehler bedeutet: kein Abruf.

| Messung | `85aac7b` | Fix |
|---|---|---|
| T5 E2E: Tipp → Neuladen → echter SW-Stopp (CDP) + Neuladen | **1 → 0 → 1** | 1 → 0 → **0** |
| Node: Neustart des Hintergrunds (Sitzungsspeicher bleibt) | 2 Abrufe | 1 Abruf, danach `unknown` |
| Node: Speicherinhalt | – (leer) | keine Adresse, Query, Cookie oder `file` |
| Node: vier gleichzeitige Anfragen | 1 Abruf | 1 Abruf |
| Node: Speicherfehler | Abruf | kein Abruf |
| Node: TTL 9:59 / 10:01 | gesperrt / neu | gesperrt / neu zulässig |
| Node: Tabelle voll (300 Versuche) | ältester verdrängt → Abruf | kein Abruf |

**Browserneustart:** Der Sitzungsspeicher ist danach leer, also ist ein neuer Versuch je Adresse möglich. Der bisherige Bericht versprach nur „über Neuladen und Tabs“; ein Browserneustart ist ausdrücklich **nicht** abgedeckt.

## 6. Kleinere Befunde

- **4096-Byte-Grenze:**
  - Sie ist ein **Auswerte-**, kein Netzlimit. Bei ignoriertem Range sendete der Server bis zum Abbruch 6,3–8,8 MB (eigene Läufe; Audit 7.536.640 B).
  - Der Hintergrund liest höchstens 4096 B; der Node-Prüfer zeigt, dass nach dem ersten Stück abgebrochen wird. Die Zeitgrenze ist 10 s, ohne Vollpuffer.
  - Eine harte Netzgrenze ist im Browser nicht durchsetzbar und wird nicht behauptet.
- **Zwei angemeldete Abrufe je Login-Öffnung**, gemessen am Fix: Typprobe `0-4095` mit `sess` (206, 4096 B) und bestehender `player-resolve` `0-1` mit `sess` (206, 2 B). Die Resolve-Architektur ist unverändert, nur B-2 ist darauf angewandt.
- **DNR-Regel 80** (`test_p0a_auth_dnr_ext.py`, Basis und Fix 4/4):
  - Ein Tab, der in der Kopfphase geschlossen wird, entfernt die Ausnahme.
  - Bei einem harten SW-Stopp in der Kopfphase **bleibt die Ausnahme im gestoppten Zustand stehen** (vorbestehend, B-5, ohne Verbraucher). Nach dem Neustart wird sie vor jedem Abruf entfernt.
  - Ein über Weiterleitung auf die ausgenommene Site gelangender Kadri-Abruf trägt deren Cookies nicht.
- **Nicht geprüft:** Browserabsturz, natürliche Leerlauf-Beendigung (unter CDP bleibt der SW wach), Inkognito und Cookie-Voreinstellungen.

## 7. Testmatrix (Rot/Grün mit identischen Prüfdateien)

Befehle (Beispiele): `cd tests && KADRI_EXT=<Testfassung> KADRI_CHROMIUM=<chrome> HELPER_HOST_DIR=<harness> xvfb-run -a python3 test_p0a_auth_nogo_ext.py`; Komponente `python3 test_p0a_auth_probe_binding.py`; Node `node tests/type_probe_bridge_check.js chrome/background.js`. Die Basis lief in einem Worktree auf `85aac7b` mit kopierten Prüfdateien.

| Prüfer | `85aac7b` | Fix |
|---|---:|---:|
| `test_p0a_auth_nogo_ext.py` (neu, Erweiterung) | **5/20** | 19/19 |
| `test_p0a_auth_probe_binding.py` (neu, Komponente) | **4/9** | 9/9 |
| `type_probe_bridge_check.js` (erweitert) | **40/52** | 52/52 |
| `test_p0a_auth_dnr_ext.py` (neu) | 4/4 | 4/4 |
| `test_p0a_auth_type_probe.py` (verschärft) | 20/21 | 21/21 |
| `test_p0a_auth_type_probe_ext.py` (verschärft) | 31/33 | 33/33 |
| `tests/test_mp4.py` (unverändert) | – | **143/143** |

Zur NO-GO-E2E auf der Basis: 20 statt 19 Prüfungen, weil dort im zweiten Lauf eine Positivkontrolle den Kadri-Knopf nicht erreichte. Sie wird dann als ungültig gezählt; im ersten Basislauf bestand sie. Nicht erreichbare Fälle (Sandbox, B-3-E2E mit nur einem Kandidaten) werden nur protokolliert.

## 8. Mutationsmatrix

Jede Mutation lief in einem Wegwerf-Worktree auf `3ab45ea`. Vor jedem Lauf wurde der veränderte Code belegt (`git diff --stat` und SHA-256 des Diffs), die Testfassung neu gebaut, und danach wurde die Mutation zurückgesetzt (sauberer Zustand geprüft). In einen Produktcommit wurde keine Mutation übernommen. Skript und Protokoll liegen nur im Scratchpad.

| Mutation | Diff-SHA-256 (12) | Prüfer: Ergebnis | erkannt |
|---|---|---|---|
| M1 `claimed-file` freigegeben (Entwickler) | `cff270221a4d` | `test_p0a_nocors_type.py` 5/16 | ja |
| M2 Same-Site-Grenze aus, Hintergrund + Inhaltsskript (Entwickler) | `d08dc172747e` | Node 48/52 · `test_p0a_auth_type_probe_ext.py` 31/33 (E5, E14) | ja |
| M3 Bytegrenze entfernt (Entwickler) | `749d4af1b7b1` | Node 50/52 | ja |
| M4 Weiterleitungen folgen (Entwickler) | `3064421fa447` | Node 51/52 | ja |
| M6 Drosselung entfernt (Entwickler) | `a58d6ecda16a` | Node 45/52 · NO-GO-E2E 17/19 (B-1 verzögert, B-4 T5) | ja |
| M7 nur Inhaltsskript-Site-Prüfung aus (Audit) | `ebfc660d7928` | `test_p0a_auth_type_probe.py` 20/21 (K4) | ja |
| M8 Hintergrund-Site-Grenze aus + `credentials:'include'` erzwungen (Audit) | `6570f30b7d5b` | Node 48/52 | ja |
| M9 Ausnahme bis Körperende halten (Audit) | `7e46e7b37cdb` | Node 50/52 | ja |
| M10 Schema-Prüfung aus (Audit) | `9e20172c83c5` | Node 50/52 | ja |
| **MB1a** Gedächtnis speichert und liefert `file` (alte Wiederverwendung) | `bc8d124a3f25` | Node 49/52 · **NO-GO-E2E 17/19 (T2D Dokument B, gleiches Dokument)** | ja |
| **MB1b** angemeldetes `file` dokumentweit (alter Inhaltsskript-Beleg) | `835250f5cf2c` | Bindung 7/9 (B-1 gleiches Dokument, dokumentweit) | ja |
| **MB2** Erstkontext-Guard aus | `c9d3783cdf65` | Node 45/52 · NO-GO-E2E 13/19 (T3P http/https, verschachtelt) | ja |
| **MB3a** Budget nicht verbraucht | `d1c4af25da8d` | Bindung 8/9 (Fragmentvarianten) | ja |
| **MB3b** alte Bindung (`srcOf(orig)` zur Entscheidungszeit, ohne Budget) | `9f60c3185492` | Bindung 6/9 (Rotation, Fragment, umgeschrieben) | ja |
| **MB4** Drossel nur im Arbeitsspeicher | `70693fb3d5cb` | Node 49/52 · NO-GO-E2E 18/19 (B-4 T5) | ja |

Die frühere Entwicklermutation M5 („nicht nur die Adresse des Originals“) ist durch MB3b ersetzt, weil die damalige Codestelle nicht mehr existiert.

Bei MB2 bleiben die T3-Fälle ohne CORS in der Erweiterung grün, weil das Inhaltsskript eingebetteten Fenstern bereits kein Probe-Budget gibt (zweite Linie). Erkannt wird MB2 über `player-resolve` (T3P) und den Node-Prüfer.

## 9. Regression am Endstand

Gelaufen am Kopf `3ab45ea` mit frischer Testfassung, Desktop-Harness des Helpers aus `6e553fc` und Chrome for Testing 158.0.8127.36 unter Xvfb. Alle bestehenden Suiten liefen unverändert.

**Chromium-Komponenten: 31 Programme, 602/602.** Das sind die bisherigen 30 Programme (593) und neu `test_p0a_auth_probe_binding.py` (9). Darin enthalten:
- die drei früheren P0-Gegenproben: P0-1 `test_p0a_nocors_type.py` 16/16, P0-2 `test_p0a_type_eviction.py` 13/13 und `test_p0a_type_overflow.py` 7/7, P0-3 `test_p0a_preview_alternative.py` 5/5;
- `test_p0a_source_type.py` 26/26, `test_p0a_native_hls_completeness.py` 30/30, `test_p0a_hls_variant_guard.py` 13/13, `test_p0a_manifest_identity.py` 13/13;
- die P1-/P2-Prüfer und die DASH-Prüfer (10, 61, 122, 30, 23, 12, 32, 18).

**Node: 32/32 Programme mit Exitcode 0**, darunter `type_probe_bridge_check.js` 52/52, `guard_check.js` (mit `chrome/background.js`) und `ff_net_check.js` (mit `firefox/background.js`). DASH-Dispatcher 104/104, Vertraulichkeit PASS (1333 Dateien).

**Erweiterung/Helper:**

| Prüfer | Ergebnis |
|---|---|
| `tests/test_mp4.py` (unverändert) | **143/143** |
| `test_p0a_auth_nogo_ext.py` · `test_p0a_auth_dnr_ext.py` · `test_p0a_auth_type_probe_ext.py` | 19/19 · 4/4 · 33/33 |
| `test_p0a_nocors_extension.py` | 2/2 |
| basic / HLS / frame_ui / direct_dl / dash_bind / helper | 7/7, 24/24, 61/61, 87/87, 28/28, 18/18 |
| `test_dash_msg.py` | **20/23 – FAIL**, dieselben drei Diagnosefälle wie zuvor (offener Gate-2-Altbefund) |
| `test_dash_dl.py` | **Abbruch** vor den Assertions: `SyntaxError: missing ) after argument list` (offener Gate-2-Altbefund) |

Weder Altbefund wurde repariert, keiner gilt als PASS. Es ist keine neue Regression aufgetreten.

## 10. Offene Risiken und Scope-Abweichungen

1. **B-2-Klasse für andere Brückenzwecke** (Untertitel, Helper-Pull, Diagnose) aus eingebetteten Dokumenten: offen, vorbestehend, nicht in diesem Auftrag.
2. **B-3 E2E** in der Erweiterung nicht reproduziert; Mehrkandidatenquellen nicht E2E geprüft.
3. **Funktionsverluste:**
   - Angemeldete MP4 in iframes werden nicht mehr im eigenen Player gestartet.
   - Wiederöffnen derselben angemeldeten Adresse innerhalb von 10 Minuten startet nicht.
   - Nach einem 401/403 oder Timeout bleibt die Adresse 10 Minuten gesperrt, auch nach einer Anmeldung (B-6).
4. **Browserneustart** setzt die Drossel zurück. Die SW-Ausnahme im gestoppten Zustand (B-5) ist vorbestehend und hat keinen Verbraucher.
5. **Server-Diskriminierung** Probe vs. nativer Player bleibt möglich (H-2/H-1, vorbestehend).
6. **Vertrauensgrenze für B-3** ist der geschlossene Shadow-DOM, nicht `isTrusted`; Begründung in Abschnitt 4.
7. **Nicht ausgeführt:** Android/Samsung/Vivaldi, Firefox-DOM, Drittanbieter-Cookie-Blockierung, CHIPS, Inkognito, Browserabsturz.
8. **Altbefunde:** `test_dash_msg.py` 20/23 und `test_dash_dl.py` (SyntaxError) bleiben offene Gate-2-Probleme, kein PASS.

**STOP.** Keine Selbstfreigabe; über Gate 1 entscheidet ein separater unabhängiger Review.
