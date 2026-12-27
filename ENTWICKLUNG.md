# Kadri – Entwicklung

## Diagnose im Entwicklungsbranch

[Architekturentscheidung und Prüfergebnisse](docs/diagnose-datenschutz.md) zum Stand `8108afd`.
Die Vollfassung wird im Dialog erst auf echte Auswahl erstellt. Sie enthält weiterhin Adressen und Kennungen.
Die [Übergabe für v2](docs/handoffs/ASTRA-PRIVACY-LIFECYCLE-V2.md) beschreibt Kopiersperre, Navigation und Quellabgleich.

Für die Sitzungsgrenzen dieses Stands gilt der [H1-Entwicklerbericht](docs/handoffs/P0-HARDENING-H1-NOGO-FIXES.md).
Die folgenden Erläuterungen zu 1.12.13 und 1.12.14 beschreiben frühere Versionen.

## Aufbau

Je Browser eine eigene, vollständige Erweiterung – doppelte Dateien sind gewollt (jeder Browser für sich, robuster):

```
src/              das Skript – gemeinsame und Kadri-spezifische Skriptteile
chrome/           Chrome/Vivaldi/Edge (Manifest V3)
  manifest.json   Rechte: storage, declarativeNetRequestWithHostAccess, scripting (kein webRequest)
  prelude.js      Ersatz für den Userscript-Manager: GM_xmlhttpRequest, GM_getValue/SetValue, GM_registerMenuCommand,
                  hls.js bei Bedarf (KADRI_HOOKS.loadHls)
  epilogue.js     lädt die gespeicherten Werte, dann startet das Skript
  background.js   Anfragen an andere Server (Schutzregeln, Referer per Sitzungsregel), Nachladen (hls.js, Kadri in
                  eingebetteten Fenstern), Kadri-Symbol → Diagnose
  page.js         („MAIN world“) liest Stream-Listen (auch am Content-Type) und Facebook/Instagram-API-Antworten mit;
                  „Schild“: verbirgt „verdeckt“ vor der Seite, solange Kadri spiegelt; antwortet auf `kadri-ping`
                  mit `kadri-pong` (so weiß Kadri, dass page.js läuft – ohne sichtbares Merkmal an der Seite)
  sub.js          winziger Wächter in eingebetteten Fenstern: Kadri erst laden, wenn dort ein Video auftaucht
  popup.*, options.*, common-ui.js, ui.css, rules.json, icons/
firefox/          Firefox (Manifest V2): eigener Hintergrund und eigenes prelude.js; page.js und sub.js kommen beim Bau aus
                  chrome/. Streams am Content-Type erkennt zusätzlich der Hintergrund (webRequest)
firefox-helfer/   nur für das Firefox-Testpaket mit Kadri Helper: Netzausnahme für den sicheren Kanal
defaults.js       (beim Bau erzeugt) Standardwerte aus src/020-einstellungen-sprache.js
vendor/           hls.js 1.7.3
tools/build.js    baut dist/chrome, dist/firefox und die ZIPs; --test zusätzlich dist/test (aus chrome/),
                  --firefox-helfer zusätzlich das Firefox-Testpaket dist/firefox-helfer
tools/sync-src.sh vergleicht src/*.js mit dem Userscript-Repository (nur lesend)
tests/            Chromium mit geladener Erweiterung (Playwright), Testseiten in tests/web, nachgebaute Helfer-App
```

**Sparsam (Chrome/Vivaldi):** Auf jeder Seite laufen nur page.js (klein) und Kadri im Hauptfenster. hls.js (620 KB) lädt
der Hintergrund erst, wenn ein Stream abgespielt wird (`scripting.executeScript` in genau dieses Fenster). In
eingebetteten Fenstern (Werbung, Zähler …) wartet nur sub.js; erst wenn dort ein Video auftaucht (auch im Shadow DOM,
nach einem Tipp oder beim Abspielen), lädt der Hintergrund Kadri dorthin. page.js hebt seine letzten 40 Meldungen auf
und schickt sie noch einmal, wenn Kadri später startet (`kadri-hello`). Streams ohne Endung erkennt page.js am
Content-Type der Antwort – der Hintergrund wird dafür nicht bei jeder Anfrage aller Seiten geweckt.

