# Kadri · H2/H3 integrierte Härtung

| | |
|---|---|
| Branch | `dev/h2-h3-integrated-hardening` |
| Basis | `9f0502fe22b7f0ccd5994f4b842df95ad3c64356` (H1-Abnahme `9583c01`, **nicht** gemergt). Helper-Referenz `6e553fcb82b437ce0be487233dd35f41958bade6`, unverändert |
| Getesteter Stand | der Commit, der diesen Bericht enthält (Code, Prüfer und Bericht in einem Commit; Hash: `git log -1 -- docs/handoffs/H2-H3-INTEGRATED-HARDENING.md`). Testbau `dist/test` (`node tools/build.js --test`): Dateien sortiert, md5 je Datei, md5 dieser Liste = `84122ae480031fe69e1f4bb56a10b6e1` – ohne das von Chrome beim Laden erzeugte `_metadata/` (`ergebnisse/werkzeuge/build-hash.txt`) |
| Umgebung | Linux, Chrome for Testing 158 (158.0.8127.88), isoliertes Netz (nur Loopback), nur synthetische Hosts, Cookies und Manifeste |
| Quellen der Befunde | P2-1, P3-3, P3-4, P3-6, Wiederöffnen: `audit/p0a-auth-probe-nogo-recheck` · `INDEPENDENT-REVIEW-P0A-NOGO-FIXES.md` (§3, §5, Tabelle §11). N-B3-1, N-B3-2, N-B4-1, N-T-1, R-PERF, `test_dash_msg`/`bc830c8`: `audit/p0b-evidence-nogo-recheck` · `INDEPENDENT-REVIEW-P0B-EVIDENCE-NOGO-FIXES.md` (§1, §5, §9) |

**Keine Selbstfreigabe.** Dieser Bericht beschreibt, was gebaut und was gemessen wurde. H2/H3 nimmt ausschließlich die unabhängige Abnahme ab. P0-C, P1, DASH-Zulassung, Gates 2–4, APK/Signierung und alle Plattform- und Freigabesperren bleiben geschlossen. Helper, Wire-Protokoll, Signierung und Berechtigungen sind unverändert.

Lesart: **Gemessen** = Ergebnis eines hier ausgeführten Prüfprogramms (Zahlen, Exitcode, Datei unter `h2-h3-integrated-hardening/ergebnisse/`). **Schluss** = Folgerung aus Code und Messung. **Nicht geprüft** = ausdrücklich ohne Messung.

## 1. Ausgangslage und Entscheidungen

### 1.1 P2-1 – TOCTOU zwischen Typbeleg und nativem Medienabruf

Befund (Audit P0-A §3): Der Typbeleg (eigene oder angemeldete Probe, `bytes=0-4095`) und der spätere native Abruf durch das `<video>`-Element sind zwei getrennte HTTP-Abrufe. Liefert der Server beim zweiten Abruf etwas anderes, etwa einen HLS-Master, so spielt Chromium 158 diesen **nativ** ab (`canPlayType('application/vnd.apple.mpegurl')` = „maybe“). Damit lädt das Element Varianten und Stücke, die Kadri nie geprüft hat. Die Basis-Gegenprobe zeigt das: T1/T2 ergeben je 2 native Variantenabrufe (§3.1).

Verworfene Alternativen:

- **Prüfung nach `loadedmetadata`** (Audit-Vorschlag 1). Bis zu diesem Ereignis hat das Element den Master und die ersten Varianten oft schon geladen. Außerdem gibt es keine verlässliche Elementeigenschaft, die „progressive Datei“ von „nativem HLS“ unterscheidet. Der Auftrag hält fest: „loadedmetadata allein ist kein hinreichender Nachweis für die Identität eines zuvor geprüften Mediums.“
- **Native Wiedergabe aus den Bytes der Probe** (Audit-Vorschlag 2). Das bräuchte Wiedergabe über MSE oder einen Datenstrom statt nativ. Das ist ein Umbau des Players und kein Härtungsdelta.
- **Kein nativer Start mehr ohne Eingrenzung.** Das ist die gewählte Lösung, unten beschrieben.

**Entscheidung: Medienabruf-Eingrenzung je nativem Start (durchgesetzt im Netz, nicht geschätzt).**

- **Wann:** Jeder native Start eines Kadri-Players (Hauptplayer und Vorschau), sobald `IS_KADRI` gilt und der Browser natives HLS kann (`canPlayType` ≠ „“).
- **Voraussetzung:** eine vom Hintergrund **bestätigte** Netzregel-Eingrenzung für genau diesen Tab (`chrome/background.js` Abschnitt 2b, Port `kadri-scope`). Ohne Bestätigung gibt es keinen nativen Start, sondern `tryNext()` (fail closed).
- **Regeln:** DNR-Sitzungsregeln mit `tabIds:[tab]` und `resourceTypes:['media']`.
  - Sperre aller Medienabrufe des Tabs (Priorität 2).
  - Freigabe exakt der gemeldeten Adressen (`regexFilter '^'+esc(u)+'$'`, groß/klein-sensitiv, Priorität 3). Höchstens 4 Adressen je Port, höchstens 64 Ports, Kennungen 900001–999999.
  - Nicht betroffen: Kadris eigene Abrufe (tabId −1) und `fetch`/XHR der Seite.
  - Keine neue Berechtigung: `declarativeNetRequest` besteht bereits.
- **Was damit technisch durchgesetzt ist:** Liefert dieselbe Adresse beim nativen Abruf einen HLS-Master, darf das Element ihn zwar laden. Jede Variante und jedes Stück hat aber eine andere Adresse und wird vom Browser gesperrt. Es entsteht keine Wiedergabe ungeprüfter Inhalte.
- **Weiterleitungen:**
  - Die eigene Probe merkt sich die Endadresse, an der sie eine Datei gelesen hat (`res.redirected`, nur Typ `file`; `mediaProbeFinal`, `src/040`). Die Eingrenzung gibt genau diese eine beobachtete Endadresse zusätzlich frei.
  - Ein beim nativen Abruf geändertes Ziel bleibt gesperrt, ebenso jede Zwischenstation einer mehrstufigen Weiterleitung.
- **Lebensdauer = Port.** Schließen, Navigation, Quellwechsel und Fehler entfernen die Regeln dieses Ports (`finish` → `updateSessionRules({removeRuleIds})`).
- **Neustart des Service Workers:**
  - Sitzungsregeln bestehen im Browser weiter, Ports nicht.
  - Der Player verbindet sich genau einmal neu (`resume`) und meldet seine zuletzt bestätigten Adressen. Der neue Hintergrund ersetzt eigene **und** verwaiste Regeln desselben Tabs in **einem** `updateSessionRules`-Aufruf, ohne Zustand ohne Sperre.
  - Verwaiste Regeln, die niemand übernimmt, entfernt der Hintergrund 15 s nach seinem Start (`SCOPE_GRACE_MS`). Bis dahin bleibt der Tab gesperrt (fail closed).
  - Scheitert die Übernahme, endet das native Laden (`scopeLost` → `src` entfernt → `tryNext`).
