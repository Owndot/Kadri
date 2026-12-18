# Kadri · H2-C R1 – Sitzungsmodus stabil halten und Sprungtest korrigieren

| | |
|---|---|
| Branch | `fix/h2c-session-continuity` (lokal, nicht veröffentlicht) |
| Basis | `06e486fa1503f1ab9b8f3df32ad0e24ef71c9584` (`dev/h2c-controlled-mp4`, veröffentlicht) |
| Audit | `audit/h2c-controlled-mp4-review` @ `772cdce5717e5ab69c273c332c63ff92ce01715b`. Direktes Kind von `06e486f`, ändert nur `docs/` (10 Dateien, 0 außerhalb). Die Prüfer liefen unverändert aus einem getrennten Arbeitsbaum. Der Audit-Commit ist **nicht** in der Produktgeschichte (`git merge-base --is-ancestor` → nein). |
| Produktänderung | `src/127-player-mp4.js`, `src/170-player-laden.js`, `src/280-diagnose.js` (nur Diagnosetext). `src/040` (Typprobe) ist unverändert. `background.js` ist byte-gleich. |
| Build | Kadri 1.12.18. `dist/chrome/content.js` sha256 `c6724dce567c46eae9f372405696eb611f776c0b97ad1afd2030a0f6e3055672`; `dist/chrome/background.js` sha256 `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` (wie Basis) |

Commits, jeweils einzeln nachvollziehbar:

| SHA | Inhalt |
|---|---|
| `2573087060a65462ac54b3e05c6fddc0fc1925af` | Sitzungsmodus der kontrollierten MP4 an die Auswahl gebunden. Enthält src/127, Diagnose und Modell S1–S8. |
| `6db17c9e4daa3c1f9d5d034ac4f6ed4d729e0ae6` | Eine anonym erreichte Endadresse bleibt im Öffnungsvorgang anonym. Enthält src/127 (`anonOnly`/`onMode`), src/170 und Modell S9. |
| `e364c863394b6063b8c50c24235cf4abe97f4c39` | Sprungprüfung mit unabhängigem Soll und Bildmessung (`h2c_media.py`, `h2c_ui.py`, `test_h2c_mp4_ext.py`) |
| `fce7867c22e8e19cdcc974bd3cf25a3d9883a8f0` | Neuer Produktprüfer Sitzungsmodus `tests/test_h2c_session_ext.py` (Gast- und Sitzungsfassung, rot und blau) |
| Kind-Commit | dieser Bericht, die Belege und `werkzeuge/mut_r1.py`. Die volle SHA steht in der Übergabe. |

## 1. Befund (rot, Basis `06e486f`)

Kadri wählte die Anmeldedaten **je Abruf aus dem Ziel** (`same-origin`, falls das Ziel dieselbe Origin hat). Daraus folgte: Eine Auswahl, die anonym bei B begann und per Weiterleitung auf W landete, lief nach dem ersten Abruf **mit der Sitzung von W** weiter. Die festgehaltene Endadresse wurde für Folgeabrufe, Wiederholungen und Sprünge wiederverwendet.

- **Audit-Prüfer, unverändert** (`produkt.py guest identity cross return`): 19/23.
  - `identity`: Bild **blau** (Sitzungsfassung), 14 Kadri-Abrufe mit Cookie.
  - `cross`: 17 Abrufe mit Cookie.
  - `return`: 17 Abrufe mit Cookie.
- **Eigener Prüfer** `test_h2c_session_ext.py` an der Basis: 33/54.
  - Blau mit Cookie: R-identity, R-probe, R-return, R-port, R-wbw, R-retry, C-switch (Schritt 2) und R-fallback.
  - R-etag bricht nach zwei angemeldeten 200 ab.
  - Kette in R-identity: `B:film.mp4 probe - 206 | B:film.mp4 ctl - 302 | W:end.mp4 ctl - 206 | W:end.mp4 ctl C 206 ×36` (C = Cookie gesendet).
- **Neues Modell gegen die Basis-Quellen:** 89/96. FAIL bei S1, S2, S3, S5, S7, S8 und S9. S3 scheitert nur am fehlenden Diagnosefeld.

## 2. Korrektur

