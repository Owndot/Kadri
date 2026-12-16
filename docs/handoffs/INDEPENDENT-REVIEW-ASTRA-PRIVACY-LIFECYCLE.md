# Unabhängige Prüfung – Astras Datenschutz- und Lifecycle-Paket (`dev/privacy-lifecycle`)

**Rolle:** Independent Software Architect / Quality Reviewer (kein Implementierer).
**Prüfdatum:** 2026-12-16.
**Geprüft:** die veröffentlichte Implementierung auf `Owndot/Kadri`, Branch `dev/privacy-lifecycle`, nicht nur Astras Zusammenfassung.
**Nachweise:** [`audit-astra-privacy-lifecycle-review/`](audit-astra-privacy-lifecycle-review/README.md). Alle Zahlen stammen aus eigenen Läufen in einem frischen Klon.

## Entscheidung

### **CONDITIONAL – offene Nachweise/Korrekturen**

- **Was das Paket leistet:** Es verbessert den Datenschutz des Diagnosedialogs nachweisbar und deutlich. Die anonyme Fassung ist jetzt Standard. Die Vollfassung lässt nur noch Herkunft und Pfad stehen. Kein Ersatz-Textfeld wird mehr ins Seiten-DOM geschrieben, und das Aufräumen bei pagehide, BFCache und Player-Schließen ist echt belegt.
- **Regressionen:** Ich habe in dem, was ich ausgeführt habe, keine Regression gefunden. Alle Prüfungen, die an der Spitze nicht grün sind, scheitern an der Basis `8108afd` identisch.
- **Warum kein NO-GO:** Es gibt keinen blockierenden Befund im Paket.
- **Warum kein PASS:**
  1. Zwei funktionale Mängel am Dialogzustand bestehen weiter (F-01, F-02). Sie waren an der Basis schon vorhanden, sind aber genau der Bereich, den das Paket härten soll.
  2. Die Wartbarkeit über `tools/sync-src.sh` ist nicht abgesichert (F-05).
  3. Pflichtnachweise auf echtem Firefox und Android/Touch fehlen. Sie wurden weder von Astra noch von mir ausgeführt.
  4. Die volle Regression enthält vier nicht grüne Programme. Sie sind nicht dem Paket zuzuordnen, zählen aber nicht als PASS: „kein globales PASS bei ausgelassenen oder nicht grünen Pflichtläufen“.
- **Geltungsbereich:** Alles, was hier „bestanden“ heißt, gilt nur für **Desktop-Chromium (Chrome for Testing 158, Linux, xvfb)**.

**H1 bleibt NO-GO**, gemäß dem unabhängigen Audit `eb50d217fb77d02f10e130a70867fba03c77e242`, Befund A2-1: Credential-Abfluss über eingebettete öffentliche PSL-Endungen in `chrome/`/`firefox/background.js`.
- Dieses Paket ist **keine H1-Korrektur und keine H1-Abnahme**. Es berührt `background.js`, `rules.json`, die Manifeste und `tools/` nicht; deren Bytes sind von Basis zu Spitze gleich.
- P0-A/P0-B-Verträge und Gates 2–4 bleiben unverändert. Es wird keine Freigabesperre geöffnet, und das hier ist keine Produktfreigabe.
- Der bekannte H1-Fehler wird nicht als Regression dieses Pakets gezählt.

### Bedingungen für ein späteres PASS des Pakets

1. **F-01 korrigieren:** Zwischenablage, Feld und Status müssen auch bei verzögerten Schreibvorgängen übereinstimmen.
2. **F-02 korrigieren:** Ein veralteter Vollbericht darf nach SPA-Wechsel, Zurück oder Quellenwechsel nicht als aktuell erscheinen.
3. **F-05 absichern:** `tools/sync-src.sh` gegen Löschen oder Zurücksetzen der Paketänderungen schützen, oder den Upstream nachziehen.
4. **Gerätenachweise nachholen:** echter Firefox (Desktop und Android) sowie Android-Touch für Öffnen, Kopieren, verweigerte Berechtigung, Schließen und BFCache.
5. **Prüfer nachschärfen:** Regressionstests für 1 und 2 ergänzen. `test_diag_prod_ext.py` so schärfen, dass er die Basis unterscheidet (F-04).

## 1. Identität und Integrität (Schritt 1)

