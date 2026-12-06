# Kadri – P0-Härtung H1: Cookie-Vertrauensgrenze und echte Nutzerinteraktion

Entwicklerbericht (Lead Developer), **keine Abnahme**. Gates 2–4 bleiben gesperrt; kein Gate-2-GO.
Branch `fix/p0-hardening-h1-cookie-context`, Basis `e5ec02f8c32ebb83391202638be2ab54d209f9e2`
(P0-B NO-GO-Korrekturen, Re-Audit `4d39227` PASS).

Umfang nur: **P2-2** (Cookie-Vertrauensgrenze aller Brückenzwecke), **P3-2** (fehlende/inkonsistente Absenderangaben,
Dokumentbindung), **P3-1** (echte Nutzerinteraktion, Schutz gegen ausgelieferte Testfassung).

Abschnitte 1–2 entstanden in Commit 1 (Inventar und Rotnachweise) und blieben unverändert; Abschnitte 3–14 sind der
Berichtscommit.

**Kurzfassung.** Eine zentrale Sitzungsgrenze im Hintergrund (`sessionAllowed`, Chrome und Firefox) entscheidet für **alle**
Brückenzwecke, ob Cookies/HTTP-Anmeldung mitgehen: nur freigegebener Zweck **und** Hauptfenster mit vollständigen, stimmigen
Absenderangaben des Browsers (aktives Dokument, Origin = Dokumentadresse = Tab-Origin, nicht opak) **und** Ziel mit demselben
Schema und derselben Site. Sonst anonym; Typprobe und Diagnose „mit Browsersitzung“ werden dann gar nicht ausgeführt.
Kein Rückfall auf `tab.url`. Eine neue Sitzungsregel 81 entfernt Cookie/Authorization auf `http://`-Schritten während einer
https-Sitzung. Die angemeldete Typprobe verlangt einen vom Browser als echt gemeldeten Tipp (`isTrusted`); ein Bauwächter
bricht jeden Produktbau mit Test-Öffnungen ab. Gemessen am echten Browser mit echten Cookies: an der Basis gehen aus allen
Fremdkontexten Cookies hinaus, am Ende keine; die Positivkontrollen im Erstkontext sind unverändert.

## 1. Inventar der Abrufpfade über die Brücke (Stand Basis `e5ec02f`)

Brücke: Inhaltsskript `GM_xmlhttpRequest` (chrome/prelude.js) → Port `kadri-xhr` → Service Worker (chrome/background.js,
`onConnect`) → `fetch` mit `credentials: m.anonymous ? 'omit' : 'include'`. `m.anonymous` setzte **der Aufrufer** im
Inhaltsskript; die einzige Kontextprüfung des Hintergrunds galt der Typprobe (`typeProbeRefusal`, NO-GO B-2) und
`player-resolve` (anonym außerhalb des Erstkontexts). Der Zweck (`kadriPurpose`) wurde nur für `player-resolve` übertragen.

| Zweck (H1-Bezeichnung) | Aufrufer (Funktion, Datei) | Aufruf erreichbar über | Sitzung an der Basis | Basis: Kontextprüfung im Hintergrund |
|---|---|---|---|---|
| `media-type-probe` | `mediaAuthProbe` (src/040) über eigenen Port (prelude `kadriTypeProbe`) | echter Tipp auf „Im Videoplayer öffnen“ (src/100 → src/260 `onPlayerTap` → src/130 `st.authProbe`) | ja, nur Erstkontext | `typeProbeRefusal` + `firstPartyContext` (B-2); Auslösung durch **jeden** Klick (auch synthetisch) |
| `player-resolve` | `resolveForPlayer` (src/080) | Player-Übergabe/Weiterleitungsauflösung | ja, Erstkontext; sonst anonym | nur dieser Zweck: anonym außerhalb des Erstkontexts |
| `subtitle` | `gmText` (src/210) | Untertitelsuche im Player (Knopf „Untertitel“) | **ja, aus jedem Kontext** bei derselben Site wie das Dokument | **keine** |
| `attachment-probe` | `probeAttachment` (src/090) aus `browserDownload` | **nicht erreichbar**: beide Oberflächenwege (src/105 „Im Browser herunterladen“, src/180 `browserSave`) bieten den Eintrag nur bei derselben Herkunft an, und `browserDownload` nimmt dann den nativen Download ohne Probe | (ja, aus jedem Kontext) | keine |
| `browser-download` | `directDownload` (src/090) | Player ⬇ → „Hier speichern“ | **ja, aus jedem Kontext** bei derselben Site | **keine** |
| `diagnose` | `hdlDiagGetList`, `hdlDiagProbeOne` (src/080) | Helfer-Diagnose eines fehlgeschlagenen Helfer-Auftrags; Varianten A/B anonym, C „mit Browsersitzung“ (`anonymous: false`) | Variante C: **ja, aus jedem Kontext** | **keine** |
| `helper-pull` | `gmGet` (src/080) in `proxyLoop` | **nicht erreichbar**: `proxyLoop` hat im Quelltext keinen Aufrufer | (ja, aus jedem Kontext, außer fremde Site) | keine |
| (ohne Brücke) | `gmText`-Rückfall ohne `GM_xmlhttpRequest` (src/210): `fetch` des Inhaltsskripts | nur ohne Brücke (nicht in der Chrome-Fassung) | wie die Seite selbst (Seitenkontext) | – (keine Erweiterungs-Sitzung) |

Absenderangaben an der Basis: `from = sender.url || sender.tab.url` (Rückfall auf die Tab-Adresse); `firstPartyContext`
prüfte `frameId`, `origin === 'null'`, `documentLifecycle` nur wenn vorhanden, Schema/Site gegen die Tab-Adresse – aber
keinen Abgleich `sender.origin` ↔ `sender.url`, keine Origin-Gleichheit mit dem Tab und keine fehlenden Angaben
(fehlendes `documentLifecycle`/`origin` galt als zulässig).

Firefox (firefox/background.js) an der Basis: gleiche Brücke ohne jede Kontextprüfung; `credentials` nach `m.anonymous`.

## 2. Rotnachweise an der Basis (Prüfer aus Commit 1, Basis-Arbeitsbaum, Testfassung der Basis)

| Prüfer | Basis | Positivkontrollen an der Basis | rote Zusicherungen (Auszug) |
|---|---|---|---|
| `tests/h1_bridge_context_check.js chrome/background.js` (Node, echter Hintergrund, nachgebaute Ports) | 69/209 | alle OK (6 Sitzungszwecke Erstkontext, http, Typprobe, PSL) | Zweck leer/unbekannt/Objekt → mit Sitzung; jeder Fremdkontext × Zweck mit Sitzung; Rückfall auf tab.url; Lebenszyklus/Origin fehlend; Regel 81 fehlt; Aufrufer-Köpfe Authorization |
| `tests/h1_bridge_context_check.js firefox/background.js` | 28/200 | alle OK | wie oben (Firefox ohne Kontextprüfung) |
| `tests/test_h1_cookie_context_ext.py` (echter Browser, echte Cookies, Server misst Cookie-Namen) | 37/80 | alle OK (Erstkontext https/http mit allen Zwecken, Weiterleitung https→https, Tab im Hintergrund, UI oben) | iframe A unter B, A→B→A, iframe derselben Site, opakes Hauptfenster: Cookies `lax/strict/nonesec` beim Server; Zweck ""/unbekannt mit Cookies; Diagnose „mit Browsersitzung“ aus Fremdkontext ausgeführt; Weiterleitung https→http: `lax/strict` im Klartext; UI Untertitel und „Hier speichern“ im iframe mit Cookies; Drittanbieter-Sperre: Kadri sendet `nonesec`, das der Browser dem iframe selbst verweigert |
| `tests/test_h1_trusted_tap_ext.py` (echter Browser, offene Testoberfläche) | 7/10 | alle OK (echte Maus, echte Tastatur, Relais-Positivkontrolle) | `HTMLElement.click()`, `dispatchEvent(MouseEvent click)`, synthetische Zeigerfolge → angemeldete Typprobe mit Cookie |
| `tests/h1_artifact_guard_check.js` (Node, Bau in Wegwerfkopie) | 5/27 | alle OK (Produktbau sauber, unabhängige Zählung, Testbau, Gegenprobe) | Wächter fehlt; Bau aus Quelle mit offenem Shadow-DOM/Testmarkierung/Seitenbrücke läuft bis zum ZIP durch |

Die bestehenden Prüfer `tests/guard_check.js` (23/23) und `tests/type_probe_bridge_check.js` (55/55) erhielten in Commit 1
vollständige Chrome-Absenderangaben (`origin`, `documentLifecycle`, `documentId`) und einen Zweck in ihren nachgebauten
Ports – **an der Basis und am Ende mit identischen Dateien 23/23 bzw. 55/55**; keine Erwartung wurde geändert.

