# Kadri · H2 – sichere Wiedergabe (Produktentscheidung b) und Erhalt der MP4-Funktion

| | |
|---|---|
| Arbeitsbranch | `fix/h2-native-media-throttle` – **nur lokal**. Für diesen Stand liegt keine Freigabe für einen öffentlichen Push vor. |
| Ausgangsstand | `638ba06f094d21406b62bcd742ca7f8f37606a52`. Die Commits `4c3f387`, `a75c078` und `638ba06` sind unverändert; Rückfall ist das frühere Bundle. Darunter `85cc6d0` (`dev/h2-h3-integrated-hardening`). |
| Befundquelle | Audit `be274d5` (nur gelesen, nicht gemergt) und Bericht `H2-NATIVE-MEDIA-THROTTLE.md` (offene Restmenge N6/N7). Die Auditprüfer sind unverändert verwendet. |
| Neue Commits | 4 · Sicherheitsgrenze (b) im Quelltext, Modell- und Bestandsprüfer. 5 · Browserprüfer für Schutz und MP4-Funktion samt synthetischen Medien. 6 · dieser Bericht, die Nachweise und der Prototyp (c) außerhalb des Kandidaten. |
| Umgebung | Linux, Chrome for Testing 158.0.8127.88, eigenes Profil, eigener Netz-Namespace je Prüfer (nur Loopback), nur synthetische Hosts, Cookies und Medien. Helper-Testbau `6e553fcb…` unverändert (nur für die Regression). |

**Keine Selbstfreigabe.** Ein sicherer interner Kandidat mit dokumentiertem Funktionsverlust ist keine Produktfreigabe. Die Abnahme liegt allein bei der unabhängigen Prüfung.

P0-A, P0-B, H1, H3, die 34 Mandantengrenzen und alle Freigabesperren bleiben bestehen. Es gibt keine neuen Berechtigungen und keine Änderung an Hintergrundskript, Prelude, Helper, Signierung oder Wire-Protokoll (`chrome/`, `firefox/` unverändert). Das Userscript wurde nicht umgebaut (§7). Es gab keinen Force-Push, keinen PR, keinen Merge und kein Release.

Lesart:

- **PASS / FAIL**: Ergebnis eines hier ausgeführten Prüfers, mit Datei unter `h2-sichere-wiedergabe/ergebnisse/`.
- **INVALID**: Der Prüfer endete an seiner eigenen Vorbedingung; über die Aussage ist nichts gemessen.
- **Nicht gemessen**: ausdrücklich ohne Messung.
- **MEAS**: berichtete Messgröße ohne Urteil.

## 0. Ergebnis in Kürze

| | `638ba06` | neuer Stand |
|---|---|---|
| **Sicherheit: von Kadri ausgelöste ungeprüfte native Abrufe** | **FAIL.** N6 Selbstbezug Master: 1 Variantenabruf. N7 Selbstbezug Medienliste: 4 Stückabrufe an derselben Adresse. Dazu N1–N5 und N8 jeweils nativer Elementabruf (11 FAIL im neuen Prüfer). | **PASS.** 0 native Element-, Varianten- und Stückabrufe in allen Fällen N1–N8, auch an derselben Adresse. 0 Eingrenzungsregeln. Kontrolle ohne Kadri-Aktion: K1 und K7 PASS. |
| Tabweite Regeln | Je nativem Start 1 Sperre + 1 Freigabe für andere Medien des Tabs | **keine**. Kein Wiedergabeweg braucht sie, keine Sperre anderer Medien, nichts bleibt zurück (gemessen in jedem Fall: max. 0). |
| **MP4 im eigenen Player** | ja (nativ): Start, Spulen, Pause/Weiter, Wiederöffnen | **nein.** Wesentlicher Funktionsverlust (§3). |
| Spiegeln eines laufenden Seitenvideos | steuerbar | MediaSource-/Stream-Seiten **steuerbar**. Netzadresse gleiches Origin oder CORS: **nur ansehen**. Fremdes Origin ohne CORS: **Start gesperrt**, die Seite spielt weiter. |
| Kontrolliertes HLS (hls.js) | ja | **ja**, unverändert (Positivkontrolle H PASS) |
| Drossel (B2) | behoben | unverändert behoben: 41/41, `drossel.js` gibt „zugelassen: false“ |

**Ein verbleibender ungeprüfter nativer Folgeabruf ist nicht gemessen.** Der H2-Blocker aus N6/N7 ist im neuen Stand nicht mehr reproduzierbar.

