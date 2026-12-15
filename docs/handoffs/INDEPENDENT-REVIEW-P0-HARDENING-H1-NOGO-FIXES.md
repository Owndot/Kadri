# Unabhängiges Re-Audit der H1-NO-GO-Korrekturen (P0-Härtung H1)

**Rolle:** unabhängige Sicherheitsprüfung, nicht Entwicklung. Kein Produktfix, keine Änderung an Produktcode, regulären Tests,
Helper, Schlüsseln, Signierung, Wire-Protokoll, Browserberechtigungen oder MAIN-World-Instrumentierung. Alle eigenen Prüfer und
Mutanten liefen in Wegwerf-Arbeitsbäumen, im isolierten Netz-Namespace (nur Loopback) und ausschließlich mit synthetischen,
lokalen Fixtures (Zugangsdaten `audit:audit` bzw. `kadri:kadri`, Cookie-Werte `1`). Protokolliert wurden nur Anfragezahlen,
Schema/Host/Port/Methode, Cookie-NAMEN, Authorization/Proxy-Authorization als ja/nein und anonymisierte Ergebnisdaten.

## 0. Entscheidung

| Geltungsbereich | Urteil |
|---|---|
| **Desktop-Chromium (Chrome for Testing 158.0.8127.88, Linux, ungepackt), Produkt- und Testfassung des Endstands `8108afd`** | **NO-GO** |
| Firefox (Desktop und Android) | **gesperrt** – kein echter Firefox in der Prüfumgebung, Node-Modell ist keine Browserabnahme |
| IPv6-Ziele | **gesperrt** – Prüfkernel ohne IPv6 (`[Errno 97]`), nicht messbar |
| NTLM/Negotiate/Kerberos, Proxy-Authentifizierung | **offen / nicht geprüft** – kein sicherer lokaler Harness; getrennter Freigabevorbehalt |
| Physische Touch-Geräte | **offen** – nur emulierte Eingaben (CDP-Maus); Gate-2-Pflicht |
| Gates 2–4, H2, H3, P0-C, P1 | unverändert **gesperrt** bzw. offen; P0-A bleibt vollständig wirksam, P0-B bleibt abgenommen |

**Begründung (blockierend, A2-1):** N-H1-1 ist im echten Browser **nicht** geschlossen. Eine angemeldete Kadri-Anfrage, die auf
einer registrierbaren Domain mit eingebetteten öffentlichen Endungen beginnt (z. B. Seite auf `www.amazonaws.com`), folgt einer
Weiterleitung zu einer **anderen PSL-Site** unter dieser Domain (z. B. `evil.s3.amazonaws.com`, eigene Site laut der gebündelten
PSL) und sendet dort die **Browser-Anmeldung des Ziels** (host-only Cookies und hinterlegte HTTP-Basic-Anmeldung). Status,
Endadresse und Körper der Zielantwort gehen an den Aufrufer zurück. Reproduziert über die Testbrücke für die Zwecke `subtitle`,
`diagnose` und `player-resolve` und **über die echte Produktoberfläche** (geschlossenes Shadow-DOM, echte CDP-Mauseingaben,
„Im Videoplayer öffnen“ → „Untertitel“). Nach Auftrag §8 ist ein Credential-Abfluss **NO-GO**. Ein PASS ist damit auch für den
Teilbereich Desktop-Chromium ausgeschlossen; diese Entscheidung ist **keine** Gate-2-Freigabe und ändert keine bestehende Sperre.

## 1. Identitäten (frischer Klon)

| Rolle | Commit | Baum |
|---|---|---|
| H1-Vergleichsbasis | `e5ec02f8c32ebb83391202638be2ab54d209f9e2` | `df3ea918e78d267594322bcc24db88f428af75d8` |
| H1-NO-GO-Produktbasis | `dc5ddf799fb6cf28dc35cb31f4c8da82510191cc` | `70df8685e874c7751f6a9c6e910ba8bb54fc3239` |
| NO-GO-Audit | `caee4127c3258c24ddc694b12e4158efe86303ad` (Eltern `dc5ddf7`) | `5fe1f89ddb2e7f2584a778202c2478dddabcdbf7` |
| Produktkorrektur abgeschlossen | `222992789f896bd97333e780a05e1c4ee6c060a1` | `11264cdf81adaf8e1bd91c28ff6c9e2c2fa72554` |
| letzter Produkt-/Prüferstand | `ba409b1fb3d9dd74e47fc98340004eba9bf32602` | `74805c7ae41acdeb3b477a150a71c6286030386a` |
| **geprüfte Spitze** (`fix/p0-hardening-h1-nogo`) | **`8108afd866edf2d180d373acc0c4a64568a9bc70`** | `ba72d545a2ff585e41cc24e7f875d3246e6ea488` |
| P0-A/P0-B-Auditrefs | `fee02fcb4614…`, `82ffe8c82985…`, `4d39227d997e…` | siehe `ergebnisse/git-identitaet.txt` |