Die Regel lautet: Eine anonym begonnene Auswahl bleibt über ihre ganze Lebensdauer anonym. Die Anmeldung für eine direkt gewählte Quelle derselben Origin bleibt erhalten.

1. **Obergrenze aus der Auswahl:** `sess = m4sameOrigin(Auswahl) && !anonOnly`. Eine anonyme Auswahl kann nie eine Sitzung erhalten.
2. **Modus nach der ersten Antwort festlegen** (`m4credAfter`). `same-origin` bleibt nur, wenn alle drei Bedingungen gelten:
   - Die Auswahl durfte die Sitzung nutzen.
   - Die Endadresse hat dieselbe Origin; eine andere Port-Nummer zählt als andere Origin, auch bei gleicher Site.
   - Die Antwort hat den Typ `basic`, oder es gab keine Weiterleitung und der Typ ist unbekannt.

   Eine Kette über eine fremde Origin (W → B → W) liefert `cors`, und der Modus sinkt auf `omit`. Der Modus gilt danach für den ganzen Controller und kann nur sinken.
3. **Je Abruf zusätzlich das Ziel prüfen** (`m4credFor`). Das ist eine Absicherung in der Tiefe, siehe R-M6.
4. **If-Range getrennt von den Anmeldedaten:** Kadri sendet If-Range nur bei Folgeabrufen an dieselbe Origin mit starkem ETag, unabhängig vom Sitzungsmodus. Die Bereichs- und Versionsprüfungen sind unverändert.
5. **Wiederverwendung und automatischer Quellenwechsel** (src/170):
   - Der Controller meldet die Endadresse und den Modus **vor** der Statusprüfung der ersten Antwort (`onMode`). So zählt auch eine abgelehnte anonyme Antwort.
   - Anonym erreichte Endadressen derselben Origin werden je Öffnungsvorgang vermerkt (`anonFinals`, höchstens 64).
   - Wird später eine solche Adresse Kandidat, startet sie mit `anonOnly`. Die angemeldete Typprobe wird übersprungen, denn sie hätte das Cookie gesendet.
6. **Ablehnung:** Antwortet die anonyme Fassung mit 401 oder 403, lehnt Kadri ab, bevor ein angemeldeter Abruf stattfindet. Es gibt keinen zweiten Versuch mit Sitzung. Der Grund ist sichtbar.
7. **Keine Ausweitung:**
   - keine neuen Sitzungsrechte oder CORS-Freigaben;
   - kein nativer Rückfall und kein neuer Abrufweg;
   - keine Änderung an Berechtigungen, Helper, Signierung oder Wire-Protokoll.
8. **Typprobe in src/040:** unverändert. Nach einem fremden Sprung sendet `fetch` kein Cookie mehr; R-probe belegt das. Für Wiederverwendung umgeht `anonOnly` die Probe (siehe 5).
9. **Diagnose:** Die Zeile „MP4 kontrolliert“ nennt zusätzlich `anonym` oder `sitzung`.

## 3. Grün (Produktbau, reguläres Chromium, je eigenes Loopback-Netz)

### 3.1 Audit-Prüfer, unverändert

| Lauf | Basis `06e486f` | Neu |
|---|---|---|
| `produkt.py guest identity cross return` | 19/23 | 23/23 (guest und identity **rot**) |
| `produkt.py guest identity cross return slow av1 switch` | – | 41/41 |
| `produkt.py fast mix late reject hidden cors away` | – | 44/44 |
| `produkt.py appW appF appB save preview` | – | 33/33 |
| `netz.py` Achse (K1, N3, N3b, N4, N6, N7, K7, V) · HLS (K1, N3b, H) | – | 8/8 · 4/4 |
| `gleichlauf.py` | – | 6/6 |

### 3.2 Eigener Sitzungsprüfer `test_h2c_session_ext.py`: Basis 33/54 → neu 54/54