**Schutzregeln für Anfragen (`guard` in background.js, beide Browser):** nur http(s); nichts im eigenen Netz (Router,
NAS, localhost – auch versteckt als `0x7f.1`, `2130706433`, `[::ffff:…]`), außer wenn die Seite selbst dort liegt (die
Helfer-App erreicht Kadri nur über den sicheren Kanal, siehe HELPER-CHANNEL-INTEGRATION.md); Weiterleitungen ins eigene Netz → Antwort wird nicht herausgegeben; nur GET/HEAD
(kein POST); Anmeldung (Cookies) nur an dieselbe Domain wie das Fenster, aus dem die Anfrage kommt.
Test `test_guard.py`. Nachrichten eingebetteter Fenster an die Hauptseite tragen einen Schlüssel (`frameKey`, siehe
Skript 19.14), den Webseiten nicht lesen können. Angriffstest `test_attack.py`.

**Arbeitsbranch Phase 1:** Siehe [SECURITY-PHASE-1.md](SECURITY-PHASE-1.md) für die neue Isolation der Header-Phase, ihre Tests und noch ausstehende Browser-Prüfungen. Die folgende Beschreibung von 1.12.14 beschreibt den bisherigen Release-Stand.

**Auf Netz-Ebene** (seit 1.12.13, in 1.12.14 nach einer zweiten Prüfung an die einzelne Anfrage gebunden – greift
auch bei Weiterleitungen, bevor ein Schritt das Gerät verlässt):

- Chrome (Sitzungsregeln `declarativeNetRequest`, nur für Kadris eigene Anfragen – `tabIds: [-1]`): Regel 40 erlaubt
  nur POST an die vier Pfade des sicheren Helfer-Kanals auf `127.0.0.1:47899` (der alte Port 47811 ist gesperrt), 51–58
  sperren je einen privaten Bereich (127/8, 10/8, 192.168/16, 172.16/12, 169.254/16, 0/8, 100.64/10, IPv6 in Klammern),
  70 sperrt `localhost`/`.local`/`.internal`/`.lan`. (Ein einziger großer Ausdruck war übersetzt über 2 KB – Chrome
  lehnt das ab.) Liegt die Seite selbst im eigenen Netz (Medienserver), gibt `allowExact` für die Dauer der Anfrage
  **genau deren Adresse** frei (Priorität 20) – nicht den Server oder Port: Chrome kann eine Regel nicht an eine
  einzelne Anfrage binden, eine breitere Freigabe gälte auch für gleichzeitige fremde Anfragen, die dorthin
  weiterleiten. Folge: Leitet der Medienserver selbst weiter, wird das (als unerwartet) gesperrt. 1.12.13 gab noch
  `127.0.0.1` ganz frei, sobald der Helfer gefragt wurde – fast ständig; ein Versuch mit 18 von 18 gleichzeitigen
  Weiterleitungen am Ziel hat das bestätigt (mit 1.12.14: 0).
- Regel 80 (Priorität 30): entfernt `Cookie`, `Authorization`, `Proxy-Authorization` aus allen eigenen Anfragen –
  außer zu Seiten, für die gerade eine angemeldete Anfrage läuft (`credSites`, `excludedRequestDomains`). Eine
  angemeldete Anfrage, die zu einer anderen Seite weiterleitet, verliert die Anmeldung dort vor dem Absenden. Die
  Gegenprobe in `test_redirect.py` zeigt: ohne die Regel schickte Chrome einen `SameSite=None`-Cookie mit.
  Rest: Läuft gleichzeitig eine angemeldete Anfrage für genau die Seite, auf die weitergeleitet wird, bleibt dort die
  Anmeldung (Chrome kann es nicht unterscheiden).
- Lassen sich die Regeln nicht setzen (oder stehen sie danach nicht wirklich, `getSessionRules`), geht **keine**
  Anfrage hinaus – außer an die Helfer-App ohne Weiterleitung. Nächster Versuch bei der nächsten Anfrage.
- Firefox: blockierende `webRequest`-Listener nur für eigene Anfragen (`tabId -1`, Herkunft die Erweiterung). Jede
  Anfrage behält über alle Weiterleitungen ihre `requestId`: Helfer und Medienserver-Adresse sind nur als **erste**
  Adresse der Anfrage erlaubt, für die sie gedacht sind; `onBeforeSendHeaders` entfernt Cookie/Authorization bei jedem
  Schritt zu einer anderen Seite als der ersten Adresse. Lässt sich ein Listener nicht setzen: keine Anfragen (außer
  Helfer). Dazu `dns.resolve` (Name zeigt auf eine private Adresse?) – das **verringert** das Risiko von
  DNS-Rebinding, schließt es aber nicht aus: Die Prüfung ist eine eigene Abfrage, wechselt die Antwort bis zum
  Verbindungsaufbau, merkt Kadri das nicht. Rechte dafür: `webRequestBlocking`, `dns`.