- **Lebenszeichen:**
  - Jede Sekunde prüft der Player, ob sein Erweiterungskontext noch besteht (`api.runtime.id`). Fehlt er, etwa weil die Erweiterung neu geladen wurde und das verwaiste Inhaltsskript kein `onDisconnect` erhält, endet das native Laden.
  - Alle 20 s sendet der Player ein `ping`. Ein Sendefehler gilt als Verlust.
- **Von einem Service Worker der Seite kontrolliertes Dokument** (`navigator.serviceWorker.controller`): Es gibt keinen nativen Start. Abrufe aus dem SW der Seite haben im Netz keine Tab-Zuordnung, die Eingrenzung griffe also nicht. Ein späteres `controllerchange` beendet die Eingrenzung und das native Laden.
- **Ohne Hook** (Firefox-Prelude hat keinen `mediaScope`): Ist natives HLS möglich, gibt es keinen nativen Start (fail closed). Das **Userscript** (`IS_KADRI` = false) ist bewusst unverändert. Es hat weder DNR noch einen Hintergrund, und dort bleibt P2-1 offen (§5).

Leitlinie des Auftrags: „Entwickle keine Sicherheitszusage, die technisch nicht durchgesetzt oder gemessen werden kann.“ Die Eingrenzung ist eine Browserregel. Ihre Wirkung ist serverseitig gemessen: Gezählt wurden die Abrufe, die tatsächlich eintreffen (§3.1).

### 1.2 Belege, Abrufe, Drossel (P3-3, P3-4, P3-6, Wiederöffnen)

- **P3-4 Einmalbeleg.**
  - `st.authFile = {key, used}`. `authFileTake` verbraucht den angemeldeten Dateibeleg unmittelbar vor dem einen nativen Start des Hauptplayers, auch wenn dieser Start danach scheitert.
  - Danach sehen Vorschau, Übergabe an das Original (`handBack`), Qualitätswechsel, Rückfall und ein zweiter Versuch ihn nicht mehr. Sie brauchen einen eigenen, dokumentweiten Beleg.
  - Ein restriktiver Beleg sticht weiterhin (`mediaTypeFor`).
- **P3-6 Doppelabruf.** Beruht die laufende Quelle auf dem angemeldeten Einmalbeleg (`st.curViaSession`), entfällt der Vorababruf `prefetchExt` (`player-resolve`, 2 Bytes). „In App öffnen“ löst die Adresse bei Bedarf weiterhin auf, also nur auf ausdrückliche Handlung.
- **P3-3 Drossel** (`chrome/background.js`, `typeProbeReserve`):
  - **Schlüssel:** gesalzener SHA-256 über die kanonische Adresse (ohne Fragment, ohne leeres „?“). Das Salz ist zufällig je Browsersitzung und liegt im selben `storage.session`.
  - **Plätze:** höchstens 32 von 256 je Site (Site aus `guard`, nicht vom Inhaltsskript).
  - **Fail closed:**
    - Beschädigte Einträge oder Tabellen sowie fehlendes Salz bei vorhandenen Einträgen ergeben keinen Abruf.
    - Einträge aus der Zukunft (über 5 s) gelten ab jetzt als frisch gesperrt, nie als abgelaufen.
- **Wiederöffnen** (Audit §5): Nach einer **bestätigten Datei** (internes Merkmal `ok`, nie an den Aufrufer, nie Freigabe) ist frühestens nach 30 s ein neuer angemeldeter Versuch möglich. Das ist wieder ein echter Tipp, wieder genau ein Abruf, wieder nur für diesen Vorgang. Nach 401/403, Fehler, Abbruch, unbekanntem oder einschränkendem Ergebnis bleibt die Sperre von 10 Minuten.

### 1.3 H3 – DASH-Evidenz (ohne Zulassung)

- **R-PERF:** harte Frist je Stufe auf dem Hauptthread, `DASH_BUDGET = {fp: 200, index: 200, gate: 200}` ms (`src/038`, `dashWithBudget`).
  - Die Uhr wird in allen Schleifen über Elemente, Stücke und Projektionen geprüft.
  - Eine Überschreitung ist klebrig und immer fail-closed: Abdruck `time-limit`, Index leer und „nicht prüfbar“, Vorprüfung `time-limit`. Nie entsteht ein Teilergebnis.
  - Zusätzlich verwirft eine Endprüfung jedes Ergebnis, das erst nach Fristablauf fertig wird.
  - Der Stückindex baut Einträge ohne Planmitgliedschaft nicht mehr vollständig auf.
- **N-B3-1:** `dashClockBroken` schließt jede Zuordnung, auch innerhalb der Auswertung, die den Bruch erst bemerkt (`dashHitAdmit`, `dashBindDecision`).
- **N-B3-2:** Ein Seitenwechsel beginnt eine neue Epoche und übernimmt `r.safe` der vorigen. Er macht eine unsichere Epoche nie selbst sicher (`src/060`).
- **N-B4-1:** `dfpPlanAdmit` liefert jede zulässige vollständige Projektion (`combos`: Auswahl und angebotene Darstellungen). Eine Bindung über mehrere Darstellungen verlangt **eine** Projektion, die alle getroffenen Darstellungen und die vereinigte Auswahl enthält (`dashComboAdmitted`). Ohne Projektionsliste ist nur eine einzelne Darstellung bindbar.
- **N-T-1:** Exitcode beim Prozessende aus dem eigenen Zustand.
  - `tests/channel/lib.js` (`process.on('exit')`): nur strenger, nie lockerer.
  - `tests/common.py`: Ausnahmen in Nebenthreads führen zu Exit 1, auch nach `done()`.
- **`test_dash_msg` / `bc830c8` (Beobachtung ≠ Zulassung):**
  - Seit `bc830c8` fehlte im Fall a der `dash:manifest`-Eintrag, weil eine MPD-Adresse ohne Endung nicht mehr beobachtet wurde (Audit §9: 23/23 → 20/23).
  - Lösung: Ein **tatsächlich gelesenes, gültiges** MPD (`dashInfo`) bleibt als Manifest **beobachtbar** (Rolle, Bindung, Diagnose: `r.dashSeen` in `src/060`, Registry `src/065`). Eine bloße Typbehauptung (Content-Type, verworfener Text) wird nur vorgemerkt (`mpdPending`) und erst nach gültigem Lesen mit ihrem Beobachtungszeitpunkt nachgetragen.
  - Auswahl, Wiedergabe und Ausgabe sperren DASH-Manifeste unverändert über `mediaSourceAllowed`. Die DASH-Sperren sind nicht abgeschwächt (Mutationen H3-9/H3-10, `test_dash_bind` 32/32).