**Aufbau der Testumgebung:**
- Hosts: W `www.kadri-a.test:8791`, W2 `:8792`, F `cdn.kadri-a.test:8791` (gleiche Site, andere Origin) und B `www.kadri-b.test:8791`.
- Ein Testcookie gilt für alle Hosts. `end.mp4` ist mit Cookie **blau**, ohne Cookie **rot**; beide Dateien sind gleich groß.
- Weiterleitungen werden nur für Kadri-Abrufe ausgelöst.
- Seitenabrufe sind markiert und werden getrennt gezählt.
- Protokolliert werden nur Flags, keine Cookie-Werte.

**Ablauf je Fall:** Farbe beim Start messen, dann zwei Sprünge an ungepufferte Stellen (§4), dann die Kette.

| Fall | Erwartet | Start / vor / zurück | Kadri-Abrufe / davon mit Cookie | Kette (gekürzt) |
|---|---|---|---|---|
| R-identity (B → W) | rot | rot/rot/rot | 39 / 0 | `B probe - · B ctl - 302 · W:end ctl - 206 ×37` |
| R-probe (Weiterleitung schon bei der Probe) | rot | rot/rot/rot | 40 / 0 | `B probe - 302 · W:end probe - · B ctl - 302 · W:end ctl - ×37` |
| R-guest (ohne Sitzung) | rot | rot/rot/rot | 39 / 0 | wie R-identity |
| R-etag (starker ETag, If-Range) | rot | rot/rot/rot | 39 / 0 | wie R-identity |
| R-return (F → W, gleiche Site) | rot | rot/rot/rot | 39 / 0 | `F ctl - 302 · W:end ctl - ×37` |
| R-port (W2 → W) · R-portdirect (W2 direkt) | rot · rot | rot | 39 / 0 · 38 / 0 | anderer Port = andere Origin |
| R-wbw (W → B → W) | rot | rot/rot/rot | 41 / 2 | `W:a probe C · W:a ctl C 302 · B ctl - 302 · W:end ctl - ×38` |
| R-retry (503 beim 4. Abruf) | rot | rot/rot/rot | 40 / 0 | Wiederholung bleibt anonym |
| R-deny (anonym 401) | Ablehnung | – | 3 / 0 | 401 nach 0,27 s, Hinweis nach ≈0,6 s: „Zugriff abgelehnt (HTTP 401)“. Danach kein Kadri-Abruf. |
| R-fallback (Quellenwechsel auf die anonym erreichte Endadresse) | Ablehnung | – | 4 / 0 | `… W:end ctl - 401 ×2`: keine Typprobe, kein Cookie |
| C-direct (W direkt gewählt) | **blau** | blau/blau/blau | 39 / 39 | Sitzung erhalten |
| C-ww (W → W) | blau | blau | 40 / 40 | Kette in derselben Origin |
| C-guest · C-cors (F direkt, CORS) | rot · rot | rot | 39 / 0 · 38 / 0 | |
| C-wb (W → B) | rot | rot | 39 / 2 | Cookie nur an W:a |
| C-switch (Schritte 0/1/2 im selben Dokument) | rot / blau / rot | rot / blau / rot | 0 / 39 / 0 | Wechsel direkt ↔ weitergeleitet zur selben Endadresse |

Die zwei Cookie-Abrufe in R-wbw und C-wb sind die direkt gewählte Adresse W:a (Probe und erster Abruf). Sie sind erlaubt: Die Auswahl ist W, und erst die Antwort führt weg. Alle Folgeabrufe sind anonym.

### 3.3 Modell und weitere Prüfungen

| Prüfung | Ergebnis |
|---|---|
| Modell `h2c_mp4_ctl_check.js` | 96/96 neu; gegen die Basis-Quellen 89/96 (§1) |
| Hauptplayer `test_h2c_mp4_ext.py` (Produktbau) | 33/33, mit der neuen Sprungprüfung |
| Fehlerfälle `test_h2c_guard_ext.py` | 39/39 |
| Kein nativer Abruf `test_h2c_no_native_ext.py` | 15/15 |
| Node-Modelle | 44/44 mit Exit 0 |
| Drossel | `h2n_throttle_store_check.js` 41/41; `drossel.js` meldet „zugelassen: false“ |

## 4. Sprungtest (Auftrag §2)