**Offene Produktentscheidung (§8):** Der Schutz kostet die MP4-Wiedergabe im eigenen Player. Der Prototyp (c) zeigt einen begrenzten Weg, der sie für MP4 an gleichem Origin und mit CORS ohne natives Laden zurückbringen kann.

## 1. Entscheidung (b) und Umsetzung

### 1.1 Warum kein direkter nativer Start mehr sicher ist

Gemessen in der vorigen Runde (Chromium 158) und erneut bestätigt:

- Chromium erkennt HLS am **Inhalt**. Das gilt auch bei `Content-Type: video/mp4` und Endung `.mp4`.
- Auf den ersten Elementabruf folgen das Wiederlesen derselben Adresse und danach Varianten-, Init- und Stückabrufe. Alle diese Abrufe haben Typ `media`, denselben Tab und `bytes=0-`.
- DNR kann diese Abrufe vor dem Senden nicht nach Zweck oder Bytes unterscheiden.
- Eine frühere Probe belegt nur die Bytes **dieser** Antwort. Der Server kann beim nächsten Abruf anders antworten (N6/N7, Rollenserver).
- `canPlayType` ist ein einzelnes Fähigkeitssignal, kein Beleg. Für Firefox ist das Fähigkeitsbild ungemessen und gilt deshalb als unklar.

Deshalb gibt es keinen Fall, in dem ein nativer Netzstart eines Kadri-eigenen Elements in der Erweiterung belegt sicher wäre. Endung, MIME-Typ, eine frühere Probe oder ein negatives `canPlayType` reichen nach Auftrag nicht. **Kadri lädt in der Erweiterung keine Netzadresse mehr nativ.** Das gilt für Chrome und Firefox.

Erhalten bleiben nur Wege ohne nativen Elementabruf:

- kontrolliertes HLS: hls.js über MediaSource mit bewachtem Loader;
- Spiegeln über `srcObject` (`captureStream`);
- Steuern eines Seitenelements, das die Seite selbst über einen eigenen Datenstrom speist.

### 1.2 Mechanismen

| Regel | Ort |
|---|---|
| `NATIVE_NET_START = !IS_KADRI`. In der Erweiterung lädt Kadri eine Netzadresse nie nativ in eigene Elemente. Auch ein Dateibeleg erlaubt das nicht mehr: `tryNext` geht weiter, ohne Laden und ohne Ersatzabruf. | `src/010`, `src/170` Dateizweig |
| Vorschau: `prevDirectOk = NATIVE_NET_START && prevTypeOk`. Die Vorschau lädt keine Netzadresse nativ. Es bleibt nur die bewachte hls.js-Vorschau oder die Zeitanzeige. | `src/230` |
| Seitenelement: Kadri startet oder verstellt es nur, wenn `origDriveOk` gilt, also readyState ≥ 1 **und** von der Seite gespeist (`srcObject` oder `blob:`). Netzadresse (http/https/data) oder ungeladen: kein Start und kein Sprung. Sonst ließe Kadri das Element **selbst** laden, und natives HLS wäre wieder möglich. | `src/260` `origDriveOk`, `origStartGuard` |
| Spiegeln: Ein **schon laufendes** Seitenelement mit Netzadresse wird nur angezeigt („nur ansehen“, `M()` = Anzeige). Start, Pause und Spulen bleiben bei der Seite. Ein angehaltenes, nicht steuerbares Original führt zu „schließen mit Hinweis“, nicht zu einem Start. Ein Seitenelement von fremdem Origin ohne CORS ist nicht spiegelbar (`captureStream` wirft `SecurityError`): Hinweis, Kadri schließt, die Seite spielt weiter. | `src/130` `M()`, `src/170` `useCapture` |
| Übergabe an das Original (`handBack`): Bei nicht steuerbarem Original gibt es kein Fortsetzen, keinen Positionsabgleich und keine weitere Probe. | `src/260` `resume` |
| Eingrenzung: Die Inhaltsskript-Seite der Ein-Adress-Eingrenzung ist entfernt (kein Aufrufer). `chrome/background.js` (`kadri-scope`) und `chrome/prelude.js` bleiben unverändert, aber ruhend. | `src/170`, `src/230`, `src/180` (auf `85cc6d0` zurück) |
| Diagnose: „Natives Laden: gesperrt (H2)“ mit Grund und Hinweis auf „nur ansehen“. | `src/280` |

**Kein stiller Ersatzabruf, kein neues Laden über die Seite nach Schutzfehlern:**

- Nach der Ablehnung bleibt das Seitenelement unberührt (P, H-Schließen).
- Es gibt keinen weiteren Probeabruf nach dem Schließen (H: `probesAfter` = 0).

