# Kadri · H2-C R1 – Sitzungskontinuität vor dem Versand (Lebenszyklus je Öffnungsvorgang)

| | |
|---|---|
| Branch | `fix/h2c-session-lifecycle` (lokal, nicht veröffentlicht) |
| Basis | `3cbfe6e9edfc8f2ca708893d8b54fe7fdfcd3aba` (`fix/h2c-session-continuity`) |
| Neues Audit | `audit/h2c-session-continuity-review` @ `b43d2c2593651bf0e897044eda97c25ea3251f12`. Direktes Kind der Basis, nur `docs/` (5 Dateien). Bericht und Prüfcode (`wechsel.py`, `qualitaet.js`) unverändert in einem getrennten Arbeitsbaum gelesen und ausgeführt. |
| Früheres Audit | `772cdce5717e5ab69c273c332c63ff92ce01715b`, Prüfer unverändert aus eigenem Arbeitsbaum |
| Produktverlauf | Keines der beiden Audits ist Vorfahre des Branches. |
| Produktänderung | `src/127-player-mp4.js`, `src/040-quellen-netzwerk.js`, `src/170-player-laden.js`, `src/130-player-aufbau.js` (eine Zeile). `background.js` ist byte-gleich. Helper, Berechtigungen, Signierung und Protokoll sind unverändert. |
| Build | Kadri 1.12.18. `dist/chrome/content.js` sha256 `8a111ef59a2913921939649516aeb129a1d2c81d703c6796785389d4dc0a9381`; `background.js` `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` (wie Basis) |

Commits:

| SHA | Inhalt |
|---|---|
| `fb43623984fe8eb3e8a19b686dbddce60c030f41` | Eine Sitzungsentscheidung je Öffnungsvorgang vor jedem Abruf. Enthält Produkt sowie die Modelle `h2c_mp4_ctl_check.js` (S10–S14) und `h2c_session_gate_check.js` (neu). |
| `a257ff3c313570d566363e319430ec19b782e5d2` | Produktprüfer `test_h2c_session_ext.py`: sieben L-Fälle |
| Kind-Commit | dieser Bericht, die Belege und `werkzeuge/mut_l.py`. Die volle SHA steht in der Übergabe. |

## 1. Lösung: eine gemeinsame, nur fallende Entscheidung je Öffnungsvorgang

**Ursache.** Die Sitzungsbindung lag bisher an drei Stellen:

- **Eigene Typprobe (src/040):** Sie sendete fest mit Sitzung, teilte Ergebnisse und laufende Versprechen modusübergreifend und vermerkte bei Misserfolg nichts.
- **Controller (src/127):** Er senkte seinen Modus erst nach einer gültigen 206. Eine Wiederholung nach einer ersten 503 lief deshalb wieder mit Sitzung.
- **Quellenwahl (src/170):** Sie merkte sich nur sichtbare Endadressen. Bei CORS-Sperre oder später Antwort kam keine Meldung an.

**Neu: `m4session()` (src/127).** Die Entscheidung wird je Öffnungsvorgang angelegt (`st.sess`, src/130). Diese Stellen fragen sie **synchron unmittelbar vor jedem Versand** (`take`):

- die eigene Typprobe;
- jede Controllerinstanz, für jeden Abruf einschließlich Wiederholung und Sprung;
- der automatische Quellenwechsel;
- die Qualitätswahl.

Unmittelbar nach den Antwortköpfen erfährt die Entscheidung den Ausgang (`settle`). Regeln:

