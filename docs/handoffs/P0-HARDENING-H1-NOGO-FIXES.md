# Kadri – H1 NO-GO-Korrekturen: HTTP-Anmeldung, Redirect-Grenze und Testintegrität

**Entwicklerbericht, keine Abnahme.** H1 bleibt **NO-GO bis zum unabhängigen Re-Audit**. P0-B bleibt abgenommen, P0-A
bleibt wirksam. Firefox bleibt gesperrt (kein echter Firefox in dieser Umgebung, nur Node-Simulationen, ausdrücklich so
gekennzeichnet). Gates 2–4 bleiben gesperrt. Kein PR, Merge, Force-Push, Release, Beta, Installationspaket; keine Änderung an
Signierung, Schlüsseln, Helper, Wire-Protokoll oder Browserberechtigungen (`manifest.json` unverändert); keine neue
MAIN-Instrumentierung, keine neuen authentifizierten Abrufzwecke oder Wege. Alle Prüfer arbeiten nur mit lokalen synthetischen
Fixtures im isolierten Netz-Namespace; Ausgaben enthalten nur Anmeldeanwesenheit, Cookie-Namen und Zähler.

## 1. Git-Stände und Identitäten

| Rolle | Stand |
|---|---|
| Produktbasis (veröffentlicht) | `dc5ddf799fb6cf28dc35cb31f4c8da82510191cc` |
| H1-Vergleichsbasis | `e5ec02f8c32ebb83391202638be2ab54d209f9e2` (Produkt identisch mit `f27f257`, H1-Commit 1 = nur Prüfer) |
| Unabhängiges H1-Audit | `caee4127c3258c24ddc694b12e4158efe86303ad` (nicht gemergt; Prüfer unverändert nach Scratch exportiert, alle Dateien gegen `SHA256SUMS` des Auditordners geprüft: OK) |
| P0-A-Re-Audit / P0-B-Re-Audit | `fee02fc` / `4d39227` (Prüfer unverändert, Prüfsummen geprüft) |
| Helper-Pin | `6e553fcb82b437ce0be487233dd35f41958bade6` (unverändert; Helfer-Harness des früheren Laufs) |
| Arbeitsbranch | `fix/p0-hardening-h1-nogo`, direkt von `dc5ddf7` |
| Endstand Produkt und Prüfer | `ba409b1fb3d9dd74e47fc98340004eba9bf32602` (Produktdateien seit `2229927` unverändert: `git diff 2229927 ba409b1 -- src chrome firefox tools channel` leer); der Berichtscommit ändert nur `docs/` |

Toolchain: Node v22.23.5, Python 3.13, Chromium aus `/opt/pw-browsers` mit Playwright 1.58 (Entwicklerprüfer) bzw. 1.65
(Auditprüfer wie im Audit, eigenes venv), Kernel ohne IPv6 (`EAFNOSUPPORT`).

## 2. Phase 0 – unabhängige Gegenbeweise (Auditprüfer unverändert, eigener Netz-Namespace)

Auditprüfer aus `docs/handoffs/audit-p0-hardening-h1-cookie-context/pruefer/` am Auditref, unverändert, Playwright 1.65 wie
im Audit. „Basis“ = `e5ec02f`-Produkt (Worktree `f27f257`). Referenzzahlen des Auftrags in Klammern.

| Prüfer | `dc5ddf7` | Basis `e5ec02f` |
|---|---|---|
| `a_auth_redirect_e2e.py` | **5/7** (5/7), Exit 1 – K1/K2: Zielanmeldung trotz Regel 80/81 gesendet | 5/7, Exit 1 (gleiche FAIL) |
| `a_auth_redirect_ui_e2e.py` | **3/5** (3/5), Exit 1 – U1/U2 Produkt-UI | 3/5, Exit 1 |
| `a_hops_e2e.py` mit B-Cookies + HTTP-Anmeldung | **36/40** (36/40), Exit 1 | 33/40, Exit 1 |
| `a_hops_e2e.py` ohne B-Cookies | 35/35, Exit 0 | 32/35, Exit 1 |
| `a_auth_reference_e2e.py` (Vergleich ohne Kadri) | 1/1 + INFO: Browser hängt die hinterlegte Anmeldung an | 1/1 |
| `a_bridge_probe.js` Chrome / Firefox | **97/97** / 2/2 | 20/97 / 0/2 |
| `a_guard_edges.js` | **19/20** (19/20) + INFO | Abbruch (Wächter existiert dort nicht) |
| `a_swstop_e2e.py` / `a_diag_ui_e2e.py` / `a_prod_ui_e2e.py` / `a_tap_synth_e2e.py` | 6/6 / 11/11 / 11/11 / 5/5 | 6/6 / 11/11 / 9/11 / 2/5 |

Die Zielanmeldung ist wirklich im Browser hinterlegt: `a_auth_reference_e2e.py` zeigt ohne Kadri dieselben Anfragen mit
`Authorization`; die Entwicklerprüfer legen sie zusätzlich je Fall sichtbar an (Basic vorab, Basic nach 401-Challenge, Digest)
und kontrollieren je gesperrtem Ziel, dass der Browser es ohne Kadri erreicht (sonst INVALID).

**Ursache N-H1-1** (bestätigt): Chromium ergänzt eine gemerkte HTTP-Anmeldung (Basic/Digest, auch nach Challenge) **nach**
den DNR-`modifyHeaders`-Regeln. Regel 80/81 entfernt `Authorization` nur, wenn sie zu diesem Zeitpunkt schon im Kopf steht;
die Anmeldung aus dem Cache kommt danach. DNR-Headerentfernung allein ist daher kein Auth-Schutz.

## 3. Architekturentscheidung

**Gewählt: temporäre DNR-Sperrgrenze in der angemeldeten Kopfphase** (Auftrag §4.1, erste Variante), zusätzlich zu allen
bestehenden Schutzregeln, unter dem `headerGate`:

| Regel | Priorität | Aktion | Bedingung (immer `OWN()` = `tabIds [-1]`, `initiatorDomains [runtime.id]`) | Lebensdauer |
|---|---|---|---|---|
| 82 `BOUND` | 9 | block | `excludedRequestDomains: [Site]` – jede andere Site | nur Kopfphase der einen angemeldeten Anfrage |
| 83 `BOUND_HTTP` | 9 | block | `regexFilter ^http://`, `requestDomains: [Site]` – https-Freigabe: http-Schritt derselben Site | dito (nur https-Dokument) |
| 84 `BOUND_HTTPS` | 9 | block | `regexFilter ^https://`, `requestDomains: [Site]` – http-Freigabe: https-Schritt derselben Site | dito (nur http-Dokument) |

Eigenschaften (je gemessen, Abschnitte 5–6):
- Die Regeln werden zusammen mit 80/81 in **einem** `updateSessionRules` gesetzt und danach per `getSessionRules`
  kanonisch verglichen; fehlt eine oder steht eine fremde 81–84 da → Ausnahme, **kein Abruf** (fail-closed). Abbruch,
  Porttrennung, Zeitgrenze und Wartezeit werden **nach** dem Setzen und unmittelbar vor `fetch` erneut geprüft.
- Ein gesperrter Schritt erreicht den Server nicht (0 Anfragen); `fetch` scheitert mit `TypeError`; der Aufrufer erhält nur
  `{t:'error', msg:'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt'}` – weder Kopfzeilen, Inhalt, Endadresse
  noch Status. Kein anonymer zweiter Versuch, kein Weiterlaufen nach dem gesperrten Schritt (A→B→A endet bei B).
- Same-Site-/Same-Scheme-Weiterleitungen (auch Port, Subdomain, 301/302/303/307/308, relativ/protokollrelativ) bleiben
  erhalten – Positivkontrollen mit Sitzung und Anmeldung.
- Browser-Domainmatching = Vertrag: `requestDomains`/`excludedRequestDomains` vergleichen Host-Suffixe; die Freigabe ist die
  registrierbare Domain (PSL, `baseDomain`) – Nachbarn unter einer öffentlichen Endung (`x.github.io` → `y.github.io`) sind
  andere Sites und werden gesperrt (gemessen).
- Netzwerkreichweite unverändert: private Ziele bleiben über 51–58/70 gesperrt (Priorität 5); die bestehende genaue Freigabe
  einer privaten Startadresse (Priorität 20, nur exakt diese Adresse) liegt über der Grenze, gilt aber nur für die Startadresse
  (eine Weiterleitung dorthin ist eine andere Adresse); Referer-Regeln (Priorität 1) ändern nur Kopfzeilen.
- **Helfer-Kanal**: Regel 40 (Priorität 10, `allow`) gilt nur für POST an genau vier Pfade auf `127.0.0.1:47899`. Brückenanfragen
  sind ausschließlich GET/HEAD (`guard`), können Regel 40 also nicht nutzen; Kanal-POSTs laufen während der Kopfphase weiter
  (gemessen), GET/anderer Pfad/alter Port bleiben gesperrt. Keine Loopback-/localhost-Ausnahme, keine neue GET/HEAD-Freigabe.

**Verworfen:**
- *Nur Header entfernen (Stand H1)*: widerlegt (N-H1-1).
- *`redirect: 'manual'` + eigene Weiterleitung*: in MV3 liefert `fetch` nur `opaqueredirect` ohne lesbares `Location`; der
  nächste Schritt ist nicht sicher kontrollierbar, eine Header-Rekonstruktion wäre neue privilegierte Beobachtung.