**Bisheriger Prüfer:**
- Er leitete das Soll aus derselben Position ab, auf die geklickt wurde, und prüfte nur `currentTime`. Damit war die Prüfung zirkulär.
- Die Audit-Gegenmutation (Sprung landet 6 s zu früh) blieb deshalb unentdeckt. Ursache war der schwache Prüfer, nicht der Player.

**Neuer Prüfer** (`tests/h2c_ui.py: seek_plan`/`seek_check`):
- **Soll vor der Aktion:** Klickpunkt `x = round(L + 7 + frac·w)` mit nutzbarer Breite `w = Breite − 14`, wie `geom()` in src/220. Das Soll ist `(x − L − 7)/w × Dauer`; die Dauer misst `ffprobe` unabhängig.
- **Ist:** Gemessen wird das erste **gezeigte** Bild nach `seeked` (über `requestVideoFrameCallback`).
  - Bei G1 ist das eine Zeitmarke im Bild: eine 16-Bit-Bildnummer als Blockstreifen, in den 3000 Bildern ohne Lesefehler dekodiert.
  - Sonst ist es die Präsentationszeit des gezeigten Bilds.
- **Ziele und Urteil:**
  - Je Fall gibt es zwei Ziele: eines vor (frac .9 … .6) und eines zurück (.05 … .3). Beide müssen vorher ungepuffert sein, das wird geprüft.
  - Toleranz: 0,5 s plus ein Bild.
  - Urteile:
    - **FAIL**: Das gezeigte Bild liegt außerhalb der Toleranz um das Soll.
    - **INVALID**: Es gibt kein Bild, keine lesbare Marke, oder das Ziel war vorher gepuffert. INVALID wertet also den Prüfer, nicht den Player.

**Ergebnis neu:** G1 vor: Soll 107,907 s, Ist 107,92 s (Zeitmarke). G1 zurück: Soll 6,047 s, Ist 6,08 s. Die kleinen Dateien lagen bei Soll 35,97 → Ist 36,0 und Soll 2,02 → Ist 2,04. Die Basis trifft die Ziele ebenso (Sitzungsprüfer an `06e486f`).

**Gegenmutation S-M1** (`to = clamp(to - 6, …)` in src/220): beide Richtungen liefern ein benanntes FAIL.
- Eigener Prüfer:
  - G1 „Sprung vor … Soll 107.91 s (Ist 101.92, Zeitmarke)“;
  - G1 „Sprung zurück … Soll 6.05 s (Ist 0.08, Zeitmarke)“;
  - C-direct „gezeigtes Bild bei 56.36 s statt Soll 62.33 s“.
- Audit-Bildprüfung `produkt.py fast` gegen denselben mutierten Produktbau: 12/14 mit zweimal „FAIL fast frame“ (Bild 87,6 s statt 93,5 s; 9,84 s statt 15,8 s). Ohne Mutation 44/44.

**Kriterium für G1 „ohne vollständiges Laden“:** Mit zwei weiten Sprüngen ist es jetzt die **Vereinigung der angefragten Bytebereiche** unter 50 %, statt der gesendeten Summe.
- Neu: 20,9 von 45,5 MB (46 %). Gesendet wurden insgesamt 30,7 MB, ausgewiesen.
- Der Abstand zur Grenze ist knapp. Unter S-M1 (zusätzliche Bereiche) lag der Wert bei 51 %, also FAIL.

## 5. Gegenmutationen (`werkzeuge/mut_r1.py`, Lauf 2, Produktbau)

| Mutation | Erwartet | Ergebnis (benannter Prüfer) |
|---|---|---|
| R-M1 Korrektur zurückgesetzt (Anmeldedaten je Ziel, Stand 06e486f) | erkennen | ERKANNT: Sitzung 5/9 (R-identity blau), Modell 90/96 |
| R-M2 Antworttyp ignoriert | erkennen | ERKANNT: R-wbw blau, Modell S2 |
| R-M3 Modus nach erster Antwort nicht festgelegt | erkennen | ERKANNT: R-wbw, Modell S2 |
| R-M4 If-Range an Sitzung gekoppelt | erkennen | ERKANNT: Modell S1b |
| R-M5 `credentials: 'include'` | erkennen | ERKANNT: Sitzung 0/6, Modell 85/96 |
| R-M6 Ziel nicht zusätzlich geprüft | äquivalent | nicht erkannt, wie erwartet (redundante Absicherung) |
| R-M7 `anonOnly` entfernt | erkennen | ERKANNT: R-fallback |
| R-M8 Typprobe für anonyme Endadresse nicht übersprungen | erkennen | ERKANNT: R-fallback |
| R-M9 Endadresse erst nach gültiger 206 gemeldet | erkennen | ERKANNT: R-fallback, Modell S9 |
| S-M1 Sprung 6 s zu früh (Audit) | erkennen | ERKANNT: G1 und C-direct, siehe §4 |