1. **Anonymer Versand senkt sofort.** Das gilt für einen Abruf an eine fremde Origin und für einen Abruf, bei dem der Aufrufer selbst keine Sitzung senden würde. Danach ist der ganze Vorgang anonym, auch wenn das Ziel unbekannt bleibt (CORS-Sperre, ausstehende Antwort).
2. **Ein angemeldeter Abruf mit Weiterleitung ist offen,** bis seine Antwortköpfe vorliegen; das betrifft die Probe und den ersten Controllerabruf. Solange er offen ist, erhält kein weiterer Abruf die Sitzung: Gleichzeitigkeit gilt als unklar und senkt.
3. **`settle`:** Die Sitzung bleibt nur, wenn die Endadresse dieselbe Origin hat und die Kette in ihr blieb (`basic`). Folgende Ausgänge gelten als unklar und senken:
   - eine Kette über eine fremde Origin oder eine fremde Endadresse;
   - ein Fehler ohne Antwortkopf (CORS-Sperre, Netzfehler);
   - Abbruch, Zeitüberschreitung oder Schließen.
4. **Jedes Ticket wirkt genau einmal.** Verspätete Antworten, alte Callbacks und abgebrochene Abrufe finden es geschlossen und ändern nichts.
5. **Kein Zurücksetzen.** Keine Stelle setzt die Entscheidung zurück; nur ein neuer Öffnungsvorgang beginnt neu (neue ausdrückliche Auswahl nach dem Schließen).

**Zusätzlich:**

- **Controller:** Er senkt seinen eigenen Modus schon mit den ersten Antwortköpfen bzw. beim Fehler, vor jeder Statusprüfung und Wiederholung. Bei einer ersten Antwort 503 wirkt das als zweite Schicht.
- **Typprobe:** Ihre Befunde sind nach Modus getrennt. Ein anonymer Leerbefund sperrt also keine neue angemeldete Auswahl, und ein Treffer sendet nichts.
- **Angemeldete Typprobe (Brückenauftrag, H1):** Sie entfällt in einem anonym gewordenen Vorgang ganz. Es gibt keinen stillen anonymen Ersatz. Die H1-Regel für ausdrücklich angeforderte Sitzungen bleibt.
- **hls.js:** Es lädt Adressen derselben Origin immer mit Sitzung. In einem anonym gewordenen Vorgang lädt Kadri dort deshalb nichts; der Abruf endet vor dem Versand.

**Warum das unabhängig von der Ereignisreihenfolge gilt.** `take` liest den Zustand synchron im selben Schritt, in dem der Abruf abgeschickt wird. Es gibt nur absenkende Übergänge (anonym, unklar, gleichzeitig, fremd). Daraus folgt:

- Nach dem ersten anonymen oder unklaren Schritt kann kein späterer Versand mehr `same-origin` tragen.
- Das gilt gleich, ob die alte Antwort vorher, nachher oder nie eintrifft, und ob der Ladetimer, ein Fehler oder ein Schließen zuerst kommt.

`h2c_session_gate_check.js` prüft das über **alle 597 870 Folgen** bis Länge 6 aus neun Ereignissen, davon 584 748 mit zwei oder mehr Fehlern. Die Regel ist dort unabhängig von der Implementierung formuliert:

- Sicherheit: kein `same-origin` nach einem anonymen oder unklaren Schritt;
- Erhalt: sonst bleibt die Sitzung;
- nur sinkend; verspätete Antworten wirkungslos.

## 2. Vier Pflichtfälle, Rot → Grün (Produktbau, frische Profile, isoliertes Loopback)

Die Auditfälle liefen **unverändert** (`wechsel.py` aus `b43d2c2`), dazu mein eigener Prüfer. Gemessen wird ab der ersten anonymen Ankunft eines Kadri-Abrufs an W. Maßgeblich ist das Serverprotokoll (Rolle, Status, Reihenfolge, Cookie ja/nein).

