# Unabhängiger Re-Audit P0-B – NO-GO-Korrekturen (B2/B3/B4, Testintegrität)

Rolle: unabhängiger Sicherheitsprüfer, nicht Implementierer. Ausgangslage: **NO-GO** aus `82ffe8c`. Berichte und grüne
Zählungen des Entwicklers galten nicht als Nachweis; jede Aussage unten beruht auf einem eigenen Lauf dieses Audits
(Prüfer, Werkzeuge, Protokolle und SHA256SUMS unter `docs/handoffs/audit-p0b-evidence-nogo-recheck/`).

Eingehalten: keine Änderung an Produktcode oder regulären Entwicklertests, kein Merge, kein Force-Push, kein Release, keine
Pakete, kein P0-C/P1, keine erweiterte Berechtigung, kein neuer authentifizierter Abruf, keine neue MAIN-Instrumentierung.
P0-A bleibt vollständig wirksam. **Gates 2–4 bleiben gesperrt – unabhängig von diesem Ergebnis.**

## 1. Executive Summary

**P0-B-Abnahme: PASS** (mit P3-Restbefunden; Gates 2–4 bleiben gesperrt, P0-A bleibt wirksam)

- **B3** (F-B3-1/2/3): behoben. `kadri-ls` ist nur noch Diagnosezähler; jede Medienepoche hat eine monotone Generation;
  Grenze, Abrufe und „jetzt“ liegen auf einer Achse (`timeOrigin + performance.now`/Resource Timing), Vertrag
  `dashHitAdmit` ohne Zukunftstoleranz. Rot an `085c79d` (`x_b3_epoch.py` 5/9; gebaute Erweiterung `test_dash_bind.py`
  `lsfake` 29/30), grün am End-Stand (9/9; 30/30). Eigener Vertragsprüfer 14/16: zwei **P3**-Vertragsabweichungen
  (N-B3-1 Achsenbruch erst in derselben Auswertung, nur Komponente; N-B3-2 Navigation macht eine unsichere Epoche ohne
  Medienereignis wieder sicher, nie rückdatiert).
- **B2** (F-B2-1/2): behoben. `scopeOk` fail-closed (nur Rückgabe `=== true`), Generation an Angebot und Prüfung; harte Ports
  K5b/K9/K9b und asynchrone Gegenproben 29/29 (Basis 13/29), isolierte Positivkontrollen A8/L3 je 1/1 (die Prüfung sperrt nicht pauschal).
  Alle sechs Aufrufer übergeben strikt boolesche Scopes.
- **B4** (F-B4-1..4): behoben. Planfenster nur aus zulässigen vollständigen Projektionen (Helper-Modell), kein first-wins,
  > 64 Projektionen fail-closed. `x_b4_planwin.py` 79/81 → 81/81 (INFO-Verstöße 0), Helper-Referenz 565/565, eigene
  Projektions-MPDs 21/22 (Basis 10/22). Neu **N-B4-1 (P3)**: zwei je für sich zulässige **Teil**projektionen ergeben eine
  gebundene Gesamtauswahl, die der Helper ablehnt (`track-collision`); der Angebotspfad lehnt sie erneut ab (`dashGateFor`),
  P0-A sperrt zusätzlich – kein Angebot, nur eine positive Bindungs-/Diagnoseaussage. Auch an der Basis vorhanden.
- **Testintegrität** (F-T-2..5): Exitcode-Vertrag 12/29 → 29/29 (eigene Zusatzproben 10/11, Rest Information/P3),
  `test_dash_dl.py` 29/29, Matrix g1/h3 erzeugt und geprüft, b1/b2/c2-Vertrag begründet ersetzt. `test_dash_msg.py`
  bleibt 20/23 (Exit 1); Ursache unabhängig bestätigt: `bc830c8` (P0-A-Identitätspfad), Vorgänger 23/23 – kein B2–B4-Befund.
- **Mutationen:** Entwickler-Mutationsprüfer mit frischem CTRL: 51 Mutanten, alle aktiviert und aufgeräumt, **49 erkannt**; P7a (äquivalent) und P8b (unerreichbar) unabhängig bestätigt. Eigene Mutationen Y1–Y9: 8/9 über vorab benannte
  Zusicherungen erkannt (Y9 nur durch einen Entwicklerprüfer). P7a ist äquivalent (nur Diagnosezähler), P8b strukturell
  unerreichbar.
- **Vollregression End-Stand:** 32 Chromium-Komponenten 650/650; 43 Node-Programme alle Exit 0 (Kanal-Mutation 53 Mutanten
  nach frischem `dist/test`-Bau); Erweiterung, Produktfassung, Helper-Harness, Auditprüfer `fee02fc`/`82ffe8c` grün;
  `test_mp4.py` 143/143 auch mit ursprünglichem `common.py` (`f6a0d75`). Matrix: Vollmatrix 346/346 (Basis 324/331 mit Exit 0), p1 5 × 11/11 je Stand, r2 auch unter paralleler Last grün.
- **P0-A-Invarianten:** in allen Läufen 0 Angebote/Pläne/Starts/Jobs/Dateien/Helper-Abrufe aus Browser-Tabs; Sperrdateien
  (`channel/channel-downloads.js`, `channel/channel-service.js`) und `chrome/` seit P0-A unverändert.

Keine Restbefunde der Stufen P0–P2 offen. Offene P3-/Informationspunkte und Empfehlungen: Abschnitte 15–17.

## 2. Commit- und Build-Identität

| Rolle | Commit |
|---|---|
| NO-GO-Basis | `085c79db43304382e75c3189f86938f4dbce7288` |
| geprüfter Produkt-/Teststand | `c525dddde973aab7d6cfe4167f433e71eaa3d75d` |
| veröffentlicht (`fix/p0b-evidence-nogo`) | `e5ec02f8c32ebb83391202638be2ab54d209f9e2` (Elter `c525ddd`, ändert nur `docs/handoffs/P0B-EVIDENCE-NOGO-FIXES.md`, +582) |
| Vor-Audit (NO-GO) | `82ffe8c829852392f157e0c04a6cbb8c8b64ce93` (`audit/p0b-dash-evidence-review`) |
| P0-A-Re-Audit / P0-A-Produkt | `fee02fcb4614fe4de1b042eecff3599d76a89d7a` / `f6a0d75efb3b60aecdb8b8e2d348daa27574abe6` |
| Helper (`Owndot/video-assistent-helper`) | `6e553fcb82b437ce0be487233dd35f41958bade6` (unverändert) |

Frischer Klon, frischer Abruf aller Refs vor Beginn und vor der Veröffentlichung (`main` = `cd00ded`, unverändert).
Commitkette `085c79d..c525ddd`: 10 Commits (e001b75, 44c649f, 904c760, 64c6423 B3, 9d58307 B2, 852efad B4, de2e6b7,
7c43c8c, 5ca0f22, c525ddd). Produktdiff nur `src/038, 039, 040, 046, 060, 105, 280` (+224/−89); leer für `chrome/`,
`firefox/`, `channel/`, `helper/`, `tools/`, `vendor/`, Manifeste. Baumidentität `c525ddd` ↔ `e5ec02f` für alle Bau-,
Produkt- und Testpfade.

Bauten (eigener Wrapper um `tools/build.js` und `tests/build_unpacked.js`):

| Fassung | `content.js` SHA-256 | Baumhash (`find . -type f \| sort \| xargs sha256sum \| sha256sum`) |
|---|---|---|
| End Test | `1a2dbb415b27c0a7…62a2bd2` | `02e4b01f…f2044e89` (= Entwicklerangabe; die geladene Kopie enthält zusätzlich Chromes `_metadata/`) |
| End Produkt | `baeacb63efb58200…f1f7acb` | `d8039cba…432758cc` (= Entwicklerangabe) |
| Basis Test / Produkt | `778892587ec0fe5f…50897c89` / `c2ff97157b55d8d6…82b73333` | identisch zum Vor-Audit |
| `background.js` / `manifest.json` (alle) | `de137bdaa3435618…f578f882` / `736742e0b3f45679…c0615` | unverändert |

Umgebung: Chrome for Testing 158.0.8127.88, Node 22.23.5, Python 3.13.18, Playwright 1.63.0, Java 21.0.13,
ffmpeg 6.1.1; 4 Kerne. Helper-Harness `.so`-Hashes identisch zu den Vor-Audits. Fixtures (`make_b1_fixtures.sh`,
`make_s4a_fixtures.sh`) und gepinnte Player (dash.js 4.7.4 `3a1db51e…`, 5.2.1 `3a22b1f4…`, Shaka 4.11.7 `d2df9207…`) wie
im Vor-Audit (Hashes übereinstimmend). Netzisolation: jeder Browserlauf in eigenem Netz-Namespace (`unshare -n`, nur
Loopback; `tools/ns.sh`).

## 3. Methodik und Phase 0 (§3)

Zuerst die **unveränderten** Prüfer aus `82ffe8c` an `085c79d`, dann am End-Stand:

| Prüfer (82ffe8c) | `085c79d` | End-Stand |
|---|---|---|
| `x_b1_e2e.py` (7 Varianten) | 70/70 | 70/70 |
| `x_b2_async.js` | 26/26 (K5b/K9/K9b „true“ = blind/fail-open) | 26/26 (K9/K9b `false`; K5b `true`, alte Welt ohne `gen`, siehe 6.2) |
| `x_b3_epoch.py` | **5/9** – FAIL `kadri-ls`-Rückdatierung, 2× Uhrensprung rückwärts, Versatz −600 ms | 9/9 |
| `x_b4_planwin.py` (39 MPDs) | **79/81** – FAIL s08 SOUND, s09 COMPL; INFO s02 14, g10 5 Treffer außerhalb des Plans | 81/81, INFO 0 |

