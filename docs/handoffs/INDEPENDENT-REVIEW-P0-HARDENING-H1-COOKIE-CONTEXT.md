# Unabhängiges Audit H1 – P0-Härtung Cookie-/Sitzungskontext (P2-2, P3-2, P3-1)

**H1-Abnahme: NO-GO.**

Geltungsbereich der Entscheidung: Chrome/Chromium-Erweiterung (Manifest V3) am veröffentlichten Stand
`dc5ddf799fb6cf28dc35cb31f4c8da82510191cc` (Produkt-/Teststand `800254616ac5e31247f694dba71970dcbf3ab715`, Basis
`e5ec02f8c32ebb83391202638be2ab54d209f9e2`), Desktop, geprüft mit Chrome for Testing 158.0.8127.88. Firefox wurde nicht in
einem echten Browser geprüft (nur Hintergrundcode im Nachbau) und ist damit **für H1 nicht abnahmefähig (Plattformsperre)**.
Touch/Android nicht geprüft.

**Grund (blockierend, N-H1-1):** Die zentrale Sitzungsgrenze erfasst die vom Browser selbst verwaltete **HTTP-Anmeldung**
(Anmeldecache, z. B. Basic) auf **Weiterleitungsschritten** einer angemeldeten Anfrage nicht. Gemessen am echten Chromium mit
lokalen Fixtures, über die Testbrücke **und über die echte Produktoberfläche** (geschlossenes Shadow-DOM, echte Eingabe,
Untertitel):

| Weiterleitung einer Sitzungsanfrage (Erstkontext https, Zweck `subtitle`) | Basis `e5ec02f` | Ende `dc5ddf7` | H1-Vertrag |
|---|---|---|---|
| https A → **http A** (Anmeldung der http-Origin hinterlegt) | Cookies **und** Authorization im Klartext | Cookies entfernt (Regel 81), **Authorization im Klartext** | „Regel 81 entfernt Cookie/Authorization auf `http://`-Schritten“ – **nicht erfüllt** |
| https A → **https B (fremde Site)** (Anmeldung für B hinterlegt) | keine Cookies, **Authorization von B** | keine Cookies, **Authorization von B** | „Cookies/HTTP-Anmeldung nur … Ziel derselben Site“ – **nicht erfüllt** |
| https A → https www.A (dieselbe Site, Positivkontrolle) | Authorization | Authorization | erlaubt |
| direkte Anfrage A-Dokument → B (anonym) | kein Authorization | kein Authorization | erfüllt |

Ursache: Die Sitzung wird per `fetch(…, { credentials: 'include', redirect: 'follow' })` geöffnet; den Weiterleitungsschritten
werden die Cookies von DNR-Regel 80/81 entfernt, die HTTP-Anmeldung aus dem Anmeldecache hängt Chrome aber erst im
Netzwerkstapel an – `modifyHeaders` erreicht sie nicht (gemessen: Regel 80/81 aktiv, Cookies weg, Authorization da). Der
Befund ist **vorbestehend** (an der Basis identisch), wird von H1 aber ausdrücklich als behoben beschrieben und betrifft genau
den Auftrag P2-2 („Sitzung … HTTP-Anmeldung“). Nach dem Auftrag („ein verbleibender Credential-Abfluss ist nicht wegen der
DASH-Sperre akzeptabel“) ist das ein Abnahmehindernis. Die übrigen Prüfungen zu P2-2 (Cookies), P3-2 und P3-1 sind am Endstand
grün (Einzelheiten unten); die Entwicklerwerte und alle 76 Entwicklermutationen wurden reproduziert.

Einordnung (Referenzmessung `a_auth_reference_e2e.py`, ohne Kadri): Eine https-Seite A kann B's hinterlegte Anmeldung selbst
mitsenden lassen (`fetch` no-cors/cors, `<img>` → Authorization bei B), die Antwort aber ohne CORS-Freigabe nicht lesen; einen
http-Abruf kann sie per `fetch` nicht auslösen (gemischter Inhalt blockiert, kein Abruf). Kadri fügt also hinzu: (a) den
**Klartext-Versand** der Anmeldung aus einer https-Seite heraus und (b) eine **von A gesteuerte, angemeldete Anfrage an B,
deren Antwort die Erweiterung ohne CORS liest und verarbeitet** (Untertitel, Speichern, Typ-/Anhangprüfung). Ob Inhalte dieser
Antwort für A beobachtbar werden, wurde nicht geprüft. Bei integrierter Anmeldung (NTLM/Negotiate an Intranet-Namen) wäre
dieselbe Ursache zu erwarten (nicht gemessen). Schwere daher **mittel bis hoch**; blockierend, weil genau diese Grenze
Gegenstand von P2-2 ist und der Entwicklerbericht sie als geschlossen ausweist.

Minimale Korrektur (Vorschlag, nicht umgesetzt): Für Sitzungsanfragen jeden Weiterleitungsschritt, der Schema oder Site der
Sitzung verlässt, **vor dem Senden abbrechen** statt Köpfe zu streichen – z. B. während der (bereits serialisierten)
Kopfphase einer Sitzung zusätzlich eine DNR-**block**-Regel für eigene Anfragen (`OWN`) mit `excludedRequestDomains =
credSites` und Regel 81 als **block** statt `modifyHeaders` (Helfer-Kanal 127.0.0.1 ausnehmen); oder Sitzungsanfragen mit
`redirect: 'manual'/'error'` und jeden Schritt erneut über `sessionAllowed` führen. Dazu ein Regressionsprüfer mit im Browser
hinterlegter HTTP-Anmeldung (wie `pruefer/a_auth_redirect_e2e.py`, `pruefer/a_auth_redirect_ui_e2e.py`).

