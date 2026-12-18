# Kadri · H2-C R1 – Sitzungsgrenze über MP4 und HLS hinweg

| | |
|---|---|
| Branch | `fix/h2c-hls-session-boundary` (lokal, nicht veröffentlicht) |
| Basis | `4a75f9759ad1fc9d4a444a6306a591916f8f75e7` (`fix/h2c-session-lifecycle`) |
| Neues Audit | `audit/h2c-session-lifecycle-review` @ `97a9dd2142627eabecdcfbb64ccc246a43eb6919`: direktes Kind der Basis, nur `docs/` (5 Dateien). Bericht und Prüfer (`bedienung.py`, `referenz.js`) habe ich unverändert in einem getrennten Arbeitsbaum gelesen und ausgeführt. |
| Frühere Audits | `b43d2c2` (`wechsel.py`) und `772cdce` (`netz.py`), Prüfer jeweils unverändert aus eigenem Arbeitsbaum |
| Produktverlauf | Keines der Audits ist Vorfahre des Branches. |
| Produktänderung | `src/125-player-hls.js`, `src/170-player-laden.js`, `src/230-player-vorschau.js`, `src/040-quellen-netzwerk.js`. Unverändert: `background.js` (byte-gleich), Helper, Berechtigungen, Manifest, Signierung, Protokoll, `vendor/hls.min.js` (1.7.3). |
| Build | Kadri 1.12.18 |
| `dist/chrome/content.js` sha256 | `7861672fc35f174c234b69f1809fb2960bb94fd0dcad9f84373020c76e7e77c8` |
| `background.js` sha256 | `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` (wie Basis) |
| Testbau `dist/test/content.js` sha256 | `9fc1476e34197d4cad672a15393fd3624b4a1ffdcae61758de053390faae4234` |

Commits:

| SHA | Inhalt |
|---|---|
| `7e4d59e` | **Sicherheitskorrektur HLS.** Sitzungsentscheidung vor jedem hls.js-Abruf, gemeinsam mit MP4. Dazu der Prüfer `test_h2c_hls_session_ext.py` und die Halteregel in `test_p0a_source_type.py`. |
| `603fda9` | **MP4-Korrektur.** Der Probenbefund wird unter dem tatsächlich gesendeten Modus abgelegt; kein zweiter Abruf, wenn die Range ignoriert wird. Dazu das Modell P8/P9. |
| `438f8fc` | **Folgekorrektur zu 7e4d59e.** Nur das Manifest folgt angemeldet Weiterleitungen, mit offenem Ticket. Behebt eine Funktionsregression von 7e4d59e. |
| Kind-Commit | dieser Bericht, die Belege und `werkzeuge/mut_hb.py`. Die volle SHA steht in der Übergabe. |

## 1. Befund des Audits und Ursache

Das Audit hat auf 4a75f97 eine Sitzungssendung an W gemessen: anonyme MP4-Auswahl bei B, automatischer Wechsel zu HLS B, dann geht das **Segment W/part zweimal mit Cookie** hinaus.

Ursache in der Basis:

- Kadri band nur den Playlist-Loader `pLoader` an die Freigabe.
- Segmente, Init, Schlüssel und Nebenspuren liefen über den Standard-XHR-Loader von hls.js. XHR sendet an dieselbe Origin **immer** Cookies und folgt Weiterleitungen unsichtbar.
- Die Vorschau (src/230) hatte eine eigene Freigabe ohne Sitzungszustand.

Reproduziert, Werte in ms ab erstem Versand:

| Fall (Audit, unverändert) | Basis 4a75f97 | Neu |
|---|---|---|
| `segment` | 0/2. B-Probe 206 anonym → B-Controller 401 → B/master → B/level → **W/part mit Cookie**, ×2 (Hauptplayer + Vorschau 1,5 s später), CDP: XHR | 1/2. Dieselbe Kette, **W/part beide Male ohne Cookie**, CDP: Fetch. `kein Sitzungsversand nach MP4` OK |
| `master` | 1/2, keine HLS-Sendung (W gesperrt) | 1/2. W/master, W/level, W/part erreicht, **alle anonym** |
| `variant` | 1/2. B/master, dann gesperrt | 1/2. B/master, W/level, W/part, **alle anonym** |
| `fresh` (frische W-Auswahl) | 1/1. Alle drei Stufen mit Sitzung, ×2 | 1/1. Alle drei Stufen mit Sitzung, ×2 |
| `full` (MP4, Range ignoriert) | 1/2. Probe 200 + **Controller 200 nach 24 ms** | 2/2. Nur die Probe |

