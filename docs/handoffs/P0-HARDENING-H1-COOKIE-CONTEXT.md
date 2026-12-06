# Kadri – P0-Härtung H1: Cookie-Vertrauensgrenze und echte Nutzerinteraktion

Entwicklerbericht (Lead Developer), **keine Abnahme**. Gates 2–4 bleiben gesperrt; kein Gate-2-GO.
Branch `fix/p0-hardening-h1-cookie-context`, Basis `e5ec02f8c32ebb83391202638be2ab54d209f9e2`
(P0-B NO-GO-Korrekturen, Re-Audit `4d39227` PASS).

Umfang nur: **P2-2** (Cookie-Vertrauensgrenze aller Brückenzwecke), **P3-2** (fehlende/inkonsistente Absenderangaben,
Dokumentbindung), **P3-1** (echte Nutzerinteraktion, Schutz gegen ausgelieferte Testfassung).

> Stand dieses Abschnitts: Commit 1 (Inventar und Rotnachweise). Ergebnisse der Korrektur, Mutationen, Regression und
> Reproduktion folgen im Berichtscommit.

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