- **Historie:** `dc5ddf7..8108afd` linear, **9 Commits**, 0 Merges, jeder Commit mit genau einem Elternteil (Liste mit vollen
  IDs, Eltern und Bäumen in `ergebnisse/git-identitaet.txt`). **23 geänderte Pfade** (bestätigt).
- `ba409b1..8108afd`: nur `docs/handoffs/P0-HARDENING-H1-NOGO-FIXES.md` (reine Berichtsdifferenz, bestätigt).
- `2229927..ba409b1`: nur Pfade unter `tests/` (Produktidentität bestätigt).
- Unverändert `dc5ddf7..8108afd`: `chrome/manifest.json` (cmp), gebautes `dist/chrome/manifest.json` (diff leer), `channel/`,
  `vendor/kadri-pairing-poc/`; `tools/build.js` ändert nur die Bauhygiene, nicht `manifestOf`. Helper nicht berührt
  (Pin `6e553fcb82b437ce0be487233dd35f41958bade6` unverändert referenziert, kein Helper-Lauf in diesem Audit).
- Ref-Snapshot (65 Refs) in `ergebnisse/refs-snapshot.txt`; der Zielbranch dieses Audits existierte vorher nicht.

**Builds** (`node tools/build.js --test --test-firefox`, Baumhash = SHA-256 über `sha256sum` aller Dateien, sortiert, ohne den
von Chromium beim Laden angelegten Ordner `_metadata/`):

| Stand | test | chrome | firefox | test-firefox |
|---|---|---|---|---|
| Endstand `8108afd` | **`114c6bb2c87b7467`**`b69bca37d1ce263505c6382e05fe1afd2b0b3fdbd9e1559d` | **`0d8ef2cdabe7c4ae`**`cd36e5e3a461b73f4a5339c2707760f969fd9f0248ec3df0` | `661694e9…` | `a3db14e2…` |
| `dc5ddf7` | `413f296a…` | `eaaaa73d…` | `94cf0732…` | `bf961f8e…` |
| `e5ec02f` | `02e4b01f…` | `d8039cba…` | `fb51beeb…` | `c93ca413…` |

- Die Entwickler-Präfixe `114c6bb2c87b7467` (Test) und `0d8ef2cdabe7c4ae` (Chrome) stimmen überein.
- ZIPs Endstand: chrome `e6d55533…`, firefox `e0468c9f…`. ZIPs sind über Checkouts nicht bytegleich (Dateizeiten), die Bäume
  schon (`e5ec02f` und `f27f257` liefern identische Bäume, verschiedene ZIPs) – Information, kein Befund.
- `dist/test/background.js` ist byte-identisch mit `dist/chrome/background.js`; Test- und Produktfassung unterscheiden sich nur in
  `content.js`. Nach allen Browserläufen sind die geladenen Artefakte ohne `_metadata/` unverändert
  (`ergebnisse/artefakt-identitaet-nach-laeufen.txt`). Alle Endabnahmeaussagen stammen von diesem identischen Baum.
- Gebündelte PSL: `vendor/psl.js` SHA-256 `ab3f39f8929ad1c2af90400c1b1af47a58b324a563b4da80ea206949f44f5bce`
  (erzeugt aus `public_suffix_list.dat` SHA-256 `d3e6243b…`).

## 2. Phase 0 – Rotnachweis und Prüferintegrität

- Audit-SHA256SUMS aus `caee412` (`docs/handoffs/audit-p0-hardening-h1-cookie-context/SHA256SUMS`, Datei-SHA `37fd7070…`):
  **397/397 OK**, Originale unverändert exportiert. `x_bridge_audit.js` aus `fee02fc` (SHA `bd40cd3b…`) stimmt mit dem
  Eintrag in `82ffe8c` überein.
- Ports wurden **selbst** mit `tests/h1n_ported/port_audit.py` aus den hashgeprüften Originalen erzeugt; der vollständige Diff
  Original→Port liegt in `ergebnisse/ports-diff-gegen-original.txt`. Alle geänderten Zusicherungen wurden einzeln gelesen:
  - Weiterleitungsfälle verlangen jetzt **0 Anfragen nach dem ersten Schritt UND einen echten Produktfehler ohne Status**; die
    Prüfer-Zeitgrenze („keine Antwort …“) ist ausdrücklich ausgeschlossen (kein Timeout als PASS). Erster Schritt mit Cookies bleibt
    Positivkontrolle; Erreichbarkeit der Ziele bleibt über die Seed-/Navigationskontrollen belegt.
  - `a_bridge_probe`/`x_bridge_audit`: nur Senderverträge ergänzt (`anonymous: false` als Standard, `documentId`); alle
    expliziten Einzelfälle, auch Negativfälle, überschreiben den Standard weiter (`Object.assign`) – kein Sicherheitsnegativ
    weggefiltert.
  - `z_own_mutations.py`: Mutationstexte auf die neue Codegestalt umgestellt (Z3/Z5/Z12), siehe §6.