Nachweis: `ergebnisse/01-identitaet-integritaet.txt`, `02-build-identitaet.txt`.

| Gegenstand | Erwartet | Befund |
|---|---|---|
| Basis | `8108afd866edf2d180d373acc0c4a64568a9bc70` | bestätigt; Merge-Basis der Spitze |
| Implementierung | `b67624ee98c8a8d5ceec3abde14547bbd83c2b30` | bestätigt; Baum `4c577206…`; 16 Dateien, +273/−66 |
| Bericht | `a6e734bcab8b47a9895fe5b986f4022815552774`, Baum `67e431c4bd82d8b2757717347877cb0e503e0eb8` | bestätigt; fügt nur `ENTWICKLUNG.md` und `docs/diagnose-datenschutz.md` hinzu (+134) |
| Übergabespitze | `5ed0583` | `5ed05838c85f6e1ff675f5696b78d6413293535d`, Baum `4aea0f0c…`; 3 Commits vor, 0 hinter der Basis |
| Übergabecommit | nur Doku | 64 neue Dateien, ausschließlich unter `docs/handoffs/astra-privacy-lifecycle/`; keine Produktänderung |
| Gesamtdiff Basis → a6e734b | – | 18 Pfade, +407/−66; `chrome/`, `firefox/`, `channel/`, `tools/`, `vendor/`, `.github/`, `package.json` unverändert |
| Prüfsummen der Übergabe | – | 63/63 OK; Testprotokolle 53/53; `Index.csv` 49/49 (Größe und SHA-256) |
| Originalpaket | – | Bericht, PDF, ZIP, LESEN.md und Diff stimmen mit ihren Hashes überein. Das ZIP entspricht dem entpackten Ordner (54 Dateien). Der Diff ergibt, auf den Basisbaum angewendet, genau `67e431c4…`. Das Bundle fehlt wie angekündigt. |
| Build | deterministisch | Zwei Builds sind bytegleich. Zwischen Basis und Spitze unterscheidet sich nur `content.js`; `manifest.json`, `background.js` und `rules.json` sind bytegleich. Produkt- und Testfassung unterscheiden sich nur durch die zwei dokumentierten Ersetzungen (offenes statt geschlossenes Shadow-DOM, Testbrücke). |

Einziger Unterschied nach den Läufen: Chromium legt `_metadata/` selbst an. Die ausgelieferten Dateien bleiben unverändert.

**Ergebnis Schritt 1: bestätigt, keine Abweichung.**

## 2. Architektur und Codequalität (Schritt 2)

### 2.1 Datenfluss im Diagnosedialog (`src/280-diagnose.js`)

| Baustein | Beurteilung |
|---|---|
| `diagUrl` (Z. 31) | **Richtig gewählt:** ein zentraler Filter, der aus URL-Inhalten nur Herkunft und Pfad behält. Er entfernt `;params`, Benutzerinfo, Query und Fragment. `blob:` wird zu `blob:`, andere Schemata zu `-`. Eigene Grenzfallprüfung `url_edge_check.js`: **34/34**. **Bewusst bleiben stehen:** Pfadsegmente (also auch IDs oder Tokens im Pfad), prozentkodiertes `%3F`, kurze IDs. Das ist dokumentiert, aber nicht anonym (F-07). |
| `urlTail` | `'…' + diagUrl(u).slice(-n)`. Die Kürzung läuft erst **nach** dem Filtern, sodass keine Query über den Schnitt sickert. Kosmetisch: Bei kurzen Pfaden wiederholt sich der Host (F-10). |
| `typeShort` (Z. 40) | Typ aus `mediaTypeOf` (hls/dash), sonst Endung des gefilterten Pfads. Keine Typprobe und kein Netz. Bei geprüften Dateien ohne Endung erscheint „?“ (F-11). |
| `maskUrls` (Z. 48) | Regex über Freitext. Er bleibt als zweite Linie nötig, weil Freitextfelder aus Altpfaden URLs enthalten können. Die Bestandsaufnahme zeigt kein verbleibendes Rohfeld; strukturell garantiert ist das aber nicht (F-12). |
| `diagAnon` (Z. 229) | Kapselt `buildAnonReport` und `anonScrub` und wirft nie. Die anonyme Fassung ist jetzt der Standard: beim Öffnen, bei Langdruck (`src/100:380`), beim Frame-Relay (`src/035:129`) und im Ersatzpfad `openDiag`. Klare Verbesserung. |
| `fullReport` (Z. 329) | `diag(v, resolve(v)) + videoReport()`. Er wird nur bei `e.isTrusted === true && box.isConnected` erzeugt (Z. 317). Echt geprüft: Ein synthetischer Klick erzeugt keine Vollfassung. |
| Entfernte Freitext-Fehler (`src/060`, `070`, `080`, `270`) | Rohe `e.message`-Ausgaben sind durch feste Texte ersetzt. Das ist richtig und reduziert die Stellen, an denen URLs in die Diagnose geraten können. |