**Abweichung „Sperre W vor Versand“.** In `segment`, `master` und `variant` scheitert genau diese Auditprüfung. Das ist bewusst so. Der Auftrag verlangt, funktionierende anonyme Wiedergabe zu erhalten, wo die Grenze zuverlässig durchsetzbar ist; eine Sperre ist nur zulässig, nicht verlangt. Sie ist jetzt durchsetzbar, denn jeder Abruf trägt ausdrücklich `credentials: 'omit'`. W wird deshalb höchstens anonym erreicht, statt gesperrt zu werden.

Die maßgebliche Prüfung `kein Sitzungsversand nach MP4` besteht in allen drei Fällen; an der Basis scheitert sie. Die sieben Bedienfälle des Audits bestehen alle: `initial` 1/1, `guest` 4/4, `open` 4/4, `overlap` 4/4, `same` 3/3, `repeat` 4/4, `cache` 3/3.

## 2. Ladewege von hls.js 1.7.3 und die Lösung

Geprüft am gebündelten `vendor/hls.min.js`:

| Abruf | Weg in hls.js | Neu |
|---|---|---|
| Master, Level, Audio- und Untertitel-Playlists samt Aktualisierungen | `pLoader \|\| loader` | geprüfter Loader |
| Segmente, Teilsegmente, Initialisierung (auch Audio/Untertitel) | `fLoader \|\| loader` | geprüfter Loader |
| AES-Schlüssel, Content-Steering-Liste, Interstitial-Assetliste | `config.loader` | geprüfter Loader |
| EME-Lizenzen | eigenes XHR, nur mit `emeEnabled` | aus |
| CMCD-Berichte | eigenes `fetch`, nur mit `cmcd` | aus |
| Interstitials | eigene Instanzen | aus (`enableInterstitialPlayback: false`) |
| Weiterleitungen | im Browser, für den Loader unsichtbar | über `redirect` und den Antworttyp gesteuert |

Die Konfiguration erzwingt `hlsSafeConfig` für Hauptplayer **und Vorschau**: `loader = pLoader = fLoader` = derselbe geprüfte Loader, ohne `xhrSetup`, `fetchSetup` und `progressive`.

**Der geprüfte Loader** (src/125) baut auf dem fetch-Loader der Bibliothek auf. Die Bibliothek exportiert ihn nicht, sie setzt ihn aber im Modus `progressive` selbst als `config.loader`. Eine einmalige, nie angehängte und nie gestartete Instanz liefert die Klasse. Fehlt der fetch-Loader, startet Kadri kein HLS: kein nativer Rückfall, und es wird nichts gesendet.

Unmittelbar vor `fetch()`, synchron in `fetchSetup`, fragt er die **gemeinsame Entscheidung des Öffnungsvorgangs** (`m4session`, src/127). Dieselbe Entscheidung nutzen auch die eigene Typprobe und der MP4-Controller:

| Lage | Anfrage |
|---|---|
| Vorgang angemeldet, Ziel dieselbe Origin | `credentials: 'same-origin'`, `redirect: 'error'`, Ticket geschlossen. Eine angemeldete Anfrage kann so nie über eine fremde Origin laufen. |
| Nur das **Manifest des Hauptplayers** (erster Abruf der Instanz) | angemeldet mit `redirect: 'follow'` und **offenem Ticket**, wie der erste MP4-Abruf. Solange es offen ist, erhält kein anderer Abruf die Sitzung (`take` senkt). An den Antwortköpfen entscheidet `settle`: Nur eine Endadresse derselben Origin, deren Kette in ihr blieb (Typ `basic`), behält die Sitzung. Eine Kette über eine fremde Origin, ein Fehler, Abbruch oder eine Zeitüberschreitung senkt. hls.js nimmt vom `fetchSetup` ein Thenable an (`request.then(self.fetch)`); so liegt `settle` genau an den Antwortköpfen. |
| Alles andere (fremde Origin, Vorgang schon anonym, kein Entscheidungsobjekt) | `credentials: 'omit'`, Weiterleitungen ohne Cookies. **Jeder anonyme Versand senkt die Entscheidung sofort**, auch für spätere MP4-Abrufe. |