### 1.3 Spiegelung: laufendes Seitenelement vs. von Kadri ausgelöstes Laden

| Fall | Messung |
|---|---|
| **K1 / K7, Kontrolle ohne Kadri-Aktion:** gleiche Seite, gleiche Wartezeit, kein Tipp | Das Original spielt seine eigene HLS-Liste. 0 Abrufe an Fall-Adressen, 0 Regeln. Die Zuordnung „nativer Abruf an Fall-Adresse = Kadri“ ist damit belegt. |
| **V, laufendes Original, gleiches Origin:** gespiegelt | Kadri-Knöpfe „Wiedergabe“ und „10 s vor“ (echte Klicks) ändern das Original nicht: Es spielt weiter, ohne Sprung, mit 0 nativen Abrufen. |
| **P, Seite hält ihr Video beim Tipp an:** Netzadresse, gleiches Origin | Kadri startet es nicht: bleibt angehalten, Zeit steht, 0 native Abrufe, Hinweis. |
| **H, Schließen nach kontrolliertem HLS** | Das von Kadri angehaltene Original mit Netzadresse wird nicht wieder gestartet. Keine Probe, keine Abrufe des Originals nach dem Schließen. |

## 2. Nachweise nach Auftrag

| Fall | Stand | Ergebnis | Datei |
|---|---|---|---|
| **N6/N7 an `638ba06`** | rot (Referenz) | Die vorhandene Messung ist in `638ba06` gesichert (`h2-native-media-throttle/ergebnisse/rollen-behebung-*.txt`: N6 Wiederlesen + 1 Variante, N7 Wiederlesen + 4 Stücke). Mit dem neuen Prüfer reproduziert: N6 `hls-entry 1, reread 1, variant 1`; N7 `hls-entry 1, reread 1, segment 4`. | `b-schutz-638ba06-testbau.txt` |
| **N6/N7 am neuen Stand** | **PASS** | Je 0 native Varianten- und Stückabrufe. Ausgelöst wurde der Vorgang durch einen echten Tipp; am Server ist Kadris Probe (`probe-own/a: 1`) zu sehen. Sichere Entscheidung: Hinweis „Dieses Video lässt sich hier nicht im eigenen Player zeigen“, die Seite spielt weiter. | `b-schutz-behebung-testbau.txt` |
| Weiterleitung, pair, twin, Startadresse als Variante, Vorschau parallel (N2, N3, N3b, N4, N5, N8) | **PASS** | Je 0 native Abrufe, 0 Regeln, kein abgewiesener Versuch. **Vorbedingung geändert:** Die alten Prüfer (`test_h2n_native_roles_ext`, `test_h2_media_scope_ext`, Audit `produkt.py`) setzen eigenes natives Laden voraus und enden dort als INVALID bzw. mit einer FAIL-Positivkontrolle. Gleichwertige messbare Gegenprobe sind dieselben Serverszenarien mit dem Kriterium „0 native Abrufe“. Eine gemeinsame Nutzung einer Freigabe ist nicht möglich, weil es keine Freigabe mehr gibt. | `b-schutz-*.txt`, `alte-pruefer.txt`, `audit-produkt.txt` |
| Positivkontrollen | **PASS** / Verlust | Kontrolliertes HLS spielt (blob:, Stücke nur über den bewachten Loader). Eine MediaSource-Seite wird steuerbar gespiegelt (Start, Spulen, Pause/Weiter, Wiederöffnen). **MP4 im eigenen Player: verloren** (§3, getrennt berichtet). | `b-schutz-behebung-testbau.txt`, `mp4-funktion-*.txt` |
| Drossel | **PASS** | `h2n_throttle_store_check` 41/41. `drossel.js` gibt unverändert „zugelassen: false“, Exit 0. | `audit-drossel.txt` |
| Testintegrität | **PASS** | 8/8 Gegenmutationen erkannt (§2.1). Historische FAIL, INVALID und „nicht erkannt“ aus Lauf 1 bleiben festgehalten. | `b-mutationen.txt` |

Der neue Modell- und Bestandsprüfer `tests/h2b_native_decision_check.js` besteht **33/33** (`b-modell-behebung.txt`). Er prüft:

- `origDriveOk` mit 11 Attrappen-Elementen: Netzadresse mit `.mp4` und geladen → nicht steuerbar; `blob:`/`srcObject` geladen → steuerbar; `readyState 0`, Lesefehler und kein Element → nicht steuerbar. Für das Userscript bleibt das Verhalten unverändert.
- den Bestand **aller** Quellzuweisungen und Start-/Sprungstellen in `src/`. Jede trägt ihre Wache; eine neue, unbekannte Stelle ergibt FAIL.
- die gebauten Fassungen `dist/chrome`, `dist/firefox` und `dist/test`: `__KADRI__ = true` → gesperrt.