### 1.4 Zuordnung der Befunde

| Befund (Quelle) | Status nach diesem Delta | Umsetzung | Nachweis |
|---|---|---|---|
| **P2-1** TOCTOU Typbeleg ↔ nativer Abruf (P0-A §3, Tabelle Nr. 2) | **technisch eingegrenzt**, nicht als Byte-Identität bewiesen (§5) | Medienabruf-Eingrenzung je nativem Start (§1.1) | E2E T1/T2 0 statt 2 Variantenabrufe; H2-1 … H2-5, H2-8, H2-13 … H2-18 |
| **P3-4** `authFile` für die ganze Vorgangsdauer | behoben (Einmalbeleg) | `authFileTake` (§1.2) | E2E P2; K1-Positivkontrolle; H2-6 |
| **P3-6** zwei angemeldete Abrufe je Öffnung | behoben | kein `prefetchExt` bei `curViaSession` | E2E P2 (P3-6); H2-7 |
| **P3-3** Drossel fail-open, global, pseudonym | behoben: fail-closed, Salz, Site-Plätze; Schlüssel bleibt pseudonym (§5) | §1.2 | `h2_probe_throttle` 27/27 (Basis 14/27); H2-9 … H2-12 |
| **Wiederöffnen** im 10-min-Fenster (P0-A §5) | geregelt: 30 s nach bestätigter Datei, sonst 10 min | §1.2 | `type_probe_bridge` 59/59 (Basis 58/59); E2E R0/R1; H2-11 |
| Datenvolumen bei ignorierter Range (P0-A §5) | gemessen, nicht begrenzbar (§5) | – | E2E M1 |
| Datenschutz (Diagnose, Speicher) | unverändert eingehalten; neue Diagnosezeile ohne Adressen | `src/280` | `test_diag_privacy` 49/49, `diag_privacy_check`, `anon()` in `test_dash_bind` |
| **N-B3-1** Achsenbruch in derselben Auswertung | behoben | `dashClockBroken` in `dashHitAdmit`/`dashBindDecision` | `y_b3` 16/16 (Basis 14/16); H3-1 |
| **N-B3-2** Navigation macht unsichere Epoche sicher | behoben | Erbe von `r.safe` | `y_b3`; H3-2 |
| **N-B4-1** Kombination zulässiger Teilprojektionen | behoben | `combos` + `dashComboAdmitted` | `h3_kombi` 22/22 (Basis 21/22); H3-3 |
| **N-T-1** Exitcode nach FAIL überschreibbar | behoben (Node und Python-Threads) | `lib.js`, `common.py` | `y_exit` 11/11 (Basis 10/11); `exit_contract_check`; H3-5/H3-6 |
| **R-PERF** bis ≈ 2.5 s Hauptthread | begrenzt (Frist je Stufe, fail-closed) | `DASH_BUDGET` | §3.5; H3-4 |
| **`test_dash_msg` 20/23** durch `bc830c8` | behoben, DASH-Sperren unverändert | Beobachtung gelesener MPDs (§1.3) | 23/23; H3-7 … H3-10 |
| Testintegrität | Prüferfehler und Erwartungsänderungen offengelegt | §3.6 | – |

Nicht Teil dieses Auftrags und unverändert offen: P0-C, P1 (u. a. P3-1 `isTrusted`, P3-2 Firefox-Senderangaben aus dem P0-A-Audit), DASH-Zulassung, Gates 2–4, BFCache-Grenze, PSL-Aktualität.

### 1.5 Invarianten

| Invariante | gemessen durch |
|---|---|
| P0-A und P0-B wirksam | alle `test_p0a_*` und `test_p0b_*` der Regression Exit 0 (u. a. `auth_nogo` 19/19, `auth_type_probe_ext` 35/35, `native_hls_completeness` 30/30, `hls_variant_guard` 13/13); `dash_plan_helper_check` 565/565 |
| keine produktive DASH-Zulassung | `mediaSourceAllowed` unverändert; `test_dash_bind` ohne Angebot; Playermatrix 346/346; H3-9/H3-10 |
| H1-Sitzungsgrenzen, alle 34 Mandantengrenzen | `h1t_tenant_boundary` 27/27, `h1n_bridge_boundary` 374/374, `test_h1p_psl_boundary_ext` 143/143, `test_h1_cookie_context_ext` 130/130 |
| kein stiller anonymer Ersatzabruf, kein ungeschützter Ersatzweg | eine fehlende Eingrenzung führt zu `tryNext` über dieselbe Zulassung, nie zu einem anderen Abruf; `test_p0a_auth_nogo_ext` 19/19, `test_h1c_download_contract_ext` 19/19 |
| Weiterleitungsschutz vor dem Versand und Endadressprüfung | Code unverändert; `test_h1n_redirect_boundary_ext` 300/300, `test_h1n_redirect_ui_ext` 25/25, `test_p0a_redirect_provenance` 20/20 |
| keine Wiederverwendung ungültiger Zustände | Einmalbeleg (P2, H2-6); Eingrenzung je Ladeschritt neu (`scopeRelease`); Drossel fail-closed (H2-9, H2-12) |
| Datenschutz, Diagnose, Zwischenablage | `test_diag_privacy` 49/49, `test_diag_prod_ext` 13/13, `test_h1f_diag_reset_ext` 8/8, `diag_privacy_check` |
| keine neuen Berechtigungen; Helper, Wire-Protokoll, Signierung unverändert | `git diff 9f0502f` ändert weder `*/manifest.json` noch `firefox/`, `tools/`, `vendor/`, `src/080-helper-app.js`; `channel/*` (13 Prüfer) Exit 0 |

## 2. Diff (`9f0502f..`)

| Datei | Änderung |
|---|---|
| `chrome/background.js` | Abschnitt 2b Medienabruf-Eingrenzung (Port `kadri-scope`, ein Verteiler für alle Ports); Drossel P3-3 (Salz, Site-Plätze, fail closed, Wiederöffnen 30 s) |
| `chrome/prelude.js` | Hook `KADRI_HOOKS.mediaScope`: Port, Zeitlimit 5 s, Übernahme nach SW-Neustart, Lebenszeichen 1 s / Ping 20 s |
| `src/170-player-laden.js` | Eingrenzung vor jedem nativen Start (Hauptplayer), Endadresse der Probe, `scopeLost`/`scopeRelease`, SW-kontrollierte Seiten, `authFileTake` |
| `src/230-player-vorschau.js` | Vorschau: nur mit eigenem dokumentweitem Beleg und eigener Eingrenzung (`prevTypeOk`, `prevDirectOk`, `prevScopeLost`) |
| `src/040-quellen-netzwerk.js` | `authFileOpen`/`authFileTake`, `mediaProbeFinal`; Beobachtung gelesener MPDs (`mpdPending`); Zeitbudget im Produktweg |
| `src/180-player-bedienung.js` | P3-6: kein `prefetchExt` bei `curViaSession` |
| `src/038`, `src/039` | Zeitbudget (R-PERF), `combos`/`dashComboAdmitted` (N-B4-1), `dashClockBroken` (N-B3-1) |
| `src/060`, `src/065` | Epochenerbe bei Navigation (N-B3-2); `dashSeen` als reine Beobachtung |
| `src/280-diagnose.js` | Diagnosezeile „Abruf-Eingrenzung“ (Zustand, Anzahl, Grund – keine Adressen); „(Zeitgrenze)“ bei DASH |
| `tests/channel/lib.js`, `tests/common.py` | N-T-1 |
| neue Prüfer | `h2_scope_bg_check.js` (15), `h2_scope_hook_check.js` (12), `h2_probe_throttle_check.js` (27), `h3_dash_budget_check.py` (14), `test_h2_media_scope_ext.py` (21 E2E) |
| geänderte Prüfer | §3.6 (jede Erwartungsänderung mit Grund) |
| `tests/auth_probe_servers.py` | Testserver: `/tt/`, `/tta/`, `/swpage`, `/swk.js`; `/r/…?nativeto=` (anderes Ziel nur für den nativen Abruf) |