- *Alle Redirects angemeldeter Anfragen mit `redirect: 'error'`*: sicher, aber unnötiger Funktionsverlust für Same-Site-Ketten
  (CDN-Weiterleitungen derselben Site), da die DNR-Grenze nachweislich selektiv wirkt. **Für Firefox gewählt** (siehe N-H1-4),
  weil dort `onBeforeSendHeaders`/HTTP-Auth nicht empirisch belegt werden kann.
- *Rechteerweiterung* (`webRequest`, `webRequestAuthProvider`): nicht nötig, nicht vorgenommen.

### 3.1 Inventar eigener Abrufpfade (Chrome, Endstand)

| Pfad | Wo | Sitzung möglich | Weiterleitung | Wirkung der Grenze |
|---|---|---|---|---|
| Brücke `kadri-xhr` (Zwecke subtitle, attachment-probe, browser-download, helper-pull, player-resolve, diagnose; GET/HEAD) | `chrome/background.js` (einziger `fetch` dort) | nur Erstkontext + `anonymous: false` (boolesch) + zugelassener Zweck + `documentId` | `follow` | Kopfphase: 82–84 aktiv, Abruf erst nach bestätigter Installation |
| Typprobe `media-type-probe` | dieselbe Brücke, intern `typeProbeRequest` (`anonymous: false`) | dito + echter Tipp, Budget | **`error`** (unverändert) | kein Folgeschritt (auch nicht dieselbe Site) |
| anonyme Abrufe (Zweck leer, fremde Site, iframe, opak, Zweck anon) | dieselbe Brücke | nie (`credentials: 'omit'`) | `follow` | keine Grenze; Regel 80 entfernt Cookies/Authorization; Browser-Anmeldecache: gemessen ohne Authorization (N3) |
| Helfer-Kanal | `channel/channel-service.js` (`fetch` nach `networkPrecondition`) | nein | – | Regel 40 (nur POST, 4 Pfade) über der Grenze |
| Popup/Optionen | keine eigenen Netzabrufe | – | – | – |

`headerGate` serialisiert alle Kopfphasen (Sitzung und anonym), dadurch nutzt kein anderer eigener Abruf eine Ausnahme einer
laufenden Sitzung; in der Körperphase sind 82–84 und die 80-Ausnahme schon entfernt (gemessen N5).

## 4. Sitzungsvertrag (N-H1-1) und Lebensdauer

Ablauf einer angemeldeten Anfrage: Autorisierung (`guard`, `sessionAllowed`, Erstkontext, `documentId`, Zweck) → ggf.
Typprobe-Reservierung → `headerGate.acquire` (Abbruch prüfen) → `netGuard` (Grundstellung bestätigt) → private
Exact-Freigabe → `credSites` setzen, `stripUpdate()` (80/81/82–84 setzen **und** bestätigen) → Referer-Regel → **Abbruch erneut
prüfen** → `fetch` → Kopfzeilen → Reset (`credSites` leeren, `stripUpdate` zurück auf Grundstellung, Gate frei) → Körper.
Fehler in jedem Schritt: Reset **vor** der Fehlermeldung an den Aufrufer; schlägt der Reset fehl, meldet der Aufrufer
„Schutzregeln konnten nicht zurückgesetzt werden“ und `netGuard` stellt beim nächsten Abruf bzw. SW-Start die Grundstellung
her (entfernt 81–84 und Referer-Regeln, prüft das Ergebnis). M9 bleibt erkannt (Mutationen M9/M9b).

SW-Stopp mitten in Weiterleitung bzw. 401: der laufende Schritt zu B erreicht B nicht (0 Anfragen), nach dem Neustart nur
Grundstellung, erste Anfrage danach normal (N6). Verwaiste 80-Ausnahme, 81, 82, 83 beim Neustart (künstlich gesetzt): vor dem
nächsten Abruf entfernt (Node `h1nb` „Neustart mit verwaisten Regeln der Kopfphase“).

## 5. Befunde – Änderung, Rot/Grün

Rot = an `dc5ddf7` mit dem **endgültigen** Prüfer gemessen; Grün = Endstand. Alle Prüfer im eigenen Netz-Namespace.

| Befund | Änderung (Commit) | Prüfer | Rot `dc5ddf7` | Grün |
|---|---|---|---|---|
| **N-H1-1** HTTP-Anmeldung an Fremd-Site/anderem Schema | DNR-Sperrgrenze 82–84 (Abschnitt 3), Abbruch vor `fetch` erneut geprüft, Fehlerpfad Grundstellung zuerst (`9334979`) | `test_h1n_redirect_boundary_ext.py` (N1–N8), `test_h1n_redirect_ui_ext.py` (U1–U3), `h1n_bridge_boundary_check.js` | 185/282, UI 21/25, Brücke 69/141 | 282/282 (IPv6 als „NICHT GEMESSEN“ ausgewiesen, s. 6), UI 25/25, Brücke 145/145 |
| **N-H1-2** Wächter: leeres `content.js`, kaputtes Manifest, fehlende Verweise | `tools/artifact-guard.js` (`2229927`) | `h1n_guard_build_check.js` | 12/28 (zusammen mit N-H1-3) | 28/28 |
| **N-H1-3** Bau hinterlässt bei Abbruch Fassungen/ZIP | `build.js` Staging + Veröffentlichung erst nach Wächter; `tests/build_unpacked.js` (`2229927`) | dito | (s. o.) | 28/28 |
| **N-H1-4** Firefox: Zweck fehlte, Diagnose C lief anonym als „Sitzung“ | `firefox/prelude.js` Zweck (feste Liste), Firefox-Hintergrund lehnt refuse-Zwecke ohne Sitzung ab; angemeldete Anfrage `redirect:'error'` (`dcd4b23`, `9334979`) | `h1n_bridge_boundary_check.js` (Firefox-Modell) | 4/20 | 20/20 – **nur Node-Modell, kein echter Firefox** |
| **N-H1-5** fehlende `documentId` ⇒ Sitzung | Sitzung nur mit nicht leerer `sender.documentId` (`dcd4b23`) | dito + portiertes `x_bridge_audit.js` | in 69/141 enthalten | OK |
| **N-H1-6** fehlender/nicht boolescher Sitzungswunsch ⇒ Sitzung | Sitzung nur bei `anonymous === false`; refuse-Zwecke ohne klaren Wunsch: keine Anfrage („Sitzungswunsch unklar“); Typprobe setzt `anonymous:false` fest (`dcd4b23`) | dito; Original `a_bridge_probe.js` | in 69/141 enthalten | OK; Original am Fix 90/97 (7 FAIL = alte Annahme „Feld fehlt ⇒ Sitzung“, portiert 97/97) |
| **N-H1-7** Abbruch/Zeitgrenze zwischen Regelinstallation und `fetch` | zweite Abbruchprüfung nach `stripUpdate`, Wartezeit unter dem Gate (`9334979`) | N5 Zeitgrenze/Porttrennung, Brücke „Porttrennung beim Setzen …“ | FAIL | OK |
| **N-H1-8** Diagnosetext irreführend | `src/080` `hdlDiagErr`: Kontextverweigerung „nicht zulässig“, Netzschutz nur für echte Netzsperren, gesperrte Weiterleitung benannt, nie mit Adresse (`dcd4b23`) | Brücke (Texte), N4 Diagnose C | FAIL | OK; **ungeprüfte UI-Zweige** siehe 11 |
| **N-H1-9** Tipp-Stabilität, INVALID/FAIL-Trennung | `tests/common.py` `trusted_tap` (Zustellnachweis), E1/Relais (`e040be7`) | Mehrfachläufe Abschnitt 8 | – | Abschnitt 8 |

Zusätzlich behobene Prüferprobleme (eigene Prüfer, `77b49a0`): (a) h1ck-Weiterleitungsfälle an N-H1-1 portiert (Abschnitt 7);
(b) die Zeitgrenze der Prüferbrücke („keine Antwort“) zählte als „Fehler ohne Status“ – jetzt nie (Verschärfung);
(c) N6 las die Regeln nach SW-Neustart über einen veralteten Worker (Absturz) – jetzt alle Worker bzw. `popup.html`,
sonst INVALID; danach 3/3 Läufe 7/7.

## 6. Netzmatrix (Echtbrowser, Endstand)

Jeder Sperrfall: Erreichbarkeitskontrolle per Navigation desselben Browsers (sonst INVALID); Anmeldung vor jedem Fall frisch
hinterlegt und kontrolliert (Navigation ohne Zugangsdaten in der Adresse sendet `Authorization`); gemessen beim Server je
Schritt (Anzahl, Methode, Cookie-Namen, Authorization/Proxy-Authorization ja/nein).

