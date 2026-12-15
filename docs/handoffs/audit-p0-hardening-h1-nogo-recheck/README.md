# Auditordner: unabhängiges Re-Audit H1-NO-GO (Endstand `8108afd`)

Bericht: `docs/handoffs/INDEPENDENT-REVIEW-P0-HARDENING-H1-NOGO-FIXES.md` – Entscheidung **NO-GO** (Desktop-Chromium),
blockierender Befund A2-1 (Credential-Abfluss über eingebettete öffentliche Endungen der PSL).

## Inhalt

| Pfad | Inhalt |
|---|---|
| `pruefer/` | eigene Prüfer, Fixtures und Skripte dieses Audits (siehe unten) |
| `pruefer/ports/` | Ports der H1-Auditprüfer, selbst mit `tests/h1n_ported/port_audit.py` aus den hashgeprüften Originalen (`caee412`, `fee02fc`) erzeugt, plus unveränderte Hilfsoriginale; Diff gegen die Originale: `ergebnisse/ports-diff-gegen-original.txt` |
| `ergebnisse/` | vollständige Rohresultate einschließlich FAIL/INVALID, Abbrüchen und Wiederholungen |
| `ergebnisse/mut/<ID>/` | eigene Mutationen: `diff.patch`, `build.txt`, `detektor.txt`, `result.json` (CTRL in `mut/CTRL/`) |
| `ergebnisse/devmut-node/<ID>/` | Nachlauf der 98 Entwicklermutanten über Node-Zusicherungen: `diff.patch`, Prüferausgaben, `result.json`; `summary.json` |
| `SHA256SUMS` | Prüfsummen aller Dateien dieses Ordners und des Berichts |

### Eigene Prüfer (`pruefer/`)

| Datei | Zweck |
|---|---|
| `run_ns.sh`, `netns_lo.py` | isolierter Netz-Namespace (nur Loopback, per ioctl hochgefahren), xvfb, Proxy-Variablen entfernt |
| `a2_server.py` | lokale Fixture-Server (http 28080/28081, https 28443/28444, Sniff 28090, Kanal-Attrappe 47899/47811); Server-Gates (`hold`/`/ctl/release`) statt Sleeps; protokolliert nur Schema/Host/Port/Methode, Cookie-Namen, Auth ja/nein |
| `a2_common.py`, `swctl.py` | Browserstart, Testbrücke, Regellesen über eine Erweiterungsseite, Worker-Stopp per `Target.closeTarget` mit Neustartnachweis (Markierung) |
| `psl_nested.js` | unabhängige Ableitung der eingebetteten öffentlichen Endungen aus `vendor/psl.js` |
| `g1_psl_e2e.py`, `g1b_target_creds_e2e.py` | Gegenprobe 1 (PSL gegen DNR-Suffix; Zielanmeldung eines fremden Mandanten) |
| `g2_5_e2e.py` | Gegenproben 2–5 (Schema/HSTS, Prioritäten/Kanal/Fremdabrufe, Asynchronität/SW-Stopp/401, Z4-Abbruch) |
| `g6_guard_edges.js`, `g6b_load_e2e.py` | N-H1-2 Wächter-Grenzfälle und Ladeprüfung in Chromium |
| `g7_ui_psl_e2e.py` | Gegenprobe 6: A2-1 über die echte Produktoberfläche |
| `g8_build_abort.py`, `g8b_abort_detail.py` | N-H1-3 Signalabbruch und Parallelbau (nur in einem Wegwerf-Arbeitsbaum) |
| `g9_devmut_node.py` | Nachlauf der Entwicklermutanten (Texte/Erwartungen aus den Entwicklerdateien gelesen) |
| `g10_stopall_e2e.py` | Nachprüfung `ServiceWorker.stopAllWorkers` (früherer Verdacht widerlegt) |
| `g11_direct_psl_e2e.py` | direkte Anfrage an PSL-fremde Startadresse (Detektor für A2-M8/H1-S1) |
| `a2_mutate.py` | eigene Mutationen A2-M1…M8 und Z4 |
| `phase0.sh`, `phase0_all.sh`, `phase0_ui.sh`, `dev_e2e.sh`, `dev_e2e_dc5ddf7.sh` | Läufe der Original-/Portprüfer und Entwickler-E2E je Stand |
| `dbg_hsts.py`, `dbg_sw.py`, `dbg_sw2.py` | Hilfsskripte aus der Fixture-Entwicklung (nicht urteilsrelevant) |

## Reproduktion

