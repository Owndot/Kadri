# Kadri · H1 integrierte Härtung (A2-1, A2-3, A2-4)

**Entwicklungsstand zur unabhängigen Abnahme. Keine Freigabe.** Gates 2–4, H2, H3, P0-C, P1 bleiben gesperrt bzw. offen;
Firefox, IPv6, NTLM/Negotiate/Proxy-Authentifizierung und physische Touch-Geräte bleiben gesperrt bzw. offen. Keine
Erweiterung von Berechtigungen, Manifest, Wire-Protokoll, Helper, Schlüsseln oder Signierung.

| Rolle | Commit |
|---|---|
| Ausgangsbasis (Astra: Datenschutz, Lifecycle, Bedienung v2) | `76b121a11981c8d1d7934934893284e2d5e61ae7` (`dev/product-readiness-ui`) |
| Maßgebliches Audit | `eb50d217fb77d02f10e130a70867fba03c77e242` (`audit/p0-hardening-h1-nogo-recheck`), Urteil NO-GO wegen A2-1 |
| Dieser Stand | Branch `dev/h1-integrated-hardening` |

## 1. Befund und Ursache (A2-1, blockierend)

Eine angemeldete Kadri-Anfrage (Cookies **und** gemerkte HTTP-Anmeldung) folgte einer Weiterleitung von
`www.amazonaws.com` zu `evil.s3.amazonaws.com` und sendete dort die Anmeldung des **Ziels**; Status, Endadresse und Körper
gingen an den Aufrufer. Reproduziert vom Audit über die Testbrücke und die echte Produktoberfläche, hier am Ausgangsstand
erneut: Auditprüfer `g1` 18 OK / 16 FAIL (identisch mit dem Audit), `g7` (Produkt-UI) 6/8.

Ursache: **zwei verschiedene Definitionen von „dieselbe Site“** an einer Sicherheitsgrenze.

- Die Freigabe (`sessionAllowed`, `guard`, `credSites`) bestimmt die Site mit der Public Suffix List (`pslBase`).
- Die Durchsetzung im Browser (DNR-Regeln 80/82, `excludedRequestDomains: [site]`) vergleicht per **Domain-Suffix**.

Für jede Site mit eingebetteten öffentlichen Endungen weichen beide ab: `amazonaws.com` umfasst als Suffix auch
`evil.s3.amazonaws.com`, laut PSL eine andere Site. ~~Die gebündelte Liste enthält 842 solcher Sites.~~ *(Korrektur H1-Abschluss: nicht reproduzierbar, zurückgezogen. Reproduzierbar mit `node tools/psl-stats.js`: 155 Sites mit eingebetteten Endungen, 1 168 minimale Teilbäume; siehe `docs/PSL-FREIGABEABHAENGIGKEIT.md`.)* Zusätzlich: Dokumente,
deren Host selbst eine öffentliche Endung ist (`github.io`, `s3.amazonaws.com`), oder Sites mit Regel `*.site` (`sch.uk`):
Dort ist **jede** Unterdomain eine andere Site, was sich mit Domain-Suffixen überhaupt nicht ausdrücken lässt.

## 2. Architekturentscheidung

Verworfen:

- **Weiterleitungen angemeldeter Anfragen ganz verbieten** (`redirect: 'error'`, wie in Firefox): einfach, aber verliert
  erlaubte Weiterleitungen innerhalb derselben Site (`www.A → cdn.A`), die das bisherige Produkt bewusst unterstützt.
- **Weiterleitungen selbst folgen** (`redirect: 'manual'`): Im Service Worker liefert `fetch` dann nur eine opake Antwort
  ohne `Location` – nicht umsetzbar. `webRequest` wäre eine Berechtigungserweiterung (ausgeschlossen).
- **Regex je Platzhalter-Knoten** für exakte Teilbaumsperren: hunderte Alternativen je Site (RE2-Speichergrenze in DNR),
  Abhängigkeit von der kanonischen URL-Form (Port, abschließender Punkt, Anmeldedaten in der URL) – Fehler dort wären
  Unterabdeckung, also Abfluss.