| | Fall | Ergebnis |
|---|---|---|
| N1 | Ketten https A→B, A→http A, A→A→B, A→B→A, Basic vorab / nach 401 / Digest, 301/302/303/307/308, relativ, protokollrelativ, Großschreibung, Prozentkodierung, Zugangsdaten in der Adresse, anderer Port, IP 127.0.0.1, localhost, http-Dokument (http A→https A, →http B), PSL-Nachbar `x.github.io→y.github.io` | gesperrter Schritt 0 Anfragen, Aufrufer nur Fehler; Positivkontrollen (dieselbe Site/Schema, Subdomain, Port, `x.github.io→x.github.io`) mit Sitzung und Anmeldung |
| N1 | IPv6 `[::1]` | **nicht gemessen** (Kernel ohne IPv6): ohne `H1N_ACCEPT_NO_IPV6=1` INVALID; mit der Variable als „NICHT GEMESSEN“ ausgegeben, nie als PASS gezählt |
| N2 | alle Sitzungszwecke (subtitle, attachment-probe, browser-download, helper-pull, player-resolve, diagnose C) | wie N1; Typprobe: `redirect:'error'`, auch dieselbe Site kein Folgeschritt |
| N3 | anonyme Zwecke | Weiterleitungen bleiben, jeder Schritt ohne Cookies und ohne Authorization (Anmeldecache gefüllt) |
| N4 | iframe, fremdes Dokument, opake Herkunft | anonym, Diagnose C: keine Anfrage, Ablehnung „nicht zulässig“ |
| N5 | Kopfphase: Regeln (82–84 + 80-Ausnahme), fremder Tab/Service Worker B unbeeinflusst, Helfer-Kanal POST ja / GET, anderer Pfad, alter Port nein, Zeitgrenze, Porttrennung, Körperphase ohne Sperre, gleichzeitige anonyme Anfrage | OK |
| N6 | SW-Stopp während Weiterleitung bzw. 401 | Schritt zu B 0 Anfragen; nach Neustart erste Anfrage normal; nur Grundstellung |
| N7 | Drittanbieter-Cookie-Sperre, partitioniertes Cookie (CHIPS) von B | Sperre zu B 0 Anfragen; Positivkontrolle OK |
| N8 | Regeln am Ende | nur Grundstellung |
| U1–U3 | echte Oberfläche (Typprobe, player-resolve, Untertitel, „Hier speichern“), echte Taps (emuliert) | gesperrte Schritte 0 Kadri-Anfragen, Marke der gesperrten Antwort nirgends in der UI; Positivkontrolle derselben Site |

## 7. Prüferportierungen (alt / neu / Begründung)

Originale bleiben unverändert und werden getrennt ausgeführt. Ports entstehen reproduzierbar mit
`python3 tests/h1n_ported/port_audit.py <Auditordner> <Wegwerfordner>`: SHA-256 des Originals gegen `SHA256SUMS` des Audits
(bzw. fest gepinnt für `x_bridge_audit.js` aus `fee02fc`), jede Ersetzung mit **genau** der angegebenen Anzahl, sonst Abbruch.
Kein Auditcode im Repository. Keine Negativprüfung abgeschwächt: jede Änderung ersetzt „gesendet ohne Anmeldung“ durch
„nie gesendet“ (strenger) oder liefert den Sitzungswunsch, den das echte Inhaltsskript immer sendet.

| Prüfer | alte Zusicherung | neue Zusicherung | Begründung |
|---|---|---|---|
| `a_hops_e2e.py` h1/h3/h5/h6/h7 | unzulässiger Schritt gesendet, `cookies == set()`, ohne Authorization | Schritt und alle folgenden **nie gesendet** (genau 1 Schritt beim Server), Aufrufer nur Fehler ohne Status (Zeitgrenze des Prüfers zählt nicht); Zusicherung **vor** dem INVALID-Zweig, damit eine Regression FAIL ist | N-H1-1; h2/h4 (Positiv) unverändert |
| `a_hops_e2e.py` B-Cookies | Schritt über B ohne B-Cookies | 0 Anfragen an B | N-H1-1 |
| `a_auth_redirect_e2e.py` K1/K2 | zweiter Schritt ohne Authorization | zweiter Schritt nie gesendet, nur Fehler ohne Status | N-H1-1; K3 (Positiv)/K4 unverändert |
| `a_auth_redirect_ui_e2e.py` U1/U2 | Weiterleitungsschritt ohne Cookies/Authorization | nie gesendet; erster Schritt mit Sitzung bleibt Pflicht (sonst INVALID) | N-H1-1 |
| `a_bridge_probe.js` (8 Standardanfragen) | Feld `anonymous` fehlt ⇒ Sitzung erwartet | Standardanfrage `anonymous: false` (wie `chrome/prelude.js` immer boolesch sendet); explizite Einzelwerte, alle Negativfälle bleiben | N-H1-6 |
| `x_bridge_audit.js` (P0-A-Re-Audit) | `probe()` ohne Sitzungswunsch, Absender ohne `documentId` ⇒ Sitzung | `probe()` `anonymous: false`; Standardabsender `documentId: 'audit-doc-1'`; Einzelfälle unverändert | N-H1-6, N-H1-5 |
| `z_own_mutations.py` Z3/Z5/Z12 | Textstellen des H1-Stands (0×/0×/2× am Endstand → Abbruch) | dieselbe semantische Schwächung an der neuen Stelle: Z3 nur Regel 81 nicht aufräumen/prüfen, Z5 Regel 81 nie setzen, Z12 nur Regel 81 falsches Schema; Erwartungen unverändert | Umbau `netGuard`/`stripUpdate` |
| Entwickler `guard_check`, `h1_bridge_context_check`, `type_probe_bridge_check` (`dcd4b23`) | Positivfall ohne `anonymous` ⇒ Sitzung | Positivfall `anonymous: false` | N-H1-6 |
| Entwickler `test_h1_cookie_context_ext.py` P2-2 Weiterleitungen (`77b49a0`) | Zielschritt gesendet mit Cookies genau `[]` | erster Schritt mit Sitzung + Zielschritt nie gesendet, nur Fehler ohne Status | N-H1-1; Fix 80/80, `dc5ddf7` genau diese 2 FAIL |
| Entwickler, alle Brückenprüfer (`77b49a0`) | `'error' in res` genügt als „Fehler“ | Fehlerantwort des Produkts (nicht „keine Antwort“ der Prüferzeitgrenze, kein evaluate-Fehler) | Verschärfung, Zeitgrenze ≠ Sperre |
| Entwickler `h1_mutation_check` MA5/H1-G2/H1-R1 | Textstellen des H1-Stands | semantisch gleiche Schwächung an der neuen Stelle | Umbau; H1-R1 zusätzlich h1ck-Erwartung benannt |

Ergebnisse Original vs. Port (`dc5ddf7` / Endstand):

| Prüfer | Original `dc5ddf7` | Original Endstand | Port `dc5ddf7` | Port Endstand |
|---|---|---|---|---|
| `a_bridge_probe.js` | 97/97 | 90/97 (7 FAIL: fehlender Sitzungswunsch ⇒ keine Sitzung, N-H1-6) | 97/97 (neutral) | **97/97** |
| `a_hops_e2e.py` (ohne / mit B-Cookies) | 35/35 / 36/40 | 24/24 + 5 INVALID / 25/29 + 5 INVALID (4 FAIL: Schritt zu B mit 0 Anfragen statt „ohne Cookies“) | **24/29**, 5 FAIL (Port-Zusicherungen) + 5 INVALID¹ · B-Cookies **25/34**, 9 FAIL + 5 INVALID¹ | **34/34 / 39/39** |
| `a_auth_redirect_e2e.py` | 5/7 | 5/5 + 2 INVALID (K1/K2: zweiter Schritt nicht gesendet) | **5/7**, FAIL K1/K2 (Port) | **7/7** |
| `a_auth_redirect_ui_e2e.py` | 3/5 | 1/1 + 2 INVALID (U1/U2) | **3/5**, FAIL U1/U2 (Port) | **5/5** |
| `x_bridge_audit.js` | 14/14 | 10/14 (4 Positivfälle ohne Sitzung: N-H1-5/6) | 14/14 | **14/14** |

¹ Nach der FAIL-fähigen Port-Zusicherung prüft das Original seine Schrittzahl gegen die (verkürzte) Erwartung und meldet
an `dc5ddf7` zusätzlich INVALID – Folge der Portierung, das Urteil trägt die vorangehende FAIL-Zeile.

Die INVALID der Originale am Endstand sind keine Lücke: die Originale verlangen den gesendeten Schritt als Vorbedingung, der
nun nie gesendet wird; die Ports prüfen genau das als harte Zusicherung (FAIL-fähig, an `dc5ddf7` rot).

## 8. N-H1-9 – Tipp-Zustellung, INVALID/FAIL, Mehrfachläufe

**Vertrag** (`tests/common.py` `trusted_tap`, E1 = `test_p0a_auth_type_probe_ext.py`, Relais = `test_h1_trusted_tap_ext.py`):
Ein Tipp gilt erst als ausgeliefert, wenn (1) die Knopflage über drei Messungen stabil ist, (2) der Treffertest des Browsers
(CDP `DOM.getNodeForLocation`) an der Tipp-Stelle Kadris Knopf oder ein Kind liefert und (3) im Hauptfenster vom Browser als
echt gemeldete `pointerdown`/`pointerup` über das getroffene Element laufen (Lauscher der Prüfseite, keine
Produkt-Instrumentierung). Höchstens ein Klick. Ergebnis `LAST_TAP.status`: `zugestellt` | `kein Knopf` | `instabil` |
`verdeckt` | `nicht zugestellt`.
- nachweislich zugestellter Tipp ohne erwartete Probe → **FAIL**;
- Tipp nicht nachweislich zugestellt (Testvoraussetzung) → **INVALID**, Exit 2 – nie PASS;
- jede Probe-Erwartung steht hinter dem Zustellnachweis, der Tipp-Befund wird je Fall ausgegeben (`MEAS E1 Tipp: …`).

**Mehrfachläufe** (je Lauf E1 und Relais nacheinander, Last vor/nach jedem Lauf protokolliert, **alle** Läufe gezählt):

| Stand | Läufe | E1 | Relais | Tipp-Status | Last (1 min) |
|---|---|---|---|---|---|
| Endstand (Produkt = `2229927`, Prüfer = `e040be7`; E1/Relais/`common.py` bis `ba409b1` unverändert) | 10 | 10× 35/35, Exit 0 | 10× 10/10, Exit 0 | 50× `zugestellt` (20 E1 + 30 Relais), 0 INVALID | 0.90–6.23; Läufe 6–10 parallel zu drei Mutationsströmen |
| veröffentlicht `dc5ddf7` (gleiche Prüfer) | 10 | 10× 35/35, Exit 0 | 10× 10/10, Exit 0 | 50× `zugestellt` (20 E1 + 30 Relais), 0 INVALID | 0.02–1.63; parallel zu Y/Z (Läufe 1–3) |

