# P0-B · DASH-Evidenz, Frische, Medienepochen und Segmentzuordnung

**Entwicklerbericht, keine unabhängige Abnahme.** P0-A bleibt vollständig wirksam. P0-B verbessert ausschließlich die Qualität und Lebensdauer der DASH-**Kandidaten**evidenz und schafft **keinen** neuen produktiven Freigabebeweis. Alle produktiven DASH-Plan- und Startpfade bleiben gesperrt (A1 im Kanal-Dienst, A2 in `selectDashStreams`). Gates 2–4 bleiben gesperrt. Es gibt keinen Merge, keine Freigabe, keine Beta und kein Release. P0-C und P1 sind nicht begonnen. Nach diesem Bericht: **STOP**.

| Punkt | Status (Entwicklersicht) |
|---|---|
| B1 falscher DASH-Kandidat (Regressionsnachweis) | Nachweis ergänzt: rot an `14891f1` und `f4b9ac7`, grün an Basis und Endstand |
| B2 Frische des eigenen Kandidaten | umgesetzt: Prüfung vor `dashplan`, nach der Antwort vor jeder Nutzung, vor `dashstart` |
| B3 strikte Medienepochen | umgesetzt: keine Rückdatierung, Anfragebeginn streng nach der Grenze, `emptied` als Grenze |
| B4 Segmentmitgliedschaft im Planfenster | umgesetzt: nur Stücke in `[first, first+count)` aus derselben Expansion wie Abdruck/Helfer-Plan |
| Audit-Testkorrekturen MA4, MA5, MA6, K5, E1/E13, INVALID | umgesetzt, jeweils mit Gegenprobe |
| Mutationen | 30 Mutationen (22 aus dem Audit, 8 neue): 29 durch echten FAIL erkannt; M9 am neuen Code erneut als äquivalent begründet; M9b, MB1a, MB1b, MB2 und MA1–MA6 erkannt |
| Altbefunde `test_dash_msg.py` 20/23, `test_dash_dl.py` SyntaxError | **unverändert offen** (Blocker vor Gate 2), nicht als PASS gewertet |

## 1. Basis, Branch, Commits

- Produktbasis `f6a0d75efb3b60aecdb8b8e2d348daa27574abe6`. Branch `fix/p0b-dash-evidence`, ohne Merge und ohne Force-Push. `main`, der P0-A-Fixbranch und die Auditbranches sind unverändert.
- Der Auditbericht `docs/handoffs/INDEPENDENT-REVIEW-P0A-NOGO-FIXES.md` @ `fee02fcb4614fe4de1b042eecff3599d76a89d7a` (Branch `audit/p0a-auth-probe-nogo-recheck`) wurde gelesen. §12.2 ist als Sicherheitsauflage umgesetzt (Abschnitt 3). Die Auditprüfer `x_bridge_audit.js`, `x_audit_ext.py` und `mutate.py` wurden unverändert aus dem Auditcommit übernommen und nur im Scratch-Verzeichnis ausgeführt, nicht eingecheckt.
- Helper: Pin `6e553fcb82b437ce0be487233dd35f41958bade6`, nur als Desktop-Harness. Am Helper gibt es keine Änderung.

| # | Inhalt | SHA | Parent |
|---|---|---|---|
| 1 | Testintegrität und Audit-Testkorrekturen (MA4, MA5, MA6, K5, E1/E13, INVALID) | `49c7d6f` | `f6a0d75` |
| 2 | B1 Regressionsnachweis falscher DASH-Kandidat | `299fc11` | `49c7d6f` |
| 3 | B2 Frische | `9411b75` | `299fc11` |
| 4 | B3 Medienepochen | `3626c2a` | `9411b75` |
| 5 | B4 Planfenster | `eeffc3a` | `3626c2a` |
| 6 | Mutationsprüfer | `001a040` | `eeffc3a` |
| 7 | Dieser Bericht | Kopf des Branches | `001a040` |

Volle SHAs: `49c7d6f2519dfe692a98675f2020564be60baed6`, `299fc117c1d303181e3d88fae6f231b5bfc1dd83`, `9411b75e3a5e338b75f83eb56da8b1b6c7012c72`, `3626c2aadcf1bb94ad6656e3532127a6a3c006a0`, `eeffc3ad3b39e2991f0d51b1d1188edec63d503f`, `001a040b0bbf3e584cdc1708a696fef53808c30a`.

Hinweis zur Entstehung: Die lokalen, nie gepushten Commits 4–6 wurden vor dem Push neu zusammengestellt. Grund waren die Nachkorrekturen aus der Regression (Abschnitt 9.3), zuletzt die Wartebedingung für p1 in `tests/s4a_dash_player_matrix.py` (Abschnitt 9.5). Die Vorfassungen sind nur lokal vorhanden, nicht gepusht und dienen hier als Laufbezeichnung:
- Die Mutationen liefen an `10c98c0` (Vorfassung C5).
- Commitstand-Prüfungen liefen an `e936c86` (C4) bzw. `10c98c0` (C5).
- Die Vollregression lief an `277ab34` (Vorfassung C6).

Abweichungen zum gepushten Stand:
- `git diff 10c98c0 eeffc3a` und `git diff e936c86 3626c2a`: nur `tests/s4a_dash_player_matrix.py` (+3 Zeilen, p1-Wartebedingung).
- `git diff 277ab34 001a040`: nur dieselbe Datei. Statt einer zwischenzeitlichen Erwartungsänderung `p1 → E2/few` steht dort jetzt die Wartebedingung; die Erwartung von p1 ist wieder unverändert gegenüber `f6a0d75`.

`src/`, `chrome/`, `channel/` und alle übrigen Prüfer – einschließlich aller von den Mutationen genutzten – sind byte-identisch.

Commitplan wie vorgegeben, ohne Abweichung in der Reihenfolge. Die Commits 3 bis 5 enthalten neben dem Produktcode auch die zugehörigen neuen Prüfer und die **geplanten Erwartungsänderungen** bestehender Prüfer (Abschnitt 9.3). Dadurch ist jeder Commitstand für sich grün (Abschnitt 9.4).

**Geänderte Dateien** (`git diff --stat f6a0d75 001a040`):
- Produkt: nur `src/038-dash-manifest.js`, `src/039-dash-fingerprint.js`, `src/040-quellen-netzwerk.js`, `src/046-dash-ebenen.js`, `src/060-quellen-zuordnung.js`, `src/105-download-knopf.js`, `src/180-player-bedienung.js`, `src/280-diagnose.js`.
- Leer für `chrome/` (inklusive `background.js`, `prelude.js`, Manifest und Regeln), `firefox/`, `channel/`, `helper/`, `tools/`, `vendor/`, `.github/`. Es gibt keine Änderung an Signierung, Pins, Berechtigungen, Wire-Protokoll oder Kryptografie, kein `tools/sync-src.sh`, keine APK und kein ZIP.
- Tests: siehe die Abschnitte 4 bis 9.