- Welche Adressen zu einer Seite gehören, entscheidet die offizielle **Public Suffix List** (`vendor/psl.js`, aus
  `vendor/public_suffix_list.dat` mit `tools/make-psl.js`; Prüfwert in `BUILD-FOR-REVIEWERS.md`): `alice.eu.org` und
  `bob.eu.org` sind verschiedene Seiten, `www.bbc.co.uk` und `cdn.bbc.co.uk` dieselbe. (Das Userscript allein hat
  die Liste nicht – dort weiter die kurze Liste geteilter Endungen; in Kadri entscheidet der Hintergrund.)
- Bleibt offen: Chrome kann nicht vorab erkennen, ob ein öffentlicher Name auf eine private Adresse zeigt (keine
  DNS-Schnittstelle für Erweiterungen); eine Weiterleitung auf den Kanal-Port (Regel 40) bleibt ein
  GET bzw. trägt keinen gültigen Kanal-Record – der Helfer lehnt sie ab (Browser-Schutz und Kryptografie).

Weitere Punkte aus den Prüfungen (1.12.13/1.12.14): Schlüssel der eingebetteten Fenster gilt **je Seite** (aus dem
Grundschlüssel und der Herkunft der Hauptseite, die nur der Browser kennt – `location.ancestorOrigins`; ein auf Seite A
gestohlener Schlüssel nützt Werbung auf Seite B nichts). Browser ohne `ancestorOrigins` (Firefox vor 2026, ESR) bekommen
seit 1.12.14 **keinen** Schlüssel mehr statt des gemeinsamen – der Player in eingebetteten Fenstern füllt dort nur
deren Kasten; binäre Daten an den Helfer kommen als Base64 an (`dataB64`, vorher
„[object ArrayBuffer]“); Diagnose blendet Werte in Adressen aus (`maskUrls`); `page.js` liest höchstens 4 MB einer
Antwort mit (Länge vorab, sonst Stück für Stück mit Abbruch); Blob-Downloads ohne zweite Kopie im Speicher.

**Quellabgleich** mit `tools/sync-src.sh [Pfad zum Helper-Repository]`. Relative Pfade gelten ab
dem Aufrufverzeichnis. Ohne Argument sucht das Skript neben Kadri zuerst `video-assistent-helper`,
dann `helfer`. Es vergleicht die Namen und Bytes der unmittelbar unter `src/` liegenden JS-Dateien.
Exitcode 0 bedeutet Gleichheit, 1 meldet Unterschiede, 2 einen ungültigen Vergleich. Beide Bäume
bleiben unverändert. Änderungen gezielt prüfen und einzeln übernehmen. Kadri hat eigene Skriptteile.
Den Vertrag prüft `bash tests/sync_src_check.sh` in temporären Verzeichnissen.

**Besonderheiten der Erweiterung** in `chrome/` und `firefox/`

- **Wenige Stellen, die das Bau-Skript ersetzt:** der Kopf des Userscripts, der Titel und die Version in der Diagnose.
  Jede dieser Stellen muss genau einmal vorkommen, sonst bricht der Bau ab.
- **`__KADRI__`:** Die Erweiterung setzt diesen Wert. Das Skript erkennt daran, dass es in Kadri läuft (`IS_KADRI`).
  Dann blendet es ohne Helfer aus, was nur mit Helfer geht (`HIDE_NO_HELPER`), und nimmt das Ereignis
  `kadri-net` von `page.js` an.

**Getrennte Bereiche:** Das Skript läuft wie im Userscript (`@inject-into content`) im abgetrennten Bereich
der Erweiterung. Die Seite kann es dort nicht stören, es sieht aber auch die Anfragen der Seite nicht. Deshalb gibt
es `page.js`: Es läuft in der Seite selbst, liest nur mit (ändert nichts) und reicht den Text der Stream-Listen und
API-Antworten weiter, als Ereignis `kadri-net` mit JSON-Text. Im Userscript fehlt dieser Weg. Darum stand dort in
der Diagnose „Listen gelesen: 0“.