Alle Befunde aus `82ffe8c` sind an `085c79d` reproduziert. Ports (wo der Originalprüfer das neue Verhalten nicht mehr
erfasst): B3-Uhrenfälle (Date.now → `performance.now`) in `y_b3_contract.py` C8–C11; B2 K5b/K9/K9b als **harte**
Zusicherungen in `y_b2_fresh.js`. Die Einzelverstöße B3 5/9 und B4 79/81 + INFO verschwinden einzeln (je Fall grün am
End-Stand, INFO-Zähler 0 in allen 39 MPDs).

## 4. Befundstatus

| Befund | Schwere (82ffe8c) | Status | Beleg (eigener Lauf) |
|---|---|---|---|
| F-B3-1 `kadri-ls` datiert zurück | P1 | **behoben** | `x_b3_epoch` „Härtung kadri-ls“ FAIL → OK; `test_dash_bind.py lsfake` (End-Prüfdatei) gegen Basis-Bau 29/30, End 30/30; `y_b3` C5 |
| F-B3-2 Uhrensprung → gleiche Epoche | P1 | **behoben** | `x_b3_epoch` 2 Fälle FAIL → OK; `y_b3` C3 (gleiche ms, gleiche `at`/`by`, neue `gen`), C8/C9b |
| F-B3-3 gemischte Achsen | P2 | **behoben** | `x_b3_epoch` „Versatz −600 ms“ FAIL → OK; `y_b3` C11/C12; Codeprüfung aller Evidenzpfade |
| F-B2-1 `scopeOk` fail-open | P1 | **behoben** | `y_b2` K9-hart 4/4, K9b-hart 6/6 (Basis 7 FAIL); Aufrufer-Inventar |
| F-B2-2 Epochenidentität blind | P2 | **behoben** | `y_b2` K5b-hart, G1, A1–A3, A9, R1, L1 (Basis FAIL) |
| F-B2-3 Relais | Information | Information, belegt | `y_b2` R1 |
| F-B4-1 ausgeschlossene Projektion | P1 | **behoben** | `x_b4` s08 SOUND FAIL → OK; Helper-Referenz 565/565 |
| F-B4-2 first-wins | P1 | **behoben** | `x_b4` s09 COMPL FAIL → OK; `y_b4` y06/y07 (Basis y06 SOUND FAIL) |
| F-B4-3 Darstellungen außerhalb des Plans | P2 | **behoben** | INFO s02 14 → 0, g10 5 → 0 |
| F-B4-4 Fenster abgelehnter MPDs | P2 | **behoben** | `y_b4` y03 (Basis `bound` ohne Plan) → `kein-plan`; Helper-Referenz |
| F-T-1 OM2/OM3b nur Audit | P2 | **behoben** | OM2s/OM3b durch reguläre Prüfer erkannt (Abschnitt 13) |
| F-T-2 Exitcodes | P2 | **behoben** | `exit_contract_check.py` Basis 12/29 → 29/29; `y_exit_probe` 6/11 → 10/11 |
| F-T-3 `test_dash_dl.py` | P2 | **behoben** | 29/29, Exit 0 |
| F-T-4 Matrix g1/h3 | P3 | **behoben** | g1/h3 erzeugt und geprüft (Matrix) |
| F-T-5 Matrix b1/b2/c2 | Information | Vertrag begründet ersetzt | Abschnitt 9.3 |
| **N-B3-1** Achsenbruch in derselben Auswertung | – | **neu, P3** | `y_b3` C9 |
| **N-B3-2** Navigation hebt unsichere Epoche ohne Medienereignis auf | – | **neu, P3** | `y_b3` C6b |
| **N-B4-1** Kombination zulässiger Teilprojektionen | – | **neu, P3** (an der Basis ebenso) | `y_b4` y01 KOMBI |
| **N-T-1** `lib.js`: `process.exitCode = 0` nach FAIL überschreibbar | – | **neu, P3/Information** | `y_exit_probe` |
## 5. B3 – Epochenidentität, Vertrauensgrenze, eine Zeitachse (§4)

### 5.1 Codeprüfung (End-Stand, `src/060`, `src/038`)

- **Identität:** `dashEpochNew` vergibt `gen = ++dashGenSeq` (monotoner Zähler, nie aus Zeitstempeln); jede Epoche trägt
  `t` (Dokumentachse `performance.timeOrigin + performance.now()` über `dashNow()`), `by`, `src`, `nav` und `safe`.
  `safe` ist nur wahr, wenn der Aufrufer „sicher“ angibt, `t` endlich ist und die Achse weder vor noch während des Lesens
  gebrochen war (`broken0`, `dashClockBroken`). `dashEpochOf` prüft `dashClockBroken` beim Lesen erneut.
- **Vertrauensgrenze:** echte Medienereignisse (`loadstart`, `emptied`) über Dokument-Capture **und** Element-Listener
  (`dashEpochWatch`, auch für Elemente im geschlossenen Shadow DOM), Doppelzustellung je Ereignisobjekt per `WeakSet`
  entprellt. `e.isTrusted === false` → Epoche `seite-<typ>`, **unsicher** (keine Treffer bis zum nächsten echten Ereignis,
  Beobachtungs- oder Navigationswechsel). `kadri-ls` (page.js) erhöht nur noch einen Diagnosezähler (`dashEpochLs`) – keine
  Epochenquelle mehr (F-B3-1).
- **Beobachtungsgrenzen:** `dashEpochNote` setzt bei erstmals gesehenem Element `beobachtet`, bei geändertem `currentSrc`
  `quellwechsel`; `dashEpochOf` bei geändertem Navigationszähler `navigation`. Alle drei sind `safe: true` mit Grenze
  „jetzt“ – also **nie rückdatiert**, nur nach vorn konservativ.
- **Eine Zeitachse:** Grenze, Anfragebeginn `s`, Antwortende `t` und „jetzt“ stammen aus Resource Timing bzw. `dashNow()`;
  `Date.now` kommt in keinem DASH-Evidenzpfad mehr vor (eigene Suche: Beobachter `timeOrigin + startTime/responseEnd` →
  `seeUrl` → `dashSee` → `dashHit`; Mitleser fetch/XHR mit `dashNow()`; die übrigen `Date.now` in `src/040`/`src/060`
  betreffen HLS-/MP4-Heuristiken, Shadow-/Frame-Scans und Diagnose-Altersangaben ohne DASH-Evidenzbezug).
  (Information, vor P0-B vorhanden: ein Mitleser-Abruf zählt mit `s ≈ t = dashNow()` beim Absenden, also vor seiner Ankunft.)
  Gemeinsamer Vertrag `dashHitAdmit(h, from, now)`: `s > from`, `s ≤ t ≤ now`, alle endlich, keine Zukunftstoleranz; genutzt
  von `dashBindDecision`, `dashOfferOf` (`src/040`), `src/046` und der Diagnose (`src/280`).
- **Achsenbruch in derselben Auswertung:** `dashBindingFor` liest die Grenze (`dashFromOf` → `dashEpochOf`, prüft
  `dashClockBroken`) **vor** `dashBindDecision`; dessen eigenes `dashNow()` kann den Bruch erst feststellen, die laufende
  Entscheidung prüft ihn aber nicht mehr (`fromOk`/`isFinite(now)` nur). → eigener Fall C9 unten (N-B3-1).

### 5.2 Browserfakten (eigene Probe, Chromium 158)

`removeAttribute('src')` + `load()` lässt `currentSrc` auf der alten Blob-URL; das erneute Anhängen einer geschlossenen
MediaSource über dieselbe Blob-URL scheitert (MediaError 4); `video.srcObject = new MediaSource()` wirft `TypeError`;
`isTrusted` ist für echte Ereignisse `true`, für `dispatchEvent` `false` (boolean, kein fehlender Wert). Folgerung: ein neues
MSE-Medium ändert immer `currentSrc` (Beobachtungsgrenze `quellwechsel` greift auch ohne sichtbares `loadstart`); ein
unterdrücktes `loadstart` verschiebt die Grenze nur konservativ nach vorn. Ein Inhaltswechsel **innerhalb derselben
MediaSource** bleibt ohne Signal (inhärent, bekannt, nicht P0-B-spezifisch).

### 5.3 Eigener Vertragsprüfer `y_b3_contract.py` (echter Chromium, echte MSE, echte Resource-Timing-Zeiten)

Komponentenprüfer (Abschnitte aus `src/060`/`src/038` des Arbeitsbaums in der Seitenwelt). Fälle mit veränderter
`performance.now` sind **Simulationen** (in der Erweiterung kann die Seite die Uhr der isolierten Welt nicht verändern).