Er ersetzt `tests/h2n_scope_model_check.js`, das den nun entfernten Abschnitt prüfte und mit diesem Stand entfernt ist (letzte Ausgabe in `alte-pruefer.txt`).

### 2.1 Gegenmutationen (`werkzeuge/mut_b.py`)

Je Mutation: Kopie, Neubau, benannte Prüfer.

| Mutation | Erkannt durch |
|---|---|
| B-M1 `NATIVE_NET_START = true` | Browser N1, N6, N7 |
| B-M2 Wache im Dateizweig entfernt | Browser N1, N6, N7 |
| B-M3 `origDriveOk` immer wahr | Browser H (Schließen), P |
| B-M4 `origStartGuard` ohne Steuerbarkeitsprüfung | Browser H |
| B-M5 `resume` ohne Steuerbarkeitsprüfung | Modell (Browser: nicht erreichbar, siehe unten) |
| B-M6 `M()` steuert wieder das Original | Browser V |
| B-M7 Spiegeln startet angehaltenes Netz-Original | Browser P |
| B-M8 `prevDirectOk` ohne Sperre | Modell (Browser: nicht beobachtbar, siehe unten) |

Lauf 1: B-M5, B-M7 und B-M8 wurden nicht erkannt. Die Gründe stehen in `b-mutationen.txt`:

- **B-M7:** Die Vorbedingung von P war zu schwach. P ist jetzt verschärft: Die Seite meldet ihr eigenes Anhalten.
- **B-M5:** Der Pfad ist im Browser nicht erreichbar. Nach der HLS-Probe ist der Typ nicht `claimed-file`, und `may()` prüft vor jedem Start erneut.
- **B-M8:** Der Vorschaupfad ist nur beim Facebook-Spiegeln erreichbar. Sein Bild schlägt schon an `638ba06` fehl (kein Dateibeleg).

B-M5 und B-M8 erkennt der Modell- und Bestandsprüfer.

## 3. MP4-Funktion in der echten Produktoberfläche

Prüfer `tests/test_h2b_mp4_function_ext.py`:

- **Aufbau:** Produktbau `dist/chrome` (geschlossenes Shadow-DOM), echte Mausklicks an per CDP ermittelten Knopflagen, Zustand über CDP, synthetische MP4 40 s VP9/Opus.
- **Sicherheitsinvariante:** Kadris Hauptelement trägt nie eine Netzadresse.
- **Der Serverzähler ist hier nur Information:** Chromium teilt den Medienpuffer zwischen Elementen derselben Adresse. An `638ba06` sah der Server den nativen Ladevorgang des eigenen Players deshalb meist nicht.

| Fall | `638ba06` | neuer Stand: Klasse | Start | Spulen | Pause/Weiter | Wiederöffnen |
|---|---|---|---|---|---|---|
| R1 reguläre MP4, fremdes Origin, ohne CORS | eigener Player, alles ja | **Seite spielt (Start gesperrt)** | nein | – | – | gesperrt |
| R2 dito, Element `crossorigin` + CORS | eigener Player, alles ja | **Spiegel nur ansehen** | ja | nein | nein | ja (nur ansehen) |
| R3 reguläre MP4, gleiches Origin | eigener Player, alles ja | **Spiegel nur ansehen** | ja | nein | nein | ja (nur ansehen) |
| R4 MP4 mit Index am Ende, fremdes Origin | eigener Player, alles ja | **Seite spielt (Start gesperrt)** | nein | – | – | gesperrt |
| L1 nur mit Anmeldung, fremdes Origin (same-site) | eigener Player; Wiederöffnen: Seitenvideo blieb angehalten | **Seite spielt (Start gesperrt)** | nein | – | – | gesperrt |
| L2 nur mit Anmeldung, gleiches Origin | eigener Player, alles ja | **Spiegel nur ansehen** | ja | nein | nein | ja (nur ansehen) |
| S1 MediaSource-Seite (blob:) | Spiegel steuerbar, alles ja | **Spiegel steuerbar** | ja | ja | ja | ja |
| H1 HLS-Seite | eigener Player (hls.js), alles ja | **eigener Player** | ja | ja | ja | ja |

Sicherheitsinvariante: neuer Stand 8/8; `638ba06` 2/8 (R1–R4, L1, L2: Hauptelement mit http-Quelle).