**Anfragen (`GM_xmlhttpRequest`):** Die Anfragen laufen über eine Verbindung (`runtime.connect`, Name `kadri-xhr`)
zum Hintergrund, der sie mit `fetch` ausführt.
- Binäre Antworten (`arraybuffer`/`blob`) kommen in Base64-Stücken zurück, weil Nachrichten in Chrome nur JSON können.
- Den Referer darf `fetch` nicht setzen. Dafür gibt es eine kurze `declarativeNetRequest`-Sitzungsregel, nur für
  genau diese Adresse und nur für Anfragen ohne Tab.
- `onreadystatechange` (readyState 2 mit `finalUrl`), `onprogress`, `timeout`, `anonymous` und `abort()` verhalten
  sich wie bei Violentmonkey.

**Speicher:** Die Werte liegen in `storage.local` unter `gm:<Schlüssel>`, zum Beispiel `gm:settings` und
`gm:helperKey`. Sie werden vor dem Start einmal geladen, danach liest das Skript sie sofort und ohne Warten.

**Schild (Bild-in-Bild beim Spiegeln):** Kadri schaltet es nur ein, solange es ein Video der Seite spiegelt (Ereignis
`kadri-ctl`). page.js gibt der Seite dann auf „verdeckt?“ immer „sichtbar“ zurück und hält die Meldung
`visibilitychange` an, bevor die Seite sie bekommt. Kadri selbst erhält sie als `kadri-vis`. Nach dem Schließen
gilt wieder alles wie gewohnt.

**Streams erkennen (nur Firefox, Hintergrund):** `webRequest.onHeadersReceived` (nur xmlhttprequest/media/other) meldet jede
Antwort mit dem Content-Type einer HLS- oder DASH-Liste an Kadri im selben Tab/Fenster. In Chrome/Vivaldi macht das page.js. Das erfasst auch Anfragen
aus Workern und Adressen ohne Endung. Ohne Endung bekommt die Adresse ein Kennzeichen hinter `#`, zum Beispiel
`#kadri.m3u8`. Dieser Teil geht nicht an den Server.

**Firefox:** Die Firefox-Fassung nutzt Manifest V2, weil die Rechte für alle Seiten dort gleich bei der Installation
gelten. Bei Manifest V3 müsste man sie erst von Hand freigeben. Zum dauerhaften Installieren muss die Firefox-Fassung von
Mozilla signiert sein (AMO, auch „nicht gelistet“ möglich).

- **Abrufe des Skripts:** `fetch` eines Erweiterungsskripts hat in Firefox Sonderrechte (umgeht CORS, schickt Cookies an fremde
  Server). Kadri benutzt es nie, sondern `content.fetch` (`firefox/prelude.js` `pageFetch`): fragt wie die Seite. Auch hls.js
  bekommt nur diesen Weg (`src/125` `hlsSend`).
- **Medienleser (Hintergrund):** Jede Anfrage trägt eine Zufallskennung in einer eigenen Kopfzeile. Der `webRequest`-Wächter
  entfernt sie auf jedem Schritt und wendet den Vertrag genau dieser Anfrage an (keine Cookies, keine Herkunft, Referer nur
  zur Startadresse, nie von https zu http). Unbekannte Kennung: keine Anfrage.
- **Anmeldung:** Firefox nennt den Zustand des Dokuments (`documentLifecycle`) nicht. Jeder Auftrag mit Anmeldung bleibt darum
  abgelehnt, und `sessionWish` (`src/070`) stellt dort gar keinen.
- **Handy (`FF_MOBILE`):** Kopierte Videobilder kommen dort oft leer an (Mozilla-Bug 1526207), direktes Dekodieren (WebCodecs) fehlt.
  - `src/061` prüft an jedem Video mit einem winzigen Bild, ob es geht: `drawImage`, sonst WebGL. Nur ein nachweislich
    vorhandenes Bild schaltet frei. Alles, was ein Videobild braucht, geht über `ffPicHow`/`vidDraw`.
  - Vorschau und Lupe zeigen Videoelemente statt Kopien (`src/230` `livePic`, `clipPic`). Für die Lupe legt `PeekClip`
    (`src/128`) die ganze Bildgruppe neu verpackt in ein Element und springt darin auf das genaue Bild.
  - DASH-Vorschau: ohne Bildvergleich genügt dort der Beleg des Downloads für unveränderte Adressen (`src/129` `dashPicProof`).