## 3. Messungen

Alle Läufe am getesteten Bau (`84122ae4…`), Basis = frisch gebauter Arbeitsbaum von `9f0502f`. Dateien unter [`h2-h3-integrated-hardening/ergebnisse/`](h2-h3-integrated-hardening/ergebnisse/).

### 3.1 H2 End-zu-Ende (`tests/test_h2_media_scope_ext.py`, echte Erweiterung, echter Service Worker)

Der Server zählt jede Anfrage nach Herkunftsklasse (Probe der Erweiterung, Seite, nativer Elementabruf), Range und Status. Gezählt wird, was das Element tatsächlich abruft.

| Fall | Ende (gemessen) | Basis `9f0502f` (gemessen) |
|---|---|---|
| T1 P2-1, angemeldeter Beleg → Element erhält HLS-Master | **0 native Variantenabrufe** (Master 2) | **2 native Variantenabrufe** (Master 4) – FAIL |
| T2 dasselbe mit eigenem Beleg | 0 (Master 2) | 2 (Master 4) – FAIL |
| P1 Positivkontrolle MP4 | dekodiert, 1 Sperre + 1 exakte Freigabe; `fetch` der Seite 206; Vorschau lädt dieselbe Adresse | dekodiert, **keine Regeln** – FAIL |
| S1 andere Medien desselben Tabs während der Eingrenzung | 0 Abrufe (Funktionsverlust §4) | geladen – FAIL |
| S2 Lebenszeichen nach 40 s | Regeln stehen, Wiedergabe fehlerfrei | keine Regeln – FAIL |
| P1/S1 nach dem Schließen | keine Regeln, andere Medien laden | OK |
| P2 angemeldete MP4 | 1 angemeldete Probe, dekodiert, 2 Regeln | keine Regeln – FAIL |
| P2 P3-4 Vorschau | kein `src` (Beleg verbraucht) | Vorschau lädt mit dem Beleg – FAIL |
| P2 P3-6 Vorababruf | kein 2-Byte-Abruf | `bytes=0-1` vorhanden – FAIL |
| R0 Wiederöffnen < 30 s | kein angemeldeter Abruf | OK |
| R1 Wiederöffnen nach 31 s | genau 1 neuer angemeldeter Abruf, dekodiert | 0 Abrufe (10-min-Sperre) – FAIL |
| D1 Weiterleitung A → B | dekodiert, Freigaben genau A und B | dekodiert, keine Regeln – FAIL |
| D2 nativer Abruf auf anderes Ziel C | C gesperrt (0 native Abrufe), kein Start | C geladen – FAIL |
| D3 A → B → C | B gesperrt, kein Start | geladen – FAIL |
| M1 Range ignoriert (32 MiB), angemeldet / eigene Probe | je 1 Abruf, abgebrochen; gesendet 6 356 992 / 7 995 392 Byte | 6 291 456 / 7 602 176 Byte |
| S3 SW-Neustart während der Wiedergabe | läuft weiter unter übernommener Eingrenzung (gleiche Regelform, neue Kennungen, keine verwaisten); andere Medien weiter gesperrt; nach Schließen keine Regeln | INVALID (keine Eingrenzung herstellbar) |
| S4 Erweiterung neu geladen | `src` entfernt, keine weiteren nativen Abrufe | INVALID |
| W1 Seite von eigenem SW kontrolliert | kein nativer Start (Gegenkontrolle ohne SW dekodiert) | nativer Start – FAIL |
| **Summe** | **21/21**, Exit 0 | **5/18**, 13 FAIL, 2 INVALID, Exit 1 |

M1 ist Messung, kein Vergleich: Die übertragene Menge bestimmen Netzwerk- und Browserpuffer (§5).

### 3.2 Regression (alle 82 Browser- und Prüfprogramme, 3 parallel, je eigener Netz-Namespace)

`ergebnisse/browser/regression/ZUSAMMENFASSUNG.txt`: **76 × Exit 0**, 6 × ≠ 0:

| Programm | Ergebnis | Einordnung (gemessen) |
|---|---|---|
| `test_fbown.py` | 11/13 | Altfehler: identische FAIL-Namen an der Basis (`basis-altfehler/`) |
| `test_redirect.py` | 22/25 | Altfehler: identische FAIL-Namen an der Basis |
| `test_h1f_bfcache_ext.py` | 45 OK / 9 INVALID, Exit 2 | wie H1-FINALIZATION §3.3 (DNR-Regeländerung leert den BFCache), kein PASS |
| `test_dl_sheet.py` | 36/37 („HLS: Stream-Eintrag im Blatt“) | unter Parallellast; allein 2 × 41/41 (`wiederholungen/`); im abgebrochenen Vorlauf ebenfalls 41/41 |
| `test_mp4.py` | 142/143 („Speicher der Erweiterung ohne URL, Pfad oder Token“) | allein mit erweiterter Ausgabe 143/143, Treffer nicht reproduziert. Inhalt des Fehllaufs nicht protokolliert. Hypothese, **nicht belegt**: Der Prüfer sucht ungeankert nach `8791` und `.mp4`, und `storage.local` enthält mit `frameKey` einen zufälligen Hex-Schlüssel und einen Millisekunden-Zeitstempel. Das Delta schreibt nicht in `storage.local` |
| `s4a_dash_player_matrix.py` | 242/323 | umgebungsbedingt: Regressionslauf ohne `S4A_FIXTURES`/`S4A_PLAYERS` („fehlende Fälle e1, h1, h2“). Mit vollständiger Umgebung (dash.js 4.7.4 und 5.2.1, Shaka 4.11.7 aus npm, Fixtures aus `make_s4a_fixtures.sh`) allein: **Ende 346/346, Basis 346/346** (`playermatrix/`) |