Der erste Versuch an `dc5ddf7` wurde nach 4 vollständigen Läufen (4× E1 35/35, 4× Relais 10/10, alle Exit 0) durch einen
Neustart des Containers abgebrochen; er ist aufbewahrt und hier genannt, die Zählung oben ist der vollständige Neulauf.

**Gegenprobe alte `common.py`** (`e5ec02f`, SHA-256 `7267eae3…051db`, synthetisches `HTMLElement.click()`), getrennt, mit
`test_mp4.py` (seit `e5ec02f` unverändert) am Endstand; `open_player` bleibt die alte Funktion und wird nur zum Messen umhüllt
(Skript in Scratch, nicht im Repository):
- 53 Zusicherungen OK, 0 FAIL; in 8 anonym abrufbaren Fällen öffnet derselbe synthetische Klick (`isTrusted false`) Kadris
  Player (Positivkontrolle);
- Anmeldefall „Seite verlangt Anmeldung (Cookie der Seite)“: Klick auf Kadris Knopf nur synthetisch (1× `click`,
  `isTrusted false`), **0 angemeldete Typproben** beim Server, 1 anonyme Typprobe (403), die Seite selbst lädt das Medium mit
  Sitzungs-Cookie (Fixture wirksam), Kadris Player spielt nicht;
- Urteil aus diesen Messungen: **erwartete synthetische Sperre nachgewiesen** (Exit 0 der Gegenprobe). Die anschließende
  Zeitgrenze von `open_player` (25 s) und der Abbruch von `test_mp4` sind **kein PASS** und werden nicht als Beleg gezählt.
- Mit echter Eingabe (`trusted_tap`) läuft `test_mp4.py` vollständig (Abschnitt 10).

**Touch:** alle Taps sind echte Browser-Eingaben in Desktop-Chromium (Playwright-Maus über CDP-Koordinaten, mobile Emulation
mit `has_touch` in den UI-Prüfern) – **emuliert**. Physische Zielgeräte bleiben Gate-2-Pflicht.

## 9. Mutationen (§7)

**Verfahren** (`tests/h1n_mutation_check.py`, bindet `tests/h1_mutation_check.py` → `tests/p0b_mutation_check.py` unverändert
ein): je Mutation ein Wegwerf-Worktree des Endstands, Textersetzung mit **Aktivierungsnachweis** (Quelle; bei Bau-Mutationen
auch das gebaute Artefakt), SHA-256 des Diffs, Bau, Prüfer im eigenen Netz-Namespace, danach **Aufräumnachweis**.
**Erkannt** heißt ausschließlich: eine **vorab benannte** Zusicherung ist in der frischen, unmutierten Kontrolle (CTRL, gleicher
Commit, gleiche Prüfer) OK und im Mutanten FAIL. Zeitgrenze, Absturz, fremde FAIL oder INVALID zählen nie.
Endstand der Läufe: `77b49a0` (alle 99 Ergebnisse tragen diesen Commit; `ba409b1` ändert nur den Mutationsprüfer um
H1N-EMPTYx, Produkt und Prüfer sonst identisch). Der frühere Lauf an `e040be7` ist verworfen (Abschnitt 12).

**Kontrolle (CTRL, `77b49a0`):** 36 Prüfer, alle Exit 0 und ohne FAIL – außer `audb` (unverändertes Original
`x_bridge_audit.js` des P0-A-Re-Audits) 10/14: die 4 FAIL sind die Vertragsänderungen N-H1-5/6 (Port 14/14). Zusicherungen
von `audb`, die in CTRL nicht OK sind, können keine Mutation „erkennen“.

**Ergebnis: 98 Mutationen, 90 erkannt.**

| Gruppe | erkannt | nicht erkannt |
|---|---|---|
| P0-B-Entwickler (51) | 45 | M2, M8, M10, MA3 (möglicherweise äquivalent), P7a, P8b (P0-B-Ausnahmen) |
| H1-Entwickler (25) | 24 | H1-S1 (möglicherweise äquivalent) |
| neu H1-NOGO (22) | 21 | H1N-EMPTY (redundante Grenze, gemessen) |

- **Möglicherweise äquivalent** (kein Pauschalbeweis): M2/M8/M10/H1-S1/MA3 schwächen jeweils eine von mehreren Grenzen. Die
  **kombinierten** Mutanten, die die Schwächung tatsächlich wirksam machen, sind alle aktiviert **und erkannt**: M2x, M8x, M10x,
  H1-S1g, H1-O1.
- **P7a/P8b** bleiben P0-B-Ausnahmen (wie abgenommen).
- **Semantische Ports** MA5, H1-G2, H1-R1 (Textstellen umgebaut, `ORIG` weist die fehlenden Originalstellen aus): erkannt.
- **H1N-EMPTY**: Nur die content.js-Leerprüfung des Wächters entfernt → die Verweisprüfung meldet „verwiesenes Skript leer
  (content.js)“ weiterhin; gemessen: `productProblems` am Mutanten `["manifest.json content_scripts[1].js: verwiesenes Skript
  leer (content.js)"]` statt zusätzlich `"content.js leer"`. Der kombinierte Mutant **H1N-EMPTYx** (beide Prüfungen entfernt)
  ist erkannt: 0-Byte-content.js und leeres verwiesenes Skript → kein Befund (vorab benannt), zusätzlich leeres `popup.js`;
  „nur Leerraum“ bleibt wie vorhergesagt ein Befund (Shadow-DOM-Prüfung).
- **H1N-PRESEND** war als möglicherweise wirkungsgleich vorhergesagt, ist aber erkannt (Abschnitt 12). **H1N-Z4x** erkannt.
- **Abstürze in Mutanten** (M9b `m9`; N4/OM4/P1/P2 `epoch`; N5/P3a `bind`) zählen nie als Erkennung:
  - `dash_epoch_check.js` und `dash_bind_check.js` sind assert-basiert und brechen an der **ersten fehlschlagenden Zusicherung
    mit deren Namen** ab (`AssertionError [ERR_ASSERTION]: <Name>`); die Maschinerie wertet diese Zeile als FAIL der benannten
    Zusicherung und den fehlenden Abschluss als „Absturz“. N4, N5, OM4, P1, P3a sind zusätzlich über benannte Zusicherungen des
    regulär beendeten `b3dev` erkannt; **P2** nur über „… eine (frühere) Meldung von page.js ändert nichts daran“ von
    `dash_epoch_check.js` (in CTRL OK, im Mutanten genau diese Assertion) – eine benannte Zusicherung, kein fremder Abbruch.
  - `m9` (Python) gibt im Mutanten M9b eine echte FAIL-Zeile aus und bricht danach mit `TypeError` ab (fehlender Zeitstempel
    im Mutanten) – eine Robustheitsschwäche dieses Prüfers, nicht gewertet; M9b ist über `probe` („nach dem Abruf: keine
    temporären Regeln, Regel 80 ohne Ausnahme“) erkannt.
- Alle 98 Mutanten: Aktivierung vollständig, Aufräumen nachgewiesen, keine Restworktrees.

**Neue gezielte Mutationen (§7) – Erwartung vorab benannt, alle erkannt außer H1N-EMPTY:**
Site-Hop (H1N-SITE), Schemawechsel (SCHEME), Rückkehr nach gesperrtem Hop (RETRY), DNR-/Fetch-Schutz aus (OFF), falsche
Priorität (PRIO), zu weite Helfer-Ausnahme (HELPER), Versand vor bestätigter Installation (EARLY, VERIFY), früher Reset /
fehlendes Neustart-Aufräumen (RESET, ORPHAN), anonymer Abruf nimmt die Sitzung mit (ANON), fehlerhafter Sitzungswunsch (WISH),
fehlende documentId (DOC), Firefox-Zweck (FFP), Diagnosetext (DIAG), leere Datei (EMPTY → EMPTYx), Wächterausnahme akzeptiert
(GEXC), Bauhygiene (STALE), Manifestprüfung (MANI), Abbruch vor Versand (PRESEND, Z4x).

**Y1–Y9** (P0-B-Re-Audit-Mutationen, Prüfer unverändert, `77b49a0`): Y1–Y8 über die Auditzusicherungen erkannt; **Y9** wie
bisher nicht über die Auditzusicherung, aber vom regulären Prüfer `b3dev` erkannt (B3-22 in der Kontrolle OK, im Mutanten
FAIL). Alle aufgeräumt.

**Z1–Z13** (H1-Audit-Mutationen, `77b49a0`):

| | Original (unverändert) | portiert (Abschnitt 7) |
|---|---|---|
| erkannt | Z6, Z7, Z9, Z11, Z13 | Z1, Z2, Z3, Z5, Z6, Z7, Z8, Z9, Z10, Z11, Z12, Z13 (12/13) |
| nicht erkannt | Z1, Z2, Z8, Z10: maskiert – das Original sendet ohne `anonymous: false`, daher entsteht in Kontrolle und Mutant keine Sitzung (N-H1-6); Z4: redundante Abbruchprüfung vor `fetch` | Z4 (redundant; H1N-Z4x erkannt) |
| Abbruch | Z3, Z5, Z12: Textstelle 0×/0×/2× (`AssertionError` des Originals vor seinem Aufräumen; die drei hinterlassenen Worktrees waren unverändert und wurden entfernt) | – |

Vollständige Tabelle (ID, Schwächung, Aktivierung, Diff-SHA-256, erkennende Zusicherungen, Aufräumen):