| Pflichtfall | Prüfer | Basis `3cbfe6e` | Neu |
|---|---|---|---|
| Weiterleitung in der Typprobe | Audit `probe` | FAIL 1/2: Nach 33 ms dieselbe Probe mit Cookie, 17 angemeldete Abrufe, **blau** | 2/2: 0 angemeldet, Spiegelung |
| | eigener `L-probe` | FAIL 0/3 (39 von 41 mit Cookie, blau) | 3/3: B-Probe 302 → W/end-Probe zweimal anonym 401, 0 angemeldet, Ablehnung |
| Anonyme 401 ohne CORS | Audit `cors` | FAIL 1/2: Nach 18 ms Probe mit Cookie, 18 angemeldet, **blau** | 2/2: 0 angemeldet |
| | eigener `L-cors` | FAIL 0/2 | 2/2: Hinweis „kein lesbarer Zugriff“ |
| Verspätete Antwort | Audit `late` | FAIL 1/2: Nach 8,97 s Probe mit Cookie, 17 angemeldet, **blau** | 2/2: alte 401 erst nach dem Wechsel geliefert, danach 0 angemeldet |
| | eigener `L-late` | FAIL 0/3 | 3/3: Der Server belegt den Wechsel (nächster Abruf nach 9,0 s) vor der Auslieferung der alten Antwort nach 10,7 s; danach 0 angemeldet. |
| Erste Antwort 503 | Audit `retry` | FAIL 2/3: Nach 416 ms gleicher Bereich an W/start **mit** Cookie (rot) | 3/3: Wiederholung anonym an W/start → B → W/end, rot |
| | eigener `L-503` | FAIL 1/3 | 3/3 |

Weitere eigene Fälle:

| Fall | Basis | Neu |
|---|---|---|
| `L-sesslate`: offener angemeldeter Verlauf an W/start 10,5 s zurückgehalten, Ladetimer wechselt zu W/end, alte Antwort danach | FAIL 0/3, **blau** | 3/3: W/end nur anonym, rot; kein Rückgewinn nach Auslieferung |
| `L-double`: Doppelfehler, 503 ohne CORS-Freigabe, danach zweite Quelle | FAIL 0/3, **blau** | 3/3, rot |
| `L-anew`: wie `L-probe`, dann neue ausdrückliche Auswahl W/end nach Schließen | 3/5 (Teil 0 FAIL) | 5/5: Teil 0 anonym; Teil 1 **blau** mit Sitzung |

**Gesamter eigener Prüfer:** Basis 58/76, neu **76/76**. Die 54 bisherigen R- und C-Fälle bestehen an beiden Ständen.

**Unveränderte Kontrollen des neuen Audits:** `single`, `plain`, `hidden` (rot, keine Probe am Endpunkt), `retryLater` (503 erst beim 4. Abruf, rot) und `direct` (**blau**, Sitzung) bestehen an Basis und neu 14/14. Das Audit-Modell `qualitaet.js` liefert neu PASS: Qualitätswahl im Vorgang `omit`, neue direkte Wahl `same-origin`, R-M6 108 Kombinationen.

## 3. Gegenkontrollen, Modelle, Rückbauten

**Funktion erhalten** (alles Produktbau, neu):
- direkte Sitzung blau: Audit `direct`, C-direct, C-ww, L-anew/1;
- anonymes CORS-MP4 rot: C-cors, R-portdirect, Audit-Vor-Fall `cors`;
- bisherige Rückleitung rot: R-identity, R-return, R-wbw, Audit `identity`, `cross`, `return`;
- neue ausdrückliche Auswahl nach dem Schließen: C-switch rot → blau → rot, L-anew blau.

**Vor-Audit `772cdce`, unverändert:**

| Lauf | Ergebnis |
|---|---|
| `guest identity cross return slow av1 switch` | 41/41 |
| `fast mix late reject hidden cors away` | 44/44 |
| `appW appF appB save preview` | 33/33 |
| `netz.py achse` (N6/N7) | 15/15 |
| `netz.py hls` | 15/15 |

**Eigene Produktprüfer:** Hauptplayer 33/33 (Sprünge Soll/Ist wie zuvor), Fehlerfälle 39/39, kein nativer Abruf 15/15.

