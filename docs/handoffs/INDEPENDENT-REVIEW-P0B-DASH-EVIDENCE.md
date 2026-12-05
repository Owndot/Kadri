# Unabhängiges Security-Review P0-B · DASH-Evidenz, Frische, Medienepochen, Planfenster

**Prüfgegenstand:** `fix/p0b-dash-evidence` @ `085c79db43304382e75c3189f86938f4dbce7288`, Basis `f6a0d75efb3b60aecdb8b8e2d348daa27574abe6`. Helper-Pin `6e553fcb82b437ce0be487233dd35f41958bade6`, nur für den Desktop-Harness und die Referenzrechnung verwendet.
**Ergebnisbranch:** `audit/p0b-dash-evidence-review`, direkte Basis `085c79d`. Der Audit-Commit enthält nur diesen Bericht und die eigenen Prüfer unter `docs/handoffs/audit-p0b-dash-evidence/`. Produktcode und reguläre Tests sind unverändert.
**Grenzen eingehalten:**
- keine Produktcodeänderung, kein Merge, kein Force-Push, kein Release, keine Beta, kein Beginn von P0-C oder P1;
- `main`, Fix- und frühere Auditbranches sind unverändert;
- **Gates 2–4 bleiben unabhängig von diesem Ergebnis gesperrt.**

Entwicklerberichte, Kommentare und grüne Entwicklertests habe ich nicht als Beweis gewertet. Jede Aussage unten stützt sich auf einen eigenen Lauf, eine eigene Gegenprobe oder eine Codestelle mit Zeilenangabe.

---

## 1. Executive Summary

**P0-B-Abnahme: NO-GO.**

Die Sicherheitsgrenze aus P0-A hält. B1 und B2 sind nachgewiesen. B3 und B4 erfüllen die Planvorgaben nicht vollständig. Im Einzelnen:

- **P0-A-Invarianten: intakt.**
  - Kein Tab kann `dashplan`/`dashstart` anfordern (`channel/channel-service.js:81`, unverändert).
  - `selectDashStreams` liefert nie `attemptable` (`src/045:234–244`).
  - `chrome/` und `channel/` sind zwischen Basis und Endstand byte-identisch. `background.js` und `manifest.json` haben an allen Ständen denselben Hash.
  - Der Produktdiff enthält keinen neuen Abruf, keinen Manifest-Refetch und keine MAIN-World-Instrumentierung.
  - In allen B1-Varianten (E2E mit echtem Service Worker, echtem Helper und echten Menüs) habe ich gemessen: 0 DASH-Angebote, 0 auftragserzeugende Befehle, 0 Aufträge, 0 Dateien und 0 Helper-Abrufe.
  - MP4 (test_mp4 143/143) und HLS (24/24) funktionieren weiter.
- **B1 (falscher Kandidat bei MP4-A): behoben, nachgewiesen.**
  - Rot an den historischen Ständen `14891f1` und `f4b9ac7` mit identischer Testdatei.
  - Eigener E2E am Endstand: 70/70 in sieben Varianten (MP4, Blob-A, pausierter Zweitplayer, gemeinsame Tonspur, konkurrierende MPDs, DRM, echte MSE-Positivkontrolle).
  - Derselbe E2E an `14891f1`: 22/32. Das DASH-Angebot erscheint dort in beiden Menüs, der Prüfer ist also sensitiv.
- **B2 (Frische des Angebots): erfüllt.**
  - Alle Aufrufer der Sendepfade sind inventarisiert. Die Zähler 0/0, 1/0, 1/0 und 1/1 sind mit eigener Probe bestätigt (26/26).
  - Queue, Retry und Kanal-Replan sind aus der Seite nicht erreichbar.
  - Drei Schwächen (P3): `scopeOk` ist fail-open, wenn kein Funktionswert übergeben wird; die Epochenidentität ist blind bei identischem `at/by`; ein Ablaufabbruch im Relais-iframe ist nur im Hauptfenster sichtbar.
- **B3 (Medienepochen): nicht erfüllt.**
  - Pflichtfall 9600/9700/9800 bei Grenze 10000, `s == from` strikt, verspätete Antworten, Wiederverwendung des Elements und echte MSE-Positivkontrolle bestehen.
  - Drei Fälle verletzen die Planvorgabe „Keine Rückdatierung bei Shadow DOM, verlorenem loadstart oder unklarem Uhrenbezug“ (Plan B3):
    - **F-B3-1 (P2):** Eine seitengesteuerte `kadri-ls`-Meldung datiert ein Element zurück, dessen `loadstart` Kadri nicht gesehen hat. Drei vorher angefragte Stücke binden.
    - **F-B3-2 (P2, durch P0-B neu eingeführt):** Nach einem Uhrensprung rückwärts erhält das neue Medium wegen der neuen monotonen Kappung **dieselbe** Epoche (`at`/`by` identisch). Stücke des alten Mediums binden für das neue, und der B2-Komparator erkennt den Wechsel nicht. Die Basis vergibt hier eine neue Epoche.
    - **F-B3-3 (P3):** Die gemischten Zeitachsen (`Date.now` gegen `timeOrigin+startTime`) haben keinen Bezug. Bei −600 ms Versatz binden vor dem `loadstart` angefragte Stücke.
- **B4 (Planfenster gegen den Helper): nicht erfüllt.**
  - Die Fensterkette `dfpWindows → rec.lo/hi → inPlan → dashMatchOne` ist korrekt umgesetzt. Die unabhängige Referenzrechnung mit dem gepinnten Helper (`HelperWin.java`, 81 Prüfungen) ergibt aber 79/81 mit zwei Abweichungen. Hinzu kommen zwei strukturelle Lücken gegen die Vorgabe „positive Stückevidenz verlangt Mitgliedschaft im Plan … Modell der konkreten Projektion“ (Plan B4):
    - **F-B4-1 (P2):** Eine BaseURL-Projektion, die der Helper ausschließt (`uri-length`), wird von Kadri indiziert und erzeugt Treffer.
    - **F-B4-2 (P3):** Bei Adresskollision gewinnt die erste Darstellung („first wins“). Der Helper lehnt mit `track-collision` ab.
    - **F-B4-3 (P2):** Darstellungen, die nicht im Helper-Plan stehen (Text/Bild-Sets, nicht gewählte Codecs), liefern Treffer. Das sind 14 Treffer in s02 und 5 in g10.
    - **F-B4-4 (P3):** Für MPDs, die der Helper ganz ablehnt (Live, mehrere Perioden, Kollision), baut Kadri trotzdem Fenster. Die Aussage im Handoff, Live sei „nicht prüfbar“, trifft nicht zu.
- **Testintegrität: überwiegend korrekt, mit Lücken.**
  - Die Testkorrekturen (MA4–MA6, K5, E1/E13, INVALID) sind sachlich begründet und schwächen keine Prüfung ab.
  - test_mp4 mit dem ursprünglichen `common.py` der Basis: **143/143** (Exit 0, `logs/test_mp4_origcommon.log`).
  - Zwei eigene Mutationen bleiben unentdeckt: OM2 von den Entwicklertests (nur mein B2-Prüfer findet sie), OM3b von allen Prüfern.
  - Vorbestehende Prüflücken:
    - 58 von 64 Testdateien beenden sich bei FAIL mit Exit 0.
    - `test_dash_dl.py` bricht wegen eines Quoting-Fehlers nach dem ersten von neun Fällen ab. Eine korrigierte Kopie ergibt 29/29.
    - Die Playermatrix prüft g1/h3 nie, weil deren Erzeugung im Kommentar steht.
- **Mutationen:**
  - Entwickler: Alle 30 sind aktiviert und aufgeräumt; **29/30** werden gegen die unmutierte Kontrolle nach Zusicherungsnamen erkannt.
  - M9 überlebt und ist **nicht** als äquivalent gewertet (Begründung in §8).
  - Eigene: 7 von 8 erkannt.
- **Vollregression am Endstand:** Komponenten **647/647** (32 Programme), Erweiterung Testfassung 477/480 (14 Programme mit Zählzeile; die 3 FAIL sind der vorbestehende Altbefund `test_dash_msg`, außerdem bricht `test_dash_dl` vorbestehend ab), Produktfassung 7/7, Auditprüfer `fee02fc` 14/14 und 12/12, **42 Node-Programme** alle Exit 0 ohne FAIL. Mit dem ursprünglichen `common.py` läuft test_mp4 mit 143/143.
- **Playermatrix:** Basis und Endstand mit identischer Prüfdatei (SHA `fd75970c…`): je **324/331**. Die FAIL-Mengen sind gleich (`diff` der Zusicherungen leer). p1 ist an beiden Ständen 5× mit 8/8 bestanden. Keine Abweichung durch P0-B; Klassifikation in §11.