`mutation-lauf1-historisch.txt` war ein Zwischenlauf, während der Baum noch geändert wurde. Er gilt nicht als Nachweis.

## 6. Regression (risikobasiert, Testbau)

**Auswahl:** 18 Prüfer zu Anmeldedaten, Weiterleitung, Typprobe, Diagnose, Datenschutz, MP4 und Gleichlauf. Vergleichsbasis ist der Endlauf von `a6a60b3` (`regression/vergleich-basis-…`). Alle Ergebnisse sind gleich:

- **Vollständig bestanden:**
  - cookie_context 130/130;
  - download_contract 19/19;
  - redirect_boundary 300/300;
  - redirect_ui 15/15, dazu 5 INVALID wie zuvor;
  - nocors 2/2;
  - redirect_provenance 20/20;
  - capture_fallback 14/14;
  - player_classification 8/8;
  - source_type 26/26;
  - h2b_mp4_function 8/8;
  - diag_privacy 49/49;
  - diag_prod 13/13;
  - h2c_mp4_privacy 6/6;
  - h2c_av_sync 6/6.
- **Bekannte FAILs, Liste unverändert:** auth_prod 4/6 und auth_nogo 13/19. Die Basis hatte bei auth_nogo zusätzlich ein INVALID (Knopf nicht erreicht).
- **Alte Testbau-Prüfer:** `test_mp4.py` und `test_metadata_seek.py` brechen wie zuvor mit Exit 1 ab.

**Übernommen, nicht neu gemessen:**
- Drossel-, H3- und N6/N7-Nachweise: ihre Pfade sind unverändert, `background.js` ist byte-gleich. Die Drossel wurde zusätzlich stichprobenhaft bestätigt (§3.3), N6/N7 über `netz.py` (§3.1).
- Die Audit-Bilanz über 85 Prüfer (64 Exit 0 / 19 Exit 1 / 2 Exit 2) gilt als **historischer Vergleich** am Stand `06e486f`. Sie wurde hier nicht neu erhoben. Neu gemessen ist genau das, was in §3, §5 und §6 steht.

## 7. Berichtigung Entwicklerbericht H2-C §1.3 (Fall `mix`)

Die Aussage „gleich große, ausgetauschte Datei … führt zu einem Dekoderfehler und damit zur Ablehnung“ ist **nicht allgemein richtig**.

- Bei strukturgleicher Kodierung passen Index und Probengrößen zur ausgetauschten Datei. Sie dekodiert dann sauber und zeigt den anderen Inhalt.
- Das zeigt der Audit-Fall `mix`: Nach dem Sprung ist das Bild blau statt rot, ohne Ablehnung.
- Ohne starke Validatoren garantiert Kadri deshalb nur die **Strukturbindung**: dieselbe Endadresse, Gesamtgröße, derselbe Typ und Index, kein anderer Container und keine Liste. Die **Versionsidentität** ist dann nicht garantiert.
- R1 betrifft **Sitzungsstabilität** (wessen Rechte gelten). Das ist eine eigene Frage, unabhängig von der Versionsidentität (welche Datei geliefert wird).
- Starke ETags sind nicht verpflichtend, und es gibt keine zusätzliche Einschränkung. Ob ohne Validatoren eine Versionsbindung verlangt wird, ist eine gesonderte Produktentscheidung.
- Der Kommentar im Kopf von src/127 ist entsprechend angepasst.

## 8. Verbleibende Einschränkungen

