# Auditordner H1 (P0-Härtung Cookie-/Sitzungskontext) – unabhängige Prüfung

Bericht: `../INDEPENDENT-REVIEW-P0-HARDENING-H1-COOKIE-CONTEXT.md` (Entscheidung **H1-Abnahme: NO-GO**).
Geprüfter Stand `dc5ddf799fb6cf28dc35cb31f4c8da82510191cc` (Basis `e5ec02f8c32ebb83391202638be2ab54d209f9e2`).
Nur synthetische lokale Fixtures; gemessen werden Cookie-**Namen**, Anwesenheit von Authorization, Anfragezahlen.

## Inhalt

| Pfad | Inhalt |
|---|---|
| `pruefer/a_bridge_probe.js` | echter Hintergrundcode (Chrome/Firefox) in eigener vm-Welt, eigener Browser-Nachbau mit steuerbaren Wartestellen: Absender-/Zweck-/Ziel-Negativfälle, Lebensdauer, Regel 80/81, DNR-Fehler, SW-Neustart. `node a_bridge_probe.js <repo> [chrome\|firefox]` |
| `pruefer/a_hops_e2e.py` | echter Chromium + Testfassung: Cookies/Authorization je Weiterleitungsschritt, Nebenläufigkeit, Körperphase, Navigation, SW-Stopp. `AUD_B_COOKIES=1`: zusätzlich Cookies und HTTP-Anmeldung für Site B. `KADRI_EXT=<dist/test>` |
| `pruefer/a_swstop_e2e.py` | SW-Stopp per CDP während der Kopfphase; Regeln ohne Wecken gelesen. `KADRI_EXT=<dist/test>` |
| `pruefer/a_prod_ui_e2e.py` | Produktfassung, nur echte Eingaben (CDP): Laufzeit ohne Testöffnung, P3-1 Tab+Enter/Maus, Untertitel/„Hier speichern“ in Hauptfenster/iframe. `KADRI_EXT=<dist/chrome>` |
| `pruefer/a_tap_synth_e2e.py` | Testfassung: Seitenskript klickt Kadris Knopf direkt (synthetisch) vs. echter Klick. `KADRI_EXT=<dist/test>` |
| `pruefer/a_diag_ui_e2e.py` | Diagnose-UI mit kontrolliertem Helfer-404 (gepinnter Helfer), nativer Dialog JA/NEIN, fremde Hauptseite. `KADRI_EXT=<dist/test> KADRI_TESTS=<repo>/tests HELPER_HOST_DIR=<harness>` |
| `pruefer/a_auth_redirect_e2e.py` | **N-H1-1**: im Browser hinterlegte HTTP-Anmeldung auf Weiterleitungsschritten (https→http, →fremde Site, Positivkontrolle). `KADRI_EXT=<dist/test>` |
| `pruefer/a_auth_redirect_ui_e2e.py` | **N-H1-1 über die Produktoberfläche** (Untertitel, echte Eingaben). `KADRI_EXT=<dist/chrome>` |
| `pruefer/a_auth_reference_e2e.py` | Referenz zu N-H1-1: was eine Webseite ohne Kadri selbst auslöst (fetch/img an B, http aus https). `KADRI_EXT=<dist/test>` |
| `pruefer/a_guard_edges.js` | Artefaktwächter-Grenzfälle und Bauabbruch (Kopien in Temp). `node a_guard_edges.js <repo>` |
| `pruefer/z_own_mutations.py` | eigene Mutationen Z1–Z13 mit den eigenen Prüfern. `python3 z_own_mutations.py <repo> <commit> <ausgabe> CTRL\|<ID>…\|ALL` |
| `werkzeuge/ns.sh` | eigener Netz-Namespace (`unshare -n`, nur `lo`, Proxy-Variablen entfernt) |
| `werkzeuge/e2e.sh`, `suite.sh`, `nodeall2.sh` | Entwicklerprüfer seriell ausführen (suite/nodeall2 aus dem P0-B-Re-Audit übernommen) |
| `werkzeuge/regress-h1.sh`, `regress-base.sh`, `regress-nachlauf.sh` | Vollregression Ende, Vergleichswerte Basis, Nachlauf (x_b1, Wiederholungen E1, Playermatrix) |
| `werkzeuge/make_a_mp4.sh` | erzeugt das Prüfvideo (SHA-256 im Lauf `88f0a4bd…`, reproduziert) |
| `werkzeuge/pack.py` | stellt diesen Ordner zusammen (Redaktion) |
| `werkzeuge/scan.py` | eigene Vertraulichkeitsprüfung (meldet nur Kategorie/Datei/Zeile, nie den Treffer) |
| `ergebnisse/*.txt` | Ergebnisse der eigenen Prüfer (`-end` = `dc5ddf7`, `-base` = Basisprodukt `e5ec02f` mit den Testinterfaces aus `f27f257`), nachgefahrene Entwicklerprüfer (`node-wt-*`, `e2e-*`) |
| `ergebnisse/ueberlebende/` | eigener Brückenprüfer auf den überlebenden Entwicklermutanten M2, M8, M10, H1-S1, MA3 |
| `ergebnisse/regression/` | Vollregression Ende (`end/`), Basisvergleich (`base/`), Nachlauf (`end-nachlauf/`) |
| `mutationen/entwickler/` | 76 Entwicklermutationen: Lane-Protokolle, `orig.txt`, `eval.txt`, `summary-json.txt`, alle Diffs, CTRL-Protokolle |
| `mutationen/y/` | Y1–Y9 (originaler `y_own_mutations.py` des P0-B-Re-Audits), Protokolle und Diffs |
| `mutationen/z/` | Z1–Z13: Lauf 1 (CTRL, Z1–Z9), Lauf 2 (frischer CTRL mit erweitertem Wächterprüfer, Z7 erneut, Z10–Z13); je Mutation Diff, Ergebnis, Prüferprotokolle |