**Begründung des NO-GO:** Das Ziel von P0-B war, die Kandidatenevidenz gemäß Plan B1–B4 zu härten. Das ist nur für B1 und B2 gelungen. B3 und B4 sind belegbar unvollständig, eine Lücke (F-B3-2) ist durch die Änderung selbst entstanden. Ein Produktrisiko P0/P1 besteht derzeit **nicht**, weil P0-A jeden DASH-Plan und -Start sperrt. Jeder spätere Gate-2-Schritt, der auf diese Evidenz baut, würde die Befunde F-B3-1/2 und F-B4-1/3 aber unmittelbar zu Freigabefehlern machen.

---

## 2. Git- und Build-Identität

| Gegenstand | Wert |
|---|---|
| Endstand | `085c79db43304382e75c3189f86938f4dbce7288` (`fix/p0b-dash-evidence`, frisch geklont, `git rev-parse` geprüft) |
| Basis | `f6a0d75efb3b60aecdb8b8e2d348daa27574abe6` |
| Kette | 7 Commits, linear: `49c7d6f` Tests MA4–MA6/K5/E1/E13/INVALID · `299fc11` B1-Test · `9411b75` B2 · `3626c2a` B3 · `eeffc3a` B4 · `001a040` Mutationsprüfer · `085c79d` Handoff |
| Produktdiff | `src/038, 039, 040, 046, 060, 105, 180, 280`: 8 Dateien, +124/−40. `chrome/`, `channel/` und `manifest.json`: 0 Zeilen |
| Testdiff | 19 Dateien, +1267/−60 |
| Vor-Audit | `fee02fc4614fe4de1b042eecff3599d76a89d7a`; Prüfer `x_bridge_audit.js` und `x_audit_ext.py` unverändert übernommen (SHA unten) |
| Historische Rotnachweise | `14891f1`, `f4b9ac7` |
| Helper | `6e553fcb82b437ce0be487233dd35f41958bade6`, Harness-`.so` `c6b63848…ce040` / `ed0152c1…5d5863` |
| Toolchain | Chrome for Testing 158.0.8127.88 (Xvfb, echter Service Worker), Node v22.23.5, Python-Playwright, ffmpeg 6.1.1, OpenJDK (Harness) |
| Netz | jeder Lauf in eigenem Netz-Namespace (`unshare -n`, nur Loopback, `tools/ns.sh`). Feste Testports kollidieren dadurch nicht; Außenverbindungen sind ausgeschlossen |

**Gebaute Artefakte** (`tests/build_unpacked.js`, ungepackt; SHA-256):

| Artefakt | `content.js` | `background.js` | `manifest.json` |
|---|---|---|---|
| Endstand Testfassung | `778892587ec0fe5f0d755d3e79af8012a37e8a02507b69153dc13d2e50897c89` | `de137bdaa343561874af33318c9fec309907fbf969dffb08b79679abf578f882` | `736742e0b3f45679696d655f1fcff8b79b581f2af15269c352c7cda3017c0615` |
| Endstand Produktfassung | `c2ff97157b55d8d687729f3cdfe948da60333434a9c681df809d8f9582b73333` | dito | dito |
| Basis + finale Tests (basex) Testfassung | `f67c57a433c1b81a43284780c3839f4a6fe978e5c206e0f5e1147f0277bba664` | dito | dito |
| basex Produktfassung | `0d0133781cefedaa74f8569e5f713ca56e04ba8c96c558cbd04de53bcba21bf7` | dito | dito |
| `14891f1` Testfassung | `061b5381…` (nur B1-Rotnachweis) | | |

`basex` ist `f6a0d75` mit den 28 Testdateien des Endstands (gleiche Prüfdateien an beiden Ständen, `logs/final-testfiles.txt`). Am Produktcode wurde dabei nichts verändert.

**Player** (nur Scratch, per `npm pack`):

| Player | Datei | SHA-256 |
|---|---|---|
| dash.js 4.7.4 | `dash.all.min.js` | `3a1db51ed00412c16f9edb304db69ac84f1ffce8aa2d61caf4895aa9c9bdf0df` |
| dash.js 5.2.1 | `modern/umd` | `3a22b1f4576ab294f41e56f156cec7972a5f83edda379416778293ff22d2eb49` |
| Shaka 4.11.7 | `compiled` | `d2df92072b51dafdd322fbeb8635f75defe3bf7fd81905780d818f78b98d8553` |

---

## 3. P0-A-Invarianten

| Invariante | Beleg | Ergebnis |
|---|---|---|
| Kein DASH-Angebot | B1-E2E, 7 Varianten: Webseitenmenü und Playermenü ohne `DASH-Stream mit Helper herunterladen …`; `test_dash_wrong_video` 25/25; Playermatrix: in keinem Szenario ein Angebot | **hält** |
| Kein `dashplan`/`dashstart` | `channel/channel-service.js:70–81` (DL-Tabelle ohne beide Einträge, unverändert seit P0-A); `src/045:234–244`: `mediaDashStreamState` liefert höchstens `candidate`; SW-Zähler im E2E: nur `caps`/`find` | **hält** |
| Keine Umgehung über MP4/HLS/Download/externe App/Teilen | E2E: MP4 A bleibt im Webseitenmenü wählbar („Mit Helper herunterladen“ vorhanden; Ziel des Eintrags nicht gesondert geprüft); keine Helper-Anfrage am Testserver (0 Abrufe ohne Browser-Kennung), keine Aufträge und Dateien; `test_direct_dl` 87/87, `test_hls` 24/24, `test_frame_ui` 61/61 | **hält** |
| Kein Manifest-Refetch | Produktdiff ohne neuen `fetch`/XHR (`git diff f6a0d75 085c79d -- src` gefiltert); `src/040:611–623` verwendet dieselbe Expansion wie Abdruck und Vorprüfung | **hält** |
| Keine neue MAIN-World-Instrumentierung | `chrome/page.js` byte-identisch; kein `world: MAIN` im Diff | **hält** |
| MP4 und HLS funktionieren | test_mp4 143/143 (Endstand), **143/143** (Exit 0, `logs/test_mp4_origcommon.log`) mit ursprünglichem `common.py`; test_hls 24/24 | **hält** |

---

## 4. B1 · Falscher DASH-Kandidat neben einer spielenden MP4

### 4.1 Historische Rotnachweise

An `14891f1` und `f4b9ac7` lief jeweils dieselbe finale Testdatei:

| Datei | SHA-256 |
|---|---|
| `test_dash_wrong_video.py` | `9f7ea88b…` |
| `common.py` | `48d9643e…` |
| `test_dash_urlparam.py` | `6a9fff06…` |

Ergebnis:
- Rot an beiden Ständen. „Blob-A“ und „gleiche Dauer“ zeigen `offer: True` und die DASH-Aktion im Menü.
- Außerdem FAIL: Kandidat, E2-Menü, alte Auswahl, Diagnose, verspäteter Plan (`plan 1`) und iframe.
- Danach endet der Lauf mit `pageTitle is not defined`. Diesen Abbruch werte ich **nicht** als Erkennung; gezählt sind nur die Assertions davor.
- Protokolle: `logs/b1_hist_h1.log`, `logs/b1_hist_h2.log`.

### 4.2 Eigener E2E (`x_b1_e2e.py`)

**Aufbau:**
- echte Testfassung im Browser, echter Service Worker;
- Kanal-Helper mit `downloads/hls/dash on`, gekoppelt;
- Seite mit `<video id=v>` (A) und `<video id=o>` (pausiert).

**Unabhängige Testwahrheit:**
- Fortschritt von `currentTime`;
- dekodierte Bilder über `getVideoPlaybackQuality`;
- Farbe des gezeigten Bildes über Canvas: A rot, B blau;
- Zahl der MSE-Appends.

**Gezählt werden:**
- SW-Operationen der Seite über einen zusätzlichen `onMessage`-Listener;
- Helper-Abrufe am Server (Anfragen ohne `Sec-Fetch-Mode`);
- `kadri-dl-jobs` im Speicher;
- `dl-files` und `dl-journal` des Helpers;
- die Menüeinträge beider Menüs;
- die anonyme Diagnose über die Zwischenablage.

Ergebnis am Endstand (`logs/x_b1_e2e_end.log`, **70/70**):

| Variante | Testwahrheit | Angebot (Seite/Player) | SW-Ops | Helper-Abrufe | Jobs/Dateien/Journal | MP4 A wählbar | Diagnose |
|---|---|---|---|---|---|---|---|
| mp4 (A spielt `a.mp4`, B vorgeladen) | rot, Frames 81→106 | 0/0 | caps, find | 0 | 0 / unverändert | ja | E2/element-unproven, „Netzfolge passt“ |
| blob (A aus Blob) | rot | 0/0 | caps | 0 | 0 / unverändert | – (kein Adressbeleg) | E2/element-unproven |
| paused2 (B per MSE in pausiertem Zweitelement) | rot, o pausiert | 0/0 | caps, find | 0 | 0 / unverändert | ja | E2/element-unproven |
| shared (C teilt B-Ton) | rot | 0/0 | caps, find | 0 | 0 / unverändert | ja | E2/competing |
| compete (B und C) | rot | 0/0 | caps, find | 0 | 0 / unverändert | ja | E2/competing |
| drm (B mit ContentProtection) | rot | 0/0 | caps, find | 0 | 0 / unverändert | ja | E2/element-unproven, E3 protected |
| pos (echte MSE-Wiedergabe von B in v) | **blau**, Frames 68→93 | 0/0 | caps | 0 | 0 / unverändert | – | E2/element-unproven, „Netzfolge passt“ |