Echte Eingabe statt `HTMLElement.click()` (Commit 1): `tests/common.py` `real_tap` (CDP `DOM.getDocument` mit `pierce`,
`DOM.getBoxModel`, Playwright-Maus im Layout-Sichtbereich) in `open_player` und in `tap`/`open_and_tap` von
`test_p0a_auth_nogo_ext.py`, `test_p0a_auth_type_probe_ext.py`, `test_p0a_auth_dnr_ext.py`,
`test_p0b_m9_header_lifetime_ext.py`. Erreicht der echte Tipp den Knopf nicht, bricht der Prüfer ab (unvollständig, kein
PASS). Erwartungen unverändert; an der Basis grün (Abschnitt Regression).

## 3. Korrektur (Commits 2–4)

**Zentrale Sitzungsgrenze (Commit 2, `chrome/background.js`, gleiche Regeln in `firefox/background.js`).**
`onConnect` ermittelt nach `guard()` (unverändert) und `typeProbeRefusal` (B-2) an **einer** Stelle
`session = sessionAllowed(m, port.sender)` und setzt `m.anonymous = !session`; `credentials` folgt allein daraus.

| Prüfung | Funktion | fehlt/ungleich → |
|---|---|---|
| Zweck in `SESSION_PURPOSES` (eigene Eigenschaft, Text), Aufrufer verlangt nicht `anonymous: true` | `sessionAllowed` | anonym |
| `sender.id` = eigene Erweiterung, `tab.id` ganzzahlig ≥ 0, `frameId` ganzzahlig ≥ 0 | `senderDocument` | anonym |
| `documentLifecycle === 'active'` (fehlend zählt nicht als aktiv) | `senderDocument` | anonym |
| `sender.url` und `sender.origin` vorhanden, Origin nicht `'null'`, http(s), `new URL(sender.url).origin === sender.origin` | `senderDocument` | anonym |
| `frameId === 0` und Origin der Tab-Adresse = Origin des Dokuments | `firstPartyContext` | anonym |
| Ziel: gleiches Schema wie das Dokument, keine Zugangsdaten in der URL, gleiche Site (PSL) | `sessionAllowed` | anonym |
| Zweck `media-type-probe` oder `diagnose` und Sitzung gewünscht, aber unzulässig | `SESSION_PURPOSES[…] === 'refuse'` | **keine Anfrage** |

- Kein Rückfall auf `tab.url`: die Dokumentadresse kommt nur aus `sender.url`.
- Aufrufer-Köpfe `Cookie`, `Cookie2`, `Authorization`, `Proxy-Authorization` werden immer entfernt (keine Ersatzsitzung).
- Regel 81 (`STRIP_PLAIN`, Priorität 31, `^http://` für die Sites laufender **https**-Sitzungen) entsteht im selben
  `updateSessionRules`-Aufruf wie Regel 80 und verschwindet mit ihr. Für eine http-Seite gibt es keine Regel 81 (sonst ginge ihre
  eigene Sitzung verloren). Der Wiederherstellungscheck nach SW-Neustart entfernt eine hängende Regel 81. Firefox:
  derselbe Herabstufungsschutz im bestehenden `onBeforeSendHeaders`-Zweig.
- `chrome/prelude.js` gibt den Zweck nur aus einer festen Liste weiter (sonst `''`); die Aufrufer in src/080, src/090 und src/210
  setzen ihren Zweck (`diagnose`, `helper-pull`, `attachment-probe`, `browser-download`, `subtitle`). Der Zweck allein öffnet
  nichts.
- Firefox: dieselben Funktionen; da Firefox laut Dokumentation kein `documentLifecycle` liefert und die Firefox-Prelude keinen
  Zweck weitergibt, läuft dort **jede** Brückenanfrage anonym (fail closed; im echten Firefox nicht geprüft, Abschnitt 11).

**Echte Nutzerinteraktion (Commit 3).** src/100 übergibt `e.isTrusted === true` aus dem Klick auf Kadris Knopf an
`onPlayerTap(trusted)` (src/260); nur dann setzt `openBrowserPlayer` `userTap`, von dem die angemeldete Typprobe abhängt
(src/130). Alle anderen Aufrufer (Relais eingebetteter Fenster, src/035) übergeben nichts. Zweite Linie neben dem geschlossenen
Shadow-DOM, keine Abschwächung für alte Tests (diese nutzen jetzt echte Eingaben, Abschnitt 7).

**Produktartefakt-Wächter (Commit 4).** `tools/artifact-guard.js` prüft eine ungepackte Fassung auf offenes Shadow-DOM,
`data-kadri-test`, `__kadriTestRequests`, `kadriTestXhr/Abort/Res` und verlangt in `content.js` genau ein
`attachShadow`, und zwar `closed`. `tools/build.js` ruft ihn für jede Produktfassung (chrome, firefox) vor dem ZIP auf; bei
einem Befund wird die Ausgabe entfernt und der Bau mit Exit 1 beendet. **Ein lokaler Bauwächter ist kein Nachweis einer
aktiven Release-CI**; die Einbindung in die tatsächliche Auslieferung ist vor Gate 4 gesondert zu sichern.

## 4. Zweck-/Kontextmatrix vorher/nachher (Chrome)

„Sitzung“ = `credentials: 'include'`. Basis `e5ec02f`, Ende = dieser Branch. Quelle: `h1_bridge_context_check.js` (Basis
69/209, Ende 209/209) und `test_h1_cookie_context_ext.py` (Basis 37/80, Ende 80/80).

| Kontext | Typprobe | player-resolve | subtitle / attachment-probe / browser-download / helper-pull | diagnose C („mit Sitzung“) | Zweck leer/unbekannt |
|---|---|---|---|---|---|
| Hauptfenster, gleiche Site, gleiches Schema | Sitzung → Sitzung | Sitzung → Sitzung | Sitzung → Sitzung | Sitzung → Sitzung | **Sitzung → anonym** |
| Hauptfenster, Ziel andere Site / PSL-Nachbar | abgelehnt → abgelehnt | anonym → anonym | anonym → anonym (`guard`) | anonym → **keine Anfrage**² | anonym → anonym |
| Hauptfenster https, Ziel http derselben Site | abgelehnt → abgelehnt | **Sitzung → anonym**² | **Sitzung → anonym** | **Sitzung → keine Anfrage**² | **Sitzung → anonym**² |
| iframe A unter fremder Hauptseite B; A→B→A; iframe derselben Site; iframe derselben Origin | abgelehnt → abgelehnt | anonym → anonym | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |
| opakes Hauptfenster (CSP sandbox, Origin `null`) | abgelehnt → abgelehnt | anonym → anonym | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |
| fehlt: `sender.origin`, `documentLifecycle`, `sender.url` (Basis: Rückfall `tab.url`), Tab-ID | **Sitzung → abgelehnt** | **Sitzung → anonym** | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |
| inkonsistent: Origin ≠ Adresse (andere Site, andere Origin derselben Site, anderes Schema); Tab-Adresse dieselbe Site, andere Origin | **Sitzung → abgelehnt** | **Sitzung → anonym** | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |
| fehlt/ungültig: `frameId` (fehlt, Text `"0"`), kein Tab, Tab-Adresse fehlt | abgelehnt → abgelehnt | anonym → anonym | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |
| inkonsistent: Tab-Adresse andere Site (Navigation), http-Dokument in https-Tab | abgelehnt → abgelehnt | anonym → anonym | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |
| `documentLifecycle` prerender / cached / pending_deletion | abgelehnt → abgelehnt | anonym → anonym | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |
| Absender einer anderen Erweiterung | abgelehnt → abgelehnt | anonym → anonym | **Sitzung → anonym** | **Sitzung → keine Anfrage** | **Sitzung → anonym** |

Gemessen je Zeile im Node-Prüfer (`subtitle`, `browser-download`, `attachment-probe`, `helper-pull`, `player-resolve`,
Diagnose C, Diagnose A/B, Typprobe; Zweck leer/unbekannt/fehlend/Objekt im Hauptfenster). ² In dieser Zeile misst der
Node-Prüfer nur `subtitle`; die übrigen Einträge folgen aus dem Code (Basis: `firstPartyContext(sender, from)` prüfte nur
Schema und Site Dokument ↔ Tab; Ende: `sessionAllowed` + `'refuse'`) und für https → http aus der E2E-Weiterleitungsmessung
(Abschnitt 5). Diagnose A/B (anonym) bleibt in allen Kontexten eine anonyme Anfrage. Protokolle:
`h1b-base-chrome.log`/`h1b-end-chrome.log` (Reproduktion Abschnitt 14).

Firefox (`h1_bridge_context_check.js firefox/background.js`, Basis 28/200, Ende 200/200): an der Basis **jede** Zeile mit
Sitzung (keine Kontextprüfung); am Ende mit Firefox-typischen Absenderangaben (ohne `origin`/`documentLifecycle`) und ohne
Zweck immer anonym; mit vollständigen Angaben dieselbe Grenze wie Chrome (Prüffall „Firefox: vollständige Angaben + Zweck“).

## 5. Netzmessungen (echter Browser, echte Cookies, Server zählt Cookie-**Namen**)