## Ablauf (reproduzierbar)

1. Arbeitsbäume `e5ec02f`, `f27f257`, `dc5ddf7`; je `node tools/build.js --test --test-firefox`.
2. Helfer-Harness: `Owndot/video-assistent-helper` @ `6e553fcb82b437ce0be487233dd35f41958bade6`, `tests/java/channel/build.sh <harness>`.
3. Eigene Prüfer: z. B. `werkzeuge/ns.sh pruefer env KADRI_EXT=<wt>/dist/test xvfb-run -a python3 -u a_auth_redirect_e2e.py`.
4. Entwicklermutationen: `AUDIT_DIR=<dir> H1_END=dc5ddf7… python3 tests/h1_mutation_check.py CTRL`, dann die IDs in drei
   Namespaces, danach `ORIG` und `EVAL` (die Lanes liefen teils parallel zum CTRL; bewertet wird ausschließlich durch `EVAL`
   gegen den vollständigen CTRL).
5. Y1–Y9: Auditpaket `audit-p0b-evidence-nogo-recheck` (4d39227), Prüfsummen geprüft; `y_own_mutations.py <repo> dc5ddf7… ALL`
   mit `PLAYWRIGHT_BROWSERS_PATH` (Zuordnung `chromium_headless_shell-1255` → vorhandene 1243) für `yb4`.
6. Regression: `werkzeuge/regress-h1.sh end <wt-end>` (Umgebung siehe Kopf der Datei), `werkzeuge/regress-base.sh <wt-base>`,
   danach `werkzeuge/regress-nachlauf.sh end <wt-end>`. `S4A_PLAYERS` erwartet den `npm pack`-Aufbau `<player>/package/dist/…`;
   `x_b1_e2e.py` stammt unverändert aus `82ffe8c` (`docs/handoffs/audit-p0b-dash-evidence/auditchecks/`, Blob `f8a5fe1`).

## Redaktion

Container-Pfade → `<S>`, Heimpfad → `<home>` (auch in `werkzeuge/pack.py` selbst; zum erneuten Ausführen `S` anpassen).
Startmeldungen der Java-Laufzeit zu den Proxy-/Optionsvariablen der Ausführungsumgebung sind durch `[redigiert: …]` ersetzt.
Keine Cookie-Werte, Tokens, Proxy-Konfigurationen oder echten Hosts. Die Zugangsdaten sind nur synthetisch: `audit:audit` als
lokale HTTP-Anmeldung im Prüfercode und `user:pw` in nachgebauten URLs ohne Netz. Eigene Prüfung: `werkzeuge/scan.py`
(0 Treffer). Nicht beigelegt (Größe, reproduzierbar): Einzelprotokolle je Entwicklermutant außer CTRL, Fixture-Binärdateien.

`SHA256SUMS` deckt alle Dateien dieses Ordners außer sich selbst ab (`sha256sum -c SHA256SUMS` im Ordner).