**Prüfumgebung:** Chrome for Testing 158 unter Xvfb, echter Service Worker. Die ungepackte Test- und Produktfassung wurde per `tests/build_unpacked.js` bzw. dem gleichwertigen Audit-Wrapper ohne ZIP und ohne `dist/` erzeugt. Python-Playwright, Node 22.23.5. Hosts per `--host-resolver-rules` auf 127.0.0.1, dazu `--ignore-certificate-errors` und `--no-proxy-server`. Desktop-Helper-Harness am Pin `6e553fc`. Für die echte Playermatrix wurden dash.js 4.7.4/5.2.1 und Shaka 4.11.7 per `npm pack` nur im Scratch-Verzeichnis entpackt und nicht eingecheckt.

## 2. Phase 0 – Baseline an `f6a0d75`

| Prüfer | Ergebnis |
|---|---|
| `x_bridge_audit.js` (Audit) | 14/14 |
| `x_audit_ext.py` (Audit, Produktfassung) | 12/12 |
| Node (39 Programme) | 39/39 – `channel_mutation_check` nach dem Bau von `dist/test` (Vorbedingung im Dateikopf): PASS 53 Mutanten |
| `test_dash_wrong_video.py` · `bind` · `backfill` · `fp` · `alt` · `gate` · `mpd` · `urlparam` · `start_unknown` | 10 · 28 · 23 · 30 · 12 · 122 · 61 · 32 · 18 – alle grün |
| `test_dash_msg.py` | **20/23** (Altbefund) |
| `test_dash_dl.py` | **Abbruch** `SyntaxError: missing ) after argument list` (Altbefund) |

## 3. Invarianten P0-A und Audit §12.2 – wie eingehalten

1. **Kein neuer Freigabebeweis.** `selectDashStreams` liefert weiterhin nie `attemptable` (A2). Der Kanal-Dienst kennt `dashplan`/`dashstart` weiterhin nicht (A1, `channel/channel-service.js` unverändert). `dashOfferStill` (B2) entzieht veralteten Kandidaten nur jede weitere Verwendung. Ein positives Ergebnis berechtigt zu nichts. B3 und B4 verringern nur, was als Kandidatenevidenz zählt.
2. **Keine Hintergrund-Brückenzwecke als Quelle.** Weder `media-type-probe` noch `player-resolve` noch ein anderer Brückenzweck wird von P0-B gelesen oder ausgewertet. `chrome/background.js` ist byte-identisch zu `f6a0d75`. Der authentifizierte Dateibeleg bleibt vorgangsgebunden (`st.authFile`). MB1b und MA2 bleiben erkannt (Abschnitt 8).
3. **Keine neue Netzwerkanfrage.** B4 berechnet die Planfenster aus **demselben**, bereits gelesenen MPD-Text in derselben Funktion wie den Abdruck (`dashFingerprint`). Es gibt keinen Manifest-Refetch, keinen zusätzlichen Segmentabruf und keinen neuen authentifizierten Abrufweg.
4. **Keine MAIN-World-Instrumentierung.** `chrome/page.js` und `prelude.js` sind unverändert. B3 wertet die vorhandene Seitenmeldung `kadri-ls` strenger aus: Sie darf eine Grenze nie nach vorn verschieben.
5. **Fail-closed.** Alle neuen Entscheidungen fallen bei Unklarheit auf „nicht frisch“, „nicht zur Epoche gehörig“ bzw. „nicht prüfbar“: fehlende oder fehlgeschlagene Expansion, fehlender Anfragebeginn, unklarer Uhrenbezug, Live ohne Planfenster.
6. **Kein Ausweichweg.** Für eine nicht gebundene DASH-Quelle wird kein MP4-, HLS-, Browser-Download-, externe-App- oder Teilen-Weg angeboten. B1 prüft das zusätzlich für vier Varianten: Die MP4 des **gespielten** Videos A bleibt wählbar, für B gibt es keinerlei Aktion.
7. **Keine Seitenevidenz als Befehl.** Keine der Änderungen autorisiert einen privilegierten Browser- oder Helper-Befehl.

## 4. B1 – falscher DASH-Kandidat (Regressionsnachweis)

`tests/test_dash_wrong_video.py`, neue Schleife. Video A spielt nachweislich: Die Testwahrheit kommt aus `currentSrc`/`paused` am Element, nicht aus dem Produktentscheider. Ein **Testskript** fordert nach dem Start von A drei Stücke des fremden MPD B an. Varianten: Blob-Video A, gleiche Dauer (A 20 s, B 20 s), gemeinsame Tonspur zweier MPDs, DRM/ContentProtection.
Geprüft wird: B ist höchstens Kandidat, es gibt kein DASH-Angebot und keine DASH-Aktion in beiden Menüs, und der Helfer erhält keinen auftragserzeugenden Befehl (`dashplan`, `dashstart`, `start`, `hlsplan`, `hlsstart`, `hlsresume`; reine Abfragen wie `caps`/`find` sind ausgenommen). `attemptable` kommt nicht vor, die MP4 von A bleibt wählbar und die Diagnose ist anonym. Ohne Testwahrheit ist die Aussage **INVALID**, nicht grün.

| Stand | Ergebnis |
|---|---|
| `14891f1` (historisch) | **rot**: „Blob-Video A“ und „gleiche Dauer“ FAIL (`offer: True`, DASH-Aktion im Menü). Der spätere Absturz `pageTitle is not defined` liegt **nach** den B1-Checks und zählt nicht als Rotnachweis. |
| `f4b9ac7` (historisch) | **rot**: dieselben zwei Varianten FAIL. Danach derselbe spätere Absturz. |
| `f6a0d75` (Basis) | grün 25/25 (P0-A sperrt) |
| Endstand | grün 25/25 |

„Gemeinsame Tonspur“ und „DRM“ sind auch historisch grün (Konkurrenz bzw. E3/protected). Sie unterscheiden die Stände nicht, sichern aber die Sperre ab.

## 5. B2 – Frische des eigenen Kandidaten

**Ursache an der Basis:** `dashOfferStill` prüfte nur nach der Planantwort und vor `dashstart`. Es verlangte nicht, dass die **aktuelle** Entscheidung genau das eigene MPD bindet. Element, Dokument und Medienepoche wurden nicht festgehalten. Der Zweig „läuft schon“ übernahm einen gemeldeten Auftrag vor der Nachprüfung. Der Playerweg hatte keinen Ablauf-/Player-Scope.