**Verlorene MP4-Wege (getrennt aufgeführt):**

1. Reguläre MP4 im eigenen Player: Start, Spulen, Pause/Weiter, Wiederöffnen, Qualitäts- und Quellwechsel. Zusätzlich die Vorschau aus der Datei.
2. MP4 nur mit Anmeldung (Sitzungsbeleg aus H1): **nicht abspielbar**. Die angemeldete Probe läuft weiterhin (Ergebnis unbenutzbar, §8).
3. Der Facebook-Eigenplayer mit fertiger MP4 (`test_fbown`: zusätzliches FAIL). Die beiden Vorschaubild-FAILs gab es schon an `638ba06`.
4. Der direkte Helper-Download gebunden an die laufende eigene Datei (`test_helper` 17/18: „keine speicherbare Quelle“). Download-Wege über das Seitenvideo bleiben.
5. Wo die Wiedergabe bisher als Zugang diente: Untertitel, Speichern aus dem Player und Diagnose-Rücksetzung im MP4-Player.

**Verbleibender Nutzen:**

- HLS-Seiten im eigenen Player voll.
- MediaSource-/Stream-Seiten (die meisten großen Plattformen) gespiegelt und steuerbar.
- Netzadressen an gleichem Origin bzw. mit CORS gespiegelt, nur ansehen: Kadri-Rahmen und Bild-in-Bild-Knopf (`test_fbown` „auch beim Spiegeln Bild-in-Bild“ OK); Bedienung wirkt nicht.
- Fremdes Origin ohne CORS: nur ein Hinweis, das Seitenvideo läuft unverändert.

## 4. Prototyp (c): kontrollierter MP4-Weg ohne natives Laden

Ort: `h2-sichere-wiedergabe/prototyp/`. Er ist **nicht** im Kandidaten: nicht in `src/`, nicht gebaut.

`mp4ctl.js`:

- Bytes nur per `fetch` mit Range im Seitenkontext, `credentials: 'same-origin'`. Das ist dieselbe Netzlage wie Kadris eigene Probe, ohne privilegierten Weg.
- **Bytekontrolle vor jeder Übergabe:**
  - `ftyp` am Anfang, nur erlaubte Box-Typen, Box-Grenzen innerhalb der Datei;
  - Codec-Allowlist; `stts`/`stsz`/`stsc`/`stco` konsistent, alle Proben in der Datei;
  - jede Antwort 206 mit passender `Content-Range` und unveränderter Gesamtgröße, Endadresse nach dem ersten Abruf festgehalten;
  - fragmentiert: jedes `moof` mit bekannter Spur, `mdat` direkt dahinter, passend zum Index.
- **Zwei Wege nach MediaSource:**
  - progressive MP4, `moov` vorne oder hinten → Umpacken in fMP4: Init + `moof`/`mdat` je Keyframe-Abschnitt, Proben-Bytes je Abschnitt in einem begrenzten Range-Abruf;
  - fragmentierte MP4 → Durchreichen je `moof`/`mdat`.
- **Spulen** über einen Keyframe-Index: progressiv `stss`, fragmentiert `mfra`/`tfra`, ohne `mfra` schrittweises Lesen der `moof`-Köpfe.
- **Begrenzt:** Puffer voraus 6 s und zurück 3 s (im Prüfer), Range höchstens 1 MiB, `moov` höchstens 8 MiB. Es werden keine ganzen Dateien geladen.
- **Abbruch** über `AbortController` beim Spulen und Schließen. Die einzige Quellzuweisung ist `blob:` der eigenen MediaSource. Es gibt keinen Rückfall auf die Originaladresse.

Prüfer `pruefe_prototyp.py` (Chromium ohne Erweiterung, Ressourcentypen per CDP) – **24/24** (`prototyp.txt`):

| Fall | Ergebnis |
|---|---|
| C1 progressiv, `moov` vorne | Start, Spulen auf 25 s, gepuffert ≤ 10 s, nach ~3 s 194 KB von 548 KB |
| C2 progressiv, `moov` hinten | Start (`moov` über Kopfzeilen gefunden), Spulen |
| C3 fragmentiert mit `mfra` | Durchreichen, Spulen über Index (20 Fragmente) |
| C12 fragmentiert ohne `mfra` | Spulen über schrittweises Lesen |
| C4 HLS-Liste als `.mp4`/`video/mp4` | abgelehnt („keine MP4“): genau 1 Abruf, 0 Byte übergeben, 0 `Media`-Abrufe |
| C5 beschädigte Probentabelle | abgelehnt, nichts übergeben |
| C6 Quelle ändert die Gesamtgröße | abgelehnt mitten im Abspielen |
| C7 Abbruch | Schließen während eines gedrosselten Abrufs: Der Server sieht den Abbruch, danach kein Abruf |
| C8 Sitzung am gleichen Origin | Cookie-geschützte Datei spielt |
| C9 fremdes Origin ohne CORS | kein Zugriff → abgelehnt, kein Rückfall |
| C10 fremdes Origin mit CORS und `Access-Control-Expose-Headers: Content-Range` | spielt und spult |
| C10b dito ohne Expose-Header | abgelehnt („Content-Range nicht lesbar“) |
| C11 Server ohne Range | abgelehnt (kein Laden der ganzen Datei) |