### 2.2 Zwischenablage

- `copyReport` (Z. 297–315) verwendet nur `navigator.clipboard.writeText`. Das Ersatz-Textfeld im Seiten-DOM samt `execCommand` ist entfallen.
- **Abgelehnte Berechtigung:** Status „Bitte den markierten Text manuell kopieren“, Text im Dialog markiert, kein Feld im Seiten-DOM, Zwischenablage unverändert (OWN-D1–D5). An der Basis schrieb `execCommand` trotz Ablehnung in die Zwischenablage, und D1/D3/D4/D5 scheiterten. Damit ist ein vorbestehender Datenschutzmangel **behoben**.
- **Schwachstelle:** Der Zähler `selection` schützt nur den *Status*, nicht den *Inhalt* der Zwischenablage. Ein verzögerter Schreibvorgang für die Vollfassung kann nach einer späteren anonymen Auswahl abschließen. Endzustand ist dann: Zwischenablage = Vollfassung, Feld = anonym, Status „Anonymisierte Diagnose kopiert“ (OWN-C3, **F-01**). Das widerspricht genau der Zusage, die der Kommentar in Z. 295 macht. Bei schnellen Wechseln im echten Browser ohne Verzögerung ist der Zustand konsistent (OWN-C1/C2).
- Der allgemeine Pfad `copyText` (`src/090:154`) behält Ersatzfeld und `execCommand` für Langdruck und Frame-Relay. Er transportiert nur noch die anonyme Fassung, meldet aber „kopiert“, ohne das Ergebnis von `execCommand` zu prüfen. Das ist vorbestehend und bewusst unverändert (F-06).

### 2.3 Lifecycle

- **Ein Dialog pro Dokument:** `closeDiag` leert das Textfeld vor dem Entfernen (Z. 275–280).
- **Aufräumpunkte:** erneutes Öffnen, Schließen, `pagehide` (Z. 281) und Player-Aufräumen (`src/130:140`, `st.cleanup.push(() => closeDiag(wrap))`).
- **Echt geprüft:**
  - BFCache mit echter Navigation und echtem Zurück: **3/3 in Produkt- und Testfassung**. Das Dokument kommt aus dem BFCache (`persisted=true`), kein Dialog ist sichtbar, das alte Textfeld ist getrennt und leer. An der Basis ist das Ergebnis 2/3, der Dialog überlebt dort die Wiederherstellung.
  - Player schließen: H2 OK. An der Basis FAIL.
- **Behälter:** im Player bzw. Vollbild `vp.wrap`, sonst `root`. Im Vollbild ist der Dialog sichtbar und per Treffertest bedienbar (OWN-H1; an der Basis FAIL). Er verdeckt dabei aber die Bedienelemente des Players (F-09).
- **Lücke:** Kein Aufräumen oder Markieren bei SPA-Navigation (`pushState`), Zurück per `popstate` oder Quellenwechsel des Videos. Der alte Vollbericht bleibt samt Status „Vollständige Diagnose kopiert …“ stehen (OWN-F1, **F-02**). Ein neuer ausdrücklicher Klick liefert den aktuellen Stand (OWN-F2; an der Basis FAIL). Das Download-Blatt behandelt `popstate` und Escape bereits; der Diagnosedialog ist damit inkonsistent.

### 2.4 Seiteneffekte beim Öffnen

