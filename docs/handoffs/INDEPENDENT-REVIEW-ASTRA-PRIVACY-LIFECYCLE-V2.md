# Unabhängige Übernahmeprüfung – Astras Datenschutz-/Lifecycle-Paket v2

**Geprüft:** `dev/privacy-lifecycle-v2` @ `4794dced666567a5ed759a49b6b04b433e13542e` gegen v1 `5ed0583`. Grundlage ist das v1-Audit [`75c29bf`](https://github.com/Owndot/Kadri/blob/75c29bf980ea896d2a504c260694258d128c535e/docs/handoffs/INDEPENDENT-REVIEW-ASTRA-PRIVACY-LIFECYCLE.md).
**Prüfdatum:** 2026-12-16.
**Vorgehen:** risikobasiert, nur die Änderungen von v1 zu v2.
**Nachweise:** [`audit-astra-privacy-lifecycle-v2-review/`](audit-astra-privacy-lifecycle-v2-review/README.md).

## Entscheidung: **INTEGRATION READY (Desktop-Chromium, geprüftes Paket)**

- **Was v2 schließt:** F-01, F-02, F-05 und F-06 sowie die prüfbaren Teile von F-03, F-04, F-07, F-09, F-10 und F-12, nachweislich und ohne neue sicherheitsrelevante Regression.
- **Gemessene Unterscheidung:** Jeder Prüfer wurde in gleicher Umgebung gegen v1 und v2 gelaufen. Die v1-Defekte werden erkannt, v2 besteht.
- **Was die Entscheidung bedeutet:** Das Paket ist ein Übernahmekandidat für einen **isolierten späteren Integrationsbranch**. Es ist keine Produkt- und keine H1-Freigabe.
- **H1 bleibt NO-GO** gemäß `eb50d21`. P0-A/P0-B, gesperrte Plattformen und Gates 2–4 bleiben unverändert.
- **Offen bis zum Integrationsmeilenstein:**
  - R-1 (Funktionsverlust beim Kopieren ohne Clipboard-API) bewusst entscheiden.
  - Vollregression, Playermatrix, echter Firefox und Android-Gerät.

## Identität

| Gegenstand | Befund |
|---|---|
| Commits | `8421dd2`, `4fb898d`, `e55764f` und `4794dce`, direkt auf `5ed0583`; 0 Commits hinter v1; Baum `2ec343f6…` |
| Umfang | 14 Pfade, +556/−71, wie angekündigt |
| Unverändert | `chrome/`, `firefox/`, `channel/`, `vendor/`, `.github/`, `package.json`, `tools/build.js`, `tools/artifact-guard.js`. In `dist/` sind Manifeste, `background.js` und `rules.json` bytegleich zu v1; nur `content.js` unterscheidet sich (Chrome, Firefox, Test). |
| Helper | Pin `6e553fc` unverändert. Harness-Hashes `c6b63848…` und `ed0152c1…` wie im v1-Audit. |
| Build | Zwei Builds sind in `dist/chrome`, `dist/firefox` und `dist/test` bytegleich. Nur die ZIP-Container tragen Zeitstempel; ihr Inhalt ist gleich. |

## Abnahmekriterien

### 1. F-01/F-06 Zwischenablage – **erfüllt**

**Mechanik:** In `src/090` gibt es eine dokumentlokale Sperre (`clipboardBusy`, `diagSession`) für Dialog, Langdruck, Frame-Relay und Links. Für Links gibt es kein Ersatzfeld und kein `execCommand` mehr.

Der eigene Prüfer `own_v2_checks.py` steuert die Browserantworten über eine Warteschlange und prüft danach den **echten** Inhalt der Zwischenablage. Astras Prüfstand prüft nur Reihenfolge und Status.

| Fall | v2 | v1 |
|---|---|---|
| OWN-C3 nachgestellt (Vollkopie hängt, dann anonym), C1a–c | Folgewunsch wartet sichtbar und ohne Erfolgsanzeige, beide Knöpfe gesperrt. Erst nach der Bestätigung kommt genau eine anonyme Kopie. Endzustand: Zwischenablage = Feld = anonym, Status passend. | FAIL |
| Gegenrichtung (anonym hängt, echter Klick auf Voll), C2a–c | Vollknopf gesperrt, keine spätere Vollkopie. Ein erneuter echter Klick nach Abschluss kopiert die Vollfassung (Positivkontrolle). | FAIL |
| Verzögerte Ablehnung, C3 | Manueller Weg mit markiertem Text, kein Erfolg, Zwischenablage unverändert | FAIL |
| Anonyme Folgekopie abgelehnt (fehlende Aktivierung), C4 | Ehrliche Warnung „In der Zwischenablage kann noch die Vollfassung stehen“, Text markiert; die Vollfassung steht tatsächlich dort | FAIL |
| Schließen bzw. Escape während laufender Kopie, Wiederöffnen, C5/C6 | Hinweis „läuft“. Ein fremder Abschluss meldet nur „Vorheriger Kopiervorgang beendet“. Keine Folgekopie, und eine danach gewählte anonyme Kopie wird korrekt bestätigt. | FAIL |
| Auswahl wird während einer Vormerkung ungültig (Navigation), C7 | Vormerkung verworfen, kein Nachschreiben, kein Erfolg | FAIL |
| Langdruck während laufender Kopie, danach normal, L2/L3 | Blockiert mit Hinweis; danach echte anonyme Kopie, Erfolg erst nach Bestätigung | FAIL |
| Linkkopie über „Teilen …“ (sicherer Kontext), K1 | Link in der Zwischenablage, Erfolgshinweis | OK |
| Schnelle echte Klicks in beide Richtungen, R | Status beschreibt jeweils den tatsächlichen Inhalt | OK |
| Frame-Relay (`test_frame_ui` 61/61 einschließlich Langdruck und Relay) | grün | grün |

**Funktionsverlust** (Kriterium 1, ausdrücklich geprüft):
- **Diagnose offen oder Kopie läuft:** Alle Kurzbefehle melden „Kopieren blockiert …“. Der Langdruckknopf im Hauptfenster liegt bei offenem Dialog ohnehin unter diesem (Treffertest „verdeckt“).
- **Keine Clipboard-API** (unsicherer HTTP-Kontext, synthetisch `diag.test`): Langdruck und Linkkopie melden ehrlich „Kopieren nicht möglich“, ohne Seitenfeld (H1/H2). v1 kopierte dort **erfolgreich** über zwei kurzzeitige Seitenfelder.
- Daraus folgt **R-1**.

Die Koordination ist dokumentlokal und bleibt es: Ein übergebener Auftrag kann noch abschließen, und dann steht die zuvor ausdrücklich gewählte Vollfassung in der Zwischenablage (C5/C7). Die Oberfläche behauptet in diesem Fall keinen späteren Erfolg. Weiter gehende Garantien gibt v2 nicht und verspricht sie auch nicht.

### 2. F-02 Lifecycle – **erfüllt**

**Verwerfen des Berichts:**
- SPA-Wechsel (früher OWN-F1), Zurück per `popstate`, Fragment und Medienwechsel verwerfen den Bericht nach 0,02–0,03 s, mit dem Hinweis „gewechselt“.
- Ein neuer Klick zeigt den neuen Pfad (OWN-F2).
- Ein abgetrenntes Video wird verworfen (0,31–0,34 s); danach wird die Vollfassung fehlerfrei ohne das Element erstellt.
- Entfernt die Seite das Kadri-Element, wird der Dialog geräumt und lässt sich wieder öffnen.
- Beim Wiederöffnen ist das alte Feld getrennt und leer.

**Echter BFCache:** je 3/3 in Produkt- und Testfassung (`pageshow.persisted`), altes Feld getrennt und leer.

**Netz:** Öffnen, Vollkopie und anonyme Kopie lösen je 0 HTTP-Anfragen aus.

**400-ms-Takt:**
- `check()` läuft nur bei offener Sitzung im bestehenden `tick`. Es vergleicht gespeicherte Referenzen, ohne `resolve` und ohne DOM-Scan; einen neuen Timer gibt es nicht.
- Ohne Navigation API (nachgestellt) erkennt der Takt `pushState`/`replaceState` nach 0,12–0,19 s.
- Vor einer vorgemerkten Kopie ruft `finished()` erneut `check()` auf (C7 belegt das).

Das ist angemessen; eine Ausweitung des Pollings ist nicht nötig.

**Player** (Testbuild): Der Schließen-Knopf ist bei offenem Dialog per echtem Tipp erreichbar (vorher verdeckt). Der Abbau räumt den Dialog auch während einer laufenden Kopie, ohne Folgekopie und ohne fremden Erfolg. `openBrowserPlayer` schließt eine offene Diagnose.

**Beobachtung:** Schon eine geänderte Videoanzahl verwirft den Bericht (R-2).

### 3. F-04 Nachweisqualität – **erfüllt**

| Prüfer (Stand v2) | Basis `8108afd` | v1 | v2 |
|---|---|---|---|
| `test_diag_prod_ext.py` | 5/8 | 6/8 | **8/8** |
| `test_diag_privacy.py` | 7 FAIL, dann Abbruch | 4 FAIL, dann Abbruch des Prüfstands | **37/37** |
| `diag_privacy_check.js` | nicht anwendbar | FAIL | PASS |
| `own_v2_checks.py` (eigen) Produkt/Test | – | 13/37 bzw. 15/42 | **37/37 bzw. 42/42** |
| v1-Auditprüfer `own_diag_checks.py`, unverändert | – | 22/24 (v1-Audit) | 24/24 + G1 nicht ausführbar; Test 28/28 + G1 |
| `own_bfcache_check.py` Produkt/Test | – | 3/3 (v1-Audit) | 3/3 bzw. 3/3 |

- **Geänderte Erwartungen:** Den Produktvertrag bei schnellen Klicks („Vollknopf während einer Kopie gesperrt“) bilden Astras Tests mit Positivkontrolle ab: Ein erneuter echter Klick startet die Vollkopie. Mein Prüfer zeigt zusätzlich, dass der Status immer zum echten Inhalt passt.
- **Wartepunkte:** Die 850 ms im Produkttest entsprechen zwei Takten. `wait_until="commit"` beim BFCache verdeckt nichts.
- **Astras 25/25 und 29/29:** Diese Zahlen beruhen auf einem angepassten Wartepunkt. Ich habe den Prüfer unverändert gelassen und G1 über den echten BFCache-Prüfer belegt.
- **Restlücke:** `pagehide` prüft Astras Repository-Test weiterhin nur synthetisch. Empfehlung: Bei der Integration einen echten BFCache-Prüfer mit cachefähigem Server übernehmen. Das ist keine Bedingung.

### 4. F-05 Quellabgleich – **erfüllt**

- **`sync_src_check.sh`:** 8/8. Die Gegenprobe mit dem v1-Skript scheitert erwartungsgemäß mit „Dateien verändert“.
- **Realer Vergleich gegen den Pin:** Exit 1 mit 20 abweichenden Teilen, 8 nur in Kadri und 1 nur im Helper (wie angegeben). Beide Bäume sind unverändert: Git-Status, Zeitstempel, Größen und Hashes.
- **Exitcodes:** Gleichstand 0. Falscher, leerer oder fehlender Pfad, zwei Argumente oder kein Nachbar-Repository ergeben 2.
- **Pfadsuche:** Relative Pfade und die Standardsuche funktionieren wie dokumentiert.
- **Bewertung:** Die Entscheidung für eine manuelle Übernahme ist nachvollziehbar und wird akzeptiert. Kein Helper-Update ist nötig.
- **Veraltete Verweise:** zwei Stellen (R-4).

### 5. Restbefunde – **akzeptabel**

- **Vollfassung:** Die Warnung vor Hosts, Pfaden und IDs steht vor der Wahl. Die Browserzeile enthält nur Familie und Hauptversion; der Produkttest prüft das.
- **Bedienung:** Der Dialog ist benannt und nichtmodal, das Feld beschriftet. Beim Öffnen liegt der Fokus im Feld. Escape schließt und gibt den Fokus an das vorherige Element zurück.
- **Typdarstellung:** `urlTail` wiederholt den Host nicht mehr (URL-Grenzfälle 34/34).
- **Dokumentiert offen:** F-08 und F-11.
- Ich habe keine neue sicherheitsrelevante Regression gefunden.

## Befunde

| ID | Schwere | Befund | neu / vorbestehend | Nachweis | Empfehlung |
|---|---|---|---|---|---|
| R-1 | Mittel (Funktion), nicht blockierend für die Integration | Ohne Clipboard-API gibt es **keinen** Kopierweg mehr, z. B. auf HTTP-Seiten im LAN. Langdruck und „Teilen …“ melden ehrlich einen Fehler, zeigen aber keinen manuellen Weg; der Link wird nirgends angezeigt. Web Share ist dort ebenfalls nicht verfügbar. v1 kopierte über ein Seitenfeld. | neu, bewusst (v2-Übergabe dokumentiert) | H1/H2 und INFO „Funktion verfügbar“: v1 true, v2 false | Vor der Produktfreigabe entscheiden: als Grenze dokumentieren oder einen markierten Text im geschlossenen Shadow-DOM anbieten, wie im Dialog |
| R-2 | Niedrig/Info | Die Gültigkeitsprüfung verwirft den Bericht auch, wenn sich nur die Videoanzahl ändert oder ein anderes Video aktiv wird. Auf Seiten, die laufend Videos einfügen, kann der Bericht vor dem Kopieren verschwinden. Das ist konservativ und kein Datenschutzrisiko. | neu | F6 (v2: verworfen) | Beim Gerätetest beobachten |
| R-3 | Info | Antwortet der Browser nie, bleibt die Sperre bis zum Neuladen. | neu, dokumentiert | Code; in Chromium nicht herstellbar | – |
| R-4 | Info | Veraltete Verweise auf den alten Kopiervertrag: `docs/diagnose-datenschutz.md` Z. 25, `tools/build.js` Z. 3 | vorbestehend, nicht nachgezogen | `30-sync/sync_real.log` | Bei der Integration anpassen |
| R-5 | Info | Der Hinweis „Kopieren blockiert. Diagnose schließen …“ erscheint auch, wenn nur eine Linkkopie läuft. Die Rückmeldung einer vor dem Öffnen gestarteten Linkkopie lautet „Vorheriger Kopiervorgang beendet“. | neu | Code | kosmetisch |
| F-08, F-11 | wie v1 | Öffnen über `resolve`/Registry; `?` bei geprüfter Datei ohne Endung | vorbestehend, zurückgestellt | v2-Übergabe | offen lassen |

**Korrektur zum v1-Audit:** Dort habe ich `test_frame_ui` als „Absturz im Prüfstand, an der Basis identisch“ geführt. Die Ursache war mein Browserstarter, der 127.0.0.2 (Zwischenframe) nicht zuließ. Mit zugelassener Adresse besteht `test_frame_ui` an **v1 und v2 mit 61/61**. Die übrigen nicht grünen v1-Programme (`test_fbown`, `test_redirect`) habe ich nicht erneut ausgeführt.

## Tests dieser Prüfung

Alle Läufe stammen aus derselben Umgebung: Chrome for Testing 158.0.8127.88, Playwright 1.63.0, Node 22.23.5, Python 3.13.18, Linux mit xvfb, Netz nur Loopback.

- **Astras Prüfer:** gegen Basis, v1 und v2, siehe Kriterium 3.
- **Eigene Prüfer:** `own_v2_checks.py` mit v2 37/37 und 42/42 sowie v1 13/37 und 15/42. Außerdem der v1-Auditprüfer, der echte BFCache und die URL-Grenzfälle.
- **Quellabgleich:** `sync_src_check.sh` 8/8 plus Gegenprobe, realer Vergleich.
- **Gezielte Regression v2:**

  | Programm | Ergebnis |
  |---|---|
  | `test_basic` | 7/7 |
  | `test_detect` | 4/4 |
  | `test_streams` | 5/5 |
  | `test_menu` | 7/7 |
  | `test_guard` | 61/61 |
  | `test_lan` | 5/5 |
  | `test_hls` | 24/24 |
  | `test_h1_trusted_tap_ext` | 10/10 |
  | `test_p0a_page_link_budget` | 12/12 |
  | `test_p0a_frame_share_lifecycle` | 20/20 |
  | `test_frame_ui` | 61/61 |
  | `test_dl_sheet` | 41/41 |
  | `test_mp4` | **143/143** (v2-Messung mit Pin-Harness; 130 und 110 wurden geändert) |
  | `test_dash_msg` | 20/23, bekannter Fehler; Einzelergebnisse identisch mit dem v1-Gegenlauf, daher weder grün noch neu |

- **Node:** Alle 35 `tests/*check.js` mit Exit 0, außerdem die Firefox-Modelle H1 200/200 und H1N 20/20.

**Nicht ausgeführt:**
- echter Firefox (Desktop und Android) und ein echtes Android- bzw. Touchgerät
- ein Browser ohne Navigation API (nur im isolierten Skript nachgestellt)
- ein Browser, der nie antwortet
- Vollsuite mit 71 Programmen, Playermatrix, Mutationstests
- `test_fbown`, `test_redirect`, IPv6

Diese Punkte folgen gemäß Auftrag am Integrationsmeilenstein.

## Integrationshinweise

- **Als Einheit übernehmen:**
  - `src/090` mit `copyText`/`writeClipboard` und den gemeinsamen Zuständen `clipboardBusy`/`diagSession`
  - `src/280`, `src/110` (`tick` → `check`), `src/130` (`closeDiag` beim Playeraufbau), CSS in `src/100`, Texte in `src/020`
  - die drei Diagnoseprüfer

  `110` und `280` greifen auf Zustände aus `090` zu; die Reihenfolge der Teile bleibt deshalb wesentlich.
- **Eigenständig übernehmbar:** `8421dd2` (`tools/sync-src.sh` und `tests/sync_src_check.sh`).
- **Erwartete H1-Berührung:**
  - v2 ändert `src/080` und die Netzdateien nicht, `background.js` und `tools/` bleiben unberührt.
  - Textuelle Konflikte sind in `090` (Kopierpfad), `110` (Takt), `130` (Playeraufbau) und am Tipp-/Langdruckpfad in `100` möglich.
  - Aus v1 bleiben die bekannten Stellen in `080` und `100`.
  - N-H1-5 (Lifecycle/BFCache) gemeinsam mit `pagehide`/`dispose` prüfen.
- **Helper-Quelle:** Der Helper-Pin enthält `065-public-suffix.js`, das es nur im Helper gibt. Weil `sync-src.sh` jetzt nur vergleicht, müssen H1-relevante Helper-Teile bewusst und manuell übernommen werden.
- **Vor gemeinsamer Abnahme:** Vollregression, Matrix, Firefox und Android, Entscheidung zu R-1. H1 gesondert bewerten.

## Abgrenzung

- **Keine Änderungen** an Produktcode, regulären Tests, Helper, Berechtigungen oder Sperren.
- **Kein** Merge, PR, Release oder Force-Push.
- **Veröffentlicht:** nur dieser Bericht und der Nachweisordner auf `audit/astra-privacy-lifecycle-v2-review`, direkt auf `4794dce`.
- **Testdaten:** ausschließlich lokal und synthetisch. Die Protokolle sind bereinigt, wie im README beschrieben.