Die frühere Sperre für dieselbe Origin in anonymen Vorgängen (src/170) entfällt. Die Zulässigkeitsprüfung je Adresse (`allowed`) bleibt unverändert.

**Weshalb die Regel unabhängig von der Ereignisreihenfolge hält.** Wie in L4 ist `take` synchron im Versandschritt und kennt nur absenkende Übergänge. HLS-Abrufe sind jetzt Teil derselben Folge. Daraus folgt:

- über Protokollwechsel (MP4 → HLS → MP4);
- über neue Instanzen (Hauptplayer, Vorschau, nächster Kandidat), Qualitätswahl und Wiederholungen;
- über späte Antworten:

gilt jeweils: Nach dem ersten anonymen oder unklaren Schritt trägt kein Versand mehr Cookies. W bekommt die Sitzung erst mit einer neuen ausdrücklichen Auswahl zurück.

**MP4-Korrektur (603fda9).** `mediaProbe` bildete den Cache-Schlüssel vor `take`. `take` senkt bei einer fremden Origin oder einem offenen Verlauf auf anonym. Der Befund „Range ignoriert“ (200) lag dann unter dem falschen Modus, `mediaProbeNoRange` fand ihn nicht, und der Controller fragte ein zweites Mal ab.

Jetzt gilt:

- Der Probenmodus berücksichtigt fremde Origins schon vor dem Versand (`probeMode`).
- Direkt nach `take` wandert der Eintrag unter den tatsächlich gesendeten Modus.
- Die Modustrennung bleibt erhalten, ebenso die erlaubte Nachprüfung nach Ablauf.

## 3. Eigene Gegenproben (Produktbau, echter Tipp, frische Profile, isoliertes Loopback-Netz)

Prüfer: `tests/test_h2c_hls_session_ext.py`.

- Gezählt werden nur Kadris Abrufe; die Seite markiert ihre eigenen.
- Erfasst wird nur, **ob** ein Cookie anlag.
- Bild: rot = Gastinhalt, blau = Inhalt nur mit Sitzung.
- Medien sind volle 80 s TS, da Kadri Quellen mit abweichender Dauer verwirft.

| Fall | Was | Basis 4a75f97 | Zwischenstand 7e4d59e | Neu |
|---|---|---|---|---|
| H-seg | wie Audit `segment`, mit eigenem Server | W/part mit Cookie ×2, **blau** | – | W/part anonym, rot ✓ |
| H-key | Segment AES-128, Schlüssel **W/key.bin** | Schlüssel + Segment mit Cookie, **blau** | – | beide anonym, rot ✓ |
| H-redir | Segment B/hop → 302 → W/part | anonym (Browser), rot | – | anonym, rot ✓ |
| H-sessredir | frische W-Auswahl; Segment W/jump → B/x → W/part, danach W/part2 | Kette über B, **W/part2 mit Cookie** | – | W/jump 302 endet (`redirect: 'error'`), kein Abruf an B, nichts danach ✓ |
| H-switch | anonymer HLS-Start bei B, B/level 12 s zurückgehalten, Ladetimer wechselt zu MP4 W/end | W/end.mp4 Probe + 18 Bereiche **mit Cookie**, blau | – | W/end.mp4 alle 19 anonym, kein HLS-Abruf nach der späten Antwort, rot ✓ |
| H-fresh | frische W-Auswahl | alle mit Sitzung, blau | alle mit Sitzung, blau | alle mit Sitzung, blau ✓ |
| H-anew | wie H-seg; schließen, neue Auswahl W/master | 2. Auswahl mit Sitzung, aber 1. Auswahl mit Cookie | – | 1. anonym, rot; 2. alle mit Sitzung, **blau** ✓ |
| H-mredir | frische Auswahl W/go → 302 → W/master | alle mit Sitzung, blau | **keine Wiedergabe** | alle mit Sitzung, blau ✓ |
| H-mhop | frische Auswahl W/go → B/x → W/master | W/master ohne Cookie, danach **Level und Segment mit Cookie**, blau | keine Wiedergabe (sicher) | W/master ohne Cookie, danach alles anonym, rot ✓ |