Umgesetzt: **eine Site-Definition, in die Sprache der Durchsetzung übersetzt** – und dort, wo die Übersetzung nicht exakt
möglich ist, fail closed.

1. **`pslBoundary(site)`** (`tools/make-psl.js` → `vendor/psl.js`, derselbe Regelsatz und dieselbe Parse-Stelle wie
   `pslBase`; Listendaten unverändert, SHA-256 `d3e6243b…`). Ergebnis: minimale, sortierte Liste der Teilbäume unter der
   Site, die laut PSL zu anderen Sites gehören (jede Regel `P`, Ausnahme `!E` und Platzhalter-Knoten `Q` aus `*.Q`
   unterhalb der Site). `null`, wenn die Site selbst eine öffentliche Endung ist oder `*.site` existiert.
2. **Regel 85 `BOUND_NESTED`** (block, Priorität 9, nur Kadris eigene Anfragen `OWN()`, nur in der Kopfphase einer
   angemeldeten Anfrage): `requestDomains = pslBoundary(site).nested`. Gesetzt im selben `updateSessionRules`-Schritt wie
   80–84 und mit derselben Kontrolllesung (fehlt sie, kein Abruf). Damit gilt für jeden Host `h`:
   `nicht gesperrt(h) ⇒ pslBase(h) = site` – geprüft über die gesamte Liste (§4).
3. **`inSessionBoundary(site, host)`** – dasselbe Prädikat wie die Regeln, in JavaScript. `sessionAllowed` verlangt es für
   das Ziel (statt nur gleicher `pslBase`). Sites ohne ausdrückbare Grenze erhalten **keine Sitzung**:
   `anon`-Zwecke laufen ohne Cookies und ohne Anmeldung, `refuse`-Zwecke (Diagnose „mit Browsersitzung“, Typprobe) werden
   verweigert. `boundRules()` bricht für eine solche Site ab statt eine undichte Regel zu setzen.
4. **Zweite Linie nach `fetch`:** Liegt die Endadresse einer angemeldeten Antwort außerhalb von Schema oder Sitzungsgrenze,
   erhält der Aufrufer nur den bekannten Fehlertext – weder Status, Köpfe, Adresse noch Inhalt. Diese Prüfung verhindert
   kein Absenden (das tun die Regeln), macht aber ein künftiges Auseinanderlaufen von Browser- und PSL-Semantik zu einem
   Fehler statt zu einem Datenabfluss an den Aufrufer.

Bewusste Übersperrung (kein Abfluss, nur Funktion): Ein Platzhalter-Knoten `Q` (z. B. `compute.amazonaws.com`,
`elb.amazonaws.com`, `us-east-1.rds.amazonaws.com`) gehört laut PSL noch zur Site, liegt aber im gesperrten Teilbaum. Ein
angemeldetes Ziel genau dort läuft anonym; eine Weiterleitung dorthin endet an der Sperre. Gemessen 165 solcher Knoten in
der Liste, alle reine Namensknoten von Cloud-Diensten.

Unverändert erhalten: Regeln 40/51–58/70/80–84, Prioritäten, `OWN()`-Begrenzung, `headerGate`, Bestätigung durch
Kontrolllesen, Abbruch vor `fetch`, Grundstellung nach jeder Anfrage, kein anonymer Wiederholungsversuch, Firefox-Pfad
(`redirect: 'error'` für Sitzungen; dort entsteht A2-1 nicht), Astras Produktänderungen (kein Inhaltsskript geändert).

## 3. Restbefunde des Audits

- **A2-3 (Wächter):** `tools/artifact-guard.js` durchsucht jetzt jede Datei außer bekannten Binärformaten (vorher nur
  `.js/.json/.html/.css`), meldet symbolische Verknüpfungen und Nicht-Dateien, Skriptverweise im Manifest ohne Endung `.js`
  und `importScripts` mit Template-Literal. Auditgrenzfälle `g6`: Ausgangsstand 11/17 erwartet, **4 FAIL** → jetzt 16/17,
  **0 FAIL**; verbleibend nur die dokumentierte Grenze „anders geschriebenes offenes Shadow-DOM“ (Musterscanner).