Darunter, alle Exit 0:

- DASH: `test_dash_msg` 23/23 (Audit-Befund `bc830c8` behoben), `test_dash_bind` 30/30 (Fassung vor der Erweiterung in §3.4; erweitert 32/32 am selben Bau).
- H2: `test_h2_media_scope_ext` 21/21, `test_p0a_auth_type_probe` und `test_p0a_auth_probe_binding` mit geänderter Erwartung (§3.6).
- Weiterleitung: `test_h1n_redirect_ui_ext` 25/25, `test_h1n_redirect_boundary_ext` 300/300.
- Anmeldung und Sitzung: `test_p0a_auth_nogo_ext` 19/19, `test_h1c_download_contract_ext`, `test_h1_cookie_context_ext`.
- Planprüfung: `dash_plan_helper_check` 565/565 (Helper-Referenz).

**Abgebrochener Vorlauf** (`abgebrochen-vorbau/`): Der erste Vollauf auf dem vorherigen Arbeitsstand fand `test_dash_backfill` 21/23 und `test_dash_start_unknown` 12/18. Ursache war ein echter Fehler des Arbeitsstands und kein Prüferfehler:

- Die neue Zustandsvariable `mpdPending` stand außerhalb des Quelltextabschnitts, den diese Prüfer aus `src/040` ausschneiden.
- `notePlaylist` brach in ihrer Fassung mit einem abgefangenen ReferenceError vor dem Rückfüllen ab.

Korrektur: Die Deklaration steht beim übrigen Listenzustand (`urlKey`, `plInfo`). Danach waren beide grün (18/18, 23/23). Der Vorlauf wurde abgebrochen und die gesamte Regression auf dem korrigierten Bau wiederholt. Die Ergebnisse des Vorlaufs zählen nicht.

### 3.3 Node-Prüfer

`ergebnisse/node/ZUSAMMENFASSUNG.txt`: alle 41 `tests/*.js` (ohne das Bauwerkzeug `build_unpacked.js`) Exit 0; dazu `guard_check` mit Firefox-Hintergrund 21/21.

| Prüfer | Ende | Gegenprobe |
|---|---|---|
| `h2_scope_bg_check.js` (Hintergrund-Eingrenzung: Regelform, Exaktheit, Absender, atomare Übernahme, Frist, Fehler) | 15/15 | Basis: Abschnitt fehlt (Abbruch, kein Vergleich möglich) → Mutationen H2-2, H2-3, H2-8, H2-13, H2-17 (§3.4) |
| `h2_scope_hook_check.js` (Hook: Zeitlimit, Übernahme, Lebenszeichen, Ping) | 12/12 | Basis: Hook fehlt → Mutationen H2-14, H2-15, H2-18 |
| `h2_probe_throttle_check.js` (Salz, Kanonisierung, Site-Plätze, beschädigt, Zukunft, Wiederöffnen) | 27/27 | Basis 14/27 |
| `type_probe_bridge_check.js` | 59/59 | Basis 58/59 – genau der neue Fall „Wiederöffnen nach bestätigter Datei“ |
| `dash_bind_check.js` | 41/41 | (N-B4-1, H3-3) |
| `dash_epoch_b3_check.js` | 41/41 | (N-B3-1/2, H3-1/H3-2) |
| `h1t_tenant_boundary_check.js` 27/27, `h1n_bridge_boundary_check.js` 374/374, `h1_bridge_context_check.js` 213/213 | unverändert grün | H1-Grenzen (alle 34 Mandantenendungen) unberührt |

`tests/h3_dash_budget_check.py` (Browser, echte Quelltexte): 14/14 (Regressionslauf).

Kanal-Prüfer (`tests/channel/*_check.js`, im Netz-Namespace mit Helfer): alle 13 Exit 0, u. a. `channel_mutation_check` 53 Mutanten erkannt, `dash_unit` 104/104, `hls_integration` 109/109 (`ergebnisse/node/channel/`).

### 3.4 Mutationen

Je Mutation: Kopie des Arbeitsbaums, jede Ersetzung genau einmal (sonst Abbruch), Neubau, Aktivierungsnachweis im gebauten Skript, benannte Prüfer. **Erkannt** heißt: Mindestens ein Prüfer endet mit Exit ≠ 0 **und** meldet ein FAIL; ein Absturz ohne FAIL zählt nicht. Ergebnis: `ergebnisse/gegenproben/mutationen.txt`, Werkzeug: `werkzeuge/mut5.py`.

**28 von 28 erkannt**, nach einer Prüfererweiterung. Im Hauptlauf auf dem Endcode war 1 Mutation **nicht erkannt** (H3-9), siehe unten.

| Mutation | erkannt von (gemessen) |
|---|---|
| H2-1 nativer Start ohne Eingrenzung | E2E T1/T2 |
| H2-2 Freigabe als Präfix statt exakt | E2E T1, P1 |
| H2-3 keine Sperrregel | E2E T1, P1 |
| H2-4 SW der Seite nicht geprüft | E2E W1 |
| H2-5 Trennung stoppt natives Laden nicht | E2E S4 |
| H2-6 Einmalbeleg nicht verbraucht | E2E P2 (Vorschau) |
| H2-7 Vorababruf trotz Einmalbeleg | E2E P2 (P3-6) |
| H2-8 Übernahme ersetzt verwaiste Regeln nicht | `h2_scope_bg` 13/15 |
| H2-13 keine Frist-Bereinigung | `h2_scope_bg` 14/15 |
| H2-14 Hook ohne Wiederaufbau | `h2_scope_hook` (Positivkontrolle) |
| H2-15 Übernahme ohne Bestätigung | `h2_scope_hook` 10/12 |
| H2-16 Weiterleitungsziel nicht freigegeben | E2E D1 |
| H2-17 Übernahme mit Lücke (erst bereinigen, dann setzen) | `h2_scope_bg` 14/15 |
| H2-18 keine Lebendprüfung | `h2_scope_hook` 11/12 |
| H2-9 … H2-12 Drossel (Zukunft, Site-Plätze, Mindestabstand, beschädigt) | `h2_probe_throttle` 26/27, 26/27, 25/27, 23/27 |
| H3-1 N-B3-1 | `dash_epoch_b3_check` 40/41 |
| H3-2 N-B3-2 | `dash_epoch_b3_check` 37/41 |
| H3-3 N-B4-1 Kombination ungeprüft | `dash_bind_check` (Zusicherung N-B4-1) |
| H3-4 R-PERF Frist wirkungslos | `h3_dash_budget_check` 6/14 |
| H3-5, H3-6 N-T-1 (Node-/Python-Exitvertrag) | `exit_contract_check` 33/36, 35/36 |
| H3-7 gelesenes MPD ohne Endung nicht nachgetragen | `test_dash_msg` 20/23 (= Audit-Befund) |
| H3-8 Beobachtung nicht in die Registry | `test_dash_msg` 20/23 |
| H3-9 Beobachtung auch ohne gelesenes MPD | Hauptlauf: **nicht erkannt** (`test_dash_bind` 30/30). Nach Erweiterung: `test_dash_bind` 31/32 (neuer Fall „.mpd-Adresse nie gelesen“) |
| H3-10 Beobachtung bloßer Typbehauptung | `test_dash_bind` 29/30 bzw. nach Erweiterung 31/32 |