- **Netz:** Beim Öffnen und bei beiden Kopierwegen messe ich **0 Anfragen** an den Loopback-Server (OWN-A5); die Basis ebenfalls 0. Die Zwischenablage bleibt beim Öffnen unverändert (OWN-A2).
- **Interner Zustand:** Code-seitig läuft `diagAnon` über `diagFrameSources` → `pageDlOptions` → `playerSources` → `resolve` → `checkNav`/`dashNavMark` und die Registry-Beobachter (`mediaObserveFor`, `pageDlObservePlaying`, `dashObserveFor`). Das Öffnen ist also nicht rein lesend für den internen Zustand. Es löst aber weder `fetch` noch eine Typprobe aus (`mediaProbe` nur in `src/170`/`src/260`). Vorbestehend (F-08).
- Die Abrufe mit Zweck `'diagnose'` in `src/080:176/214` gehören zum Helfer-Download-Vergleich, nicht zum Dialog.

### 2.5 Wartbarkeit

- **Lesbarkeit:** Die Änderungen sind klein, lokal und gut kommentiert.
- `h()` übersetzt Textkinder selbst. Die entfernten `tr()`-Aufrufe an den Knopfbeschriftungen sind deshalb korrekt.
- **`tools/sync-src.sh` (F-05):** Das Skript macht `rm -f src/*.js && cp $SRC/src/*.js src/`. Der Userscript-Upstream (`video-assistent-helper`, `main` und `6e553fc`) ist auseinandergelaufen:
  - Ihm fehlen `035`, `038`, `039`, `045`, `046`, `065-media-registry`, `105` und `125`.
  - Keine der geänderten `src`-Dateien stimmt mit Basis oder Spitze überein.
  - Ein Sync würde Teile löschen und das Paket zurücksetzen.

  Vorbestehend, aber für die spätere Integration dieses Pakets wesentlich.
- **Barrierefreiheit (F-03):** Der Dialog hat kein `role=dialog`/`aria-modal`, das Textfeld kein Label, Escape schließt nicht, und der Fokus wird nicht verschoben. Tastaturbedienung (Tab, Tab, Enter) funktioniert (OWN-E1).

## 3. Eigene Ergebnisse (Schritt 3)

Umgebung (`ergebnisse/00-umgebung.txt`): Node 22.23.5, Python 3.13.18, Playwright 1.63.0, Chrome for Testing 158.0.8127.88, Linux und xvfb, Netz nur Loopback. Astra nutzte Node 24.22.3, Python 3.12.14, Playwright 1.62.0 und CfT 151.0.7922.34.

Helper `Owndot/video-assistent-helper` @ `6e553fcb82b437ce0be487233dd35f41958bade6`, unverändert. Harness-Bibliotheken, DASH- und Shaka-Player stimmen mit den Pins in `P0B-EVIDENCE-NOGO-FIXES.md` überein.

### 3.1 Entwicklerprüfer, an Basis reproduziert

| Prüfer | Spitze | Basis `8108afd` | Bewertung |
|---|---|---|---|
| `test_diag_privacy.py` | 13/13 | 5/13 | unterscheidet; FAIL-Menge gleich Astras Abschrift |
| `test_detect.py` | 4/4 | 2/3 | unterscheidet. Nenner 3→4: eine Zusicherung hinzugefügt, echter Klick statt stillem `if (b)`. Strenger, nicht schwächer. |
| `test_diag_prod_ext.py` | 4/4 | **4/4** | **unterscheidet nicht** zwischen vorher und nachher (F-04) |
| `diag_privacy_check.js` | PASS | nicht anwendbar (`diagUrl` fehlt an der Basis) | – |

### 3.2 Abschlusslauf und Altprüfer

- **Abschlusslauf: 111/111**, aufgeteilt in 4 + 13 + 4 + 7 + 5 + 61 + 7 + 10.
- **Node:** 35 Prüfprogramme, alle Exit 0; Wächter 26/26 und 28/28 sind enthalten.
- **Firefox-Modell** (simuliert, kein echter Firefox): 200/200 und 20/20.
- Die Mengen überlappen und dürfen nicht addiert werden.
- **Geänderte Altprüfer:**
  - `test_basic` 7/7, `test_streams` 5/5, `test_detect` 4/4.
  - **`test_mp4` 143/143** zweimal: im Einzellauf und in der Vollsuite, mit dem Helper oben.
  - Die R3-Zusicherungen auf die echt geklickte Vollfassung bestehen.
  - Die Umstellung auf echte Klicks und anonyme Vorgaben ist sachgerecht. Eine stille Abschwächung habe ich nicht gefunden.

### 3.3 Eigene unabhängige Prüfungen

Prüfer: `pruefer/`. Beobachtung von außen per CDP mit `pierce`, Treffertest, echter Maus und Tastatur. Einzige Fehlerinjektion: in C3/C4 wird `writeText` verzögert.

