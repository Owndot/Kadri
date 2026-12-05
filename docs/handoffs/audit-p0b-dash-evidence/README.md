# Auditprüfer P0-B (DASH-Evidenz) – Reproduktion

Begleitet `docs/handoffs/INDEPENDENT-REVIEW-P0B-DASH-EVIDENCE.md`. Die Prüfer stehen nur hier; Produktcode und reguläre Tests im Repository sind unverändert. Prüfsummen aller Dateien stehen in `SHA256SUMS`.

## Voraussetzungen

**Werkzeuge:**
- Chrome for Testing 158 (Playwright-Chromium);
- Node 22;
- Python 3 mit Playwright;
- `xvfb-run`;
- ffmpeg (für die B1-Fixtures);
- Java 17+ (Helper-Harness und `HelperWin.java`).

**Arbeitsverzeichnis `AUDIT_DIR`** enthält:
- `harness/`: Desktop-Helper-Harness am Pin `6e553fcb82b437ce0be487233dd35f41958bade6`, aufgebaut wie im Vor-Audit `fee02fc`;
- `ext/<name>-test` und `ext/<name>-prod`: ungepackte Bauten über `node tests/build_unpacked.js <ziel> test|prod`;
- Worktrees `end` (`085c79d`) und `basex` (`f6a0d75` mit den 28 finalen Testdateien des Endstands);
- `s4afx/` und `players/` für die Playermatrix (dash.js 4.7.4/5.2.1 und Shaka 4.11.7 per `npm pack`, SHA-256 im Bericht §2).

Die Skripte in `tools/` erwarten `AUDIT_DIR` als Umgebungsvariable. `tools/ns.sh` führt einen Befehl in einem eigenen Netz-Namespace aus, in dem nur Loopback aktiv ist (`unshare -n` und `lo_up.py`). Dadurch kollidieren feste Testports nicht, und es gibt keine Außenverbindung.

## Eigene Prüfer (`auditchecks/`)

| Datei | Zweck | Aufruf |
|---|---|---|
| `x_b1_e2e.py` | B1-E2E: A spielt MP4/Blob/MSE, B wird vorgeladen; Varianten mp4, blob, paused2, shared, compete, drm, pos. Prüft unabhängige Testwahrheit (Fortschritt, Frames, Farbe), SW-Operationen, Helper-Abrufe, Jobs, Dateien, Journal, beide Menüs und die anonyme Diagnose | `cd <wt>/tests && KADRI_EXT=… HELPER_HOST_DIR=… tools/ns.sh xvfb-run -a python3 -u x_b1_e2e.py <fixtures> [varianten]` |
| `make_b1_fixtures.sh` | erzeugt die B1-Fixtures A (rot, MP4), B/C (blau/grün, fMP4-DASH) mit ffmpeg | `make_b1_fixtures.sh <ziel>` |
| `x_b2_async.js` | B2: eigene vm-Welt mit den echten Abschnitten aus `src/105`/`src/180`. Komparator K1–K10, Abläufe W1–W10, Relais F1–F3, Player P1–P5 mit Zählern dashplan/dashstart | `node x_b2_async.js <wt>` |
| `x_b3_epoch.py` | B3 im echten Browser mit echter MSE: Rückdatierung, verspätete Antworten, Positivkontrolle, Wiederverwendung, synthetische Ereignisse, gefälschtes `kadri-ls`, Uhrensprung, Uhrenversatz | `xvfb-run -a python3 -u x_b3_epoch.py <wt> <fixtures>` |
| `x_b4_planwin.py` + `java/HelperWin.java` + `b4mpd/*.mpd` | B4: Referenzrechnung der Planadressen mit dem gepinnten Helper gegen Kadris Index (REF/SOUND/COMPL) | `xvfb-run -a python3 -u x_b4_planwin.py <wt> <harness-dir> <java-dir> <mpd-dir>` (Helper-Klassen am Pin im Harness) |
| `x_own_mutations.py` | 8 eigene Mutationen (OM1–OM6, OM2b, OM3b) mit Wegwerf-Worktrees, Aktivierungsnachweis, Kontrolle und Aufräumnachweis | `AUDIT_DIR=… python3 x_own_mutations.py <repo> <commit> CTRL\|<ID>\|ALL` |
| `x_mut_eval.py` | Auswertung der eigenen Mutationen nach Zusicherungsnamen (OK in Kontrolle → FAIL im Mutanten) | `python3 x_mut_eval.py $AUDIT_DIR/logs/omut` |
| `x_devmut_eval.py` | Auswertung der 30 Entwicklermutationen gegen die unmutierte Kontrolle der eigenen Regression | `python3 x_devmut_eval.py $AUDIT_DIR` |

## Werkzeuge (`tools/`)

| Datei | Zweck |
|---|---|
| `ns.sh`, `lo_up.py` | Netz-Namespace mit Loopback |
| `regress.sh`, `regress-all.sh`, `suite.sh`, `nodeall2.sh` | Vollregression (Komponenten, Erweiterung, Produktfassung, Auditprüfer `fee02fc`, Node) am Endstand und an basex |
| `devmut_browser.sh` | Entwicklermutationen mit Browserprüfern, je Mutation im eigenen Netz-Namespace |
| `ownmut.sh`, `b1runs.sh`, `b1rerun.sh` | Startskripte der eigenen Läufe |
| `matrix.sh` | Playermatrix allein: je Stand einmal vollständig, danach p1 viermal zusätzlich |

## Prüfer des Vor-Audits (`vor-audit-fee02fc/`)

Die Dateien sind **unverändert** aus `fee02fc:docs/handoffs/audit-p0a-nogo-recheck/` übernommen (SHA identisch): `x_bridge_audit.js`, `x_audit_ext.py`, `mutate.py`, `buildext.js`, `master.sh`, `nodeall.sh`, `run.sh`, `suite.sh`.

## Ergebnisse (`ergebnisse/`)

Kompakte Ergebniszusammenfassungen der Läufe (JSON und Text): Auswertungen der Mutationen, Regressionsübersichten und Matrixübersicht. Die vollständigen Protokolle wurden nicht eingecheckt; der Bericht nennt die maßgeblichen Zeilen.