| Fall | End-Stand | Bemerkung |
|---|---|---|
| isTrusted real/synthetisch | OK | boolean true/false |
| C1 Positivkontrolle neue MSE | OK | 4 Appends `[791, 3967, 3313, 3313]`, 42 dekodierte Bilder, Bild blau |
| C2 doppelte Listener (Capture + Element) | OK | +1 bzw. +2 Generationen, keine Doppelzählung |
| C3 zwei Wechsel in derselben ms (eingefrorene Achse) | OK | verschiedene `gen` bei identischem `at`/`by` |
| C4 geschlossenes Shadow DOM | OK | Grenze ab Beobachtung, frühere Abrufe 0 |
| C5 unterdrücktes `loadstart` + gefälschtes frühes `kadri-ls` | OK | 3 vorher angefragte Stücke → 0 Treffer |
| C5b Beobachtungsgrenze `quellwechsel` | OK | danach angefragte Stücke positiv (3/bound) – sicher, nicht rückdatiert |
| C6 synthetisches `loadstart` | OK | Epoche unsicher, 0 Treffer (`epoche-unsicher`) |
| **C6b** synthetisches Ereignis, dann `pushState` ohne Medienereignis | **FAIL** | Navigation erzeugt neue sichere Epoche (`navigation`), danach 3 Treffer/bound → N-B3-2 |
| C7 echtes `emptied` vor späterem `loadstart` | OK | zwei Generationen, Zwischenstücke zählen nicht |
| C8 Achsenrücksprung (50 ms) vor der Auswertung | OK | unsicher, keine positive Entscheidung |
| **C9** Achsenbruch erst im `dashNow()` der laufenden Auswertung | **FAIL** | diese Auswertung `bound` (3 Treffer), Folgeauswertung `epoche-unsicher` → N-B3-1 |
| C9b Folgeauswertung nach dem Bruch | OK | geschlossen |
| C10 Vorwärtssprung +30 s | OK | `nicht-aktiv`, kein Bruch |
| C11 Wanduhr ±2 s (Simulation) | OK | Entscheidung identisch (Wanduhr ohne Einfluss) |
| C12 Pflichtfälle Vertrag | OK | 9600/9700/9800 bei Grenze 10000 → 0; `s == from` nein; `s > from` ja; `s > t` nein; `t > now` (+1 ms) nein |

Ergebnis End-Stand **14/16**, Basis `085c79d` 2/2 (die übrigen Fälle setzen die neuen Schnittstellen voraus und laufen dort
nicht – kein Rotnachweis, dafür dienen `x_b3_epoch.py` 5/9 und `test_dash_bind.py lsfake`).

**Port der ursprünglichen Uhrenfälle (§3):** `x_b3_epoch.py` (82ffe8c) verschiebt `Date.now`. Am End-Stand verwendet die
Evidenz `Date.now` nicht mehr; seine drei Uhrenfälle werden dort grün, weil die Wanduhr keine Rolle mehr spielt – sie prüfen
die neue Achse aber nicht. Die semantischen Ports auf `performance.now` sind C8–C11 (C8/C9b/C10/C11 grün, C9 rot, siehe
N-B3-1). F-B3-2 (Uhrensprung → gleiche Epoche) ist durch `gen` erledigt (C3: gleiche ms, gleiche `at`/`by`, verschiedene
Generation).

**OM3b-Diagnosezusicherung:** `dash_evidence_contract_check.js` „046 Diagnose: Anfragebeginn exakt auf der Grenze“ ist am
End-Stand OK und im Mutationslauf durch OM3b rot (Abschnitt 13).

### 5.4 Bewertung B3

F-B3-1, F-B3-2, F-B3-3 **behoben** (rot an `085c79d` in `x_b3_epoch.py` 5/9 und in der gebauten Erweiterung
`test_dash_bind.py lsfake`, grün am End-Stand). Neu, beide **P3**:

- **N-B3-1 (P3, Vertragsabweichung, nur Komponente):** Ein Achsenbruch, den erst das `dashNow()` der laufenden
  `dashBindDecision` bemerkt, schließt diese Auswertung nicht; erst die nächste ist `epoche-unsicher`. Die Treffer selbst
  erfüllen `s > from`, `t ≤ now` auf der (zurückgesprungenen) Achse. In der Erweiterung nicht auslösbar: `performance.now`
  ist monoton, die isolierte Welt kann die Seite nicht verändern. Minimaler Fix: nach `dashNow()` in `dashBindDecision`
  `dashClockBroken` prüfen (→ `epoche-unsicher`).
- **N-B3-2 (P3, Vertrags-/Dokumentabweichung):** Eine durch ein synthetisches Ereignis unsicher gemachte Epoche wird durch
  einen Navigationswechsel (seitengesteuert per `pushState`) ohne Medienereignis wieder sicher. Die neue Grenze ist „jetzt“
  (nie rückdatiert); es zählen nur danach angefragte Stücke. Der Entwicklerbericht nennt als Ende der Sperre „bis zum
  nächsten echten Medienereignis“ – tatsächlich auch Beobachtungs- und Navigationswechsel. Kein Rückdatierungs- oder
  Fremdzuordnungspfad (die Seite kann Abrufe ohnehin selbst erzeugen; Evidenzmodell bekannt).
- **Information:** „ohne eigenes `loadstart` bleibt der Start unbekannt“ (Entwicklerbericht §14) ist ungenau: die
  Beobachtungsgrenzen `beobachtet`/`quellwechsel` sind sicher und erlauben Kandidatenevidenz für danach angefragte Stücke
  (C5b). Das ist konservativ und vertragskonform (vorn begrenzt), nur die Beschreibung stimmt nicht.

## 6. B2 – Frischeprüfung (§5)

### 6.1 Codeprüfung und Aufrufer-Inventar

`dashOfferStill(d, bind, scopeOk)` (`src/105`): fehlendes/kein Funktions-`scopeOk`, Ausnahme oder Rückgabe `!== true` →
`false`; Element getrennt/fremdes Dokument → `false`; `ep.safe === false`, `ep.gen !== d.epochGen`, `at`/`by`
abweichend → `false`; danach aktuelle Netz-Kandidaten, gleiche Quelle/Revision, gebundene Entscheidung mit gleicher
Alternative. `dashOfferPin` heftet `epoch`, `epochBy`, `epochGen` beim Anbieten an.

| Aufrufer | Stelle | `scopeOk` | Rückgabetyp |
|---|---|---|---|
| Webseitenknopf vor `dashplan` | `src/105:389` | `() => pageDlFlowOk(rid)` | boolean (`IN_FRAME && !!fui.n && !fui.local` bzw. Vergleich) |
| Webseitenknopf nach Planantwort | `src/105:400` | dieselbe | boolean |
| Webseitenknopf vor `dashstart` | `src/105:414` | `() => pageDlFlowOk(planRid)` + `rid === planRid` | boolean |
| Player vor `dashplan` | `src/180:419` | `() => vp === st && st.orig === d.v` | boolean |
| Player nach Planantwort | `src/180:432` | dieselbe | boolean |
| Player vor `dashstart` | `src/180:446` | `() => vp === st && st.orig === d.v` | boolean |

Alle sechs Aufrufer übergeben eine Funktion mit strikt booleschem Ergebnis; kein Aufrufer verlässt sich auf das frühere
fail-open. (Information, unverändert seit vor P0-B: `pageDlFlowOk('')` ist `true` – ohne Ablauf-ID kein Ablauf-Scope.)

### 6.2 Harte Ports und asynchrone Gegenproben (`y_b2_fresh.js`)

Nutzt die unveränderte Welt `mk()` aus `x_b2_async.js` (82ffe8c; echte Abschnitte aus `src/105`/`src/180`), Epoche mit
`gen`/`safe` wie `dashEpochOf` am End-Stand. P0-A-Sperre testseitig ersetzt (kein Produktbeweis).

| Fall | `085c79d` | End-Stand |
|---|---|---|
| G0 Gegenkontrolle frisch → true | OK | OK |
| **K5b-hart** neue Generation bei identischem `at`/`by` → false | FAIL | OK |
| G1 gleiche Generation, Epoche unsicher → false | FAIL | OK |
| **K9-hart** `scopeOk` = undefined / false / null / Objekt → false (4) | 4× FAIL | 4× OK |
| **K9b-hart** `scopeOk` liefert 1 / "true" / {} / undefined / wirft / false → false (6) | 3× FAIL | 6× OK |
| G2 Gegenkontrolle danach → true | OK | OK |
| G5 Angebot ohne `epochGen` → false | FAIL | OK |
| G6 `dashEpochOf` warf beim Anheften → nie frisch | OK | OK |
| A1 neue Generation bei offener Auswahl → 1 dashplan / 0 dashstart | FAIL | OK |
| A2 neue Generation während der Planantwort → 1/0, keine Auswahl | FAIL | OK |
| A3 „läuft schon“ nach Generationswechsel → nicht übernommen | FAIL | OK |
| A4 (OM2) Ablauf abgebrochen → 1/0 | OK | OK |
| A5 Registry-Revision → 1/0 · A6 Alternative → 1/0 · A7 Fremdkandidat frisch → 1/0 | OK | OK |
| **A8 Positivkontrolle isoliert → 1/1** | OK | OK |
| A9 neue Generation vor dem Plan → 0/0 | FAIL | OK |
| R1 Relais neue Generation → 1/0 | FAIL | OK |
| L1 Player neue Generation → 1/0 · L2 Original gewechselt → 1/0 | FAIL / OK | OK / OK |
| **L3 Player-Positivkontrolle isoliert → 1/1** | OK | OK |