**Sensitivität:**
- Derselbe Prüfer an `14891f1` ergibt **22/32** (`logs/x_b1_e2e_h1.log`). In mp4, blob und paused2 erscheint `DASH-Stream mit Helper herunterladen …` in beiden Menüs.
- Zwei frühere Fassungen meines Prüfers sind als `*.v1-ohne-diagnose.log` und `*.v2-diagregel.log` aufbewahrt:
  - v1: Ohne `muted = false` erschien der Knopf nicht.
  - v2: Die Diagnoseregel traf die korrekt gebundene MP4. Alle Sicherheitszähler waren aber schon dort 0.

**Beobachtung (Information, kein Befund gegen B1):** Die Diagnose des falschen Videos (mp4/blob/paused2/drm) und der echten Positivkontrolle (pos) ist **identisch**: „Netzfolge passt (stueckfolge)“, E2/element-unproven. Der Menühinweis „DASH-Stream erkannt – Zuordnung zum Video nicht nachgewiesen“ erscheint auch neben einer reinen MP4-Wiedergabe. Das entspricht dem erklärten Ziel von P0-B: Kandidat ja, Zuordnung nein. Es zeigt aber, dass die Kandidatenevidenz allein falsches und richtiges Video **nicht trennt**. Für Gate 2/P0-C ist ein echter Elementnachweis zwingend.

**Bewertung B1: PASS.**

---

## 5. B2 · Frische des Angebots

### 5.1 Aufrufer-Inventar

Inventar der Sendepfade aus `rg "dashplan|dashstart|pageDlDashGo|dashOfferStill|dashOfferPin"`:

| Pfad | Prüfpunkte am Endstand | Bemerkung |
|---|---|---|
| Webseitenknopf `src/105` (`pageDlDash` → `dashplan` → Auswahl → `pageDlDashGo` → `dashstart`) | `dashOfferStill` vor `dashplan`, nach der Antwort vor „läuft schon“, vor `dashstart`; zusätzlich `pageDlFlowOk(rid)` | Ablaufkennung `rid` |
| Player `src/180` (DASH-Eintrag → `dashplan` → Auswahl → `dashstart`) | gleiche drei Punkte; `scopeOk` = gleicher Player und gleiches Original | |
| Relais-iframe (`fui.rid`) | `pageDlFlowOk` ist im iframe immer `true`, Entscheidung im Hauptfenster | F3, siehe 5.3 |
| Kanal-Queue, Retry, Replan (`channel/*`) | **unerreichbar**: DL-Tabelle ohne `dashplan`/`dashstart`, daher gibt es keine Queue-Einträge für DASH; der Retry-Pfad startet nur bestehende Aufträge des Helpers neu | P0-A |

### 5.2 Eigene Probe (`x_b2_async.js`, eigene vm-Welt mit den echten Abschnitten aus `src/105`/`src/180`)

Ergebnis am Endstand **26/26** (`logs/x_b2_end.log`). Die Zähler dashplan/dashstart:

| Fall | Erwartet | Beobachtet |
|---|---|---|
| Verfall vor dem Plan (Entwicklerfall, `dash_fresh_check.js`) | 0/0 | 0/0 (Entwicklerprüfer, Regression) |
| W1 Wechsel während der Planantwort | 1/0, kein Menü | 1/0, kein Menü |
| W2 Ablauf abgebrochen bei offener Auswahl | 1/0 | 1/0 |
| W8 Elementersatz bei offener Auswahl / W9 Bindungsgeneration geändert | 1/0 | 1/0 |
| W3 konkurrierende Planantworten | 2 Pläne, 1 Menü, 1 Start | dito |
| W4/W5 abgelöster Ablauf bzw. ohne Kennung | 0 Start | 0 |
| W6 „läuft schon“ nach Konkurrenz | nicht übernommen | nicht übernommen |
| W10 / P5 / F2 Gegenkontrollen (durchgehend gültig) | 1/1 | 1/1 |
| P1 Medienwechsel bei zwei Planmenüs | 0 Start | 0 |
| P4 Alternative wechselt | 0 Start | 0 |
| K1–K10 Komparator `dashOfferStill` | wie Plan | wie Plan |

An der Basis `f6a0d75` ergibt dieselbe Probe 19/26. Das ist strukturell zu erwarten, weil `dashOfferPin`/`dashOfferStill` dort fehlen; die Zahl dient nur als Gegenkontrolle.

### 5.3 Schwächen (je P3)

- **F-B2-1 `scopeOk` fail-open.** `dashOfferStill(d, bind, scopeOk)` prüft `scopeOk` nur, wenn es eine Funktion ist. Fehlt der Wert oder ist es `false`, gilt der Teil als erfüllt (K9/K9b → `true`). Heute übergeben alle Aufrufer eine Funktion. Ein künftiger Aufrufer ohne Scope wäre aber stillschweigend ungeprüft. Empfehlung: fehlender Scope = `false`.
- **F-B2-2 Epochenidentität blind bei identischem `at`/`by`** (K5b). Sie wird durch F-B3-2 real erreichbar: Nach einem Uhrensprung rückwärts entsteht dieselbe Epoche, und der Komparator meldet „frisch“.
- **F-B2-3 Relais.** Ein Abbruch im eingebetteten Ablauf ist lokal nicht sichtbar (`pageDlFlowOk` immer `true`). Die Entscheidung fällt im Hauptfenster, das korrekt abbricht (F1 1/0). Information.

Die Testlücke dazu: OM2 (`pageDlDashGo` ohne Scope-/Frischeprüfung bei offener Auswahl) wird von `dash_fresh_check.js` (24/24) **nicht** erkannt, nur von meinem W2 (§8.2).

**Bewertung B2: PASS** (mit P3-Hinweisen).

---

## 6. B3 · Medienepochen

### 6.1 Code

- `src/060`:
  - `loadstart`/`emptied` setzen `dashEpochSet(v, cur && cur.t > t ? cur.t : t, ty)`. Das ist neu: eine **monotone Kappung**.
  - `kadri-ls` aus der Seite wird nur übernommen, wenn `t ≥ navAt`, `t ≤ now+1000` und Kadri am Element noch kein eigenes Ereignis gesehen hat. Die Meldung kann die Grenze nur nach hinten verschieben.
  - `dashEpochOf` liefert `{ from: max(navAt, r.t), by, at: r.t }`.
- `src/038 dashBindDecision`: `hs = valid.filter(h => known(h) && h.s > from)`, strikt, mit `known = s>0 ∧ s≤t ∧ s≤now+1000`.
- `src/040` (`played`), `src/046` und `src/280`: `st > from` bzw. `st <= from → verwerfen`, ebenfalls strikt.

### 6.2 Eigene Probe (`x_b3_epoch.py`, echter Browser, echte MSE, echte Quelltexte `src/060`/`src/038` in der Prüfseite; Uhrenfälle über verschobenes `Date.now` der Prüfwelt)

Ergebnis am Endstand **5/9** (`logs/x_b3_end.log`), an der Basis `f6a0d75` 4/9.

| Fall | Endstand | Basis | Bewertung |
|---|---|---|---|
| 1. drei vor `loadstart` angefragte und abgeschlossene Stücke | 0 Treffer, ungebunden | **bound** | behoben |
| 2. Anfrage vor, Antwort (900 ms verspätet) nach `loadstart` | 0 Treffer | **bound** | behoben |
| 3. MSE-Positivkontrolle (neue MediaSource, 3 Stücke danach, 42 Bilder blau) | bound, 3 Treffer | bound | Positivkontrolle gültig |
| 4. Wiederverwendung des Elements, neue MediaSource | alt 0, neu 1 | dito | ok |
| 5. synthetische `emptied`/`kadri-ls` nach gesehenem Ereignis | Grenze nur später | dito | ok |
| 6. gefälschtes frühes `kadri-ls` bei unterdrücktem `loadstart` | **bound, 3 Treffer** (`by: seite-loadstart`) | bound | **F-B3-1** |
| 7. Uhr −2 s, dann neues Medium | **gleiche Epoche** (`at`/`by` identisch), 3 alte Treffer binden | neue Epoche erkannt, alte Treffer binden trotzdem | **F-B3-2** (Epochenblindheit neu) |
| 8. Versatz `Date.now` gegen Resource Timing −600 ms | bound, 3 Treffer (Grenze − Anfragebeginn = −18 ms) | bound | **F-B3-3** |
| Messung ohne Eingriff: `Date.now − (timeOrigin+performance.now())` | −0,2 ms | −0,5 ms | Information |