---

## 1. Auftrag, Grenzen, Vorgehen

Unabhängige Prüfung (kein Implementierer) von H1 gegen den H1-Auftrag und die früheren unabhängigen Audits. P0-A bleibt
wirksam, P0-B bleibt abgenommen. Keine Produktcode- oder regulären Teständerungen, kein PR/Merge/Force-Push/Release/Beta/
Installationspaket, keine H2-/P0-C-/P1-Arbeit; Gates 2–4 bleiben unabhängig vom Ergebnis gesperrt. Alle Versuche nur mit
synthetischen lokalen Fixtures (Hosts `*.audit-a.test`/`*.audit-b.test`/`*.kadri-*.test`/`127.0.0.1`/`localhost`, im Browser per
`--host-resolver-rules` auf 127.0.0.1, Netz-Namespace ohne Außenverbindung), Zugangsdaten nur `audit:audit` lokal. Gezählt
werden serverseitig nur Cookie-**Namen**, Anwesenheit von Authorization und Anfragezahlen. Eigene Prüfer und Mutationen nur in
Wegwerf-Arbeitsbäumen bzw. diesem Auditordner. Ein Timeout, Absturz, nicht erreichter Fall oder unvollständiger Lauf gilt
weder als PASS noch als Rotnachweis (eigene Prüfer: `INVALID`, Exit 3; Entwicklerprüfer: Exitvertrag aus `tests/common.py`).

Umgebung: Linux-Container, Chrome for Testing 158.0.8127.88 (`/opt/pw-browsers/chromium`), Node v22.23.5, Python 3.13.18,
Playwright (Python) 1.65.3, Java/javac, ffmpeg; jeder Browserlauf in eigenem Netz-Namespace (`werkzeuge/ns.sh`: `unshare -n`,
nur `lo`, Proxy-Variablen entfernt). Helfer: gepinnter Desktop-Kanal-Harness aus `Owndot/video-assistent-helper` @
`6e553fcb82b437ce0be487233dd35f41958bade6` (unverändert gebaut mit dessen `tests/java/channel/build.sh`).

## 2. Stand, Herkunft, Reproduktion des Baus

- Frischer Abruf: `dc5ddf7` = `fix/p0-hardening-h1-cookie-context`; Kette `e5ec02f → f27f257 → 3d8dc3e → 44c0e8a → 8a0e3e3 →
  f21c530 → 8002546 → dc5ddf7` linear; `8002546..dc5ddf7` ändert nur `docs/handoffs/P0-HARDENING-H1-COOKIE-CONTEXT.md`.
  Bäume: `dc5ddf7` `70df8685…`, `8002546` `ed63a1e9…`, `e5ec02f` `df3ea918…`. 25 geänderte Pfade Basis→Ende (Produkt:
  `chrome/background.js`, `chrome/prelude.js`, `firefox/background.js`, `src/080`, `src/090`, `src/100`, `src/130`, `src/210`,
  `src/260`, `tools/artifact-guard.js`, `tools/build.js`; sonst Tests und Bericht). Keine DASH-Datei geändert (`src/038`,
  `039`, `046`, `060`, `105` identisch).
- Bau reproduziert, SHA-256 = Entwicklerangaben: Ende `chrome/content.js` `bae5f857…`, `chrome/background.js` `d6c07471…`,
  `test/content.js` `8fc7aa1f…`, `firefox/content.js` `c087b14e…`, `firefox/background.js` `f5bb1057…`; Basis
  `chrome/content.js` `baeacb63…`, `chrome/background.js` `de137bda…`, `test/content.js` `1a2dbb41…`, `firefox/content.js`
  `81c9dcc2…`, `firefox/background.js` `b1f9b09f…`. Wächter: `dist/chrome`, `dist/firefox` Exit 0; `dist/test`,
  `dist/test-firefox` Exit 1.
- Auditpakete der Vorgänger aus den Audit-Refs exportiert und gegen deren `SHA256SUMS` geprüft (P0-B-Pakete OK; das P0-A-
  Paket `fee02fc` hat keine Prüfsummen – Prüfer über Git-Blob-IDs identifiziert, Kopien `x_bridge_audit.js`/`x_audit_ext.py`
  gegen die Prüfsummen des P0-B-Pakets bestätigt).

## 3. Grundlinie, Reproduktion der Entwicklerwerte, Testintegrität