1. Frischer Klon, Arbeitsbäume `wt-end` (`8108afd`), `wt-dc5ddf7`, `wt-e5ec02f` in einem Auditordner `AUD`; dort
   `node tools/build.js --test --test-firefox`. Die Skripte erwarten `AUD/tools` (= `pruefer/`), `AUD/ports`
   (= `pruefer/ports/`), `AUD/logs` (= `ergebnisse/`), `AUD/orig` (Export von `caee412:docs/handoffs/audit-p0-hardening-h1-cookie-context`
   und `fee02fc:…/x_bridge_audit.js` nach `orig/x_bridge_audit.js`), `AUD/certs` (selbstsigniertes Zertifikat,
   Dateien `c.pem`/`k.pem`, z. B. `openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=a2 -days 2 -keyout k.pem -out c.pem`;
   ohne SAN, der Browser läuft mit `--ignore-certificate-errors`; Schlüssel wird nicht veröffentlicht), `AUD/venv` (Python-Playwright 1.58) bzw. `AUD/venv165` (1.65), Prüfvideo per
   `werkzeuge/make_a_mp4.sh` des H1-Audits (SHA `88f0a4bd…`). Shell-Skripte: `export AUD=<Auditordner>`.
2. Browser: Chromium unter `/opt/pw-browsers/chromium` (Chrome for Testing 158.0.8127.88), ungepackt geladen,
   `--host-resolver-rules=MAP * 127.0.0.1`, `--ignore-certificate-errors`, `--no-proxy-server`. Kein Außenverkehr.
3. Beispiel: `A2_EXT=$AUD/wt-end/dist/test A2_CERTS=$AUD/certs $AUD/tools/run_ns.sh "$AUD/venv/bin/python -u $AUD/tools/g1_psl_e2e.py"`.

## Redaktionen

- Der absolute Scratch-Pfad der Prüfumgebung ist in allen Dateien durch `<AUD>` ersetzt; in den Shell-Skripten durch
  `${AUD:?…}`. Sonst keine Änderung an Rohresultaten.
- Nicht veröffentlicht: privater Schlüssel des lokalen Testzertifikats, Python-Umgebungen, Prüfvideo (reproduzierbar, SHA oben),
  Wegwerf-Arbeitsbäume.
- Es wurden keine echten Konten, Websites, Anmeldedaten, Tokens oder Proxy-Geheimnisse verwendet; alle Zugangsdaten sind
  synthetisch und lokal (`audit:audit`, `kadri:kadri`), Cookie-Werte `1`; Protokolle enthalten nur Cookie-Namen und
  Authorization ja/nein.

## Verworfene bzw. wiederholte Läufe (aufbewahrt, nicht gezählt)

- `ergebnisse/g1_psl_e2e-end-lauf1-idn-fixturefehler.txt` – IDN-Location falsch kodiert (Fixture), wiederholt.
- `ergebnisse/g2_5-end-lauf1-abgebrochen.txt`, `…-lauf2-abgebrochen.txt` (+ faulthandler) – Prüferhänger, korrigiert.
- `ergebnisse/g401-end-lauf1-fixturefehler.txt`, `…-lauf2-vorabanmeldung.txt` – Fixtureanpassungen (Chrome sendet Anmeldung vorab).
- `ergebnisse/g2_5-end.txt` enthält 2 INVALID (fehlerhafte Stoppprüfung dieses Prüfers); Neulauf `g4sw-end.txt`, `g401-end.txt`.
- `ergebnisse/g10-stopall-end-lauf1-leerlauf-kontrollfehler.txt` – Kontrolle nach bereits gestopptem Worker; Neulauf `g10-stopall-end.txt`.
- `ergebnisse/g6/g6-end-lauf1-fixturefehler-relativer-symlink.txt` – relative Symlink-Ziele; Neulauf `g6-end.txt`.
- `ergebnisse/mut/A2-M1-lauf1-ohne-protokoll/` – leeres Prüferprotokoll (INVALID); Lauf 2 gezählt.
- `ergebnisse/devmut-node-lauf1-parserfehler/` – eigener Zeilenparser deckte `PASS`-Zeilen nicht ab; abgebrochen, Neulauf mit dem Entwickler-`parse()`.
- `ergebnisse/phase0/lauf1-ohne-mp4/`, `summary-lauf1-ohne-mp4.txt` – UI-Prüfer ohne Prüfvideo gestartet; Neulauf (Lauf 2) in `summary.txt`.
- `ergebnisse/dev/lauf1-browserpfad/` – Entwickler-E2E mit falschem Browserpfad gestartet; Neulauf.