`test_h1_cookie_context_ext.py` setzt auf Site A drei Testcookies (`lax` SameSite=Lax, `strict` SameSite=Strict, `nonesec`
SameSite=None; Secure) und ein partitioniertes Cookie in Partition B. Der Testserver protokolliert nur Namen, keine Werte.

| Messung | Basis | Ende |
|---|---|---|
| Hauptfenster https, 6 Sitzungszwecke | `lax, nonesec, strict` | `lax, nonesec, strict` (unverändert) |
| Hauptfenster http, 6 Sitzungszwecke | `lax, strict` | `lax, strict` (unverändert) |
| Hauptfenster, Zweck `""`/unbekannt | `lax, nonesec, strict` | ∅ |
| iframe A unter B (https/http), A→B→A, iframe derselben Site, opakes Hauptfenster – 4 Sitzungszwecke, Zweck `""`/unbekannt | `lax, nonesec, strict` bzw. `lax, strict` | ∅ |
| dieselben Fremdkontexte, `player-resolve` | ∅ (B-2) | ∅ |
| dieselben Fremdkontexte, Diagnose „mit Browsersitzung“ | 1 Anfrage mit Cookies | **0 Anfragen** |
| Diagnose ohne Sitzung (A/B), alle Kontexte | 1 Anfrage ∅ | 1 Anfrage ∅ |
| Weiterleitung https → http derselben Site: Zielschritt | `lax, strict` im Klartext | ∅ (Regel 81) |
| Weiterleitung https → https fremde Site: Zielschritt | ∅ | ∅ |
| Weiterleitung https → https derselben Site (Positivkontrolle) | `lax, nonesec, strict` | `lax, nonesec, strict` |
| Navigation zwischen Port/Anfrage und Abruf (wartende Anfrage des alten Dokuments) | ∅ (schon sicher) | ∅ |
| Tab im Hintergrund, Hauptfenster A (Positivkontrolle) | `lax, nonesec, strict` | `lax, nonesec, strict` |
| Tab B (andere Site) → Anfrage an A | ∅ | ∅ |
| UI „Untertitel“ / „Hier speichern“, Hauptfenster (Positivkontrolle) | `lax, nonesec, strict` | `lax, nonesec, strict` |
| UI „Untertitel“ / „Hier speichern“, iframe A unter B (echter Tipp, Player im iframe) | `lax, nonesec, strict` | ∅ |
| Drittanbieter-Cookies gesperrt: Kadri aus dem iframe | `nonesec` (das der Browser dem iframe verweigert) | ∅ |
| partitioniertes Cookie der Partition B aus dem iframe | nicht gesendet | nicht gesendet |
| Erstkontext bei Drittanbieter-Sperre | `nonesec` | `nonesec` |
| danach hängende Ausnahmen/Regel 81 | keine | keine |

## 6. Rot/Grün und Positivkontrollen

| Prüfer | Basis `e5ec02f` (Prüfer aus Commit 1) | Ende | Positivkontrollen Basis / Ende |
|---|---|---|---|
| `h1_bridge_context_check.js` Chrome | 69/209 | 209/209 | alle OK / alle OK |
| `h1_bridge_context_check.js` Firefox | 28/200 | 200/200 | alle OK / alle OK |
| `test_h1_cookie_context_ext.py` | 37/80 | 80/80 | alle OK / alle OK |
| `test_h1_trusted_tap_ext.py` | 7/10 | 10/10 | echte Maus, echte Tastatur, Relais-Positivkontrolle OK / OK |
| `h1_artifact_guard_check.js` | 5/27 | 26/26 | Produktbau sauber, unabhängige Zählung, Testbau, Gegenprobe OK / alle OK |
| `guard_check.js` (Commit 1: vollständige Absenderangaben) | 23/23 | 23/23 | – |
| `type_probe_bridge_check.js` (Commit 1: vollständige Absenderangaben + Zweck) | 55/55 | 55/55 | – |

Der Wächterprüfer zählt an der Basis eine Zusicherung mehr („`tools/artifact-guard.js` vorhanden und ladbar“, nur bei
fehlendem Modul ausgegeben); an der Basis sind auch die Wächter-Positivkontrollen „Testfassung erkannt“ rot, weil es keinen
Wächter gibt. INVALID an Basis und Ende: keine (frühere INVALID-Läufe während der Entwicklung: Abschnitt 13).

## 7. Echte Eingabemethoden

- `tests/common.py` `real_tap`/`button_center`: Knopf über CDP `DOM.getDocument(pierce: true)` auch im **geschlossenen**
  Shadow-DOM finden, Mittelpunkt aus `DOM.getBoxModel`, Abgleich gegen `cssLayoutViewport` (`Page.getLayoutMetrics`), dann
  `page.mouse.click` (Playwright → CDP `Input.dispatchMouseEvent`, beim Ereignis `isTrusted === true`). Liegt der Knopf außerhalb
  des Sichtbereichs oder erscheint er nicht, gibt `real_tap` `False` zurück; der Prüfer bricht ab bzw. zählt INVALID, nie PASS.
- Echte Tastatur: Fokus programmatisch auf Kadris Knopf (`focus()`, geprüft über `shadowRoot.activeElement`), dann
  echte Taste `page.keyboard.press('Enter')` (CDP `Input.dispatchKeyEvent`; der daraus erzeugte Klick hat `isTrusted`).
- Eingebettete Fenster: `DOM.getDocument(pierce)` liefert auch die Knöpfe in eingebetteten Dokumenten mit Koordinaten des
  Hauptfensters; das Dokument mit dem geöffneten Player wird über alle Frames (`page.frames`) gesucht.
- Einträge **im** geöffneten Player (Untertitel, Menü ⬇ → „Hier speichern“) bedienen die Prüfer weiterhin programmatisch;
  das Produkt verlangt `isTrusted` nur für die Freigabe der angemeldeten Typprobe (P3-1), nicht für diese Einträge.
- Synthetische Gegenproben (an der Basis rot, am Ende grün): `HTMLElement.click()`, `dispatchEvent(new MouseEvent('click'))`,
  synthetische Zeiger-/Mausfolge, synthetische Tastaturereignisse, Klick auf den Host über `document.elementFromPoint`.
- Umgestellt in Commit 1 (Erwartungen unverändert): `open_player` (alle Player-E2E), `tap`/`open_and_tap` in
  `test_p0a_auth_nogo_ext.py`, `test_p0a_auth_type_probe_ext.py`, `test_p0a_auth_dnr_ext.py`,
  `test_p0b_m9_header_lifetime_ext.py`.

## 8. Artefakt-Hashes (SHA-256, `node tools/build.js --test`, Version 1.12.18)

| Datei | Basis `e5ec02f` | Ende |
|---|---|---|
| Produktfassung `chrome/content.js` | `baeacb63efb5820081502560cd6e6a8b1232955ad464b5997bd80f1b9f1f7acb` | `bae5f857fe22f6eaa75aaea1649960f3a2b74582eaf3477ec51ffff141823927` |
| Produktfassung `chrome/background.js` | `de137bdaa343561874af33318c9fec309907fbf969dffb08b79679abf578f882` | `d6c07471edf84d49635344eb7189dea547d053f419c22c81c3459f372e7d9dcf` |
| Testfassung `test/content.js` | `1a2dbb415b27c0a7d9fd1dc59db11fe7a70c89558cb920e65abcd634f62a2bd2` | `8fc7aa1f1319a7d41683a3da48dfe96291d920376e23f3cb9857c7b90f29f27a` |
| Testfassung `test/background.js` | = Produktfassung | = Produktfassung |
| Produktfassung `firefox/content.js` | – | `c087b14e646da432ed6ddf27f18eb3ba299b89f295d9e0399bf77c593dbd943e` |
| Produktfassung `firefox/background.js` | – | `f5bb10576f528ccd64ed075e65a075a8a5c6767ab83f9d9054e7528f875bc603` |

Die Fassungen am Ende wurden am Endstand neu gebaut und sind byte-gleich mit den in den Mutations-/E2E-Läufen verwendeten
(`diff -r` leer). `artifact-guard.js` meldet die Produktfassungen sauber (Exit 0) und die Testfassung mit Befunden (Exit 1).
ZIP-Dateien entstehen nur lokal in `dist/` (nicht versioniert, nicht veröffentlicht).

## 9. Mutationen

**Verfahren.** `tests/h1_mutation_check.py` bindet `tests/p0b_mutation_check.py` **unverändert** ein (Maschinerie, Ersetzungstexte,
Prüfer, benannte Zusicherungen). Je Mutation: Wegwerf-Worktree von `H1_END=f21c530`, exakte Textersetzung (jede genau einmal),
`diff.patch` + SHA-256, Aktivierung (erste geänderte Ersetzungszeile im Worktree **und** in der gebauten Testfassung; Bau-,
Wächter- und Firefox-Mutationen nur im Worktree, `WT_ACT`), Prüfer, Aufräumen (Worktree entfernt, `git worktree list` sauber).
**Erkannt** nur, wenn eine vorab benannte Zusicherung im Kontrolllauf OK und im Mutanten FAIL ist. Keine Mutation in einem Commit.
Der Produktcode von `f21c530` ist mit dem Endstand identisch (`git diff f21c530 <Ende> -- . ':!tests/h1_mutation_check.py'
':!docs'` leer); `8002546` änderte nur den Prüfer (Ergänzungsmutationen).