- **A2-4 (Bauhygiene):** Bausperre `dist/.build-lock` (atomar per `link` mit Inhalt angelegt; ein gleichzeitiger zweiter
  Lauf bricht mit Exit 1 ab, ohne `dist/` anzufassen; Sperre eines beendeten Prozesses wird übernommen). Alte Ausgaben
  werden per `rename` in einen `.build-*`-Ordner verschoben und erst dann gelöscht – kein halb gelöschter Fassungsordner
  mehr. Auditprüfer `g8`: Ausgangsstand **5 FAIL** (Parallelbau meldet Exit 0 bei leerem `dist/`) → **33 OK / 0 FAIL**.
  Ehrliche Grenze: Mehrere Einträge lassen sich nicht in einem Schritt tauschen; ein SIGKILL genau zwischen zwei
  `rename`-Aufrufen (Mikrosekunden) kann eine Teilmenge vollständiger Einträge hinterlassen. Release-CI-Wächter bleibt
  Gate-4-Pflicht.

## 4. Prüfungen (lokal, synthetische Daten)

Umgebung: Chrome for Testing 158.0.8127.88 (wie im Audit), Linux, ungepackte Fassungen, isoliertes Netz (nur Loopback,
`unshare -n`), xvfb, alle Hosts per `--host-resolver-rules` auf 127.0.0.1, selbstsignierte Zertifikate, Zugangsdaten
`kadri:kadri`/`audit:audit`, Cookie-Werte `1`. Protokolliert nur Zählwerte, Host/Schema, Cookie-NAMEN, Authorization ja/nein.

### Neue bzw. erweiterte Prüfer (im Repo)

| Prüfer | Ausgangsstand `76b121a` | Dieser Stand |
|---|---|---|
| `tests/test_h1p_psl_boundary_ext.py` (echter Browser, alle 6 Zwecke, 301/302/303/307/308, Challenge, späte Verletzung, abschließender Punkt, Großschreibung, IDN, Platzhalter, Regel 85 in gehaltener Kopfphase, Dokumente auf öffentlichen Endungen, Grundstellung) | **35/83** | **83/83** |
| `tests/h1p_psl_boundary_check.js` (echter Hintergrundcode, DNR-Suffixmodell, 52 446 Prüfhosts aus jeder PSL-Regel, 20 948 Sites: Dichtheit, Gleichlauf JS↔Regeln, Vollständigkeit, Ausdrückbarkeit; Gegenprobe ohne Regel 85: 5 846 Undichtheiten) | – | **18/18** |
| `tests/h1n_bridge_boundary_check.js` (+51 Fälle A2-1, zweite Linie bei unwirksamer Regel 85, fehlende Bestätigung) | 145/145 | **196/196** |
| `tests/h1p_build_lock_check.py` (Parallelbau 2×/3×, SIGKILL/SIGTERM/SIGINT zu 4 Zeitpunkten, verwaiste/fremde Sperre) | – | **33/33** |

### Unabhängige Auditprüfer aus `eb50d21` (unverändert ausgeführt)

| Prüfer | Ausgangsstand | Dieser Stand | Lesart |
|---|---|---|---|
| `g7_ui_psl_e2e` (Produktoberfläche, echte Mauseingaben) | 6/8 | **8/8** | A2-1 über die Produkt-UI geschlossen |
| `g1_psl_e2e` | 18 OK / 16 FAIL | **30 OK / 4 FAIL** | die 4 FAIL: Dokument auf `github.io` bzw. `s3.amazonaws.com` – dort gibt es jetzt **keine Sitzung**; beide Schritte gemessen **ohne Cookies, ohne Authorization** (anonymer Vertrag). Der Prüfer erwartet Sitzungssemantik (0 Anfragen); Vertragsänderung, kein Abfluss |
| `g1b_target_creds_e2e` (Ziel mit host-only Cookies und gemerkter Basic-Anmeldung) | 9 OK / 27 FAIL | **29 OK / 4 FAIL / 1 INVALID** | Rest ausschließlich „Dokument auf `s3.amazonaws.com`“: Ziel erreicht **ohne Cookies und ohne Authorization**, Ziel antwortet 401, keine Marke beim Aufrufer; Diagnose wird verweigert (INVALID = „erster Schritt fehlt“, gewolltes Verhalten) |
| `g2_5_e2e` (Schema/HSTS, Prioritäten/Kanal/Fremdabrufe, Asynchronität, SW-Neustart, Abbruch nach Versand) | – | **44 OK / 0 FAIL / 0 INVALID** | |
| `g11_direct_psl_e2e` | – | **9/9** | |
| `g6_guard_edges` (A2-3) | 4 FAIL | **0 FAIL** | |
| `g8_build_abort` (A2-4) | 5 FAIL | **0 FAIL** (33 OK) | |