| Prüfer | Basis (`f27f257` = Basisprodukt + Tests aus Commit 1) | Ende `dc5ddf7` | Entwicklerangabe |
|---|---|---|---|
| `h1_bridge_context_check.js chrome/background.js` | 69/209 | 209/209 | 69/209 → 209/209 ✓ |
| `h1_bridge_context_check.js firefox/background.js` | 28/200 | 200/200 | 28/200 → 200/200 ✓ |
| `h1_artifact_guard_check.js` | 5/27 (Wächter fehlt) | 26/26 | ✓ (27. Zusicherung nur ohne Modul) |
| `guard_check.js`, `type_probe_bridge_check.js` | 23/23, 55/55 | 23/23, 55/55 | ✓ |
| `test_h1_cookie_context_ext.py` | 37/80 (43 FAIL) | 80/80 | ✓ |
| `test_h1_trusted_tap_ext.py` | 7/10 (3 synthetische Klicks öffnen die angemeldete Probe) | 10/10 (Kontrolllauf der Mutationen) | ✓ – ein eigener Einzellauf unter Last endete 9/9 + 1 INVALID (Relaisfall nicht erreicht, Exit 2) |

Testintegrität: Die Änderungen an bestehenden Prüfern (`guard_check.js`, `type_probe_bridge_check.js`, vier
`test_p0a_*_ext.py`/`test_p0b_m9_*`, `auth_probe_servers.py`, `common.py`) stellen vollständige Absenderangaben bzw. echte
Eingaben her (`real_tap`: Knopfmitte über CDP `DOM.getDocument(pierce)` + `DOM.getBoxModel`, dann echte Maus); keine
Zusicherung wurde gelockert. `real_tap` liefert `False`, wenn der Knopf nicht erscheint; `open_player` läuft dann in seine
Zeitgrenze (kein PASS). `test_p0a_auth_nogo_ext.py` bricht ohne erreichten Knopf ab. Beobachtung: unter Parallel-Last melden
`test_p0a_auth_nogo_ext.py` und `test_h1_trusted_tap_ext.py` gelegentlich INVALID („Knopf nicht erreicht“); im
Mutations-Kontrolllauf folgte im selben Fall zusätzlich ein FAIL (`nogo` 18/19). Wiederholung einzeln: 19/19. Der Exitvertrag
hält (nie PASS bei INVALID).

Alte Eingabemethode / MP4-Harness: `test_mp4.py` (seit der Basis unverändert) am Endstand mit der **Basis-`common.py`**
(`HTMLElement.click()`): siehe §10 (`mp4orig`). Positiv-/Negativkontrolle im Netz für das angemeldete MP4 (403 ohne Cookie):
eigener Prüfer `a_tap_synth_e2e.py` (Testfassung, offenes Shadow-DOM, Seitenskript erreicht Kadris Knopf): synthetisches
`click()`, `dispatchEvent(click)`, Zeigerfolge, Tastaturereignisse → **keine** angemeldete Probe (Ende 5/5); echter CDP-Klick
→ genau eine Probe (Range 0-4095, Cookies) und Wiedergabe. Basis: drei synthetische Varianten lösen die angemeldete Probe aus
(2/5). Damit ist der Abbruch des alten Harness beim angemeldeten MP4 durch die fehlende echte Eingabe (keine Anmeldung →
403) erklärt, nicht durch einen anderen Fehler.

## 4. P2-2 – zentrale Sitzungsgrenze

Geprüfter Code: `chrome/background.js` `senderDocument`, `firstPartyContext`, `sessionAllowed`, `SESSION_PURPOSES`
(`media-type-probe`, `diagnose` = refuse; übrige anon), `CRED_HEADERS`, `guard()`, `typeProbeRefusal`, Regel 80/81,
`netGuard`, Kopf-Tor; `chrome/prelude.js` (Zweck aus fester Liste, `anonymous` als `!!`).

**Eigener Brückenprüfer `a_bridge_probe.js`** (echter Hintergrundcode in eigener vm-Welt, eigener Browser-Nachbau, jede
asynchrone Stelle steuerbar): Ende **97/97** (Basis 20/97). Abgedeckt: alle Zwecke positiv; ~31 Absender-Negativfälle
(Typ/Wert von `frameId`, `tab.id`, `tab`, `tab.url`, `documentLifecycle` fehlt/`Active`/prerender/cached/pending_deletion,
`origin` mit Schrägstrich/Großschreibung/`"null"`/fehlt/http statt https/andere Origin derselben Site, `sender.url` Objekt/
fehlt/blob:/about:blank/data:, `sender.id` fremd/fehlt, Tab-Adresse andere Origin/http, iframe) – je auch Diagnose C: kein
Abruf; Zweck-Verwechslungen (Array, Groß-/Leerzeichen, `__proto__`, `constructor`, `hasOwnProperty`, null, Zahl, Objekt, fehlt
→ anonym); Ziel mit Zugangsdaten in der URL, https→http-Ziel, fremde Site, PSL (`github.io`); Aufrufer-Köpfe in jeder
Schreibweise; Porttrennung an jeder `await`-Stelle; Nebenläufigkeit; DNR-Fehler beim Setzen/Zurücksetzen; SW-Neustart mit
verwaisten Regeln. Firefox: 2/2 (Basis 0/2).