| Lauf | Spitze | Basis |
|---|---|---|
| `own_diag_checks.py`, Produktfassung | **22/24**, 1 nicht ausgeführt (G1) | 14/24 |
| `own_diag_checks.py`, Testfassung (mit Player/Vollbild) | **26/28**, 1 nicht ausgeführt (G1) | 15/28 |
| `own_bfcache_check.py`, echter BFCache (deckt G1 ab) | **3/3** Produkt, **3/3** Test | 2/3, 2/3 |
| `url_edge_check.js` | **34/34** | nicht anwendbar |

- **FAIL an der Spitze:** nur OWN-C3 (F-01) und OWN-F1 (F-02). Beide scheitern an der Basis ebenfalls.
- **An der Spitze behoben gegenüber der Basis:**
  - B1: `;param`-Marker sickerten durch.
  - C1/C2: Wechsel war inkonsistent.
  - D1/D3/D4/D5: verweigerte Zwischenablage.
  - F2: neuer Klick zeigte den alten Pfad.
  - H1/H2: Vollbild und Player-Aufräumen.
  - BFCache.

### 3.4 Volle Regression an der Spitze

| Lauf | Ergebnis |
|---|---|
| Vollsuite `tests/test_*.py` | 71 Programme, 66 grün. Ergebniszeilen summiert: **1750/1758** über 70 Programme. |
| nicht grün (an der Basis identisch, Zahlen und FAIL-Namen gleich) | `test_dash_msg` 20/23 (bekannt) · `test_fbown` 11/13 · `test_frame_ui` Absturz im Prüfstand (IndexError bei verschachteltem Frame, nach 29 OK) · `test_redirect` 22/25 (auch die reine Browser-Gegenprobe ohne Kadri scheitert; Umgebungseinfluss von CfT 158 auf SameSite-Cookies wahrscheinlich) |
| `test_h1n_redirect_boundary_ext` | 282/282 + 1 INVALID (keine IPv6-Loopback). Wiederholt mit `H1N_ACCEPT_NO_IPV6=1`: 282/282, IPv6 NICHT GEMESSEN, Exit 0 |
| Playermatrix | 346/346 · p1 5× 11/11 · r2 10/10 |
| H1 Trusted-Tap | 5 Läufe je 10/10, Relais-Positivkontrolle erreicht, kein INVALID |
| P0-A/P0-B-Programme in der Vollsuite | alle grün |
| Kanal/Helper | 13 Programme Exit 0 (browser 34/34, integration 74/74, mutation 53 Mutanten, netguard 4/4, unit 45/45, dash 26/26 + 104/104, download 44/44 + PASS + 143/143, hls 109/109 + 97/97, p4_identity PASS) |
| weitere | `dash_plan_helper_check` 565/565, `exit_contract_check` 29/29, `s3d_dash_page_check`, `p4_device_page_check`, `media_fixture_match` PASS |

Die vier nicht grünen Programme sind nicht dem Paket zuzuordnen. Sie verhindern aber ein globales PASS der Regression.

### 3.5 Nicht ausgeführt (und daher nicht bestanden)

- echter Firefox (Desktop und Android)
- Android- und Touchgerät
- IPv6-Grenzfall
- Prüfer anderer Auditbranches
- Langdruckpfad und Frame-Relay-Kopie im Browser (nur Code gelesen)
- Fehlerpfad, wenn `fullReport` wirft (nur Code gelesen)

### 3.6 Abweichungen zu Astras Angaben

- **Umgebung:** andere Werkzeugversionen (siehe oben). Die Kernzahlen ließen sich trotzdem reproduzieren.
- **`test_diag_prod_ext.py`:** Er besteht auch an der Basis (4/4). Als Nachweis für die Änderung taugt er deshalb nicht.
- **INVALID-Vorlauf:** Einen von Astra erwähnten INVALID-Vorlauf beim H1-Tap habe ich in 5 Läufen nicht beobachtet.
- **`test_mp4`:** Ich habe ihn mit dem gepinnten Helper erstmals vollständig ausgeführt: 143/143.
- **BFCache:** In Astras Läufen wird er nur synthetisch über `pagehide` geprüft. Ich habe ihn erstmals mit echter Wiederherstellung geprüft. Playwright schaltet BFCache standardmäßig ab, und der Testserver sendet `no-store`. Ohne Gegenmaßnahme kann daher kein Prüfer im Repository BFCache belegen.