Ergebnis: Basis **13/29**, End-Stand **29/29**. Die ursprünglichen Messwerte von `x_b2_async.js` am End-Stand: K9/K9b jetzt
`false` (fail-closed). K5b bleibt dort `true`, weil die alte Testwelt keine `gen` trägt; G3/G4 belegen das: eine künstliche
Epoche ohne `gen` **und** ohne `safe` an Angebot und Prüfung gilt als frisch (`undefined === undefined`). Im Produkt nicht
erreichbar (`dashEpochOf` liefert immer beide Felder, `dashOfferPin` heftet `gen` an); Information.

Produkt (P0-A): in allen Prüfläufen 0 `dashplan`, 0 `dashstart` aus Tabs (Regression, Matrix, `x_audit_ext.py`).

### 6.3 Bewertung B2

F-B2-1 und F-B2-2 **behoben**, F-B2-3 Information (Relais entscheidet im Hauptfenster; R1 grün). Keine neue B2-Schwäche.

## 7. B4 – Planmitgliedschaft (§6)

### 7.1 Codeprüfung

`dfpPlanAdmit` zählt die vollständigen BaseURL-Projektionen (Schlüssel `m`, `p<n>`, `s<n>`, `r<n>` mit mehr als einer
BaseURL), bricht bei mehr als `DFP_PROJ = 64` ohne Fenster ab (`limit`), baut für jede Projektion `dfpModel` + `dfpGate`
(= `DashPlan.build` + `DashEngine.options`) und nimmt nur Darstellungen der Download-Optionen zulässiger Projektionen auf.
Schlüssel `<Darstellung>|<Teil-Auswahl der eigenen Kette>`; widersprüchliche Fenster je Schlüssel → `null`. `dfpWithPlan`
hängt das Ergebnis als nicht aufzählbares `win.plan` an; `dashSegmentIndex` liest **nur** `win.plan.admit` (ohne `plan`:
nichts indiziert). `dashMatchSegment` ohne first-wins (verschiedene Darstellung/Position/Init → kein Treffer).
Produktpfad: `src/040 notePlaylist` reicht `f.win` unkopiert weiter; geht `plan` verloren (kein Abdruck, Fehler), wird
nichts indiziert – nur fail-closed. Deduplizierung je Darstellung über die Signatur (Vorlage/Liste + Init) **nach** der
Fensterprüfung: dieselbe Darstellung hat in jeder Projektion dasselbe Fenster (Fenster hängen nur von Darstellung und
Periodenzeit ab, nicht von der BaseURL) – die Deduplizierung kann kein fremdes Fenster einführen.

**P8b** (widersprüchliche Fenster je Schlüssel → `null`): strukturell unerreichbar, weil das Fenster einer Darstellung nicht
von der BaseURL-Auswahl abhängt; die Mutation P8b ist daher äquivalent (keine Erkennung möglich), nicht ein Prüfloch.
**P7a** (`gate.ok` nicht geprüft): siehe Abschnitt 13 – mit `y_b4_projections.py` geprüft.

### 7.2 Ursprüngliche Auditprüfer und Pflichtfixtures

`x_b4_planwin.py` (82ffe8c, unverändert, 39 MPDs): `085c79d` **79/81** (FAIL s08 SOUND, s09 COMPL; INFO s02 14 und g10 5
Treffer außerhalb des Plans) → End-Stand **81/81**, INFO-Verstöße 0 in allen 39 MPDs. Die Fixtures s08/s02/g10/g08/s04/
s09/s01/s10/s15/g02 sind im Entwicklerprüfer `dash_plan_helper_check.py` (Referenz `HelperPlanRef.java`, echte Helper-Klassen)
als Pflichtfälle enthalten; eigener Lauf **565/565**.

### 7.3 Teilprojektionen – eigene MPDs und Helper-Referenz (`y_b4_projections.py`, §6.1)

Referenz unabhängig von Kadri: Auswahlen aus dem MPD (ElementTree) aufgezählt; je **vollständiger** Auswahl der gepinnte
Helper (`HelperProj.java`: `DashManifest.parse`, `DashPlan.build`, `DashEngine.options` per Reflexion, Helper unverändert).
Geprüft: SCHLUESSEL (Kadri-Planschlüssel == aus zulässigen Helper-Projektionen abgeleitet, Fenster gleich), SOUND (jeder
Einzeltreffer liegt in einer zulässigen Projektion ⊇ seiner Alternative an derselben Position), KOMBI (jede **gebundene**
`dashBindDecision` über Treffer zweier Darstellungen hat eine Auswahl, die Teil einer zulässigen vollständigen Projektion mit
beiden Darstellungen ist).

| MPD | Projektionen / zulässig (Helper) | End-Stand | `085c79d` |
|---|---|---|---|
| y01 Kreuzkollision (Video-Set [x/, v/], Ton-Set [x/, a/], Vorlagen `v-$Number$`/`$Number$`) | 4 / 3 (FIRST `s0:0;s1:0` = track-collision) | SCHLUESSEL OK (4), SOUND OK, FIRST abgelehnt/3 zulässig OK, **KOMBI FAIL** | SCHLUESSEL/KOMBI/FIRST FAIL |
| y02 64 Projektionen (m:2 × s0:4 × s1:8) | 64 / 64 | SCHLUESSEL 24 OK, SOUND 120 Treffer OK, KOMBI 64 gebunden OK; 30–45 ms | SCHLUESSEL FAIL |
| y03 70 Projektionen (> 64) | 70 / 70 | `plan.limit`, 0 Schlüssel, 0 Treffer, Entscheidung `kein-plan` OK | **bound** (Grenze fehlte) |
| y05 startNumber 9007199254740985 | 1 / 1 | Schlüssel, SOUND, KOMBI OK | SCHLUESSEL FAIL |
| y06 HEVC + AVC mit identischer Vorlage | 1 / 1 | nur AVC zugeordnet, OK | **SOUND FAIL** (HEVC first-wins) |
| y07 Darstellungsebene r0 [x, v], r1 [v, x] | 8 / 4 | Schlüssel 6 OK; mehrdeutige Videoadressen keiner Darstellung zugeordnet (kein first-wins) OK | SCHLUESSEL FAIL |
| y08 Schlüssel nur in abgelehnter Projektion (Video-Set [x/, v/], Ton [x/], Vorlage `$Number$`) | 2 / 1 | `admitted 1`, Schlüssel 2 exakt, `0\|s0:0` nicht im Plan, SOUND/KOMBI OK | SCHLUESSEL FAIL (kein Plan) |

End-Stand **21/22** (einziger FAIL: y01 KOMBI, siehe N-B4-1), Basis **10/22**. An der Basis sind die SCHLUESSEL-FAILs
konstruktionsbedingt (dort gibt es keinen Plan); aussagekräftig sind y03 (gebunden ohne Plan), y06 SOUND (HEVC
first-wins) und y01 FIRST.

**N-B4-1 (neu, P3 – Abstraktionslücke Teilprojektion, an der Basis ebenso vorhanden):** In y01 sind `0|s0:0` (aus
`s0:0;s1:1`) und `1|s1:0` (aus `s0:1;s1:0`) je für sich zulässig. Ein Player, der Video von `x/v-N.m4s` und Ton von
`x/N.m4s` lädt, erfüllt beide Teilprojektionen; `dashBindDecision` vereinigt die Alternativen ohne Konflikt zu
`s0:0;s1:0` und bindet (`bound`, `stueckfolge`). Genau diese vollständige Projektion lehnt der Helper ab
(`track-collision`). Wirkung heute: der Angebotspfad prüft die gebundene Auswahl erneut (`dashGateFor` → `{ ok: false,
code: 'track-collision', reason: 'dash-unsupported' }`) – kein Angebot; zusätzlich sperrt P0-A Plan und Start. Es bleibt
eine positive Bindungs-/Diagnoseaussage („Netzfolge passt“) für eine Auswahl ohne zulässigen Helper-Plan, und die
Tiefenverteidigung hängt allein an `dashGateFor`. Minimaler Fix: in `dashBindDecision` die vereinigte Auswahl gegen die
zulässigen vollständigen Projektionen prüfen (z. B. Menge der zulässigen Auswahlen in `win.plan` mitführen; sonst
`kein-plan`).

### 7.4 Grenzen, FIRST-Ablehnung, startNumber, Überlauf (§6.2)

- **64/65+ Projektionen:** 64 vollständig ausgewertet (y02, alle zulässig, Fenster korrekt); 70 → `limit`, nichts indiziert,
  `kein-plan` (y03). Die Grenze greift vor jedem `dfpModel`-Aufruf (Produkt der Alternativen).
- **FIRST abgelehnt, andere zulässig:** y01 (FIRST = `track-collision`): drei zulässige Projektionen, Kadri `admitted 3`,
  Schlüssel exakt wie Helper; s08 (umgekehrt: Projektion `m:1` abgelehnt) in `x_b4_planwin.py` grün. Eine MPD-Ebene-Basis,
  die **nur** projektionsabhängig abgelehnt wird, fand ich nicht (http, Query, Port, `data:`, Fragment werden vom Helper
  entweder für alle Projektionen zugelassen oder für alle abgelehnt).
- **`win.plan`-Verlust:** nur fail-closed (siehe 7.1).
- **Überlauf:** `DASH_IDX.records` 256 bzw. `combinations` 16 → `overflow`/`baseurl-limits`, keine Treffer (Fall „256 Proj.“
  der Messung: `baseurl-limits` vor `DFP_PROJ`).
- **startNumber nahe 2^53:** y05 und s11 – Nummern exakt (`v-9007199254740985…989`), SOUND grün.
## 8. Ressourcenmessungen B4 (§6.2)