Der Prüfer nutzt eine progressive Datei, die er selbst umpackt. Eine Demo mit schon fragmentierten Dateien allein wäre kein Beleg; C3/C12 decken den fragmentierten Weg zusätzlich ab.

**Grenzen:**

- **Fremde Origins:** nur mit CORS und freigegebener `Content-Range`, ohne Cookies. Typische CDN-MP4 **ohne** CORS (Fall R1) und Login-MP4 auf fremdem Origin (L1) deckt der Prototyp ohne privilegierten Netzweg **nicht** ab. Die Probe im Hintergrund dafür zu nutzen, hieße die Sitzungsrechte zu erweitern; das ist nicht beauftragt.
- **Formate:** keine Edit-Listen (Opus-Vorlauf wenige ms), keine verschlüsselten Spuren (`encv`/`enca` stehen nicht in der Allowlist), keine Mehrfachbeschreibungen, keine HEVC/AC-3.
- **Abschnittsgröße:** Ein Keyframe-Abstand über 1 MiB je Abschnitt wird abgelehnt; dafür müsste ein Abschnitt aufgeteilt werden.
- **Inhaltsprüfung:** Der Inhalt der `mdat`-Proben wird nicht über die Struktur hinaus geprüft. Der Decoder lehnt Unsinn ab, und MediaSource löst nie selbst Netzabrufe aus.
- **Nicht gemessen:** große Dateien und lange GOPs, H.264/AAC (diesem Chromium fehlen die proprietären Codecs), Firefox und Mobilgeräte.

**Empfehlung (kein Umbau der Pipeline, keine neuen Rechte):** den Prototyp als zweiten kontrollierten Weg neben hls.js in den Player übernehmen, nur für MP4, deren Bytes Kadri im Seitenkontext lesen darf.

**Erster Meilenstein:**

1. Nur das Hauptelement, gleiches Origin und CORS mit lesbarer `Content-Range`. Start, Spulen, Pause/Weiter, Schließen und Wiederöffnen; keine Vorschau, keine Qualitätswahl.
2. Ablehnung führt zum heutigen Verhalten (Hinweis bzw. Spiegeln), ohne Rückfall.
3. Abnahme mit `test_h2b_no_native_ext` (unverändert 0 native Abrufe), `test_h2b_mp4_function_ext` (R2, R3, L2 und CORS-R1 zurück auf „eigener Player“) sowie dem Prototyp-Prüfer als Unit-Ebene; dazu Gegenmutationen gegen die Bytekontrolle.

Die Vorschau kann danach mit demselben Controller und sehr kleinem Puffer folgen. Fremde Origins ohne CORS und Login-MP4 auf fremdem Origin bleiben ohne Sitzungsrechte-Entscheidung beim heutigen Verhalten.

## 5. Vergleich `638ba06` ↔ neuer Stand – Befunde getrennt