**Kontrolllauf (CTRL, unmutiert, `f21c530`).** Alle 28 Prüfer grün: `alt` 12/12, `apb` 9/9, `atp` 22/22, `atpe` 35/35, `audb`
14/14, `dnr` 5/5, `fp` 32/32, `fresh` 32/32, `guard` 23/23, `h1ck` 80/80, `h1ctx` 209/209, `h1ctxff` 200/200, `h1guard` 26/26,
`h1tap` 10/10, `m9` 27/27, `mpd` 63/63, `nocors` 16/16, `nogo` 19/19, `planhelper` 565/565, `planwin` 28/28, `probe` 55/55,
`prodext` 7/7, `xaud_b2` 2/2, `xaud_b3p` 5/5; `b3dev`, `bind`, `contract`, `epoch` Exit 0 (ohne ERGEBNIS-Zeile).

**Ergebnis: 76 Mutanten, 69 erkannt, alle aktiviert, alle zurückgesetzt.**
- 51 Entwicklermutationen aus P0-B (davon 4 semantische Ports): **45 erkannt**. Nicht erkannt: M2, M8, M10, MA3 (durch H1
  äquivalent, siehe unten), P7a, P8b (unverändert gegenüber P0-B).
- 25 H1-Mutationen (19 aus Commit 5, 6 Ergänzungen): **24 erkannt**. Nicht erkannt: H1-S1 (äquivalent, siehe unten).

**Ports** (H1 hat die Stelle umgebaut; `ORIG` weist je Lauf nach, dass der Originaltext im Endstand fehlt: M8 [1,0], MB2 [0],
MA3 [0], MA5 [0,1,1] = Anzahl Fundstellen je Originalersetzung):
- M8 Original „`credentials: m.anonymous ? 'omit' : 'include'`“ → Probe immer angemeldet. Port: dieselbe Schwächung auf der
  zentralen Entscheidung (`credentials: (session || probe) ? …`) plus entfernte Site-Prüfung in `typeProbeRefusal` wie im Original.
- MB2 Original `firstPartyContext(sender, from)` + `return true`. Port: neue Signatur `firstPartyContext(sender)`.
- MA3 Original: Zeile `sender.origin === 'null'` entfernt. Port: Teilbedingung in `senderDocument` entfernt.
- MA5 Original: Regel 80 nicht in der Wiederherstellung. Port: `concat(STRIP, STRIP_PLAIN)` → `concat(STRIP_PLAIN)`, übrige
  zwei Ersetzungen unverändert.

**Äquivalenzanalysen (nicht erkannt).**
- **M2** (Same-Site-Grenze in Hintergrund und Inhaltsskript aus), **M8** (Port), **M10** (Schema-Grenze der Typprobe aus): seit H1
  äquivalent. Die Typprobe ist ein `'refuse'`-Zweck: ohne zulässige Sitzung findet **kein** Abruf statt. Die Site ist dreifach
  geschützt (`typeProbeRefusal`; `guard()` setzt für fremde Sites schon an der Basis `m.anonymous = true`; `sessionAllowed`
  vergleicht die Site), das Schema doppelt (`typeProbeRefusal`; `sessionAllowed`). Beleg durch Ergänzungsmutationen, die die
  Originalersetzung **plus** alle redundanten Stellen entfernen: **M2x** erkannt (`probe` „kein Abruf: andere Site“, `atpe` „E5:
  andere Site“, `h1ctx` „Ziel fremde Site → keine Sitzung“), **M8x** erkannt (`probe`, `h1ctx`), **M10x** erkannt (`probe` „kein
  Abruf: https-Seite, http-…“, `h1ctx` „Ziel https-Dokument → http-Ziel derselben Site → keine Sitzung“).
- **H1-S1** (nur die neue Site-Prüfung in `sessionAllowed` entfernt): äquivalent, weil `guard()` für fremde Sites
  `m.anonymous = true` setzt und `sessionAllowed` dann sofort `false` liefert. **H1-S1g** (zusätzlich die `guard()`-Zeile) erkannt.
  **H1-S2** (Schema-Prüfung in `sessionAllowed`) erkannt.
- **MA3** (Port): vorab als äquivalent angekündigt (Prüferkopf): der neue Abgleich `new URL(sender.url).origin !== sender.origin`
  lehnt `'null'` zusätzlich ab, da eine http(s)-Adresse nie die Origin `'null'` hat. **H1-O1** (beide entfernt) erkannt.
- **P7a** (erneut geprüft): Diff-SHA `463c2cc4…` ist identisch mit der Auditmutation **Y7**. Der Auditprüfer erkennt Y7 über
  „y01 FIRST … plan.admitted == 3“, also den Diagnosezähler; „y01 SCHLUESSEL“/„y07 SCHLUESSEL“ (die Fenster) bleiben im Mutanten
  OK. Damit bestätigt: für die Fenster äquivalent, nur der im Produkt ungenutzte Zähler `plan.admitted` ändert sich. Die
  Entwicklerprüfer sichern den Zähler nicht zu (Restbefund, unverändert seit P0-B; H1 berührt den DASH-Code nicht).
- **P8b** (erneut geprüft): unverändert seit P0-B (H1 ändert keine DASH-Datei). Kein Eingabefall bekannt, der den Zweig erreicht;
  defensiver Zweig, **nicht als äquivalent bewiesen**.

**Neue H1-Mutationen (§8) – Zuordnung:** fehlende zentrale Grenze H1-G1; Zweck-Umgehung H1-G2; Diagnose-Rückfall H1-G3; fehlende
Origin-Prüfung H1-O1; inkonsistente Origin H1-O2; Lebenszyklus H1-L1; URL-Prüfung/Rückfall `tab.url` H1-U1; Tab nur über Site
H1-T1; Frame-Prüfung H1-F1; Weiterleitungs-Umgehung H1-R1; Cookie-Rückfall über Aufrufer-Köpfe H1-C1; Port-/Navigations-Wettlauf
H1-N1; Firefox-Grenze H1-FF; fehlende Nutzerinteraktionsprüfung H1-I1/H1-I2; offenes Shadow-DOM/Testöffnungen im Produkt
H1-A1/H1-A2; Wächter nicht eingebunden H1-A3; Wächter abgeschwächt H1-A4; Ergänzungen H1-S1, H1-S1g, H1-S2, M2x, M8x, M10x.

Vollständige Tabelle (Diff-SHA-256 auf 16 Zeichen gekürzt, vollständig in `logs/mut/summary.json`; „aktiv“ = aktivierte/alle
Fundstellen; je Zeile höchstens zwei der benannten Zusicherungen):