**Änderung** (`src/105`, `src/180`):
- `dashOfferPin(d, v)` heftet beim Angebot das Element, das Dokument und die Medienepoche (`at`, `by`) an.
- `dashOfferStill(d, bind, scopeOk)` verlangt alles gleichzeitig:
  - gültigen Scope: im Knopf `pageDlFlowOk(rid)`, im Player derselbe Player mit demselben Original;
  - das Element verbunden und im selben Dokument;
  - dieselbe Epoche;
  - dasselbe Angebot (Quelle, Revision, Adresse, Abdruck, Alternative);
  - **genau einen eigenen** Eintrag in `dashBindingFor` mit `bound` und derselben Alternative;
  - kein fremdes MPD gebunden oder in Konkurrenz;
  - eine unveränderte Registry-Auflösung `{player, gen, rev}`.
- Prüfpunkte: unmittelbar vor `dashplan`, nach der Antwort **vor** dem Zweig „läuft schon“ und unmittelbar vor `dashstart`. Im Knopf zusätzlich dieselbe Ablaufkennung bei Plan und Start.

**Test** `tests/dash_fresh_check.js` (neu, Node-vm mit den echten Ausschnitten aus `src/105`/`src/180`; Zähler für `dashplan`/`dashstart`):
- Komparatorfälle: durchgehend gültig (positiv); eigener Kandidat veraltet mit ungebundenem fremdem; eigener nicht aktiv; fremdes MPD gebunden und eigenes veraltet; Konkurrenz; Elementersatz; anderes Dokument; Quellenwechsel (Epoche); geänderte Alternative; Registry-Revision; Player-Generation.
- Knopffälle:
  - Verfall vor dem Plan: 0/0
  - Wechsel während des Plans: 1/0 ohne Menü
  - „läuft schon“ nach Verfall: Auftrag wird nicht übernommen
  - Verfall bei offener Auswahl: 1/0
  - veraltete Ablaufkennung: 0 `dashstart`
  - durchgehend gültig: 1/1
- Playerfälle: analog, dazu anderes Original und anderer aktiver Player.

| Stand | Ergebnis |
|---|---|
| `f6a0d75` | **7/24** – nur die Positivkontrollen und die schon vorher abgedeckten Fälle (Konkurrenz, Revision, Generation, Fremd-MPD gebunden) grün |
| Endstand | 24/24 |

## 6. B3 – strikte Medienepochen

**Ursache an der Basis:** Ein selbst gesehenes oder gemeldetes `loadstart` wurde um 500 ms rückdatiert (`DASH_EPOCH_SLACK`). Abrufe mit Anfragebeginn genau an der Grenze zählten (`>=`). Eine Seitenmeldung durfte die Grenze vor den Beobachtungsbeginn verschieben. `emptied` war keine Grenze.

**Änderung:**
- `src/060`:
  - Grenze ist **genau** `loadstart` bzw. `emptied`, monoton (nie früher).
  - `kadri-ls` verschiebt eine bestehende Grenze nie nach vorn.
  - Ein Quellwechsel liegt nie vor der bisherigen Grenze.
  - `dashEpochOf` ohne Rückdatierung.
- `src/038 dashBindDecision`:
  - Treffer nur mit bekanntem Anfragebeginn **streng nach** der Grenze (`s > from`), mit `s <= t` und `s <= now + 1 s`. Ein unklarer Uhrenbezug zählt nicht.
  - Der Zähler `start-unknown` (nur Diagnose, nie ein Treffer) zählt wie bisher Ankünfte ab der Grenze.
- `src/040` (gespielte Darstellung), `src/046` und `src/280` (Diagnose): dieselbe strenge Grenze.

**Test** `tests/dash_epoch_b3_check.js` (neu, 15 Fälle):
- Pflichtfall: Start 10000, Anfragen 9600/9700/9800 → 0 gültige Treffer.
- vor `loadstart`; Anfrage vor und Antwort nach der Grenze; `s == from`; fehlender Anfragebeginn; unklarer Uhrenbezug.
- identische Stücke in zwei Epochen; `emptied`; frühere Seitenmeldung nach Beobachtungsbeginn; Seitenmeldung nach selbst gesehenem `loadstart`.
- Navigation; Elementersatz; Backfill; Live-Beobachtung.
- Positivkontrolle mit neuer MediaSource.

| Stand | Ergebnis |
|---|---|
| `f6a0d75` | **7/15** (Positivkontrolle grün) |
| Endstand | 15/15 |

E2E-Nachweis zusätzlich in `test_dash_bind.py`: Neuer Fall `fewpre` lädt zwei Stücke **vor** dem `loadstart`. Ergebnis: Treffer 0, `keine-treffer`.

## 7. B4 – Segmentmitgliedschaft nur im Planfenster

**Ursache an der Basis:** Der Stückindex (`src/038`) ordnete jede zum Muster passende Nummer bzw. Zeit zu, auch hinter dem Ende des Plans (z. B. Stück 6–8 bei einem Plan mit 5 Stücken) oder vor dem Periodenfenster.

**Änderung:**
- `src/039`:
  - `dfpGate` merkt sich die vollständige oder fehlgeschlagene Expansion.
  - `dfpWindows(m)` liefert je Darstellung `{first, count}` aus **genau dieser** Expansion (dieselbe wie Abdruck, Vorprüfung und Helfer-Plan). Für ausgeschlossene Darstellungen liefert es `null`, bei fehlgeschlagener Expansion insgesamt `null`.
  - `dashFingerprint(…).win`; `dashPlanWindows(parsed, url)` für Aufrufer ohne Abdruck.
- `src/038`:
  - `dashSegmentIndex(parsed, url, uq, win)` indiziert nur Darstellungen mit gültigem Fenster. Ohne Fenster zählt die Darstellung als `noplan` und ist nicht prüfbar. Darstellungen ohne Stückfolge werden weiter als `single` gezählt.
  - `dashMatchOne` zählt ein Stück nur in `[lo, hi)`. Init ist ausgenommen.
  - Keine eigene Dauerschätzung.
- `src/040 notePlaylist`: reicht `win` aus dem Abdruck weiter. Ohne Abdruck gibt es keine Fenster, also wird nichts indiziert.