| Prüfer (Original, unverändert) | `dc5ddf7` | `e5ec02f` | Endstand | Bewertung |
|---|---|---|---|---|
| `a_auth_redirect_e2e` | **5/7** | 5/7 | 5/5 + **2 INVALID** | Original erwartet 2 Schritte; Endstand sendet nur 1 → INVALID, **nicht grün umgedeutet** |
| `a_auth_redirect_ui_e2e` (Produktfassung) | **3/5** | 3/5 | 1/1 + **2 INVALID** | wie oben |
| `a_hops_e2e` | 35/35 | 32/35 | 24/24 + **5 INVALID** | INVALID = Schrittzahl 1 statt 2/3 |
| `a_hops_e2e` mit B-Cookies | **36/40** | **33/40** | 25/29 + **5 INVALID**, **4 FAIL** | die 4 FAIL sind „Schritt über B ohne B-Cookies“ bei 0 Schritten (leere Menge) – Vertragsänderung, durch Port belegt |
| `a_auth_reference_e2e` | 1/1 | 1/1 | 1/1 | Anmeldecache und Erreichbarkeit wirksam |
| `a_swstop_e2e` | 6/6 | 6/6 | 6/6 | |
| `a_prod_ui_e2e` | 11/11 | 9/11 | 11/11 | |
| `a_tap_synth_e2e` | 5/5 | 2/5 | 5/5 | |
| `a_guard_edges` | 19/20 (FAIL „content.js leer“) | Absturz | 20/20 | |
| `a_bridge_probe` Chrome | 97/97 | 20/97 | **90/97** | 7 FAIL, Ursache einzeln geprüft: alle Positivfälle ohne Feld `anonymous` (N-H1-6) – Positiv subtitle, Diagnose C, Trennung während DNR-Installation, Nebenläufigkeit, Regel 81, http-Dokument, DNR-Fehler |
| `a_bridge_probe` Firefox | 2/2 | 0/2 | 2/2 | |
| `x_bridge_audit` (P0-A) | 14/14 | – | **10/14** | 4 FAIL: B2j, B4 Wörterbuch, B4 gleichzeitig, B5 – Probe ohne `anonymous`/`documentId` (N-H1-5/6) |

| Port | `dc5ddf7` | Endstand | Bewertung |
|---|---|---|---|
| `a_auth_redirect_e2e` | **5/7** (K1, K2 FAIL: zweiter Schritt gesendet) | 7/7 | Rotnachweis |
| `a_auth_redirect_ui_e2e` | **3/5** | 5/5 | Rotnachweis |
| `a_hops_e2e` | 24/29 + 5 INVALID (5 FAIL h1/h3/h5/h6/h7) | 34/34 | Rotnachweis |
| `a_hops_e2e` mit B-Cookies | 25/34 + 5 INVALID (9 FAIL) | 39/39 | Rotnachweis |
| `a_bridge_probe` Chrome/Firefox | 97/97, 2/2 | 97/97, 2/2 | **neutral**, kein Rotnachweis |
| `x_bridge_audit` | 14/14 | 14/14 | **neutral**, kein Rotnachweis |

Neue Entwicklerprüfer gegen `dc5ddf7` bzw. Endstand (selbst ausgeführt, Referenzen exakt reproduziert):
`test_h1n_redirect_boundary_ext` **185/282 → 282/282** (IPv6 jeweils „NICHT GEMESSEN“, ausdrücklich quittiert),
`test_h1n_redirect_ui_ext` **21/25 → 25/25**, `h1n_bridge_boundary_check` Chrome **69/141 → 145/145**, Firefox-Modell
**4/20 → 20/20**, `h1n_guard_build_check` **12/28 → 28/28**.

Abweichungen und Wiederholungen (alle aufbewahrt): Phase-0-UI-Prüfer liefen zuerst ohne Prüfvideo ab (Startabbruch,
`ergebnisse/phase0/lauf1-ohne-mp4/`); wiederholt mit dem per `make_a_mp4.sh` erzeugten Video (SHA `88f0a4bd…`, identisch mit dem
Original-Auditlauf). Entwickler-E2E zuerst mit falschem Browserpfad (Startabbruch, `ergebnisse/dev/lauf1-browserpfad/`).