Ergebnisse:

- Basis: 8/26.
- Neu: **26/26**.
- Zwischenstand 7e4d59e, nur H-mredir, H-mhop und H-fresh: 3/7.

Belege: `ergebnisse/hls-pruefer/`.

**Gefundene Funktionsregression.** In 7e4d59e lief jeder angemeldete Abruf mit `redirect: 'error'`. Eine frische Sitzungswiedergabe mit weitergeleitetem Manifest spielte deshalb nicht mehr. Das zeigten H-mredir und der Testbau-Prüfer `test_p2_hls_url_length` mit 8/9 im Fall „Umleitung auf den Master“. 438f8fc behebt das für das Manifest des Hauptplayers mit 9/9. Beide Prüfer stehen als Rückbau HB-M9 im Lauf.

**Frühere R1-Fälle und Vorprüfer am neuen Produktbau:**

| Prüfer | Ergebnis |
|---|---|
| `wechsel.py` aus b43d2c2 unverändert: `probe`, `cors`, `late`, `retry` | 2/2, 2/2, 2/2, 3/3 |
| `wechsel.py`, fünf Kontrollen | 14/14 |
| Lebenszyklus-Prüfer `test_h2c_session_ext.py` | 76/76 |
| K1/K7 und N6/N7 (`test_h2c_no_native_ext.py`) | 4/4 |
| Hauptplayer `test_h2c_mp4_ext.py`: steuerbare MP4, ±10 s, Sprünge an ungepufferte Stellen | 33/33 |
| `netz.py` aus 772cdce: `achse` | 15/15 |
| `netz.py` aus 772cdce: `hls` | 15/15 |

## 4. MP4: Abrufzahlen vorher und nachher

| Lage | 3cbfe6e | Basis 4a75f97 | Zwischenstand 7e4d59e | Neu |
|---|---|---|---|---|
| Audit `full`: B ignoriert Range, ab erstem Kadri-Versand (Seite und Adapter getrennt) | 1 Probe (200) | Probe 200 + Controller 200 nach 24 ms | Probe + Controller nach 16 ms | **1 Probe (200)** |
| Gültige 206 mit Sprüngen, Hauptplayer A1–G1 | – | je 1 Probe | – | je 1 Probe |

In allen fünf Läufen (Basis ×2, Neu ×3) bestehen jeweils 33/33 Prüfungen: Wiedergabe, Ton, ±10 s und zwei Sprünge an ungepufferte Stellen. Das gezeigte Bild weicht höchstens 0,039 s vom vorab berechneten Soll ab.

Die Controllerabrufe der 206-Fälle bleiben im Bereich der Basis: A1 31–32, A2 34–35, A3 33–34, B1/B2 33–36, B3 49–54, G1 44–45.

Ausreißer: Je Lauf liest ein einzelner B-Fall die 1-MB-Datei 4,4-mal statt 1,6-mal (111–113 Abrufe).

| Lauf | Fall mit Ausreißer |
|---|---|
| Basis-Lauf 1 | B1 |
| Neu-Läufe 1 und 2 | B1 |
| Neu-Lauf 0 | B2 |
| Basis-Lauf 2 | keiner |

Dies ist ein vorbestehendes Zeitverhalten des unveränderten Controllers, nicht dieser Änderung.

Belege: `ergebnisse/mp4-zaehlung/`.

Modell `h2c_session_gate_check.js`:

- Neu 11/11.
- Gegen die Quellen der Basis 9/11: P8 (fremde Origin, 200) und P9 (gleichzeitiger offener Verlauf) scheitern.

## 5. Rückbauten (`werkzeuge/mut_hb.py`, Produktbau, je Kopie neu gebaut)