- **R-M6** ist äquivalent. Die zusätzliche Zielprüfung wirkt erst, wenn die Bindung an die Endadresse (`redirect: 'error'`) einmal entfiele. Sie bleibt als Tiefenabsicherung.
- **`anonFinals` gilt je Öffnungsvorgang** und wird nicht gespeichert. Eine spätere, **direkte** Auswahl derselben Adresse nutzt wieder die Sitzung. Das ist gewollt.
- **Qualitätsmenü:** Wählt der Nutzer im selben Öffnungsvorgang eine Adresse, die zuvor anonym erreicht wurde, bleibt sie anonym. Das ist strenger als nötig, betrifft nur diesen Fall und ist nicht gesondert entschieden.
- **Versionsidentität ohne starke Validatoren:** siehe §7.
- **G1-Abdeckung:** 46 % bei einer Grenze von 50 %, also knapp. Sie hängt von den Sprungzielen ab.
- **Seitenoriginal:** Im Zwischenlauf (Lauf 1, S-M1/G1) lud das Seitenoriginal im Fenster der ersten Öffnung einmal selbst Daten (8,9 MB, `Sec-Fetch-Dest: video`). Kadris Element blieb dabei ohne Netzabruf. Dieses Verhalten der Testseite ist hier nur festgehalten.
- **Ältere Grenzen bleiben gültig:** AV1 und Codecs nach dem Chromium-Build, Firefox, Vorschau, Helper-Direktdownload und Plattformwege (Bericht H2-C §10, §13).

## 9. Wiederholung (Astra)

Aus der Wurzel des Branches. `loopback_test` ist die Loopback-Hülle aus dem Audit-README. `$A` ist das Audit-Verzeichnis eines getrennten Arbeitsbaums auf `772cdce`. `$M` ist ein Medienordner mit `red.mp4`, `blue.mp4`, `av1.mp4` und `h2c_media.large()`, nach dem Rezept im Audit-README.

```bash
node tools/build.js --test && rm -rf dist/test-firefox
sha256sum dist/chrome/content.js                                    # c6724dce…5672
node tests/h2c_mp4_ctl_check.js                                     # 96/96
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2c_session_ext.py)   # 54/54 + TABELLE
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2c_mp4_ext.py)       # 33/33 (Sprünge Soll/Ist)
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2c_guard_ext.py)     # 39/39
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2c_no_native_ext.py) # 15/15
# Audit-Prüfer unverändert, aus der Wurzel des Audit-Arbeitsbaums:
(cd <audit-wt> && loopback_test env KADRI_EXT=<repo>/dist/chrome TMPDIR=$M PYTHONPATH=tests python3 -u "$A/produkt.py" guest identity cross return)  # 23/23
NS_WRAP=<loopback-huelle.sh> python3 docs/handoffs/h2c-r1-session-continuity/werkzeuge/mut_r1.py  # 9 ERKANNT, R-M6 äquivalent
```

**Rot nachstellen:**
- `git worktree add <dir> 06e486fa && (cd <dir> && node tools/build.js --test)`.
- Danach dieselben Prüfer mit `KADRI_EXT=<dir>/dist/chrome` laufen lassen. Erwartet: Sitzungsprüfer 33/54, Audit 19/23.
- Gezielter Rückbau: `mut_r1.py R-M1`.

**Belege:** `docs/handoffs/h2c-r1-session-continuity/ergebnisse/`, bereinigt.
- Die Pfade sind durch `<repo>`, `<scratch>`, `<pruefer>`, `<audit>`, `<tmp>` und `<home>` ersetzt.
- Es gibt keine Cookie-Werte, Tokens oder persönlichen Daten.
- „Token“-Treffer in `test_h2c_mp4_privacy_ext.txt` sind synthetische Kanarienwerte.

## 10. Empfehlung

Gezielte, unabhängige Nachabnahme von R1 und dem Sprungtest:

- die Audit-Fälle `guest identity cross return` und `fast`;
- der Sitzungsprüfer an Basis und neuem Stand;
- die Mutationen R-M1, R-M7 und S-M1.

Kein Push ohne gesonderte Freigabe, kein PR, kein Merge, kein Release, keine Selbstfreigabe. Offen zur gesonderten Entscheidung: Versionsbindung ohne Validatoren (§7) und Qualitätsmenü (§8).