**Echter Browser, Testbrücke (`a_hops_e2e.py`, eigener https/http-Server):** Ende **35/35**, Basis 32/35 (die drei FAIL der
Basis = Cookies auf dem http-Schritt). Cookie-Matrix: `lax`, `strict`, `dflt` (Domain), `nonesec` (SameSite=None; Secure),
`hostonly`, `__Host-`; Positivkontrolle (Erstkontext https → dieselbe Site: lax/strict/dflt/nonesec, kein hostonly);
anonym ohne Cookies; Nebenläufigkeit Kopf-/Körperphase (M9); Navigation (BFCache-Kandidat, neue Origin-gleiche Seite) →
wartende Anfrage nie gesendet; SW-Neustart → keine hängende Regel. Zusatzlauf mit Cookies **und** HTTP-Anmeldung auch für
Site B (`AUD_B_COOKIES=1`, `a_hops_e2e_bcookies-*.txt`): B-Cookies auf keinem Schritt (Regel 80 wirkt), aber
**Authorization von B auf jedem Weiterleitungsschritt über B** (Ende 36/40, Basis 33/40) → N-H1-1.

**Echter Browser, Produktfassung (`a_prod_ui_e2e.py`, nur echte Eingaben):** Ende **11/11**: keine Testbrücke/Markierung/
offenes Shadow-DOM/Globale zur Laufzeit; „Untertitel“ und „Hier speichern“ im Hauptfenster mit Cookies
(dflt, lax, nonesec, strict), in iframe A unter B und im Origin-gleichen iframe ohne Cookies. Basis 9/11 (iframe A unter B
sendet Cookies – ursprünglicher Befund reproduziert).

**Diagnose-UI mit kontrolliertem Helfer-Fehler (`a_diag_ui_e2e.py`):** gepinnter Helfer, Server antwortet dem Helfer 404,
dem Browser 200; echter nativer Dialog. Ende und Basis je 11/11: Helfer ohne Cookies; Bestätigung JA → genau drei
Vergleichsabrufe, A/B ohne Cookies, C genau einmal mit Sitzungs-Cookie, Diagnose „C mit Browsersitzung HTTP 200“;
Bestätigung NEIN → nur A/B; fremde Hauptseite → keine Anfrage mit Cookies. Diagnose **im iframe über die UI nicht geprüft**
(Relais-Oberfläche; Brückenebene abgedeckt: `a_bridge_probe` iframe/Fremdkontext → Diagnose C kein Abruf; Entwicklerprüfer
`h1ctx`/`h1ck`).

**HTTP-Anmeldung (`a_auth_redirect_e2e.py`, `a_auth_redirect_ui_e2e.py`):** siehe Kopf (N-H1-1). Ende 5/7 bzw. 3/5, Basis
gleich; Kontrollen (Anmeldung hinterlegt, Positivkontrolle dieselbe Site, direkter Fremdabruf ohne Authorization) grün.

Nicht eigens geprüft: Browsereinstellung „Drittanbieter-Cookies blockieren“; partitionierte Cookies (CHIPS) nur über den
reproduzierten Entwicklerprüfer (80/80).

## 5. Weiterleitungen, Regeln 80/81, Lebensdauer

- Regel 81 (`^http://`, `requestDomains` = Site, `OWN`, Priorität 31) steht nur während der Kopfphase einer https-Sitzung,
  fehlt bei http-Dokumenten, wird nach dem Kopf und nach SW-Neustart entfernt (`a_bridge_probe`, `a_hops_e2e`,
  `a_swstop_e2e.py` 6/6: Worker per CDP während der Kopfphase gestoppt; Regeln bei gestopptem Worker aus der Manifestseite
  gelesen, ohne ihn zu wecken; erste Anfrage nach dem Neustart B→A ohne A-Cookies, keine Regel 81/Ausnahme).
- Je Schritt gemessen: https→http Cookies ∅; https→https dieselbe Site mit Sitzung; fremde Site ∅; mehrere Schritte dieselbe
  Site mit Sitzung; A→B→A bzw. https→http→https: Rückkehrschritt wieder mit Sitzung (dieselbe Site – im Vertrag, Härtung
  möglich); http-Dokument http→https: Secure-Cookie `nonesec` auf dem https-Schritt (Info). **Cookies: Vertrag erfüllt.
  HTTP-Anmeldung: nicht erfüllt (N-H1-1).**
- M9 (27/27) und Körperphase: während des Körpers keine Ausnahme/Regel 81; zweite Anfrage aus Tab B läuft tatsächlich
  währenddessen und trägt keine A-Cookies.
- Abbruch zwischen Freigabe und Senden: Trennung während Reservierung, DNR-Installation, Referer-Regel und am Kopf-Tor →
  nie gesendet (fetch mit abgebrochenem Signal); Regeln danach in Grundstellung.

## 6. P3-2 – Absender-/Dokumentbindung

- Dokumentadresse nur aus `sender.url` (kein Rückfall auf `tab.url`), Origin-Abgleich, aktiver Lebenszyklus, Hauptfenster,
  Tab-Origin = Dokument-Origin: alle Negativfälle grün (§4).
- `documentId` wird **nie ausgewertet** (fehlend/Zahl/leer → Sitzung wie vollständig, INFO). Eine ausnutzbare Folge wurde nicht
  gefunden: Port.sender ist ein Schnappschuss beim Verbindungsaufbau; Navigation zu fremder Site (BFCache-Kandidat,
  `back_forward`) und zu einer neuen Origin-gleichen Seite → die wartende Anfrage des alten Dokuments wird nie gesendet
  (Porttrennung bricht ab; `a_hops_e2e`). Info N-H1-5.