- **Original der Seite parken (`src/063`):** Firefox lädt ein angehaltenes Video weiter und nahm Kadris eigenem Dateiplayer bei großen
  Dateien die halbe Leitung weg. Solange der läuft, hat das Original keine Verbindung und keinen Dekodierer (`preload = none`,
  `srcObject = null`), behält aber Adresse, Stelle und Platz. Nur eine nachgewiesene Einzeldatei. Länge und Beleg des geparkten
  Videos kommen aus `origLen`/`origSeen`, nie direkt vom Element. Die Ereignisse des Parkens fängt `KADRI_MEDIA_GATE`
  (`firefox/prelude.js`) ab, das vor den Skripten der Seite angemeldet ist.
- **Große Dateien über das Video der Seite (`src/170` `pageFirst`/`pageTake`, `src/165`):** Spielt die Seite nachweislich genau die Datei,
  die Kadri sonst ein zweites Mal läse, und ist sie groß (über 3 Mio. Bildpunkte oder über 0,6 MB/s), hebt Kadri dieses Element in den
  Player, statt eine eigene Kopie zu laden. Bedingung ist dieselbe wie für jedes Verstellen des Originals (`origProvenFile`,
  `origFullDrive`). Dazu kommt Beleg 3 in `src/040` `elemRedirected`: Kadri hat unter derselben Adresse selbst eine Einzeldatei
  ausgewertet, und Länge und Bildmaße stimmen mit dem Element überein. Stockt der eigene Player wiederholt, übernimmt ebenfalls das
  Video der Seite (`pageHeal`, einmal je Öffnen). `localStorage` `evp-ffeigen` = 1 hält Kadri beim eigenen Player (Tests).
  - Beim Anheben nimmt Kadri `autoplay` kurz weg: Firefox hält ein solches Video beim Einblenden als Popover bis zu einer Sekunde an.
- **Umgebungslicht:** Kadris eigenes Video nie mit `captureStream` abgreifen. Seit Firefox 162 gibt es das auch ohne Präfix; jedes Bild
  ginge dann ein zweites Mal in voller Größe durch die Grafik.
- **Eigene Lesezugriffe:** Weil Kadri wie die Seite fragt, meldet Firefox sie wie Abrufe der Seite. `src/040` `dashOwnRead` hält
  sie auseinander; sie zählen nie als Beleg für einen DASH-Stream.
- **Kadri Helper:** nur im Testpaket `dist/firefox-helfer`. Kanal, WASM-Kern, Menü und Einstellungen sind dieselben Dateien wie
  in Chrome; die Wege im Inhaltsskript schneidet der Bau wörtlich aus `chrome/prelude.js`. `firefox-helfer/background-kanal.js`
  erlaubt genau das, was in Chrome Regel 40 erlaubt. `dist/firefox` hat davon nichts (`tests/firefox_package_check.js`, CI).

## Bauen und testen

```
node tools/build.js            # dist/chrome, dist/firefox, dist/kadri-*.zip
node tools/build.js --test     # + dist/test (offenes Shadow-DOM, markiert mit data-kadri-test)
tests/run_all.sh               # alle Tests (ohne Bildschirm automatisch unter xvfb-run)
TESTS=test_helper.py tests/run_all.sh
```