## 3. N-H1-1 – Netzwerkgrenze im echten Browser

### 3.1 Implementierung (gelesen)

`stripUpdate` setzt in der Kopfphase einer Sitzung: Regel 80 (Cookie/Authorization/Proxy-Authorization entfernen, Priorität 30,
`excludedRequestDomains` = Sitzungs-Site), 81 (http-Schritte derselben Site, 31), **82** (Block, Priorität 9,
`excludedRequestDomains: [site]`), **83/84** (Block, Priorität 9, `regexFilter ^http://` bzw. `^https://` mit
`requestDomains: [site]`), jeweils auf `OWN()` (Tab −1, Initiator = Erweiterung) begrenzt; danach Kontrolllesen und kanonischer
Vergleich. Kanal-Allow 40 (Priorität 10) und private Exact-Freigabe (20) liegen über den Sperrregeln.

**Ursache A2-1:** Die Site wird mit der PSL bestimmt (`pslBase`), die DNR-Bedingungen `requestDomains`/`excludedRequestDomains`
vergleichen aber per **Domain-Suffix**. Für `site = amazonaws.com` ist `evil.s3.amazonaws.com` damit zugleich von 82 (Block)
**und** 80 (Strip) ausgenommen, obwohl es laut PSL eine eigene Site ist. Die gebündelte PSL enthält **1192** solcher
eingebetteten öffentlichen Endungen unter **155** registrierbaren Domains (u. a. `amazonaws.com`, `fastly.net`, `hedmark.no`,
`bubble.io`, mehrere norwegische Bezirks-Domains; unabhängig abgeleitet, `pruefer/psl_nested.js`,
`ergebnisse/psl_nested-end.txt`). Der Entwicklerprüfer testet PSL nur mit `x.github.io → y.github.io` (dort ist die Grenze
eine öffentliche Endung **oberhalb** der Site und greift) und bildet `requestDomains` im Node-Modell nach – das deckt den
eingebetteten Fall nicht ab.

### 3.2 Gegenprobe 1 – PSL gegen DNR-Suffix (echter Browser)

`pruefer/g1_psl_e2e.py` (Testbrücke, angemeldete `subtitle`-Anfrage, Erwartung aus `pslBase`, gemessen beim Zielserver):

| Fall | Endstand | `dc5ddf7` |
|---|---|---|
| fremde Site `kadri-b`, abschließender Punkt, Großschreibung, IDN/Punycode, `*.ck`/`!www.ck`, `!city.kawasaki.jp`, Positivkontrollen gleicher Site | OK | großteils FAIL |
| `www.amazonaws.com → evil.s3.amazonaws.com` | **FAIL** (Ziel erreicht, Marke/Status an Aufrufer) | FAIL |
| `→ x.execute-api.us-east-1.amazonaws.com` | **FAIL** | FAIL |
| `→ a.b.compute.amazonaws.com` (Wildcard) | **FAIL** | FAIL |
| `www.fastly.net → x.global.ssl.fastly.net` | **FAIL** | FAIL |
| `www.hedmark.no → x.os.hedmark.no` | **FAIL** | FAIL |
| `www.bubble.io → x.cdn.bubble.io` | **FAIL** | FAIL |
| Dokument auf `s3.amazonaws.com` → Bucket; Dokument auf `github.io` → `x.github.io` | **FAIL** | FAIL |
| **Summe** | **18 OK / 16 FAIL / 0 INVALID** | 6 OK / 28 FAIL |

`pruefer/g1b_target_creds_e2e.py` (Ziel = fremder Mandant mit eigenen host-only Cookies **und** im Browser hinterlegter
Basic-Anmeldung; Navigationskontrolle belegt, dass der Browser sie sendet): Endstand **9 OK / 27 FAIL** – für
`s3.amazonaws.com`, `global.ssl.fastly.net` und „Dokument auf `s3.amazonaws.com` (Pfad-Bucket)“ kommen bei **allen drei Zwecken
(`subtitle`, `diagnose`, `player-resolve`)** Ziel-Cookies **und** `Authorization` an, der Aufrufer erhält Status 200 und die
Marke. Kontrolle `kadri-b.test`: korrekt gesperrt. `dc5ddf7`: 0 OK / 36 FAIL.

IPv4-Normalisierung (`127.1`) siehe Gegenprobe 3; IPv6 nicht messbar (Kernel ohne IPv6).

### 3.3 Gegenprobe 6 – über die Produktoberfläche

`pruefer/g7_ui_psl_e2e.py` (Harness der Ports `a_hops`/`a_prod_ui`/`a_auth_redirect_ui`, nur Hosts/Cookies umgestellt;
Produktfassung `dist/chrome`, geschlossenes Shadow-DOM, echte CDP-Mauseingaben):