**Modelle:**
- `h2c_mp4_ctl_check.js` 101/101 (S10 erste 503, S11 neue Instanz, S12 CORS-Sperre, S13 offen + gleichzeitig + Abbruch + verspätete Antwort, S14 direkte Sitzung);
- `h2c_session_gate_check.js` 9/9 (E1 alle Folgen, E2 lesbarer Doppelfehler, P1–P7 Typprobe einschließlich Zeitüberschreitung, verspäteter Antwort und Modustrennung des Zwischenspeichers);
- alle 45 Node-Modelle mit Exit 0.

Gegen die Basis-Quellen sind beide Modelle nicht ladbar, weil `m4session` dort fehlt. Das Rot der Basis belegen die Browserprüfer und die Rückbauten.

**Gezielte Rückbauten** (`werkzeuge/mut_l.py`, Produktbau, je eigene Kopie): **8/8 erkannt.**

| Rückbau | erkannt durch |
|---|---|
| L-M1 Probe fest `same-origin` (Stand 3cbfe6e) | Browser: Audit `probe` 1/2, L-probe+L-cors 2/5 · Modell Lebenszyklus 7/9 |
| L-M2 Controller ohne gemeinsame Entscheidung | Browser: L-sesslate+L-double 1/6 |
| L-M3 anonymer Versand an fremde Origin senkt nicht | Browser: Audit `cors` 1/2, L-cors+L-late 0/5 · Modell Lebenszyklus 7/9 |
| L-M4 offener Verlauf nicht beachtet | Browser: L-sesslate 1/3 · Modelle Lebenszyklus 7/9, Controller 100/101 |
| L-M5 unklarer Ausgang senkt nicht | **nur Modell** (Lebenszyklus 6/9, Controller 100/101); im Browser bleibt L-sesslate 3/3, weil die Gleichzeitigkeitsregel abdeckt |
| L-M6 Controllermodus erst nach 206 (Stand 3cbfe6e) | **nur Modell** (Controller 100/101); im Browser bleiben Audit `retry` und L-503 3/3, weil die gemeinsame Entscheidung abdeckt |
| L-M7 Probenbefund nicht nach Modus getrennt | Browser: L-anew 2/5 (kein Blau nach neuer Auswahl) · Modell Lebenszyklus 8/9 |
| L-M8 verspätete oder abgeschlossene Antwort hebt wieder an | Browser: L-sesslate 0/3 · Modell Lebenszyklus 6/9 |

L-M5 und L-M6 sind keine äquivalenten Mutationen. Sie sind jeweils durch die zweite Schicht verdeckt und werden im Modell erkannt.

## 4. Getrennte Ausweisung

| | Fälle |
|---|---|
| **Bestanden (neu gemessen)** | alles in §2–§3; risikobasierte Regression (Testbau, 15 Prüfer), gleich dem Vergleichslauf am Stand `a6a60b3` (H2-C-Endlauf): cookie_context 130/130, redirect_boundary 300/300, redirect_ui 15/15 (+5 INVALID wie zuvor), redirect_provenance 20/20, source_type 26/26, capture_fallback 14/14, player_classification 8/8, nocors 2/2, h2b_mp4_function 8/8, diag_privacy 49/49, diag_prod 13/13, h2c_mp4_privacy 6/6; Drossel `drossel.js` „zugelassen: false“ |
| **Fehlgeschlagen, bekannt und unverändert** | auth_prod 4/6 (+1 INVALID), auth_nogo 13/19 (Vergleichslauf 11/17 + 1 INVALID, einzeln nachgefahren 13/19, Bericht H2-C), auth_type_probe 16/33 (+1 INVALID). Die FAIL-Listen sind identisch mit dem Vergleichslauf. Ursache: Die angemeldete Typprobe ist in der Erweiterung seit H2-C abgeschaltet (Bericht H2C-CONTROLLED-MP4 §1.5). |
| **Ungültig** | redirect_ui 5, auth_prod 1, auth_type_probe 1, jeweils wie im Vergleichslauf. In den neuen R1-Läufen (Audit, Sitzungsprüfer, Modelle) keine. |
| **Nicht gemessen** | Vollregression aller 85 Prüfer (nicht verlangt); `gleichlauf.py` und A/V-Gleichlauf (Pfad unverändert, übernommen); H3 und DASH (unberührt, übernommen); Firefox und Userscript; hls.js-Sperre derselben Origin in einem anonym gewordenen Vorgang (nur Code und Modelllogik, kein eigener Browserfall); reale plattformspezifische Menübedienung der Qualitätswahl (nur Modell `qualitaet.js`) |
| **Übernommen** | Sprungtest-Nachweis aus R1 (Sprünge hier im Hauptplayer und Sitzungsprüfer erneut grün), Drossel (`background.js` byte-gleich, Stichprobe neu „zugelassen: false“), native HLS-Sperre (`netz.py achse` und `hls` neu je 15/15), H3 (Pfade unberührt). Versionsidentität ohne starke Validatoren bleibt eine eigene Produktfrage (Bericht H2C-R1-SESSION-CONTINUITY §7). |