**H3-9 – Lücke und Schließung:**

- **Ursache:** Die Mutation entfernt in `src/060` die Bedingung „gültig gelesen“ (`dashSummaryOf`). Der bisherige Fall „kein MPD (feed, Content-Type DASH)“ wird seit der Korrektur, die H3-10 prüft, schon in `addSource` abgewiesen. Eine `.mpd`-Adresse mit widerlegtem Text verwirft zusätzlich die Registry (`dashRejectedKeys`, `src/065`). Ungeprüft blieb die `.mpd`-Adresse, die nie gelesen wurde.
- **Neu in `test_dash_bind.py`:**
  - `notmpdx`: Feed unter einer `.mpd`-Adresse.
  - `unread`: `.mpd`-Adresse mit 404. Beides ergibt keine Beobachtung.
  - Positivkontrolle im selben Prüfer: Ein gelesenes MPD ohne Endung erscheint als `dash:manifest` (Fall `chain`).
- **Messung:**
  - Ende 32/32, Basis 32/32: Die Fälle bewachen ein Basisverhalten, das die `bc830c8`-Korrektur hätte brechen können; einen Basisfehler decken sie nicht auf.
  - H3-9 jetzt erkannt (31/32), H3-10 weiter erkannt (31/32).

### 3.5 H3: Auditprüfer, Kombinationen, Laufzeit

Alle Läufe einzeln, Ende und Basis nacheinander auf derselben Maschine.

| Prüfer | Ende | Basis `9f0502f` | Befund |
|---|---|---|---|
| `y_b3_contract.py` (Audit, unverändert) | **16/16** | 14/16 | N-B3-1 (C9), N-B3-2 (C6b) |
| `y_exit_probe.py` (Audit, unverändert) | **11/11** | 10/11 | N-T-1 |
| `y_b4_projections.py` (Audit, unverändert) | **22/22** | 21/22 („y01 KOMBI“) | N-B4-1, siehe Hinweis |
| `h3_kombi_projections.py` (eigener Gegenprüfer = `y_b4` mit genau einer Änderung: der Manifesteintrag trägt wie im Produkt die zulässigen Projektionen) | **22/22** | 21/22 („y01 KOMBI“) | N-B4-1 mit Projektionsliste |
| `test_dash_msg.py` | 23/23 | (Audit: 20/23) | `bc830c8` |
| `s4a_dash_player_matrix.py` (dash.js 4.7.4/5.2.1, Shaka 4.11.7, eigene Player) | 346/346 | 346/346 | keine Veränderung der Playermatrix |
| `h3_dash_budget_check.py` | 14/14 | – | Frist je Stufe, fail-closed, kein Teilergebnis |

Hinweis `y_b4`: Der Audit-Harness reicht keine Projektionsliste an `dashBindDecision` durch. Am Ende ist der Fall deshalb grün, weil ohne Liste eine Bindung über mehrere Darstellungen abgelehnt wird (fail-closed). Dass die Bindung **mit** Liste korrekt entscheidet, zeigt erst `h3_kombi_projections.py`.

**Laufzeit** (`h3_perf_compare.py`, Chromium 158, 5 Läufe je Fall und Stand abwechselnd, Maschine sonst leer; `ergebnisse/gegenproben/h3_perf_compare-final.txt`). „note“ ist die gesamte Hauptthreadzeit von `notePlaylist` je MPD (Median / Maximum, ms):

| Fall (synthetisch) | Basis | Ende | Ergebnis Ende |
|---|---|---|---|
| 64 Proj., 5 V + 1 A, `$Number$`, 3600 Stücke | 97.8 / 108.6 | 91.8 / 119.4 | unverändert (56 Darstellungen, 64 Projektionen) |
| 64 Proj., 8 V + 1 A, Timeline 19 999 S | 1446.6 / 1565.3 | **400.4 / 410.2** | `time-limit` (Basis: 0 Darstellungen) |
| dasselbe, 7200-s-Stücke | 1987.5 / 2922.6 | **400.2 / 425.0** | `time-limit` (Basis: 0) |
| 32 Proj., 40 V + 1 A, Timeline 5000 S | 714.8 / 1041.8 | **250.6 / 259.7** | `time-limit`, **Basis 176 Darstellungen → 0 (Funktionsverlust)** |
| 1 Proj., 64 V + 1 A, Timeline 19 999 S | 1413.6 / 1660.2 | **362.9 / 409.0** | `time-limit` (Basis: 0) |
| 256 Proj. (> 64) | 232.8 / 249.5 | 241.5 / 260.6 | unverändert `baseurl-limits` |

Schluss: Die harte Frist senkt den ungünstigsten gemessenen Hauptthreadblock von ≈ 2.9 s auf ≈ 0.43 s. Die Zeit für das Parsen (bis 163.5 ms) ist nicht budgetiert. Ein früherer Lauf (vor den letzten Codeänderungen, gleiche Fälle) ergab dieselbe Größenordnung (Ende 248.9 – 386.7 ms). Die Werte sind maschinenabhängig.

### 3.6 Testintegrität: geänderte Erwartungen und Prüfer

Jede Änderung an einem bestehenden Prüfer, mit Grund. Keine Zusicherung wurde gelockert, ohne dass derselbe Prüfer eine neue Positivkontrolle oder einen strengeren Fall erhält.