## 4. Befundmatrix

| ID | Schwere | Ursache | neu / vorbestehend | Funktionen | Nachweis | Empfehlung |
|---|---|---|---|---|---|---|
| F-01 | Mittel | Der Zähler `selection` schützt nur den Status; verzögerte `writeText`-Aufrufe schließen in beliebiger Reihenfolge ab | vorbestehend, **nicht behoben** | `copyReport` (`src/280:297–315`) | OWN-C3 FAIL an Spitze und Basis; C4: Vollfassung landet auch nach Schließen | Schreibvorgänge serialisieren (Kette von Promises) und nach Abschluss die *letzte* Auswahl erneut schreiben, oder Knöpfe während einer Kopie sperren; nach Schließen keine Vollfassung mehr schreiben |
| F-02 | Niedrig–Mittel | Kein Zurücksetzen bei SPA-Wechsel, `popstate` oder Quellenwechsel | vorbestehend, teilweise verbessert (F2, BFCache, Player) | `showDiagBox`, `closeDiag`, `checkNav` | OWN-F1 FAIL an Spitze und Basis | `closeDiag` oder Markierung als veraltet bei `checkNav`-href-Wechsel, `popstate` und `loadstart`; Seite und Zeit im Bericht anzeigen |
| F-03 | Niedrig | Dialog ohne Semantik | vorbestehend | `showDiagBox` | OWN-E1-INFO (kein Escape, kein role) | `role=dialog`, `aria-modal`, Label, Escape, Fokus aufs Feld, Fokus zurückgeben; konsistent zum Download-Blatt |
| F-04 | Niedrig | Prüftiefe | neu (Testzuschnitt) | `tests/test_diag_prod_ext.py`, `test_diag_privacy.py` | 4/4 auch an der Basis; pagehide nur synthetisch | Prüfer schärfen; Tests für Reihenfolge, Ablehnung, Veralten, echten BFCache (eigene Prüfer als Vorlage) |
| F-05 | Mittel (Wartbarkeit) | Upstream auseinandergelaufen; `sync-src.sh` löscht und kopiert | vorbestehend | `tools/sync-src.sh` | Dateivergleich mit Helper `main`/`6e553fc` | Sync sperren oder mit Prüfung versehen (Abbruch bei fehlenden oder abweichenden Teilen), bis der Upstream nachgezogen ist |
| F-06 | Niedrig | Allgemeiner Kopierpfad mit Ersatzfeld im Seiten-DOM; Erfolg nicht geprüft | vorbestehend, bewusst unverändert | `copyText` (`src/090:154`), Langdruck, Frame-Relay | Code | Gleiches Muster wie `copyReport` verwenden; Ergebnis von `execCommand` auswerten |
| F-07 | Info | Vollfassung ist nicht anonym | dokumentiert | `diag`, `videoReport`, `diagUrl` | OWN-B2, URL-Grenzfälle | Warntext nennen lassen: Host, Pfad (inkl. IDs), UA, iframe-Hosts; UA kürzen |
| F-08 | Niedrig/Info | Öffnen läuft durch `resolve`, `checkNav` und Registry-Beobachter | vorbestehend | `diagAnon` → `pageDlOptions` | Code; 0 Anfragen gemessen | Lesenden Pfad ohne Zustandsänderung anbieten |
| F-09 | Info | Dialog in `vp.wrap` verdeckt die Bedienelemente des Players | neu (Folge der Vollbildlösung) | `showDiagBox` | OWN-H2-INFO „verdeckt“ | Platzierung oder Größe im Player anpassen |
| F-10 | Info | `urlTail` wiederholt bei kurzen Pfaden den Host | neu | `urlTail` | URL-Grenzfälle | kosmetisch |
| F-11 | Info | Geprüfte Datei ohne Endung wird als „?“ angezeigt | neu | `typeShort` | URL-Grenzfälle | Registry-Typ verwenden |
| F-12 | Info | `maskUrls` ist eine Freitextgrenze | vorbestehend | `maskUrls` | Bestandsaufnahme ohne Rohfeld | Strukturellen Test ergänzen: alle Zeilen aus `diag()` gegen Marker |

Es gibt keinen blockierenden Befund. Kein Befund ist eine durch das Paket eingeführte Regression.