## 5. Funktionseinbußen (bewusst, aus der Produktentscheidung)

1. **Andere Quelle nach anonymem Versand.** Sobald ein Kadri-Abruf im Vorgang anonym lief, erhält auch eine spätere Kandidatenadresse derselben Origin keine Sitzung mehr. Ein Beispiel ist die Kandidatenliste [B, W] mit einer W-Datei, die nur mit Anmeldung lesbar ist. Ergebnis: Gastfassung oder Ablehnung bzw. Spiegelung des Seitenoriginals statt der angemeldeten Fassung. Bisher wurde dort die blaue Fassung erreicht.
2. **Qualitätswahl im selben Vorgang.** Nach einem anonymen Schritt bleiben auch Qualitäten der Seiten-Origin anonym. Eine angemeldete Qualität ist erst nach dem Schließen und einer neuen Auswahl erreichbar.
3. **Unklarer angemeldeter Verlauf.** Erste Abrufe mit Weiterleitung (Probe oder erster Controllerabruf), die nicht beantwortet werden, senken die Sitzung für den Rest des Vorgangs. Gemeint sind Fehler ohne Antwortkopf, Zeitüberschreitung (Probe 10 s, Ladetimer 9 s) und Abbruch durch Quellenwechsel oder Schließen. Ein sehr langsamer Server bei direkt gewählter Quelle führt so zur Gastfassung. Eine Wiederholung nach 503 direkt an W ohne Weiterleitung bleibt angemeldet (S4).
4. **Gleichzeitigkeit.** Wird während eines offenen ersten Abrufs die Qualität gewechselt, bleibt der Vorgang anonym.
5. **HLS derselben Origin in einem anonym gewordenen Vorgang:** Diese Quelle wird nicht geladen, es folgt die nächste Quelle oder die Spiegelung.
6. **Modusgetrennte Probenbefunde:** In einem anonymen Vorgang gibt es höchstens eine zusätzliche Probe statt Wiederverwendung eines angemeldeten Befunds.

Unverändert bleiben:
- die direkte, erlaubte Sitzung derselben Origin (blau);
- anonymes CORS-MP4;
- unabhängige Tabs und Öffnungen (jede mit eigener Entscheidung);
- Download, Brücken und andere H1-Zwecke (nicht an `st.sess` gebunden);
- Fortsetzen nach dem Schließen (src/260, ohne Vorgang).

## 6. Grenzen

- **Userscript-Build:** Der native Startweg (`NATIVE_NET_START`) ist nicht an die Entscheidung gebunden. Dieser Auftrag betrifft die Desktop-Chromium-Erweiterung, in der dieser Weg gesperrt ist.
- **HLS-Ursprung:** hls.js-Abrufe senken die Entscheidung selbst nicht, eine HLS-Folge zählt also nicht als „anonym gelaufen“; sie befolgen sie nur. Das ist eine Abgrenzung auf die MP4-Abruffolge laut Produktentscheidung.
- **Messumgebung:** Chrome for Testing 158.0.8127.88 (dieselbe Version wie im Audit), Linux, je Lauf eigenes Loopback-Netz und frisches Profil. Unabhängige Referenzläufe Dritter auf diesem Stand fehlen; sie sind nicht gemessen.