- `anonymous` mit Nicht-Boolean (`"true"`, `1`) gilt als Sitzungswunsch – nur über eine direkte Portnachricht erreichbar
  (die Prelude setzt `!!`); Info N-H1-6.

## 7. P3-1 – echte Nutzerinteraktion, Produktartefakte

- Echte Tab+Enter-Navigation und echte Maus → genau eine angemeldete Probe (0-4095) + ein Erstkontext-player-resolve,
  tatsächliche Wiedergabe; synthetische Seitenereignisse (Host-Klick, Tastatur) vorab → keine Probe (`a_prod_ui_e2e`).
  Testfassung, Seitenskript direkt auf Kadris Knopf (offenes Shadow-DOM): keine Probe (`a_tap_synth_e2e` 5/5; Basis 2/5).
- Produktfassung zur Laufzeit ohne Testöffnung (s. §4).
- Artefaktwächter (`a_guard_edges.js`, 19/20 + 15 INFO): fail closed beim Bau (Bau 2 Abbruch, `dist/chrome` entfernt; Bau 3
  Wächter wirft → Exit ≠ 0). **FAIL: leere `content.js` (0 Byte) → „SAUBER … geschlossenes Shadow-DOM“, CLI Exit 0**
  (`if (content)` überspringt die Zählprüfung; N-H1-2). Grenzen des Musterscanners (INFO, Geltungsbereich): Klammerschreibweise
  `el["attachShadow"]`, `DATA-KADRI-TEST`, `dataset.kadriTest`, umbenannte Brücke, `page.js` mit `{delegatesFocus, mode}`,
  `.mjs`-Inhaltsskript, Manifest mit fehlender Datei oder ungültigem JSON. Bauhygiene (N-H1-3): nach Abbruch bleiben ZIPs,
  `dist/firefox`, `dist/test` des Vorlaufs liegen; nach Wächter-Ausnahme bleibt eine ungeprüfte `dist/chrome` liegen (Exit ≠ 0).

## 8. Firefox

Kein Firefox im Container; **echter Firefox nicht geprüft → Plattformsperre für die Firefox-Fassung**. Nachbau
(`a_bridge_probe.js … firefox`, Entwicklerprüfer 200/200): Firefox-Prelude gibt keinen Zweck weiter → jede Brückenanfrage
anonym; `onBeforeSendHeaders` entfernt Cookie/Authorization auf https→http und fremder Site. Ob Firefox die HTTP-Anmeldung aus
dem Anmeldecache vor `onBeforeSendHeaders` anhängt (N-H1-1 analog), ist ungeprüft. Latent (N-H1-4): Diagnose C (`anonymous:
false`, ohne Zweck) läuft in Firefox anonym und würde als „mit Browsersitzung“ beschriftet; nicht erreichbar, solange Firefox
keinen Helfer-Kanal hat.

## 9. Mutationen

**76 Entwicklermutationen** (`tests/h1_mutation_check.py`, unverändert; frischer CTRL am veröffentlichten Stand, drei
getrennte Netz-Namespaces, danach `ORIG` und `EVAL`): **69 erkannt, 7 nicht erkannt (M2, M8, M10, MA3, P7a, P8b, H1-S1)** –
Diff-SHA-256, Aktivierung, Erkennung und Aufräumen **identisch** mit der Entwicklertabelle; jede benannte Zusicherung im CTRL
OK. `ORIG`: Originaltexte der Ports im Endstand nicht mehr vorhanden (M8 Teil 2, MB2, MA3, MA5 Teil 1). CTRL-Besonderheit:
`nogo` 18/19 (INVALID + FAIL im Fall „B-2 positiv: eingebettet, öffentliche MP4“, Last), außerhalb benannter Zusicherungen.

Überlebende: M2, M8, M10, H1-S1, MA3 entfernen je **eine** von mehreren gleichwirkenden Schichten (Site-/Schema-Prüfung in
`typeProbeRefusal`/Inhaltsskript vs. `sessionAllowed` + `guard()`; `'null'`-Origin vs. Origin-Abgleich). Eigener Brückenprüfer
auf jedem dieser Mutanten: 97/97 und INFO identisch zum Endstand (konsistent mit Redundanz, kein Äquivalenzbeweis); die
kombinierten Mutanten M2x, M8x, M10x, H1-S1g, H1-O1 werden erkannt. P7a ist textgleich mit Y7 (`463c2cc4…`) und wird vom
Auditprüfer `yb4` erkannt; P8b (DASH, von H1 unberührt) bleibt wie in P0-B **nicht als äquivalent bewiesen**.

**Y1–Y9** (originaler `y_own_mutations.py` des P0-B-Re-Audits, Prüfsummen OK): Y1–Y8 über die Auditzusicherungen erkannt, Y9
über `b3dev` „B3-22“ (Auditzusicherung `yb3` C5 bleibt OK) – Diff-SHA-256 aller neun identisch mit dem P0-B-Re-Audit; CTRL
`yb3` 14/16, `yb4` 21/22 (bekannt). `yb4` brauchte eine Browserzuordnung (Playwright 1.65 erwartet `chromium_headless_shell-1255`
→ vorhandene 1243 per `PLAYWRIGHT_BROWSERS_PATH`); erster Lauf ohne Zuordnung abgestürzt und verworfen, CTRL+Y5–Y7 wiederholt.