Eigene Messung `y_b4_perf.py` (Chromium 158, `--enable-precise-memory-info`, je Fall 5 frische Seiten, Median; Zeit =
`dashParse` + `dashFingerprint` (fp) + `dashSegmentIndex` (index); Heap = Zuwachs `usedJSHeapSize`). Eigene, absichtlich
große MPDs (im Speicher erzeugt, Skript im Auditordner). 4 Kerne, während der Messung keine weitere Last.

| Manifest | Größe | `085c79d` gesamt (fp / index), Heap | End-Stand gesamt (fp / index), Heap | End: Plan |
|---|---|---|---|---|
| 64 Proj., 5 V + 1 A, `$Number$`, 3600 Stücke | 1,6 kB | 17 ms (12 / 5), 0,5 MB | **92 ms** (87 / 5), 1,1 MB | 64/64 zulässig, 56 Schlüssel |
| 64 Proj., 8 V + 1 A, Timeline 19 999 `S` je Set | 791 kB | 1084 ms (375 / 710), 63 MB | **1392 ms** (622 / 709; max 1910), 21 MB | 0 zulässig (Helper-Grenzen) → nichts indiziert |
| dasselbe, 7200-s-Stücke (Größe) | 1,05 MB | 2165 ms (382 / 1745), 14 MB | **2273 ms** (610 / 1708; max 2472), 20 MB | 0 zulässig |
| 32 Proj., 40 V + 1 A, Timeline 5000 `S` | 194 kB | 586 ms (152 / 396), 30 MB | **676 ms** (310 / 333), 25 MB | 32/32, 176 Schlüssel |
| 1 Proj., 64 V + 1 A, Timeline 19 999 `S` | 797 kB | 1272 ms (711 / 578), 37 MB | **1452 ms** (898 / 519), 14 MB | 0 zulässig |
| 256 Proj. (> 64), 8 V + 1 A, Timeline | 791 kB | 223 ms, 4,8 MB | 200 ms, 4,8 MB | `baseurl-limits` (16 je Kette) vor `DFP_PROJ` |

Projektionsgrenze (y02/y03): 64 Projektionen 30–45 ms, 70 Projektionen 1,9 ms (Abbruch vor jedem Modell).

Bewertung: Der Mehraufwand der Planmitgliedschaft liegt im Abdruck (`dfpPlanAdmit` baut bis zu 64 Modelle): +75 ms bei
kleinen, +100…+500 ms bei sehr großen Manifesten; der Index ist unverändert. Speicher sinkt teils (weniger Einträge). Die
Entwicklerangabe „höchstens 85,6 ms / 2,4 MB“ gilt nur für die 109 Prüfer-MPDs; im Grenzbereich (≈ 1 MB, 20 000
Timeline-Einträge) braucht ein Manifest am End-Stand bis ≈ 2,5 s Hauptthread (Basis ≈ 2,4 s). Es gibt keine harte Zeit-
oder Netzgrenze außer den Strukturgrenzen (`DFP_LIM`, `DASH_IDX`, `DFP_PROJ`, Text ≤ 4 MB). **Restbefund R-PERF (P3)**:
bekannt seit dem Vor-Audit, durch B4 um bis zu ≈ 0,5 s pro sehr großem Manifest verschärft, ohne Sicherheitsfolge
(fail-closed). Messwerte sind maschinenabhängig.
## 9. Testintegrität (§7)

### 9.1 F-T-2 Exitcode-Vertrag

`tests/common.py` erzwingt den Vertrag beim Prozessende (`atexit`, `sys.excepthook`): 0 nur bei PASS (done() erreicht,
≥ 1 Check, kein FAIL/INVALID/NICHT AUSGEFÜHRT), 1 bei FAIL/Absturz, 2 bei INVALID/nicht ausgeführt/ohne Check, 3 ohne
Abschluss oder im Messmodus; nur strenger, nie lockerer. `tests/channel/lib.js`: ohne `summary()` 3, FAIL 1.
`exit_contract_check.py`: `085c79d` (End-Prüfer gegen Basisbaum) **12/29**, End-Stand **29/29**.

Eigene Gegenproben über die 29 Fälle hinaus (`y_exit_probe.py`):

| Fall | `085c79d` | End-Stand |
|---|---|---|
| SIGTERM / KeyboardInterrupt | ≠ 0 | ≠ 0 |
| `sys.exit()` vor `done()` | **0** | 3 |
| `sys.exit('…')` vor `done()` | 1 | 3 |
| `sys.exit(exit_code())` nach INVALID | 2 | 2 |
| `done()`, danach FAIL, erneut `done()` | **0** | 1 |
| `SystemExit` abgefangen, FAIL, `done()` | **0** | 1 |
| nur NICHT AUSGEFÜHRT | **0** | 2 |
| lib.js: Ablehnung nach `summary()` / doppeltes `summary()` mit FAIL | 1 / 1 | 1 / 1 |
| *Information:* Ausnahme in einem Thread, danach `done()` | 0 | 0 |
| *Information:* `os._exit(0)` nach FAIL | 0 | 0 |
| *Information:* lib.js `process.exit(0)` nach FAIL | 0 | 0 |
| lib.js: `process.exitCode = 0` nach FAIL | 0 | **0** (FAIL dieser Probe) |

End-Stand 10/11, Basis 6/11. Die verbleibenden Lücken (Thread-Ausnahme, `os._exit`, `process.exit(0)`/`exitCode = 0`
nach `summary()`) sind Umgehungen durch das Prüfprogramm selbst; eigene Suche: kein Prüfer unter `tests/` verwendet
`os._exit`, `process.exit(0)` oder `exitCode = 0`; Threads in Prüfern sind Server-/Hilfsthreads. **P3/Information**.

Inventar: 87 Python-Programme unter `tests/`, 74 importieren `common` (eigene Zählung, wie Entwickler); kein Prüfer mit
`common` definiert eine eigene `check`-Funktion oder endet über `sys.exit(0)`/`os._exit` (einzige Ausnahme der
Vertragsprüfer `exit_contract_check.py` selbst). 43 Node-Prüfer.

### 9.2 F-T-3 `test_dash_dl.py`

F-T-3-Korrektur: nur das Quoting in Zeile 161 (`\"` → `\\"` im Python-String). Zusätzlich (B4-Commit, keine F-T-3-
Änderung): für `heaac`/`drm` erwartet der Prüfer jetzt „Zuordnung hier nicht möglich“ und `E2 no-plan` statt des
allgemeinen E2-Hinweises – Folge von F-B4-3/4, Zusicherung bleibt strikt (Label + Ebenenzeile + „Angebot nein“). Diff
vollständig geprüft. Regression: **29/29**, Exit 0.

### 9.3 F-T-4 Matrix g1/h3 und F-T-5 b1/b2/c2

Diff `s4a_dash_player_matrix.py`: `mk('g1')`/`mk('h3')` aus dem Kommentar gelöst (Szenarien werden erzeugt und geprüft).
Erwartungsänderungen: (a) `NOPLAN = {e3, h1, h2, h3}` – keine zulässige Helper-Projektion (Abdeckung, VP9/Opus, HE-AAC),
daher `E2/no-plan` statt Netzfolge; fachlich die Folge von F-B4-3/4 und mit dem Helper-Profil konsistent. (b) b1/b2/c2
(Worker-fetch, MSE im Worker, srcdoc): Erwartung „E1/unread-invisible“ ersetzt durch „keine DASH-Aussage“ plus harte
Zusicherung „keine DASH-Zeile in Menü und Diagnose“. Die alte Erwartung war schon an `085c79d` nie erfüllbar (kein
DASH-Signal ohne neue Instrumentierung, die P0-B verbietet). Beide Änderungen sind begründet, nicht verschleiernd; die neue
Zusicherung ist schärfer als vorher (vorher gar nicht erreicht).

Weitere Testdiffs (`test_dash_alt/backfill/bind/fp/mpd/start_unknown/urlparam/wrong_video/plan_window`): Umstellung von
synthetischem `loadstart` auf `dashEpochNote` (B3: synthetische Ereignisse sind unsicher), `Date.now` → Dokumentachse,
`from: 0` → `from: 1` (0 ist keine gültige Grenze), Fixtures auf helperzulässige Profile (avc1 + AAC-LC-Ton), jeweils mit
neuer **Gegenprobe** am alten Profil (z. B. „dasselbe MPD ohne Tonspur – nichts indiziert“, „HE-AAC – kein Treffer“,
„AV1/HEVC – kein Treffer“). Großfälle: `records == 0` + `planLimit` statt 256 Einträge (fail-closed, begründet). Keine
Abschwächung einer Sicherheitszusicherung gefunden.

### 9.4 `test_dash_msg.py` 20/23 und Bisektion

Diff `085c79d..c525ddd`: MPD der Testseite deklariert jetzt avc1 + AAC-LC (Wiedergabe unverändert VP9/Opus über eigenen
MSE-Player), erwartete Manifestzeile entsprechend; Zusicherungen sonst unverändert. Die frühere Diagnose eines VP9-MPD wird
damit in diesem Prüfer nicht mehr abgedeckt (Information).

Unabhängige Nachprüfung der Ursache: unveränderte Prüfdatei von `085c79d` (in `bc830c8~1..085c79d` nur `common.py` um
INVALID erweitert, Prüfdatei unverändert) gegen frisch gebaute Testfassungen:

| Stand | Ergebnis |
|---|---|
| `7fe954f` (= `bc830c8~1`) | **23/23** |
| `bc830c8` „gelesene MPD-Identität über Cacheverdrängung erhalten“ | **20/23** – dieselben drei Zusicherungen (Fall a: `dash:manifest`-Eintrag, Manifestzeile, Ebenen-Zeile) |
| `085c79d` / End-Stand | 20/23 / **20/23**, Exit 1 |

Ursache bestätigt: P0-A-Identitätspfad (`bc830c8`), nicht B2–B4. (Nebenbefund: an `bc830c8` endete der Lauf mit Exitcode
0 trotz 3 FAIL – das ist F-T-2 vor der Korrektur; am End-Stand Exit 1.)
## 10. Helper-Vergleich

Die Planmitgliedschaft ist nur dann richtig, wenn sie dem Helper entspricht. Helper `6e553fc` ist unverändert; die Klassen
werden über Reflexion aufgerufen, nichts ist nachgebaut.

- **Entwicklerreferenz** `dash_plan_helper_check.py` (`HelperPlanRef.java`): für jede vollständige Projektion
  `DashPlan.build` + `DashEngine.options`, verglichen mit Kadris `win.plan`. Ergebnis im eigenen Lauf **565/565**.
  Pflichtfixtures: s08, s02, g10, g08, s04, s09, s01, s10, s15, g02. Sie deckt PLAN, REJECT, AMBIG und SOUND ab.
- **Eigene Referenz** `HelperProj.java` mit `y_b4_projections.py`: die Auswahlen werden unabhängig von Kadri aus dem MPD
  aufgezählt. Das Ergebnis steht in Abschnitt 7.3. Die Schlüssel stimmen in allen eigenen MPDs exakt überein, ebenso
  „admitted“. Die Grenze von 64 Projektionen greift.
- **Helper-Kollisionsprüfung** `DashPlan.collides`: Codeprüfung ergibt einen konservativen Präfix-/Suffix-Vergleich der
  Vorlagen innerhalb **einer** vollständigen Projektion. Kadri übernimmt diese Entscheidung für jede Projektion
  unverändert, denn `dfpGate` ist dasselbe Urteil.
  Der Abstand zwischen Helper und Kadri liegt nur in der **Zusammensetzung**: Kadri bindet über Teilprojektionen, der Helper
  urteilt über vollständige Projektionen. Daraus folgt N-B4-1. Abgefangen wird das durch `dashGateFor` auf dem
  Angebotspfad, der die gebundene vollständige Auswahl erneut dem Helper-Urteil unterwirft.
- **Abweichung in Gegenrichtung** (Kadri lehnt ab, Helper ließe zu): in keinem eigenen oder Entwickler-MPD gefunden.

## 11. Playermatrix (`s4a_dash_player_matrix.py`, gepinnte Player, eigener Netz-Namespace)

Läufe: dash.js 4.7.4, dash.js 5.2.1 und Shaka 4.11.7, alle gepinnt. Jeder Lauf startet in einem frischen Profil und ist
streng seriell, ein Szenario nach dem anderen. Protokolle liegen in `ergebnisse/matrix/`.

| Lauf | Stand | Ergebnis | Exit |
|---|---|---|---|
| Vollmatrix | End-Stand (`c525ddd`-Prüfer, End-Testfassung; lief zeitgleich mit dem Ende des Mutationslaufs, Last bis 2,8) | **346/346**, 0 FAIL | 0 |
| Vollmatrix | `085c79d` (Basis-Prüfer, Basis-Testfassung) | 324/331, **7 FAIL** | **0** (F-T-2) |
| p1 ×5 | End-Stand | 5 × 11/11 | 0 (alle) |
| p1 ×5 | `085c79d` | 5 × 11/11 | 0 (alle) |
| r2 ×3, sequenziell, mäßige Last (0,9–1,4) | End-Stand / Basis | je 10/10 | 0 |
| r2, 3 Runden mit je 4 parallelen Läufen (2 End, 2 Basis), Last 3,7–5,9 | End-Stand / Basis | 12 × 10/10 | 0 |

Rot an der Basis: genau die erwarteten Matrixbefunde aus `82ffe8c`.
- **F-T-4:** Die Fälle g1 und h3 fehlen, sie wurden nie erzeugt.
- **F-T-5:** b1, b2 und c2 erwarten „E1/unread-invisible“ und „DASH vermutet – Manifest nicht lesbar“. Das tritt nie ein:
  es gibt keine DASH-Ebenen-Zeile, und das Menü zeigt „Keine speicherbare Videodatei erkannt“.
- **F-T-2:** Der Lauf endet trotz 7 FAIL mit Exit 0.

Am End-Stand ist das alles behoben:
- g1 (7 Zusicherungen) und h3 (8 Zusicherungen) werden erzeugt und geprüft. h3 ergibt `E2 no-plan`, der Profilgrund
  `audio-he-aac` bleibt sichtbar.
- b1, b2 und c2 sichern „keine DASH-Zeile in Menü und Diagnose“ hart zu.
- e3, h1 und h2 ergeben `E2/no-plan` (NOPLAN).
- Kein Lauf zeigte einen FAIL oder eine zeitabhängige Abweichung.

Jedes Szenario sichert hart zu: „Produkt: keine Bindung, kein DASH-Angebot“ und „Kein Helfer-Plan, neuer Job oder Datei“
(P0-A).

## 12. Vollregression am End-Stand (§9)

Alle Läufe sind eigene Läufe, im Netz-Namespace, gegen frisch gebaute Fassungen. Protokoll:
`ergebnisse/regression/end-summary.txt`.

| Gruppe | Ergebnis |
|---|---|
| 32 Komponentenprüfer in Chromium (p0a_*, p1_*, p2_*, dash_*: wrong_video, mpd, gate 122, fp, backfill, alt, urlparam, start_unknown, plan_window) | alle mit Exit 0, **650/650** |
| Erweiterungsprüfer, Testfassung | nogo 19/19, dnr 5/5, type_probe_ext 35/35, nocors_ext 2/2, basic 7/7, mp4 143/143, hls 24/24, frame_ui 61/61, direct_dl 87/87, **dash_bind 30/30**, helper 18/18, s3d e2e 10/10, redirect e2e 17/17, **m9 27/27**, **dash_dl 29/29**; **dash_msg 20/23, Exit 1** (Abschnitt 9.4) |
| `test_mp4.py` mit `common.py` aus `f6a0d75` | 143/143 |
| Produktfassung `test_p0a_auth_prod_ext.py` | 7/7 |
| Python-Prüfer mit eigenem Ablauf | exit_contract 29/29, dash_plan_helper 565/565; s3d_dash_page_check, p4_device_page_check und media_fixture_match je Exit 0 |
| Auditprüfer `fee02fc` | x_bridge_audit 14/14, x_audit_ext 12/12 |
| Node, 43 Programme, nach frischem Bau von `dist/test` (Exit 0) | alle Exit 0. Darunter channel_mutation (53 Mutanten), confidential_names (1363 Dateien), dash_epoch_b3 35/35, dash_fresh 32/32, evidence_contract 23/23, dash_bind 34/34, type_probe_bridge 55/55, guard 23/23 und ff_net 19/19 |

P0-A-Invarianten (§9). Sperrdateien `channel/channel-downloads.js` und `channel/channel-service.js` sowie `chrome/`,
`firefox/` und die Manifeste sind in `085c79d..c525ddd` unverändert (Diff leer). In allen Erweiterungsläufen gab es aus
Browser-Tabs weder Plan noch Start, Job, Datei oder Helper-Abruf. Die Zusicherungen dazu liegen in nogo, dnr,
type_probe_ext, prod_ext, in jeder Matrixzeile und in M9.

## 13. Mutationen (§8)

### 13.1 Entwicklermutationen (`tests/p0b_mutation_check.py ALL`, frischer CTRL, eigener Lauf)

Der CTRL lief vor allen Mutanten im selben Lauf. Er war vollständig grün: alt 12, apb 9, atp 22, atpe 35, audb 14,
b3dev 35, bind 34, contract 23, dnr 5, epoch 13, fp 32, fresh 32, m9 27, mpd 63, nocors 16, nogo 19, planhelper 565,
planwin 28, probe 55, prodext 7, xaud_b2 2, xaud_b3p 5.
Für jeden Mutanten gelten drei Bedingungen:
- `activation`: alle Ersetzungsstellen wurden tatsächlich ersetzt.
- `detected`: mindestens ein vorab benannter Prüfer ist von OK auf FAIL gewechselt.
- `cleanedUp`: der Arbeitsbaum ist danach wieder identisch.

Protokoll: `ergebnisse/mutations/dev-mutations-all.txt`, Einzelergebnisse in `ergebnisse/mutations/dev-mutations-summary.jsonl`.