| ID | Beschreibung | Diff-SHA256 (Präfix) | aktiv | benannte Zusicherung (OK Kontrolle → FAIL Mutant) | erkannt | zurückgesetzt |
|---|---|---|---|---|---|---|
| M1 | claimed-file wie file behandelt | `cff270221a4d6c1d` | 2/2 | `nocors` „A1 .mp4-HLS ohne CORS“ | ja | ja |
| M2 | Same-Site-Grenze aus (Hintergrund + Inhaltsskript) | `bcab740de5eda420` | 2/2 | keine | **nein** | ja |
| M3 | Lesegrenze 4096 B aufgehoben | `636a34fa4447d07e` | 2/2 | `probe` „Range ignoriert (32 MiB“ | ja | ja |
| M4 | Probe folgt Weiterleitungen | `12e58a99a8b52f7e` | 1/1 | `probe` „gleiche Site (Subdomain): genau ein Abruf“ | ja | ja |
| M6 | Gedächtnis liefert positive Typen | `4c62553a5234e084` | 1/1 | `probe` „Gedächtnis nach Erfolg (file)“ · `nogo` „B-1 verzögerte positive Antwort“ | ja | ja |
| M7 | Same-Site-Prüfung im Inhaltsskript aus | `dee1fad56c8aa764` | 1/1 | `atp` „K4: andere Site“ | ja | ja |
| M8 | Probe mit Cookies trotz anonym | `1b7874f2ff356a91` | 2/2 | keine | **nein** | ja |
| M9 | resetHeaders erst nach dem Lesen des Körpers | `086223f26ef24a8f` | 2/2 | `m9` „B Ausnahme der Probe endet mit dem Kopf“ · `m9` „B nach dem Kopf keine Ausnahme mehr“ | ja | ja |
| M9b | Regel 80 nach dem Abruf nie zurückgesetzt | `c0572ef4785be291` | 1/1 | `probe` „nach dem Abruf: keine temporären Regeln, Regel 80 ohne “ · `m9` „A Ausnahme A steht ab spätestens der Ankunft“ | ja | ja |
| M10 | Schema-Grenze aus | `be07e63a38030ed5` | 2/2 | keine | **nein** | ja |
| MB1a | Gedächtnis speichert/liefert file | `b2d2c83369121c80` | 2/2 | `probe` „Gedächtnis nach Erfolg (file)“ · `nogo` „B-1 T2D“ | ja | ja |
| MB1b | positiver Typ dokumentweit gemerkt | `fda5481112eb5a77` | 1/1 | `apb` „B-1 gleiches Dokument: zweiter Öffnungsvorgang“ | ja | ja |
| MB2 | firstPartyContext immer wahr | `5d4c3aee2d67b30e` | 1/1 | `probe` „B-2 Typprobe abgelehnt ohne Abruf: iframe derselben Sit“ · `nogo` „B-2 T3P“ | ja | ja |
| MB3a | Budget je Vorgang nicht verbraucht | `d1c4af25da8d6554` | 1/1 | `apb` „B-3: fünf Kandidaten“ | ja | ja |
| MB3b | alte Bindung srcOf(orig) ohne Budget | `f4aa7db74e3abfb1` | 1/1 | `apb` „B-3 Rotation“ | ja | ja |
| MB4 | Drosselung im flüchtigen Speicher statt storage.session | `1f0ccb951a844114` | 1/1 | `probe` „B-4 Sitzungsspeicher ohne Adresse“ · `nogo` „B-4 T5“ | ja | ja |
| MA1 | authFile ohne Typprüfung als file | `1edb5494b5f80354` | 1/1 | `atp` „K1: späterer HLS-Beleg“ | ja | ja |
| MA2 | authFile über Vorgänge hinweg übernommen | `1b67126514431d0d` | 2/2 | `atp` „K5: früherer“ · `apb` „B-1 gleiches Dokument: zweiter Öffnungsvorgang“ | ja | ja |
| MA3 | sender.origin 'null' zugelassen | `d0d551519ab6bbe6` | 1/1 | keine | **nein** | ja |
| MA4 | Produktfassung mit offenem Shadow-DOM | `af67d12af1ed04f7` | 1/1 | `prodext` „MA4 Produktfassung“ | ja | ja |
| MA5 | Regel 80 fehlt nach SW-Neustart | `277769f5a3c13996` | 3/3 | `probe` „MA5 Regel 80“ · `dnr` „MA5: nach dem Neustart“ | ja | ja |
| MA6 | Reservierung ohne Serialisierung | `aab495bdfd10e377` | 1/1 | `probe` „B-4 4 gleichzeitige Reservierungen“ | ja | ja |
| N1 | veralteter eigener Kandidat akzeptiert | `7c5d125108a12b84` | 1/1 | `fresh` „B2 Komparator: eigener Kandidat veraltet (nicht mehr ge“ | ja | ja |
| N2 | Nachprüfung nach der Planantwort fehlt (Knopf und Player) | `890290d0f2a52f46` | 2/2 | `fresh` „B2 Knopf: Wechsel während der Planantwort“ · `fresh` „B2 Player: Wechsel während der Planantwort“ | ja | ja |
| N3 | Fremdkandidat ersetzt eigene Frische | `2a0f6ac79ce318e6` | 1/1 | `fresh` „B2 Komparator: Fremd-MPD inzwischen gebunden“ | ja | ja |
| N4 | 500-ms-Rückdatierung (PORT: in dashEpochNew) | `bd0612276f66d598` | 1/1 | `epoch` „loadstart selbst gesehen“ · `b3dev` „B3-01 “ | ja | ja |
| N5 | Ankunftszeit statt Anfragebeginn (PORT: statt dashHitAdmit) | `9b9a222806b6f2c1` | 1/1 | `b3dev` „B3-02 “ · `bind` „Epoche: vor Beginn angefragt“ | ja | ja |
| N6 | obere Segmentplangrenze fehlt | `736c9b04978dd799` | 1/1 | `planwin` „B4 g02: Planfenster aus dem Modell“ · `planwin` „B4 g02: 6, 7, 8“ | ja | ja |
| N7 | untere Grenze des Periodenfensters fehlt | `5261a5c7411b868b` | 1/1 | `planwin` „B4 Periodenfenster first>0“ · `planwin` „B4 falsche Periodenposition“ | ja | ja |
| N8 | mehrdeutige Alternative als eindeutig | `6676aa7d45932d3f` | 1/1 | `alt` „… CDN-Wechsel innerhalb einer Folge“ | ja | ja |
| OM1 | Epochenvergleich in dashOfferStill entfernt (PORT: inkl. gen/safe) | `4b770b9eda1a8f5c` | 1/1 | `fresh` „B2 Komparator: Quellenwechsel“ · `fresh` „B2 Komparator: neue Medienepoche mit IDENTISCHEM“ | ja | ja |
| OM2 | Audit-Originaltext: Start ohne Scope (seit F-B2-1 fail-closed) | `e422456feaaa176b` | 1/1 | `fresh` „B2 Knopf: durchgehend gültig (Gegenkontrolle)“ | ja | ja |
| OM2s | Rekonstruktion OM2: Scope sieht den Ablaufabbruch nie | `7e6f0ee0d660fc11` | 1/1 | `fresh` „B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2)“ | ja | ja |
| OM2b | Player: Frischeprüfung vor „läuft schon“ entfernt | `ca29c3055b06d46d` | 1/1 | `fresh` „B2 Player: „läuft schon“ nach Verfall“ | ja | ja |
| OM3 | Grenze s >= from (PORT: in dashHitAdmit) | `b6563a0f265e02c2` | 1/1 | `b3dev` „B3-03 “ · `contract` „046 Diagnose: Anfragebeginn exakt auf der Grenze“ | ja | ja |
| OM3b | Diagnose src/046 zählt 1 s vor der Grenze (PORT) | `77da81c2990e183f` | 1/1 | `contract` „046 Diagnose: Anfragebeginn exakt auf der Grenze“ | ja | ja |
| OM4 | loadstart am sicheren Element ohne neue Epoche (PORT) | `027954c148d17884` | 1/1 | `epoch` „neues loadstart (neue MediaSource im selben Element)“ · `b3dev` „B3-06 “ | ja | ja |
| OM5 | Fenster der Darstellung 0 für alle (PORT: Planschlüssel) | `cc059eb242f18f5d` | 1/1 | `planwin` „B4 “ · `planhelper` „*: COMPL“ | ja | ja |
| OM6 | Alternative nicht an den Treffer geheftet | `ea688bdc5db5636b` | 1/1 | `alt` „… gleiche Pfade auf der ERSTEN Alternative“ | ja | ja |
| P1 | alte Epochenidentität wiederverwendet (gen nicht erneuert) | `aad2d1b6692a87da` | 1/1 | `b3dev` „B3-14 “ · `epoch` „neues loadstart (neue MediaSource im selben Element)“ | ja | ja |
| P2 | kadri-ls datiert die Epoche zurück | `a8670e546dc5029c` | 1/1 | `epoch` „… eine (frühere) Meldung von page.js“ | ja | ja |
| P3a | Wanduhr statt Dokumentachse im Entscheider | `0accf49deb16eb06` | 1/1 | `b3dev` „B3-35 “ · `b3dev` „B3-17 “ | ja | ja |
| P3b | Wanduhr statt Dokumentachse in der Ebenen-Diagnose | `46e8df4bc6c7de00` | 1/1 | `contract` „046 Diagnose: Antwortende in der Zukunft“ · `contract` „statisch: src/046 dashLevelsFor ohne Date.now“ | ja | ja |
| P4 | zukünftige Antwortenden akzeptiert | `2718a3410833d2c1` | 1/1 | `contract` „046 Diagnose: Antwortende in der Zukunft“ · `contract` „040 played: Antwortende in der Zukunft“ | ja | ja |
| P5 | fehlender Scope gilt als gültig | `70b80f5f09b7f216` | 1/1 | `fresh` „B2 Komparator: scopeOk fehlend“ | ja | ja |
| P6 | falsche Projektionszuordnung (Fenster der ersten Projektion) | `1c864a0675e09f2d` | 1/1 | `planhelper` „Pflicht s08-alt-urilength: Projektion m:1“ | ja | ja |
| P7a | abgelehnte Projektion (Gate nicht ok) in take() | `463c2cc4ea1050c1` | 1/1 | keine | **nein** | ja |
| P7b | Darstellungen außerhalb der Optionen erhalten Fenster | `df392111f17647e6` | 1/1 | `planhelper` „Pflicht s02-text-image-first“ · `planhelper` „Pflicht g10-avc-and-hevc“ | ja | ja |
| P8a | first-wins im Stückabgleich | `1823849a6b6b9102` | 1/1 | `planhelper` „*: AMBIG“ · `planhelper` „Pflicht s15: mehrdeutige Adresse“ | ja | ja |
| P8b | first-wins bei widersprüchlichen Fenstern je Planschlüssel | `b359a6b6c9becbc8` | 1/1 | keine | **nein** | ja |
| P9 | Planfenster trotz vollständiger Planablehnung | `7bebb2d85b0733e2` | 1/1 | `planhelper` „*: REJECT“ · `planhelper` „Pflicht s01-two-periods“ | ja | ja |
| H1-G1 | zentrale Sitzungsgrenze fehlt (Sitzung, sobald der Aufrufer sie will) | `daa33521f69849b5` | 1/1 | `h1ctx` „iframe A unter fremder Hauptseite B (A→B), Zweck attach“ · `h1ctx` „Zweck leer aus dem Hauptfenster → anonym (omit)“ | ja | ja |
| H1-G2 | Zweck-Umgehung: jeder (auch leere/unbekannte) Zweck darf die Sitzung mitnehmen | `5db1be1e5f845c9b` | 1/1 | `h1ctx` „Zweck leer aus dem Hauptfenster → anonym (omit)“ · `h1ctx` „Zweck unbekannt aus dem Hauptfenster → anonym (omit)“ | ja | ja |
| H1-G3 | Diagnose „mit Browsersitzung“ fällt außerhalb des Erstkontexts auf anonym zurück statt abgelehnt zu  | `89c5d1267d3e25b1` | 1/1 | `h1ctx` „iframe A unter fremder Hauptseite B (A→B), Diagnose „mi“ · `h1ck` „P2-2: iframe A unter fremder Hauptseite B (https), Diag“ | ja | ja |
| H1-O1 | Origin-Prüfung fehlt (opake Herkunft und Abgleich Origin ↔ Dokumentadresse entfernt) | `4190403a48b32206` | 2/2 | `h1ctx` „opakes Hauptfenster (CSP sandbox, origin "null"), Zweck“ · `probe` „B-2 Typprobe abgelehnt ohne Abruf: Hauptfenster mit opa“ | ja | ja |
| H1-O2 | inkonsistente Origin akzeptiert (Abgleich Origin ↔ Dokumentadresse entfernt, opak bleibt abgelehnt) | `2912bc9a973c6ca0` | 1/1 | `h1ctx` „origin einer anderen Site als sender.url, Zweck attachm“ · `h1ctx` „origin derselben Site, andere Origin als sender.url, Zw“ | ja | ja |
| H1-L1 | Lebenszyklus-Prüfung fehlt (prerender, Back/Forward-Cache, Entladen gelten als aktiv) | `a762a2c4198a05d9` | 1/1 | `h1ctx` „documentLifecycle prerender, Zweck attachment-probe → k“ · `h1ctx` „documentLifecycle cached (Back/Forward-Cache), Zweck at“ | ja | ja |
| H1-U1 | URL-Prüfung fehlt: Rückfall auf die Tab-Adresse, wenn sender.url fehlt | `bca67520ce2d23ea` | 4/4 | `h1ctx` „Hauptfenster ohne sender.url (kein Rückfall auf tab.url“ | ja | ja |
| H1-T1 | Tab-Abgleich nur über die Site statt die Origin (Navigation/inkonsistenter Schnappschuss derselben S | `a8c3d4a817acba2c` | 1/1 | `h1ctx` „Tab-Adresse dieselbe Site, andere Origin, Zweck attachm“ | ja | ja |
| H1-F1 | Frame-Prüfung fehlt (eingebettete Dokumente mit Tab derselben Origin gelten als Erstkontext) | `8bb3ff00a2a3b92d` | 1/1 | `h1ctx` „iframe derselben Origin, Zweck attachment-probe → keine“ · `h1ck` „P2-2: verschachtelt A→B→A (https), Zweck "subtitle" → k“ | ja | ja |
| H1-R1 | Weiterleitungs-Umgehung: keine Streichregel für http-Schritte während einer https-Sitzung (Regel 81) | `21524bac1dd4d1e6` | 1/1 | `h1ctx` „https-Sitzung: während der Kopfphase entfernt eine Rege“ · `h1ck` „P2-2 Weiterleitung https → http derselben Site (Herabst“ | ja | ja |
| H1-C1 | Cookie-/Anmelde-Köpfe des Aufrufers werden weitergereicht (Authorization als Ersatzsitzung) | `fef4efccf6514357` | 1/1 | `h1ctx` „Aufrufer-Köpfe Authorization/Cookie/Proxy-Authorization“ | ja | ja |
| H1-N1 | Port-/Navigations-Wettlauf: Trennen des Ports bricht die wartende Anfrage nicht ab | `a04bf9a7d29b7099` | 1/1 | `h1ck` „P3-2 Navigation zwischen Port/Anfrage und Abruf“ | ja | ja |
| H1-FF | Firefox: zentrale Sitzungsgrenze fehlt | `01ff10dab63e9556` | 1/1 | `h1ctxff` „Firefox: Hauptfenster mit Firefox-Absenderangaben (ohne“ · `h1ctxff` „iframe A unter fremder Hauptseite B (A→B), Zweck attach“ | ja | ja |
| H1-I1 | Nutzerinteraktion nicht geprüft: jeder Klick auf Kadris Knopf (auch synthetisch) gibt die angemeldet | `68494dbdede3ee82` | 1/1 | `h1tap` „P3-1 synthetisch (offene Testoberfläche): HTMLElement.c“ · `h1tap` „P3-1 synthetisch (offene Testoberfläche): Zeiger-/Mausf“ | ja | ja |
| H1-I2 | Nutzerinteraktion im Player-Öffner ignoriert (userTap immer wahr) | `30ddffa7f63a73cf` | 1/1 | `h1tap` „P3-1 synthetisch (offene Testoberfläche): HTMLElement.c“ | ja | ja |
| H1-A1 | Testöffnungen in der Produktfassung (offenes Shadow-DOM, Markierung, Seitenbrücke auch ohne --test) | `0a827c7f6f730224` | 1/1 | `h1guard` „Produktfassung dieses Arbeitsbaums: Bau gelingt“ | ja | ja |
| H1-A2 | Bauwächter fehlt und Testöffnungen in der Produktfassung (Auslieferung mit offenem Shadow-DOM) | `ddf4094ae1cba60d` | 2/2 | `h1guard` „Produktfassung dieses Arbeitsbaums: unabhängig gezählt “ | ja | ja |
| H1-A3 | Bauwächter nicht eingebunden (Bau aus verunreinigter Quelle läuft durch) | `3ce8dcc4961e7ad0` | 1/1 | `h1guard` „Bau (build_unpacked, Produktfassung) aus Quelle mit „of“ · `h1guard` „Bau (tools/build.js, vollständig) aus Quelle mit „offen“ | ja | ja |
| H1-A4 | Wächter abgeschwächt: offenes Shadow-DOM und Shadow-Zählung nicht geprüft | `73e53fc853a959f4` | 2/2 | `h1guard` „Verunreinigung „offenes statt geschlossenes Shadow-DOM “ · `h1guard` „Positivkontrolle Testfassung: offenes Shadow-DOM erkann“ | ja | ja |
| H1-S1 | zentrale Grenze: Site-Prüfung des Ziels fehlt (Typprobe weiter durch typeProbeRefusal geschützt) | `2871599d4cc3e487` | 1/1 | keine | **nein** | ja |
| H1-S1g | Site-Prüfung in sessionAllowed und anonym-Setzung für fremde Sites in guard() entfernt | `64b040ceb3acc153` | 2/2 | `h1ctx` „Ziel fremde Site → keine Sitzung“ · `h1ctx` „Ziel PSL: github.io-Nachbar → keine Sitzung“ | ja | ja |
| H1-S2 | zentrale Grenze: Schema-Prüfung des Ziels fehlt | `61601f97e2d7dece` | 1/1 | `h1ctx` „Ziel https-Dokument → http-Ziel derselben Site → keine “ | ja | ja |
| M2x | M2 (Original) + H1-S1g: Site-Prüfung an allen drei Stellen entfernt | `181126b58d4d7929` | 4/4 | `probe` „kein Abruf: andere Site“ · `atpe` „E5: andere Site“ | ja | ja |
| M8x | M8 (Port) + H1-S1g | `fd708c09dba4185b` | 4/4 | `probe` „kein Abruf: andere Site“ · `h1ctx` „Ziel fremde Site → keine Sitzung“ | ja | ja |
| M10x | M10 (Original) + H1-S2: Schema-Prüfung in beiden Stellen entfernt | `131518e1e07da0ac` | 3/3 | `probe` „kein Abruf: https-Seite, http-Quelle“ · `h1ctx` „Ziel https-Dokument → http-Ziel derselben Site → keine “ | ja | ja |

### Auditmutationen Y1–Y9 (originaler Prüfer `y_own_mutations.py`, unverändert, gegen `f21c530`)

Auditprüfer per SHA-256 gegen die `SHA256SUMS` des Audits geprüft und unverändert in einem Scratch-Verzeichnis ausgeführt.
Kontrolle: `yb3` 14/16 (C6b, C9 – bekannte Auditbefunde, außerhalb H1), `yb4` 21/22 („y01 KOMBI“ – identisch mit dem
Auditprotokoll `y_b4-end.txt`), `xb4` 81/81, `xb3` 9/9, `yb2` 29/29, `fresh` 32/32, `planhelper` 565/565.

| ID | Diff-SHA256 (Präfix) | aktiv | benannte Zusicherung (OK Kontrolle → FAIL Mutant) | erkannt | zurückgesetzt |
|---|---|---|---|---|---|
| Y1 | `33189b549ce26353` | 1/1 | `yb3` „C6 synthetisches loadstart“ | ja | ja |
| Y2 | `b5a87f62f120a120` | 1/1 | `yb3` „C8 Rücksprung der Dokumentachse“, „C9b nach dem Bruch“ | ja | ja |
| Y3 | `0fc2313fcf6b90f4` | 1/1 | `yb2` „K5b-hart“, „A1 neue Generation“ | ja | ja |
| Y4 | `26a59ada76de87e9` | 1/1 | `yb2` „K9b-hart scopeOk liefert 1“ | ja | ja |
| Y5 | `9dcdc27797806c31` | 1/1 | `yb4` „y03 Grenze“ | ja | ja |
| Y6 | `02b449a1afbef53b` | 1/1 | `yb4` „y01/y02/y07 SCHLUESSEL“ | ja | ja |
| Y7 | `463c2cc4ea1050c1` | 1/1 | `yb4` „y01 FIRST“ (= P7a, Diagnosezähler) | ja | ja |
| Y8 | `22d5c6cff1a9aec8` | 1/1 | `yb3` „C12 Pflichtfälle“ | ja | ja |
| Y9 | `c163d2f5a382bf96` | 1/1 | Auditzusicherung `yb3` „C5 unterdrücktes loadstart“ bleibt OK; Entwicklerprüfer `b3dev` „B3-22 unterdrücktes loadstart + gefälschte frühe kadri-ls“ OK → FAIL | nur durch `b3dev` | ja |

8/9 über die Auditzusicherungen, Y9 über den Entwicklerprüfer – identisch mit dem Ergebnis des Audits. H1 ändert keine dieser
Codestellen; die Reproduktion belegt nur, dass H1 die DASH-Prüfungen nicht verändert.

## 10. Regression (Endstand, Testfassung und Produktfassung neu gebaut, eigener Netz-Namespace)

Lauf am Baum `8002546` (Worktree, Testfassung `dist/test` und Produktfassung `dist/chrome` dort neu gebaut, byte-gleich mit
den Mutationsläufen), seriell in einem eigenen Netz-Namespace, 19:58–20:44.

| Gruppe | Ergebnis |
|---|---|
| Komponenten (32 Programme: `test_p0a_*`, `test_p1_*`, `test_p2_*`, `test_dash_*` ohne Erweiterung) | **32/32 Exit 0**, u. a. `test_p0a_auth_type_probe` 22/22, `test_p0a_auth_probe_binding` 9/9, `test_dash_gate` 122/122, `test_dash_mpd` 63/63 |
| Erweiterung (Testfassung) | `test_p0a_auth_nogo_ext` 19/19, `test_p0a_auth_dnr_ext` 5/5, `test_p0a_auth_type_probe_ext` 35/35, `test_p0a_nocors_extension` 2/2, `test_basic` 7/7, **`test_mp4` 143/143**, `test_hls` 24/24, `test_frame_ui` 61/61, `test_direct_dl` 87/87, `test_dash_bind` 30/30, `test_helper` 18/18, `s3d_dash_page_e2e` 10/10, `s3d_dash_page_redirect_e2e` 17/17, `test_dash_dl` 29/29, `test_p0b_m9_header_lifetime_ext` 27/27, `test_h1_cookie_context_ext` 80/80, `test_h1_trusted_tap_ext` 10/10 |
| `test_dash_msg.py` | **20/23**, Exit 1 – außerhalb H1 (`bc830c8`). Die drei FAIL-Namen sind **identisch** mit der Basis `e5ec02f` (Vergleich der FAIL-Zeilen ohne Messwerte: kein Unterschied): „Diagnose (zeitnah): Eintrag dash:manifest mit Bindung ambiguous(start-timing)“, „… Manifest eingeordnet (VOD, 1 Periode, …)“, „… Netzwerk: 1 gelesenes DASH-Manifest; Registry verweist auf die DASH-Ebenen …“ |
| Produktfassung `test_p0a_auth_prod_ext` | 7/7 |
| Auditprüfer (unverändert) `x_bridge_audit.js` / `x_audit_ext.py` gegen die Produktfassung | 14/14 / 12/12 |
| Node (alle `tests/*_check.js`, `tests/channel/*_check.js`) | alle Exit 0, u. a. `confidential_names_check` PASS, `h1_bridge_context_check` 209/209 (Chrome) und 200/200 (Firefox), `h1_artifact_guard_check` 26/26, `guard_check` 23/23, `type_probe_bridge_check` 55/55, `ff_net_check` 19/19, `channel_mutation_check` 53 Mutanten PASS |
| Playermatrix `s4a_dash_player_matrix.py` (voll) | **346/346** |

Basis-Vergleichswerte (`e5ec02f`, gleiche Umgebung): `test_dash_msg` 20/23, `test_p0a_auth_nogo_ext` 19/19,
`test_p0a_auth_dnr_ext` 5/5, `test_p0a_auth_type_probe_ext` 35/35, `test_p0b_m9_header_lifetime_ext` 27/27 (je
einmal mit den Basis-Prüfern und mit den echten Eingaben aus Commit 1, beide Male gleich), `test_p0a_auth_prod_ext` 7/7, `x_bridge_audit` 14/14, `x_audit_ext` 12/12, `ff_net_check` 19/19.

**Gegenprobe alte Eingabemethode:** `test_mp4.py` (unverändert seit der Basis) am Endstand mit der **Basis-`common.py`**
(`HTMLElement.click()` auf Kadris Knopf): 53 Zusicherungen OK, dann **Abbruch** (Zeitgrenze in `open_player`) beim Fall „Seite
verlangt Anmeldung (Cookie der Seite)“ – das nur angemeldet abrufbare MP4 spielt nach einem synthetischen Klick nicht, weil die
angemeldete Typprobe ein echtes `isTrusted` verlangt. Das ist der beabsichtigte Funktionsverlust 4 (Abschnitt 11), kein
FAIL-Nachweis und kein PASS; mit echter Eingabe (Commit 1) 143/143. Die Produktlogik wurde dafür nicht abgeschwächt, die
MP4-/HLS-Zusicherungen sind unverändert.

## 11. Funktionsverluste, Leistung, offen/nicht geprüft

**Funktionsverluste (bewusst, fail closed):**
1. **Eingebettete Fenster** (auch iframe derselben Origin): Untertitel, „Hier speichern“, Anhangprobe, Helfer-Abruf laufen
   anonym; Diagnose „mit Browsersitzung“ wird nicht ausgeführt. Anmeldepflichtige Inhalte in iframes sind über diese Wege nicht
   mehr erreichbar (an der Basis mit Cookies, die der Browser dem iframe teils selbst verweigert hätte).
2. **Zweck leer/unbekannt** → immer anonym. Alle Produktaufrufer setzen ihren Zweck; ein künftiger Aufrufer ohne Zweck verliert
   die Sitzung, bis er in `SESSION_PURPOSES` und der Prelude-Liste aufgenommen ist.
3. **Herabstufung https → http derselben Site** (direkt oder per Weiterleitung) verliert die Sitzung (Regel 81).
4. **Synthetische Klicks** auf Kadris Knopf (Skripte, Relais aus eingebetteten Fenstern, Hilfstechnik, die synthetische
   Ereignisse sendet) geben keine angemeldete Typprobe frei; eine **nur mit Anmeldung** abrufbare MP4 spielt dann nicht im
   Kadri-Player (Relais-Prüffall: Player bleibt zu). Echte Maus und echte Tastatur gemessen; echter Touch nicht geprüft (Abschnitt 11, offen).
5. **Firefox**: jede Brückenanfrage anonym (Firefox liefert kein `documentLifecycle`, die Firefox-Prelude keinen Zweck). An der
   Basis gingen Cookies derselben Site aus jedem Kontext mit.
6. **Navigation/inkonsistente Absenderangaben**: Anfragen während einer Navigation (Tab-Origin ≠ Dokument-Origin) und aus
   prerender/Cache/Entladen laufen anonym bzw. werden für Typprobe/Diagnose C abgelehnt.
7. `attachment-probe` und `helper-pull` haben einen Zweck erhalten, sind im Produkt aber weiterhin **nicht erreichbar**
   (Abschnitt 1); ihr Verhalten ist nur über die Testbrücke gemessen.

**Leistung:** keine zusätzlichen Netzabrufe, kein zusätzlicher Speicherzugriff. Regel 81 entsteht im selben
`updateSessionRules`-Aufruf wie Regel 80 (kein zusätzlicher DNR-Aufruf). Je Anfrage konstante Prüfkosten (drei `URL`-Zerlegungen,
zwei PSL-Abfragen). `'refuse'` spart Abrufe. Nicht gesondert gemessen (R-PERF außerhalb H1).

**Offen / nicht geprüft:**
- Echter Firefox (nur Node-Prüfer mit Firefox-typischen Absenderangaben; `documentLifecycle`-Verhalten laut Dokumentation).
- Diagnose-Oberfläche E2E: Diagnose über die Testbrücke des echten Browsers gemessen (Zweck `diagnose`, Varianten A/B/C), die
  Helfer-Diagnose-Oberfläche selbst nicht (braucht einen fehlgeschlagenen Helfer-Auftrag).
- Echte Touch-Eingabe (nur Maus und Tastatur gemessen).
- Edge/Vivaldi, Android, reale Websites, reale Anmeldungen (keine echten Zugangsdaten verwendet).
- **Release-CI:** Der Wächter läuft in `tools/build.js` lokal. Ob eine tatsächliche Auslieferung durch ihn läuft, ist nicht
  belegt; Einbindung in Signier-/Lieferworkflow vor Gate 4 (nicht Teil von H1, gesonderte Freigabe nötig).
- Der Wächter erkennt die bekannten Test-Öffnungen per Muster; eine neue, anders benannte Testöffnung erkennt er nicht.

## 12. Abgrenzung zu §9 (nicht bearbeitete Befunde)

Nicht implementiert: P2-1 (TOCTOU), P3-3, P3-4, Wiederöffnen, Doppelabruf, Netzlimit, `bc830c8`/`test_dash_msg`, N-B3-1, N-B3-2,
N-B4-1, N-T-1, R-PERF. Keine Verschärfung festgestellt:
- **P2-1 TOCTOU** bleibt offen: `port.sender` und `tab.url` sind Momentaufnahmen beim Verbindungsaufbau. H1 verlangt zusätzlich
  Origin-Gleichheit Tab ↔ Dokument; der gemessene Wettlauf „Navigation zwischen Port/Anfrage und Abruf“ ist an Basis und Ende
  sicher (∅). Eine Navigation **nach** der Prüfung während des laufenden Abrufs ist nicht abgedeckt (wie an der Basis).
- Doppelabruf/Netzlimit: H1 erzeugt keine zusätzlichen Abrufe (`'refuse'` verringert sie).
- DASH (N-B3-*, N-B4-1, `bc830c8`): keine DASH-Datei geändert; `test_dash_msg.py` Abschnitt 10.

## 13. Abweichungen und Restbefunde

**Abweichungen vom Ablauf:**
- Y-Kontrolle Lauf 1 scheiterte an der Umgebung (Playwright-Python 1.58 erwartet `chromium_headless_shell-1208`, installiert ist
  1243; `HelperWin` nicht übersetzt). Behebung ohne Prüferänderung: `PLAYWRIGHT_BROWSERS_PATH` auf ein Scratch-Verzeichnis mit
  Verweisen 1208 → 1243, `javac` für `HelperWin`. Lauf 1 als `ymut-all-run1-umgebungsfehler.log` aufbewahrt, **nicht** gewertet.
- Ergänzungsmutationen (H1-S1, H1-S1g, H1-S2, M2x, M8x, M10x) nach Lauf 1 hinzugefügt, nachdem M2/M8/M10 unerkannt blieben
  (Commit `8002546`). Die ursprünglichen Mutationen blieben unverändert und sind als nicht erkannt gewertet.
- Aktivierungsnachweis für H1-A1…A3 zunächst falsch negativ (Prüfzeile war unveränderter Kontext); `diff_activation` prüft seitdem
  die erste geänderte Ersetzungszeile. EVAL berechnet die Aktivierung aus `diff.patch` neu.
- Während der Entwicklung von Commit 1: `real_tap` meldete Knöpfe im verkleinerten Layout-Sichtbereich fälschlich als
  unerreichbar (INVALID „Player öffnet nicht“); Abgleich auf `cssLayoutViewport` korrigiert, bevor die Rotnachweise liefen.
  Ebenso wurde der Relais-Fall in eine CORS-Positivkontrolle und einen nocors-Prüffall getrennt (ein nocors-Video spielt ohne
  Probe nicht, der Tipp wartete vorher nicht auf das Video).
- Basis-Rotnachweise liefen mit den Prüfern aus Commit 1 in einem Basis-Arbeitsbaum (`e5ec02f` + Testdateien aus Commit 1);
  dieser Baum wurde danach zurückgesetzt und entfernt.

**Restbefunde:**
- P7a (Diagnosezähler `plan.admitted` von Entwicklerprüfern nicht zugesichert), P8b (nicht als äquivalent bewiesen) – seit P0-B.
- `yb3` C6b/C9 und `yb4` „y01 KOMBI“ rot in der Kontrolle – bekannte Auditbefunde außerhalb H1, unverändert.
- `test_dash_msg.py` 20/23 (`bc830c8`) – außerhalb H1, Abschnitt 10.
- Firefox nicht im echten Browser geprüft; Release-CI-Einbindung des Wächters offen.

## 14. Commits und Reproduktion

Basis `e5ec02f8c32ebb83391202638be2ab54d209f9e2`. Commits auf `fix/p0-hardening-h1-cookie-context` (ohne Force-Push):

| # | Commit | Inhalt |
|---|---|---|
| 1 | `f27f257` | Tests: Inventar und Rotnachweise (Prüfer, echte Eingabe in `common.py`, Abschnitte 1–2) |
| 2 | `3d8dc3e` | Hintergrund: zentrale Cookie-Vertrauensgrenze inkl. Senderprüfung (P2-2, P3-2), Chrome + Firefox, Zwecke in src |
| 3 | `44c0e8a` | Player: angemeldete Typprobe nur nach echter Nutzereingabe (P3-1, `isTrusted`) |
| 4 | `8a0e3e3` | Bau: Produktartefakt-Wächter (`tools/artifact-guard.js`, Einbindung in `tools/build.js`) |
| 5 | `f21c530` | Tests: H1-Mutationsprüfer |
| 5b | `8002546` | Tests: Mutationsabschluss (Ergänzungsmutationen) – letzter Code-/Prüferstand |
| 6 | Branchspitze | dieser Bericht (nur `docs/handoffs/P0-HARDENING-H1-COOKIE-CONTEXT.md`) |

Die Endprüfungen liefen am Baum von `8002546`; der Berichtscommit ändert nur diese Datei (`git diff 8002546 <Spitze> --stat`
nennt nur sie). Keine Änderung an `main` oder früheren Branches, kein PR, kein Merge, kein Release.

**Reproduktion** (Chromium unter `/opt/pw-browsers/chromium`, `xvfb-run`; E2E-Prüfer nutzen feste Ports, parallel nur in
getrennten Netz-Namespaces, z. B. `unshare -n` mit Loopback):

```sh
node tools/build.js --test                                   # dist/chrome, dist/firefox (+ Wächter), dist/test
node tools/artifact-guard.js dist/chrome                     # Exit 0
node tools/artifact-guard.js dist/test                       # Exit 1 (Testöffnungen gemeldet)
node tests/h1_bridge_context_check.js chrome/background.js   # 209/209
node tests/h1_bridge_context_check.js firefox/background.js  # 200/200
node tests/h1_artifact_guard_check.js .                      # 26/26
node tests/guard_check.js chrome/background.js               # 23/23
node tests/type_probe_bridge_check.js chrome/background.js   # 55/55
cd tests
KADRI_EXT=../dist/test KADRI_CHROMIUM=/opt/pw-browsers/chromium xvfb-run -a python3 -u test_h1_cookie_context_ext.py   # 80/80
KADRI_EXT=../dist/test KADRI_CHROMIUM=/opt/pw-browsers/chromium xvfb-run -a python3 -u test_h1_trusted_tap_ext.py      # 10/10
KADRI_EXT=../dist/chrome KADRI_PROD_EXT=../dist/chrome xvfb-run -a python3 -u test_p0a_auth_prod_ext.py               # 7/7
cd ..
# Mutationen (Wegwerf-Worktrees unter AUDIT_DIR; Protokolle AUDIT_DIR/logs/mut/<ID>/)
AUDIT_DIR=<scratch> H1_END=<commit> python3 tests/h1_mutation_check.py CTRL
AUDIT_DIR=<scratch> H1_END=<commit> python3 tests/h1_mutation_check.py ALL     # bzw. DEV | H1 | <IDs>
AUDIT_DIR=<scratch> H1_END=<commit> python3 tests/h1_mutation_check.py ORIG    # Ports: Originaltext fehlt
AUDIT_DIR=<scratch> H1_END=<commit> python3 tests/h1_mutation_check.py EVAL    # summary.json
```

Rotnachweis an der Basis: Basis-Arbeitsbaum `e5ec02f`, Testdateien aus `f27f257` hineinkopieren, Testfassung bauen, dieselben
Befehle. Auditmutationen Y1–Y9: originaler `y_own_mutations.py` aus dem Auditpaket (SHA-256 gegen dessen `SHA256SUMS`) in einem
Scratch-Verzeichnis gegen den Endstand; für Python-Playwright 1.58 `PLAYWRIGHT_BROWSERS_PATH` auf ein Verzeichnis mit
`chromium_headless_shell-1208` → installierte Version.

Dieser Bericht ist **keine Abnahme** und kein Gate-2-GO. Gates 2–4 bleiben gesperrt.