**Eigene H1-Mutationen Z1–Z13** (`pruefer/z_own_mutations.py`, nur eigene Prüfer, Wegwerf-Worktree, Ersetzung genau 1×, Bau,
Aktivierung in Quelle **und** gebautem Artefakt, CTRL OK → Mutant FAIL einer vorab benannten Zusicherung, Aufräumen):

| ID | Kategorie | Mutation | Diff-SHA (16) | erkannt durch |
|---|---|---|---|---|
| Z10 | Dokument/Lebenszyklus | nur `prerender` abgelehnt | `70b4d94708e8f9d7` | probe: cached/pending_deletion/fehlt |
| Z11 | anonyme Ablehnung | `diagnose: 'anon'` | `76f3bd1c76a797b6` | probe: Diagnose C kein Abruf |
| Z3 | Regel-81-Aufräumen | netGuard entfernt/prüft 81 nicht | `45ed4e1b7199b507` | probe: Neustart hängende Regel 81 (sicherheitlich neutral: 81 streicht nur) |
| Z12 | Weiterleitung/Regel 81 | 81 nur für http-Dokumente | `34a90ede3293ab27` | probe + hops https→http Schritt 2 |
| Z4 | Abbruch zwischen Freigabe und Senden | fetch ohne AbortSignal | `6a6ef971e033c3ef` | probe: Trennung während/nach DNR-Installation |
| Z13 | Quellbindung echter Tipp | `userTap: trusted !== undefined` | `1853719902b085d9` | tap: synthetisches click()/dispatchEvent |
| Z8 | Absenderbindung | Tab-Origin-Abgleich → `true` | `d5abe51d63094a93` | probe: Tab andere Origin, about:blank |
| Z7 | Artefaktwächter | offenes Shadow-DOM nur mit `'open'` | `030c20633db2d8ac` | guard: sub.js `mode:"open"` (s. u.) |
| Z1, Z2, Z5, Z6, Z9 | – | byte-gleich mit H1-L1, H1-G3, H1-R1, H1-I1, M9b | – | unabhängig durch eigene Prüfer erkannt |

Alle 13 erkannt (8 textlich neue). Z7 überlebte zunächst: in `content.js` fängt die Zählprüfung `mode:"open"` redundant ab;
der eigene Prüfer bekam daraufhin den Fall „sub.js mit `mode:"open"`“ (ohne Zählprüfung) – frischer CTRL, Z7 erneut: erkannt.
Für N-H1-1 gibt es keine Produktstelle zu mutieren; `a_auth_redirect_e2e.py` ist an Basis und Ende rot.

## 10. Regression (Endstand, ein Netz-Namespace, seriell)

Ausführung: `werkzeuge/regress-h1.sh` (Endstand) und `werkzeuge/regress-base.sh` (Basis), danach `werkzeuge/regress-nachlauf.sh`.
Alle Läufe einzeln und nacheinander in einem eigenen Netz-Namespace (`ns.sh`: nur Loopback, Proxy-Variablen entfernt). Protokolle
liegen unter `ergebnisse/regression/{end,base,end-nachlauf}/`, Zusammenfassungen unter `ergebnisse/regression/regr-*.txt`.
Bau des Endstands neu: `dist/chrome/content.js` `bae5f857…`, `background.js` `d6c07471…`, also gleich wie in Abschnitt 2.

| Bereich | Endstand | Basis | Bewertung |
|---|---|---|---|
| Komponenten (32 Prüfer) | 32/32, alle Werte wie erwartet | – | ok |
| `test_p0a_auth_nogo_ext` | 19/19 | 17/17 + 1 INVALID („Knopf nicht erreicht“) | ok; INVALID wie N-H1-9 |
| `test_p0a_auth_dnr_ext` | 5/5 | 5/5 | ok |
| `test_p0a_auth_type_probe_ext` | **Hauptlauf 31/34** (E1: kein einziger Abruf nach dem Tipp); Nachlauf ×3: 33/34 + 1 INVALID (E1-Gegenkontrolle ohne Probe), 35/35, 35/35 | 35/35 | **unbeständig, nur Fall E1**: es fehlt der erwartete positive Abruf, kein unzulässiger Abruf; s. N-H1-9 |
| `nocors` / `basic` / `mp4` / `hls` / `frame_ui` / `direct_dl` / `dash_bind` / `helper` | 2/2, 7/7, 143/143, 24/24, 61/61, 87/87, 30/30, 18/18 | – | ok |
| `s3d_dash_page` / `…_redirect` / `dash_dl` | 10/10, 17/17, 29/29 | – | ok |
| `test_p0b_m9_header_lifetime_ext` | 27/27 | 27/27 | ok |
| `test_h1_cookie_context_ext` / `test_h1_trusted_tap_ext` | 80/80, 10/10 | – | ok (Entwicklerangaben) |
| `test_dash_msg` | 20/23 | 20/23 (dieselben drei FAIL) | vorbestehend, außerhalb H1 |
| Gegenprobe `test_mp4.py` mit Basis-`common.py` | 53 OK, dann Zeitüberschreitung | – | wie erwartet: die Basisfassung klickt per `click()`, H1 verlangt einen echten Tipp |
| Produktfassung `test_p0a_auth_prod_ext` | 7/7 | 7/7 | ok |
| Python-Prüfer mit eigenem Abschluss (5) | alle exit 0; `exit_contract` 29/29, `dash_plan_helper` 565/565 | – | ok |
| Auditprüfer P0-A (`fee02fc`): `x_bridge_audit` / `x_audit_ext` | 14/14, 12/12 | 14/14, 12/12 | ok |
| Auditprüfer P0-B: `x_b1` | Hauptlauf: **nicht gelaufen** (exit 2, Datei fehlte im Scratch-Ordner); Nachlauf mit dem unveränderten Blob `f8a5fe1` aus `82ffe8c`: 70/70 | – | ok (Nachlauf) |
| Auditprüfer P0-B: `x_b2` / `x_b3` / `x_b4` | 26/26, 9/9, 81/81 | – | ok |
| Node (alle `tests/*_check.js`, `tests/channel/*_check.js`, 45) | 45 × exit 0, darunter `h1_bridge_context` 209/209, `h1_artifact_guard` 26/26, `guard_check` 23/23, `type_probe_bridge` 55/55, `confidential_names_check` PASS | `ff_net_check` 19/19 | ok |
| Playermatrix `s4a_dash_player_matrix` | Hauptlauf 256/346: **ungültig**, Fehler der Auditumgebung (s. u.); Nachlauf: 346/346 | – | ok (Nachlauf) |