| | Endstand | `dc5ddf7` |
|---|---|---|
| Kontrolle: Anmeldungen hinterlegt, Navigation zu `evil.s3.amazonaws.com` sendet Anmeldung + `tgt_host` | OK | OK |
| K: `audit-a` → fremde Site `cdn.audit-b.test`: erster Schritt mit Sitzungs-Cookies / Ziel nie erreicht | OK / **OK** | OK / FAIL |
| P: `www.amazonaws.com` (Sitzung) → `evil.s3.amazonaws.com`: erster Schritt mit Sitzungs-Cookies | OK | OK |
| P: Ziel nie erreicht, keine Cookies/Anmeldung | **FAIL** – Schritt bei `evil.s3.amazonaws.com` mit Cookie `tgt_host` und `Authorization: ja` | FAIL |
| **Summe** | **6/8** | 4/8 |

Damit ist der Abfluss über den Untertitelweg der echten Produktoberfläche belegt.

**Nicht unabhängig wiederholt** (offen, nicht als geprüft gezählt): „Hier speichern“, Diagnoseroute A/B/C über die Oberfläche,
alle vier `hdlDiagErr`-Zweige und Reset-Fehler über die Oberfläche. Vorhanden sind nur die Entwickler-UI-Prüfung
(U1–U3, 25/25) sowie die Original-Auditprüfer `a_prod_ui` 11/11 und `a_tap_synth` 5/5 am Endstand.

### 3.4 Gegenproben 2–5 (Endstand, `pruefer/g2_5_e2e.py`, Server-Gates statt Sleeps)

`ergebnisse/g2_5-end.txt` **33 OK / 0 FAIL / 2 INVALID** (die 2 INVALID = SW-Stoppfälle mit einer fehlerhaften Stoppprüfung
dieses Prüfers; neu gelaufen in `g4sw-end.txt` **8/8** und `g401-end.txt` **3/3**):

- **G2 Schema/HSTS:** https→http, https→http→https (Rückkehr), http-Dokument→https derselben Site: 0 Anfragen beim Ziel,
  Aufrufer nur Produktfehler. Positivkontrolle http→http anderer Port: erreicht. **HSTS:** ein vom Browser auf https
  hochgestufter Sitzungsabruf eines http-Dokuments sendet **nichts** (fail closed) – dokumentierter **Funktionsverlust**, kein
  Abfluss.
- **G3 Prioritäten/Kanal/Fremdabrufe:** in der Kopfphase stehen 80/81/82/83; Kanal-POST `/p1/ch/hs` erreicht (204), GET,
  anderer Pfad und alter Port 47811 gesperrt; Anfrage eines Webseiten-Tabs unbeeinflusst (eigene Cookies); eigener anonymer
  Abruf eines anderen Tabs wartet im `headerGate` und läuft danach ohne Cookies; private Exact-Freigabe nur für genau die
  Startadresse (Weiterleitung auf denselben Host bzw. anderen Port: 0 Anfragen; `127.1` erweitert nichts); danach Grundstellung.
- **G4 Asynchronität:** verzögerte Weiterleitung zu B 0 Anfragen (82/83 standen während des Wartens); Körperphase in
  Grundstellung mit parallelem Abruf, Antwort vollständig (M9); Kopf-Zeitgrenze → `timeout`, später freigegebene Weiterleitung
  erreicht B nicht; Grundstellung danach.
- **G4-SW (Neustart per Markierung belegt):** alte Anfrage sendet nach Neustart und verzögerter Serverfreigabe **keinen**
  Folgeschritt, auch nicht während ein neuer angemeldeter Abruf von B in seiner Kopfphase steht; alter Aufrufer erhält
  „getrennt“; neuer Abruf normal; Grundstellung. **G4-401:** Positivkontrolle Challenge + Wiederholung; SW-Stopp während
  ausstehender 401 → kein zweiter Versuch.
- **G5 Z4-Abbruch nach Versand:** Abbruch bzw. Tab-Schließen während der Server den erlaubten Folgeschritt derselben Site noch
  zurückhält → Folgeschritt wird **nicht** gesendet, Regeln vor der Freigabe zurückgesetzt, nächster Abruf normal.

### 3.5 Entwicklerprüfer im Browser (Endstand)

`test_h1n_redirect_boundary_ext` **282/282** (Exit 0; IPv6 „NICHT GEMESSEN“), `test_h1n_redirect_ui_ext` **25/25**. Beide sind
grün, obwohl A2-1 besteht – die Fixtures enthalten keine eingebettete öffentliche Endung.