| Klasse | Befund |
|---|---|
| **Sicherheitswirkung** | Von Kadri ausgelöste native Abrufe: rot (N1–N8, darunter N6 1 Variante, N7 4 Stücke) → 0. Eingrenzungsregeln: aktiv → keine. Original mit Netzadresse: Kadri startete bzw. verstellte es (H, P FAIL an `638ba06`) → nie. Testbau `638ba06`: 3/14 PASS; neuer Stand 15/15. |
| **Funktionsverlust (real)** | MP4 im eigenen Player (R1–R4, L1, L2); Login-MP4; Facebook-Eigenplayer mit MP4; Helper-Direktdownload aus dem laufenden Player; MP4-Vorschau; Spulen und Pause beim Spiegeln von Netzadressen (nur ansehen). |
| **FAIL (Funktion)** | Bisherige Prüfer mit MP4-Positivkontrolle: `test_basic` 6/7, `test_attack` 7/8, `test_facebook` 5/6, `test_fbown` 10/13 (2 davon Bestand), `test_helper` 17/18, `test_h1_trusted_tap_ext` 7/10, `test_p0a_auth_nogo_ext` 15/19, `test_p0a_auth_type_probe_ext` 26/33, `test_p0a_nocors_extension` 1/2, `test_p0a_auth_prod_ext` 5/6, `test_h2_media_scope_ext`, `test_h2n_native_roles_ext` 0/2. Alle FAIL-Zeilen sind „eigener Player dekodiert/setzt Quelle“ bzw. Folgen davon (§6). Die negativen Schutzaussagen dieser Prüfer bleiben PASS. |
| **INVALID (Vorbedingung)** | Wo der eigene MP4-Player Zugang zur Prüfung war: `test_h1c_download_contract_ext` 7, `test_h1_cookie_context_ext` 2, `test_h1n_redirect_ui_ext` 6, `test_p0a_auth_type_probe_ext` 1, `test_p0a_auth_prod_ext` 1, `test_h2n_native_roles_ext` 8, `test_h2_media_scope_ext` 2. Audit `produkt.py`: alle Fälle. Audit `kontext.js`: Abschnitt entfernt. **Über diese Schutzaussagen (H1-Downloadvertrag, Cookie-Kontext, Weiterleitungs-UI) ist am neuen Stand über die Oberfläche nichts gemessen.** Ihre Code-Pfade sind unverändert; die zugehörigen Node-Prüfer sind PASS. |
| **Abbruch ohne FAIL** | `test_mp4`, `test_metadata_seek`, `test_h1f_diag_reset_ext`: Zeitüberschreitung beim Warten auf den eigenen MP4-Player (Vorbedingung). **MP4-Datenschutz (`test_mp4`, 143/143 an `638ba06`) ist am neuen Stand nicht gemessen.** |
| **Nicht gemessen** | Firefox im Browser (statisch gesperrt), Userscript im Browser (statisch unverändert), große MP4 im Prototyp, Mobilgeräte. |

## 6. Regression

Begründung: `src/170`, `src/230` und `src/260` liegen in allen Player-Pfaden. Gelaufen sind 85 Browser- und Python-Prüfer, jeder in einem eigenen Netz-Namespace, 3 parallel, auf dem Testbau des endgültigen Stands. Das sind die 82 der Vorrunde plus `test_h2n_native_roles_ext`, `test_h2b_no_native_ext` und `test_h2b_mp4_function_ext`. Dazu kommen alle `tests/*_check.js`. Dateien: `regression.txt` (mit Einordnung), Auszüge der abweichenden Prüfer in `regression-roh-auszug/`, `node-pruefer.txt`.

| | Ergebnis |
|---|---|
| Unverändert zu `638ba06` | Alle Prüfer ohne MP4-Eigenplayer-Bezug: DASH-, HLS-, Download-, Mandanten-, Weiterleitungs-, Worker-, Popup- und Frame-Prüfer. Darunter `test_hls` 24/24, `test_h1n_redirect_boundary_ext` 300/300, `test_redirect` 22/25 (dieselben 3 FAIL wie die Basis), `test_h1f_bfcache_ext` 45 + 9 INVALID wie die Basis. Liste: `regression.txt`. |
| Abweichend | ausschließlich die in §5 genannten Prüfer, jeder mit derselben Ursache (eigener MP4-Player) |
| Neu | `test_h2b_no_native_ext` 15/15, `test_h2b_mp4_function_ext` 8/8 |
| `s4a_dash_player_matrix` | 244/323 wie `638ba06`; ohne vollständige Fixtures nicht vergleichbar. Einzeln nachgefahren, weil der Gesamtlauf vorher das Zeitlimit der Sitzungsumgebung erreichte. |
| `tests/*_check.js` | **43/43 mit Exit 0** (`h2b_native_decision` 33/33, `h2n_throttle_store` 41/41, `h2_scope_bg` 18/18, `h2_scope_hook` 13/13, `h2_probe_throttle` 27/27, `guard_check` 27/27, `ff_net_check` 19/19). `h2n_scope_model_check` ist mit diesem Stand entfernt, weil er den entfernten Abschnitt prüfte; vor dem Entfernen brach er mit „Abschnitt fehlt“ ab. `diag_privacy_check`: Die Attrappen-Umgebung kennt die neue Konstante (`NATIVE_NET_START: false`); das Kriterium ist unverändert. |
| `h1t_tenant_boundary` | Bauvarianten protokolliert, dieselben Artefakte je Zeile: `--test` → Basis 27/27, neu 27/27. `--test --test-firefox` → Basis 28/28, neu 28/28. Das Audit nannte 28, weil `dist/test-firefox` vorhanden war. Keine neue H1/H3-Vollabnahme. Datei: `h1t-varianten.txt`. |