## 7. Wiederholung (Astra)

Aus der Wurzel des Branches. Die Vorbereitung folgt dem Audit-README `docs/handoffs/audit-h2c-r1/README.md` auf `b43d2c2`:
- `NS_WRAP` (Loopback-Hülle), `KADRI_CHROMIUM` und `TMPDIR` (Medienordner mit Rot und Blau) wie dort;
- `$A2` ist ein getrennter Arbeitsbaum auf `b43d2c2`;
- Medien vor parallelen Läufen einmal erzeugen, denn gleichzeitiges Erzeugen beschädigt die Datei.

```bash
export TMPDIR KADRI_CHROMIUM PYTHONDONTWRITEBYTECODE=1
node tools/build.js --test && rm -rf dist/test-firefox
sha256sum dist/chrome/{content,background}.js                     # 8a111ef5…9381 | 51ab11ff…14bc
node tests/h2c_session_gate_check.js; node tests/h2c_mp4_ctl_check.js   # 9/9 | 101/101
K="$PWD/dist/chrome"
audit() { (cd "$A2" && "$NS_WRAP" env KADRI_EXT="$K" PYTHONPATH="$A2/tests" python3 -u docs/handoffs/audit-h2c-r1/wechsel.py "$@"); }
for f in probe cors late retry; do audit "$f"; done                  # 2/2 2/2 2/2 3/3, je Exit 0
audit single plain hidden retryLater direct                         # 14/14
(cd "$A2" && node docs/handoffs/audit-h2c-r1/qualitaet.js)          # PASS, PASS
"$NS_WRAP" env KADRI_EXT="$K" PYTHONPATH="$PWD/tests" python3 -u tests/test_h2c_session_ext.py   # 76/76, TABELLE-Zeilen
H2C_ONLY=L-probe,L-cors,L-late,L-503,L-sesslate,L-double,L-anew \
  "$NS_WRAP" env KADRI_EXT="$K" PYTHONPATH="$PWD/tests" python3 -u tests/test_h2c_session_ext.py # 22/22
NS_WRAP="$NS_WRAP" AUDIT_ROOT="$A2" python3 docs/handoffs/h2c-r1-session-lifecycle/werkzeuge/mut_l.py # 8× ERKANNT
```

**Rot nachstellen:** In einem Arbeitsbaum auf `3cbfe6e` bauen und `K` auf dessen `dist/chrome` setzen. Erwartet:
- die vier Auditfälle mit Exit 1 (1/2, 1/2, 1/2, 2/3);
- Kontrollen 14/14;
- eigener Prüfer 58/76, L-Fälle 4/22.

Die beiden Modelle sind gegen die Basis nicht ladbar (`m4session` fehlt).

**Belege:** `docs/handoffs/h2c-r1-session-lifecycle/ergebnisse/`, bereinigt.
- Pfade sind durch `<repo>`, `<scratch>`, `<basis>`, `<audit>`, `<audit-r1>`, `<pruefer>`, `<tmp>`, `<home>` ersetzt.
- Es gibt keine Cookie-Werte, Tokens oder persönlichen Daten.
- `audit-b43d2c2/` enthält Basis und neu je Auditfall; `rueckbau-lauf1.txt` und `rueckbau-logs/` gehören zu den Rückbauten; `regression/` zur Regression.

## 8. Empfehlung

Unabhängige Nachabnahme:

- die vier Auditfälle und die Kontrollen an Basis und neuem Stand;
- `L-sesslate` und `L-double`;
- die Rückbauten L-M1, L-M2 und L-M4;
- ein Referenzlauf auf Chrome for Testing.

Die Funktionseinbußen in §5 bitte als Produktentscheidung bestätigen. Kein Push ohne gesonderte Freigabe, kein PR, Merge, Release oder Selbstfreigabe.