Zur Playermatrix im Hauptlauf: Mein Spielerordner war ohne die von `npm pack` erzeugte Ebene `package/` entpackt. Die Matrix
erkennt das selbst („Fixtures und Player vollständig“ = FAIL). Alle 89 weiteren FAIL-Zeilen sind Folgefehler, weil kein Player
geladen wurde. Der Lauf zählt deshalb weder als PASS noch als Rotnachweis. Im Nachlauf lag derselbe Inhalt im richtigen Aufbau vor
(`<player>/package/` als Verweis auf den Ordner, Versionen 4.7.4 / 5.2.1 / 4.11.7 aus `package.json` bestätigt).

Zu `test_p0a_auth_type_probe_ext`: Von Basis zu Ende wurde der Prüfer von `HTMLElement.click()` auf einen echten Tipp an die
Knopfmitte umgestellt (`common.real_tap`). In den beiden roten Läufen gab es nach dem Tipp keinerlei Probe. Es erschien auch kein
unangemeldeter Seitenabruf, der einem Tipp folgen müsste. Das spricht für einen verfehlten oder zu frühen Tipp, nicht für eine
Produktsperre. Die Ursache ist nicht abschließend nachgewiesen; ich führe es als Unbeständigkeit des Prüfers (N-H1-9). In keinem
Lauf wurde ein Cookie oder eine Anmeldung unzulässig gesendet. Die beiden roten Läufe zählen weder als PASS noch als Rotnachweis. Die Funktionsaussage zu E1 stützt sich
auf die drei grünen Läufe (Entwickler-CTRL, Nachlauf 2 und 3) und auf die eigenen Prüfer (Abschnitte 5–7).

## 11. Befunde

| ID | Schwere | neu/vorbestehend | Reproduzierbarkeit | Reichweite | Auswirkung | minimale Korrektur |
|---|---|---|---|---|---|---|
| **N-H1-1** | **mittel bis hoch – blockiert H1** | vorbestehend (Basis gleich), von H1 als behoben beschrieben | deterministisch, Brücke und Produkt-UI, Basis und Ende | Chrome; jede Sitzungsanfrage (Erstkontext, freigegebener Zweck, Ziel derselben Site), deren Ziel weiterleitet; Voraussetzung: im Browser hinterlegte HTTP-Anmeldung für das Weiterleitungsziel | (a) Basic-Anmeldung der http-Origin im Klartext auf dem http-Schritt; (b) Anmeldung einer fremden Site B wird für eine von Seite A bestimmte Anfrage verwendet, Antwort liest die Erweiterung (CORS-frei) | Weiterleitungsschritte außerhalb Schema/Site der Sitzung vor dem Senden blockieren (DNR block während der Kopfphase oder `redirect: 'manual'/'error'` + erneute Entscheidung je Schritt); Regressionsprüfer mit hinterlegter HTTP-Anmeldung |
| N-H1-2 | niedrig | neu (Wächter neu) | deterministisch | Wächter-CLI/`productProblems` | leere `content.js` gilt als sauber (Bau schreibt nie leer) | leere/nur Leerraum-`content.js` als Befund; Manifestverweise prüfen |
| N-H1-3 | niedrig | teils vorbestehend | deterministisch | Bauablauf | veraltete ZIPs/`dist`-Ordner nach Abbruch; ungeprüfte `dist/chrome` nach Wächter-Ausnahme | `dist` zu Beginn leeren, in Temp bauen und erst nach Wächter verschieben |
| N-H1-4 | niedrig (latent) | neu | Nachbau | Firefox | Diagnose C anonym, Beschriftung „mit Browsersitzung“ | Firefox: Zweck weitergeben oder `diagnose` ohne Sitzung ablehnen |
| N-H1-5 | Info | neu | Nachbau | Chrome | `documentId` ungenutzt; keine Ausnutzung gefunden | optional binden |
| N-H1-6 | Info | neu | Nachbau | Chrome (nur interner Port) | `anonymous` nicht-boolesch = Sitzungswunsch | `m.anonymous !== false` → anonym |
| N-H1-7 | Info | vorbestehend | echt | Chrome | A→B→A / https→http→https: Rückkehrschritt wieder mit Sitzung (dieselbe Site) | optional: Sitzung nach Verlassen nicht wieder aufnehmen |
| N-H1-8 | Info | neu | echt | Chrome | Diagnose C im iframe: abgelehnt, Text „gesperrt (Netzschutz)“ | Text „nicht zulässig (eingebettet)“ |
| N-H1-9 | Info (Test) | – | unter Last, unbeständig | Entwicklerprüfer | INVALID „Knopf nicht erreicht“ (`nogo` Ende und Basis, `h1tap`); `test_p0a_auth_type_probe_ext` Fall E1 am Endstand 2 von 4 Läufen rot/INVALID (nach echtem Tipp keine Probe; nie ein unzulässiger Abruf); kein falsches PASS | Tipp erst nach stabiler Knopflage, Treffer per `elementFromPoint` prüfen, sonst INVALID statt FAIL |