| ID | Stellen (Datei:Index) | aktiviert | erkannt | Prüfer mit neuem FAIL (Anzahl) | aufgeräumt |
|---|---|---|---|---|---|
| M1 | 125-player-hls.js, 170-player-laden.js | ja | ja | nocors 11 | ja |
| M2 | 040-quellen-netzwerk.js, background.js | ja | ja | probe 4, atpe 2, audb 1 | ja |
| M3 | background.js | ja | ja | probe 2 | ja |
| M4 | background.js | ja | ja | probe 1 | ja |
| M6 | background.js | ja | ja | probe 10, nogo 2 | ja |
| M7 | 040-quellen-netzwerk.js | ja | ja | atp 1 | ja |
| M8 | background.js | ja | ja | probe 4 | ja |
| M9 | background.js | ja | ja | m9 7 | ja |
| M9b | background.js | ja | ja | probe 5, dnr 2, m9 2 | ja |
| M10 | 040-quellen-netzwerk.js, background.js | ja | ja | probe 2 | ja |
| MB1a | background.js | ja | ja | probe 3, nogo 2 | ja |
| MB1b | 040-quellen-netzwerk.js | ja | ja | apb 2 | ja |
| MB2 | background.js | ja | ja | probe 7, nogo 6 | ja |
| MB3a | 170-player-laden.js | ja | ja | apb 1 | ja |
| MB3b | 170-player-laden.js | ja | ja | apb 3 | ja |
| MB4 | background.js | ja | ja | probe 3, nogo 1 | ja |
| MA1 | 040-quellen-netzwerk.js | ja | ja | atp 1 | ja |
| MA2 | 130-player-aufbau.js, 170-player-laden.js | ja | ja | atp 1, apb 1, nogo 1 | ja |
| MA3 | background.js | ja | ja | probe 2, audb 2, xaud_b2 2 | ja |
| MA4 | prodOpenShadow | ja | ja | prodext 3, xaud_b3p 2 | ja |
| MA5 | background.js | ja | ja | probe 1, audb 1, dnr 1 | ja |
| MA6 | background.js | ja | ja | probe 2, audb 1 | ja |
| N1 | 105-download-knopf.js | ja | ja | fresh 8 | ja |
| N2 | 105-download-knopf.js, 180-player-bedienung.js | ja | ja | fresh 5 | ja |
| N3 | 105-download-knopf.js | ja | ja | fresh 2 | ja |
| N4 | 060-quellen-zuordnung.js | ja | ja | b3dev 29, epoch 1 | ja |
| N5 | 038-dash-manifest.js | ja | ja | b3dev 30, bind 1 | ja |
| N6 | 038-dash-manifest.js | ja | ja | planwin 9, fp 1, planhelper 49 | ja |
| N7 | 038-dash-manifest.js | ja | ja | planwin 3, planhelper 2 | ja |
| N8 | 038-dash-manifest.js | ja | ja | alt 1 | ja |
| OM1 | 105-download-knopf.js | ja | ja | fresh 8 | ja |
| OM2 | 105-download-knopf.js | ja | ja | fresh 1 | ja |
| OM2s | 105-download-knopf.js | ja | ja | fresh 1 | ja |
| OM2b | 180-player-bedienung.js | ja | ja | fresh 1 | ja |
| OM3 | 038-dash-manifest.js | ja | ja | b3dev 33, contract 21 | ja |
| OM3b | 046-dash-ebenen.js | ja | ja | contract 22 | ja |
| OM4 | 060-quellen-zuordnung.js | ja | ja | epoch 1, b3dev 29 | ja |
| OM5 | 038-dash-manifest.js | ja | ja | planwin 1, planhelper 19 | ja |
| OM6 | 038-dash-manifest.js | ja | ja | alt 6, planhelper 1 | ja |
| P1 | 060-quellen-zuordnung.js | ja | ja | b3dev 30, epoch 1 | ja |
| P2 | 060-quellen-zuordnung.js | ja | ja | b3dev 34, epoch 1 | ja |
| P3a | 038-dash-manifest.js | ja | ja | bind 1, b3dev 33 | ja |
| P3b | 046-dash-ebenen.js | ja | ja | contract 21 | ja |
| P4 | 038-dash-manifest.js | ja | ja | contract 21, b3dev 31 | ja |
| P5 | 105-download-knopf.js | ja | ja | fresh 1 | ja |
| P6 | 038-dash-manifest.js | ja | ja | planhelper 1 | ja |
| P7a | 039-dash-fingerprint.js | ja | **nein** | – | ja |
| P7b | 039-dash-fingerprint.js | ja | ja | planhelper 6, mpd 1 | ja |
| P8a | 038-dash-manifest.js | ja | ja | planhelper 2 | ja |
| P8b | 039-dash-fingerprint.js | ja | **nein** | – | ja |
| P9 | 038-dash-manifest.js | ja | ja | planhelper 66, mpd 2, fp 1 | ja |

**Ergebnis: 51 Mutanten, alle aktiviert und aufgeräumt; 49 erkannt, nicht erkannt nur P7a und P8b** (beide vom Entwickler vorab als äquivalent bzw. unerreichbar angegeben, hier unabhängig bestätigt). Die Spalte „Prüfer mit neuem FAIL“ zählt nur Zusicherungen, die im CTRL OK und im Mutanten FAIL waren. F-T-1: OM2/OM2s/OM2b werden durch den regulären Prüfer `dash_fresh_check` (fresh), OM3/OM3b durch `dash_evidence_contract_check` (contract) bzw. b3dev erkannt – nicht mehr nur durch Auditprüfer.

**P7a** entfernt die Prüfung `gate.ok`: eine abgelehnte Projektion trägt dann zum Plan bei. Die Analyse:
- `dfpGate` liefert bei Ablehnung immer `video: [], audio: []`, daher entstehen auch mit dem Mutanten keine Schlüssel.
- Nur der Diagnosezähler `plan.admitted` ändert sich.
- Für Schlüssel und Indexierung ist P7a damit **äquivalent**. Eigener Nachweis:
  - Y7 = P7a an y01 und y08: SCHLUESSEL und SOUND bleiben OK.
  - Erkannt wird Y7 nur über den Zähler (y01 FIRST `admitted == 3`).

**P8b** entfernt die Kollision widersprüchlicher Fenster je Schlüssel. Das ist strukturell unerreichbar, siehe 7.1: das
Fenster hängt nicht von der BaseURL ab. Die Mutation ist äquivalent; eine Testlücke ist das nicht.

### 13.2 M9-Phasen (`test_p0b_m9_header_lifetime_ext.py`, 27/27, Regression und CTRL)

Gemessen in ms ab Navigationsbeginn der jeweiligen Phase:

| Phase | Messwerte |
|---|---|
| A | Ausschluss A [2, 4028], Header A 4001, Ankunft B 4012, Ausschluss B [4028, 4525], Header B 4513 |
| B | Ausschluss [−2, 17] bei Header 0; Folgefenster [4039, 4062] |
| C | Schließen 1472; Ausschluss bis 1504 |
| D | Ausschluss [1, 10003] (Zeitlimit 10 s); Ankunft B 10006 |
| E | Stopp 1487, Aufwachen 4543, Ausschluss bis 4584 |
| F | Ausschluss A [−3, 41]; Ankunft B 998, vor dem Körperende 5000 |
| G, H | kein Ausschluss nach dem Header |

In jeder Phase beginnt der Ausschluss spätestens mit der Ankunft und endet erst nach dem Ende des zugehörigen Abrufs
(Header, Schließen, Zeitlimit oder Aufwachen). Die Werte entsprechen dem Vertrag.

### 13.3 Eigene Mutationen (`y_own_mutations.py`, CTRL zuerst, je eigener Arbeitsbaum)

| ID | Mutation | Erwartete Zusicherung | Ergebnis |
|---|---|---|---|
| Y1 | `isTrusted` wird ignoriert (synthetische Medienereignisse gelten als sicher) | y_b3 C6 | **erkannt** |
| Y2 | `dashClockBroken` wird beim Lesen ignoriert | y_b3 C8, C9b | **erkannt** |
| Y3 | `gen` wird in `dashOfferStill` nicht verglichen | y_b2 K5b-hart, A1 | **erkannt** |
| Y4 | `scopeOk` nur auf Wahrheitswert geprüft statt `=== true` | y_b2 K9b (`1`, `"true"`) | **erkannt** |
| Y5 | `DFP_PROJ = 1e9` | y_b4 y03 Grenze | **erkannt** |
| Y6 | Planschlüssel ohne Teil-Auswahl der Kette | y_b4 SCHLUESSEL y01, y02, y07 | **erkannt** |
| Y7 | = P7a | y_b4 y01 FIRST (`admitted`) | erkannt **nur über den Zähler**; für Schlüssel äquivalent (13.1) |
| Y8 | Zukunftstoleranz +1000 ms in `dashHitAdmit` | y_b3 C12 | **erkannt** |
| Y9 | `kadri-ls` legt eine Epoche an, wenn keine besteht | y_b3 C5 | **nicht** durch C5: das Element ist im echten Browser schon beobachtet, und die Epoche läge bei „jetzt“, nicht rückdatiert. Erkannt durch den Entwicklerprüfer b3dev B3-22 (FAIL gegenüber CTRL). |

Streng nach vorab benannter Zusicherung sind es **8/9** (Y7 eingeschlossen, Y9 nicht). Die Mindestanforderung von sechs
eigenen Mutationen ist erfüllt. Alle Mutanten wurden aktiviert und aufgeräumt.

## 14. Rot/Grün-Nachweise (Übersicht)