| Rückbau | erkannt durch |
|---|---|
| HB-M1 anonyme hls.js-Abrufe an dieselbe Origin wieder mit Sitzung | H-seg/H-key 0/7, Audit `segment` 0/2 |
| HB-M2 nur Playlists über den geprüften Loader (Stand 4a75f97) | H-seg/H-key 0/7, Audit `segment` 0/2 |
| HB-M3 anonymer HLS-Versand an fremde Origin senkt nicht | H-seg/H-switch 0/6 |
| HB-M4 angemeldete HLS-Abrufe folgen Weiterleitungen | H-sessredir 0/2 |
| HB-M5 Vorschau mit Standardloader ohne Entscheidung (Stand 4a75f97) | H-seg 1/3 |
| HB-M6 MP4-Probenschlüssel vor `take` (Stand 4a75f97) | Audit `full` 1/2, Modell 9/11 |
| HB-M7 Manifest-Weiterleitung ohne Kettenprüfung | H-mhop 0/3 |
| HB-M8 jeder Abruf des Hauptplayers folgt angemeldet Weiterleitungen | H-sessredir 1/2 |
| HB-M9 Manifest ohne Weiterleitungsfreigabe (Stand 7e4d59e) | H-mredir 1/2, `test_p2_hls_url_length` 8/9 |

9/9 erkannt, alle im Browser. Protokolle: `ergebnisse/rueckbau-logs/`.

## 6. Risikobasierte Regression (Testbau `dist/test`, 34 Prüfer)

**Bestanden (30):**

- `diag_privacy` 49/49, `diag_prod_ext` 13/13, `frame_ui` 61/61
- `h1_cookie_context` 130/130, `h1n_redirect_boundary` 300/300, `h1c_download_contract` 19/19
- `h2b_mp4_function` 8/8, `h2c_mp4_privacy` 6/6, `hls` 24/24
- `hls_variant_guard` 13/13, `manifest_identity` 13/13, `native_hls_completeness` 30/30
- `nocors_extension` 2/2, `nocors_type` 16/16, `preview_alternative` 5/5
- `source_type` 26/26, `type_overflow` 7/7, `type_eviction` 13/13
- `redirect_provenance` 20/20, `player_classification` 8/8, `capture_fallback` 14/14
- `external_seek` 7/7, `handback_seek` 9/9, `media_playlist` 6/6, `hls_reparse` 9/9
- `probe_lifecycle` 14/14, `stall_watch` 7/7, `hls_url_length` 9/9, `probe_effects` 6/6
- `h1n_redirect_ui` 15/15

**INVALID, getrennt gezählt (9, alle wie 4a75f97):**

| Prüfer | INVALID |
|---|---|
| `h1n_redirect_ui` | 5 |
| `auth_prod_ext` | 1 |
| `auth_type_probe_ext` | 1 |
| `auth_type_probe` | 2 |

**Unveränderte FAILs (36):** Die FAIL- und INVALID-Liste ist zeilengleich mit 4a75f97.

| Prüfer | Ergebnis | Hinweis |
|---|---|---|
| `auth_prod_ext` | 4/6, 2 FAIL | |
| `auth_nogo_ext` | 13/19, 6 FAIL | |
| `auth_type_probe_ext` | 16/33, 17 FAIL | |
| `auth_type_probe` | 10/21, 11 FAIL | Korrektur unten |

**Neue FAILs:** keine.

`frame_ui` auf HEAD viermal grün (Regression plus drei Wiederholungen). Einmal brach `frame_ui` ab, in einem wegen der Folgekorrektur abgebrochenen Lauf am Zwischenbau 603fda9 unter dreifacher Parallellast: „HLS im Fenster: Stream-Eintrag in der Auswahl des Hauptfensters“ war leer. Nicht reproduziert; der Beleg liegt bei.

Belege: `ergebnisse/regression/` und `ergebnisse/regression/vergleich/`.

**Prüfstandsänderung `test_p0a_source_type.py`.** Der Prüfer hält ausstehende Antworten zurück, um eine neue Epoche während der HLS-Analyse zu erzeugen. Er hielt nur `xhr` und `media` fest. hls.js lädt jetzt per `fetch`, deshalb hält er auch `fetch` fest, wie es `native_hls_completeness` schon tat. Ohne diese Anpassung erreicht der Kandidat 25/26, mit ihr 26/26; die Basis erreicht 26/26.

**Korrektur zum L4-Bericht.** `test_p0a_auth_type_probe.py` (Testbau) stand nicht auf der L4-Liste:

- 3cbfe6e: 23/23.
- 4a75f97 und neu: identisch 10/21 + 2 INVALID.