### Mutationen (je Wegwerfkopie, vorab benannte Erwartung)

| ID | Schwächung | Erkannt durch |
|---|---|---|
| P1 | Regel 85 nie gesetzt | Node (Dichtheit 5 846, h1n 11 FAIL) und **Browser 62/83** (Ziel erreicht; die zweite Linie hält Antworten zurück) |
| P2 | Site ohne ausdrückbare Grenze wie „keine Teilbäume“ behandelt | Node (h1p 3, h1n 6 FAIL) |
| P3 | `sessionAllowed` wieder nur `pslBase`-Gleichheit | Node (h1p 4, h1n 7 FAIL) und **Browser 69/83** |
| P4 | zweite Linie nach `fetch` entfernt | Node h1n (3 FAIL „zweite Linie“) – im Browser verdeckt durch Regel 85, erwartet |
| P5 | Platzhalter-Regeln fehlen in `pslBoundary` | Node (Dichtheit 661, h1n 2 FAIL) |
| P6 | `boundRules` bricht für nicht ausdrückbare Site nicht ab | Node h1p (1 FAIL) |

Entwicklermutationen: Die Originaltexte von H1-S1/H1-S1g/M2x/M8x (`tests/h1_mutation_check.py`, gemeinsame Ersetzung `S1`)
zeigen auf die neue Zielprüfung `inSessionBoundary`; gleiche Schwächung, neue Codegestalt. Sechs weitere Originaltexte
(H1-G2, H1-R1, M8, MB2, MA3, MA5) passten bereits am Ausgangsstand nicht mehr – unverändert, nicht Teil dieses Stands.

### Regression (risikobasiert, Browser und Node)

Browsertests: siehe §6. Node: alle `tests/*_check.js` mit
identischen Exitcodes wie am Ausgangsstand (zwei Prüfer verlangen Argumente und laufen mit diesen grün: `guard_check`
23/23, `ff_net_check` 19/19). Firefox-Modell `h1n_bridge_boundary_check firefox/background.js` 20/20.
Bestehende H1-Browserprüfer: `test_h1n_redirect_boundary_ext` **282/282** (IPv6 „nicht gemessen“ ausdrücklich quittiert),
`test_h1n_redirect_ui_ext` **25/25**. Vertraulichkeitswächter `confidential_names_check` grün.

## 5. Verbleibende Risiken (tatsächlich)

1. **PSL-Stand ist Teil der Sicherheitsgrenze.** Kadri schützt gegen die **gebündelte** Liste. Chrome selbst nutzt seine
   eigene (meist neuere) Liste für Cookies; wird eine neue eingebettete Endung veröffentlicht, ist sie bis zur
   Aktualisierung von `vendor/public_suffix_list.dat` für Kadri dieselbe Site. Empfehlung: Listenpflege als Release-Pflicht
   (danach `node tools/make-psl.js` und `tests/h1p_psl_boundary_check.js`).
2. **Funktionsverlust (fail closed):** keine Sitzung für Dokumente direkt auf öffentlichen Endungen und für Sites mit
   `*.site`; Platzhalter-Knoten `Q` nur anonym erreichbar; HSTS-Hochstufung eines http-Sitzungsabrufs scheitert (wie bisher).