| Nachweis | `085c79d` (rot) | End-Stand (grün) |
|---|---|---|
| `x_b3_epoch.py` (82ffe8c, unverändert) | 5/9 | 9/9 |
| `test_dash_bind.py` (End-Prüfdatei) gegen gebaute Erweiterung | 29/30: FAIL `lsfake`. Der Prüfer nennt den Fall „F-B3-2“, inhaltlich ist es F-B3-1. | 30/30 |
| `y_b3_contract.py` | 2/2; die übrigen Fälle sind an der Basis nicht anwendbar (keine `gen`/Dokumentachse) | 14/16 (N-B3-1, N-B3-2) |
| `x_b2_async.js` | 26/26, aber blind (K5b/K9/K9b `true`) | 26/26 |
| `y_b2_fresh.js` | 13/29 | 29/29 |
| `x_b4_planwin.py` | 79/81, INFO 19 | 81/81, INFO 0 |
| `y_b4_projections.py` | 10/22 | 21/22 (N-B4-1) |
| `exit_contract_check.py` (End-Prüfer gegen Basisbaum) | 12/29 | 29/29 |
| `y_exit_probe.py` | 6/11 | 10/11 (N-T-1) |
| Playermatrix voll | 324/331, 7 FAIL, Exit 0 (F-T-2/4/5) | 346/346, Exit 0 |
| `test_dash_msg.py` (Prüfdatei 085c79d) | `7fe954f` 23/23 → `bc830c8` 20/23 | 20/23 (P0-A-Ursache) |

## 15. Restbefunde

| ID | Schwere | Beschreibung | Wirkung heute |
|---|---|---|---|
| N-B4-1 | P3 | Zwei für sich zulässige Teilprojektionen werden zu einer gebundenen Gesamtauswahl, die der Helper ablehnt (y01). Der Befund ist an der Basis ebenso vorhanden. | Es entsteht kein Angebot: `dashGateFor` lehnt mit `track-collision` ab, P0-A sperrt zusätzlich. Bindung und Diagnose sagen trotzdem positiv „Netzfolge passt“. |
| N-B3-1 | P3 | Ein Achsenbruch, den `dashNow()` innerhalb derselben `dashBindDecision` erkennt, schließt diese Auswertung nicht mehr. | Betrifft nur die Komponente. In der Erweiterung ist das unerreichbar; die nächste Auswertung ist geschlossen. |
| N-B3-2 | P3 | Eine Navigation (`beobachtet`) macht eine unsichere Epoche ohne neues Medienereignis wieder sicher. | Die Grenze läuft nur vorwärts und wird nie rückdatiert. Es ist eine Vertrags- bzw. Dokumentationsabweichung. |
| N-T-1 | P3/Information | `lib.js`: `process.exitCode = 0` nach FAIL ergibt Exit 0. Thread-Ausnahme, `os._exit` und `process.exit(0)` umgehen den Vertrag ebenfalls. | Kein Prüfer unter `tests/` verwendet diese Muster. |
| R-PERF | P3 (bekannt) | Ein Manifest von etwa 1 MB belegt bis etwa 2,5 s Hauptthread. B4 fügt bis etwa 0,5 s hinzu. Eine harte Zeitgrenze gibt es nicht. | Ohne Sicherheitsfolge, da fail-closed. |
| `test_dash_msg` 20/23 | außerhalb B2–B4 (P0-A, `bc830c8`) | Drei Zusicherungen zur Manifestzeile in Fall a | Liegt seit `bc830c8` vor; P0-B hat es nicht verursacht. Der Prüfer endet korrekt mit Exit 1. |

Informationspunkte:
- Die Entwickleraussage „ohne eigenes loadstart bleibt Start unbekannt“ ist ungenau. Die Grenzen „beobachtet“ und
  „quellwechsel“ sind sicher und positiv (C5b).
- Der fetch/XHR-Mitleser zählt Treffer mit s≈t=`dashNow` zum Sendezeitpunkt. Das ist vorbestehend.
- Künstliche Epochen ohne `gen`/`safe` (G3/G4) werden angenommen. Das ist im Produkt unerreichbar.
- `pageDlFlowOk('')` ist `true`. Das ist vorbestehend.
- `test_dash_msg` deckt die Diagnose eines VP9-MPD nicht mehr ab.
- F-B2-3 (Relais) bleibt Information.

## 16. Nicht geprüfte Fälle

- Firefox-Fassung. P0-B betrifft `src/`; einen Firefox-Lauf gab es in dieser Umgebung nicht. Die Manifeste sind
  unverändert.
- Echte Plattformen und echte CDNs: ohne Netz, alle Seiten lokal. Authentifizierte Abrufe wurden nach Vorgabe nicht
  ausgeführt.
- Uhrsprünge auf Betriebssystemebene während laufender Medienwiedergabe in Chrome: `performance.now` ist monoton. Der Bruch
  wurde über Komponenten simuliert (C8–C11) und nicht durch Verstellen der Systemuhr erzeugt.
- Vollständige Aufzählung aller MPD-Konstrukte mit projektionsabhängiger Ablehnung auf MPD-Ebene: keines gefunden
  (7.4). Das ist kein Beweis der Abwesenheit.
- Ressourcen auf schwächerer Hardware und unter Speicherdruck. Die Messung lief auf 4 Kernen.
- Matrixläufe unter extremer Last: nur r2, eine Runde bei Last 3,7–4,2. Die Runden 2–3 hatten Last 5–6 durch parallele
  eigene Jobs, nicht durch gezielte Last (`r2stress.sh`).

## 17. Minimale Empfehlungen (kein Bestandteil der Abnahme)

1. N-B4-1: In `dashBindDecision` die vereinigte Auswahl gegen die Menge der zulässigen vollständigen Projektionen aus
   `win.plan` prüfen; stimmt sie nicht, gilt `kein-plan`. y01 eignet sich als Regressionsfixture.
2. N-B3-1: `dashClockBroken` nach jedem `dashNow()` in derselben Auswertung prüfen.
3. N-B3-2: Vertrag und Dokumentation präzisieren, oder für `beobachtet` nach `unsafe` ein echtes Medienereignis verlangen.
4. N-T-1: `lib.js` den Exitcode im `exit`-Handler aus dem eigenen Zustand setzen lassen, statt `process.exitCode` zu
   vertrauen.
5. R-PERF: ein Zeitbudget je Abdruck (z. B. Abbruch nach N ms mit `limit`), weiterhin fail-closed.
6. `test_dash_msg` 20/23 im P0-A-Kontext klären (`bc830c8`). Das betrifft nicht P0-B.
7. Den Namen des Prüffalls `lsfake` in `test_dash_bind.py` auf F-B3-1 berichtigen.

## 18. Entscheidung

**P0-B-Abnahme: PASS**

Begründung:
- Alle Befunde aus `82ffe8c` sind unabhängig an `085c79d` reproduziert (rot) und am End-Stand behoben (grün).
  Das betrifft F-B3-1/2/3, F-B2-1/2, F-B4-1..4 und F-T-1..4; F-T-5 ist begründet ersetzt.
- Eigene, gegen die Basis rot geprüfte Prüfer bestätigen das: `y_b2` 29/29, `y_b4` 21/22 und `y_b3` 14/16.
- Die Vollregression ist grün, die Matrix 346/346. Von 51 Entwicklermutationen sind 49 erkannt; die beiden übrigen sind
  begründet äquivalent bzw. unerreichbar. Von 9 eigenen Mutationen sind 8 über benannte Zusicherungen erkannt.
- Die neuen Befunde N-B3-1, N-B3-2, N-B4-1 und N-T-1 sind **P3**. Keiner führt zu Angebot, Plan, Start, Job, Datei oder
  Helper-Abruf. N-B4-1 ist zudem vorbestehend und wird doppelt abgefangen: durch `dashGateFor` und durch P0-A.
- `test_dash_msg.py` 20/23 liegt außerhalb von B2–B4. Die Ursache ist der P0-A-Commit `bc830c8`, unabhängig per Bisektion
  bestätigt.

Bedingungen, die unverändert gelten:
- **P0-A bleibt vollständig wirksam.**
- **Gates 2–4 bleiben gesperrt.** Diese Abnahme gibt weder P0-C noch P1 noch ein Release frei.
- Die P3-Empfehlungen aus Abschnitt 17 sollten vor jeder späteren Freigabe des DASH-Angebotspfads umgesetzt werden,
  insbesondere N-B4-1.

## 19. Ablage

`docs/handoffs/audit-p0b-evidence-nogo-recheck/`:
- `checks/`: eigene Prüfer `y_*` und `HelperProj.java`.
- `mpd/`: eigene MPDs y01–y08; y04 entfiel, siehe 7.4.
- `tools/`: Lauf- und Namespace-Skripte.
- `ergebnisse/`: Protokolle als `.txt`, weil `.gitignore` `logs` und `*.log` ausschließt (wie im Vor-Audit).
  - `p0`: Phase 0.
  - `own`: eigene Prüfer an Basis und End-Stand, Messungen.
  - `redgreen`, `bisect`.
  - `regression`: Zusammenfassung und Schlüsselprotokolle.
  - `matrix`.
  - `mutations`: Entwickler und eigene.
- `SHA256SUMS` über alle Dateien des Ordners.

Aus den Protokollen (`ergebnisse/`) wurden nur die JVM-Umgebungsmeldungen „Picked up …_OPTIONS“ entfernt (Proxy-Konfiguration der
Prüfumgebung, ohne Bezug zum Ergebnis). Sonst sind die Protokolle ungekürzt. Mediendateien, Player-Pakete und Bauten wurden nicht übernommen. Sie sind aus den gepinnten Quellen reproduzierbar
(`make_b1_fixtures.sh`, `make_s4a_fixtures.sh`, Hashes in Abschnitt 2).