Die Ursache liegt in fb43623 (R1-Lebenszyklus). Die eigene Probe an ein Ziel derselben Site, aber fremder Origin (anderer Port), senkt die Entscheidung. Die angemeldete Brücken-Typprobe entfällt danach, ohne stillen Ersatz (0 Aufrufe).

Das folgt der Regel „nur sinkend“ und betrifft nur den Testbau: Die Brückenprobe ist im Erweiterungsbau abgeschaltet (`NATIVE_NET_START = !IS_KADRI`). Es gibt keine Produktänderung; der Befund wird hier nachgetragen. Belege: `ergebnisse/regression/`.

## 7. Verbleibende Einschränkungen

- **Angemeldete HLS-Abrufe nach dem Manifest folgen keiner Weiterleitung.** Leitet bei einer frischen Sitzungswiedergabe ein Level, Segment oder Schlüssel derselben Origin weiter, endet dieser Abruf. hls.js meldet dann einen Fehler, und Kadri wechselt zum nächsten Kandidaten. Eine solche Kette ist vor dem Versand nicht als origin-treu feststellbar; das ist der Preis der durchsetzbaren Grenze.
- **Vorschau bei weitergeleitetem Manifest.** In einem angemeldeten Vorgang folgt die Vorschau keiner Weiterleitung. Bei weitergeleitetem Manifest gibt es dort keine Vorschaubilder (H-mredir: ein 302-Abruf, dann Ende). Die Wiedergabe selbst ist nicht betroffen.
- **Sitzungs-HLS mit fremder CDN.** Ein angemeldeter Vorgang, dessen Playlist auf eine fremde Origin zeigt, sinkt mit deren erstem Abruf. Spätere Abrufe an W laufen anonym. Das ist gewollt; W-Inhalte, die nur mit Sitzung liefern, scheitern dann.
- **Gleichzeitigkeit beim Manifest.** Läuft während des Manifestabrufs ein anderer angemeldeter Abruf an, etwa eine Typprobe eines anderen Kandidaten, sinkt die Entscheidung. Das ist sicher, kann eine Sitzungswiedergabe aber anonym machen.
- **Nicht gemessen:** Live- und LL-HLS (Aktualisierungen und Teilsegmente gehen über denselben Loader, ohne eigenen Browserfall), Firefox, Userscript.
- **Unverändert unabhängig:** Untertitelsuche über das Menü (src/210, eigene Nutzeraktion); Dateiversionsbindung ohne starke Validatoren.
- **Kein Ersatzweg.** Kein nativer Netzrückfall, keine neue Brücke, keine Berechtigung. Explizit angeforderte H1-Sitzungen behalten ihren Vertrag (`h1_cookie_context` 130/130, `h1n_redirect_boundary` 300/300, `h1c_download_contract` 19/19).

## 8. Reproduktion

```bash
# Bau
node tools/build.js && node tools/build.js --test
# Audit 97a9dd2 unverändert (getrennter Arbeitsbaum <audit>, Medien nach dessen README in <medien>)
cd <audit> && KADRI_EXT=<repo>/dist/chrome TMPDIR=<medien> PYTHONPATH=<audit>/tests \
  <loopback-huelle> python3 -u docs/handoffs/audit-h2c-session-lifecycle/bedienung.py segment   # master variant fresh full …
# Eigener HLS-Prüfer
cd <repo>/tests && KADRI_EXT=<repo>/dist/chrome TMPDIR=<medien> <loopback-huelle> python3 -u test_h2c_hls_session_ext.py
# Modell
node tests/h2c_session_gate_check.js
# Rückbauten
NS_WRAP=<loopback-huelle> AUDIT_ROOT=<audit> TMPDIR=<medien> python3 docs/handoffs/h2c-r1-hls-session-boundary/werkzeuge/mut_hb.py
```

`<loopback-huelle>` startet den Befehl in einem eigenen Netz-Namespace, der nur Loopback hat, und unter xvfb. Browser: Chrome for Testing 158.0.8127.88. Pfade in den Belegen sind durch Platzhalter ersetzt.

## 9. Stand

H2 bleibt bis zur unabhängigen Nachabnahme offen; keine Selbstfreigabe. H3, die DASH-Sperre, die Gates 2–4 sowie alle Plattform- und Release-Sperren sind unverändert. Kein öffentlicher Push, kein PR, kein Merge, kein Release.