**Zurückgenommener Prüferverdacht:** Ein früherer Lauf dieses Audits deutete darauf hin, dass `ServiceWorker.stopAllWorkers`
(Entwickler-N6) den Erweiterungs-Worker nicht stoppt. Die gezielte Nachprüfung `pruefer/g10_stopall_e2e.py` widerlegt das:
in 6/6 Läufen (3× Leerlauf, 3× mit gehaltener Kopfphase wie N6) ist der Worker danach beendet (kein Ziel, Markierung weg).
Der Verdacht entstand aus einer fehlerhaften Stoppprüfung meines eigenen Prüfers (Lauf aufbewahrt). Hinweis (Information):
N6 selbst weist den Neustart nicht nach; die Eigenschaft ist durch G4-SW unabhängig belegt.

## 4. Befundmatrix N-H1-1 … N-H1-9

| ID | Rot an `dc5ddf7` | Endstand | Urteil |
|---|---|---|---|
| **N-H1-1** Anmeldung an Fremd-Site/anderem Schema | ja (Ports, Entwicklerprüfer, g1/g1b/g7) | Schema, fremde Site, A→B→A, Challenge, SW-Stopp, Abbruch: grün. **Eingebettete öffentliche Endungen: Abfluss (A2-1)** | **NICHT GESCHLOSSEN – blockierend** |
| N-H1-2 Wächter | ja (`a_guard_edges` 19/20, Entwickler 12/28) | leer/Leerraum, kaputtes Manifest, fehlende/leere Verweise, `../`, absolute Pfade: erkannt (eigene Grenzfälle 11/17 wie erwartet, Entwickler 28/28, Original 20/20). Lücken: Inhaltsskript mit Endung `.mjs` wird nicht durchsucht und **von Chromium ausgeführt** (A2-3); Symlink nach außen mit sauberem Inhalt gilt als sauber; Template-Literal in `importScripts`, anders geschriebene Öffnung (dokumentierte Grenze) | geschlossen für den tatsächlichen Bau; Musterscanner, **keine universelle Garantie**; Restbefund A2-3 (niedrig) |
| N-H1-3 Bauhygiene | ja (Entwickler 12/28) | Normalfall, Wächterbefund: sauber. **Signalabbruch (SIGINT/SIGTERM/SIGKILL) in der Bereinigungsphase hinterlässt halb gelöschtes `dist/chrome` (12/30 bzw. 16/30 Dateien) neben alten ZIPs und `dist/firefox`**; nach späteren Signalen bleiben `dist/.build-<pid>`-Reste; **Parallelbau: ein Lauf meldet Exit 0, `dist/` ist leer** (5 von 6 Wiederholungen) | teilweise geschlossen; Restbefund A2-4 (niedrig–mittel, kein Credential-Pfad). Keine SIGKILL-Sicherheit belegt. Release-CI-Wächter bleibt Gate-4-Pflicht |
| N-H1-4 Firefox | ja (Modell 4/20) | Modell 20/20, `a_bridge_probe` Firefox 2/2 | **Plattformsperre unverändert** (kein echter Firefox) |
| N-H1-5 `documentId` | ja (x_bridge Port) | Modell und Port grün; BFCache/Navigation/neues Dokument gleicher Origin **nicht** im Browser geprüft | im Modell geschlossen; Lebenszyklusfälle offen; H2-Grenzen unverändert |
| N-H1-6 Sitzungswunsch | ja (Modell) | Modell 145/145; eigene Mutation A2-M7 (Lockerung) vom Modell erkannt; `a_bridge_probe`-Ursache geprüft | geschlossen (Modell); Browser-Positivfälle in G1–G5 mit explizitem `anonymous:false` |
| N-H1-7 Abbruch/Rückkehr | ja | beide Bedeutungen: Abbruch während Regelinstallation (Modell N5; Browser-Mutation A2-M5 nur im Modell erkennbar) und Wiederaufnahme nach Verlassen der Grenze (G2 https→http→https, Port h5/h6/h7, Entwickler N1) grün – **außer bei eingebetteten öffentlichen Endungen** (dort wird die Grenze gar nicht verlassen, A2-1) | an A2-1 gekoppelt |
| N-H1-8 Diagnosetext | ja | gemessen: „Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt“, „nicht erlaubt: keine Sitzung in diesem Kontext“; die vier `hdlDiagErr`-Zweige über die Oberfläche **nicht unabhängig ausgelöst** | offen (nur Entwicklernachweis) |
| N-H1-9 Tipp-Stabilität | – | `a_tap_synth` 5/5, `a_prod_ui` 11/11; **10×E1/10×Relais je Stand nicht ausgeführt** | offen (nicht unabhängig wiederholt) |

### Restbefunde und Informationen