| ID | Schwächung bzw. Datei | Aktiv. | diff SHA-256 | vorab benannt → Kontrolle OK / Mutant FAIL | Ergebnis | aufger. |
|---|---|---|---|---|---|---|
| **P0-B-Entwicklermutationen (51)** | | | | | | |
| M1 | src/125-player-hls.js, src/170-player-laden.js | 2/2 | `cff270221a4d` | nocors: A1 .mp4-HLS ohne CORS | **erkannt** | ja |
| M2 | chrome/background.js, src/040-quellen-netzwerk.js | 2/2 | `d2e702fc3789` | benannt: probe: kein Abruf: andere Site (Kontr. OK, Mut. OK); atpe: E5: andere Site (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| M3 | chrome/background.js | 2/2 | `4770a1cced4f` | probe: Range ignoriert (32 MiB | **erkannt** | ja |
| M4 | chrome/background.js | 1/1 | `a352d7144505` | probe: gleiche Site (Subdomain): genau ein Abruf | **erkannt** | ja |
| M6 | chrome/background.js | 1/1 | `30e314d9d7fa` | probe: Gedächtnis nach Erfolg (file); nogo: B-1 verzögerte positive Antwort | **erkannt** | ja |
| M7 | src/040-quellen-netzwerk.js | 1/1 | `dee1fad56c8a` | atp: K4: andere Site | **erkannt** | ja |
| M8 | chrome/background.js | 2/2 | `6de4201d59d1` | benannt: probe: kein Abruf: andere Site (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| M9 | chrome/background.js | 2/2 | `933ee47e096e` | m9: B Ausnahme der Probe endet mit dem Kopf; m9: B nach dem Kopf keine Ausnahme mehr (+1) | **erkannt** | ja |
| M9b | chrome/background.js | 1/1 | `e5fef1fd57ca` | probe: nach dem Abruf: keine temporären Regeln, Regel 80 ohne Aus; m9: A Ausnahme A steht ab spätestens der Ankunft | **erkannt** | ja |
| M10 | chrome/background.js, src/040-quellen-netzwerk.js | 2/2 | `2c354a04661e` | benannt: probe: kein Abruf: https-Seite, http-Quelle (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| MB1a | chrome/background.js | 2/2 | `9d7bc666c3df` | probe: Gedächtnis nach Erfolg (file); nogo: B-1 T2D | **erkannt** | ja |
| MB1b | src/040-quellen-netzwerk.js | 1/1 | `fda5481112eb` | apb: B-1 gleiches Dokument: zweiter Öffnungsvorgang | **erkannt** | ja |
| MB2 | chrome/background.js | 1/1 | `7a34f869f326` | probe: B-2 Typprobe abgelehnt ohne Abruf: iframe derselben Site; nogo: B-2 T3P (+1) | **erkannt** | ja |
| MB3a | src/170-player-laden.js | 1/1 | `d1c4af25da8d` | apb: B-3: fünf Kandidaten | **erkannt** | ja |
| MB3b | src/170-player-laden.js | 1/1 | `f4aa7db74e3a` | apb: B-3 Rotation | **erkannt** | ja |
| MB4 | chrome/background.js | 1/1 | `6be34f8b4ddd` | probe: B-4 Sitzungsspeicher ohne Adresse; nogo: B-4 T5 | **erkannt** | ja |
| MA1 | src/040-quellen-netzwerk.js | 1/1 | `1edb5494b5f8` | atp: K1: späterer HLS-Beleg | **erkannt** | ja |
| MA2 | src/130-player-aufbau.js, src/170-player-laden.js | 2/2 | `1b6712651443` | atp: K5: früherer; apb: B-1 gleiches Dokument: zweiter Öffnungsvorgang (+1) | **erkannt** | ja |
| MA3 | chrome/background.js | 1/1 | `5b004f1161b4` | benannt: probe: B-2 Typprobe abgelehnt ohne Abruf: Hauptfenst (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| MA4 | (Bau) content.js | 1/1 | `af67d12af1ed` | prodext: MA4 Produktfassung | **erkannt** | ja |
| MA5 | chrome/background.js | 3/3 | `d758b3b85e69` | probe: MA5 Regel 80; dnr: MA5: nach dem Neustart | **erkannt** | ja |
| MA6 | chrome/background.js | 1/1 | `62bb76b156bb` | probe: B-4 4 gleichzeitige Reservierungen | **erkannt** | ja |
| N1 | src/105-download-knopf.js | 1/1 | `7c5d125108a1` | fresh: B2 Komparator: eigener Kandidat veraltet (nicht mehr gebun | **erkannt** | ja |
| N2 | src/105-download-knopf.js, src/180-player-bedienung.js | 2/2 | `890290d0f2a5` | fresh: B2 Knopf: Wechsel während der Planantwort; fresh: B2 Player: Wechsel während der Planantwort | **erkannt** | ja |
| N3 | src/105-download-knopf.js | 1/1 | `2a0f6ac79ce3` | fresh: B2 Komparator: Fremd-MPD inzwischen gebunden | **erkannt** | ja |
| N4 | src/060-quellen-zuordnung.js | 1/1 | `bd0612276f66` | epoch: loadstart selbst gesehen; b3dev: B3-01  | **erkannt** | ja |
| N5 | src/038-dash-manifest.js | 1/1 | `9b9a222806b6` | b3dev: B3-02 ; bind: Epoche: vor Beginn angefragt | **erkannt** | ja |
| N6 | src/038-dash-manifest.js | 1/1 | `736c9b04978d` | planwin: B4 g02: Planfenster aus dem Modell; planwin: B4 g02: 6, 7, 8 (+2) | **erkannt** | ja |
| N7 | src/038-dash-manifest.js | 1/1 | `5261a5c7411b` | planwin: B4 Periodenfenster first>0; planwin: B4 falsche Periodenposition (+1) | **erkannt** | ja |
| N8 | src/038-dash-manifest.js | 1/1 | `6676aa7d4593` | alt: … CDN-Wechsel innerhalb einer Folge | **erkannt** | ja |
| OM1 | src/105-download-knopf.js | 1/1 | `4b770b9eda1a` | fresh: B2 Komparator: Quellenwechsel; fresh: B2 Komparator: neue Medienepoche mit IDENTISCHEM | **erkannt** | ja |
| OM2 | src/105-download-knopf.js | 1/1 | `e422456feaaa` | fresh: B2 Knopf: durchgehend gültig (Gegenkontrolle) | **erkannt** | ja |
| OM2s | src/105-download-knopf.js | 1/1 | `7e6f0ee0d660` | fresh: B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2) | **erkannt** | ja |
| OM2b | src/180-player-bedienung.js | 1/1 | `ca29c3055b06` | fresh: B2 Player: „läuft schon“ nach Verfall | **erkannt** | ja |
| OM3 | src/038-dash-manifest.js | 1/1 | `b6563a0f265e` | b3dev: B3-03 ; contract: 046 Diagnose: Anfragebeginn exakt auf der Grenze (+1) | **erkannt** | ja |
| OM3b | src/046-dash-ebenen.js | 1/1 | `77da81c2990e` | contract: 046 Diagnose: Anfragebeginn exakt auf der Grenze | **erkannt** | ja |
| OM4 | src/060-quellen-zuordnung.js | 1/1 | `027954c148d1` | epoch: neues loadstart (neue MediaSource im selben Element); b3dev: B3-06  | **erkannt** | ja |
| OM5 | src/038-dash-manifest.js | 1/1 | `cc059eb242f1` | planwin: B4 ; planhelper: *: COMPL | **erkannt** | ja |
| OM6 | src/038-dash-manifest.js | 1/1 | `ea688bdc5db5` | alt: … gleiche Pfade auf der ERSTEN Alternative | **erkannt** | ja |
| P1 | src/060-quellen-zuordnung.js | 1/1 | `aad2d1b6692a` | b3dev: B3-14 ; epoch: neues loadstart (neue MediaSource im selben Element) | **erkannt** | ja |
| P2 | src/060-quellen-zuordnung.js | 1/1 | `a8670e546dc5` | epoch: … eine (frühere) Meldung von page.js | **erkannt** | ja |
| P3a | src/038-dash-manifest.js | 1/1 | `0accf49deb16` | b3dev: B3-35 ; b3dev: B3-17  (+1) | **erkannt** | ja |
| P3b | src/046-dash-ebenen.js | 1/1 | `46e8df4bc6c7` | contract: 046 Diagnose: Antwortende in der Zukunft; contract: statisch: src/046 dashLevelsFor ohne Date.now | **erkannt** | ja |
| P4 | src/038-dash-manifest.js | 1/1 | `2718a3410833` | contract: 046 Diagnose: Antwortende in der Zukunft; contract: 040 played: Antwortende in der Zukunft (+2) | **erkannt** | ja |
| P5 | src/105-download-knopf.js | 1/1 | `70b80f5f09b7` | fresh: B2 Komparator: scopeOk fehlend | **erkannt** | ja |
| P6 | src/038-dash-manifest.js | 1/1 | `1c864a0675e0` | planhelper: Pflicht s08-alt-urilength: Projektion m:1 | **erkannt** | ja |
| P7a | src/039-dash-fingerprint.js | 1/1 | `463c2cc4ea10` | benannt: planhelper: *: PLAN (Kontr. OK, Mut. OK); planhelper: *: REJECT (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| P7b | src/039-dash-fingerprint.js | 1/1 | `df392111f176` | planhelper: Pflicht s02-text-image-first; planhelper: Pflicht g10-avc-and-hevc (+1) | **erkannt** | ja |
| P8a | src/038-dash-manifest.js | 1/1 | `1823849a6b6b` | planhelper: *: AMBIG; planhelper: Pflicht s15: mehrdeutige Adresse | **erkannt** | ja |
| P8b | src/039-dash-fingerprint.js | 1/1 | `b359a6b6c9be` | benannt: planhelper: *: AMBIG (Kontr. OK, Mut. OK); planhelper: *: SOUND (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| P9 | src/038-dash-manifest.js | 1/1 | `7bebb2d85b07` | planhelper: *: REJECT; planhelper: Pflicht s01-two-periods (+3) | **erkannt** | ja |
| **H1-Entwicklermutationen (25)** | | | | | | |
| H1-G1 | zentrale Sitzungsgrenze fehlt (Sitzung, sobald der Aufrufer sie will) | 1/1 | `2c655af64c41` | h1ctx: iframe A unter fremder Hauptseite B (A→B), Zweck attachmen; h1ctx: Zweck leer aus dem Hauptfenster → anonym (omit) (+1) | **erkannt** | ja |
| H1-G2 | Zweck-Umgehung: jeder (auch leere/unbekannte) Zweck darf die Sitzung mitnehmen | 1/1 | `7581273b8224` | h1ctx: Zweck leer aus dem Hauptfenster → anonym (omit); h1ctx: Zweck unbekannt aus dem Hauptfenster → anonym (omit) (+1) | **erkannt** | ja |
| H1-G3 | Diagnose „mit Browsersitzung“ fällt außerhalb des Erstkontexts auf anonym zurück statt abgelehn | 1/1 | `00337ba30d75` | h1ctx: iframe A unter fremder Hauptseite B (A→B), Diagnose „mit B; h1ck: P2-2: iframe A unter fremder Hauptseite B (https), Diagnos | **erkannt** | ja |
| H1-O1 | Origin-Prüfung fehlt (opake Herkunft und Abgleich Origin ↔ Dokumentadresse entfernt) | 2/2 | `c135e707fbc5` | h1ctx: opakes Hauptfenster (CSP sandbox, origin "null"), Zweck at; probe: B-2 Typprobe abgelehnt ohne Abruf: Hauptfenster mit opaker (+1) | **erkannt** | ja |
| H1-O2 | inkonsistente Origin akzeptiert (Abgleich Origin ↔ Dokumentadresse entfernt, opak bleibt abgele | 1/1 | `5f30ad84af52` | h1ctx: origin einer anderen Site als sender.url, Zweck attachment; h1ctx: origin derselben Site, andere Origin als sender.url, Zweck | **erkannt** | ja |
| H1-L1 | Lebenszyklus-Prüfung fehlt (prerender, Back/Forward-Cache, Entladen gelten als aktiv) | 1/1 | `0f9fa81cf74a` | h1ctx: documentLifecycle prerender, Zweck attachment-probe → kein; h1ctx: documentLifecycle cached (Back/Forward-Cache), Zweck attac | **erkannt** | ja |
| H1-U1 | URL-Prüfung fehlt: Rückfall auf die Tab-Adresse, wenn sender.url fehlt | 4/4 | `d6b4df3b1fd5` | h1ctx: Hauptfenster ohne sender.url (kein Rückfall auf tab.url),  | **erkannt** | ja |
| H1-T1 | Tab-Abgleich nur über die Site statt die Origin (Navigation/inkonsistenter Schnappschuss dersel | 1/1 | `434089d64c75` | h1ctx: Tab-Adresse dieselbe Site, andere Origin, Zweck attachment | **erkannt** | ja |
| H1-F1 | Frame-Prüfung fehlt (eingebettete Dokumente mit Tab derselben Origin gelten als Erstkontext) | 1/1 | `b02ff625be8b` | h1ctx: iframe derselben Origin, Zweck attachment-probe → keine Si; h1ck: P2-2: verschachtelt A→B→A (https), Zweck "subtitle" → kein | **erkannt** | ja |
| H1-R1 | Weiterleitungs-Umgehung: keine Streichregel für http-Schritte während einer https-Sitzung (Rege | 1/1 | `5ebbeb4f31d8` | h1ctx: https-Sitzung: während der Kopfphase entfernt eine Regel C | **erkannt** | ja |
| H1-C1 | Cookie-/Anmelde-Köpfe des Aufrufers werden weitergereicht (Authorization als Ersatzsitzung) | 1/1 | `5e75f1f23882` | h1ctx: Aufrufer-Köpfe Authorization/Cookie/Proxy-Authorization/Co | **erkannt** | ja |
| H1-N1 | Port-/Navigations-Wettlauf: Trennen des Ports bricht die wartende Anfrage nicht ab | 1/1 | `773c3de6a25a` | h1ck: P3-2 Navigation zwischen Port/Anfrage und Abruf | **erkannt** | ja |
| H1-FF | Firefox: zentrale Sitzungsgrenze fehlt | 1/1 | `55b8ae1b50a2` | h1ctxff: Firefox: Hauptfenster mit Firefox-Absenderangaben (ohne or; h1ctxff: iframe A unter fremder Hauptseite B (A→B), Zweck attachmen | **erkannt** | ja |
| H1-I1 | Nutzerinteraktion nicht geprüft: jeder Klick auf Kadris Knopf (auch synthetisch) gibt die angem | 1/1 | `68494dbdede3` | h1tap: P3-1 synthetisch (offene Testoberfläche): HTMLElement.clic; h1tap: P3-1 synthetisch (offene Testoberfläche): Zeiger-/Mausfolg | **erkannt** | ja |
| H1-I2 | Nutzerinteraktion im Player-Öffner ignoriert (userTap immer wahr) | 1/1 | `30ddffa7f63a` | h1tap: P3-1 synthetisch (offene Testoberfläche): HTMLElement.clic | **erkannt** | ja |
| H1-A1 | Testöffnungen in der Produktfassung (offenes Shadow-DOM, Markierung, Seitenbrücke auch ohne --t | 1/1 | `961c1db3adcb` | h1guard: Produktfassung dieses Arbeitsbaums: Bau gelingt | **erkannt** | ja |
| H1-A2 | Bauwächter fehlt und Testöffnungen in der Produktfassung (Auslieferung mit offenem Shadow-DOM) | 2/2 | `537e62cc2844` | h1guard: Produktfassung dieses Arbeitsbaums: unabhängig gezählt ohn | **erkannt** | ja |
| H1-A3 | Bauwächter nicht eingebunden (Bau aus verunreinigter Quelle läuft durch) | 1/1 | `bbe53a6109b2` | h1guard: Bau (build_unpacked, Produktfassung) aus Quelle mit „offen; h1guard: Bau (tools/build.js, vollständig) aus Quelle mit „offenes  | **erkannt** | ja |
| H1-A4 | Wächter abgeschwächt: offenes Shadow-DOM und Shadow-Zählung nicht geprüft | 2/2 | `49155b2ca343` | h1guard: Verunreinigung „offenes statt geschlossenes Shadow-DOM in ; h1guard: Positivkontrolle Testfassung: offenes Shadow-DOM erkannt | **erkannt** | ja |
| H1-S1 | zentrale Grenze: Site-Prüfung des Ziels fehlt (Typprobe weiter durch typeProbeRefusal geschützt | 1/1 | `add1fa0afe65` | benannt: h1ctx: Ziel fremde Site → keine Sitzung (Kontr. OK, Mut. OK); h1ctx: Ziel PSL: github.io-Nachbar → keine Sitzung (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| H1-S1g | Site-Prüfung in sessionAllowed und anonym-Setzung für fremde Sites in guard() entfernt | 2/2 | `c81d809ad0b3` | h1ctx: Ziel fremde Site → keine Sitzung; h1ctx: Ziel PSL: github.io-Nachbar → keine Sitzung | **erkannt** | ja |
| H1-S2 | zentrale Grenze: Schema-Prüfung des Ziels fehlt | 1/1 | `428d8b5c0e2d` | h1ctx: Ziel https-Dokument → http-Ziel derselben Site → keine Sit | **erkannt** | ja |
| M2x | M2 (Original) + H1-S1g: Site-Prüfung an allen drei Stellen entfernt | 4/4 | `3d59022fb692` | probe: kein Abruf: andere Site; h1ctx: Ziel fremde Site → keine Sitzung | **erkannt** | ja |
| M8x | M8 (Port) + H1-S1g | 4/4 | `38717a33f9be` | probe: kein Abruf: andere Site; h1ctx: Ziel fremde Site → keine Sitzung | **erkannt** | ja |
| M10x | M10 (Original) + H1-S2: Schema-Prüfung in beiden Stellen entfernt | 3/3 | `89c5c4a7ce51` | probe: kein Abruf: https-Seite, http-Quelle; h1ctx: Ziel https-Dokument → http-Ziel derselben Site → keine Sit | **erkannt** | ja |
| **Neue H1-NOGO-Mutationen (22)** | | | | | | |
| H1N-SITE | Site-Hop wieder möglich: Sperrregel 82 (andere Site) fehlt | 1/1 | `93c2bd8d3a76` | h1nb: Zweck subtitle https A → https B: gesendete Schritte; h1nb: Zweck subtitle https A → https B: Aufrufer erhält nur eine (+4) | **erkannt** | ja |
| H1N-SCHEME | Schemawechsel wieder möglich: Sperrregeln 83/84 (anderes Schema derselben Site) fehlen | 2/2 | `c7caf8a302e0` | h1nb: Zweck subtitle https A → http A: gesendete Schritte; h1nb: http-Dokument: http A → https A: gesendete Schritte (+2) | **erkannt** | ja |
| H1N-OFF | DNR-Schutz der Kopfphase vollständig aus (keine Sperrgrenze, keine Regel 81) | 1/1 | `dab0daf009bf` | h1nb: Zweck subtitle https A → https B: gesendete Schritte; h1nb: Zweck subtitle https A → http A: gesendete Schritte (+3) | **erkannt** | ja |
| H1N-RETRY | Rückkehr nach blockiertem Hop: nach dem Ende an der Grenze anonymer zweiter Versuch, Antwort an | 1/1 | `abeb7809137c` | h1nb: Zweck subtitle https A → https B: Aufrufer erhält nur eine; h1nb: A → B → A: gesendete Schritte (+2) | **erkannt** | ja |
| H1N-PRIO | falsche Priorität: Sperrgrenze über dem Helfer-Kanal (11 statt 9) – Kanal in der Kopfphase bloc | 1/1 | `ab27722220ae` | h1nb: Kopfphase: Helfer-Kanal POST /p1/ch/hs auf 127.0.0.1:47899; h1nb: Kopfphase: Sperrregeln unter der Priorität des Helfer-Kana (+1) | **erkannt** | ja |
| H1N-HELPER | zu breite Helfer-Ausnahme: Regel 40 erlaubt jeden Pfad/Port/jede Methode auf 127.0.0.1 | 1/1 | `74e40f66babd` | h1nb: Kopfphase: Helfer-Kanal GET /p1/ch/hs gesperrt; h1nb: Kopfphase: Helfer-Kanal POST alter Port 47811 gesperrt (+1) | **erkannt** | ja |
| H1N-EARLY | Senden vor Schutzinstallation: Regeln der Kopfphase werden gesetzt, ohne darauf zu warten (und  | 1/1 | `fb6e11941717` | h1nb: Installationsfehler der Sperrregel → kein Abruf; h1nb: Sperrregel still nicht übernommen (Prüfung) → kein Abruf (+2) | **erkannt** | ja |
| H1N-VERIFY | Prüfung der gesetzten Sperrregeln fehlt (stilles Nichtübernehmen bleibt unbemerkt) | 1/1 | `e4bd2877d777` | h1nb: Sperrregel still nicht übernommen (Prüfung) → kein Abruf | **erkannt** | ja |
| H1N-RESET | früher Reset: Kopfphasenregeln werden VOR dem Abruf zurückgesetzt (headerGate früh frei) | 1/1 | `c4f386679fb2` | h1nb: Zweck subtitle https A → https B: gesendete Schritte; h1nb: Zweck subtitle https A → http A: gesendete Schritte (+2) | **erkannt** | ja |
| H1N-ORPHAN | fehlende Neustart-Bereinigung: verwaiste Sperr-/Streichregeln 81–84 bleiben nach SW-Neustart st | 2/2 | `5cdb373f561a` | h1nb: Neustart mit verwaisten Regeln der Kopfphase | **erkannt** | ja |
| H1N-ANON | anonymer Abruf nimmt die Sitzung mit (credentials immer include) | 1/1 | `b94317e20513` | h1nb: anonym (anonym verlangt): Weiterleitung A → B → http A ges; h1nb: anonymous fehlt (Zweck subtitle) → nie Sitzung (omit) (+1) | **erkannt** | ja |
| H1N-WISH | unklarer Sitzungswunsch: fehlender/nicht boolescher anonymous-Wert gilt als Sitzungswunsch (Ver | 2/2 | `50a49d2699bc` | h1nb: anonymous fehlt (Zweck subtitle) → nie Sitzung; h1nb: anonymous "false" (Zweck diagnose, refuse) → keine Anfrage (+1) | **erkannt** | ja |
| H1N-DOC | Dokumentidentität nicht verlangt (fehlende/leere documentId gibt die Sitzung frei) | 1/1 | `33b4c360919b` | h1nb: documentId fehlt → keine Sitzung; h1nb: documentId leer → Diagnose C keine Anfrage | **erkannt** | ja |
| H1N-FFP | Firefox-Prelude gibt den Zweck nicht weiter (Diagnose C nicht erkennbar) | 1/1 | `7c0c06b940b5` | h1nbff: Firefox-Prelude: Zweck diagnose wird an den Hintergrund we | **erkannt** | ja |
| H1N-DIAG | Diagnosetext wieder irreführend: Kontextverweigerung als „gesperrt (Netzschutz)“ | 1/1 | `1d4aa0c399a4` | h1nb: Diagnose: Kontextverweigerung → „nicht zulässig …“, nicht  | **erkannt** | ja |
| H1N-EMPTY | Wächter akzeptiert leere content.js | 1/1 | `908e9402a8a8` | benannt: h1ng: Wächter: content.js leer (0 Byte) → Befund (Kontr. OK, Mut. OK) | nicht erkannt | ja |
| H1N-GEXC | Wächter-Ausnahme wird akzeptiert (Bau läuft weiter, wenn der Wächter wirft) | 1/1 | `d4dbc7f33385` | h1ng: Bau mit Wächter wirft (Modul defekt): Exit ≠ 0 | **erkannt** | ja |
| H1N-STALE | Bauhygiene: alte Ausgaben werden weder zu Beginn noch nach einem Abbruch entfernt | 1/1 | `be118534d593` | h1ng: Bau mit Wächterbefund (offenes Shadow-DOM in chrome/sub.js; h1ng: Positivkontrolle mit veralteten Vorlaufausgaben | **erkannt** | ja |
| H1N-MANI | Wächter prüft Manifest und Verweise nicht | 1/1 | `1a34e91c7acc` | h1ng: Wächter: manifest.json ungültiges JSON → Befund; h1ng: Wächter: manifest.json verweist auf fehlendes Inhaltsskrip | **erkannt** | ja |
| H1N-PRESEND | Abbruchprüfung unmittelbar vor dem Versand entfernt (AbortSignal bleibt) | 1/1 | `e4d4bef92ea1` | h1nb: Porttrennung beim Setzen der Sperrregel → nie gesendet; h1nb: Porttrennung beim Setzen von Regel 80 mit Ausnahme → nie g | **erkannt** | ja |
| H1N-Z4x | Z4 (fetch ohne AbortSignal) + Abbruchprüfung vor dem Versand entfernt: Trennung in der Regelpha | 2/2 | `c6cd477b322e` | h1nb: Porttrennung beim Setzen der Sperrregel → nie gesendet; h1nb: Porttrennung beim Setzen von Regel 80 mit Ausnahme → nie g | **erkannt** | ja |
| H1N-EMPTYx | Wächter akzeptiert leere content.js und leere verwiesene Skripte (beide Prüfungen entfernt) | 2/2 | `0c4db6f60317` | h1ng: Wächter: content.js leer (0 Byte) → Befund; h1ng: Wächter: manifest.json verweist auf leeres Skript → Befund | **erkannt** | ja |

## 10. Vollregression (§8)

Stand `ba409b1` (eigener Worktree, frisch gebaut), seriell, allein auf dem Rechner, im eigenen Netz-Namespace
(nur Loopback, Proxy-Variablen entfernt). Produkt identisch mit `2229927`; der Berichtscommit ändert nur `docs/`.
Bau `--test --test-firefox` dreimal (Start, vor den Kanalprüfern, vor der Matrix): jeweils Exit 0, Baum-Hash
`dist/test` `114c6bb2c87b7467`, `dist/chrome` `0d8ef2cdabe7c4ae` (identisch).

| Bereich | Ergebnis |
|---|---|
| Komponentenprogramme | **32/32 Exit 0**, kein FAIL/INVALID |
| Erweiterung (Testfassung), 19 Programme | 18 Exit 0, darunter `test_mp4` **143/143** (echte Eingabe), `test_hls` 24/24, `test_p0a_auth_type_probe_ext` 35/35, `test_h1_cookie_context_ext` 80/80, `test_h1_trusted_tap_ext` 10/10, `test_h1n_redirect_ui_ext` 25/25; **`test_dash_msg` 20/23** – bekannter Befund, dieselben 3 FAIL-Namen wie an der Basis `e5ec02f` (Diagnose „ambiguous(start-timing)“, Manifest-Einordnung, Netzwerk-Zeile) |
| H1N-Grenze `test_h1n_redirect_boundary_ext` | **282/282**, Exit 0; IPv6 als „NICHT GEMESSEN“ ausgewiesen |
| Produktfassung `test_p0a_auth_prod_ext` | 7/7 |
| Helper-Harness `dash_plan_helper_check` | 565/565 |
| frühere Auditprüfer (unverändert) | `x_audit_ext` 12/12; `x_bridge_audit` **10/14** (Vertragsänderung N-H1-5/6, die 4 FAIL sind Positivfälle ohne Sitzung; Port 14/14) |
| H1-Auditprüfer, Originale unverändert | `a_bridge_probe` Chrome 90/97 (N-H1-6), Firefox 2/2; `a_guard_edges` **20/20** (an `dc5ddf7` 19/20); `a_hops` 24/24 + 5 INVALID, mit B-Cookies 25/29 + 5 INVALID (4 FAIL: 0 Anfragen an B statt „ohne Cookies“); `a_prod_ui` 11/11; `a_tap_synth` 5/5; `a_diag_ui` 11/11; `a_swstop` 6/6; `a_auth_reference` 1/1; `a_auth_redirect` 5/5 + 2 INVALID; `a_auth_redirect_ui` 1/1 + 2 INVALID |
| H1-Auditprüfer, portiert | `a_bridge_probe` 97/97, `x_bridge_audit` 14/14, `a_hops` 34/34 bzw. 39/39, `a_auth_redirect` 7/7, `a_auth_redirect_ui` 5/5 – alle Exit 0 |
| weitere Python-Prüfer | `exit_contract_check` 29/29, `s3d_dash_page_check`, `p4_device_page_check`, `media_fixture_match`: PASS |
| Node `tests/*_check.js` (34) + Firefox-Varianten (2) | alle Exit 0, u. a. `h1n_bridge_boundary_check` 145/145 (Firefox 20/20), `h1n_guard_build_check` 28/28, `h1_bridge_context_check` 209/209 (Firefox 200/200), `type_probe_bridge_check` 55/55, `guard_check` 23/23, `ff_net_check` 19/19 |
| Vertraulichkeit `confidential_names_check` | PASS (1378 getrackte Dateien) |
| Kanal nach frischem Bau (13) | alle Exit 0; **`channel_mutation_check` 53 Mutanten PASS** |
| Playermatrix (gepinnte Player) | **346/346**, Exit 0 |
| Matrix p1, fünf Läufe | 5× 11/11, alle Exit 0 (Last 0.10–0.30) |
| Matrix r2 | 10/10, Exit 0 |
| Gegenprobe alte `common.py` | getrennt, Abschnitt 8: erwartete synthetische Sperre gemessen, kein PASS |
| N-H1-9 Mehrfachläufe | Abschnitt 8: je Stand 10× E1 + 10× Relais, alle Exit 0 |

## 11. Nicht gemessen, Funktionsverluste, offene Punkte

**Nicht gemessen (ausdrücklich, kein PASS):**
- **IPv6** (`[::1]`, IPv6-Sites): Kernel ohne IPv6; die Fälle sind INVALID bzw. mit `H1N_ACCEPT_NO_IPV6=1` als „NICHT
  GEMESSEN“ ausgewiesen. Die Grenze arbeitet mit Domainnamen (`requestDomains`/`excludedRequestDomains`); eine IP-Freigabe
  ist ihre eigene „Site“.
- **NTLM/Negotiate/Kerberos, Proxy-Authentifizierung** (kein authentifizierender Proxy im isolierten Netz;
  `Proxy-Authorization` wird beim Server nur als ja/nein protokolliert). Die Sperrgrenze blockiert den Schritt unabhängig vom
  Anmeldeschema; der Nachweis gilt aber nur für Basic (vorab, nach 401) und Digest.
- **Echter Firefox**: nur Node-Modell (`h1n_bridge_boundary_check.js firefox/background.js`, `ff_net_check.js`). Firefox
  bleibt gesperrt.
- **Physische Touch-Geräte**: alle Taps sind echte Browser-Eingaben in Desktop-Chromium (mobile Emulation, `has_touch`,
  Playwright-Maus, `isTrusted`) und **als emuliert gekennzeichnet**; physische Zielgeräte bleiben Gate-2-Pflicht.
- **Ungeprüfte UI-Zweige (N-H1-8)**: alle vier Texte von `hdlDiagErr` („nicht zulässig (in diesem Kontext)“,
  „gesperrt (Netzschutz)“, „Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt“, „Netzwerkfehler“) sind nur im
  Node-Prüfer an der aus `src/080` extrahierten Funktion geprüft (`h1n_bridge_boundary_check.js`), **nicht in der echten
  Diagnose-Oberfläche** ausgelöst. In echten Browsern gemessen ist nur die Brückenseite: Diagnose C im eingebetteten Fenster
  bzw. ohne klaren Sitzungswunsch → keine Anfrage und Ablehnungsmeldung (N4), gesperrte Weiterleitung → Fehler ohne Status
  (N1/N2). Die Diagnose-Oberfläche als Ganzes deckt `a_diag_ui_e2e.py` (Audit, 11/11) ab, aber keinen dieser Fehlerzweige.
  Ebenso nicht in der echten UI: „Schutzregeln konnten nicht zurückgesetzt werden“ (Reset-Fehler; nur Modell und Mutation
  M9/H1N-RESET), Firefox-UI.
- Echte Websites, echte Anmeldungen: nicht verwendet (Auftrag).

**Funktionsverluste (bewusst, fail closed):**
1. Angemeldete Kadri-Anfragen (Sitzungszwecke, nur Erstkontext) folgen keiner Weiterleitung mehr auf eine **andere Site** oder
   ein **anderes Schema** derselben Site: der Aufrufer erhält „Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt“.
   Betroffen z. B. Untertitel/„Hier speichern“ einer angemeldeten Seite, deren Datei per Weiterleitung auf einem CDN einer
   anderen registrierbaren Domain liegt. Anonyme Zwecke sind nicht betroffen (folgen weiter, ohne Anmeldung).
2. Firefox: angemeldete Anfragen folgen gar keiner Weiterleitung (`redirect:'error'`), auch nicht derselben Site.
3. Typprobe unverändert ohne Folgeschritt (`redirect:'error'`, schon vor H1-NOGO).
4. Während der Kopfphase einer angemeldeten Anfrage (unter `headerGate`, typ. < 1 s) sind Kadris **eigene** Abrufe auf andere
   Sites gesperrt; fremde Tabs und Service Worker sind nicht betroffen (N5 gemessen). Das `headerGate` serialisierte bereits
   vorher alle Kopfphasen; neu ist nur die Zeit für Setzen und Bestätigen der Regeln (ein `updateSessionRules` +
   `getSessionRules` je angemeldeter Anfrage und je Reset).

## 12. Abweichungen vom Auftrag bzw. von Vorhersagen

- **Verworfener Mutationslauf an `e040be7`**: der Kontrolllauf zeigte drei Prüferprobleme (Abschnitt 5, `77b49a0`). Alle
  Mutationen, Y und Z liefen danach vollständig neu am Endstand; der alte Lauf ist nicht Teil der Zählung (Protokolle getrennt
  aufbewahrt, nicht ausgewählt).
- **H1N-PRESEND** war als möglicherweise äquivalent vorhergesagt (redundante Abbruchprüfung), wurde aber von `h1nb`
  („Porttrennung beim Setzen …“, strenger: `fetch` nie aufgerufen) erkannt – Vorhersage falsch, Ergebnis so berichtet.
- **Z4** (Audit) bleibt am Endstand unerkannt: `fetch` ohne `AbortSignal` ist durch die Abbruchprüfung unmittelbar vor `fetch`
  gedeckt (redundante Grenze). Deshalb zusätzlich H1N-Z4x (beide Stellen entfernt) – erkannt.
- **Originale Auditprüfer am Endstand nicht grün** (`a_bridge_probe` 90/97, `a_hops`/`a_auth_redirect*` mit INVALID,
  `x_bridge_audit` 10/14): Vertragsänderungen N-H1-1/5/6; die Ports sind getrennt und begründet (Abschnitt 7), die Originale
  wurden nicht angepasst.
- Referenzzahlen: Nenner weichen dort ab, wo neue harte Fälle hinzukamen (z. B. Brücke 141→145, h1ck 76→80); keine Zahl wurde
  angeglichen.

## 13. Commits

| # | Commit | Inhalt |
|---|---|---|
| 1 | `3bd7498` | Rotnachweise: Hop-Server, Echtbrowser-Matrix N1–N8, UI-Taps, Brückenmodell, Wächter/Bau |
| 2 | `9334979` | Grenze N-H1-1/N-H1-7 (Sperrregeln 82–84, Bestätigung, Abbruch vor `fetch`, Firefox `redirect:'error'`) |
| 3 | `dcd4b23` | Lebenszyklus/Scope/Diagnose N-H1-4/5/6/8 |
| 4 | `2229927` | Wächter und Bau N-H1-2/3 |
| 5 | `e040be7`, `5c07b26`, `77b49a0`, `ba409b1` | Teststabilität N-H1-9, Mutationsprüfer, Ports; Nachträge PRESEND/Z4x, Prüferkorrekturen nach dem Kontrolllauf, EMPTYx |
| 6 | Berichtscommit | dieser Bericht |

Abweichung von §9: Commit 5 besteht aus vier Commits, weil sich Prüferkorrekturen und Mutantennachträge erst aus den
Läufen ergaben; jeder ist einzeln begründet. Kein Force-Push, nur `fix/p0-hardening-h1-nogo`.

## 14. Reproduktion

```
git clone https://github.com/Owndot/Kadri && cd Kadri && git checkout fix/p0-hardening-h1-nogo
node tools/build.js --test --test-firefox
# Entwicklerprüfer (im isolierten Netz: unshare -n + Loopback, Proxy-Variablen entfernt)
node tests/h1n_bridge_boundary_check.js chrome/background.js; node tests/h1n_bridge_boundary_check.js firefox/background.js
node tests/h1n_guard_build_check.js .
KADRI_EXT=dist/test H1N_ACCEPT_NO_IPV6=1 xvfb-run -a python3 tests/test_h1n_redirect_boundary_ext.py
KADRI_EXT=dist/test xvfb-run -a python3 tests/test_h1n_redirect_ui_ext.py
# Auditprüfer portieren (Original bleibt unverändert, Prüfsummen werden geprüft)
python3 tests/h1n_ported/port_audit.py <audit>/docs/handoffs/audit-p0-hardening-h1-cookie-context <wegwerfordner>
# Mutationen (Wegwerf-Worktrees unter AUDIT_DIR/mut, Erkennung = benannte Zusicherung OK in CTRL und FAIL im Mutanten)
AUDIT_DIR=<dir> H1_END=<endstand> python3 tests/h1n_mutation_check.py CTRL ALL; … EVAL
```

---

**STOP.** H1 bleibt NO-GO bis zum unabhängigen Re-Audit. Firefox bleibt gesperrt, Gates 2–4 bleiben gesperrt. Dieser Bericht
ist keine Abnahme.