## 5. Qualitative Bewertung

- **Architektur:** gut.
  - Ein zentraler URL-Filter, die anonyme Fassung als Standard und die Vollfassung nur auf eine echte Geste hin.
  - Kein DOM-Abfall in der Website und ein einziger Dialog pro Dokument.
  - Die Lösung ist klein und gut lokalisiert.
- **Wirksamkeit:** hoch für den Kernzweck, also keine Query, Benutzerinfo, Fragment oder `;param` in Diagnosen und kein Ersatzfeld im Seiten-DOM. Mit Ausnahme von Firefox und Android ist das unabhängig belegt.
- **Vollständigkeit:** mittel. Zustandskonsistenz (F-01), Veralten (F-02) und Barrierefreiheit (F-03) sind offen.
- **Prüfqualität:** mittel.
  - Der Hauptprüfer unterscheidet die Basis.
  - Ein Zusatzprüfer unterscheidet sie nicht.
  - Lifecycle-Tests sind nur synthetisch.
  - Für die Altprüfer ist die Umstellung auf echte Klicks eine Verbesserung.
- **Dokumentation:** gut und ehrlich über die Grenzen der Vollfassung (`docs/diagnose-datenschutz.md`).
- **Nachweisführung der Übergabe:** vollständig und prüfsummengenau.

## 6. Übernahme in eine spätere Integration

### Unabhängig übernehmbare Einheiten

1. **URL-Filter:** `diagUrl`, `urlTail`, `typeShort` und die Feldänderungen in `diag()` (`src/280`).
2. **`diagAnon`-Wrapper:** zusammen mit den Aufrufstellen in `src/035:129` und `src/100:380`. Nur gemeinsam übernehmen.
3. **Freitext-Fehlertexte:** Ersatz in `src/060`, `070`, `080`, `270`.
4. **Dialog-Einheit:** `showDiagBox`, `copyReport`, `closeDiag`, `pagehide` in `src/280`, CSS in `src/100`, Aufräumen in `src/130`, zwei Texte in `src/020`. Nur zusammen mit der Umstellung der Altprüfer (`test_basic`, `test_detect`, `test_mp4`, `test_streams`) auf echte Klicks übernehmen, sonst scheitern diese.
5. **Neue Tests:** `test_diag_privacy.py`, `test_diag_prod_ext.py` (nach Schärfung), `diag_privacy_check.js`.
6. **Doku:** `docs/diagnose-datenschutz.md`, Abschnitt in `ENTWICKLUNG.md`.

### Erwartete Konflikte mit einer H1-Korrektur

Bisher gibt es keinen H1-Korrekturbranch. Nur `audit/p0-hardening-h1-nogo-recheck` (`eb50d21`) und `dev/privacy-lifecycle` stammen von `8108afd` ab.

- **Kern der H1-Korrektur:** DNR-Suffixsemantik in `chrome/`/`firefox/background.js` (A2-1), Wächter und Bauhygiene in `tools/build.js` und `tools/artifact-guard.js` (A2-3/A2-4). Dort gibt es **keine Überschneidung**.
- **Textuelle Konflikte, klein:**
  - `src/080`: Zeilen nahe `finalUrlGM` und die `hdlDiagErr`-Texte (N-H1-8).
  - `src/100`: Langdruckzeile nahe `onPlayerTap`/`isTrusted`.
  - Kopf von `ENTWICKLUNG.md`.
  - einzelne Testzeilen.
- **Semantische Berührung:** N-H1-5 (Lifecycle über `documentId` und BFCache) mit dem neuen `pagehide`-Aufräumen. Bei der Integration gemeinsam prüfen; der echte BFCache-Prüfer aus diesem Audit eignet sich dafür.

## 7. Abgrenzung

- **Keine Änderungen** an Produktcode, regulären Tests, anderen Branches, Berechtigungen, Helper, Netzwerkvertrag oder Freigabesperren.
- **Kein** Merge, PR, Release oder Force-Push.
- **Veröffentlicht:** nur dieser Bericht und der Nachweisordner auf `audit/astra-privacy-lifecycle-review`, direkt auf `5ed0583`.
- **Testdaten:** ausschließlich lokal und synthetisch (Loopback, `*.test`, `PRIV*`-Platzhalter). Protokolle bereinigt, wie im README beschrieben. Keine persönlichen Metadaten.