| Prüfer | Änderung | Grund |
|---|---|---|
| `test_p0a_auth_type_probe.py` K1 | `plays == 1` → `plays == 0`; neu „K1 Positivkontrolle“ (dokumentweiter Beleg → `plays == 1`); K1b-Negativfall jetzt `guarded` durch diese Kontrolle | P3-4: Die Übergabe an das Original sieht den verbrauchten Einmalbeleg nicht mehr. Ohne Positivkontrolle wäre `plays == 0` trivial |
| `test_p0a_auth_probe_binding.py` „B-1 positiv“ | `plays == 1` → `plays == 0` | P3-4; die Positivkontrolle steht in `test_p0a_auth_type_probe.py` |
| `type_probe_bridge_check.js` B-4 | TTL-Fall mit 403 statt bestätigter Datei; neuer Fall „Wiederöffnen nach bestätigter Datei“ | Nach bestätigter Datei gilt jetzt 30 s. Die 10-Minuten-Sperre wird am nicht bestätigten Versuch weiter voll geprüft |
| `test_h1n_redirect_ui_ext.py` | vor der Grundstellungsprüfung letzte Seite schließen, 1,5 s warten | Die Eingrenzungsregeln leben mit dem Player; die Grundstellung wird danach unverändert verlangt (inkl. „keine Eingrenzungsregel“) |
| `test_dash_urlparam.py` Leistung | Ergebnis `options-limit` **oder** `time-limit`, in beiden Fällen nichts indiziert | R-PERF: Welche Grenze zuerst greift, hängt von der Rechenzeit ab; jeder andere Ausgang bleibt FAIL |
| `test_dash_wrong_video.py` | Ausschnitt um `diagVideo` erweitert | seit `4fb898d` benutzt `diagFrameSources` `diagVideo`; ohne ihn endete der Prüfer vor jeder Aussage (Prüferfehler, keine Erwartungsänderung) |
| `test_dash_bind.py` | neue Fälle `notmpdx`, `unread` (nach dem Hauptlauf der Mutationen) | H3-9 war nicht erkannt (§3.4); Ende 32/32, Basis 32/32 |
| `dash_bind_check.js`, `dash_epoch_b3_check.js`, `exit_contract_check.py` | neue Fälle | N-B4-1 (Kombination), N-B3-1/2, N-T-1 |
| `auth_probe_servers.py` | neue Testendpunkte | nur Testserver |


## 4. Bewusste Funktionseinbußen

1. **Andere Medien im selben Tab** (Video/Audio der Seite) laden nicht, solange ein Kadri-Player dort nativ spielt (S1: 0 Abrufe; nach dem Schließen wieder). `fetch`/XHR der Seite und andere Tabs sind nicht betroffen.
2. **Keine native Wiedergabe in Dokumenten, die ein Service Worker der Seite kontrolliert** (W1). Kadri versucht die nächste Quelle.
3. **Keine native Wiedergabe ohne Eingrenzungs-Hook**, wo der Browser natives HLS meldet (`canPlayType`), etwa die Firefox-Fassung auf solchen Plattformen. Wo und wie oft das eintritt, ist nicht geprüft.
4. **Weiterleitungen:** Nur das von der eigenen Probe beobachtete Ziel einer einstufigen Weiterleitung ist frei. Geänderte Ziele (D2) und mehrstufige Ketten (D3) spielen nicht nativ.
5. **Vorschau ohne dokumentweiten Beleg:** Bei einer nur angemeldet geprüften Quelle zeigt die Vorschau „nur Zeit“ (P2).
6. **Übergabe an das Original** (`handBack`) startet das Seitenvideo nicht mehr mit dem verbrauchten Einmalbeleg (K1, B-1 positiv: `plays 0`; mit dokumentweitem Beleg weiter `plays 1`).
7. **Wiederöffnen** derselben angemeldeten Adresse innerhalb von 30 s nach bestätigter Datei, und nach jedem nicht bestätigten Versuch innerhalb von 10 min: kein neuer angemeldeter Abruf.
8. **Sehr große DASH-Manifeste** verlieren durch die Frist ihren Plan (`time-limit`, nichts indiziert). Gemessen wurde das bei 32 Projektionen mit 40 V + 1 A und 5000 Timeline-Einträgen: an der Basis 176 Darstellungen, jetzt 0 (§3.5). Ob und wann das eintritt, hängt von der Rechenleistung ab.
9. **BFCache:** Jede Änderung der DNR-Regeln leert in Chrome 158 den BFCache (H1-FINALIZATION §3.3). Weil die Eingrenzung bei jedem nativen Start Regeln setzt und beim Ende entfernt, verlieren Seiten in diesem Moment ihren BFCache-Eintrag.
10. **Verwaiste Eingrenzung:** Nach einem SW-Neustart ohne übernehmenden Player bleiben Medienabrufe des Tabs bis zu 15 s gesperrt.

## 5. Einschränkungen und Restrisiken

**P2-1 – was die Eingrenzung nicht leistet:**

- **Die erste Antwort selbst.** Liefert die freigegebene Adresse beim nativen Abruf andere Bytes als bei der Probe, lädt das Element genau diese eine Antwort. Ist sie ein HLS-Master, bleiben alle weiteren Abrufe gesperrt; ein Master ohne Stücke spielt nichts (T1/T2). Eine andere progressive Datei unter derselben Adresse würde dagegen gespielt. Das ist kein ungeprüfter Nachladeweg, aber auch kein Identitätsbeweis der Bytes. Ein Byte-Identitätsnachweis bräuchte Wiedergabe aus den Probebytes (Umbau, nicht Teil dieses Auftrags).
- **Der Service Worker der Seite.** Ein Dokument, das erst **nach** dem nativen Start von einem Service Worker übernommen wird, löst `controllerchange` aus und beendet die Eingrenzung. Abrufe zwischen Übernahme und Ereignis sind nicht ausgeschlossen (Wettlauf, nicht gemessen).
- **Seitenelement bei der Übergabe.** `handBack` startet das Seitenvideo der Seite (nicht Kadris Element) nur noch mit dokumentweitem Beleg (P3-4). Dieser Start läuft ohne Eingrenzung, wie vor H2, denn das Element gehört der Seite.
- **Userscript.** Unverändert. Es hat weder DNR noch einen Hintergrund; P2-1 bleibt dort offen. Eine sichere Lösung wäre, dort auf natives HLS-fähigen Plattformen keinen nativen Start zuzulassen. Das ist eine Produktentscheidung (Funktionsverlust im Userscript) und nicht getroffen.
- **Firefox.** Die Firefox-Fassung hat keinen Eingrenzungs-Hook und verhält sich fail-closed, wo natives HLS möglich ist. Eine Firefox-Laufzeitmessung gibt es nicht.

**Weitere Grenzen:**