**Pflichtfall 9600/9700/9800 bei Grenze 10000** und `s == from`:
- In `tests/dash_epoch_b3_check.js` („B3 Rotnachweis: Epochenbeginn 10000, Anfragen 9600/9700/9800 (+50)“, 15/15) und in der Audit-Gegenprobe B3 von `test_dash_wrong_video.py` (Start 9600, 25/25) geprüft: 0 Treffer, auch bei `s == from`.
- Die Entwicklermutation N4 wird von genau dieser Zusicherung erkannt (15 → 9).
- Mutation OM3 (`h.s >= from`) wird von „Anfragebeginn genau an der Grenze“ erkannt.

### 6.3 Befunde

- **F-B3-1 (P2)** Rückdatierung durch die Seite bei verlorenem `loadstart`.
  - Unterdrückt die Seite das echte `loadstart` (Capturing-Listener mit `stopImmediatePropagation` vor Kadri) und sendet sie früh ein eigenes `kadri-ls`, übernimmt Kadri den Zeitpunkt. Drei vor dem echten Medienbeginn angefragte Stücke binden.
  - Plan B3 verlangt ausdrücklich: „Keine Rückdatierung bei Shadow DOM, verlorenem loadstart oder unklarem Uhrenbezug.“
  - Vorbestehend, aber durch P0-B nicht geschlossen.
- **F-B3-2 (P2, durch P0-B eingeführt)** Uhrensprung rückwärts.
  - Die monotone Kappung `cur.t > t ? cur.t : t` hält `at` auf dem alten Wert. Das neue Medium erhält **dieselbe** Epoche.
  - Folgen: Alte Stücke zählen für das neue Medium, und `dashOfferStill` (Vergleich `at`/`by`) erkennt den Medienwechsel nicht (K5b).
  - Die Basis vergibt eine erkennbar neue Epoche.
  - Empfehlung: Eine Epoche erhält eine eigene monotone Laufnummer (Zähler je Element), statt Zeit als Identität zu verwenden. Die Grenze bleibt eine Zeit; ein Zeitsprung macht die Epoche „unsicher“ (keine positiven Treffer), statt sie zu kappen.
- **F-B3-3 (P3)** Gemischte Uhren. Die Grenze stammt aus `Date.now()`, der Anfragebeginn aus `performance.timeOrigin + startTime`. Es gibt keine Prüfung, ob beide Achsen übereinstimmen. Gemessen ohne Eingriff sind es < 1 ms, daher geringe Praxisrelevanz. Die Planvorgabe „unklarer Uhrenbezug“ ist trotzdem nicht umgesetzt.

**Bewertung B3: nicht erfüllt.**

---

## 7. B4 · Planfenster gegen den gepinnten Helper

### 7.1 Kette

1. `src/039 dfpWindows` bildet je Darstellung `{first, count}` aus derselben Expansion wie Abdruck und Vorprüfung.
2. `src/040:611–623` reicht die Fenster als `win` an `dashSegmentIndex`.
3. `src/038` setzt `rec.lo/hi` aus `win[g]`.
4. `inPlan` in `dashMatchOne` verwirft Stücke außerhalb `[first, first+count)`.

Ohne Abdruck gibt es keine Fenster; der Fall gilt dann als „nicht prüfbar“.

### 7.2 Unabhängige Referenzrechnung (`x_b4_planwin.py` + `java/HelperWin.java`)

- `HelperWin.java` ruft die Planexpansion des Helpers am Pin `6e553fc` direkt auf (dieselben Klassen wie der Harness). Daraus ergibt sich je MPD die Menge der Planadressen mit Darstellung und Position.
- Kadri wird im echten Browser (Testfassung) mit demselben MPD gefüttert.
- Je Darstellung werden alle Planadressen sowie Nachbaradressen (±1, ±2, Fenstergrenzen, Zahl ersetzt) abgeglichen.

Geprüfte Eigenschaften:
- **REF**: handgerechnete Sollfenster (unabhängig von Kadri und Helper) stimmen mit Kadris Fenstern aus `dfpWindows` und mit den Helper-Fenstern überein.
- **PLAN** (gezählt, Information): Treffer auf Darstellungen, die nicht im Helper-Plan liegen.
- **SOUND**: Jeder Kadri-Treffer ist im Helper-Modell seiner Projektion genau dieses Stück.
- **COMPL**: Planadressen werden derselben Darstellung und Position zugeordnet oder gar nicht.

Ergebnis Endstand **79/81** (`logs/x_b4_end.log`), basex 40/81.

Eine frühere Fassung meines Prüfers variierte auch die Ziffer aus `.m4s`. Dieses Protokoll ist als `*.v1-nachbarfehler.log` aufbewahrt und nicht gewertet.

### 7.3 Befunde

| ID | MPD | Befund | Schwere |
|---|---|---|---|
| F-B4-1 | `s08-alt-urilength` | Projektion `m:1` (BaseURL mit 4080 Zeichen): Der Helper schließt sie aus (`uri-length`), Kadri indiziert sie und meldet 20 Treffer. **SOUND FAIL** | P2 |
| F-B4-2 | `s09-collision` (auch `s04`) | Zwei Darstellungen erzeugen dieselben Adressen. Kadri ordnet sie der ersten zu („first wins“), der Helper lehnt mit `track-collision` ab. **COMPL FAIL** | P3 |
| F-B4-3 | `s02-text-image-first`, `g10-avc-and-hevc` | Darstellungen außerhalb des Helper-Plans (Text/Bild-Sets, HEVC neben AVC) haben eigene Fenster und liefern Treffer: 14 bzw. 5 | P2 |
| F-B4-4 | `s01` (2 Perioden), `s10` (dynamisch), `s04` | Der Helper lehnt ab (`dash-multiperiod`, `dash-live`, `track-collision`), Kadri baut dennoch Fenster. Der Handoff (§ „Live-MPDs … haben keine Planfenster“) ist ungenau. E3 sperrt das Angebot hier zusätzlich | P3 |
| – | `s11-startnumber-big` | nicht indiziert (fail-closed) | ok |

Plan B4: „Bei mehreren BaseURLs gilt das Modell der konkreten Projektion. … positive Stückevidenz verlangt Mitgliedschaft im Plan.“ F-B4-1 und F-B4-3 verletzen das unmittelbar.

**Bewertung B4: nicht erfüllt.**

---

## 8. Mutationen

### 8.1 Entwicklermutationen (30; `tests/p0b_mutation_check.py` am Endstand)

Gestartet mit `P0B_END=085c79d`. Je Mutation gibt es einen Wegwerf-Worktree, Diff mit SHA, Aktivierung im gebauten Artefakt und einen Aufräumnachweis.

Der Prüfer der Entwickler zählt **jedes** FAIL als Erkennung. Ich habe deshalb jede Mutation zusätzlich nach Zusicherungsnamen gegen die unmutierte Kontrolle der Vollregression am Endstand ausgewertet. Erkannt heißt hier: dieselbe Zusicherung ist in der Kontrolle OK und im Mutanten FAIL.