3. **Browser-Semantik nur für Chromium 158 gemessen.** Die zweite Linie begrenzt eine Abweichung künftiger Versionen auf
   „gesendet, aber nicht ausgeliefert“ – das Absenden selbst verhindert sie nicht. Abbildung von `requestDomains` auf
   abschließenden Punkt, Großschreibung und IDN in 158 belegt.
4. **Weiterhin offen, unverändert:** Firefox (kein echter Browser), IPv6 (Prüfkernel ohne IPv6), NTLM/Negotiate/Kerberos und
   Proxy-Authentifizierung (kein Harness), physische Touch-Geräte, N-H1-5 Lebenszyklusfälle (BFCache), N-H1-8 Diagnosezweige
   über die Oberfläche, N-H1-9 Mehrfachläufe; H2 und H3 vollständig.
5. **Bauhygiene:** siehe §3 (Mikrosekundenfenster zwischen `rename`-Aufrufen; kein Release-CI-Nachweis).
6. **Nicht ausgeführt:** vollständige Regression aller 73 Browsertests und Mehrfachläufe; Helper-Testsuite; Gerätetests.

## 6. Ausgeführte Browser-Regression

Auswahl nach Risiko: alle Browsertests, die die Brücke, Sitzung, Cookies, DNR-Regeln oder den Helfer-Kanal berühren
(20 von 73). Helper aus Pin `6e553fcb82b437ce0be487233dd35f41958bade6` lokal gebaut (`tests/java/channel/build.sh`).

| Test | Dieser Stand | Ausgangsstand |
|---|---|---|
| `test_h1p_psl_boundary_ext` (neu) | **83/83** (auch am committeten Endstand wiederholt) | 35/83 |
| `test_h1n_redirect_boundary_ext` | 282/282 | – |
| `test_h1n_redirect_ui_ext` | 25/25 | 25/25 |
| `test_h1_cookie_context_ext` | 80/80 | – |
| `test_h1_trusted_tap_ext` | 10/10 | – |
| `test_p0a_auth_dnr_ext` / `_nogo_ext` / `_prod_ext` | 4/4, 19/19, 7/7 | – |
| `test_p0a_auth_type_probe` / `_type_probe_ext` | 22/22, 35/35 | –, 35/35 |
| `test_p0b_m9_header_lifetime_ext` | 27/27 | – |
| `test_abort`, `test_dnr_scope`, `test_scheduling`, `test_worker_restart` | 12/12, 15/15, 10/10, 8/8 | – |
| `test_mp4`, `test_hls`, `test_direct_dl`, `test_dash_dl`, `test_helper` (mit Helper) | 143/143, 24/24, 87/87, 29/29, 18/18 | identisch |
| `test_redirect` | 22/25 | **22/25, dieselben 3 FAIL** – vorbestehend: der Altprüfer sendet kein `anonymous: false` (Vertrag seit N-H1-6) |

Nicht ausgeführt: die übrigen 53 Browsertests (Player-Oberfläche, DASH-Matrizen, Diagnose-UI u. a. – vom Diff nicht
berührt: kein Inhaltsskript, kein `src/`-Teil geändert), Mehrfachläufe, Firefox, Gerätetests.

Artefakte des Endstands (Baumhash über `sha256sum` aller Dateien, sortiert, ohne `_metadata/`), Protokolle und
Gegenproben: [`h1-integrated-hardening/ergebnisse/`](h1-integrated-hardening/ergebnisse/). Die Auditprüfer wurden aus
`eb50d21` unverändert verwendet (`pruefer/run_ns.sh`, isoliertes Netz); sie liegen nicht in diesem Branch.

## 7. Reproduktion

```
node tools/build.js --test --test-firefox
node tests/h1p_psl_boundary_check.js                      # PSL-Eigenschaften, ohne Browser
node tests/h1n_bridge_boundary_check.js chrome/background.js
python3 tests/h1p_build_lock_check.py
KADRI_EXT=$PWD/dist/test python3 tests/test_h1p_psl_boundary_ext.py   # im isolierten Netz (nur Loopback), unter xvfb
```