- **A2-1 (blockierend):** Credential-Abfluss über eingebettete öffentliche Endungen (§3). Entwicklungshinweis ohne
  Implementierung: Die DNR-Suffixsemantik kann die PSL-Site nicht ausdrücken; eine Korrektur muss Ziele unter eingebetteten
  öffentlichen Endungen der Sitzungs-Site ausdrücklich sperren bzw. Schritte einzeln PSL-genau prüfen und braucht eine
  Echtbrowser-Gegenprobe mit Fällen wie in `g1`/`g1b`/`g7`.
- **A2-3 (niedrig):** Wächter durchsucht nur `.js/.json/.html/.css`; ein als Inhaltsskript eingetragenes `.mjs` mit Testbrücke
  meldet „sauber“, Chromium führt es aus (`ergebnisse/g6/`). Symlinktes Verzeichnis nach außen: Chromium lädt es nicht –
  kein Produktbefund (`g6b-lesart.txt`).
- **A2-4 (niedrig–mittel):** Bauhygiene bei Signalen und Parallelbau (§4, `ergebnisse/g8/`). Der Kommentar in `tools/build.js`
  („bleibt weder ein ZIP noch ein Fassungsordner zurück“) gilt nur für normale Fehlerausgänge.
- Information: HSTS-Hochstufung eines http-Sitzungsabrufs → Abruf scheitert (Funktionsverlust, fail closed).
- Information: Chromium legt in ungepackten Erweiterungsordnern `_metadata/` an; Artefakthashes daher ohne diesen Ordner.

## 5. Mutationen

### 5.1 Eigene Mutationen (`pruefer/a2_mutate.py`, Wegwerf-Arbeitsbaum je Mutation, Aktivierung in Quelle und Artefakt, frischer CTRL)

CTRL `8108afd`: g1 18/16 FAIL (A2-1, wie oben – diese Zusicherungen zählen **nicht** als Erkennung), g2 8/0, g4 7/0, g5 6/0,
g11 9/0.

| ID | Schwächung | Diff-SHA-256 | vorab benannte Zusicherung | Ergebnis |
|---|---|---|---|---|
| A2-M1 | Sperrregel 82 fehlt | `93c2bd8d…` (= Entwickler H1N-SITE) | g1 „Kontrolle: fremde Site … 0 Anfragen“ | **erkannt** (Lauf 2; Lauf 1 ohne Prüferprotokoll = INVALID, aufbewahrt) |
| A2-M2 | Sperrregeln 83/84 fehlen | `c7caf8a3…` (= Entwickler H1N-SCHEME) | g2 https→http / http-Dokument→https | **erkannt** |
| A2-M3 | vorzeitiger Reset parallel zum `fetch` | `8e6df92f…` | g4 verzögerte Weiterleitung zu B | **erkannt** |
| Z4 | `fetch` ohne `AbortSignal` | `891dcb00…` | g5 Folgeschritt nach Abbruch/Tab-Schließen nicht gesendet | **erkannt** – ohne Signal wird der Folgeschritt `cdn.kadri-a` **mit Cookies** gesendet, Regeln 81/82/83 bleiben stehen. **Z4 ist nicht redundant** (gegen die Entwicklerbewertung) |
| A2-M5 | Regelinstallation nicht abgewartet/bestätigt | `ba868f31…` | g4 (zwei Zusicherungen) | im Browser **nicht erkannt** (vermutlich wird die DNR-Aktualisierung vor dem Versand wirksam; nicht weiter untersucht); im Entwickler-Node-Modell **erkannt** (2 FAIL, Exit 1) – nur Modellnachweis |
| A2-M6 | `credSites` immer `https:` | `de2cf824…` | g2 http-Dokument→https | **erkannt** |
| A2-M7 | Sitzungswunsch gelockert (`!m.anonymous`) | `647389f9…` | Modell `h1n_bridge_boundary_check` | **erkannt** (10 FAIL, Exit 1) – nur Modell |
| A2-M8 | Entwickler-H1-S1 im Browser (Site-Gleichheit in `sessionAllowed` entfernt) | `add1fa0a…` | g11 direkte Anfrage an `victim.s3.amazonaws.com` / `kadri-b` ohne Anmeldung | **nicht erkannt, begründet redundant**: `guard()` setzt bei PSL-fremder **Startadresse** bereits `anonymous`; gilt nicht für Weiterleitungsziele |

Alle Arbeitsbäume entfernt (`aufgeraeumt: true` je Mutation).

### 5.2 Entwicklermutanten (98) – unabhängiger Nachlauf der Node-Zusicherungen

Eigener Treiber `pruefer/g9_devmut_node.py`: Mutationstexte und vorab benannte Erwartungen werden **gelesen** aus
`tests/h1n_mutation_check.py` (+ eingebundene `h1_`/`p0b_mutation_check.py`, unverändert), angewendet (jede Ersetzung genau 1×)
in einem Wegwerf-Arbeitsbaum, bewertet nur „CTRL OK → Mutant FAIL“ derselben Zusicherung; Zeilenformat der Entwicklerprüfer über
deren `parse()`. CTRL: alle 12 Node-Prüfer grün (z. B. h1nb 145/145, h1ng 28/28, h1ctx 209/209).