**Test** `tests/test_dash_plan_window.py` (neu, Chromium-DOMParser, Zusammensetzung wie `notePlaylist`):
- g02: 1–5 ja, 6/7/8 nein; obere und untere Grenze; Fallback ohne `win`.
- PTO-Periodenfenster mit `first > 0` (startNumber 10).
- `$Time$` mit PTO und `r=-1`.
- SegmentList positiv, Duplikat und zu lang.
- Init und Wiederholungen; Bild/Ton getrennt; **Nummerierung je Darstellung mit eigenem Fenster**.
- BaseURL-Alternativen inklusive Query-Varianten und gemischter Alternativen.
- fünf Varianten unvollständiger Planinfos; Budget 50000 Stücke.

| Stand | Ergebnis |
|---|---|
| `f6a0d75` | **10/28** (Rotnachweis). Grün sind nur die Positivkontrollen: obere und untere Grenze im Plan, Fallback, Periodenfenster positiv, SegmentList positiv, Init/Wiederholung, Bild/Ton, Alternative b, Query-Varianten, gemischte Alternativen. Alle Fälle außerhalb des Fensters sind FAIL. |
| Endstand | 28/28 |

Die Audit-Gegenproben B3/B4 in `test_dash_wrong_video.py` zeigen jetzt **gar keinen** DASH-Kandidaten mehr: `keine-treffer`, Ebene `E2/none` bzw. `E2/number` („Geladene Stücke passen nicht zur Zeitleiste des Manifests“). Vorher gab es einen Kandidaten `stueckfolge`, der nur durch die P0-A-Sperre gehalten wurde.

## 8. Mutationen

Prüfer `tests/p0b_mutation_check.py`. Er übernimmt die 22 Audit-Mutationen mit unveränderten Ersetzungstexten (`fee02fc` `mutate.py`). Die Prüferlisten sind um die P0-B-Testkorrekturen ergänzt. Dazu kommen 8 neue Mutationen N1–N8. Ziel war `10c98c0` (Abschnitt 1).
Je Mutation: Wegwerf-Worktree, exakte Ersetzung (jede genau 1×), Diff mit SHA-256, Aktivierungsnachweis (Ersatztext im gebauten `content.js`/`background.js` **und** in der Quelle bzw. Fehlen des entfernten Texts) und relevante FAIL-Assertion. Danach werden Worktree und Bauten entfernt (Aufräumnachweis `cleanedUp`: kein Verzeichnis mehr, nicht in `git worktree list`). **Absturz, Zeitgrenze, Importfehler oder SyntaxError zählen nicht als erkannt.** Protokolle: `AUDIT_DIR/logs/mut/<ID>/` (`diff.patch`, `result.json`, je Prüfer ein Log).