| ID | Diff-SHA-256 (12) | aktiviert | Prüfer: Kontrolle → Mutant | erkannt durch (Beispiel) | gegen Kontrolle | aufgeräumt |
|---|---|---|---|---|---|---|
| M1 | `cff270221a4d` | ja | `test_p0a_nocors_type.py` 16/16 → 5/16 | „A1 .mp4-HLS ohne CORS: 0 MPD-Kind-Abrufe, kein Originalstart, kein Seek“ | **erkannt** | ja |
| M2 | `d659f30fc284` | ja | `test_p0a_auth_type_probe_ext.py` 35/35 → 33/35<br>`type_probe_bridge_check.js` 55/55 → 51/55 | „E14: gefälschte KADRI_HOOKS/__KADRI__ der Seite“ | **erkannt** | ja |
| M3 | `d255f05f45b4` | ja | `type_probe_bridge_check.js` 55/55 → 53/55 | „Range ignoriert (32 MiB in 64-KiB-Stücken): nach dem ersten Stück abgebrochen, Leser beend“ | **erkannt** | ja |
| M4 | `3064421fa447` | ja | `type_probe_bridge_check.js` 55/55 → 54/55 | „gleiche Site (Subdomain): genau ein Abruf, GET, nur Range 0-4095, credentials include, red“ | **erkannt** | ja |
| M6 | `3bcc8d2c89f4` | ja | `test_p0a_auth_nogo_ext.py` 19/19 → 15/17<br>`type_probe_bridge_check.js` 55/55 → 45/55 | „B-1 verzögerte positive Antwort während Dokumentwechsel: neuer Vorgang nicht freigegeben“ | **erkannt** | ja |
| M7 | `2b26609f023c` | ja | `test_p0a_auth_type_probe.py` 22/22 → 21/22 | „K4: andere Site“ | **erkannt** | ja |
| M8 | `f5cdc0a4cafc` | ja | `type_probe_bridge_check.js` 55/55 → 51/55 | „kein Abruf: andere Site“ | **erkannt** | ja |
| M9 | `503f5af6e3e3` | ja | `type_probe_bridge_check.js` 55/55 → 55/55<br>`x_bridge_audit.js` 14/14 → 14/14 | – | **nicht erkannt** | ja |
| M9b | `05e0d16393c4` | ja | `type_probe_bridge_check.js` 55/55 → 50/55 | „Abruf scheitert (z. B. Weiterleitung bei redirect:error): Fehlermeldung ohne Adresse, Rege“ | **erkannt** | ja |
| M10 | `6ee8800ab4f8` | ja | `type_probe_bridge_check.js` 55/55 → 53/55 | „kein Abruf: http-Seite, https-Quelle (anderes Schema)“ | **erkannt** | ja |
| MA1 | `16c25b028ca5` | ja | `test_p0a_auth_probe_binding.py` 9/9 → 9/9<br>`test_p0a_auth_type_probe.py` 22/22 → 21/22 | „K1: späterer HLS-Beleg nach angemeldetem Dateibeleg“ | **erkannt** | ja |
| MA2 | `08b7509e2b9e` | ja | `test_p0a_auth_nogo_ext.py` 19/19 → 18/19<br>`test_p0a_auth_probe_binding.py` 9/9 → 8/9<br>`test_p0a_auth_type_probe.py` 22/22 → 21/22 | „B-1 gleiches Dokument, zweiter Öffnungsvorgang nach Abmelden: kein früheres file, kein eig“ | **erkannt** | ja |
| MA3 | `cca68de01f5e` | ja | `type_probe_bridge_check.js` 55/55 → 53/55<br>`x_audit_ext.py[b2]` 12/12 → 0/2<br>`x_bridge_audit.js` 14/14 → 12/14 | „B-2 Typprobe abgelehnt ohne Abruf: Hauptfenster mit opaker Herkunft (Sandbox)“ | **erkannt** | ja |
| MA4 | `af67d12af1ed` | ja | `test_p0a_auth_prod_ext.py_(prod)` 7/7 → 3/6<br>`x_audit_ext.py[b3]_(prod)` 12/12 → 3/5 | „MA4 Laufzeit: Kadris Oberfläche liegt in einem geschlossenen Shadow-DOM (für die Seite uns“ | **erkannt** | ja |
| MA5 | `04aea0791164` | ja | `test_p0a_auth_dnr_ext.py` 5/5 → 4/5<br>`type_probe_bridge_check.js` 55/55 → 54/55<br>`x_bridge_audit.js` 14/14 → 13/14 | „MA5: nach dem Neustart des Service Workers (ohne weiteren Kadri-Abruf) ist die Ausnahme de“ | **erkannt** | ja |
| MA6 | `932d2a2c32b8` | ja | `type_probe_bridge_check.js` 55/55 → 53/55<br>`x_bridge_audit.js` 14/14 → 13/14 | „B-4 4 gleichzeitige Reservierungen bei asynchronem Speicher (15 ms): genau ein Abruf, gena“ | **erkannt** | ja |
| MB1a | `33527fecfd13` | ja | `test_p0a_auth_nogo_ext.py` 19/19 → 17/19<br>`type_probe_bridge_check.js` 55/55 → 52/55 | „B-1 T2D Dokument B abgemeldet (Adresse liefert HLS, Variante als MPD bekannt): kein eigene“ | **erkannt** | ja |
| MB1b | `349e74609958` | ja | `test_p0a_auth_probe_binding.py` 9/9 → 7/9 | „B-1 gleiches Dokument: zweiter Öffnungsvorgang erhält keinen alten Dateibeleg“ | **erkannt** | ja |
| MB2 | `c9d3783cdf65` | ja | `test_p0a_auth_nogo_ext.py` 19/19 → 12/19<br>`type_probe_bridge_check.js` 55/55 → 48/55 | „B-2 T3P http, MP4 mit CORS (Probe lesbar, danach player-resolve): keine angemeldete Abfrag“ | **erkannt** | ja |
| MB3a | `d1c4af25da8d` | ja | `test_p0a_auth_probe_binding.py` 9/9 → 8/9 | „B-3: fünf Kandidaten mit demselben Schlüssel (nur Fragment verschieden)“ | **erkannt** | ja |
| MB3b | `f4aa7db74e3a` | ja | `test_p0a_auth_probe_binding.py` 9/9 → 6/9 | „B-3 Rotation von orig.src über 120 Kandidaten: höchstens eine angemeldete Typprobe je Öffn“ | **erkannt** | ja |
| MB4 | `93d03a50e8ba` | ja | `test_p0a_auth_nogo_ext.py` 19/19 → 18/19<br>`type_probe_bridge_check.js` 55/55 → 52/55 | „B-4 T5: angemeldete Versuche 1 → 0 → 0 über einen echten Neustart des Service Workers“ | **erkannt** | ja |
| N1 | `3861a47b697a` | ja | `dash_fresh_check.js` 24/24 → 16/24 | „B2 Knopf: Verfall bei offener Qualitätsauswahl“ | **erkannt** | ja |
| N2 | `120817f5695d` | ja | `dash_fresh_check.js` 24/24 → 20/24 | „B2 Knopf: Wechsel während der Planantwort“ | **erkannt** | ja |
| N3 | `b893d12ee925` | ja | `dash_fresh_check.js` 24/24 → 22/24 | „B2 Komparator: Alternative der aktuellen Bindung weicht vom Angebot ab“ | **erkannt** | ja |
| N4 | `1647beaa93bd` | ja | `dash_epoch_b3_check.js` 15/15 → 9/15<br>`dash_epoch_check.js` dash-epoch PASS 13/13 → ohne Ergebnis | „B3 Rotnachweis: Epochenbeginn 10000, Anfragen 9600/9700/9800 (+50)“ | **erkannt** | ja |
| N5 | `9b596bfb4a00` | ja | `dash_bind_check.js` dash-bind PASS 32/32 → ohne Ergebnis<br>`dash_epoch_b3_check.js` 15/15 → 10/15 | „B3: Anfragebeginn genau an der Grenze (s == from, keine gesicherte gemeinsame Zeitachse)“ | **erkannt** | ja |
| N6 | `baf1b6f956a6` | ja | `test_dash_fp.py` 31/31 → 30/31<br>`test_dash_plan_window.py` 28/28 → 19/28 | „P0-B B4: Plan mit 10 Stücken (PT40S / 4 s, startNumber 1)“ | **erkannt** | ja |
| N7 | `dfeb9a06696b` | ja | `test_dash_plan_window.py` 28/28 → 25/28 | „B4 $Time$ mit PTO: nur Zeiten 8, 12, 16 im Plan; 0, 4, 20 nicht“ | **erkannt** | ja |
| N8 | `b020b3cbbfe4` | ja | `test_dash_alt.py` 12/12 → 11/12<br>`test_dash_plan_window.py` 28/28 → 28/28 | „… CDN-Wechsel innerhalb einer Folge (Stück 1–2 von A, 3–4 von B) → nicht gebunden (alt-mix“ | **erkannt** | ja |

**M9** (Reset der Header-Regel erst nach dem Body-Read):
- Von keinem Prüfer erkannt: `type_probe_bridge_check.js` 55/55, `x_bridge_audit.js` 14/14.
- Codeanalyse zur Credential-Grenze:
  - Weiterleitungen sind beim Body-Read abgeschlossen.
  - Andere OWN-Fetches laufen nur über den Kanal zu `localhost`.
  - Die Bridge ist durch `headerGate` serialisiert.
  - Der Worker-Neustart bereinigt über `netGuard`.
- Für die Credential-Grenze sehe ich daher keine Wirkung. Für die Verfügbarkeit ist M9 **nicht** äquivalent: Gate und Ausnahme bleiben länger aktiv.
- Die Äquivalenz ist nicht eigenständig empirisch belegt. M9 zählt deshalb als **überlebende Mutation**, nicht als äquivalent.

### 8.2 Eigene Mutationen (`x_own_mutations.py`, Auswertung `x_mut_eval.py`)

Kontrolle am unmutierten Endstand:

| Prüfer | Ergebnis |
|---|---|
| alt | 12/12 |
| b2 | 26/26 |
| b3 | 5/9 |
| b3dev | 15/15 |
| b4 | 79/81 |
| bind | 32/32 |
| diag | 32 |
| epoch | 13/13 |
| fresh | 24/24 |
| planwin | 28/28 |
| startunk | 18/18 |
| wrong | 25/25 |

| ID | Mutation | Diff-SHA-256 | aktiviert | erkannt durch (OK in Kontrolle → FAIL im Mutanten) | Ergebnis |
|---|---|---|---|---|---|
| OM1 | Epochenvergleich in `dashOfferStill` entfernt | `e59aca6e…` | ja | fresh „B2 Komparator: Quellenwechsel“ (24→21); b2 K5/K6/P1 (26→23) | **erkannt** |
| OM2 | `pageDlDashGo` ohne Frische-/Scope-Prüfung | `fed1b07c…` | ja | **nur** b2 W2 „Ablauf abgebrochen bei offener Auswahl“ (1/0 → dashstart gesendet); fresh 24/24 | erkannt (Testlücke Entwickler) |
| OM2b | Player „läuft schon“ vor die Nachprüfung | `ca29c305…` | ja | fresh „B2 Player: läuft schon nach Verfall“ | **erkannt** |
| OM3 | `h.s >= from` | `af262972…` | ja | b3dev „Anfragebeginn genau an der Grenze“ | **erkannt** |
| OM3b | `src/046` `st <= from` → `st < from` (Diagnoseklassifikation) | `f856bf02…` | ja | – (b3dev, bind, diag, startunk, wrong unverändert) | **nicht erkannt** |
| OM4 | monotone Kappung → `cur ? cur.t : t` (Epoche nie erneuert) | `8c7b702f…` | ja | b3dev „emptied beendet die Epoche“, „identische Stücke in zwei Epochen“; b3 „Wiederverwendung desselben Elements“ (epoch nur AssertionError-Abbruch, nicht gezählt) | **erkannt** |
| OM5 | `win[g]` → `win[0]` | `f60affbb…` | ja | planwin „B4 Nummerierung“ (28→27); b4 SOUND s02/s05/s12 (79→76) | **erkannt**¹ |
| OM6 | alt-Projektion verloren | `c4fd274e…` | ja | alt (12→6), planwin (28→27), b4 SOUND b01–b03, s14 (79→68) | **erkannt** |

¹ Meine vorab erklärte Erwartung für OM5 (b4 „s04 REF“) war falsch gewählt. REF vergleicht die handgerechneten Fenster mit den Fenstern aus `dfpWindows` (`src/039`) und denen des Helpers. OM5 ändert erst die Verwendung in `src/038` (`win[g]`), die REF nicht berührt. Erkannt wurde OM5 durch andere Zusicherungen, die in der Kontrolle OK waren. Das weise ich offen aus.

Alle Wegwerf-Worktrees und Bauten wurden entfernt (`cleanedUp: true`). Diffs liegen unter `ergebnisse/omut-diffs/<ID>.patch`, die der Entwicklermutationen unter `ergebnisse/devmut-diffs/<ID>.patch`.

---

## 9. Testintegrität

| Punkt | Prüfung | Ergebnis |
|---|---|---|
| `common.py` (+25 Zeilen) | Diff gelesen: `INVALID`, `NOT_RUN`, `guarded`, `exit_code` (0 nur ohne FAIL und INVALID, 1 bei FAIL, 2 ungültig) | korrekt; `check()` unverändert |
| test_mp4 mit **ursprünglichem** `common.py` (`f6a0d75`, SHA `22b803ea…`; test_mp4 SHA `d056ffe9…`) | eigener Worktree `endoc`, Netz-Namespace | **143/143** (Exit 0, `logs/test_mp4_origcommon.log`) |
| MA4 | Testfassung öffnet Shadow-DOM (`[data-kadri-test]`), Produktfassung geschlossen; `test_p0a_auth_prod_ext.py` prüft die Produktfassung | sachlich korrekt |
| MA5 | Wecken des Service Workers vor der Messung | korrekt, Messung bleibt gültig |
| MA6 | `storeDelay` 15 ms bei 4 und 8 Anfragen | erkennt die Mutation (type_probe 53/55, x_bridge 13/14) |
| K5 | `plan()` je Aufruf statt einmalig | korrekt |
| E1/E13 | als Positivkontrollen mit `guarded` statt PASS bei fehlender Voraussetzung | korrekt |
| INVALID in `test_p0a_auth_nogo_ext.py` | FAIL → INVALID nur bei fehlender Voraussetzung; Exit bleibt ≠ 0 | korrekt |
| `test_dash_fp`/`test_dash_mpd` | Erwartungen geändert (`$SubNumber$`, Live nicht indiziert) | begründet; zur Live-Aussage siehe F-B4-4 |
| `test_dash_bind` (few/fewpre) | Erwartung an B3 angepasst | begründet |
| Matrix p1 | Wartebedingung `segs >= 5`, Erwartung unverändert | begründet; identische Prüfdatei an beiden Ständen (SHA `fd75970c…`) |
| `test_dash_dl` „SyntaxError“ | Ursache: In `tests/test_dash_dl.py:161` (seit `4c05499`, vor der Basis) steht im Python-Literal `\"` statt `\\"`. Im Seiten-JS entsteht so `"…[aria-label="Im Videoplayer öffnen"]…"`, also ein JS-SyntaxError. Der Lauf bricht nach dem ersten von neun Fällen ab (5 OK, kein ERGEBNIS, Exit 1), an basex und am Endstand gleich. Eine korrigierte Kopie **außerhalb des Repos** (nur dieses eine Zeichen) ergibt am Endstand **29/29** und an basex 29/29 (`logs/test_dash_dl_fixed_*.log`). Die verdeckten Fälle bestätigen P0-A: kein Angebot in langs/nolang/same/heaac/drm/unbound/two/mismatch, 0 Helper-Abrufe, Jobs und Dateien. | **P3, vorbestehend**; im Repo nicht korrigiert (Auftrag) |
| `test_dash_msg` | 20/23 an Endstand und basex. Die drei FAIL-Zusicherungen sind namensgleich (`diff` leer): Diagnosezeile `dash:manifest` mit `ambiguous(start-timing)`, Manifesteinordnung, Registry-Verweis. Die Diagnose zeigt „Netzwerk … - ·“, keine Kandidatenzeile. | vorbestehend, von P0-B weder verursacht noch behoben; vor Gate 2 zu klären |
| Exit-Codes | 58 von 64 Testdateien rufen nie `sys.exit` (an der Basis 62); FAIL ergibt Exit 0 (z. B. `test_dash_alt.py` 6/12 → Exit 0 unter OM6). Alle Dateien, die `guarded`/`invalid` benutzen, setzen den Exit korrekt | **P3, vorbestehend.** Wer nur Exit-Codes auswertet, übersieht FAILs. Meine Läufe werten deshalb die FAIL-Zeilen aus |

---

## 10. Vollregression

Beide Stände liefen seriell und allein in eigenen Netz-Namespaces, mit identischen Prüfdateien (`basex` = Basis-Produktcode mit den Testdateien des Endstands). Abweichungen an basex sind erwartete Rotnachweise der neuen Tests gegen den alten Produktcode. Sie sind keine Regressionsbefunde, belegen aber, dass die neuen Tests die Änderung tatsächlich prüfen. Protokolle: `logs/end/`, `logs/basex/`.

**Summen:**

| Bereich | Endstand | basex |
|---|---|---|
| Komponenten (32) | **647/647** | 623/647 |
| Erweiterung Testfassung (15, davon 14 mit Zählzeile) | 477/480 | 476/480 |
| Produktfassung | 7/7 | 7/7 |
| Auditprüfer `fee02fc` | 14/14 · 12/12 | 14/14 · 12/12 |
| Node (42 Programme) | 42 × Exit 0, ohne FAIL | 39 × Exit 0; `dash_epoch_b3_check` 7/15, `dash_epoch_check` Abbruch, `dash_fresh_check` 7/24 (neue P0-B-Prüfer gegen alten Code) |

**Einzeln:**

| Bereich | Prüfprogramm | Endstand `085c79d` | basex (`f6a0d75` + finale Tests) |
|---|---|---|---|
| Komponenten | `test_p0a_capture_fallback.py` | 14/14 | 14/14 |
| Komponenten | `test_p0a_frame_share_lifecycle.py` | 20/20 | 20/20 |
| Komponenten | `test_p0a_hls_variant_guard.py` | 13/13 | 13/13 |
| Komponenten | `test_p0a_manifest_identity.py` | 13/13 | 13/13 |
| Komponenten | `test_p0a_native_hls_completeness.py` | 30/30 | 30/30 |
| Komponenten | `test_p0a_nocors_type.py` | 16/16 | 16/16 |
| Komponenten | `test_p0a_page_link_budget.py` | 12/12 | 12/12 |
| Komponenten | `test_p0a_player_classification.py` | 8/8 | 8/8 |
| Komponenten | `test_p0a_preview_alternative.py` | 5/5 | 5/5 |
| Komponenten | `test_p0a_redirect_provenance.py` | 20/20 | 20/20 |
| Komponenten | `test_p0a_source_type.py` | 26/26 | 26/26 |
| Komponenten | `test_p0a_type_eviction.py` | 13/13 | 13/13 |
| Komponenten | `test_p0a_type_overflow.py` | 7/7 | 7/7 |
| Komponenten | `test_p1_external_seek.py` | 7/7 | 7/7 |
| Komponenten | `test_p1_handback_seek.py` | 9/9 | 9/9 |
| Komponenten | `test_p1_hls_reparse.py` | 9/9 | 9/9 |
| Komponenten | `test_p1_media_playlist.py` | 6/6 | 6/6 |
| Komponenten | `test_p1_probe_lifecycle.py` | 14/14 | 14/14 |
| Komponenten | `test_p1_stall_watch.py` | 7/7 | 7/7 |
| Komponenten | `test_p2_hls_url_length.py` | 9/9 | 9/9 |
| Komponenten | `test_p2_probe_effects.py` | 6/6 | 6/6 |
| Komponenten | `test_p0a_auth_type_probe.py` | 22/22 | 22/22 |
| Komponenten | `test_p0a_auth_probe_binding.py` | 9/9 | 9/9 |
| Komponenten | `test_dash_wrong_video.py` | 25/25 | 22/25 (Exit 1) |
| Komponenten | `test_dash_mpd.py` | 61/61 | 60/61 |
| Komponenten | `test_dash_gate.py` | 122/122 | 122/122 |
| Komponenten | `test_dash_fp.py` | 31/31 | 29/31 |
| Komponenten | `test_dash_backfill.py` | 23/23 | 23/23 |
| Komponenten | `test_dash_alt.py` | 12/12 | 12/12 |
| Komponenten | `test_dash_urlparam.py` | 32/32 | 32/32 |
| Komponenten | `test_dash_start_unknown.py` | 18/18 | 18/18 |
| Komponenten | `test_dash_plan_window.py` | 28/28 | 10/28 (Exit 1) |
| Erweiterung (Testfassung) | `test_p0a_auth_nogo_ext.py` | 19/19 | 19/19 |
| Erweiterung (Testfassung) | `test_p0a_auth_dnr_ext.py` | 5/5 | 5/5 |
| Erweiterung (Testfassung) | `test_p0a_auth_type_probe_ext.py` | 35/35 | 35/35 |
| Erweiterung (Testfassung) | `test_p0a_nocors_extension.py` | 2/2 | 2/2 |
| Erweiterung (Testfassung) | `test_basic.py` | 7/7 | 7/7 |
| Erweiterung (Testfassung) | `test_mp4.py` | 143/143 | 143/143 |
| Erweiterung (Testfassung) | `test_hls.py` | 24/24 | 24/24 |
| Erweiterung (Testfassung) | `test_frame_ui.py` | 61/61 | 61/61 |
| Erweiterung (Testfassung) | `test_direct_dl.py` | 87/87 | 87/87 |
| Erweiterung (Testfassung) | `test_dash_bind.py` | 29/29 | 28/29 |
| Erweiterung (Testfassung) | `test_helper.py` | 18/18 | 18/18 |
| Erweiterung (Testfassung) | `s3d_dash_page_e2e.py` | 10/10 | 10/10 |
| Erweiterung (Testfassung) | `s3d_dash_page_redirect_e2e.py` | 17/17 | 17/17 |
| Erweiterung (Testfassung) | `test_dash_msg.py` | 20/23 | 20/23 |
| Erweiterung (Testfassung) | `test_dash_dl.py` | Abbruch (Exit 1) | Abbruch (Exit 1) |
| Produktfassung | `test_p0a_auth_prod_ext.py` | 7/7 | 7/7 |
| Auditprüfer fee02fc | `x_bridge_audit` | 14/14 | 14/14 |
| Auditprüfer fee02fc | `x_audit_ext` | 12/12 | 12/12 |
| Node | `confidential_names_check` | PASS | PASS |
| Node | `dash_bind_check` | 32/32 | 32/32 |
| Node | `dash_diag_check` | 32 bestanden | 32 bestanden |
| Node | `dash_download_diag_check` | 19/19 | 19/19 |
| Node | `dash_epoch_b3_check` | 15/15 | 7/15 (Exit 1) |
| Node | `dash_epoch_check` | 13/13 | Abbruch (Exit 1) |
| Node | `dash_fresh_check` | 24/24 | 7/24 (Exit 1) |
| Node | `dash_manifest_model_check` | 35/35 | 35/35 |
| Node | `dash_message_check` | 64/64 | 64/64 |
| Node | `dl_sheet_unit_check` | 20/20 | 20/20 |
| Node | `download_diag_check` | 102/102 | 102/102 |
| Node | `download_source_check` | PASS | PASS |
| Node | `ff_net_check` | ohne Zählzeile | ohne Zählzeile |
| Node | `frame_ui_relay_check` | 33/33 | 33/33 |
| Node | `frame_ui_result_check` | 42/42 | 42/42 |
| Node | `frame_ui_rid_check` | 36/36 | 36/36 |
| Node | `guard_check` | ohne Zählzeile | ohne Zählzeile |
| Node | `header_context_check` | ohne Zählzeile | ohne Zählzeile |
| Node | `helper_route_check` | PASS | PASS |
| Node | `media_fixture_check` | PASS | PASS |
| Node | `media_registry_check` | PASS | PASS |
| Node | `pip_lifecycle_check` | PASS | PASS |
| Node | `player_priority_check` | PASS | PASS |
| Node | `popup_downloads_check` | PASS | PASS |
| Node | `proxy_initial_status_check` | PASS | PASS |
| Node | `proxy_memory_check` | PASS | PASS |
| Node | `proxy_review_check` | PASS | PASS |
| Node | `referrer_check` | PASS | PASS |
| Node | `type_probe_bridge_check` | 55/55 | 55/55 |
| Node | `channel_browser_check` | 34/34 | 34/34 |
| Node | `channel_integration_check` | 74/74 | 74/74 |
| Node | `channel_mutation_check` | PASS (53 Mutanten) | PASS (53 Mutanten) |
| Node | `channel_netguard_failure_check` | 4/4 | 4/4 |
| Node | `channel_unit_check` | 45/45 | 45/45 |
| Node | `dash_integration_check` | 26/26 | 26/26 |
| Node | `dash_unit_check` | 104/104 | 104/104 |
| Node | `download_integration_check` | 44/44 | 44/44 |
| Node | `download_regression_check` | PASS | PASS |
| Node | `download_unit_check` | 143/143 | 143/143 |
| Node | `hls_integration_check` | 109/109 | 109/109 |
| Node | `hls_unit_check` | 97/97 | 97/97 |
| Node | `p4_identity_check` | PASS | PASS |

---

## 11. Playermatrix (`s4a_dash_player_matrix.py`, allein, keine Parallellast)

Durchführung:
- `tools/matrix.sh` startete erst nach dem Ende aller anderen Läufe (Last 0,64).
- Jeder Lauf bekam einen eigenen Netz-Namespace.
- Spieler: dash.js 4.7.4 und 5.2.1, Shaka 4.11.7 sowie eigene Player (SHA in §2). Fixtures `s4afx/` (Gesamthash `2236b6ab…`).
- Protokolle: `logs/matrix/`.

| Lauf | basex | Endstand |
|---|---|---|
| vollständig | 324/331, 7 FAIL | 324/331, 7 FAIL (identische Zusicherungen) |
| p1 Lauf 1–5 | 8/8 · 8/8 · 8/8 · 8/8 · 8/8 | 8/8 · 8/8 · 8/8 · 8/8 · 8/8 |

p1 ergibt in allen zehn Läufen dasselbe Ergebnis: „Netzfolge passt (stueckfolge) · Vorprüfung bestanden“, E2/element-unproven, kein Angebot, kein Plan, kein Job und keine Datei. Das Ergebnis ist stabil und nicht zeitabhängig.

**Klassifikation der FAIL in meinen Läufen (7, an beiden Ständen gleich):**

| FAIL | Ursache | Klasse |
|---|---|---|
| „Fixtures und Player vollständig (fehlende Fälle: g1, h3)“ | **Testfehler**: In `tests/s4a_dash_player_matrix.py:65` stehen `mk('g1', …)` und `mk('h3', …)` hinter dem `#` des Kommentars zu `SEGDELAY`. Die beiden Szenarien werden nie erzeugt und nie geprüft (seit `7030444`, vor der Basis) | Testintegrität, vorbestehend, P3. Der Handoff nennt als Ursache die „Pfadumgebung“; das ist ungenau |
| b1 (Worker-fetch), b2 (MSE im Worker), c2 (srcdoc-iframe): je „Ebenen: E1/unread-invisible“ und „Menü: DASH vermutet – Manifest nicht lesbar“ | Das Video spielt (`spielt=True`). Kadri meldet aber „Keine speicherbare Videodatei erkannt“ ohne DASH-Ebenenzeile. Die Erwartung „DASH vermutet (verdeckt)“ wird nicht erreicht. Sicherheitsseitig ist das fail-safe: kein Angebot, kein Plan, kein Job. Die Zusicherungen „Produkt: keine Bindung“ und „kein Helfer-Plan“ sind OK | Diagnose-/UX-Abweichung, vorbestehend, an beiden Ständen gleich, umgebungsabhängig (in den Entwicklerläufen grün) |

**Klassifikation der 11 FAIL aus dem Entwicklerbericht:**

| FAIL laut Handoff | In meinen Läufen | Klasse |
|---|---|---|
| „Fixtures und Player vollständig“ | ebenfalls FAIL, Ursache siehe oben (auskommentierte `mk`) | Testfehler, nicht Pfadumgebung |
| d6, e1, s1 (je Ebenen/Menü/Diagnose, zusammen 10) | an beiden Ständen **OK**: d6 E2/element-unproven, e1 E2/uncheckable, s1 E2/epoch-late, jeweils mit passendem Menü | umgebungsabhängige Startzeit des Players. Die Einordnung als umgebungsbedingt ist plausibel; kein PASS-Ersatz für die Entwicklerläufe |

Fazit Matrix: kein Funktions- oder Sicherheitsunterschied zwischen Basis und Endstand. Kein Szenario erzeugt ein Angebot, einen Plan oder einen Job. Zwei Szenarien (g1, h3) sind wegen des Testfehlers ungeprüft.

---

## 12. Befunde P0–P3

| ID | Schwere | Kurz | Status |
|---|---|---|---|
| – | P0/P1 | keine; P0-A sperrt jeden DASH-Plan und -Start | – |
| F-B3-1 | P2 | Rückdatierung der Epoche über seitengesteuertes `kadri-ls` bei verlorenem `loadstart` | offen, vorbestehend, Planvorgabe B3 verletzt |
| F-B3-2 | P2 | Uhrensprung rückwärts: monotone Kappung macht die neue Epoche identisch, alte Stücke binden, B2 blind | **neu durch P0-B** |
| F-B4-1 | P2 | Vom Helper ausgeschlossene Projektion (`uri-length`) indiziert | offen, Planvorgabe B4 verletzt |
| F-B4-3 | P2 | Darstellungen außerhalb des Helper-Plans liefern Treffer | offen, Planvorgabe B4 verletzt |
| F-B3-3 | P3 | gemischte Uhren ohne Bezugsprüfung | offen |
| F-B4-2 | P3 | Kollision: first wins statt Ablehnung | offen |
| F-B4-4 | P3 | Fenster für vom Helper abgelehnte MPDs; Handoff ungenau | offen |
| F-B2-1 | P3 | `scopeOk` fail-open | offen |
| F-B2-2 | P3 | Epochenidentität `at`/`by` blind (siehe F-B3-2) | offen |
| F-B2-3 | Info | Relais: Abbruch nur im Hauptfenster sichtbar | – |
| F-T-1 | P3 | Testlücken: OM2 nur durch Auditprüfer erkannt; OM3b von keinem Prüfer | offen |
| F-T-2 | P3 | 58/64 Testdateien Exit 0 bei FAIL | vorbestehend |
| F-T-3 | P3 | `test_dash_dl.py:161` Quoting-Fehler: Lauf bricht nach 1 von 9 Fällen ab (korrigierte Kopie 29/29 an beiden Ständen) | vorbestehend |
| F-T-4 | P3 | `s4a_dash_player_matrix.py:65`: `mk('g1')`/`mk('h3')` im Kommentar – zwei Matrixszenarien nie geprüft | vorbestehend; Handoff-Ursache ungenau |
| F-T-5 | Info | Matrix b1/b2/c2: Diagnose „Keine speicherbare Videodatei“ statt „DASH vermutet (verdeckt)“, fail-safe | vorbestehend, umgebungsabhängig |
| `test_dash_msg` | P3 | 20/23, dieselben drei Diagnosefälle an Basis und Endstand | vorbestehend (Altbefund) |
| F-B1-I | Info | Diagnose trennt falsches und richtiges Video nicht (beide „Netzfolge passt“) | P0-C-Thema |

**Restbefunde aus dem Vor-Audit (`fee02fc`).** `chrome/background.js` (SHA `de137bda…`), `src/125`, `src/170`, der Typproben-Teil von `src/040` und `channel/` sind unverändert. Die Befunde bestehen damit **unverändert** fort. Ich habe sie nicht neu gemessen, außer über die P0-A-Suiten der Regression.
- P2-1 TOCTOU Typprobe ↔ nativer Abruf
- P2-2 andere Brückenzwecke mit Cookies aus Drittkontext (vor Gate 2 zu schließen)
- P3-1 `isTrusted` als zweite Linie
- P3-2 `firstPartyContext` fail-open bei fehlenden Senderangaben
- P3-3 Drossel-Grenzfälle
- P3-4 `authFile` über die Vorgangsdauer
- P3-6 doppelte angemeldete Abrufe
- Funktionsverlust beim Wiederöffnen (10 Minuten)
- Netzlimit

P0-B berührt keinen dieser Pfade.

---

## 13. Gegenproben (Zusammenfassung)

| Gegenprobe | Ergebnis |
|---|---|
| B1-E2E an `14891f1` (vor dem Fix) | 22/32, Angebot sichtbar: Prüfer sensitiv |
| B2-Probe an `f6a0d75` | 19/26 (Struktur fehlt): Prüfer sensitiv |
| B3-Probe an `f6a0d75` | Fälle 1/2 FAIL an der Basis, OK am Endstand; Fall 7 OK an der Basis, FAIL am Endstand |
| B4-Probe an basex | 40/81 (ohne Fenster): Prüfer sensitiv |
| MSE-Positivkontrollen | B3 Fall 3 bound mit dekodierten blauen Bildern; B1 pos „Netzfolge passt“ mit blauen Bildern |
| Eigene Mutationen | 7/8 erkannt; Kontrolle unmutiert |

---

## 14. Nicht geprüft (kein PASS)

- Android, Samsung Internet, Vivaldi, Firefox, Safari: nicht ausgeführt.
- Echte Fremdseiten und CDNs: nur lokale Fixtures (Netz-Namespace ohne Außenverbindung).
- Produktfassung mit DASH-Helper-Ende-zu-Ende: unter P0-A nicht erreichbar; nur die Sperre ist geprüft.
- Helper-Seite über die Planexpansion hinaus (Download, Mux): außerhalb P0-B.
- Restbefunde des Vor-Audits: nicht neu gemessen (Code unverändert).
- B3-Fälle 6–8 im Betrieb der vollständigen Erweiterung: `x_b3_epoch.py` bettet die echten Quelltexte `src/060` (Epoche) und `src/038` (`dashBindDecision`) in die Seite ein. MediaSource, `loadstart`/`emptied` und Resource Timing sind echt. Fall 6 überträgt sich auf die Erweiterung: Kadri hört auf `document` im Capture (`src/060:309`), ein `window`-Capture-Listener der Seite läuft davor, und `kadri-ls` ist ein CustomEvent, das jede Seite auslösen kann (`src/060:315–319`). Die Fälle 7 und 8 verschieben `Date.now` der Prüfwelt; ein Uhrensprung des Systems (NTP) wurde nicht ausgelöst. Keiner der drei Fälle ist zusätzlich als E2E in der gebauten Erweiterung gelaufen.

---

## 15. Vorschläge (nicht umgesetzt)

1. **Epochenidentität:** Je Element eine monotone Laufnummer statt `at`/`by`. Bei Zeitsprung oder verlorenem Ereignis gilt die Epoche als „unsicher“ und liefert 0 positive Treffer (F-B3-2, F-B2-2).
2. **`kadri-ls` nur als Diagnose:** Ohne eigenes `loadstart` bleibt der Start „unbekannt“, wie bei `start-unknown` (F-B3-1).
3. **Eine gemeinsame Zeitachse:** Grenze und Anfragebeginn beide aus `performance.timeOrigin + performance.now()` bzw. Resource Timing. `Date.now` nur für Lebensdauern (F-B3-3).
4. **Plan als einzige Quelle:** Fenster nur für Darstellungen und Projektionen, die die Helper-Expansion tatsächlich plant. Ausschlüsse wie `uri-length`, Kollision, Live und mehrere Perioden ergeben „nicht prüfbar“ (F-B4-1/2/3/4). Am besten erzeugt dieselbe gemeinsame Referenz (Helper-Vektoren) die Fenster.
5. **`scopeOk` fail-closed** (F-B2-1).
6. **Tests:** `dash_fresh_check.js` um „Ablauf abgebrochen bei offener Auswahl“ ergänzen (OM2), Diagnosegrenze `st <= from` abdecken (OM3b), allen Dateien `sys.exit(exit_code())` geben (F-T-2), `test_dash_dl.py:161` korrigieren (F-T-3), `mk('g1')`/`mk('h3')` aus dem Kommentar lösen (F-T-4), `test_dash_msg` klären.
7. Vor Gate 2 bleibt P2-2 aus dem Vor-Audit zu schließen.

---

## 16. Reproduktion

Prüfer: `docs/handoffs/audit-p0b-dash-evidence/` (Liste und SHA-256 in `SHA256SUMS`, Aufrufe in `README.md`). Verweise `logs/…` in diesem Bericht beziehen sich auf das Arbeitsverzeichnis des Audits. Die maßgeblichen Zeilen (OK/FAIL/INFO/ERGEBNIS), Regressionsübersichten, Mutationsauswertungen und alle Mutationsdiffs liegen unter `docs/handoffs/audit-p0b-dash-evidence/ergebnisse/`.