## 7. Userscript und andere Plattformen

| Bau | Verhalten |
|---|---|
| Userscript | `IS_KADRI` ist falsch, also `NATIVE_NET_START` wahr. `origDriveOk` ist immer wahr, `prevDirectOk` = `prevTypeOk`, `M()` wie bisher, der Dateizweig lädt wie bisher (in `638ba06` war die Eingrenzung dort ohnehin aus). Das Verhalten ist identisch; P2-1 bleibt dort **offen**, wie im Audit. Keine neue Freigabe. |
| Firefox-Erweiterung | gesperrt wie Chrome, weil das Fähigkeitsbild unklar ist. MP4-Verlust auch dort. Nicht im Browser gemessen. |
| Chrome-Erweiterung | §1–§3 |

## 8. Offene Produktentscheidung

Der sichere Kandidat **verliert die MP4-Wiedergabe im eigenen Player**, darunter Login-MP4 und den Facebook-Eigenplayer mit MP4. Zu entscheiden ist:

1. **Annehmen** des Funktionsverlusts für den nächsten internen Kandidaten. Die MP4-Wege bleiben „Seite spielt“ bzw. „Spiegel“.
2. **Meilenstein (c)** wie in §4 beauftragen: MP4 an gleichem Origin und mit CORS kommt zurück, ohne natives Laden und ohne neue Rechte.
3. **Sitzungsrechte** für fremde Origins ohne CORS und für Login-MP4 auf fremdem Origin. Das ist eine eigene Entscheidung (Ausweitung des Probenwegs zu einem Medienweg) und hier nicht beauftragt.

Folgepunkte unabhängig davon:

- Die angemeldete Probe (`probe-ext`) läuft für Login-MP4 weiterhin, obwohl ihr Dateibeleg nicht mehr abspielbar ist. Empfehlung: Sie gehört mit der Entscheidung oben überprüft (unnötiger angemeldeter Abruf); hier nicht geändert, um H1-Verhalten nicht zu verschieben.
- Die H1-Oberflächenprüfungen, die über den MP4-Player liefen (§5 INVALID), brauchen einen neuen Zugang (z. B. HLS-Fixture) für eine künftige Wiederabnahme.

## 9. Wiederabnahme (kürzeste Befehle)

Aus der Wurzel des Arbeitsbranches. Die Loopback-Hülle ist wie im Audit-README (`loopback_test`; als Skript `NS_WRAP`). Die Vergleichsbasis wird mit `git worktree add <dir> 638ba06 && (cd <dir> && node tools/build.js --test)` bereitgestellt.

```bash
node tools/build.js --test
node tests/h2b_native_decision_check.js                                             # 33/33
node tests/h2n_throttle_store_check.js ; node <audit>/drossel.js                     # 41/41 | „zugelassen: false“
(cd tests && loopback_test python3 -u test_h2b_no_native_ext.py)                     # 15/15
(cd <dir>/tests && cp <repo>/tests/test_h2b_no_native_ext.py . && loopback_test env KADRI_EXT=<dir>/dist/test python3 -u test_h2b_no_native_ext.py)  # 638ba06: 3/14, N6 1 Variante, N7 4 Stücke
node tools/build.js --test && (cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2b_mp4_function_ext.py)  # 8/8 + Tabelle
NS_WRAP=<loopback-huelle.sh> python3 docs/handoffs/h2-sichere-wiedergabe/werkzeuge/mut_b.py              # 8/8
(cd tests && loopback_test python3 -u ../docs/handoffs/h2-sichere-wiedergabe/prototyp/pruefe_prototyp.py) # 24/24
for v in --test "--test --test-firefox"; do node tools/build.js $v && node tests/h1t_tenant_boundary_check.js | tail -1; done  # 27 | 28
```

## 10. Vertraulichkeit

Die Nachweise sind bereinigt:

- Pfade sind durch `<repo>`, `<scratch>`, `<pruefer>`, `<chromium>`, `<home>` und `<tmp>` ersetzt.
- JAVA-Hinweiszeilen sind entfernt.
- Es gibt nur synthetische Hosts, Cookies und Medien (`tests/web/h2b`, mit FFmpeg aus Testbild und Sinuston erzeugt) und keine Zugangsdaten.

Geprüft per Suche über den gesamten Diff `638ba06..HEAD` nach Pfaden, Kontodaten und Kennungen der Sitzungsumgebung.