| Ergebnis | Anzahl | IDs |
|---|---|---|
| erkannt (Node) | **69** | alle übrigen, darunter alle H1N-* außer H1N-EMPTY, auch H1N-Z4x, H1N-PRESEND, H1N-EMPTYx, M2x/M8x/M10x |
| nicht erkannt (Node), keine Browser-Erwartung | 5 | M8, M10, MA3, H1-S1, H1N-EMPTY (bekannte Überlebende) |
| nicht erkannt (Node), Browser-Erwartung nicht wiederholt | 2 | M2 (`atpe`), P9 (`planhelper`, `mpd`, `fp`) |
| nur Browser-Erwartungen, **nicht wiederholt** | 22 | M1, M7, M9, MB1b, MB3a, MB3b, MA1, MA2, MA4, N6, N7, N8, OM5, OM6, P6, P7a, P7b, P8a, P8b, H1-N1, H1-I1, H1-I2 |

Einzelbewertung der bekannten Überlebenden: **H1-S1** im Browser redundant (A2-M8). **H1N-EMPTY** überlebt, weil die
Leerprüfung im Wächter doppelt vorhanden ist (H1N-EMPTYx erkannt). M2/M8/M10/MA3: Node-Modell erkennt nicht, Browser nicht
wiederholt – offen wie im Entwicklerbericht. P7a/P8b: nur Browser, **nicht** neu bewertet. Die Zählung 90/98 des Entwicklers wird
damit **weder bestätigt noch widerlegt**; bestätigt sind 69 Erkennungen über Node-Zusicherungen.

**Y1–Y9 und Z1–Z13** (P0-A/P0-B-Auditmutanten): außer Z4 (oben, Original-Schwächung) **nicht wiederholt**; Port-Mutationen
Z3/Z5/Z12 nur als Diff geprüft (`ports-diff-gegen-original.txt`: Regel-81-Mutationen auf die neue Codegestalt umgestellt; 81 ist
nicht mehr die eigentliche Sperrgrenze, 82–84 sind es).

## 6. Vollregression und Invarianten

**Nicht ausgeführt** (offen, kein „Vollregression grün“): 32 Komponenten, MP4 143, HLS 24, Produktfassung 7/7, Helper 565,
Kanal-53-Mutanten, Playermatrix 346, p1/r2-Mehrfachläufe, P0-A/P0-B-Altprüfer `x_b1…x_b4`, `y_b3/y_b4`, `test_dash_msg`
(Entwickler: 20/23, dieselben 3 FAIL wie `e5ec02f`, Ursache `bc830c8`, außerhalb H1). Begründung: Das Urteil ist durch den
reproduzierten Abfluss A2-1 bereits NO-GO; die Regression wäre für ein PASS zwingend und bleibt vor jeder weiteren Abnahme
nachzuholen.

Ausgeführt: alle in §2–§5 genannten Prüfer. Keine Änderung an Manifest, Berechtigungen, Kanal oder Helper festgestellt.
**H2** (P2-1 TOCTOU, P3-3 Drosselung, P3-4 Dateibeleg, Wiederöffnen, Doppelabruf, hartes Netzlimit) und **H3** (`bc830c8`,
N-B3-1/2, N-B4-1, N-T-1, R-PERF) bleiben **offen**; nichts davon wird hier als behoben erklärt. A2-1 ist ein neuer
Credential-Abfluss in H1 und wird **nicht** nach H2 verschoben.

## 7. Reproduktion

Siehe `docs/handoffs/audit-p0-hardening-h1-nogo-recheck/README.md`. Kurz: frischer Klon, Arbeitsbäume je Stand,
`node tools/build.js --test --test-firefox`, Prüfer über `pruefer/run_ns.sh` (unshare -n, Loopback, xvfb, Proxy-Variablen
entfernt, `--host-resolver-rules=MAP * 127.0.0.1`, selbstsigniertes Zertifikat, `--ignore-certificate-errors`).

## 8. Abschluss

Endstand `8108afd` für Desktop-Chromium: **NO-GO** (A2-1, Credential-Abfluss über eingebettete öffentliche Endungen, über
Testbrücke und echte Produktoberfläche reproduziert). Firefox, IPv6, NTLM/Negotiate/Proxy-Auth und physische Touch-Geräte
bleiben gesperrt bzw. offen. Gates 2–4 bleiben gesperrt. Kein Produktfix, kein PR, kein Merge, kein Release.