| ID | Mutation | Diff-SHA-256 | aktiviert | Prüfer: Ergebnis · relevante FAIL-Assertion | erkannt | aufgeräumt |
|---|---|---|---|---|---|---|
| M1 | claimed-file wie file behandelt | `cff270221a4d` | ja | `test_p0a_nocors_type.py` 5/16 · „A1 .mp4-HLS ohne CORS: 0 MPD-Kind-Abrufe, kein Originalstart, kein Seek“ | **ja** | ja |
| M2 | Same-Site-Grenze aus (Hintergrund + Inhaltsskript) | `d659f30fc284` | ja | `type_probe_bridge_check.js` 51/55 · „kein Abruf: andere Site“<br>`test_p0a_auth_type_probe_ext.py` 33/35 · „E5: andere Site“ | **ja** | ja |
| M3 | Lesegrenze 4096 B aufgehoben | `d255f05f45b4` | ja | `type_probe_bridge_check.js` 53/55 · „Range ignoriert (32 MiB in 64-KiB-Stücken): nach dem ersten Stück abgebrochen, Leser beendet, kein Vollpuffer,“ | **ja** | ja |
| M4 | Probe folgt Weiterleitungen | `3064421fa447` | ja | `type_probe_bridge_check.js` 54/55 · „gleiche Site (Subdomain): genau ein Abruf, GET, nur Range 0-4095, credentials include, redirect error, no-stor“ | **ja** | ja |
| M6 | Gedächtnis liefert positive Typen | `3bcc8d2c89f4` | ja | `type_probe_bridge_check.js` 45/55 · „Gedächtnis nach Erfolg (file): zweiter Versuch (anderes Dokument, Fragment) ohne Abruf, nie ein früheres file“<br>`test_p0a_auth_nogo_ext.py` 17/19 · „B-1 verzögerte positive Antwort während Dokumentwechsel: neuer Vorgang nicht freigegeben“ | **ja** | ja |
| M7 | Same-Site-Prüfung im Inhaltsskript aus | `2b26609f023c` | ja | `test_p0a_auth_type_probe.py` 21/22 · „K4: andere Site“ | **ja** | ja |
| M8 | Probe mit Cookies trotz anonym | `f5cdc0a4cafc` | ja | `type_probe_bridge_check.js` 51/55 · „kein Abruf: andere Site“ | **ja** | ja |
| M9 | resetHeaders erst nach dem Lesen des Körpers | `503f5af6e3e3` | ja | `type_probe_bridge_check.js` 55/55<br>`x_bridge_audit.js` 14/14 | **nein** (äquivalent, siehe unten) | ja |
| M9b | Regel 80 nach dem Abruf nie zurückgesetzt | `05e0d16393c4` | ja | `type_probe_bridge_check.js` 50/55 · „nach dem Abruf: keine temporären Regeln, Regel 80 ohne Ausnahme“ | **ja** | ja |
| M10 | Schema-Grenze aus | `6ee8800ab4f8` | ja | `type_probe_bridge_check.js` 53/55 · „kein Abruf: https-Seite, http-Quelle (Herabstufung)“ | **ja** | ja |
| MB1a | Gedächtnis speichert/liefert file | `33527fecfd13` | ja | `type_probe_bridge_check.js` 52/55 · „Gedächtnis nach Erfolg (file): zweiter Versuch (anderes Dokument, Fragment) ohne Abruf, nie ein früheres file“<br>`test_p0a_auth_nogo_ext.py` 17/19 · „B-1 T2D Dokument B abgemeldet (Adresse liefert HLS, Variante als MPD bekannt): kein eigenes natives Laden, 0 n“ | **ja** | ja |
| MB1b | positiver Typ dokumentweit gemerkt | `349e74609958` | ja | `test_p0a_auth_probe_binding.py` 7/9 · „B-1 gleiches Dokument: zweiter Öffnungsvorgang erhält keinen alten Dateibeleg“ | **ja** | ja |
| MB2 | firstPartyContext immer wahr | `c9d3783cdf65` | ja | `type_probe_bridge_check.js` 48/55 · „B-2 Typprobe abgelehnt ohne Abruf: iframe derselben Site unter fremder Hauptseite“<br>`test_p0a_auth_nogo_ext.py` 11/17 · „B-2 T3P http, MP4 mit CORS (Probe lesbar, danach player-resolve): weder Typprobe noch player-resolve senden La“ | **ja** | ja |
| MB3a | Budget je Vorgang nicht verbraucht | `d1c4af25da8d` | ja | `test_p0a_auth_probe_binding.py` 8/9 · „B-3: fünf Kandidaten mit demselben Schlüssel (nur Fragment verschieden)“ | **ja** | ja |
| MB3b | alte Bindung srcOf(orig) ohne Budget | `f4aa7db74e3a` | ja | `test_p0a_auth_probe_binding.py` 6/9 · „B-3 Rotation von orig.src über 120 Kandidaten: höchstens eine angemeldete Typprobe je Öffnungsvorgang“ | **ja** | ja |
| MB4 | Drosselung im flüchtigen Speicher statt storage.session | `93d03a50e8ba` | ja | `type_probe_bridge_check.js` 52/55 · „B-4 Sitzungsspeicher ohne Adresse, Query, Cookie oder positiven Typ“<br>`test_p0a_auth_nogo_ext.py` 18/19 · „B-4 T5: angemeldete Versuche 1 → 0 → 0 über einen echten Neustart des Service Workers“ | **ja** | ja |
| MA1 | authFile ohne Typprüfung als file | `16c25b028ca5` | ja | `test_p0a_auth_type_probe.py` 21/22 · „K1: späterer HLS-Beleg nach angemeldetem Dateibeleg“<br>`test_p0a_auth_probe_binding.py` 9/9 | **ja** | ja |
| MA2 | authFile über Vorgänge hinweg übernommen | `08b7509e2b9e` | ja | `test_p0a_auth_type_probe.py` 21/22 · „K5: früherer, während seines Vorgangs gültiger Dateibeleg gibt den neuen Vorgang derselben Adresse nicht frei “<br>`test_p0a_auth_probe_binding.py` 8/9 · „B-1 gleiches Dokument: zweiter Öffnungsvorgang erhält keinen alten Dateibeleg“<br>`test_p0a_auth_nogo_ext.py` 18/19 · „B-1 gleiches Dokument, zweiter Öffnungsvorgang nach Abmelden: kein früheres file, kein eigenes natives Laden, “ | **ja** | ja |
| MA3 | sender.origin 'null' zugelassen | `cca68de01f5e` | ja | `type_probe_bridge_check.js` 53/55 · „B-2 Typprobe abgelehnt ohne Abruf: Hauptfenster mit opaker Herkunft (Sandbox)“<br>`x_bridge_audit.js` 12/14 · „B2f opakes Hauptfenster: keine Typprobe“<br>`x_audit_ext.py[b2]` 0/2 · „B-2 opakes Hauptfenster (CSP sandbox) ohne CORS (Typprobe): keine Kadri-Anfrage mit Cookies“ | **ja** | ja |
| MA4 | Produktfassung mit offenem Shadow-DOM | `af67d12af1ed` | ja | `test_p0a_auth_prod_ext.py (prod)` 3/6 · „MA4 Produktfassung: geschlossenes Shadow-DOM, keine Testmarkierung im gebauten Inhaltsskript“<br>`x_audit_ext.py[b3] (prod)` 3/5 · „B-3 Produktfassung: Seitenskript (Host-click, elementFromPoint, synthetische Zeiger/Tastatur, Video-Ereignisse“ | **ja** | ja |
| MA5 | Regel 80 fehlt nach SW-Neustart | `04aea0791164` | ja | `type_probe_bridge_check.js` 54/55 · „MA5 Regel 80: Ausnahme der Kopfphase stand (Voraussetzung) und ist nach dem Start des neuen Hintergrunds entfe“<br>`x_bridge_audit.js` 13/14 · „B5 Regel 80: Ausnahme aus der Kopfphase ist nach dem Start-netGuard des neuen Hintergrunds entfernt“<br>`test_p0a_auth_dnr_ext.py` 4/5 · „MA5: nach dem Neustart des Service Workers (ohne weiteren Kadri-Abruf) ist die Ausnahme der Kopfphase entfernt“ | **ja** | ja |
| MA6 | Reservierung ohne Serialisierung | `932d2a2c32b8` | ja | `type_probe_bridge_check.js` 53/55 · „B-4 4 gleichzeitige Reservierungen bei asynchronem Speicher (15 ms): genau ein Abruf, genau eine file-Antwort“<br>`x_bridge_audit.js` 13/14 · „B4 vier gleichzeitige Anfragen derselben Adresse bei asynchronem Speicher (15 ms): genau ein Abruf“ | **ja** | ja |
| N1 | veralteter eigener Kandidat akzeptiert (aktuelle Entscheidung muss das eigene MPD binden) | `3861a47b697a` | ja | `dash_fresh_check.js` 16/24 · „B2 Komparator: eigener Kandidat veraltet (nicht mehr gebunden), Fremd-MPD frisch, aber ungebunden“ | **ja** | ja |
| N2 | Nachprüfung nach der Planantwort fehlt (Webseitenknopf und Player) | `120817f5695d` | ja | `dash_fresh_check.js` 20/24 · „B2 Knopf: Wechsel während der Planantwort“ | **ja** | ja |
| N3 | Fremdkandidat ersetzt eigene Frische (irgendein gebundenes MPD genügt) | `b893d12ee925` | ja | `dash_fresh_check.js` 22/24 · „B2 Komparator: Fremd-MPD inzwischen gebunden, eigener Kandidat veraltet“ | **ja** | ja |
| N4 | 500-ms-Rückdatierung wieder eingeführt | `1647beaa93bd` | ja | `dash_epoch_b3_check.js` 9/15 · „B3 Rotnachweis: Epochenbeginn 10000, Anfragen 9600/9700/9800 (+50)“<br>`dash_epoch_check.js` exit 1 · „AssertionError [ERR_ASSERTION]: loadstart selbst gesehen: Epoche „loadstart“, Beginn = loadstart (ohne Rückdat“ | **ja** | ja |
| N5 | Anfragebeginn ignoriert (Ankunftszeit statt Anfragebeginn) | `9b596bfb4a00` | ja | `dash_epoch_b3_check.js` 10/15 · „B3: Anfragebeginn vor, Antwort nach der Grenze“<br>`dash_bind_check.js` exit 1 · „AssertionError [ERR_ASSERTION]: Epoche: vor Beginn angefragt, danach angekommen → zählt nicht (keine-treffer)“ | **ja** | ja |
| N6 | obere Segmentplangrenze fehlt | `baf1b6f956a6` | ja | `test_dash_plan_window.py` 19/28 · „B4 g02: Planfenster aus dem Modell“<br>`test_dash_fp.py` 30/31 · „P0-B B4: Plan mit 10 Stücken (PT40S / 4 s, startNumber 1)“ | **ja** | ja |
| N7 | falsche Periodenposition akzeptiert (untere Grenze des Periodenfensters fehlt) | `dfeb9a06696b` | ja | `test_dash_plan_window.py` 25/28 · „B4 Periodenfenster first>0 (PTO 8, startNumber 10): nur 12, 13, 14 im Plan; 10, 11, 15 nicht“ | **ja** | ja |
| N8 | mehrdeutige Alternative als eindeutig behandelt | `b020b3cbbfe4` | ja | `test_dash_plan_window.py` 28/28<br>`test_dash_alt.py` 11/12 · „… CDN-Wechsel innerhalb einer Folge (Stück 1–2 von A, 3–4 von B) → nicht gebunden (alt-mixed), kein Angebot“ | **ja** | ja |

**Ergebnis: 30 Mutationen, 29 durch einen echten FAIL eines relevanten Prüfers erkannt.** Alle sind aktiviert und aufgeräumt; kein Fall ist nur als Absturz oder durch Zeitgrenze erkannt (`crashOnly` überall falsch). MB1a, MB1b, MB2 und MA1–MA6 sind erkannt, M9b ebenfalls. M9 ist nicht erkannt und sicherheitlich äquivalent (Begründung am aktuellen Code unten). Die neuen Mutationen N1–N8 sind alle erkannt.
Ziel der Mutationen war `10c98c0`. Diese Vorfassung von C5 ist in Produktcode und Prüfern identisch mit `eeffc3a`; die einzige Abweichung ist die p1-Wartebedingung der Playermatrix (Abschnitt 1). Zur Reproduktion am gepushten Stand gilt `P0B_END=eeffc3a`.

**M9 – erneut am neuen Code bewertet, äquivalent:** `chrome/background.js` ist zwischen `f6a0d75` und dem Endstand byte-identisch. Am aktuellen Code (Zeilen 381–399) hält die Probe das `headerGate`, bis `resetHeaders()` läuft. Die Probe folgt keiner Weiterleitung (`redirect: probe ? 'error' : 'follow'`) und liest höchstens 4096 B mit Zeitgrenze. M9 verlegt `resetHeaders()` hinter dieses Lesen. Damit bleibt die Ausnahme länger bestehen, aber kein anderer Kadri-Abruf kann in seine Kopfphase eintreten, solange das Gate gehalten wird. Die Mutation ist sicherheitlich äquivalent. Die schärfere Variante **M9b** (Regel 80 nie zurückgesetzt) wird erkannt.

## 9. Audit-Testkorrekturen und INVALID-Status

| Auflage | Umsetzung | Gegenprobe |
|---|---|---|
| **INVALID** | `tests/common.py`: `invalid()`, `not_run()`, `guarded()`, `exit_code()`. Eine unerfüllte Vorbedingung zählt weder als OK noch als Produktfehler. Exit 2, wenn es kein FAIL gibt, aber etwas ungültig ist. `done()` meldet zusätzlich `STATUS`. | Die stillen Vorbedingungen im NO-GO-E2E sind jetzt INVALID statt OK. |
| **MA4** | `tests/test_p0a_auth_prod_ext.py` (neu) prüft die **Produktfassung**. Statisch: geschlossenes Shadow-DOM, keine Testmarkierung. Laufzeit: `closed`, die Seite sieht 0. ATTACK durch Seitenskript ergibt 0 Proben (guarded durch die echte Eingabe). Echte Eingabe ergibt genau 1 Probe mit Sitzung und `ownSrc`. `orig.src`-Rotation 0; nach dem Schließen 0; zweiter echter Vorgang 1. `tests/build_unpacked.js` baut genau eine ungepackte Fassung ohne ZIP. | 7/7 am Endstand; MA4 erkannt (Abschnitt 8) |
| **MA5** | Node: Regel 80 in der Kopfphase, SW-Neustart, danach `strip()` leer. E2E `test_p0a_auth_dnr_ext.py`: SW-Stopp, Wecken **ohne** Kadri-Abruf, Ausnahme entfernt. | MA5-mutierte Testfassung: DNR-E2E **4/5** (der neue Check FAIL); Endstand 5/5 |
| **MA6** | Reservierung bei verzögertem Sitzungsspeicher (15 ms) mit 4 bzw. 8 gleichzeitigen Anfragen ergibt genau 1 Abruf. | gegen MA6: beide Fälle FAIL (4 bzw. 8 Abrufe) |
| **K5** | `test_p0a_auth_type_probe.py`: k5b mit spätem `file` (4 s) nach Schließen und Wiederöffnen. Die Zustellung der späten Antwort ist Vorbedingung (guarded). k5c: erster Vorgang `file`, zweiter Vorgang spätes `''`, `ownSrc` früh und spät 0. | 22/22; zugestellt `[['',3],['file',2476]]`; MA2 erkannt |
| **E1/E13** | `test_p0a_auth_type_probe_ext.py`: Wiederöffnen (E1) und zweiter Tipp (E13) werden nur mit positiver Gegenkontrolle im selben Lauf gewertet (`login2.mp4` bzw. `slow2pos.mp4` liefert eine echte Probe); sonst INVALID. | 35/35 |

Node-Brücke `type_probe_bridge_check.js`: 55/55. MA5 und MA6 werden erkannt.

### 9.1 Vollregression (Lauf an `277ab34`; Unterschied zum gepushten Stand nur p1 der Playermatrix, Abschnitt 9.5)

**Chromium-Komponenten** (32 Programme, alle exit 0, zusammen **647/647**): capture_fallback 14, frame_share 20, hls_variant 13, manifest_identity 13, native_hls 30, nocors_type 16, page_link_budget 12, player_classification 8, preview_alt 5, redirect_prov 20, source_type 26, type_eviction 13, type_overflow 7, p1_external_seek 7, handback_seek 9, hls_reparse 9, media_playlist 6, probe_lifecycle 14, stall_watch 7, p2_hls_url_length 9, p2_probe_effects 6, auth_type_probe 22, auth_probe_binding 9, dash_wrong_video 25, dash_mpd 61, gate 122, fp 31, backfill 23, alt 12, urlparam 32, start_unknown 18, plan_window 28.

**Erweiterung (echter Service Worker, Helper-Harness):**

| Prüfer | Ergebnis |
|---|---|
| `test_p0a_auth_nogo_ext.py` | 19/19 |
| `test_p0a_auth_dnr_ext.py` | 5/5 |
| `test_p0a_auth_type_probe_ext.py` | 35/35 |
| `test_p0a_nocors_extension.py` | 2/2 |
| `test_p0a_auth_prod_ext.py` (Produktfassung) | 7/7 |
| `test_basic.py` | 7/7 |
| **`test_mp4.py`** | **143/143** (Datei unverändert gegenüber `f6a0d75`) |
| `test_hls.py` | 24/24 |
| `test_frame_ui.py` | 61/61 |
| `test_direct_dl.py` | 87/87 |
| `test_dash_bind.py` | 29/29 (inklusive `few` und `fewpre`) |
| `test_helper.py` | 18/18 |
| `s3d_dash_page_e2e.py` | 10/10 |
| `s3d_dash_page_redirect_e2e.py` | 17/17 |
| `test_dash_msg.py` | 20/23 – Altbefund, unverändert (9.2) |
| `test_dash_dl.py` | SyntaxError – Altbefund, unverändert (9.2) |

**Auditprüfer aus `fee02fc` (unverändert):** `x_bridge_audit.js` 14/14, `x_audit_ext.py` 12/12.

**Node (`tests/*_check.js`, inklusive `channel_*`; seriell wegen fester Ports):** 42 Programme, alle exit 0. Darunter:
- `dash_fresh_check` 24/24, `dash_epoch_b3_check` 15/15, `dash_epoch_check` 13/13
- `dash_bind_check` 32/32, `type_probe_bridge_check` 55/55
- `channel_mutation_check` 53 Mutanten, `dash_unit_check` 104/104, `download_unit_check` 143/143
- `confidential_names_check` PASS (1340 Dateien)

**Rotnachweise an der Basis `f6a0d75` mit den finalen Prüfdateien** (Positivkontrollen jeweils grün):

| Prüfer | Ergebnis an `f6a0d75` | FAIL |
|---|---|---|
| `dash_fresh_check` | 7/24 | – |
| `dash_epoch_b3_check` | 7/15 | – |
| `test_dash_plan_window.py` | 10/28 | – |
| `test_dash_fp.py` | 29/31 | B4-Negativfall PT40S; SubNumber-Fall |
| `test_dash_mpd.py` | 60/61 | Live-MPD |

### 9.2 Altbefunde (getrennt, nicht als PASS)

- `test_dash_msg.py` **20/23 – FAIL**, dieselben drei Diagnosefälle wie an der Basis (Vergleich der Assertionszeilen identisch).
- `test_dash_dl.py` **Abbruch** `SyntaxError: missing ) after argument list` an derselben Stelle wie an der Basis (`player_menu()`; im Python-Literal `\"` vor dem Selektor). Davor 5 Checks, wie an der Basis alle OK. Der SyntaxError wurde **nicht** behoben, weil er für B2 nicht nötig ist: B2 ist vollständig in `dash_fresh_check.js` geprüft.

### 9.3 Geplante Erwartungsänderungen (keine pauschale Änderung positiver Erwartungen)

| Prüfer | Änderung | Grund |
|---|---|---|
| `test_dash_wrong_video.py` „Vorbereiteter Plan“ | `plan 0` statt `1` | B2 prüft schon **vor** `dashplan`. Der Fall „Antwort nach dem Wechsel“ mit gesendetem Plan steht in `dash_fresh_check.js` (1/0). |
| `test_dash_wrong_video.py` Audit-Gegenprobe B3/B4 | kein Kandidat; `keine-treffer`; `E2/none` bzw. `E2/number` | Stücke vor der Grenze bzw. außerhalb des Plans zählen nicht mehr. Die P0-A-Sperre bleibt zusätzlich bestehen. |
| `dash_epoch_check.js` | Grenze = genau `loadstart` statt `loadstart − 500` | B3 |
| `tests/s4a_dash_player_matrix.py` p1 | Wartebedingung: erst prüfen, wenn der Player ≥ 5 Stücke geladen hat. Die Erwartung bleibt unverändert (positiver Kandidat `stueckfolge`). | p1 lädt Init und Stück 1–2 vor dem `loadstart` (Vorladen); diese zählen nicht mehr. Die Folge entsteht aus den danach geladenen Stücken. Ohne die Wartebedingung war das Ergebnis zeitabhängig. |
| `test_dash_bind.py` `few` | Stücke **nach** dem `loadstart`; neuer Fall `fewpre` | Die Seite lud die Stücke vor dem `loadstart`. Sie zählten nur dank Rückdatierung. Das Verhalten ist jetzt in beide Richtungen belegt. |
| `test_dash_dl.py` Testseite | DASH-Stücke nach dem Anhängen der MediaSource | wie ein DASH-Player. Vorher vor dem `loadstart` (nur dank Rückdatierung gezählt). Ergebnis wie an der Basis: 10 Treffer, „Netzfolge passt“. |
| `test_dash_mpd.py` | lädt `src/039` mit | Planfenster wie im Produkt (038 und 039 werden immer zusammen gebaut). |
| `test_dash_mpd.py` Live | nicht prüfbar statt Treffer | Ein Live-MPD hat kein festes Planfenster (fail-closed). |
| `test_dash_fp.py` | `win` im Ergebnis (nur ganze Zahlen); Schreibweisen an Plänen, deren Fenster die Nummer enthält; neuer Negativfall hinter bzw. vor dem Plan; MPD mit vom Helfer abgelehnter Vorlage ohne Planfenster nicht prüfbar | B4 |

### 9.4 Jeder Commitstand

Node-Prüfer an jedem Commitstand (eigener Worktree): `dash_fresh_check` (ab C3) 24/24, `dash_epoch_b3_check` (ab C4) 15/15, `dash_epoch_check` 13/13, `dash_bind_check` 32/32, `dash_diag_check` 32, `dash_download_diag_check` 19/19, `dash_manifest_model_check` 35/35, `dash_message_check` 64/64, `type_probe_bridge_check` 55/55 – alle Stände grün.
Commit 1 (Testintegrität): E-ext 35/35, Typprobe 22/22, MA4-Prüfer 7/7, DNR 5/5, NO-GO 19/19, Node-Brücke 55/55.

### 9.5 Echte Playermatrix (`s4a_dash_player_matrix.py`)

Die Playermatrix lief an Basis und Endstand vollständig (dash.js 4.7.4/5.2.1, Shaka 4.11.7, eigene Player; 108 Checks):

| Stand | Ergebnis | FAIL |
|---|---|---|
| `f6a0d75` | 97/108 | 11, alle umgebungsbedingt (siehe unten) |
| `277ab34` (ohne p1-Wartebedingung) | 94/108 | dieselben 11 plus 3× p1 |

**Die 11 FAIL an der Basis** sind an beiden Ständen identisch:
- „Fixtures und Player vollständig“: Prüfung der Pfadumgebung.
- d6, e1, s1: keine DASH-Ebenen-Zeile, Menü leer – der Player startet in dieser Umgebung nicht wie vorgesehen.

Sie liegen außerhalb von P0-B und sind kein PASS.

**p1 ohne Wartebedingung:** Das Ergebnis war `E2/few` („Erst wenige Stücke“), weil die vor dem `loadstart` vorgeladenen Stücke nicht mehr zählen (B3). Zum Prüfzeitpunkt waren danach noch zu wenige geladen.

**p1 mit Wartebedingung** (gepushter Stand, zwei Läufe je Stand):

| Stand | p1-Checks | Ergebnis |
|---|---|---|
| `f6a0d75` | 8/8 | Treffer 10, längste Folge 5 |
| `001a040` | 8/8 | Treffer 6, längste Folge 3 (ohne die vorgeladenen Stücke) |

An beiden Ständen lautet das Ergebnis „Netzfolge passt (stueckfolge)“, ohne Bindung und ohne Angebot (P0-A).

Einzelläufe am Endstand: a1, d5 und r1 ohne FAIL. Alle übrigen Szenarien sind gegenüber der Basis unverändert.

## 10. Versandgrenzen-Inventur (Bestand, unverändert; nur dokumentiert)

| Grenze | Ort | Befund |
|---|---|---|
| A1 | `channel/channel-service.js` | Kein Tab kann `dashplan`/`dashstart` anfordern (Einträge entfernt, Kommentar P0-A). P0-B ändert daran nichts. |
| A2 | `src/045 selectDashStreams` | Nie `attemptable` |
| Serielle Warteschlange | `channel/channel-downloads.js` `serial()` | Auftragsbefehle laufen nacheinander. |
| Automatischer Neuplan | `channel/channel-downloads.js` 525–539 | Bei `plan_stale` bzw. nicht gesendeter `stale-session` plant `dashSend` mit gespeicherten Planargumenten neu und startet. Das ist unter A1 unerreichbar. Bei einer späteren Öffnung prüft dieser Pfad **keine** Frische im Tab. Das ist P0-C (Absicherung des eigenen Auftrags), hier nicht geändert. |
| Wiederholung nach Sitzungswechsel | `channel/channel-session.js` `IDEMPOTENT_OPS` | Enthält `dashplan`, nicht `dashstart`. |
| Antwortverlust | `src/080 helperDl` | Ausnahme oder fehlende Antwort ergibt `null`. Der Aufrufer meldet „nicht erreichbar“ und startet nichts. |
| SW-Neustart | Kanal | Die Map `plans` geht verloren, ein Start mit alter Kennung ergibt `plan_stale`. |
| Wiederöffnung | – | Es gibt keine Wiederöffnung des DASH-Wegs. Die Absicherung des eigenen Auftrags gegen eine veraltete Tab-Evidenz ist **P0-C** und nicht Teil von P0-B. |

## 11. Funktionsfolgen und Grenzen (fail-closed)

- DASH-Seiten, deren Stücke **vor** dem `loadstart` des Videos angefragt werden, liefern keine Kandidatenevidenz mehr. Echte Player hängen die MediaSource vorher an. Das ist im Kommentar in `src/060` belegt, und die Matrix-Szenarien mit eigenem Player sind unverändert (Abschnitt 9.5).
- Live-MPDs und MPDs, deren Expansion der Helfer ablehnt, haben keine Planfenster. Sie sind „nicht prüfbar“ (keine Bindung, auch keine Kandidatenbindung). Unter P0-A ist ohnehin kein DASH-Download möglich.
- Die Diagnose zeigt Stücke außerhalb des Plans als „Nummer/Zeitleiste abweichend“ (`E2/number`).

## 12. Restbefundliste (nicht in P0-B gezogen)

**Vor Gate 2:**
- **P2-1 TOCTOU** Medientyp zwischen Probe und Abruf – offen, unverändert.
- **P2-2 Cookie-Grenze** anderer Brückenzwecke – offen, unverändert.
- **P3-1** `isTrusted` / Testfassung (geöffnetes Shadow-DOM im Testbau). Die Produktfassung ist jetzt per MA4-Prüfer abgedeckt; der Befund selbst ist offen.
- **P3-3**, **P3-4** – offen, unverändert.
- **DASH-Testaltbefunde:** `test_dash_msg.py` 20/23, `test_dash_dl.py` SyntaxError.

**Vor Firefox:** **P3-2** – offen, unverändert.

**Weitere Produktentscheidungen:**
- Live-DASH ohne Planfenster
- Seiten mit Stückabrufen vor dem `loadstart`
- automatischer Neuplan im Kanal bei späterer Öffnung (P0-C)
- Freigabebeweis am Element (P0-C)

P0-B berührt oder verschärft keinen dieser offenen Sicherheitsbefunde. `chrome/background.js`, der Kanal und der Helper sind unverändert. Es gibt keinen Anlass für einen STOP vor Abschluss.

## 13. Reproduktion

```
# Bau ungepackter Fassungen (kein ZIP, kein dist/)
node tests/build_unpacked.js <out-test> test ; node tests/build_unpacked.js <out-prod> prod
# Node
node tests/dash_fresh_check.js ; node tests/dash_epoch_b3_check.js ; node tests/dash_epoch_check.js ; node tests/type_probe_bridge_check.js chrome/background.js
# Chromium-Komponenten
cd tests && xvfb-run -a python3 test_dash_plan_window.py   # ebenso test_dash_mpd.py, test_dash_fp.py, test_dash_wrong_video.py, …
# Erweiterung
cd tests && KADRI_EXT=<out-test> HELPER_HOST_DIR=<harness> xvfb-run -a python3 test_dash_bind.py
cd tests && KADRI_PROD_EXT=<out-prod> HELPER_HOST_DIR=<harness> xvfb-run -a python3 test_p0a_auth_prod_ext.py
# Mutationen (AUDIT_DIR mit harness/ und auditchecks/ aus fee02fc)
AUDIT_DIR=<dir> P0B_END=eeffc3a python3 tests/p0b_mutation_check.py ALL
```

## 14. STOP

Dieser Bericht ist eine Entwicklerdarstellung und keine unabhängige Abnahme. Kein P0-C, kein P1, kein Gate-2-GO, kein Merge, kein Release. Push ausschließlich `fix/p0b-dash-evidence` ohne Force-Push, danach Verifikation per frischem Klon.