| Test | prüft |
|---|---|
| `test_basic.py` | Datei und Stream im Player, Diagnose über das Kadri-Symbol, Einstellungen bleiben gespeichert |
| `test_helper.py` | ohne Helfer: keine Helligkeit, kein „Helper-App“, keine Helfer-Downloads. Mit Helfer: alles da, Anfragen mit Schlüssel. Koppeln speichert den Schlüssel |
| `test_streams.py` | Stream-Nachweis über `page.js` (vorgeladenes nächstes Video), Videowechsel ohne Neuladen, A → B → A |
| `test_facebook.py` | Spiegeln (mit Bild-in-Bild), Teilen des laufenden Reels, Reel-Ende, Countdown „Next reel“ abbrechen |
| `test_fbown.py` | Facebook-Feed nachgebaut (4 Reels vorgeladen): sicher erkannt → eigener Player mit Bild-in-Bild; falsche Länge oder unklar → spiegeln; beim Spiegeln Vorschaubild aus der passenden MP4, nie aus einer falschen |
| `test_fbpip.py` | Schild: beim Spiegeln bekommt die Seite „verdeckt“ nicht mit (ihr Video läuft weiter), Kadri schon; nach dem Schließen wieder normal |
| `test_detect.py` | Stream ohne .m3u8 im Namen (nur Content-Type) → vom Hintergrund gemeldet → eigener Player (ohne: nur Spiegeln) |
| `test_pipall.py` | Seite verbietet Bild-in-Bild (Permissions-Policy wie Facebook) → mit Kadri erlaubt, Knopf öffnet das kleine Fenster; andere Verbote bleiben |
| `test_lazy.py` | hls.js nicht auf jeder Seite, kein webRequest; eingebettete Fenster: ohne Video kein Kadri, mit Video sofort, später auftauchendes Video → dann; Player im Fenster füllt den Bildschirm |
| `firefox_player_e2e.py` | echter Firefox (Selenium): Player, Vorschau, Speichern, Kadri Helper und was dabei über die Leitung geht; Aufruf im Kopf der Datei |
| `firefox_lupe_e2e.py` | echter Firefox mit nachgestelltem Verhalten von Android (keine Bildkopie, kein WebCodecs): Lupe, DASH-Vorschau, Bildtest, Standbild, Sperre des DASH-Downloads; jedes Bild trägt seine Nummer |
| `firefox_laden_e2e.py` | echter Firefox, große Datei über eine knappe Leitung mit Laufzeit: Stocken, Vorrat, Seitenvideo geparkt und zurück, Server mit nur einem Abruf zugleich, Ablehnung mitten im Film |
| `firefox_seite_e2e.py` | echter Firefox, große Datei über das Video der Seite: kein zweites Laden, Bedienung, Download-Menü, Schließen ohne Sprung, Stocken, Dialog-Verstärker, fehlender Beleg |
| `elem_proof_check.js` | Belege, dass ein Videoelement der Seite genau eine Datei lädt, mit Gegenproben (Node) |
| `firefox_picture_check.js` | Bildtest und Beleg der DASH-Vorschau auf dem Handy, mit Rückbauten (Node) |
| `firefox_package_check.js` | normale Firefox-Fassung ohne Kanal, Testpaket mit demselben Kanal wie Chrome |
| `test_guard.py` | Schutzregeln für Anfragen (beide Browser, ohne Browser geprüft; Firefox: Ausnahmen je Anfrage, Header bei Weiterleitung, ohne Listener nichts hinaus) |
| `test_attack.py` | Angriffe einer bösen Seite: Werbung will sich als Player groß machen, Programmcode im Titel, gefälschte Mitlese-Meldungen (30 MB …), falsche Koppel-Seite |
| `test_redirect.py` | echte Anfragen über Kadri mit zwei Test-Seiten (a.test, HTTPS-b.test): Cookie und Authorization nur an die eigene Seite, nie nach Weiterleitung an eine andere (mit Gegenprobe ohne Regel); Helfer-Abfrage + gleichzeitige Weiterleitung ins eigene Netz; Medienserver + gleichzeitige fremde Weiterleitung; Schutzregeln fehlen → nichts hinaus |
| `test_lan.py` | Netz-Ebene: Regeln aktiv, öffentliche Seite erreichbar, Weiterleitung und direkte Anfrage ins eigene Netz gesperrt (kein Treffer auf dem Server), Untertitel einer Seite im eigenen Netz laden trotzdem |
| `test_proxy.py` | „Über den Browser laden“ und Download ohne Helfer: Byte für Byte die Datei |
| `test_menu.py` | Menü: Seite aus/an (nach Neuladen), Helfer-Zustand; Einstellungsseite: Werte gelten im Player (auch „Spul-Lupe“), Seitenliste gespeichert |

## Versionen