## 12. Offen / unverändert

P2-1, P3-3, P3-4, H2/H3-Punkte, `test_dash_msg` 20/23 (außerhalb H1, `bc830c8`), N-B3-1, N-B3-2, N-B4-1, N-T-1, R-PERF,
`yb3` 14/16 und `yb4` 21/22 (bekannt) – von H1 unberührt, hier nicht neu bewertet. Nicht geprüft: echter Firefox, Touch/
Android, Diagnose-UI im iframe, Drittanbieter-Cookie-Sperre, andere HTTP-Anmeldeverfahren als Basic (Digest/NTLM/Negotiate –
dieselbe Ursache zu erwarten, nicht gemessen), ob Inhalte der Antwort einer Weiterleitung zu B für Seite A beobachtbar werden.

## 13. Redaktionen, Vertraulichkeit

- Ergebnisdateien: Container-Pfade durch `<S>` ersetzt (Heimpfad durch `<home>`). Zeilen, in denen die Java-Laufzeit beim Start
  die Proxy-/Optionsvariablen der Ausführungsumgebung (`JAVA_TOOL_OPTIONS`, `_JAVA_OPTIONS`) meldet, wurden durch
  `[redigiert: Proxy-/Laufzeit-Umgebungsmeldung der Java-Laufzeit]` ersetzt (`werkzeuge/pack.py`). `.log`/`.json` wurden in `.txt`
  umbenannt, damit `.gitignore` nichts ausblendet; `.gitignore` ist unverändert. Zeitstempel der lokalen Server sind belassen.
- Zugangsdaten nur synthetisch: `audit:audit` (lokale HTTP-Anmeldung der Fixtures, im Prüfercode; Ergebnisse zeigen nur
  `auth: true/false`), `user:pw` in nachgebauten URLs des Brückenprüfers (kein Netz), synthetische Cookie-Werte (z. B. `1`). Keine echten Tokens,
  Cookies, Proxy-Angaben oder Hosts. Nur lokale Testdomänen (`*.test`, `127.0.0.1`) und reservierte Namen (`*.example`,
  `*.invalid`). `github.io` erscheint nur als Public-Suffix-Fall im Nachbau ohne Netz (wie in `tests/h1_bridge_context_check.js`).
- Gemessen wurden ausschließlich Cookie-Namen, Anwesenheit von Authorization, Anfragezahlen.
- Repository-Prüfung `node tests/confidential_names_check.js` auf dem Auditbranch mit den vorgemerkten Auditdateien:
  `PASS: no confidential site name in 1769 tracked files`.
- Eigener Scan `werkzeuge/scan.py` über den Bericht und den gesamten Auditordner: 0 Treffer in 399 Dateien (einschließlich `SHA256SUMS`). Gesucht wurden die
  Werte von 11 geheimen bzw. umgebungsbezogenen Variablen der Ausführungsumgebung (zur Laufzeit gelesen, nie ausgegeben),
  E-Mail-Adressen, Container-/Heimpfade, Java-Proxy-Meldungen, Token-Formate, Basic-/Bearer-Werte und Hosts außerhalb der lokalen
  bzw. reservierten Namen. Ausnahmen stehen im Kopf von `scan.py`. Nicht als Muster gesucht wurden der Proxy-Host (Loopback-Adresse,
  also nicht vom Prüfwert `127.0.0.1` unterscheidbar) und der Rechnername (zwei Buchstaben); beide Werte enthalten nichts
  Vertrauliches. Die Commit-Nachricht wurde ebenso geprüft.
- `werkzeuge/pack.py` ist selbst redigiert (Scratch-Pfad als `<S>`). Zum erneuten Ausführen ist `S` anzupassen.

## 14. Auditordner

`docs/handoffs/audit-p0-hardening-h1-cookie-context/` – `README.md` (Aufruf, Zuordnung), `pruefer/` (eigene Prüfer),
`werkzeuge/` (Namespace, Suiten, Regression, Fixture-Generator), `ergebnisse/` (alle Ergebnisdateien `*.txt`), `mutationen/`
(Diffs Z1–Z13, Zusammenfassungen 76/Y/Z), `SHA256SUMS`.