- **Datenmenge bei ignorierter Range** (M1): Die Probe bricht nach 4096 Byte ab. Gemessen hat der Server bis zum Abbruch trotzdem 6 356 992 (angemeldet) bzw. 7 995 392 Byte (eigene Probe) von 32 MiB gesendet, an der Basis ähnlich (Puffer in Netzwerk und Browser). Die frühere Annahme „< 2 MiB“ ist widerlegt. Eine engere Grenze lässt sich im Browser nicht durchsetzen (die Antwort ist schon unterwegs), daher wird hier nur der Messwert berichtet.
- **Dokumentweiter `file`-Beleg der eigenen Probe** (vorbestehend, unverändert): Eine eigene lesbare Probe merkt `file` für das Dokument. Die Eingrenzung begrenzt, was daraus nativ nachgeladen werden kann.
- **Drossel:** Der Schlüssel bleibt pseudonym (gesalzen, nur innerhalb der Browsersitzung zuordenbar), nicht anonym. Das Salz liegt im selben Sitzungsspeicher wie die Tabelle.
- **R-PERF:** Die Frist gilt **je Stufe**. Die Zeit für das XML-Parsen ist nicht budgetiert (gemessen bis 163.5 ms, §3.5). Im ungünstigsten Fall summiert sich der Hauptthread je MPD also auf Parsen + 3 × 200 ms. Die Messwerte sind maschinenabhängig. Die Frist wirkt nur fail-closed (Plan- und Indexverlust), nie lockernd.
- **N-B4-1:** `y_b4_projections` ist an Basis und Ende für **Kombinationen** nur dann aussagekräftig, wenn die Projektionsliste vorhanden ist. Ohne Liste ist der Fall trivial grün. Der eigene Prüfer `h3_kombi_projections.py` setzt die Liste wie im Produkt ein (§3.5).
- **Regression:** Ein erster Vollauf wurde abgebrochen, weil zwei Ausschnitt-Prüfer einen echten Fehler des Arbeitsstands fanden (§3.2). Er zählt nicht. Gewertet wird nur der Lauf auf dem getesteten Bau.
- **Nicht gemessen:** andere Chromium-Versionen, Firefox-Laufzeit, Android, physische Geräte, echte Seiten mit eigenem Service Worker über die synthetische Seite hinaus, Verhalten bei sehr vielen gleichzeitigen Kadri-Playern (Grenze 64 Ports).
- **Backlog unverändert:** Altfehler (`test_redirect` 22/25, `test_fbown` 11/13, BFCache 45 OK / 9 INVALID) sind an der Basis identisch (§3.2) und nicht Teil dieses Auftrags.

## 6. Reproduktion

Aus der Repositorywurzel. Werkzeuge liegen unter [`h2-h3-integrated-hardening/ergebnisse/werkzeuge/`](h2-h3-integrated-hardening/ergebnisse/werkzeuge/), Gegenprüfer unter [`h2-h3-integrated-hardening/gegenproben/`](h2-h3-integrated-hardening/gegenproben/). Platzhalter anpassen:

- `<scratch>`: Arbeitsordner.
- `<pruefer>`: `checks/` aus `audit/p0b-evidence-nogo-recheck`.
- `netns_lo.py`: aus `audit/p0-hardening-h1-nogo-recheck`, `docs/handoffs/audit-p0-hardening-h1-nogo-recheck/pruefer/`.
- `<helper>`: `tests/java/channel/build.sh <helper>`.

```
node tools/build.js --test
# Node (Ausnahmen: guard_check/ff_net_check brauchen den Hintergrund als Argument)
for f in tests/*.js; do node "$f"; done            # ohne tests/build_unpacked.js
node tests/guard_check.js chrome/background.js; node tests/guard_check.js firefox/background.js
node tests/ff_net_check.js firefox/background.js
# Gegenprobe der Node-Prüfer an der Basis (Arbeitsbaum <basis> = 9f0502f)
node tests/type_probe_bridge_check.js <basis>/chrome/background.js    # 58/59
node tests/h2_probe_throttle_check.js <basis>/chrome/background.js    # 14/27
# Browser (je Prüfer eigener Netz-Namespace: ns.sh)
cd tests && KADRI_EXT=$PWD/../dist/test HELPER_HOST_DIR=<helper> <ns.sh> python3 -u test_h2_media_scope_ext.py
KADRI_EXT=<basis>/dist/test HELPER_HOST_DIR=<helper> <ns.sh> python3 -u test_h2_media_scope_ext.py    # Basis 5/18
<reg_full.sh> <ausgabe> <repo>                          # alle 82 (Liste reg_full.list), 3 parallel
S4A_FIXTURES=<fx> S4A_PLAYERS=<players> KADRI_EXT=… HELPER_HOST_DIR=<helper> <ns.sh> python3 -u s4a_dash_player_matrix.py
#   <fx>: tests/make_s4a_fixtures.sh <fx>; <players>: npm pack dashjs@4.7.4 dashjs@5.2.1 shaka-player@4.11.7, je in <players>/<name>-<version>/ entpackt
# Mutationen (je Kopie + Neubau, Pfade im Kopf anpassen)
python3 -u <mut5.py>
# H3
python3 -u <pruefer>/y_b3_contract.py <repo> <fx-b1>; python3 <pruefer>/y_exit_probe.py <repo>
<ns.sh> python3 -u <pruefer>/y_b4_projections.py <repo> <helper> <helperproj> <pruefer>/../mpd
<ns.sh> python3 -u docs/handoffs/h2-h3-integrated-hardening/gegenproben/h3_kombi_projections.py <repo> <helper> <helperproj> <mpd>
<ns.sh> python3 -u docs/handoffs/h2-h3-integrated-hardening/gegenproben/h3_perf_compare.py <basis> <repo> 5   # allein laufen lassen
```

Nachweise: [`h2-h3-integrated-hardening/ergebnisse/`](h2-h3-integrated-hardening/ergebnisse/). Pfade darin sind durch Platzhalter ersetzt.

## 7. Empfehlung für die unabhängige Abnahme

**Keine Selbstfreigabe.** Für die Abnahme empfehle ich, unabhängig von meinen Prüfern:

1. **P2-1 mit eigenem Prüfstand.** Ein Server, der dem nativen Abruf andere Bytes liefert als der Probe (HLS-Master, andere MP4, Weiterleitung), dazu serverseitige Zählung der Element-Abrufe. Zu prüfen: Variantenabrufe = 0, andere Medien des Tabs gesperrt, Regeln nach dem Schließen weg. Das Restrisiko „andere progressive Datei unter derselben Adresse“ (§5) sollte bewusst bewertet werden.
2. **Lebenszyklus der Regeln.** SW-Neustart, Erweiterungs-Neuladen, Tab schließen, Navigation, Absturz des Inhaltsskripts: Gibt es je einen Zustand ohne Sperre bei laufendem nativem Element, und bleiben verwaiste Regeln zurück? Dazu passen die Mutationen H2-8, H2-13 … H2-18.
3. **Funktionsverluste** (§4) als Produktentscheidung bestätigen oder ablehnen, insbesondere: gesperrte andere Medien im Tab, kein nativer Start auf SW-kontrollierten Seiten, BFCache-Leerung bei jedem nativen Start, Planverlust großer MPDs.
4. **Userscript und P2-1** (§5): offen, braucht eine Produktentscheidung.
5. **H3:** `y_b3`, `y_b4` mit Projektionsliste (`h3_kombi_projections.py`), `y_exit` und den Laufzeitvergleich auf einer zweiten Maschine wiederholen; die Frist ist maschinenabhängig.
6. **Testintegrität:**
   - Erwartungsänderungen §3.6 einzeln nachvollziehen, insbesondere `plays == 0` mit der neuen Positivkontrolle und den abgebrochenen Vorlauf §3.2.
   - Die Ursache des einmaligen `test_mp4`-Treffers ist nicht belegt.
7. **Nicht gemessen** und daher nicht als bestanden zu werten: Firefox, Android, andere Chromium-Versionen, reale Seiten.