| Version | Skript | Was |
|---|---|---|
| 1.12.14 | 19.28 | Zweite Prüfung: Freigaben im eigenen Netz nur noch für genau die eine Anfrage (Helfer ohne Weiterleitung, Medienserver nur genau die Adresse; Firefox je `requestId`), Cookies/Authorization fallen bei Weiterleitung zu einer anderen Seite weg (Chrome Regel 80, Firefox `onBeforeSendHeaders`), Public Suffix List, fehlen die Schutzregeln → keine Anfragen, Fenster-Schlüssel ohne `ancestorOrigins` gar nicht statt gemeinsam, Diagnose maskiert vor dem Kürzen. Tests `test_redirect.py`, `test_guard.py` erweitert |
| 1.12.13 | 19.27 | Sicherheit und Speicher nach einer Prüfung: Sperre fürs eigene Netz auf Netz-Ebene (auch Weiterleitungen; Firefox braucht dafür `webRequestBlocking` und `dns`), Fenster-Schlüssel je Seite, `baseDomain` mit geteilten Endungen, Binärdaten an den Helfer korrekt, Diagnose ohne Werte in Adressen, Mitlesen höchstens 4 MB, Blob ohne Doppel-Kopie, Vorschaubilder nach Größe begrenzt, Stream-Raster nicht im Datensparmodus. Tests `test_lan.py`, `test_proxy.py`, `test_attack.py` (gestohlener Schlüssel) |
| 1.12.12 | 19.26 | Vibration funktioniert ohne frisches Antippen (Lupe, Anfang/Ende), neu beim Abbrechen; Hinweis kurz „Abbrechen“ |
| 1.12.11 | 19.25 | Ambient-Licht gleich beim Öffnen (schneller eingeblendet), Zurück-Geste blendet den Player sofort aus |
| 1.12.10 | 19.24 | Nahtloses Zurück und Vorwärmen wieder entfernt (Schließen wie in 1.12.7), eingebettete Player: beim Schließen kein fremder Player mehr kurz im Vollbild |
| 1.12.9 | 19.23 | Nahtlos zurück: eigenes Video in der Seite an deren Platz (abgeschnitten wie dort, Knöpfe der Seite darüber) |
| 1.12.8 | 19.22 | Nahtlos zurück zur Seite (dein Video läuft kurz über der Seite weiter, bis sie bereit ist), Seite vorwärmen, Bild-Ebene beim Spulen im Bild (kein kleines Bild in der Mitte) |
| 1.12.7 | 19.21 | Nahtloser Start ohne Ladekreis |
| 1.12.6 | 19.20 | Nahtloser Start auf allen Seiten (laufendes Bild der Seite, bis die eigene Kopie aufgeholt hat), Zeitmessung „Öffnen (zuletzt)“ in der Diagnose, Design „Schlicht“ (Milchglas) als Standard |
| 1.12.5 | 19.19 | Nur Versionsnummer: Firefox-Paket mit `data_collection_permissions` eindeutig benennen (1.12.4 gab es mit und ohne) |
| 1.12.4 | 19.19 | Untertitel der Seite nur für das laufende Video (Video-ID, Länge), Spul-Vorschau „Im Bild“ ohne Kasten, nach Download an YTDLnis bleibt der Player offen (Vollbild per Antippen zurück). Firefox: `data_collection_permissions: none` im Manifest (Pflicht für neue Erweiterungen beim Signieren über AMO) |
| 1.12.3 | 19.18 | Facebook-Startseite: Vorschaubild beim Spiegeln aus der MP4 des Beitrags, wenn dort genau ein Video steckt und die Länge passt |
| 1.12.2 | 19.17 | Ruhiger Start: „Beim Öffnen: Nur Bild / Mit Bedienung“ (Player-Menü und Einstellungsseite), Bedienung blendet weicher ein |
| 1.12.1 | 19.16 | Vorschau robuster (nach einem Ladefehler einmal neu, kein Vorholen des ganzen Rasters mehr – nur 8 Bilder im WLAN), Diagnose: „erstes Bild nach … s“ |
| 1.12.0 | 19.15 | Wischen übers Video wie Samsung (Pause, Bild springt mit, Zahlen stimmen, kleine Leiste); schneller öffnen (Sofortbild, große Seiten viel schneller) und schließen; Vorschau-Raster im WLAN gleich; Shadow-DOM-Suche sparsamer; kein sichtbares Merkmal mehr an der Seite (`kadri-ping`/`kadri-pong`); hls.js 1.7.3 ist aktuell |
| 1.11.0 | 19.14 | Eigene Ordner `chrome/` und `firefox/`. Sparsamer: hls.js erst bei Bedarf, Kadri in eingebetteten Fenstern erst mit Video (sub.js), Streams am Content-Type über page.js statt webRequest (Chrome), Facebook-Prüfung seltener. Sicherer: Schutzregeln für Anfragen (kein eigenes Netz, Cookies nur an die Seite selbst, nur GET), Fenster-Nachrichten mit Schlüssel (Werbung kann sich nicht mehr als Player ins Vollbild legen). Tests `test_lazy.py`, `test_guard.py`, `test_attack.py` |
| 1.10.2 | 19.13 | Nur noch eine Lupen-Stufe (kein „Fein“), Lupe auch bei Live; nicht bei kurzen Videos |
| 1.10.1 | 19.12 | Lupe/Fein bei Live aus; Vorschau kann nicht mehr „hängen“ (nur Zeit), Ladefehler → laufende Quelle; Diagnose zeigt Grund für Vorschau und Lupe |
| 1.10.0 | 19.11 | Spulen ohne Einrasten (Abbrechen nur nach oben); robuster (Finger verloren, App-Wechsel, anderes Video → sauber abbrechen; flüssiger; Lade-Kreis nach dem Sprung); Vorschau abgedunkelt, solange sie lädt; Live-Streams mit Zurückspulen („LIVE“/„−5:30“); Einstellungen „Spul-Lupe“ und „Vibration“ (auch auf der Einstellungsseite) |
| 1.9.2 | 19.10 | Abbrechen an der laufenden Stelle: sie wandert mit dem Video mit, eingerastet läuft sie unter dem Finger mit, dort keine kleine Vorschau; loslassen = Video läuft einfach weiter |
| 1.9.1 | 19.9 | Großer Punkt nur beim Ziehen (stand sonst links über der Zeit); kein Punkt mehr für die alte Stelle – zurück dorthin: Vibrieren und „Loslassen = abbrechen“ wie bei YouTube |
| 1.9.0 | 19.8 | Spulen: großer Punkt unter dem Finger (Glas/Milchglas), alte Stelle als kleiner Punkt; Lupe in Stufen wie beim iPhone – Finger unter die Leiste = „Lupe“, tiefer = „Fein“, wieder hoch = zurück |
| 1.8.0 | 19.7 | Spulen mit Lupe (wie YouTubes „präzises Spulen“): beim Ziehen kurz stillhalten oder Leiste gedrückt halten → Leiste zeigt einen Ausschnitt von 20–60 s, Grenzen links/rechts, am Ende der Leiste wandert er mit; Zeit über der Vorschau im Glas bzw. Milchglas des Designs |
| 1.7.0 | 19.6 | Spulen: Punkt genau unter dem Finger (Anfang/Ende an den Enden der Leiste – der Finger läuft nie aus dem Bild); fein nur beim bewussten Kriechen, danach gleitet die Stelle wieder unter den Finger |
| 1.6.0 | 19.5 | Feines Spulen nach dem Finger-Tempo (langsam = fein, schnell = grob), Abstand zur alten Stelle („+18 s“), alte Stelle rastet ein (Vibrieren, „± 0“); Facebook beim Spiegeln: Vorschaubild aus der MP4 desselben Videos (auch wenn sie unschärfer ist), falsche Länge → nur die Zeit |
| 1.5.0 | 19.4 | Spulen auf der Leiste neu (dick, von der aktuellen Stelle, fein, Abbrechen nach oben), Vorschaubild wieder Standard |
| 1.4.0 | 19.3 | Spulen im Bild (wie Samsung Internet) auch beim Spiegeln, Einstellung „Spul-Vorschau“; Facebook: eigener Player nur bei mindestens gleicher Schärfe, sonst spiegeln (Facebook-Qualität) |
| 1.3.1 | 19.2 | Vollbild von selbst nur mit frischer Berührung (keine Konsolenfehler) |
| 1.3.0 | 19.1 | Bild-in-Bild auf allen Seiten: Regel `ext/rules.json` hängt an jede Seite „Permissions-Policy: picture-in-picture=*“ an (Facebook verbietet es sonst für die ganze Seite – kein Knopf, kein automatisches kleines Fenster); andere Verbote der Seite bleiben. Test `test_pipall.py` |
| 1.2.0 | 19.1 | Ohne Helfer auch keine Lautstärke-Geste; Bild-in-Bild-Knopf immer da (ohne Browser-Bild-in-Bild: Hinweis); Diagnose zeigt Bild-in-Bild- und Vorschau-Zustand |
| 1.1.0 | 19.0 | Facebook eigener Player (wenn sicher), Bild-in-Bild auch beim Spiegeln (Schild) und auf Facebook/Instagram, Streams am Content-Type erkennen (auch aus Workern), Menü im Puzzle-Symbol, Einstellungsseite mit Seitenlisten |
| 1.0.0 | 18.8 | Erste Fassung: alle Funktionen des Skripts. Ohne Helfer ist ausgeblendet, was nur mit Helfer geht. Stream-Listen werden in der Seite mitgelesen (`page.js`). Diagnose über das Kadri-Symbol |
