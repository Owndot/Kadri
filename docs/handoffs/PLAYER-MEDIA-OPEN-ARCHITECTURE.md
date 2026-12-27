# Offene Architekturaufgaben: Direktmodus und Medienleser

Grundlage: `PLAYER-MEDIA-COMPATIBILITY.md` und `PLAYER-MEDIA-SECURITY-NOTES.md`, Produktstand 1.12.19 (`494ebe3`).

## Entscheidung des Product Owners

- 1.12.19 bleibt für die kontrollierte praktische Erprobung unverändert.
- **Die Abschwächung von H2 im Direktmodus ist weder dauerhaft akzeptiert noch sicherheitstechnisch freigegeben.**
- Über weitere Einschränkungen wird erst nach der Bewertung auf dem Gerät entschieden.
- Bis dahin keine Produktänderungen und keine erneute Gesamtregression. Alle Freigabesperren bleiben bestehen.

## Aufgaben

Alle vier sind offen. Die Ansätze sind Vorschläge, keine Festlegung.

### A1 · Sichere vollständige Bedienung des Originalvideos
- **Stand:** Kadri bedient das Element der Seite. Bei „Spulen frei“ mit Netzadresse stützt sich das auf den Laufzeitbeleg `elemLoadsOneFile`, der schwächer ist als die H2-Garantie. Im begrenzten Modus fehlen weite Sprünge. Auch Fortsetzen und Tempo können die Seite weiterladen lassen.
- **Zu klären:** Welche Bedienung am Original gilt als kontrolliert, und welcher Beleg reicht dafür?
- **Erledigt, wenn:** für jede Bedienhandlung feststeht, welche nativen Abrufe sie auslösen darf, und ein Prüfer das am Server nachweist.

### A2 · Freies Spulen ohne unkontrollierte native Folgeabrufe
- **Stand:** Ein Sprung löst einen nativen Bereichsabruf an der schon geladenen Adresse aus. Antwort und neue Weiterleitungen kann Kadri nicht prüfen. HLS mit Selbstbezug (Klasse N6/N7) ist nicht ausgeschlossen und auf Android nicht gemessen.
- **Ansätze:** mehr Quellen im eigenen Player lesen; Medienabrufe des Tabs während des Direktmodus auf die bekannte Adresse eingrenzen (hilft nicht gegen Selbstbezug und kann andere Medien der Seite stören); sonst nur im geladenen Teil spulen.
- **Erledigt, wenn:** N1 bis N8 auch bei Sprüngen im Direktmodus null ungeprüfte Folgeabrufe zeigen oder freies Spulen dort entfällt.

### A3 · Schutz des Hintergrundabrufs vor privaten Netzwerkzielen
- **Stand:** Lokale Namen und private IP-Adressen sind gesperrt, auch nach Weiterleitungen. Ein öffentlicher Name, der im DNS auf eine private IP-Adresse zeigt, wird nicht erkannt. Das betrifft alle Hintergrundabrufe, nicht nur `media-range`.
- **Ansätze:** prüfen, ob der Browser die aufgelöste Adresse vor dem Senden bereitstellt oder solche Ziele selbst sperrt; Verhalten auf Android messen. Eine Prüfung erst nach der Antwort verhindert den Abruf nicht.
- **Erledigt, wenn:** ein Prüfer mit umgelenktem DNS null Anfragen am privaten Ziel zeigt oder die verbleibende Grenze ausdrücklich entschieden ist.

### A4 · Unabhängige Bewertung der anonymen Wiederholungslogik
- **Stand:** Nach fehlgeschlagenem Lesen durch die Seite fragt der Hintergrund anonym nach, nach HTTP 401 oder 403 nur bei fremder Origin. Neu gegenüber H1 ist der anonyme Ersatz eines Seitenabrufs, der an der eigenen Origin mit Sitzung begann.
- **Zu prüfen:** Vereinbarkeit mit dem H1-Vertrag, Umgang mit einer ausdrücklichen Ablehnung des Servers, Anzahl der Nachfragen, Referer und fehlende `Origin`-Kopfzeile.
- **Erledigt, wenn:** eine Stelle, die den Code nicht entwickelt hat, ein schriftliches Urteil vorlegt. Die bisherige Bewertung stammt vom Entwickler selbst.

## Rückmeldung aus der Erprobung
Hilfreich je Seite: eigener Player oder Direktmodus, Spulen frei oder begrenzt, dazu die anonymisierte Diagnose (Zeilen „Leseweg“ und „Direktmodus“).

### Erste Rückmeldung vom Gerät (zu 1.12.19)

Der Player öffnet sich jetzt auf den vorher gescheiterten Seiten. Gemeldet wurden zwei Mängel, behoben in 1.12.20 (Skript 19.32):

| Mangel | Ursache | Lösung |
|---|---|---|
| Player braucht länger, bis das Bild läuft | Standbild bis zum eigenen Bild, weil sich fremde Quellen nicht spiegeln lassen. Dazu Einzelanfragen nacheinander und ein verworfener Filmanfang | Laufendes Seitenbild bis zum synchronen Umschalten. Leser beginnt an der richtigen Stelle und fasst Anfragen zusammen |
| Seite steht nach dem Schließen noch an der alten Stelle | H2 (b): kein Sprung an Elementen mit Netzadresse, auch bei belegten Dateien | Sprung nur mit eigenem Dateibeleg (`PLAYER-MEDIA-SECURITY-NOTES.md`, Abschnitt 4), sonst merkt sich Kadri die Stelle |

Messung mit 200 ms Netzlaufzeit je Anfrage in Desktop-Chromium: erstes bewegtes Bild vorher nach 2,1 bis 2,3 s, jetzt nach wenigen Millisekunden. Programm: `tests/test_media_return_ext.py`. Android und Vivaldi wurden nicht gemessen.

Bei nativem HLS bleibt die Seite nach dem Schließen stehen. Ein Sprung dort gehört zu A2 und ist nicht entschieden.

### Zweite Rückmeldung vom Gerät (zu 1.12.20)

Behoben in 1.12.21 (Skript 19.33), Programm `tests/test_player_touch_ext.py`:

| Mangel | Ursache | Lösung |
|---|---|---|
| „Spulen nur im schon geladenen Teil“ | Startbild oder Vorschauclip der Seite galt als HLS-Hinweis | engerer Beleg, siehe Sicherheitsnotiz Abschnitt 5 |
| Bild läuft, Bedienung erscheint beim Tippen nicht | Fehlerbild nachgestellt: Scheitert beim Vollbild das Anheben des Seitenvideos, bleibt die Bedienung unter der Vollbildfläche. Ob das auf dem Gerät der Auslöser war, ist nicht belegt | Ebenen getrennt anheben, Wächter, Tipp auf die Fläche holt die Bedienung zurück |
| keine Vorschaubilder beim Spulen | MP4, WebM und Direktmodus zeigten nur schon gesehene Stellen | ein Schlüsselbild je Stelle, im Direktmodus springt das große Bild mit |

Die Rückgabe der Stelle beim Schließen aus 1.12.20 scheiterte auf Seiten mit Startbild an demselben Beleg. Der Test von 1.12.20 hatte kein Startbild.

### Dritte Rückmeldung vom Gerät (zu 1.12.21)

„Beim Öffnen steht manchmal Live, später erst die echte Zeit.“ Behoben in 1.12.22 (Skript 19.34), `src/160-player-anzeige.js`
`lenOf`, Fälle `len…` in `tests/test_player_touch_ext.py`:

- Ursache: Jede unbekannte Länge galt als Live, also auch das Laden und eine kurz auf „unendlich“ stehende Seitenquelle.
- „Live“ braucht jetzt einen Beleg: HLS-Liste ohne Ende, Kamerastrom oder ein Seitenvideo, das 3 s lang unendlich bleibt.
- Beim Laden zeigt Kadri Länge und Stelle des Seitenvideos, ohne diese „–:––“. Es entsteht kein zusätzlicher Abruf.

### Vierte Rückmeldung vom Gerät (zu 1.12.22)

„Spulen nur im schon geladenen Teil“ bei einer normalen MP4. Behoben in 1.12.23 (Skript 19.35), Fälle `redir…` und `byteno` in
`tests/test_player_touch_ext.py`:

- Ursache: Die Quelle leitet weiter. Der Browser meldet den ersten Abruf unter der Startadresse, jeden weiteren Bereich unter dem
  Ziel. Kadri hielt das Ziel für ein HLS-Stück. Deshalb ging der erste Sprung, ein späterer nicht mehr.
- Lösung: Weiterleitung nachweisen, siehe Sicherheitsnotiz Abschnitt 6.
- Die anonymisierte Diagnose nennt jetzt auch nach dem Schließen den letzten Player, den Beleg und den Status der Leseprobe.

## Fünfte Rückmeldung vom Gerät: Spulkreis reagiert in den ersten Sekunden nicht (1.12.24)

**Ursache.** `M()` lieferte beim Laden das eigene, noch leere Videoelement: keine Länge, also kein Spulbereich. Leiste,
±10 s, Wischen und Pause liefen ins Leere (Pause ging nach dem Laden verloren). Zusätzlich brach ein Zug ab, sobald die
eigene Kopie fertig war: Quelle und Länge änderten sich, und beim Umhängen der Bedienung verlor die Leiste den Finger.

**Lösung.** Bis zu den ersten Metadaten steuert `M()` den Griff `early` (`src/130`): Länge und Stelle vom Seitenvideo.
`earlySeek` (`src/170`) führt den Sprung aus:

- Seitenvideo läuft, `origFullDrive()` und Stelle erreichbar: Das Bild der Seite springt sofort, die eigene Kopie holt auf.
- sonst (z. B. HLS): Standbild und Ladekreis; die eigene Kopie beginnt an der gewählten Stelle. Kein Eingriff am Seitenvideo.
- Pause bleibt nach dem Laden bestehen (`userHold`); ein laufender Zug gilt weiter (`sameVid`, `regrab`).
- Schließen beim Laden übergibt die gewählte Stelle bzw. merkt sie für das nächste Öffnen.

**H2.** Keine neue Freigabe: dieselbe Grenze wie im Direktmodus. `tests/h2b_native_decision_check.js` führt die neue
Sprungstelle im Bestand und prüft ihre Wache; ohne `origFullDrive()` ist der Prüfer rot. Die offene H2-Abschwächung
bleibt unverändert nicht freigegeben.

**Nachweis.** `tests/test_player_touch_ext.py`, Gruppe B (`slowmp4`, `slowhls`, `slowno`): Kadri erhält die ersten Antworten
2,2 s verzögert. Verglichen mit 1.12.23 in fünf der Fälle: dort reagierte die Leiste beim Laden nicht. Nicht geprüft: echtes
Gerät, Android 17, Vivaldi.

## Sechste Rückmeldung vom Gerät: Vorschaubild fehlt beim ersten Ziehen, Teilbild beim Wischen (1.12.25)

**Vorschaubild, Ursachen.** (1) `prevWarm` lief 1,5 s nach dem Start auch beim eigenen MP4-/WebM-Weg, setzte dort die
Vorschau zurück und vergaß die Fingerstelle; danach galt ein Bild vom Filmanfang als das nächste. (2) Beim Laden und im
Direktmodus gab es nur die Zeit. (3) Lag der Finger still, wurde nach dem Umschalten nichts nachgeholt.

**Lösung.** `prevWarm` lässt diesen Weg aus, `prevReset` behält die Fingerstelle, misslungene Bilder werden bis zu dreimal
wiederholt. Springt das große Bild mit, kopiert `bigSnap` das kleine daraus: kein zusätzlicher Abruf, nur mit Bildmeldung zu
genau dieser Stelle. Die Kopie fremder Bilder ist vom Browser gesperrt und wird nur angezeigt, nie ausgelesen.

**Teilbild.** Die Schutzebene gegen unvollständig erneuerte Videobilder (Chrome auf Android) lag nur über der eigenen Kopie.
Jetzt liegt sie über dem Bild, das zu sehen ist (`shownPic`: Seitenvideo, Spiegelbild oder eigene Kopie), auch über dem
Standbild, und bleibt, bis die großen Zahlen ausgeblendet sind. Geschütztes Video (`mediaKeys`) bleibt ohne Ebene.

**Nachweis.** `tests/test_player_touch_ext.py`, Gruppen E (erstes Ziehen) und G (Wischen). Der Darstellungsfehler selbst ist auf
dem Prüfrechner nicht auslösbar; belegt ist, dass die Ebene in 1.12.24 beim Laden und im Direktmodus fehlte und jetzt durchgehend
alles abdeckt. Nicht geprüft: echtes Gerät.

## Siebte Rückmeldung: kein Vorschaubild auf Facebook, allgemeine Durchsicht (1.12.26)

**Facebook, Ursache.** Dort wird das Video der Seite meist gespiegelt. Die Vorschau brauchte eine zweite Datei (MP4 des Beitrags),
die ein eigenes Element nativ geladen hätte. Das ist seit `34f0d85` (H2) gesperrt; übrig blieb „nur Zeit“. Eine bekannte Folge der
Schutzregel (`H2-SICHERE-WIEDERGABE.md`), kein gewolltes Verhalten.

**Lösung.** Steuert Kadri das gespiegelte Video (`M() === orig`, Daten kommen aus dem Datenstrom der Seite), springt es beim Ziehen
mit, und `bigSnap` kopiert die kleine Vorschau daraus. Kein Abruf durch Kadri, keine geratene Datei; ohne echtes Bild bleibt es bei
der Zeit. Spielt die Seite nachweislich eine einzelne Datei, wird sie nicht mehr nur gespiegelt (ansehen), sondern im Direktmodus
bedient. Es gilt dieselbe Wache `origFullDrive()` wie auf anderen Seiten. **Die Ausnahme für Facebook/Instagram entfällt damit
nur für diesen Fall; die H2-Abschwächung selbst bleibt unverändert nicht freigegeben.**

**Weitere gefundene Fehler**

| Fehler | Ursache | Lösung |
|---|---|---|
| MP4 hängt am Anfang (Start bei 0:00 oder Zurückspulen dorthin), dasselbe Stück wird endlos geladen | Ausgleich der Schnittliste abgerundet: erstes Bild Mikrosekunden vor null, der Browser verwirft den Anfang (24, 30, 60 Bilder/s mit B-Bildern) | `m4timeline` rundet auf; nach fünf nicht angenommenen Versuchen folgt der nächste Weg |
| Tipp auf den Knopf, bevor die Seite etwas geladen hat: nur Spiegelbild ohne Bedienung bis zum Schließen | `resolve` verwarf die Quelle bei `readyState 0`; die Entscheidung fiel vor den ersten Daten | `loadingOwn` (Adresse steht am Element, kein Fehler, kein Quellwechsel); `waitOrig` wartet auf die ersten Daten |
| HLS vom Server verweigert: Player ging in dieser Lage zu | Seitenvideo wurde vor der ersten lesbaren Liste angehalten | erst nach `MANIFEST_PARSED` anhalten, wie bei Dateien |
| Bild und Ton liefen unter dem ruhenden Finger weiter | nur beim Wischen übers Video angehalten | auch auf der Leiste, wenn das große Bild mitspringt |
| Tempo blieb nach dem Schließen am Seitenvideo; Tempo beim Laden ohne Wirkung | nicht zurückgesetzt bzw. nur an der leeren Kopie gesetzt | beides behoben |

`test_p1_handback_seek`, `test_p0a_capture_fallback` und `test_p0a_nocors_type` schlugen seit `ff99221` wegen `readyState 0` fehl und
bestehen jetzt unverändert. Zwei Erwartungen wurden an frühere Entscheidungen angepasst: reine Adressänderung ist kein
Dokumentwechsel (`ad08006`), zeitliche Nähe ist keine Bindung (`ff99221`).

**Nachweis.** `tests/test_fbown.py` (Pixelvergleich mit dem laufenden Reel, kein Abruf, Abbrechen), `tests/test_player_touch_ext.py`
Gruppen N (Seite lädt noch), R (ruhender Finger, Tempo), E/G `capmse`, `tests/h2c_mp4_ctl_check.js` (Bildraten). Nicht geprüft:
echtes Facebook, echtes Gerät.

**Gesamtlauf 1.12.26:** 184 Prüfprogramme. 33 auffällig, jeweils mit 1.12.25 verglichen: keine Verschlechterung am Produkt. 15 davon sind geklärt
(Prüferwartung oder Messmaß veraltet; fünf DASH-Prüfer brachen schon beim Einlesen ab und prüfen wieder). 18 bleiben mit demselben
Ergebnis wie vorher offen: überholte Erwartungen aus der Zeit vor H2-C (angemeldete Typproben, Raten von Quellen aus dem Netz),
Prüfumgebung ohne IPv6 bzw. BFCache, Cookies im Prüfbrowser, und `test_frame_ui`.

**Offen, kein Playerfehler:** In eingebetteten Fenstern, in die Kadri erst nach Streambeginn geladen wird, fehlt die sichere Zuordnung
der HLS-Liste zum Video. Der Stream wird dort nicht zum Speichern angeboten (`test_frame_ui`, seit mindestens `a32b3e6`).

## Achte Rückmeldung: Vorschaubild sofort und bei schlechtem Netz, Downloads (1.12.27)

### Vorschaubilder

**Vorher.** Für jedes Bild sprang ein zweites, stummes Video an die Fingerstelle und lud dafür ganze Stücke. Bei schlechtem Netz kam
das erste Bild nach 0,6 bis 5,5 Sekunden oder gar nicht, und der Film lud daneben weiter.

**Jetzt** (`src/128-vorschaubilder.js`, Ablauf in `src/230-player-vorschau.js`):

1. Beim Berühren erscheint sofort das nächstgelegene gemerkte Bild, mindestens das gerade laufende. Es ist abgedunkelt, bis das
   richtige da ist.
2. Danach wird genau **ein Schlüsselbild** der Fingerstelle gelesen: bei MP4/WebM über das Inhaltsverzeichnis, bei HLS der Anfang des
   Stücks (TS mit H.264 oder fragmentierte MP4). Meist wenige KB statt eines ganzen Stücks.
3. Läuft der Film ruhig und ist er weit genug vorausgeladen, kommt im Hintergrund ein Raster über die ganze Länge dazu, erst grob,
   dann feiner. Obergrenze 4 MB je Video. Im Datensparmodus lädt Kadri im Hintergrund nichts.
4. Liegt der Finger auf der Leiste, hält der Film seine Abrufe an, solange er genug Vorrat hat. Wird der Vorrat knapp, lädt er sofort weiter.
5. Direktmodus und Spiegelung: Die Seite lädt selbst. Bei langsamer Leitung steuert Kadri dort nicht mehr jede Zwischenstelle an.

Verschlüsselte Streams, andere Codecs in TS und Browser ohne die nötigen Schnittstellen behalten den bisherigen Weg.

**Gemessen** (nachgebaute Server, je zwei Züge an nie gesehene Stellen, Millisekunden bis zum ersten / bis zum richtigen Bild):

| Fall | Netz | 1.12.26 | 1.12.27 |
|---|---|---|---|
| MP4 | gut | 1 / 126 | 17 / 17 |
| HLS | gut | 15 / 207 | 14 / 14 |
| Direktmodus | gut | 112 / 262 | 11 / 335 |
| MP4 | 1,6 Mbit/s, 300 ms | 603 / 1328 | 1 / 673 |
| HLS | 1,6 Mbit/s, 300 ms | 5531 / 5531 | 11 / 850 |
| WebM | 1,6 Mbit/s, 300 ms | 813 / 1484 | 1 / 1426 |
| Direktmodus | 1,6 Mbit/s, 300 ms | 2103 / 2103 | 5 / 2072 |
| Datenstrom der Seite | 1,6 Mbit/s, 300 ms | 5031 / 5031 | 6 / 4530 |

Jeweils der langsamere der beiden Züge. Beim schnellen Ziehen steht jetzt durchgehend ein Bild über dem Finger (vorher 0 bis 60 % der Zeit
bei Direktmodus, Datenstrom und HLS). Der Film läuft vor dem Ziehen so flüssig wie in 1.12.26 (14 s, gleiche Standzeit).

**Grenze.** Im Direktmodus und bei gespiegelten Videos ohne bekannte Datei kommt das genaue Bild erst, wenn die Seite die Stelle geladen hat.

### Downloads

| Fehler | Ursache | Lösung |
|---|---|---|
| Facebook/Instagram: Helfer bietet nichts an | Das Element zeigt nur eine `blob:`-Adresse; seit `2b95525` fielen deshalb alle MP4 weg | fertige Datei anbieten, wenn sie dieselbe Video-Kennung trägt wie die Stücke, die dieses Element gerade lädt (`playingAsset`, `assetFiles`) |
| Tipp gleich nach dem Start | Kennung noch unbekannt | kurz warten statt ablehnen |
| Eingebettete Fenster: Stream fehlt im Menü | Kadri fragte die schon geladenen Listen ab, bevor die eigene Prüfung bereit war | Abfrage ist jetzt die letzte Anweisung des Starts |
| Fenster mit leerem Startdokument | Herkunft nicht erkennbar | Herkunft kommt vom Browser (`sender.origin`), nur für Helfer-Download und anonyme Leseabrufe |
| Datei ohne Endung oder hinter Weiterleitung | nicht als Datei erkannt | anbieten, wenn das Element nachweislich genau eine Datei lädt |
| WebM und andere Formate | unklare Meldung | eigener Text: Die Helfer-App speichert MP4 und HLS |

**Grenzen.** Die Helfer-App speichert kein WebM, keine nur im Speicher erzeugten Videos und keine Datei, deren Server die Länge verschweigt.

**Nachweis.** `preview_peek_check.js` (mit Rückbauten), `test_preview_hls_ext.py`, `test_preview_speed_ext.py`, `test_fb_preview.py`,
`asset_files_check.js` (mit Rückbauten), `test_download_forms.py`, `test_fb_download.py`. Nicht geprüft: echtes Facebook, echtes Gerät.

**Gesamtlauf 1.12.27:** 189 Prüfprogramme, 23 auffällig, 17 davon mit denselben Befunden wie in 1.12.26. Bei sechs passte die Erwartung des
Prüfers nicht mehr zur neuen Vorschau oder zum neuen Start (`test_player_touch_ext` N, `test_h2c_guard_ext` E10/E11, `test_h2c_app_output_ext`,
`test_mp4_to_hls_ext`, `diag_privacy_check`, `passive_player_capture`). Sie sind angepasst und bestehen.

## Neunte Rückmeldung: Server weist die Helfer-App mit HTTP 403 ab (1.12.28)

**Befund vom Gerät.** Eine MP4 lief in Kadri, der Helfer-Download scheiterte nach 2 s mit `http_403` in der Phase `mp4-get`. Der Vergleich
aus dem Browser ergab HTTP 200 ohne Cookies und Referer, mit Referer und mit Sitzung. Eine Anmeldung fehlte also nicht: Der Server gibt die
Datei dem Browser und lehnt die Verbindung der App ab. Woran er sie erkennt, ist von hier aus nicht feststellbar.

**Entscheidung.** Die Helfer-App bekommt keine Cookies. (Berichtigt mit 1.12.30: Hier stand, sie werde „nicht als Browser getarnt“. Das war
ungenau: Browser-Kennung und Seitenherkunft schickt sie seit dem Anfragekontext mit.) Stattdessen speichert Kadri die Datei selbst
(`src/095-browser-speichern.js`), auf dem Weg, auf dem der Player sie ohnehin liest: Hintergrundzweck `media-range`, immer anonym.

| Punkt | Verhalten |
|---|---|
| Auslöser | Tipp auf „Im Browser speichern“ im Menü am Video, oder Fortsetzung eines getippten Helfer-Downloads (MP4, `http_401/403`), wenn der Vergleich ohne Cookies gelingt. Nicht bei 404, 429, 451 oder 5xx |
| Zweiter Download | Im selben Dokument geht derselbe Server direkt über den Browser |
| Laden | drei Stücke gleichzeitig, 128 KiB bis 2 MiB je nach Leitung, Wiederholung je Stück, Warten bei Funkloch oder Hintergrund |
| Vollständigkeit | Größe, ETag/Änderungsdatum und Endadresse müssen bei jedem Stück gleich bleiben; MP4 braucht `moov` und `mdat`. Sonst keine Datei |
| Rückfrage | Die Frage nach der Browsersitzung kommt nur noch, wenn beide Abrufe ohne Cookies scheitern |
| Bedienung | Stand und Abbruch im Download-Menü, Ergebnis in der Diagnose |

**Grenzen.** Die Seite muss offen bleiben. Die Datei liegt in den Downloads des Browsers, nicht in `Download/Video-Assistent`. Höchstens 2 GB.
Streams (HLS, DASH), die nur der Helfer-App verweigert werden, bleiben offen. Firefox und Userscript haben diesen Weg nicht.

**Nachweis.** `test_browser_save_ext.py` (Seite und Medienserver auf verschiedenen Sites, echter Helfer-Kern), `download_diag_check.js`.
Drei Rückbauten (Kennungsprüfung, Vollständigkeitsprüfung, Abruf ohne Referer) wurden jeweils erkannt. Nicht geprüft: die gemeldete Seite, echtes Gerät.

**Regression 1.12.28.** Kein neuer Gesamtlauf, sondern die betroffenen Programme: Downloads (`test_mp4` 149/149, `test_direct_dl` 87/87,
`test_download_forms` 51/51, `test_dl_sheet` 41/41, `test_dash_dl` 29/29, `test_fb_download` 10/10), Sitzungsgrenzen (`h1n_bridge_boundary` 374/374,
`h1_bridge_context` 213/213, `test_h1n_redirect_ui_ext` 31/31, `test_h1c_download_contract_ext` 19/19), Fenster und Menüs, Diagnose, Facebook,
Kopplung mit der unveränderten P4-APK-Gegenstelle 74/74.

## Zehnte Rückmeldung: „Wieder das gleiche Problem“ (1.12.29)

**Befund vom Gerät.** Mit 1.12.28 lehnte derselbe Server die App erneut ab, und Kadri hatte das Speichern im Browser begonnen (Stand 0 %, wenige
Sekunden nach dem Tipp). Ob die Datei ankam, geht aus der Diagnose nicht hervor. In der Nachstellung kam sie an, sah aber wie ein Fehlschlag aus:
Die App meldet „Download fehlgeschlagen“, das Erweiterungsmenü ebenso, und Kadris Hinweis verschwand nach 2,4 s, auf weißem Grund kaum lesbar.
Nach jedem Neuladen der Seite begann der vergebliche Versuch von vorn.

| Punkt | 1.12.28 | 1.12.29 |
|---|---|---|
| Anzeige | Hinweise von je 2,4 s | Karte bleibt vom Start bis zum Ergebnis: Prozent, MB, Restzeit, Abbrechen, Grund bei Fehlschlag, erneut versuchen |
| Derselbe Server später | erst wieder die App, dann der Browser | gleich im Browser, 14 Tage lang, auch nach Neuladen. Lehnt er auch den Browser ab, wird er vergessen und die App wieder angeboten |
| Erkennen der Abweisung | nach 2 s | nach 0,7 s |
| Gleichzeitige Stücke | 3 | 4 (42 MB bei 1,5 MB/s je Verbindung: 12,4 s → 8,4 s, je eine Messung) |
| Erweiterungsmenü | „Fehlgeschlagen: Server verlangt Anmeldung“ | Stand des Speicherns mit Abbrechen. Der App-Auftrag gilt nur noch als Fehler, wenn auch der Browser die Datei nicht bekam |
| Text bei HTTP 403 | „Server verlangt Anmeldung“ | „Server lässt die Helfer-App nicht zu“ |
| Seite verlassen | Speichern bricht still ab | der Browser fragt nach |
| Diagnose | `läuft 0 %` in Zehnerschritten | eigene Zeile: Zustand, MB, Dauer, Weg, Abrufe, Wiederholungen, letzter Fehler, Auslöser |

**Download-Blatt mit nur einem Eintrag.** Die Relay-Spur derselben Diagnose zeigt ein Blatt mit einem Eintrag, kurz nachdem ein neues Video begann.
Nachgestellt: Beim Tipp während eines Videowechsels stand die neue Quelle noch nicht fest, oder das ersetzte Video wurde noch angeboten. Jetzt wartet
das Blatt bis zu 2 s auf die neue Quelle, aber nur, wenn noch gar nichts erkannt ist (`pageDlSoon`, `src/105`).

**Grenzen.** Die Meldung der App selbst („Zugriff abgelaufen“) steht in der APK und bleibt beim ersten Mal; die Karte erklärt sie. In eingebetteten
Fenstern und bei offenem Player bleibt es bei kurzen Hinweisen; nach dem Schließen des Players erscheint die Karte. Die Grenzen aus 1.12.28 gelten weiter.

**Nachweis.** `test_browser_save_ext.py` mit den neuen Gruppen `karte`, `merken`, `wechsel`, dazu `browser_save_memory_check.js`. Rückbauten (kein Warten,
nichts merken, Karte verschwindet, keine Nachfrage) wurden erkannt. Nicht geprüft: die gemeldete Seite, echtes Gerät.

**Regression 1.12.29.** Kein neuer Gesamtlauf, sondern die betroffenen Programme: `test_browser_save_ext` 86/86, `test_mp4` 149/149, `test_direct_dl` 87/87,
`test_download_forms` 51/51, `test_dl_sheet` 41/41, `test_dash_dl` 29/29, `test_fb_download` 10/10, `test_dash_wrong_video` 25/25, `test_mp4_origin_ext` ohne
Befund, `test_h2c_mp4_ext` 39/39, `test_h2c_no_native_ext` 15/15, `test_frame_ui` 61/61, `h1n_bridge_boundary` 374/374, Kanal- und Helfer-Prüfungen, P4-Gegenstelle 74/74.
Dabei gefunden und behoben: Das Menü im Player zeigte das Ende eines Downloads bis zu 1,5 s später als die Diagnose, und das Blatt wartete anfangs auch
bei schon klarer Auskunft. `test_p0a_auth_type_probe_ext` bleibt auffällig wie vorher: Der mit 1.12.28 verglichene Teil hat dieselben Befunde; in beiden Fassungen
lief das Programm in die Zeitgrenze.

## Elfte Rückmeldung: Video soll beim Spulen weiterlaufen, Download auch mit der Helfer-App versuchen (1.12.30)

### Spulen auf der Leiste

**Befund vom Gerät.** Beim Ziehen auf der Leiste lief das große Bild mit. Das kam mit 1.12.21 bis 1.12.26 hinzu, damit auch ohne eigenen Leser ein
Vorschaubild da ist (Laden, Direktmodus, Spiegelung). Der Product Owner will das frühere Verhalten: Der Film läuft weiter, nur das kleine Bild zeigt,
was kommt, und gesprungen wird beim Loslassen.

| Lage | 1.12.29 | 1.12.30 |
|---|---|---|
| Eigener Player lädt noch, Direktmodus, Spiegelung | großes Bild springt mit | Film läuft weiter, Sprung erst beim Loslassen |
| Vorschaubild im Direktmodus | aus dem springenden großen Bild | Schlüsselbild aus genau der Datei, die das Element nachweislich lädt, anonym gelesen |
| Server gibt Kadri die Datei nicht, oder Datenstrom ohne bekannte Datei | Bild aus dem springenden großen Bild | Zeit und schon gesehene Stellen |
| MP4 mit einer Tonspur, die der Browser im eigenen Player nicht nimmt | keine eigene Vorschau | Vorschau aus der Bildspur |
| Wischen direkt über das Video | großes Bild folgt | unverändert |
| Einstellung „Spul-Vorschau: Im Bild“ | nur im eigenen Player nötig | stellt das Mitspringen überall wieder her |

`bigSnap` entfällt. Die weiter oben beschriebenen Lösungen „großes Bild springt mit“ (Dritte und Siebte Rückmeldung) gelten nur noch mit dieser Einstellung.
Es wird weiterhin keine Datei geraten.

### Helfer-App bei abweisenden Servern

**Befund vom Gerät.** Mit 1.12.29 speichert der Browser das Video. Der Product Owner möchte es trotzdem auch mit der Helfer-App versuchen können.

1. **Kadri:** Bei gemerkten Servern steht hinter „Im Browser speichern“ jetzt „Trotzdem mit Helper versuchen“ (Webseiten-Knopf und Player). Wird die App
   wieder abgewiesen, geht es wie bisher von selbst im Browser weiter.
2. **App (neue APK):** Nach HTTP 403 auf den ersten Abruf folgt dieselbe Adresse höchstens dreimal in anderer Form, jede einmal: wie ein Videoplayer
   (Bereich ab 0, HTTP/2), ebenso ohne Seitenherkunft, zuletzt unter dem eigenen Namen der App. Einzelheiten: `DOWNLOADS-C2.md` und
   `NETWORK-SECURITY-C1.md` im Helfer-Repository.
3. **Zusammenspiel:** Die App meldet die Fähigkeit `mp4dl.forms`. Was eine ältere App nicht bekam, darf die neue einmal zuerst versuchen. Erst ihre eigene
   Abweisung wird für sie gemerkt. Die Diagnose nennt die Antworten („Versuche der App 403 / 206“).

**Verworfen.** Die im Browser geladenen Daten über den Kopplungskanal an die App zu geben: Die Seite müsste genauso offen bleiben, und der Kanal ist
bewusst nur für kurze Steuerbefehle gebaut. Ebenso Cookies für die App und ein nachgebildeter Browser-Fingerabdruck.

**Grenze.** Keine Zusage. Erkennt ein Server Programme außerhalb des Browsers grundsätzlich, bleibt nur der Browser. Welche Form der gemeldete Server
annimmt, ist von hier aus nicht feststellbar. Streams (HLS, DASH) sind unverändert.

### Nachweis

- **Spulen:** `test_player_touch_ext.py`, neue Gruppe S: acht Lagen (eigener Player, Laden, Direktmodus, Spiegelung), je Loslassen und Abbrechen. Gezählt
  werden Sprünge und Pausen am Element der Seite. Gegenprobe: An 1.12.29 scheitert die Spiegelung in allen 8 Punkten. `test_fbown` 23/23, `test_fb_preview` 10/10,
  `test_preview_hls_ext` 47/47, `test_preview_speed_ext` mit neuen Fällen für „nur die Seite kennt die Datei“ (Standard und „Im Bild“).
- **Downloads in Kadri:** `test_browser_save_ext` 99/99 mit der neuen App, davon 13 in der neuen Gruppe `formen`; Abweisung, Merken, Karte und Wechsel zusätzlich
  44/44 mit der bisherigen App. `browser_save_memory_check` 14/14, `download_unit_check` 146/146.
- **App (JVM):** Download-Engine 50/50, Netzschicht 39/39, HLS 314, DASH 254. 70 Rückbauproben der Engine und 6 der Netzschicht erkannt; eine weitere Probe entfiel,
  weil sie gleichwertigen Code änderte.
- **Regression:** `test_mp4` 149/149, `test_direct_dl` 87/87, `test_download_forms` 51/51, `test_dl_sheet` 41/41, `test_dash_dl` 29/29, `test_fb_download` 10/10,
  `test_dash_wrong_video` 25/25, `test_frame_ui` 61/61, `test_player_menu_access` 18/18, `test_media_direct_ext` 27/27, `test_media_compat_ext` 217/217, `test_h2c_mp4_ext` 39/39, `test_h2c_no_native_ext` 15/15
  und die Node-Prüfungen. Kein Gesamtlauf. Vier Programme fielen im Parallellauf in einzelnen Punkten auf (`test_mp4`, `test_dl_sheet`, `dash_integration_check`,
  `test_preview_speed_ext` 63/64) und waren einzeln wiederholt grün, beim letzten nur die betroffenen Fälle (10/10).
- **P4-Paket:** Erweiterung zweimal gebaut und bytegleich, Kanal 74/74, Download-Kette 44/44 gegen die neue Gegenstelle. Neue P4-APK 1.0.21 mit Wegwerfschlüssel,
  Paketprüfung bestanden, Installation und Start auf dem Emulator (Android 14). Die weiteren Anfrageformen sind nur in den JVM- und Browserprüfungen gelaufen,
  nicht auf einem Android-Gerät. Alle Freigabesperren unverändert.
- **Nicht geprüft:** die gemeldete Seite, echtes Facebook, S26 Ultra, Android 17, Vivaldi.

## Zwölfte Rückmeldung: Vorschau in falscher Form, altes Bild von weit weg, Downloads „wie im Browser“ (1.12.31)

### Vorschaukasten

**Befund vom Gerät.** Bei Hochkant-Videos erschien der Kasten am Anfang manchmal quer. Und ein Bild vom Filmanfang blieb stehen, wenn man schon bei
Minute 20 war und dort noch geladen wurde.

| Lage | 1.12.30 | 1.12.31 |
|---|---|---|
| Größe der eigenen Kopie noch unbekannt | geratenes Querformat 16:9 | Form des gezeigten Bildes, sonst des Videos, das man gerade sieht |
| Größe überhaupt unbekannt | geratenes Querformat | kein Kasten, nur die Zeit |
| Richtiges Bild lädt, ein gemerktes liegt in der Nähe | abgedunkelt | unverändert |
| Richtiges Bild lädt, das gemerkte ist weit weg | abgedunkelt | graues Ladefeld in der Form des Videos, bis ein passendes Bild kommt |
| An dieser Stelle kommt sicher kein Bild mehr | altes Bild oder leer | nur die Zeit |

„Weit weg“ heißt mehr als 10 s, bei Filmen über 20 Minuten mehr als 1/120 der Länge (etwa eine Fingerspitze auf der Leiste).

### Downloads bei Servern, die die Helfer-App abweisen

**Befund vom Gerät.** Die App bekam auf alle vier Versuche HTTP 403, der Browser für dieselbe Adresse ohne Anmeldung 200. Die Adresse leitet weiter.
Vorschlag des Product Owners: so laden, als öffne man das Video im Browser, oder es dort gleich als Datei herunterladen statt abzuspielen.

1. **Zweiter Auftrag mit der Endadresse.** Kadri ermittelt anonym, wohin die Adresse führt, und gibt der App einmal genau diese. Oft prüft nur der erste
   Server so streng. Klappt es, bekommt die App bei dieser Site künftig gleich die Endadresse (gesalzene Prüfsumme, 14 Tage).
2. **App über die Netzschicht von Android (neue APK, ab Android 14).** Nach allen eigenen Formen fragt die App noch höchstens zweimal über
   `android.net.http.HttpEngine`, dieselbe Grundlage wie Chrome. Einzelheiten: `DOWNLOADS-C2.md` und `NETWORK-SECURITY-C1.md` im Helfer-Repository.
3. **„Im Browser herunterladen“ überall.** Der Browser lädt die Datei mit seinem eigenen Download-Manager, statt sie abzuspielen; die Seite darf danach zu
   sein. Dafür setzt der Hintergrund für genau eine Adresse in diesem Tab für wenige Sekunden „Anhang“ (`Content-Disposition`). Der Eintrag steht in beiden
   Menüs, und die Karte von „Im Browser speichern“ hat dafür einen zweiten Knopf. Lehnt der Server diesen Aufruf ab, geht es von selbst zurück zur Seite.
4. **Reihenfolge nach einem Tipp auf „Mit Helper herunterladen“:** App, App mit Endadresse, dann wie bisher Speichern im Browser.

**Verworfen.** Daten über den Kopplungskanal an die App geben, Cookies für die App, ein nachgebildeter Browser-Fingerabdruck. Die Netzschicht von Android
wird so benutzt, wie sie ist; Kadri und die App geben sich nicht als etwas anderes aus.

**Grenze.** Keine Zusage für den gemeldeten Server. Ob ein Browser-Download bis zum Ende gelingt, sieht nur der Browser; Kadri sagt deshalb „übergeben“, nicht
„gespeichert“. Setzt der Browser einen abgebrochenen Download später selbst fort, gelten seine eigenen Regeln. Streams (HLS, DASH) sind unverändert.

### Nachweis

- **Vorschau:** `test_preview_shape_ext` 90/90 (hoch und quer; MP4 und HLS; eigener Player, Laden, Direktmodus), `test_preview_hls_ext` 47/47, `test_fb_preview` 10/10,
  die Zieh-Gruppen von `test_player_touch_ext` und `test_preview_speed_ext` für gutes und schlechtes Netz. Bei 0,75 Mbit/s mit 0,6 s Laufzeit sind MP4 und WebM grün, HLS
  nicht (3 von 6): Kadris Kopie des Streams wird dort nicht rechtzeitig fertig, Kadri bleibt beim Video der Seite, und das Feld zeigt nur die Zeit. Das war in 1.12.30 genauso.
- **Downloads in Kadri:** `test_browser_save_ext` mit der neuen App: abweisung 23, netz 21, fehler 13, bedienung 8, karte 10, merken 7, wechsel 4, formen 13, ziel 9,
  datei 28, uebernahme 2, alle grün. Mit einer älteren App (vor 1.0.21): ziel, karte, merken, datei und uebernahme grün. `browser_save_memory_check` 21/21,
  `download_unit_check` 146/146, `download_diag_check` 137/137.
- **App (JVM):** Download-Engine 51/51, Netzschicht 45/45, HLS 314, DASH 254. 43 Rückbauproben der Netzschicht erkannt; bei der Engine nur die neuen und
  betroffenen wiederholt.
- **App (Android 14, Emulator):** `tests/android_engine` mit der echten Netzschicht des Systems 11/11, mit eingetragenem Proxy 1/1. Nötig waren dafür längere
  Zeitlimits des Testsystems, sonst beendet Android ohne Hardware-Beschleunigung seinen eigenen Netzdienst. Der ganze Weg App–Server über diese Schicht
  lief nur auf der JVM mit einer nachgebildeten Schicht, nicht auf einem Gerät.
- **Regression:** `test_mp4` 151/151 (zwei Erwartungen geändert: „Im Browser herunterladen“ gibt es jetzt auch für andere Server; zwei Prüfungen mit echter Datei neu), `test_direct_dl` 87/87,
  `test_download_forms` 51/51, `test_dl_sheet` 41/41, `test_dash_dl` 29/29, `test_fb_download` 10/10, `test_dash_wrong_video` 25/25, `test_frame_ui` 61/61,
  `test_player_menu_access` 18/18, `test_fbown` 23/23, `test_media_direct_ext` 27/27, `test_media_compat_ext` 217/217, `test_h2c_mp4_ext` 39/39, `test_h2c_no_native_ext` 15/15
  und die Node-Prüfungen. Kein Gesamtlauf.
- **P4-Paket:** Erweiterung zweimal gebaut und bytegleich, Kanal 74/74, Download-Kette 44/44. Neue P4-APK 1.0.22 mit Wegwerfschlüssel, Paketprüfung bestanden,
  Installation und Start auf dem Emulator (Android 14).
- **Nicht geprüft:** die gemeldete Seite, Facebook selbst, Vivaldi, Android 17, das S26 Ultra.

## Dreizehnte Rückmeldung: DASH-Stream (VP9/Opus) lässt sich nicht speichern (Arbeitsstand nach 1.12.31)

**Befund.** Diagnose aus einem eingebetteten Fenster: DASH-VOD, 3 × VP9 und 10 × Opus in WebM, `$Time$`-Zeitleiste, kein Schutz
angegeben, Meldung „Kein speicherbarer Download-Plan“ (`E2/no-plan`, Vorprüfung `timeline-overlap`).

| Hindernis | Art | Stand |
|---|---|---|
| Stückzeiten einzeln gerundet, Einträge überlappen sich minimal | eigene Prüfregel zu streng | Fugen bis 1/15 s angenommen, größere weiter abgelehnt |
| VP9/Opus in WebM | Helfer-App speicherte DASH nur als H.264/AAC in MP4 | Helfer-App speichert WebM, gleiche Vorprüfung in Kadri |
| Passen die Abrufe der Seite zu den Adressen im Manifest? | erst mit gültigem Plan prüfbar | offen, nur auf der echten Seite zu sehen |
| **DASH-Download im Produkt** | **Freigabesperre P0-A (A1/A2), bewusst gesetzt** | **unverändert geschlossen** |

Mit den ersten beiden Änderungen ist der Stream planbar. Ein Download wird trotzdem **nicht** angeboten: Auch eine passende
Stückfolge belegt nur Abrufe im Fenster, nicht die Wiedergabe in genau diesem Video (`P0-SANIERUNGSPLAN-SOL.md`, P0-C).
`channel/channel-service.js`, `src/045-media-source.js` und `src/065-media-registry.js` sind unverändert.

**Anzeige und Diagnose.** Scheitert schon der Plan, nennt die Meldung jetzt den Grund der Vorprüfung (Format, Schutz,
widersprüchliches Manifest) statt nur „keine Zuordnung“. Die Diagnose beschreibt Abrufe ohne Treffer mit ihrer Form
(Zeichenart und Länge je Pfadteil), der Zahl vom Server der Vorlage bzw. des Manifests und der Zahl mit einer bekannten Stückzeit.
Adresse, Host, Namen und Nummern erscheinen nicht. Die Angaben fließen in keine Entscheidung ein.

**Verworfen.** Bindung nur über Zeiten, gelockerter Adressvergleich, Mitlesen von Antworten oder Code in fremden Workern.

**Nachweis.** 126 gemeinsame Vektoren und alle Fingerabdrücke gleich in Kadri und Helfer-App (`test_dash_gate.py` 139/139).
`test_dash_dl.py` 29/29, `test_dash_wrong_video.py` 25/25, `test_dash_bind.py` 32/32, `test_dash_msg.py` 23/23, S4a-Matrix
für h1, h2, h3, e3 und a1 44/44. Fall h1 (VP9/Opus in WebM) ist jetzt Kandidat ohne Angebot. Keine neue Version, kein Testpaket.

## Vierzehnte Rückmeldung: Länge vergleichen, Vorschau über ein „zweites Video“ (1.12.32)

**Auftrag des Nutzers.** Die Freigabesperre P0-A für DASH-Downloads wird **eng geöffnet**: nur mit den unten genannten Prüfungen und einer
Rückfrage vor dem Speichern. Alle anderen Freigabesperren bleiben. Außerdem soll die Vorschau beim Spulen schneller und besser werden.

### DASH-Download mit Beleg am Videoelement (`src/062-dash-beleg.js`)

Angeboten wird ein Stream nur, wenn alles zugleich gilt:

| Prüfung | Grenze |
|---|---|
| Länge des Videos und des Manifests | höchstens 0,5 s Unterschied |
| Der Puffer des Videoelements wächst an den Stückgrenzen **dieses** Manifests | mindestens 3 passende Kanten; daneben keine, ab 5 passenden höchstens eine je 5 |
| Stücke in Folge seit dem Start dieses Mediums geladen, exakt unter den Adressen des Manifests | mindestens 3 |
| Laufende Videos im Dokument, passende Manifeste | je genau eines |
| Kopierschutz | keiner angegeben, keine `mediaKeys` am Element |

Passt etwas nicht oder fehlt noch etwas, bleibt der Download gesperrt und die Meldung nennt den Grund („noch einige Sekunden weiterlaufen lassen“).
Vor dem Speichern stehen Titel, Länge, Qualität und Format in einer Rückfrage; ohne „Ja, speichern“ geht nichts an die App. Der Beleg wird beim Öffnen
des Menüs, nach dem Plan, nach der Rückfrage und unmittelbar vor jedem Absenden neu berechnet. Für den letzten Schritt fragt der Hintergrund genau das
Dokument, aus dem der Tipp kam; keine Antwort gilt als Nein. Hat sich der Stream geändert, wird nicht still neu geplant.

**Restpunkt.** Zwei verschiedene Videos mit gleicher Länge und gleichen Stückgrenzen lassen sich so nicht unterscheiden, wenn die Seite die Stücke des
einen lädt und das andere abspielt. Deshalb die Rückfrage. Ob die Adressen der gemeldeten Seite passen, zeigt sich erst dort.

### Vorschaubild

- **Zweites Video:** Nennt die Seite dasselbe Video auch in einer kleineren Fassung, liest ein zweiter, unsichtbarer Leser daraus die Bilder. Er
  arbeitet immer ohne Cookies, mit denselben Adressprüfungen wie der Film, und wird bei anderer Länge (> 1 s) oder anderem Seitenverhältnis verworfen.
  Ohne kleine Fassung kommen die Bilder weiter aus der Filmdatei. HLS nimmt die Stufe, die für den Kasten reicht.
- **Vorrat:** Sobald der Film 5 s Reserve hat, werden bis zu 28 Bilder über den ganzen Film geholt, danach die Lücken. Bei schlechtem Netz weniger.
- **Laden in Fingerrichtung** mit bis zu vier Abrufen, in Ruhe zuerst die Nachbarn.
- **Kasten größer und schärfer** (216 × 122 statt 164 × 92, Bild 400 statt 176 Punkte breit). Speicher 16, 32 oder 56 MB je nach Gerät.

| Messung (Kasten zeigt das passende Bild) | 1.12.31 | 1.12.32 |
|---|---|---|
| gutes Netz, beim Ziehen | 56 / 97 % | 97 / 100 % |
| mittleres Netz, eine Datei: Bild nach dem Anhalten | rund 420 ms | rund 20 ms |
| schlechtes Netz, Feinsuche | 0 % | 66 bis 85 % |
| schlechtes Netz: Bild nach dem Anhalten | nicht in 1,3 s | 0,5 bis 0,8 s |

**Grenze.** Auf Seiten, deren Video Kadri nur spiegelt (Blob/MSE), zeigt die Vorschau wie bisher schon gesehene Bilder oder die Zeit. Der DASH-Beleg
wird dafür bewusst nicht verwendet.

### Nachweis

- **DASH im Browser:** `test_dash_proof` 22/22 mit echten VP9/Opus-Streams und der Helfer-App (richtiges Video gespeichert; anderes Raster, andere Länge, zweites
  laufendes Video und Quellenwechsel gesperrt). `s3d_dash_page_e2e` 19/19 und `s3d_dash_page_redirect_e2e` 13/13 (H.264/AAC, auch über eine Umleitung).
  S4a-Matrix: alle 43 Fälle, die Fälle mit fremdem oder mehrdeutigem Video weiter ohne Angebot. `test_dash_dl` 29/29, `test_dash_wrong_video` 25/25,
  `test_dash_bind` 32/32, `test_dash_gate` 139/139, `test_dash_fp` 33/33 und die übrigen DASH-Programme.
- **Regeln:** `dash_proof_check` 53/53, `dash_integration_check` 32/32. Zwölf Rückbauten der neuen Prüfungen, jeder wird erkannt.
- **Ältere Helfer-App ohne WebM:** kein Angebot, Hinweis auf die Aktualisierung.
- **Vorschau:** `test_preview_view_ext` für gutes, mittleres und schlechtes Netz (Farbe unter dem Finger stimmt immer, der Film stockt nicht, angemeldete Seite: kleine
  Fassung ohne Cookie). Zwei Rückbauten (Cookies, andere Länge) werden erkannt. `test_preview_shape_ext` alle Formen, `test_preview_speed_ext` gut und schlecht,
  `test_preview_hls_ext` 47/47, `test_fb_preview` 10/10. HLS bei 0,75 Mbit/s mit 0,6 s Laufzeit bleibt eine Grenze (nur Zeit) wie in 1.12.31.
- **Regression:** `test_player_touch_ext` 241/241, `test_media_compat_ext` 217/217, `test_media_return_ext` 55/55, `test_media_identity_ext` 48/48, `test_media_direct_ext` 27/27,
  `test_h2c_mp4_ext` 39/39, `test_h2c_no_native_ext` alle Fälle, `test_h2c_hls_session_ext` 26/26, `test_h2c_mp4_privacy_ext` 7/7, `test_diag_privacy` 49/49,
  `test_mp4` 151/151 (eine Erwartung an die App ab 1.0.21 angepasst), `test_direct_dl` 87/87, `test_download_forms` 51/51, `test_browser_save_ext` alle elf Gruppen,
  `test_dl_sheet` 41/41, `test_frame_ui` 61/61, `test_fbown` 23/23, `test_fb_download` 10/10, `test_player_menu_access` 18/18 und die Node-Prüfungen. Kein Gesamtlauf.
- **P4-Paket:** Erweiterung zweimal gebaut und bytegleich, Kanal 74/74, Download-Kette 44/44. Neue P4-APK 1.0.23 mit Wegwerfschlüssel, Paketprüfung bestanden,
  Installation und Start auf dem Emulator (Android 14).
- **Nicht geprüft:** die gemeldete Seite, Vivaldi, Android 17, das S26 Ultra. Keine unabhängige Abnahme der DASH-Zulassung.

## Fünfzehnte Rückmeldung: Kasten wieder klein, Vorschau schneller, DASH ohne Treffer (1.12.33)

**Auftrag des Nutzers.** Der Vorschaukasten soll wieder so groß sein wie vorher; es geht nur um das Tempo. Dazu kam eine Diagnose mit 1.12.32 aus
einem eingebetteten Fenster mit DASH (VP9/Opus), dort weiter ohne Download-Angebot.

### Vorschaubild (`src/128-vorschaubilder.js`, `src/230-player-vorschau.js`)

- **Größe:** wieder 164 Punkte breit im Hochformat, 184 im Querformat, höchstens 150 bzw. 110 hoch (wie 1.12.31). Das Bild selbst ist 256 Punkte lang.
- **Direkt dekodieren:** Ein Einzelbild geht durch den Dekodierer des Browsers (WebCodecs) statt durch ein unsichtbares Videoelement mit Anhängen,
  Springen und Warten. Nur H.264 und VP9 und nur, wenn das Bild so gezeigt wird, wie es gespeichert ist. Gedrehte Filme, nicht quadratische
  Bildpunkte, andere Codecs, Fehler oder keine Antwort in 1,5 s: dieselben Bytes zeigt wie bisher das Element.
- **Früher Grundstock:** Bis zu 28 Bilder unter 40 KB kommen schon ab 2,5 s Vorlauf des Films, einzeln. Bisher war 6 s die Schwelle; auf einer
  mittleren Leitung wurde sie oft nie erreicht, und das erste Spulen fand nichts vor.
- **Kleinere Fassung genügt:** Für den kleinen Kasten reichen Stufen und Dateien ab 144 Zeilen statt 240.

Messung mit fünffach gebremstem Prozessor, alt und neu gleichzeitig auf demselben Rechner. Anteil der Zeit mit passendem Bild beim ersten und zweiten
Zug über die Leiste, dahinter die Zeit bis zum richtigen Bild nach dem Anhalten:

| Fall | 1.12.32 | 1.12.33 |
|---|---|---|
| MP4, gute Leitung, 2 s nach dem Öffnen | 27 / 87 %, 349 / 227 ms | 41 / 100 %, 32 / 3 ms |
| HLS, gute Leitung, 2 s nach dem Öffnen | 38 / 93 %, 259 / 0 ms | 74 / 98 %, 17 / 10 ms |
| MP4 mit kleiner Fassung, 8 Mbit/s | 42 / 80 %, 314 / 35 ms | 64 / 97 %, 1 / 13 ms |
| HLS, 8 Mbit/s | 12 / 64 %, 302 / 315 ms | 37 / 70 %, 37 / 1 ms |
| nur eine große MP4, 8 Mbit/s | 2 / 52 %, 421 / 2 ms | 9 / 72 %, 570 / 649 ms |
| MP4, 3,2 Mbit/s | 0 / 29 %, 1075 / 537 ms | 3 / 36 %, 705 / 550 ms |
| HLS, 3,2 Mbit/s | 3 / 32 %, 841 / 529 ms | 7 / 37 %, 502 / 1192 ms |

Einzelmessungen schwanken. Bei einer einzigen großen Datei und auf sehr langsamer Leitung bestimmt weiter die Leitung das Tempo.

**Grenze.** Auf Seiten, deren Video Kadri nur spiegelt (Blob/MSE), gibt es weiter nur schon gesehene Bilder oder die Zeit.

### DASH: warum dort kein Angebot kommt

Vorprüfung bestanden, Zeitleiste lesbar, kein Schutz angegeben. Aber keiner der rund 20 Abrufe seit dem Start trägt eine Adresse aus dem Manifest: Der Player der
Seite schreibt jede Stückadresse um. „Mehrere Stücke dieses Manifests in Folge“ ist damit nicht belegbar, der Download bleibt wie vereinbart
gesperrt. Neu ist nur eine Diagnosezeile **„DASH-Puffer (nur Anzeige, entscheidet nichts)“**: Abweichung der Länge, Zahl der Pufferkanten, davon auf Enden
von Bild- und Tonstücken, und welcher Anteil zufällig wäre.

**Offen, Entscheidung des Nutzers nötig:** (1) Angebot auch ohne Adresstreffer, nur aus Länge und Pufferkanten; das senkt eine vereinbarte Prüfung.
(2) Vorschaubilder auf solchen Seiten aus der kleinsten DASH-Stufe, anonym gelesen. Ob der Server die Adressen des Manifests überhaupt beantwortet,
ist für beides unbekannt.

### Nachweis

- **Vorschau:** `test_preview_view_ext` alle Fälle und Netze (nie ein Bild unter falscher Zeit, Film stockt nicht, Kasten 164 breit, Bilder direkt dekodiert, angemeldete
  Seite: kleine Fassung ohne Cookie). `test_preview_shape_ext` alle Formen samt gedrehtem Film, `test_preview_speed_ext` gut und schlecht,
  `test_preview_hls_ext` 47/47, `test_fb_preview` 10/10. `preview_peek_check` 33/33, 13 von 13 Rückbauten erkannt.
- **Angepasste Prüfungen:** Zwei Programme (`test_p0a_preview_alternative`, `test_p0a_hls_variant_guard`) suchten das Bild nur im alten Videoelement und zählen jetzt fertige
  Bilder. Bei WebM in `test_preview_shape_ext` reichte die Wartezeit schon in 1.12.32 nicht zuverlässig; sie ist jetzt länger.
- **DASH:** `dash_proof_check` 56/56. S4a-Matrix für a1, h1, e3, f2, d2 und d4: Bei umgeschriebenen Adressen (d2, d4) zeigt die Diagnose passende Länge und Kanten, angeboten wird
  weiter nichts.
- **Regression:** `test_player_touch_ext` 241/241, `test_media_compat_ext` 217/217, `test_media_return_ext` 55/55, `test_media_identity_ext` 48/48, `test_media_direct_ext` 27/27,
  `test_h2c_mp4_ext` 39/39, `test_h2c_hls_session_ext` 26/26, `test_h2c_webm_ext` 13/13, `test_h2c_mp4_privacy_ext` 7/7, `test_diag_privacy` 49/49, `test_mp4` 151/151, `test_hls` 24/24,
  `test_frame_ui` 61/61, `test_fbown` 23/23, `test_fb_download` 10/10, `test_position_ext` 12/12, `test_player_menu_access` 18/18 und die Node-Prüfungen. Kein Gesamtlauf.
- **P4-Paket:** nur die Erweiterung ist neu. Die Helfer-App bleibt 1.0.23.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17, der Dekodierer des S26 Ultra, die gemeldete Seite.

## Sechzehnte Rückmeldung: DASH mit umgeschriebenen Adressen, Lupe mit Zwischenbildern (1.12.34)

**Auftrag des Nutzers.** Dieselbe Seite (eingebettetes Fenster, VP9/Opus in WebM, jede Stückadresse umgeschrieben) bot weiter keinen Download. Und die
Vorschau soll in der Lupe sehr detailliert sein. Zwei Entscheidungen wurden vorher eingeholt: (1) Statt der Adressprüfung gilt dort ein **Bildvergleich**,
gelesen ohne Cookies und Anmeldung, weiter mit Rückfrage; antwortet der Server nicht, bleibt der Download gesperrt. (2) Vorschaubilder dürfen dort aus der
kleinsten Stufe desselben Streams kommen, nur nach bestandenem Vergleich.

### Bildvergleich (`src/129-dash-bildvergleich.js`, neu)

- **Mitsehen:** Während das Video der Seite läuft, merkt sich Kadri bis zu 48 winzige Graubilder (64×36) mit ihrer Filmzeit. Nur wenn ein passendes Manifest
  da ist (Vorprüfung bestanden, Länge ± 0,5 s, kein Schutz), nur im Speicher des Fensters, gebunden an diese eine Medienepoche.
- **Lesen:** Beim Tipp auf ⬇ oder für die Vorschau liest Kadri wenige Stücke der kleinsten Stufe, meist zwei. Obergrenzen: 10 Stücke, 3 MB je Stück, 16 MB zusammen.
  Immer anonym, über denselben geprüften Leser wie die übrigen Medien. Benutzt werden nur Adressen, die das Manifest selbst nennt; jede wird zurückgerechnet
  und muss genau dieses Stück ergeben.
- **Entscheiden:** Verglichen wird das Bild im Ganzen und zusätzlich nur das, was sich gegenüber dem Durchschnitt aller Stellen ändert. So zählen gleiche
  Kulisse, schwarze oder stehende Bilder nicht. Nötig sind mindestens sechs gleiche Stellen aus zwei Stücken über 10 s, drei davon außerhalb von Anfang und Ende
  (gemeinsamer Vor- oder Abspann genügt nicht). Mehr als eine Abweichung auf sechs Treffer sperrt.
- **Dazu weiter:** Länge, mindestens drei Pufferkanten auf Stückgrenzen und höchstens jede fünfte daneben (bei sehr feinem Raster mehr, damit Zufall ausscheidet),
  ein laufendes Video, ein passendes Manifest, kein DRM, dann Titel, Länge und Qualität zur Bestätigung.
- **Der bisherige Weg** über wiedererkannte Adressen ist unverändert und hat Vorrang. Auch Fälle, in denen nur Server oder Zusatzparameter abweichen, können
  jetzt über die Bilder belegt werden.
- **Meldungen:** Das Menü sagt, woran es hängt: noch zu wenig gesehen, wird verglichen, Bild zu ruhig, gehört nicht zu diesem Video, Server gibt ihn nicht heraus.
  Im Player erscheint das Angebot nach dem Vergleich von selbst.

### Vorschau auf solchen Seiten (`src/230-player-vorschau.js`)

Nach bestandenem Vergleich kommen die Bilder über die ganze Länge aus einer kleinen Stufe des Manifests. Ohne Beleg bleibt es bei schon gesehenen Stellen oder
der Zeit. Damit entfällt die Grenze aus 1.12.33 für DASH-Seiten, deren Server die Adressen des Manifests beantwortet.

### Lupe: Zwischenbilder

Bisher gab es nur Schlüsselbilder, oft alle 2 bis 10 s eines. In der Lupe liest Kadri jetzt die ganze Bildgruppe unter dem Finger, dekodiert sie der Reihe nach und
behält alle 0,15 bis 0,4 s ein Bild; danach ringsum im Ausschnitt. Das Schlüsselbild steht weiter sofort da. Eigener Vorrat bis 40 MB (Geräte mit wenig
Speicher 16 MB), 45 s nach dem Loslassen frei. Ringsum lädt Kadri nicht bei Datensparen oder langsamer Leitung, und nur bis 24 MB je Video (im WLAN 60 MB).
Der Kasten bleibt 164 Punkte breit.

Messung: Film mit einem Schlüsselbild alle 5 s, Finger 15 s Film hin und zurück. Jedes Filmbild trägt seine Nummer, so ist das gezeigte Bild eindeutig.

| Fall | verschiedene Bilder | näher als 0,45 s am Finger |
|---|---|---|
| bis 1.12.33, MP4, gute Leitung | 4 | 16 % |
| MP4 und HLS, gute Leitung und 8 Mbit/s | 72 | 100 % |
| DASH über den Bildvergleich, auch 2,5 Mbit/s | 73 | 100 % |
| MP4, 2,5 Mbit/s | 24 | 28 % |
| HLS, 2,5 Mbit/s | 27 | 51 % |
| MP4, fünffach gebremster Prozessor | 72 | 100 % |

### Nachweis

- **Bildvergleich:** `dash_pictures_check` 47 Prüfungen mit wirklich kodierten Filmen (56 Paare verschiedener Videos, auch gleiches Studio mit anderer Person),
  15 von 15 Rückbauten erkannt. `dash_proof_check` 62/62.
- **Zwischenbilder:** `peek_group_check` 28 Prüfungen gegen ffmpeg für MP4, fMP4, TS und WebM, 13 von 13 Rückbauten erkannt.
- **Im Browser:** S4a-Matrix, alle 49 Fälle. Neu m1 bis m6: umgeschriebene Adressen im eingebetteten Fenster bis zur fertigen Datei, anderes Video mit gleicher Länge und
  gleichem Raster, verweigernder Server, fMP4, früher Tipp, ganzer Weg im Player. d2, d4 und u5 werden jetzt über die Bilder belegt; ihre früheren Erwartungen
  („gesperrt wegen Adresse“) sind dadurch ersetzt. `test_preview_zoom_ext` alle Fälle und Netze; ohne den Vergleich fällt „falsch“ auf.
- **Regression:** `test_player_touch_ext` 241/241, `test_media_compat_ext` 217/217, `test_media_return_ext` 55/55, `test_media_identity_ext` 48/48 (unter hoher Last des
  Testrechners einmal 46/48 wegen einer festen Wartezeit, einzeln in 1.12.33 und 1.12.34 vollständig), `test_media_direct_ext` 27/27, `test_h2c_mp4_ext` 39/39,
  `test_h2c_hls_session_ext` 26/26, `test_h2c_webm_ext` 13/13, `test_h2c_mp4_privacy_ext` 7/7, `test_diag_privacy` 49/49, `test_mp4` 151/151, `test_hls` 24/24,
  `test_frame_ui`, `test_fbown` 23/23, `test_fb_download` 10/10, `test_fb_preview` 10/10, `test_position_ext` 12/12, `test_player_menu_access` 18/18, `test_browser_save_ext` alle elf Gruppen,
  `test_dl_sheet`, `test_download_forms`, `test_direct_dl`, `test_menu`, `test_hls_identity_download_ext`, die fünf `test_dash_*`, alle Vorschauprüfungen und die Node-Prüfungen.
  Kein Gesamtlauf.
- **P4-Paket:** nur die Erweiterung ist neu. Die Helfer-App bleibt 1.0.23.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17, die gemeldete Seite. Ob ihr Server die Adressen des Manifests beantwortet, zeigt erst der Test dort.

## Siebzehnte Rückmeldung: Bildvergleich lief auf der gemeldeten Seite nicht an (1.12.35)

### Ursache

Die Diagnose aus 1.12.34 zeigte „prüfbare Darstellungen 26“ bei 13 Darstellungen, dazu zwei Adressvorlagen, und „nicht belegt: unbekannt · gemerkt 0“. Das Manifest
nennt also zwei Server (BaseURL). Der Bildvergleich ließ solche Manifeste ganz aus, merkte sich kein Bild und nannte dafür keinen Grund. Das Menü riet deshalb
fälschlich, das Video weiterlaufen zu lassen. Der Prüfstand hatte die Lage nicht enthalten. Mit zwei Servern, drei Bildstufen und zehn Tonspuren zeigt er in 1.12.34
dieselben Werte.

### Behoben (`src/129-dash-bildvergleich.js`, `src/040`, `src/046`, `src/060`, `src/105`, `src/230`)

- **Mehrere Server:** Verglichen wird genau eine vollständige Auswahl, die auch die Helfer-App annähme, in der Reihenfolge des Manifests. Gibt ein Server gar nichts
  heraus, kommt der nächste an die Reihe, höchstens vier. Belege verschiedener Server werden nie gemischt. Vorschau und Download benutzen nur den verglichenen Server; die
  App bekommt ihn als `alt` (dashplan v2), und die Prüfung direkt vor dem Absenden verlangt dieselbe Auswahl. Alle übrigen Bedingungen aus 1.12.34 sind unverändert.
- **Erneut tippen:** Jeder Lauf fing bisher von vorn an und verbrauchte dabei die Grenze von zehn Stücken je Video. Jetzt bleibt der Stand erhalten, kein Stück wird doppelt gelesen.
- **Diagnose:** feste Gründe `abdruck`, `vorpruefung` und `server-auswahl` statt „unbekannt“, dazu die Zahl der Auswahlen und welche verglichen wurde.

### Nachweis

- **`dash_pictures_check`:** 59 Prüfungen, 22 von 22 Rückbauten erkannt (gemischte Belege, falscher Server im Ergebnis, Neubeginn bei jedem Lauf und andere).
- **S4a-Matrix:** alle 53 Fälle. Neu m7 (wie die gemeldete Seite, fremder Server, bis zur fertigen Datei), m8 (erster Server verweigert, die App lädt genau vom zweiten),
  m9 (beide verweigern: gesperrt mit Grund) und m10 (der Server gibt die Stücke für Seiten nur unter umgeschriebenen Adressen frei: Kadri liest über den Hintergrund).
- **`test_preview_zoom_ext`:** neuer Fall `zwei`, 73 verschiedene Bilder auf 15 s, 100 % näher als 0,45 s.
- **Regression:** alle Node-Prüfungen, `test_player_touch_ext` 241/241, `test_media_return_ext` 55/55, `test_media_identity_ext` 48/48, `test_media_direct_ext` 27/27, `test_preview_hls_ext`
  47/47, `test_preview_shape_ext` 90/90, `test_preview_view_ext` 92/92, `test_diag_privacy` 49/49, `test_download_forms` 51/51, `test_direct_dl` 87/87, `test_frame_ui` 61/61, `test_hls` 24/24,
  `test_position_ext` 12/12, `test_player_menu_access` 18/18, `test_fb_download` 10/10, `test_hls_identity_download_ext` 7/7, `test_menu`, `test_dl_sheet` und elf `test_dash_*`. Kein Gesamtlauf.
- **P4-Paket:** nur die Erweiterung ist neu. Die Helfer-App bleibt 1.0.23.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17, die gemeldete Seite. Ob einer ihrer Server die Adressen des Manifests ohne Anmeldung beantwortet, zeigt erst der Test dort.

## Achtzehnte Rückmeldung: Bildvergleich passt, die App lehnt ab (1.12.36, App 1.0.24)

### Ursache

Die Diagnose aus 1.12.35 zeigte „DASH-Bildvergleich: passt“ und danach „plan-rejected/manifest_mismatch“. Die App lud das Manifest zur Kontrolle selbst und
verglich den Fingerabdruck. Manche Server setzen aber bei jedem Abruf andere Adressen in das Manifest ein, zum Beispiel neue Unterschriften. Der Abdruck passte dann
nie, obwohl es dasselbe Video war. Das betraf Seiten mit umgeschriebenen und mit unveränderten Adressen. Der Prüfstand lieferte bis dahin immer dasselbe Manifest;
mit wechselndem zeigt er in 1.12.35 genau diesen Fehler (m11, a6).

### Behoben

- **Übergabe des Textes:** Kadri gibt der App den Text des Manifests mit, das es am laufenden Video belegt hat. Nach dem Bildvergleich plant die App gleich damit. Ist das
  Video über die Abrufe belegt, lädt sie wie bisher zuerst selbst; nur bei `manifest_mismatch` folgt einmal der Text. Andere Gründe lösen nichts aus.
- **Gleiche Prüfungen in der App:** Abdruck, strenger Leser, Kopierschutz, Grenzen und Netzregeln gelten für den Text wie für einen eigenen Abruf. Sie lädt das Manifest auch
  beim Speichern und Fortsetzen nicht mehr. Protokoll: `dashmpd` in Teilen (eine Nachricht des Kanals fasst 16 KB), dann `dashplan` v3 (DASH-S3B.md im App-Repository).
- **Kanal bricht ab:** Verliert der Kanal mitten in der Übergabe die Sitzung, beginnt Kadri genau einmal von vorn.
- **Abweisung mit 403:** Die App versucht Manifest, Bild- und Tonspur je einmal in den weiteren Anfrageformen, die es für MP4 schon gibt.
- **Ältere App:** Sie bekommt nie einen Text. Lehnt sie deshalb ab, nennt das Menü die nötige Aktualisierung.
- **Diagnose:** woher das Manifest kam (`manifest=text`, `eigen`, `eigen-text`, …), Planungsschritt der App, Antworten je Anfrageform. „Angebot nein“ und der Hinweis „Keine
  speicherbare Videodatei“ standen dort auch dann, wenn der Download angeboten war; beides stimmt jetzt.

### Nachweis

- **Nachgestellt:** Server mit neuem Manifest bei jedem Abruf. S4a-Matrix, alle 55 Fälle; neu m11 (wie die gemeldete Seite, 16/16) und a6 (unveränderte Adressen, 13/13), beide in
  1.12.35 mit App 1.0.23 rot.
- **Kanal und App zusammen:** `dash_integration_check` 40/40 mit dem echten Kern, darunter ein Text nahe der Obergrenze in 16 Teilen, ein Neustart des Kanals mitten in der Übergabe und ein
  fremder Text (abgelehnt). `dash_unit_check` 188/188, `dash_mutation_check` 26 von 26 Rückbauten erkannt, `channel_mutation_check` 53 von 53.
- **App:** `TestDashGiven` 47/47, `TestDashEngine` 275/275, 38 neue oder angepasste Rückbauten alle erkannt; Reihen `dash`, `hls`, `dl`, `net`, Kanal und Zusammenbau grün.
- **Regression:** alle Node-Prüfungen, `test_player_touch_ext` 241/241, `test_media_return_ext` 55/55, `test_media_identity_ext` 48/48, `test_media_direct_ext` 27/27, `test_preview_hls_ext`
  47/47, `test_preview_shape_ext` 90/90, `test_preview_view_ext` 92/92, `test_preview_zoom_ext` (zwei Fälle), `test_diag_privacy` 49/49, `test_download_forms` 51/51, `test_direct_dl` 87/87,
  `test_frame_ui` 61/61, `test_hls` 24/24, `test_position_ext` 12/12, `test_player_menu_access` 18/18, `test_fb_download` 10/10, `test_hls_identity_download_ext` 7/7, `test_menu`,
  `test_dl_sheet` und dreizehn `test_dash_*`. Kein Gesamtlauf.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17, die gemeldete Seite. Ob ihr Server die Stücke auch der App gibt, zeigt erst der Test dort.

## Neunzehnte Rückmeldung: zu viele Einträge beim Speichern einer MP4 (1.12.37, App unverändert 1.0.24)

### Ursache

Nennt eine Seite mehrere Dateien, zum Beispiel je Qualität eine, stand jede davon als „Mit Helper herunterladen“ im Menü. Unterscheiden konnte man sie nur an der kleinen Zeile,
und auch dort nur, wenn die Seite die Qualität in einem der üblichen Merkmale nennt. Dazu kamen drei Browserwege und „Teilen …“, alles gleich wichtig dargestellt.

### Behoben

- **Oben nur das Nötige:** die laufende Datei mit ihrer Qualität (oder der belegte Stream) und „Im Browser herunterladen“. Alles andere öffnet „Weitere Möglichkeiten …“ im selben Blatt: kein
  neuer Ablauf, kein Verlaufseintrag, keine Aktion.
- **Unterscheidbar:** Andere Dateien tragen ihre Qualität im Titel, sonst eine Nummer („andere Datei 2“), gleiche Qualitäten werden durchgezählt. Neu gelesen werden `title="720p"` und der
  Dateiname. Der Dateiname dient nur der Anzeige und ist so gekennzeichnet; Reihenfolge und Beleg ändert er nicht.
- **Nichts fällt weg:** Ist keine Datei als laufend belegt, bleibt der beste Kandidat oben. Lässt der Server die App nicht zu, steht „Im Browser speichern“ oben und der Versuch mit der App als
  erstes unter „Weitere Möglichkeiten …“. Bleibt nur ein Eintrag übrig, wird nichts eingeklappt.
- **Überall gleich:** Blatt auf der Seite, eingebettetes Fenster und Player. Das Hauptfenster bekommt dafür nur zwei weitere Ja/Nein-Angaben je Eintrag, keine Adresse.
- **Player-Menü:** Die Erklärung steht jetzt unter dem Titel. Nebeneinander brachen lange Titel auf dem Handy mitten im Wort um.

Welche Dateien angeboten werden und welche Prüfungen vor dem Start gelten, ist unverändert.

### Nachweis

- **Neuer Test:** `test_menu_tidy_ext` 21/21 mit dem echten Helfer-Kern. Er prüft, was man wirklich sieht: Seite, eingebettetes Fenster, Player und Englisch, dazu dass ein Tipp auf eine andere
  Datei genau diese lädt. Er fand auch, dass der Hintergrund die Aufteilung auf dem Weg ins Hauptfenster zuerst verwarf.
- **Angepasst:** Prüfungen, die alle Einträge nebeneinander erwarteten (`download_diag_check` 142/142, `frame_ui_relay_check` 34/34, `test_dl_sheet` 44/44, `test_frame_ui` 61/61, `test_h1n_redirect_ui_ext`
  31/31, `test_diag_privacy` 49/49, `test_dash_wrong_video` 25/25, `test_mp4`). Zwei waren unabhängig davon veraltet: `test_mp4_origin_ext` (9/9) kannte die weiteren Anfrageformen der App seit
  1.0.21 nicht, `test_browser_save_ext` (alle Teile) hing an der Reihenfolge seiner Teile.
- **Regression:** Node-Prüfungen, `channel_mutation_check` 53 von 53, `test_player_touch_ext` 241/241, `test_download_forms` 51/51, `test_direct_dl` 87/87, `test_hls` 24/24, `test_player_menu_access` 18/18,
  `test_fb_download` 10/10, sieben Vorschau- und Wiedergabereihen, zwölf weitere `test_dash_*`, S4a-Matrix in Auswahl (a1, a6, b1, c1, c3, e1, g1, m1, m11, s1, u1, u5). Mit der ausgelieferten Erweiterung:
  Kanal 74/74, Download 44/44, DASH 40/40. Kein Gesamtlauf.
- **Schon in 1.12.36 rot, nicht angefasst:** `test_mp4` 150/151 („Hauptframe ohne Video …“) und `test_p0a_manifest_identity`, beide mit demselben Ergebnis in der Vorversion.
  `test_p0a_auth_type_probe_ext` prüft angemeldete Typproben, die es seit H2-C absichtlich nicht mehr gibt, und ist dort ebenfalls rot.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17.

## Zwanzigste Rückmeldung: ein Knopf statt einer Liste (1.12.38, App unverändert 1.0.24)

### Ursache

Auch aufgeräumt blieb das Menü eine Liste gleich aussehender Zeilen. Man musste die Wege kennen, um den richtigen zu wählen: Drei Einträge führten über den Browser, und welcher davon klappt,
hängt vom Server ab. Welches Video gespeichert wird, stand nirgends.

### Behoben

Der Nutzer hat aus drei Entwürfen „ein Knopf“ gewählt, mit einem aufgeräumten „Mehr“. Das Blatt (`src/096-speichern-blatt.js`) ist für Seite, eingebettete Fenster und Player dasselbe.

- **Oben das Video:** Bild, Titel, Qualität und Länge. Die Qualität ist die gezeigte oder von der Seite genannte Höhe; stammt sie nur aus dem Dateinamen, steht das dabei. Die Größe fehlt: Ohne
  zusätzlichen Abruf ist sie nicht bekannt.
- **Ein Knopf „Herunterladen“:** Er nimmt die Helfer-App. Ist sie nicht verbunden oder lässt der Server sie bekanntermaßen nicht zu, lädt er über den Browser. Darunter steht, welcher Weg es ist.
- **Höchstens drei kleine Ziele:** „Im Browser“, „Teilen“ und „Mehr“. Bleibt nur ein weiterer Weg übrig, steht er selbst dort („Öffnen“), statt sich hinter „Mehr“ zu verstecken.
- **„Mehr“ ist eine eigene Ansicht** mit Pfeil zurück und zwei Gruppen: „Andere Dateien dieser Seite – Kann ein anderes Video sein“ und „Andere Wege für dieses Video“. Pfeil und Escape
  führen erst zur ersten Ansicht, im Player auch die Zurück-Taste. Auf der Seite schließt die Zurück-Taste wie bisher das ganze Blatt. Frischt der Player seinen Stand auf, bleibt „Mehr“ offen.
- **Ein Browserweg statt drei:** Kadri gibt die Datei zuerst dem Download-Manager. Geht das nicht, lädt es sie selbst. Lehnt der Server erst den Aufruf des Download-Managers ab, geht es nach der
  Rückkehr auf die Seite von selbst weiter; bei diesem Server nimmt Kadri danach gleich den zweiten Weg. Beide Wege bleiben ohne Cookies und ohne Anmeldung.
- **Anmeldung nur ausdrücklich:** „Mit deiner Anmeldung speichern“ steht nur unter „Mehr“ im Player und nur für Dateien der eigenen Site. Kadri wählt es nie von selbst.

### Grenzen, die gleich bleiben

- Welche Dateien angeboten werden, die Belege und die Prüfungen vor dem Start sind unverändert, ebenso die Rückfrage bei DASH mit Titel, Länge und Qualität.
- Ist die Datei am Knopf nicht als die laufende belegt, steht „laut Seite, nicht geprüft“ darunter. Andere Dateien bekommen nur mit Beleg den Zusatz „dasselbe Video“ oder „läuft gerade“.
- Das Hauptfenster bekommt aus einem eingebetteten Fenster nur Texte: je Eintrag einen Platz aus einer festen Liste und im Kopf Titel (höchstens 120 Zeichen), Länge und Höhe. Keine Adresse, kein
  Bild; deshalb fehlt das Bild dort.
- Der Hintergrund nennt die Adresse einer vom Server abgelehnten Datei nur dem Hauptfenster, das sie selbst abgegeben hat, und nur auf derselben Herkunft. Sonst kommt wie bisher nur der Hinweis.
- Das Bild wird nur gezeichnet und nie ausgelesen.

### Nachweis

- **Das Blatt selbst:** `test_menu_tidy_ext` 45/45 mit dem echten Helfer-Kern. Er prüft, was man wirklich sieht: Seite, eingebettetes Fenster, Player, Englisch, nur eine Datei, nicht gekoppelt, laufender
  Auftrag mit „Abbrechen“ und der Browserweg, wenn der Server den Download-Manager annimmt oder ablehnt. Ein Tipp auf eine andere Datei lädt genau diese.
- **Speichern im Browser:** `test_browser_save_ext` in allen Teilen, auch dass Kadri nach einer Ablehnung von selbst weitermacht und sich den Server merkt.
  `test_h1c_download_contract_ext` 19/19: Bei fremder Site gibt es kein Speichern mit Anmeldung, und „Im Browser“ läuft dort ohne Cookies.
- **Angepasst:** Prüfungen, die Einträge an der alten Beschriftung oder Anordnung erkannten (`download_diag_check` 157/157, `frame_ui_relay_check` 36/36, `test_dl_sheet` 45/45, `test_direct_dl` 87/87, `test_mp4`
  151/151, `test_hls` 24/24, `test_h1_cookie_context_ext` 130/130, `test_dash_wrong_video` 25/25, `test_dash_proof` 19/19 und weitere). Erwartungen an Freigabe, Bindung und Anmeldung sind unverändert.
- **Regression:** 59 Node-Prüfungen, `channel_mutation_check` 53 von 53, `channel_browser_check` 34/34, `h1_artifact_guard_check` 26/26, `test_player_touch_ext` 241/241, `test_download_forms` 53/53, `test_frame_ui` 61/61,
  `test_player_menu_access` 18/18, `test_media_identity_ext` 48/48, neun Vorschau- und Wiedergabereihen, alle `test_dash_*`, S4a-Matrix in Auswahl (a1, a6, b1, c1, c3, e1, g1, m1, m11, s1, u1, u5). Mit der ausgelieferten Erweiterung:
  Kanal 74/74, Download 44/44, DASH 40/40. Kein Gesamtlauf.
- **Schon vorher rot, nicht angefasst:** `test_p0a_manifest_identity` und `test_p0a_auth_type_probe_ext` (siehe 1.12.37). Dazu je ein bis zwei Aussagen in `s3d_dash_page_e2e` und `s3d_dash_page_redirect_e2e`: Sie erwarten,
  dass das DASH-Angebot in den ersten Sekunden noch gesperrt ist und nichts nachgeladen wird. Seit dem Bildvergleich (1.12.34) kann der Beleg früher da sein. Beide fallen auch in 1.12.37; welche
  Aussage fällt, hängt vom Zeitpunkt ab. Speichern mit Rückfrage und genau einer Datei ist dort grün.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17.

## Einundzwanzigste Rückmeldung: Knopf zu groß, „1440p“ auf der Seite und „810p“ im Blatt (1.12.39, App unverändert 1.0.24)

Vorweg: Der DASH-Download mit 1.12.36 und App 1.0.24 ist auf dem Handy des Nutzers fertig geworden und hat Ton.

### Ursache

- **Knopf:** Er lief über die ganze Breite und war 54 px hoch. Als weiße Fläche erdrückte er den Rest.
- **Qualität:** Kadri nennt die kurze Kante des gezeigten Bilds. Hier sind das 810 Pixel. Viele Seiten nennen dagegen die lange Kante, und 1440 × 810 ist genau 16:9. „1440p“ und „810p“ meinen also sehr
  wahrscheinlich dasselbe Bild. Die Diagnose nannte nur die kurze Kante, deshalb ist das ein Schluss und kein Beleg. Andere Dateien waren auf der Seite nicht zu sehen.
- **Nebenbei gefunden:** Ein Kinoformat wie 1920 × 800 hieß im Kopf des Blatts „800p“ statt „1080p“.

### Behoben

- **Knopf:** kompakt und mittig, sichtbar 44 px hoch. Die Tippfläche bleibt bei 48 px. „Abbrechen“ hat dieselbe Form.
- **Qualität:** Übliche Größen heißen weiter „1080p“ und so fort, auch im Kinoformat und hochkant. Jede andere steht in Pixeln da, zum Beispiel „1440 × 810“. Das gilt nur, wenn die Angabe vom gezeigten Bild
  stammt; Angaben der Seite oder des Dateinamens bleiben, was sie sind. Welche Datei geladen wird, ändert sich nicht.
- **Eingebettete Fenster:** Der Kopf trägt dafür zwei weitere Zahlen (Breite, Höhe), geprüft wie die übrigen.
- **Diagnose:** „Auflösung 810p (1440×810)“, damit die Frage beim nächsten Mal belegt ist.
- **Hinweis hinter dem Blatt:** Ein Hinweis von eben schimmerte bis zu zwei Sekunden als dunkler Fleck durch. Er geht jetzt aus, wenn das Blatt aufgeht.

### Nachweis

- **Neu geprüft:** `test_menu_tidy_ext` 54/54, jetzt auch mit Videos in 1440 × 810, 810 × 1440 und 1920 × 800 auf der Seite, im eingebetteten Fenster und im Player, dazu die Maße des Knopfs und der Hinweis hinter
  dem Blatt. `download_diag_check` 165/165 (Kopf des Blatts), `frame_ui_relay_check` 36/36 (die zwei neuen Zahlen).
- **Regression:** 59 Node-Prüfungen, `test_dl_sheet` 45/45, `test_frame_ui` 61/61, `test_direct_dl` 87/87, `test_diag_privacy` 49/49, `test_diag_prod_ext` 13/13, `test_player_menu_access` 18/18, `test_hls` 24/24,
  `test_h1n_redirect_ui_ext` 31/31, `test_browser_save_ext` (netz, fehler, bedienung, karte, merken), `test_dash_proof` (gut, wechsel). Mit der ausgelieferten Erweiterung: Kanal 74/74, Download 44/44, DASH 40/40. Kein Gesamtlauf.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17.

## Zweiundzwanzigste Rückmeldung: Tonspuren ohne Namen, Regler ruckeln (1.12.40, App unverändert 1.0.24)

### Ursache

- **Ton:** Manche Manifeste nennen ihre Tonspuren nur „xx0“ bis „xx9“ ohne Sprache oder Titel. Die echten Namen stehen allein im Tonmenü der Seite. Kadri zeigte die Kürzel.
- **Liste:** Jede Qualität stand mit jeder Tonspur in einer Zeile. Bei 3 × 10 brach die Liste nach 12 Zeilen ab, ein Teil der Qualitäten war nicht erreichbar. „800p“ statt „1080p“ kam aus dem Kinoformat
  1920 × 800.
- **Regler:** Jede Fingerbewegung änderte Höhe, Text, Klasse und Vorlesetext. Das löste jedes Mal eine neue Anordnung aus, dazu kam der Lupen-Effekt am Regler. Die Füllung lief dem Finger durch einen Übergang 60 ms nach.
  Zwischen zwei Nachrichten an die App lagen 25 ms Pause.

### Behoben

- **Zwei Schritte** (`src/104-dash-auswahl.js`): erst „Qualität wählen“, dann „Ton wählen“, mit Weg zurück. Was gerade läuft oder auf der Seite gewählt ist, steht oben. Ein Schritt ohne Auswahl entfällt.
- **Namen:** zuerst aus dem Manifest (Bezeichnung, Sprache). Fehlen sie, liest Kadri das Tonmenü der Seite. Bedingungen: genau so viele Einträge wie Tonspuren, genau ein passendes Menü, keine doppelten oder leeren
  Namen, kein Menü für Qualität, Tempo oder Folgen. Passt das nicht, bleibt „Tonspur 1“, „Tonspur 2“.
- **Grenze:** Die Reihenfolge im Seitenmenü ist kein Beleg für die Reihenfolge im Manifest. Darum steht „laut Seite“ und die Nummer der Spur dabei, auch in der Rückfrage. Widerspricht die nachweislich laufende Spur dem
  gewählten Eintrag der Seite, verwirft Kadri alle Namen der Seite.
- **Qualität:** übliche Namen auch im Kinoformat (1920 × 800 ist 1080p, 1280 × 530 ist 720p), Pixel und höchstens zu erwartende Größe darunter.
- **Hinweis hinter der Auswahl:** Der Hinweis „Helfer-App prüft den Stream …“ schimmerte als dunkler Fleck durch. Er geht jetzt vor jedem Blatt aus, nicht nur vor dem ersten.
- **Unverändert:** Sperre, Beleg, Rückfrage „Video speichern?“ und das, was an die App geht. Die Namen dienen nur der Anzeige.
- **Regler** (`src/140`, `src/240`): höchstens eine Anpassung je Bild. Die Füllung wird nur verschoben. Text, Symbol und Klasse ändern sich nur bei Bedarf, vorgelesen wird der Endwert. Beim Loslassen gilt die letzte Fingerstelle.
  Der Regler hat mattes Glas statt des Lupen-Effekts. Die Pause zwischen zwei Nachrichten an die App ist 4 ms, weiter ist nur eine zugleich unterwegs.
- **Verworfen:** Die Seitenlautstärke aus der bestätigten Gerätestufe zu berechnen brachte in der Simulation keinen verlässlichen Vorteil. Ein kurzes Gleiten der Füllung nach Lücken machte die Helligkeit in der Messung
  unruhiger (Sprung je Bild 0,058 statt 0,036).

### Nachweis

- **Messung** (sechsfach gedrosselter Rechner, Wischen über 1,6 s, je ein Lauf vorher und nachher): neue Anordnungen bei der Lautstärke 139 → 47, bei der Helligkeit 111 → 28. Helligkeitswerte an der nachgebildeten App 30 → 65.
  Längster Bildabstand bei der Helligkeit 33 → 17 ms.
- **Neu:** `test_dash_names` 36/36 (Menüarten und Gegenproben), `test_slider_ext` 20/20. `s4a_dash_player_matrix` prüft jetzt beide Schritte, auch im eingebetteten Fenster mit zehn Tonspuren (alle ausgeführten Fälle grün).
- **Regression:** 59 Node-Prüfungen, Gesten 241/241, `test_dash_*` grün, `dash_plan_helper_check` 650/650, `test_menu_tidy_ext`, `test_dl_sheet` 45/45, `test_frame_ui` 61/61, `test_direct_dl` 87/87, `test_media_direct_ext`
  27/27, `test_helper` 18/18, `test_diag_privacy` 49/49, `test_diag_prod_ext` 13/13, Kanalprüfungen mit 53 Mutanten.
- **Schon vorher rot, unverändert:** je zwei Aussagen in `s3d_dash_page_e2e` (11/13) und `s3d_dash_page_redirect_e2e` (17/19), die noch die alte, geschlossene DASH-Sperre erwarten oder vom Zeitpunkt abhängen.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17. Kein Gesamtlauf.

## Dreiundzwanzigste Rückmeldung: mehr Vorrat, damit das Video besser läuft (1.12.41, App unverändert 1.0.24)

### Ursache

- **Vorrat:** Bei MP4 und WebM lud Kadri nur 24 s voraus und behielt 12 s zurück. Wer 20 s zurückging, lud neu (rund 0,9 s, 1,3 bis 1,6 MB).
- **Aussetzer, wichtiger als der Vorrat:** Nach einer unterbrochenen Verbindung versuchte es Kadri zweimal innerhalb von etwa 2 s und gab dann den eigenen Player auf, obwohl noch 20 s Film bereitlagen. Es folgte das Video der Seite; nach
  40 s Ausfall blieb es dort angehalten. HLS hielt gut 30 s durch und sprang dann 7 s zurück und blieb ebenfalls angehalten.
- **Zeitgrenze:** Ein Abruf durfte 15 s dauern, auch wenn er langsam, aber stetig lief.
- **Schwankende Leitung:** Vorschaubilder nahmen dem Film auch dann Leitung weg, wenn sein Vorrat gerade zu Ende ging.

### Behoben

- **Vorrat nach Lage** (`src/170` `ctlRoom`): bis 120 s voraus und 45 s zurück, höchstens 48 MB und 16 MB. Mobilfunk (wenn der Browser es meldet): höchstens 60 s und 24 MB. Unter 4 GB Arbeitsspeicher die Hälfte.
  Datensparmodus: Grundwerte. Der große Vorrat beginnt erst nach 8 s Wiedergabe und nach den ersten Vorschaubildern (höchstens 8 s Wartezeit); wer nur kurz hineinschaut, lädt kaum mehr als bisher.
- **Schon Geladenes bleibt** (`src/127` `trim`): Solange alles zusammen in dieselbe Grenze passt, wird nichts verworfen. Hin- und Zurückspringen lädt dann nichts neu.
- **Größere Stücke** (`src/127` `media`): Liegen 12 s bereit, holt ein Abruf mehrere aufeinanderfolgende Abschnitte (höchstens 1 MiB und etwa 2 s Leitung). Weiter läuft höchstens ein Filmabruf gleichzeitig. Ist der Vorrat voll, ruht die Leitung,
  bis ein Viertel verbraucht ist. Liegen Bild und Ton in der Datei weit auseinander, bleibt es bei genau den nötigen Bereichen.
- **Speicher voll:** Das Ziel sinkt auf vier Fünftel des Erreichten (nie unter 24 s). Erst danach wird hinten gekürzt.
- **Netzaussetzer aussitzen** (`src/127` `patience`, `src/170` `netPatience`): Solange Vorrat da ist, läuft der Film weiter und derselbe Bereich wird in Abständen von 1 bis 10 s erneut angefragt. Ist der Vorrat verbraucht, noch
  30 s, mindestens bis 75 s nach dem Ausfall (gerade gespult: 10 s; Gerät meldet offline: 5 Minuten) mit dem Hinweis „Keine Verbindung. Das Video geht von selbst weiter.“ Danach wie bisher die nächste Quelle. Kommt das Netz zurück, geht es sofort weiter.
- **HLS:** dieselben Regeln nach dem endgültigen Fehler von hls.js, derselbe Stream über denselben bewachten Loader. Abstände der Wiederholungen höchstens 3 statt 8 s bei gleicher Gesamtdauer. Ohne Angabe der Bitrate 60 statt 30 s Vorrat.
- **Zeitgrenze:** 15 s ohne ein neues Byte, insgesamt höchstens 60 s je Abruf.
- **Film zuerst** (`src/230` `lineThin`): War der Vorrat beim Abspielen einmal fast leer, lädt Kadri eine Minute lang Vorschaubilder im Hintergrund erst ab 15 s Vorrat. Bilder unter dem Finger sind nicht betroffen.
- **Diagnose:** nennt überbrückte Aussetzer und den längsten.

### Unverändert

- Jeder erneute Versuch geht an dieselbe Adresse, mit denselben Prüfungen (206, Bereich, Gesamtgröße, Endadresse, Prüfwerte) und demselben Sitzungsmodus. Klare Absagen (401, 403, 404), geänderte Dateien und unerlaubte Weiterleitungen
  werden nie wiederholt. Beim Öffnen gilt weiter: drei Versuche, dann die nächste Quelle. Keine Cookies an fremde Server.

### Nicht geändert, mit Grund

- **Das angehaltene Video der Seite lädt weiter.** Chrome füllt den Vorrat des Seitenvideos, obwohl es steht. Gemessen: in den ersten 20 bis 30 s etwa die halbe Leitung, 3 bis 8 MB. Eine schonende Bremse gibt es nicht (`preload`, Tempo, Ausblenden
  und Neusetzen der Stelle ohne Wirkung). Wirksam war nur, es kurz vor sein Ende zu spulen. Das unterbleibt: Seiten könnten „fertig gesehen“ speichern oder das nächste Video starten.
- **Gespiegelte Seiten** (die Seite spielt selbst, etwa viele DASH-Seiten): Den Vorrat bestimmt die Seite.

### Nachweis

Messung (Film 5 Minuten, 800 kbit/s, Leitung 6 Mbit/s, vorher = 1.12.40):

| | vorher | jetzt |
|---|---|---|
| Vorrat nach 60 s, MP4 | 23 s | 99 s (fragmentiert 103 s, WebM 95 bis 119 s; HLS unverändert 239 s) |
| 20 bis 40 s zurück | 0,85 bis 0,9 s, 1,3 bis 1,6 MB neu | 0,15 bis 0,18 s, 0 Byte neu |
| 3 oder 10 s ohne Netz, MP4 | eigener Player aufgegeben, Video der Seite | läuft ohne Pause weiter |
| 40 s ohne Netz kurz nach dem Öffnen, MP4 | Video der Seite, bleibt angehalten | wartet mit Hinweis, geht von selbst weiter |
| 45 s ohne Netz, HLS | 7 s zurück, angehalten | läuft ohne Pause weiter |
| schwankende Leitung: Pausen | 5,8 bis 6,0 s, zwei Pausen | 5,25 s, eine Pause (die erste nach dem Öffnen bleibt) |

Geladen nach 60 s: 12 MB vorher, 19,7 MB jetzt. Wer früh schließt, hat also mehr geladen.

- **Neu:** `buffer_policy_check` 34/34 (Regeln für Vorrat, Geduld, HLS), `test_buffer_ext` 45/45 (Vorrat, leere Leitung, 45 s ohne Netz, dauerhafte Sperre; MP4, fragmentiert, WebM, HLS), Abschnitt V in `h2c_mp4_ctl_check` (148/148).
  Elf Rückbauten in `src/127` werden alle erkannt.
- **Im Test gefunden und behoben:** Kurz nach dem Öffnen ist der Vorrat klein. Mit festen 30 s Wartezeit endete ein Ausfall von 45 s dort noch beim Video der Seite. Deshalb die Mindestdauer von 75 s.
- **Prüfer angepasst, mit Grund:** `test_h2c_guard_ext` (E2, E2b, E3, E5) nutzt den großen Film, weil der 40-s-Film jetzt vor dem gestellten Fehler ganz geladen ist; E5 erwartet zehn Sekunden Geduld, höchstens ein Versuch je Sekunde, immer derselbe Bereich.
  `h2c_ui.seek_check`: Der Sprung zurück darf in Gepuffertes gehen, das gezeigte Bild muss weiter stimmen; `test_h2c_session_ext` verlangt zusätzlich mindestens einen Sprung an eine leere Stelle. `test_h2c_mp4_ext` G1: Obergrenzen an den größeren Vorrat angepasst.
  `test_p1_hls_reparse`: `nextLevel` statt `nextLoadLevel`, weil der kurze Film schon ganz geladen sein kann (vorher einmal rot; mit der Änderung viermal grün).
- **Regression im Browser:** `test_h2c_mp4_ext` 39/39, `test_h2c_guard_ext` 41/41, `test_h2c_session_ext` 94/94, `test_h2c_hls_session_ext` 26/26, `test_h2c_webm_ext` 13/13, `test_h2c_mp4_privacy_ext` 7/7, `test_h2c_no_native_ext` 15/15,
  `test_mp4` 151/151, `test_media_compat_ext` 217/217, `test_direct_dl` 87/87, `test_hls` 24/24, Vorschau (Tempo, Ansicht, Lupe, Form) 316/316, Gesten 241/241, Menüs 52/52, Speichern im Browser (drei Teile) 57/57, DASH-Matrix (zehn Fälle) 104/104. 60 Einzelprüfungen ohne Browser.
- **Schon vorher rot, unverändert:** eine Aussage in `test_p0a_native_hls_completeness` (29/30, auf 1.12.40 gleich) und je zwei in `s3d_dash_page_e2e` und `s3d_dash_page_redirect_e2e` (hier nicht erneut gelaufen).
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17. Kein Gesamtlauf.

## Vierundzwanzigste Rückmeldung: sehen, wie viel geladen ist; App „Kadri Helper“ im Design der Erweiterung (1.12.42, App 1.0.25)

Zwei Wünsche: Der geladene Teil soll sichtbar sein wie bei anderen Playern. Die App „Video-Assistent Helper“ soll „Kadri Helper“ heißen und aussehen wie die Erweiterung.

### Warum man den geladenen Teil nicht sah

Die Leiste zeigte ihn schon, aber mit 42 % gegen 18 % Deckkraft, nur einen Abschnitt und nur bei `timeupdate`. Angehalten blieb er stehen. Bei einem Film von zwei Stunden sind 100 s Vorrat auf der Leiste schmaler als der Punkt.

### Geändert (`src/160`, `130`, `120`, `220`, `210`)

- **Abschnitte:** alle geladenen Bereiche vor der Stelle, 56 % gegen 20 % Deckkraft. Lücken unter 0,5 s zählen nicht. Die Farben laufen wie der Punkt von 9 px bis 9 px vor dem Ende, sonst verdeckt er am Anfang bis zu 9 px Geladenes.
- **Zahl** rechts über der Leiste: „1:39 geladen“ ab der jetzigen Stelle, „Ganz geladen“ bis zum Ende. Beim Ziehen ausgeblendet, ohne Länge (Live) leer.
- **Angehalten:** wächst weiter. `progress` allein reicht nicht, weil der Browser es vor dem letzten Stück meldet. Darum sieht Kadri zweimal je Sekunde nach, nur bei sichtbarer Bedienung, Pause und sichtbarer Seite.
- **Schmale Linie** ohne Bedienung und **Lupe** (Ausschnitt) zeigen den geladenen Teil ebenso.
- Geschrieben wird nur bei Änderung. Kein zusätzlicher Abruf: Die Anzeige liest nur `buffered`.
- Untertitel im Querformat sitzen 6 px höher, damit sie die Zahl nicht berühren.

### App 1.0.25

- **Name** „Kadri Helper“, die Testapp „Kadri Helper TEST“. In der Erweiterung ersetzt der Name einheitlich „Helfer-App“, „Helper-App“ und „Helper“, deutsch und englisch.
- **Symbol** und Farben wie in der Erweiterung, hell und dunkel. Aufbau: Kopf mit Zustand, Start/Stopp und offenen Schritten, drei Kacheln (Helligkeit, Lautstärke, Downloads), Einrichtung, verbundene Browser, Speicherort, Einstellungen.
  Eine Kachel zeigt „Bereit“ nur, wenn die App läuft, ein Browser gekoppelt ist und die nötige Erlaubnis vorliegt.
- **Behoben:** Die Fenster waren immer dunkel. Im hellen Design stand dort dunkler Text auf dunklem Grund.
- **Zurücksetzen** aller Kopplungen ist jetzt ein sichtbarer Eintrag mit Rückfrage. Vorher ging es nur durch langes Drücken einer Karte.
- **Unverändert:** Paketnamen, Berechtigungen, Kanal, Kopplung, Downloads, Schutz des Code-Fensters (`FLAG_SECURE`), Einstellungsformat, Ordner `Download/Video-Assistent`, alle Freigabesperren. Der Ordner behält seinen Namen, damit alte und neue Videos zusammenbleiben.
- Erweiterung 1.12.42 und App 1.0.24 arbeiten weiter zusammen, das Protokoll ist dasselbe. Die neue App mit einer älteren Erweiterung wurde nicht eigens geprüft.

### Nachweis

- **Neu:** `test_buffer_ext anzeige` je 8/8 für MP4, fragmentiert, WebM und HLS: Abschnitt gegen `buffered` gemessen, Helligkeit am Bildschirmfoto (geladen 168, Rest 64, gespielt 255), Zahl, Wachsen im Stillstand, mehrere Abschnitte nach Sprüngen, „Ganz geladen“, kein Abruf mit Cookies.
- **Im Test gefunden und behoben:** Angehalten blieb die Leiste ein Stück zurück (`progress` vor dem letzten Stück). Am Anfang verdeckte der Punkt den geladenen Teil.
- **Prüfer angepasst, mit Grund:** `test_browser_save_ext` erwartet „Die Fehlermeldung der App kannst du ignorieren“, weil der Satz zur Umbenennung gehört. Sonst nur Namen in erwarteten Texten.
- **Erweiterung gepackt:** zweimal gebaut, bytegleich. Mit dem fertigen Paket: Kennung, Kanal 74/74, Downloads 44/44, DASH 40/40.
- **App:** Kernprüfungen grün. Oberfläche in sechs Zuständen gerendert (hell, dunkel, Englisch, große Schrift, Fenster), Code-Fenster weiter mit `FLAG_SECURE`. APK 1.0.25 gebaut, signiert, Berechtigungen und Manifest gegen die feste Liste geprüft.
  Im Emulator (Android 14, x86_64): installiert, Dienst läuft, Kanal nur auf 127.0.0.1, sauber entfernt. Bedient: Schritte, „Mit Kadri koppeln“ und Code (Fenster mit `SECURE`), dunkles Design, Rückfrage beim Zurücksetzen, „Gespeicherte Videos“ (dort ohne Downloads-App, also der Hinweis auf den Ordner). Kein Absturz der App. Bildschirmfotos gab dieser Emulator nur schwarz aus, das Aussehen ist deshalb nur gerendert geprüft.
- **Regression im Browser:** `test_h2c_mp4_ext` 39/39, `test_h2c_guard_ext` 41/41, `test_h2c_session_ext` 94/94, `test_h2c_hls_session_ext` 26/26, `test_h2c_webm_ext` 13/13, `test_h2c_mp4_privacy_ext` 7/7, `test_h2c_no_native_ext` 15/15, `test_mp4` 151/151, `test_media_compat_ext` 217/217,
  `test_media_identity_ext` 48/48, `test_direct_dl` 87/87, `test_hls` 24/24, `test_buffer_ext` (Vorrat) 45/45, Vorschau (Tempo, Ansicht, Lupe, Form) 316/316, Gesten 241/241, Menüs 52/52, Speichern im Browser (drei Teile) 57/57, DASH-Matrix (zehn Fälle) 104/104. 60 Einzelprüfungen ohne Browser.
  Ein Teil der Browser-Läufe lief vor der letzten kleinen Änderung (Untertitel 6 px höher); sie betrifft nur deren Lage im Querformat.
- **Schon vorher rot, unverändert:** eine Aussage in `test_p0a_native_hls_completeness` (29/30) und je zwei in `s3d_dash_page_e2e` und `s3d_dash_page_redirect_e2e` (hier nicht erneut gelaufen). In der App `run_download_lifecycle.sh` und `check_lifecycle_android_api.sh`: veraltete Dateilisten, auf dem Stand davor mit denselben Fehlern.
- **Nicht geprüft:** ein echtes Handy, Vivaldi, Android 17. Kein Gesamtlauf.

## Fünfundzwanzigste Rückmeldung: Ladeanzeige verständlich; läuft Kadri in Firefox? (1.12.43)

### Ladeanzeige

„0:32 geladen“ hieß: 32 s ab der jetzigen Stelle. Zwischen zwei Filmzeiten (links die Stelle, rechts die Länge) las es sich wie eine dritte Filmzeit, die nicht zur Leiste passt.

- Jetzt **„Geladen bis 0:55“** (Loaded to 0:55): die Stelle im Film, dieselbe Uhr wie links und rechts und das Ende des hellen Abschnitts. Bis zum Schluss: **„Bis zum Ende geladen“** (Loaded to the end).
- Lage, Farben, Abschnitte und die Regel „bei Live keine Zahl“ bleiben. Kein zusätzlicher Abruf.
- **Nachweis:** `test_buffer_ext anzeige` je 8/8 für MP4, fragmentiert, WebM und HLS (Zahl gegen `buffered`, läuft nie rückwärts). `test_menu_tidy_ext` 52/52, `test_slider_ext` 20/20, `test_hls` 24/24, `test_frame_ui` 61/61, `test_buffer_ext leer mp4` 4/4, `test_diag_privacy` 49/49, `test_diag_prod_ext` 13/13, 60 Einzelprüfungen ohne Browser.
  Gepackte Erweiterung zweimal gebaut, bytegleich; Kennung, Kanal 74/74, Downloads 44/44, DASH 40/40.
- **Nicht erneut gelaufen:** die großen Player-, Vorschau- und Gestenläufe von 1.12.42, weil nur Text und Rechnung der Zahl geändert sind.

### Firefox: ausprobiert, noch nicht für den Alltag geeignet

Erster Praxislauf der Firefox-Fassung, mit Firefox 162 am Computer (Linux, ohne Fenster), auch mit Handy-Kennung und Berührung, auf eigenen Testseiten. Vorübergehend installiert, nicht signiert.

| Geprüft | MP4 und WebM | HLS (Seite spielt mit hls.js) |
|---|---|---|
| Installieren, Knopf am Video, Player öffnen | geht | geht |
| Bild und Lauf im Player | geht, gespiegelt | geht, gespiegelt |
| Ladeanzeige | geht | geht |
| Pause, 10 s vor und zurück, Ziehen auf der Leiste | **ohne Wirkung**, Knöpfe sind trotzdem da | geht |
| Vorschaubild beim Ziehen | fehlt | fehlt, nur Zeit und Abstand |
| Speichern-Knopf | nicht angeboten | nicht angeboten |
| Schließen, Seite spielt weiter | geht | geht |

- **Ursache bei MP4 und WebM:** Der eigene Player (`src/127`) ist für Firefox abgeschaltet (`mp4cSupported`), und der Ersatz „Bedienung am Original“ (`src/165`) ebenso. Übrig bleibt Spiegeln, und dort steuert Kadri ein Seitenvideo mit Netzadresse nicht (H2 b). Beim Öffnen steht das einmal kurz als Hinweis da.
- **Fehlt ganz (Code, nicht im Lauf):** `channel/`, also Kopplung mit Kadri Helper, Helligkeit und Lautstärke über die App, Downloads und DASH über die App; `page.js` und `sub.js`; `mediaRange` und `typeProbe` in `firefox/prelude.js`. Angemeldete Abrufe lehnt der Hintergrund dort immer ab.
- **Verteilung:** Normales Firefox nimmt nur von Mozilla signierte Erweiterungen dauerhaft an. Das Einreichen ist eine eigene Entscheidung und hier nicht erfolgt.
- **Nötig für eine brauchbare Fassung:** Bereichsabrufe im Firefox-Hintergrund mit denselben Schutzregeln, danach eigener MP4/WebM-Player und Vorschau, dann der Kanal zu Kadri Helper, zuletzt die Signatur.
- **Nicht geprüft:** Firefox auf einem Android-Handy, DASH, Untertitel, Seiten mit eigener Bedienung. Nichts an der Firefox-Fassung wurde geändert. Der Prüflauf liegt nicht im Repository.

## Sechsundzwanzigste Rückmeldung: „Mach Firefox“ (1.12.44)

Die vorige Fassung konnte in Firefox bei MP4 und WebM weder anhalten noch springen, es fehlten Vorschau, Speichern und Kadri Helper. Jetzt geht das alles. Die Schutzregeln sind dieselben wie in Chrome, keine Sperre ist gelockert.

### Was geändert ist

- **Abrufe im Inhaltsskript** (`firefox/prelude.js`, `src/040`, `src/125`): `fetch` eines Erweiterungsskripts hat in Firefox Sonderrechte: kein CORS, Cookies auch an fremde Server. Kadri fragt darum nur über `content.fetch`, also wie die Seite selbst. hls.js bekommt fertige Antworten und ruft nie selbst ab.
- **Medienleser** (`firefox/background.js`): gleicher Vertrag wie in Chrome (nur GET, begrenzter Bereich, immer ohne Cookies, eigenes Netz gesperrt, nie von https zu http). Chrome bindet ihn mit kurzlebigen Regeln, Firefox mit einer Zufallskennung je Anfrage. Der Wächter entfernt sie auf jedem Schritt; eine unbekannte Kennung geht nicht hinaus.
- **Player** (`src/127`, `src/170`): eigener MP4/WebM-Player auch in Firefox. Bei MP4 in Teilstücken ohne Längenangabe kennt Firefox nur den geladenen Teil; dieselbe Adresse mit kürzerer Länge gilt dort nicht mehr als anderes Video.
- **Vorschau** (`src/127`, `src/128`, `src/230`): Firefox am Handy lässt Videobilder nicht kopieren. Dort stehen die Einzelbilder unmittelbar in einem Videoelement. Für WebM enthält der Kopf der Vorschau nur noch die Bildspur, sonst wartet das Element auf Ton (gilt für alle Browser).
- **Alle Browser:** Ein passendes Vorschaubild wird nicht mehr kurz abgedunkelt (`src/230` `staleCheck`).
- **Speichern** (`firefox/background.js`, `popup.js`): Browser-Download wie in Chrome, ohne Cookies, mit Stand und Abbruch im Menü. „Mit deiner Anmeldung speichern“ nur für genau dieselbe Herkunft und nur nach eigenem Tipp.
- **Eingebettete Fenster, `page.js`, `sub.js`:** jetzt auch in Firefox.
- **Kadri Helper:** nur im gesonderten Testpaket `dist/firefox-helfer` (`node tools/build.js --firefox-helfer`). Kanal, WASM-Kern, Menü und Einstellungen sind dieselben Dateien. Die Ausnahme vom gesperrten eigenen Netz entspricht Regel 40 in Chrome: nur `POST`, nur die vier Pfade auf `127.0.0.1:47899`, nur als erste Adresse. Die normale `dist/firefox` bleibt ohne Kanal, die CI prüft das unverändert.

### Nachweis

**Echter Firefox 162** (`tests/firefox_player_e2e.py`, eigene Testseiten): 26 von 26 Fällen grün.

| Fälle | Geprüft |
|---|---|
| Spielen: MP4, MP4 in Teilstücken, WebM, HLS, DASH, je Computer und Handy-Kennung | Player öffnet, läuft an der Stelle weiter, Ladeanzeige, Ziehen auf der Leiste, Vorschaubild (DASH am Handy: wie erwartet keins), Speichern |
| Was die Leitung verlässt: MP4, WebM, HLS von fremden Servern, mit Umleitung und ins eigene Netz | keine Cookies, keine Kennung, keine Erweiterungsadresse, Referer höchstens die Herkunft der Seite, eigenes Netz nie erreicht |
| Speichern im Browser (MP4, nur ohne Handy-Kennung): fremder Server, Server lehnt den ersten Weg ab, gleiche Herkunft | Datei vollständig, Player bleibt offen, Cookies nur bei gleicher Herkunft |
| Kadri Helper mit dem echten Kanal der App (Desktop-Prüfstand): MP4, HLS, DASH, je Computer und Handy-Kennung | falscher und richtiger Code, Menü, Wischen für Helligkeit und Lautstärke (nur mit Handy-Kennung), Download, keine Cookies an die App, Angriffe der Webseite abgewiesen |

- Während der ersten Runde waren acht Fälle rot, alle wegen Fehlern im Prüfprogramm (falsches Suchmuster, falsche Erwartung zum Speichern-Knopf bei Streams ohne App). Danach wiederholt und grün.
- `ff_net_check` 42/42. Neun absichtliche Schwächungen des Wächters (Ausnahme nach Umleitung, für jede Methode, jeden Pfad oder jeden Port, Kennung oder Cookies nicht entfernt, Referer nach Umleitung, https zu http, unbekannte Kennung) werden alle erkannt.
- `firefox_dnr_scope` 11/11 im echten Firefox, `firefox_package_check` 15/15.

- **Lieferpaket selbst** (nicht der Testbau) im echten Firefox: vorübergehend angenommen, Player öffnet und läuft. Dauerhafte Installation lehnt Firefox ab (`ERROR_SIGNEDSTATE_REQUIRED`).

**Vivaldi/Chrome** (Chromium, gleicher Stand):

- Hauptlauf mit 59 Prüfläufen: alles grün außer `test_p0a_native_hls_completeness` 29/30 (bekannt, unverändert). Vier lange Prüfer mit mehr Zeit wiederholt: `test_h2c_session_ext` 94/94, `test_media_compat_ext` 217/217, `test_address_playback_ext` 15/15, `test_mp4` 151/151 (davor einmal 150/151: Startbedingung der Testseite, die auch bei älteren Ständen vereinzelt rot war).
- Vorschau und Schutz des Players (28 Läufe): drei Punkte waren unter Last rot (E4b, webm/schlecht, fremd/gut), einzeln wiederholt grün.
- Gesten 241/241. DASH-Matrix 104/104.
- 60 Prüfprogramme ohne Browser grün. Gepackte Vivaldi-Erweiterung zweimal gebaut, bytegleich; Kennung, Kanal 74/74, Downloads 44/44, DASH 40/40.

### Grenzen in Firefox

- **Anmeldung:** Firefox nennt den Zustand des Dokuments nicht. Aufträge mit Anmeldung über den Hintergrund bleiben abgelehnt.
- **Handy:** kein Bildvergleich. Darum dort kein Vorschaubild bei DASH, keine detaillierte Lupe, und DASH-Downloads auf Seiten mit umgeschriebenen Adressen bleiben gesperrt.
- **Verteilung:** nicht signiert, nirgends eingereicht. Normales Firefox nimmt das Paket nur vorübergehend an. Ob es bei Mozilla eingereicht wird, ist eine eigene Entscheidung.

### Nicht geprüft

- Firefox auf einem Android-Gerät. Alle Läufe am Computer (Linux, ohne Fenster), die Handyfälle mit Handy-Kennung und Berührung.
- Echte Websites, die signierte Fassung, andere Firefox-Versionen als 162.

## Siebenundzwanzigste Rückmeldung: „Bau DASH-Vorschau, Lupe und Bildtest ein“ (1.12.45)

Betrifft Firefox auf dem Handy. Android gibt dort Videobilder oft nicht zum Kopieren heraus (Mozilla-Bug 1526207), und WebCodecs fehlt. In 1.12.44 gab es deshalb dort kein Vorschaubild bei DASH, keine detaillierte Lupe und kein Standbild.

### Was geändert ist

- **Bildtest** (`src/061`, neu): prüft an jedem Video mit einem Bild von 16 × 9 Punkten, ob Firefox es herausgibt. Zwei Wege: `drawImage`, sonst WebGL. Nur ein nachweislich vorhandenes Bild schaltet frei. Leer, schwarz, gesperrt, kopiergeschützt oder verrauscht: nein. Davon hängen ab: Standbild, Merken gesehener Bilder, DASH-Bildvergleich.
- **DASH-Vorschau** (`src/129` `dashPicProof`, `src/230`): nur Firefox auf dem Handy, nur Vorschaubild. Statt des Bildvergleichs genügt der Beleg, der beim Download für unveränderte Adressen schon gilt: Abrufe genau dieser Adressen, mehrere Stücke in Folge, Länge ± 0,5 s, Puffer wächst an den Stückgrenzen, kein zweites laufendes Video, kein zweiter passender Stream, kein Kopierschutz. Kippt ein Punkt später, verschwindet die Vorschau. Der Nutzer hat das ausdrücklich freigegeben.
- **Lupe** (`src/128` `peekPack`, `PeekClip`, `src/230` `clipPic`): Die ganze Bildgruppe kommt neu verpackt in ein eigenes stummes Videoelement. Ein Sprung zeigt genau das Bild der Fingerstelle, ohne Kopie und ohne direkten Dekodierer. Beim Ziehen zielt Kadri etwas voraus. Höchstens 12 MB im Element, nach dem Loslassen gibt Kadri es nach 8 s frei.
- **Bildvergleich auf dem Handy** (`src/129` `dashPicEl`): Zeigt der Bildtest, dass es geht, vergleicht Kadri auch dort. Die Regeln der Entscheidung sind unverändert.
- **Eigene Lesezugriffe zählen nie als Beleg** (`src/040` `dashOwnRead`, `src/128`): beim Prüfen gefundener Fehler, siehe unten.
- **Diagnose:** eine Zeile sagt, ob und auf welchem Weg Firefox Bilder herausgibt.

Unverändert: Bedingungen des DASH-Downloads, Vivaldi und Chrome, keine Cookies oder Anmeldung beim Lesen, alle Freigabesperren.

### Gefundener Fehler: Kadris Lesezugriffe sahen aus wie Abrufe der Seite

Kadri fragt in Firefox wie die Seite (`content.fetch`). Der Browser trägt diese Abrufe in die Zeitleiste der Seite ein, und Kadri liest dort ab, welche Stücke die Seite lädt. Auf Seiten mit umgeschriebenen Adressen zählten so die von der Vorschau gelesenen Stücke als Abrufe der Seite.

- **Beobachtet:** Nach dem Benutzen der Lupe stand die Bindung auf „Stückfolge“ statt „Bildvergleich“, und der Download war wieder gesperrt.
- **Mögliche Folge in die andere Richtung:** Beim Vergleichen gelesene Stücke eines falschen Manifests hätten als Adressbeleg gelten können. Länge und Stückgrenzen hätten weiter passen müssen. Beobachtet wurde das nicht.
- **Betroffen:** Firefox in 1.12.44, auch am Computer. In Chromium nicht: Dort erscheinen Abrufe des Inhaltsskripts nicht in der Zeitleiste der Seite (gemessen: 0 Einträge nach der Lupe).
- **Behoben:** Kadri vermerkt jeden eigenen Lesezugriff vor dem Absenden. Ein Abruf derselben Adresse, der in dieser Zeit beginnt, zählt nicht. Fragt die Seite im selben Augenblick dasselbe Stück, zählt auch das nicht.

### Nachweis

**Echter Firefox 162 mit nachgestelltem Verhalten von Android** (`tests/firefox_lupe_e2e.py`, neu; Handygröße, Berührung, keine WebCodecs, Kopien leer oder nur über WebGL): 17 Fälle, 165 von 165 Prüfungen. Jedes Bild des Prüffilms trägt seine Nummer.

| Fall | Ergebnis |
|---|---|
| Lupe bei MP4, MP4 in Teilstücken, HLS | 51 bis 56 verschiedene Bilder in 15 s (Schlüsselbilder gäbe es 4). Liegt der Finger still, steht nach 0,4 bis 0,5 s genau das Bild der Stelle |
| DASH, Adressen unverändert, ohne Bildkopie | Vorschau und Lupe, 81 bis 86 verschiedene Bilder in 15 s, genau das Bild der Stelle nach rund 0,2 s |
| DASH, Adressen umgeschrieben, Bilder kopierbar (direkt oder WebGL) | Vorschau und Lupe nach dem Bildvergleich, Download frei durch den Bildvergleich |
| DASH, Adressen umgeschrieben, Bilder nicht kopierbar | keine Vorschau, Download gesperrt |
| Manifest eines anderen Films gleicher Länge | nie ein Bild daraus, Download gesperrt |
| Adressen und Stücke richtig, Länge im Manifest 5 s daneben | nie ein Bild daraus, Download gesperrt |
| Standbild | Datei mit genau diesem Bild, sonst ein Hinweis statt einer leeren Datei |

- Nie Cookies oder Anmeldung an den Medienserver, höchstens zwei zusätzliche Dekodierer, danach wieder frei.
- Drei Punkte des neuen Prüfprogramms waren zuerst falsch gebaut und wurden berichtigt: Fingerstelle auf ganze Pixel gerundet, Fall „Länge daneben“ gab dem Video die falsche Länge gleich mit, Bild und Vermerk ohne Nachlauf verglichen.
- `firefox_picture_check` (neu): 38 Prüfungen, 19 von 19 Rückbauten erkannt. `peek_group_check`: 39 Prüfungen, 19 von 19; ffmpeg liest aus den neu verpackten Gruppen dieselben Bilder an derselben Filmzeit. `dash_evidence_contract_check`: 33 von 33 mit den eigenen Lesezugriffen.
- Übrige Firefox-Fälle (`tests/firefox_player_e2e.py`): 26 Fälle, 236 von 236 Prüfungen. `ff_net_check` 42/42, `firefox_dnr_scope` 11/11, `firefox_package_check` 15/15.

**Vivaldi/Chrome** (Chromium, gleicher Stand):

- Hauptliste und lange Prüfer: 1481 von 1482. Rot ist nur `test_p0a_native_hls_completeness` (29 von 30), unverändert seit früheren Fassungen.
- Vorschau und Schutz: 355 von 357. Die zwei roten Punkte (Typprobe ohne Range, Bild beim Ziehen auf fremder Adresse) hingen an der Last, einzeln wiederholt grün.
- Gesten: 240 von 241. Der rote Punkt (volles Bild bei langsamem Netz) einzeln wiederholt grün.
- DASH-Matrix: 104 von 104.
- Node: alle 61 Prüfprogramme grün.
- Ausgelieferte Testerweiterung: Kennung bestätigt, Kanal 74/74, Downloads 44/44, DASH 40/40. Zwei Bauten sind bytegleich.
- Der in Chromium geprüfte Baum unterscheidet sich vom Commit nur durch eine Diagnosezeile, die nur Firefox auf dem Handy schreibt. Die Diagnoseprüfer liefen danach noch einmal.
- Während der Läufe war die Platte des Prüfrechners voll. Alle ab da betroffenen Fälle liefen nach dem Aufräumen neu.

### Grenzen

- Zeigt Firefox auf einem Handy keine Bilder her, bleiben dort auf Seiten mit umgeschriebenen Adressen Vorschau und Download bei DASH gesperrt, und es gibt kein Standbild.
- Die Lupe folgt dem Finger in Firefox mit 0,2 bis 0,6 s Verzug (gemessen am Rechner mit drei Läufen zugleich).

### Nicht geprüft

- Firefox auf einem Android-Gerät. Dass WebGL dort Bilder liefert, ist eine Annahme; Kadri prüft es zur Laufzeit selbst.
- Echte Websites, andere Firefox-Versionen als 162.

## Achtundzwanzigste Rückmeldung: „Große Dateien laden im Kadri-Player schlecht“ (1.12.46)

Rückmeldung vom Handy (Firefox 164, Android) mit 1.12.45: ein MP4 in 1440p lädt in Kadris Player schlecht, 720p läuft. Diagnose: eigener Dateiplayer, 17 Abrufe, 18 MiB gelesen, Vorrat nie mehr als 7 s.

### Ursache (am Rechner mit gedrosselter Leitung nachgestellt)

1. **Firefox lädt das angehaltene Video der Seite weiter.** Chromium hört nach ein paar Sekunden Vorrat auf. In Firefox nahm das verdeckte Original Kadri die halbe Leitung weg, solange es nicht fertig war. Bei kleinen Dateien ist es das schnell.
2. **Kadri las einen Abschnitt nach dem anderen.** Nach jedem Abruf stand die Leitung für eine Laufzeit still, und jede Verbindung fuhr neu an.
3. **Bei weitergeleiteten Adressen** las Kadri den Dateianfang dreimal.

### Was geändert ist

- **Original parken** (`src/063`, neu, nur Firefox): Solange Kadris eigener Dateiplayer läuft, gibt das Original Verbindung und Dekodierer frei (`preload = none`, `srcObject = null`). Adresse, Stelle und Platz auf der Seite bleiben. Beim Schließen lädt es an der Stelle weiter, an der du warst.
  - Nur eine nachgewiesene Einzeldatei mit Netzadresse, angehalten, ohne Kopierschutz (`origProvenFile`). Das ist dieselbe Bedingung, unter der Kadri das Original schon bisher verstellen darf.
  - Die Meldungen des Parkens erreichen die Seite nicht. Der Abfang sitzt in `firefox/prelude.js` vor den Skripten der Seite.
  - Lädt die Seite selbst etwas anderes, gilt sofort wieder alles wie ohne Parken. Startet sie ihr Video mehrfach von selbst, gibt Kadri das Parken auf.
- **Leitung füllen** (`src/127` `flowRead`, alle Browser): Der nächste Abschnitt ist schon unterwegs, während der jetzige ankommt. Höchstens drei Abrufe zugleich, jeder höchstens 2 MiB, nie weiter voraus als das Pufferziel. Bei wenig Vorrat geht nur der nächste Abschnitt voraus.
  - Nur anonym, nur an der schon geprüften Endadresse. Mit Anmeldung liest Kadri weiter einzeln.
  - Jeder Teil wird geprüft wie bisher (Bereich, Größe, Kennung der Datei). Lehnt der Server gleichzeitige Abrufe ab, bleibt es für diesen Film bei einem.
  - Schafft die Leitung einen Abschnitt nicht in der Zeitgrenze, liest Kadri ihn in Hälften, statt denselben noch einmal anzufordern.
- **Dateianfang nur einmal** (`src/040` `viaBg`).
- **Bytes statt Text** zwischen Hintergrund und Seite in Firefox (`firefox/background.js`).
- **Vorschau** tritt bei knapper Leitung zurück (`src/230` `easeOn`).
- **Diagnose:** Leitung und Film in Mbit/s, Abrufe zugleich, ob das Video der Seite geparkt ist.

Unverändert: Netzvertrag, Sperren, keine Cookies oder Anmeldung an fremde Server, Bedingungen des DASH-Downloads.

### Nachweis

**Echter Firefox 162, Film mit 12 Mbit/s, Weiterleitung auf einen fremden Server** (Leitung am Prüfserver gedrosselt, Messung am Rechner):

| Leitung, Laufzeit | 1.12.45 | 1.12.46 |
|---|---|---|
| 17 Mbit/s, 80 ms | erstes Bild nach 5,9 s, danach 8,0 s Stocken in 25 s, 7,8 Mbit/s genutzt | erstes Bild nach 2,7 bis 3,3 s, 0,7 bis 0,9 s Stocken, 15,5 bis 16,2 Mbit/s |
| 30 Mbit/s, 50 ms | erstes Bild nach 3,6 s, nach 28 s rund 3 s Vorrat | erstes Bild nach 2,0 s, kein Stocken, nach 20 s 23 s Vorrat |
| 60 Mbit/s, 120 ms | erstes Bild nach 3,8 bis 4,1 s | erstes Bild nach 3,1 s, 35,6 Mbit/s |

Das Video der Seite lud nach dem Öffnen 0 MB, vorher 70 bis 100 MB.

`tests/firefox_laden_e2e.py` (neu): 8 Fälle, 99 von 99 Prüfungen. Der Fall „leitung“ mit der alten Fassung als Gegenprobe: 6 von 12, rot sind Stocken, Vorrat, Parken, Nebenabrufe, Ausnutzung und mehrfacher Dateianfang.

| Fall | Ergebnis |
|---|---|
| Schließen, noch einmal öffnen | Die Seite spielt an deiner Stelle weiter, mit Ton, eigene Einstellungen unverändert, kein Ereignis vom Neuladen |
| Video in einem Schattenbaum der Seite | ebenso |
| Video ohne feste Höhe | Platz und Seitenlänge bleiben gleich, danach stehen nur die Maße der Seite da |
| Seite wechselt das Video | Kadri schließt, das neue Video gehört ganz der Seite |
| Seite startet ihr Video immer wieder | bleibt still, Kadris Film läuft weiter |
| Server erlaubt nur einen Abruf zugleich (429) | läuft, danach einzeln |
| Server lehnt mitten im Film ab (403) | das Video der Seite übernimmt im Player an derselben Stelle |

`h2c_mp4_ctl_check`: 177 von 177. Die neuen Prüfungen (F1 bis F9) erkennen alle 9 absichtlich eingebauten Fehler. Sie fanden drei Fehler der neuen Fassung vor der Auslieferung: eine krumme Bytezahl am Pufferziel, einen zu großen Abschnitt, der nach der Zeitgrenze noch einmal gleich groß angefordert wurde, und halbierte Abschnitte, die doppelt gelesen wurden.

Übrige Firefox-Fälle: `firefox_player_e2e` 26 Fälle, 236 von 236. `firefox_lupe_e2e` 17 Fälle, 165 von 165. `ff_net_check` 42/42, `firefox_dnr_scope` 11/11, `firefox_package_check` 15/15.

**Vivaldi/Chrome** (Chromium, gleicher Stand):

- Hauptliste und lange Prüfer: 1481 von 1482. Rot ist nur `test_p0a_native_hls_completeness` (29 von 30), unverändert seit früheren Fassungen.
  - `test_mp4_origin_ext` war im ersten Lauf unter Last rot, einzeln wiederholt grün (9 von 9).
  - `test_buffer_ext vorrat mp4` war rot, weil der Prüfer nach einem Netzausfall nur einen wiederholten Abruf erlaubte. Jetzt können drei gerissen sein. Der Prüfer verlangt nun: kein vollständig gelieferter Abschnitt doppelt, höchstens drei gerissene. Damit grün (5 von 5).
- Vorschau und Schutz: 350 von 352. Die zwei roten Punkte (Fehler des Prüfwerkzeugs beim Klick, Bild beim Ziehen auf fremder Adresse) je zweimal einzeln wiederholt, jedes Mal grün.
- Gesten: 241 von 241. DASH-Matrix: 104 von 104.
- Node: alle 61 Prüfprogramme grün. `h2b_native_decision_check` kennt die neue Stelle (93 von 93): Kadri stellt am geparkten Video nur die Stelle ein, startet es nie und gibt ihm nie eine andere Quelle.
- Ausgelieferte Testerweiterung: Kennung bestätigt, Kanal 74/74, Downloads 44/44, DASH 40/40. Zwei Bauten sind bytegleich. Mozillas Prüfprogramm (nur lokal): 0 Fehler, 2 Hinweise zur Mindestversion.

### Grenzen

- Braucht der Film mehr, als die Leitung liefert, stockt er weiterhin.
- Beim Schließen lädt das Video der Seite neu. Das dauert etwa eine Sekunde. Es ist ein gewöhnlicher Abruf derselben Adresse durch das Element der Seite, angestoßen von Kadri. Antwortet der Server dabei anders als vorher, sieht Kadri das erst danach.
- Fragt eine Seite den Zustand ihres Videos laufend ab, sieht sie während des Parkens „keine Daten geladen“. Zuhörer der Seite, die in der Fangphase an derselben Schattenwurzel vor Kadri sitzen, sehen die Meldungen des Parkens.
- Jeder zusätzliche Download, der gleichzeitig läuft, nimmt dem Film weiterhin seinen Teil der Leitung.

### Nicht geprüft

- 1.12.46 auf einem Android-Gerät. Ursache und Wirkung sind am Rechner gemessen.
- Echte Websites, andere Firefox-Versionen als 162.

## Neunundzwanzigste Rückmeldung: „1 Sekunde Video, 1 Sekunde schwarz mit Kreis“ (1.12.47)

Rückmeldung vom Handy (Firefox 164, Android) mit 1.12.46: Dasselbe 1440p-MP4 läuft weiter nicht. Eine Sekunde Bild, eine Sekunde ganz schwarz mit Ladekreis, immer wieder. Dazu die Frage, ob sich „Seite steht nach dem Schließen an derselben Stelle“ besser lösen lässt, als das Video der Seite mitlaufen zu lassen.

### Ursache

**Nicht bewiesen, sondern wahrscheinlich.** Ein Firefox für Android stand hier nicht zur Verfügung, am Rechner tritt der Fehler nicht auf.

1. **Umgebungslicht (Hauptverdacht).** Seit Firefox 162 gibt es `captureStream` ohne Präfix. Seitdem griff Kadri auf dem Handy das eigene Video ab und zeigte es ein zweites Mal in voller Größe, groß weichgezeichnet. Im Aufbau mit Handy-Kennung gemessen: zweites Video mit 2560 Punkten Breite, ständig aktiv. Bei 720p ist das billig, bei 1440p nicht. Das passt zu „720p läuft, 1440p nicht“.
2. **Zweites Laden und zweiter Dekodierer.** Auch mit 1.12.46 las Kadri die ganze Datei neben dem Video der Seite noch einmal (63,7 MB im Messfall).
3. **Wächter beim Spiegeln.** Meldet Firefox nie ein Bild, verband Kadri die Spiegelung jede Sekunde neu. Das ergäbe genau diesen Takt, laut Diagnose lief aber der eigene Player.

### Was geändert ist

- **Große Dateien zeigt Kadri in Firefox über das Video der Seite selbst** (`src/170` `pageFirst`, `pageTake`; Direktmodus `src/165`). Ein Laden, ein Dekodierer, keine Kopie. Nach dem Schließen läuft es weiter, wo du warst, ohne Sprung und ohne neues Laden.
  - Ab 3 Mio. Bildpunkten sofort, sonst ab 0,6 MB/s nach dem Lesen des Inhaltsverzeichnisses.
  - Nur bei nachgewiesener Einzeldatei (`origProvenFile`, `origFullDrive`), sonst eigener Player wie bisher.
- **Beleg für weitergeleitete Dateien** (`src/040` `elemRedirected`, Beleg 3). Server hängen an jede Umleitung einen neuen Zeitstempel, und Firefox liest schon vor dem ersten Bild mehrere Stellen. Das galt bisher als fremde Adressen. Jetzt zählt es als dieselbe Datei, wenn alles zutrifft:
  - Kadri hat unter genau dieser Adresse selbst eine Einzeldatei gelesen und ausgewertet.
  - Länge (±0,5 s) und Bildmaße stimmen mit dem Element der Seite überein.
  - Jeder Abruf ging an denselben Server und Pfad, an dem auch Kadri landete, und keiner lag vor dem Beginn dieser Quelle.
- **Eigenes Video wird nicht mehr abgegriffen** (`src/150`). Bis 1080p gibt es auf dem Handy stattdessen ein Mini-Bild (32 Punkte breit) einmal je Sekunde, darüber kein Umgebungslicht.
- **Selbsthilfe** (`pageHeal`): Stockt der eigene Player dreimal in 30 s oder zweimal in 8 s, übernimmt einmal das Video der Seite an deiner Stelle. Nicht, wenn du die Qualität selbst gewählt hast.
- **Wächter beim Spiegeln** gibt in Firefox nach drei Versuchen ohne jede Bildmeldung auf.
- **Download, „In App öffnen“, Qualität und Dialog-Verstärker** arbeiten auch auf diesem Weg. Der Dialog-Verstärker wechselt in den eigenen Player.
- **Diagnose:** neue Zeile „Wiedergabe: … gestockt“ mit dem Vorrat in diesem Moment, verworfenen Bildern und dem Beleg am Video der Seite.

Beim Bauen gefunden und behoben: Firefox hält ein Video mit `autoplay` beim Einblenden als Popover an und startet es 0,2 bis 1 s später wieder. Kadri nimmt das Attribut für die Dauer weg.

Ebenfalls behoben (`src/127` `flowNext`), betrifft auch Vivaldi und Chrome: Erlaubt ein Server nur einen Abruf zugleich und lehnt er mittendrin einen ab, startete der nächste Teil, während der abgelehnte noch einmal geholt wurde. Das brachte sofort die nächste Ablehnung. Jetzt gehört dem abgelehnten Teil der freie Platz.

Unverändert: Netzvertrag, Sperren, keine Cookies oder Anmeldung an fremde Server, Auflösung vor jeder Übergabe an eine App, Bedingungen des DASH-Downloads. In Vivaldi und Chrome ändert sich der Weg nicht.

### Nachweis

**Echter Firefox 162 mit Handy-Kennung**, 1440p-Film mit 14 Mbit/s, jede Umleitung mit neuer Kennung, Leitung 40 Mbit/s und 60 ms:

| | 1.12.46 | 1.12.47 |
|---|---|---|
| Kadri lädt zusätzlich | 63,7 MB | 2,6 bis 4,5 MB (Inhaltsverzeichnis, Vorschaubilder) |
| Unterbrechung beim Öffnen | erstes Bild nach rund 1,1 s | keine |
| zweites Video fürs Umgebungslicht | ja, 2560 Punkte breit | nein |
| Bilder verworfen | – | 0 von 281 |
| nach dem Schließen (Player bei 9,41 s) | lädt neu | 9,65 s, 9,93 s, 10,18 s … ohne Pause |

`tests/firefox_seite_e2e.py` (neu): 10 Läufe, 84 von 84 Prüfungen.

| Fall | Ergebnis |
|---|---|
| Pause, Springen, Ziehen, Tempo, Vollbild, Menü, Schließen (Handy und Rechner) | alles wie gewohnt, die Seite läuft danach an derselben Stelle weiter |
| 1440p mit kleiner Bitrate | sofort über das Video der Seite |
| kleine Datei (Handy und Rechner) | eigener Player wie vorher, eigenes Video wird nicht abgegriffen |
| eigener Player stockt mehrmals | das Video der Seite übernimmt einmal an derselben Stelle |
| Dialog-Verstärker | Wechsel in den eigenen Player |
| während des Ladens schon gespult | beginnt an dieser Stelle |
| Seite wechselt das Video | Kadri schließt, das neue Video startet wie von der Seite vorgesehen |
| ein Videoelement der Seite holt auch etwas von einer ganz anderen Adresse | kein Beleg, eigener Player |

`tests/elem_proof_check.js` (neu): 24 von 24. Er prüft jede Bedingung des neuen Belegs einzeln, auch dass sie allein nicht genügt.

`h2c_mp4_ctl_check` mit neuem Fall F10: alle 10 absichtlich eingebauten Fehler werden erkannt.

Übrige Firefox-Fälle: `firefox_player_e2e` 26 Grundfälle, 236 von 236, dazu 7 Fälle mit dem 1440p-Film, 59 von 59. `firefox_lupe_e2e` 17 Fälle, 165 von 165. `firefox_laden_e2e` 8 Fälle, 99 von 99. `firefox_dnr_scope` 11/11, `firefox_package_check` 15/15.

- In `firefox_laden_e2e` war „nur ein Abruf zugleich“ zuerst rot, auch mit 1.12.46. Ein Teil war der oben genannte Fehler und ist behoben. Der andere Teil lag am Prüfer: Er zählte es als Fehler, wenn ein Vorschaubild dem Film dazwischenkommt. Jetzt verlangt er, dass nie zwei Filmabrufe zugleich laufen. Ohne die Korrektur bleibt er rot.

**Vivaldi/Chrome** (Chromium):

- Hauptliste und lange Prüfer: 1480 von 1482 im ersten Durchgang. Rot waren `test_p0a_native_hls_completeness` (29 von 30, unverändert seit früheren Fassungen) und einmal `test_buffer_ext vorrat frag` (vier statt höchstens drei gerissene Abrufe nach dem Netzausfall), mit dem Endstand grün. Vier Prüfer brachen unter Last an der Zeitgrenze ab und liefen danach einzeln durch.
- Vorschau und Schutz: 357 von 357.
- Gesten: 240 von 241. Rot war einmal das große Bild beim Wischen bei sehr langsamem Server, unter Last. Dreimal einzeln wiederholt, dreimal grün.
- DASH-Matrix: 104 von 104.
- Node: alle 62 Prüfprogramme grün. `h2b_native_decision_check` kennt die neue Stelle: Kadri setzt am Video der Seite nur die Stelle zurück, und nur mit dem Beleg `origBackOk`.
- Ausgelieferte Testerweiterung: Kennung bestätigt, Kanal 74/74, Downloads 44/44, DASH 40/40. Zwei Bauten sind bytegleich. Mozillas Prüfprogramm (nur lokal): 0 Fehler, 2 Hinweise zur Mindestversion.
- Die Korrektur in `src/127` kam nach dem ersten Durchgang. Danach liefen alle MP4-, Vorrats- und Schutzprüfer noch einmal: 712 Prüfungen, alle grün bis auf einen Punkt in `test_mp4` (Video im eingebetteten Fenster). Der Prüfer maß die Laufzeit genau beim Start und kam auf 0,49 statt 0,5 s, mit 1.12.46 ebenso. Er wartet jetzt, bis das Bild läuft: zweimal vollständig, je 151 von 151.

### Grenzen

- Auf dem Handy nicht getestet. Ob das Umgebungslicht wirklich die Ursache war, zeigt erst dein Test.
- Lässt sich nicht nachweisen, dass die Seite genau diese eine Datei spielt, bleibt es beim eigenen Player, dann mit der Selbsthilfe nur, wenn der Beleg inzwischen da ist.
- Bei großen Dateien in Firefox kein Umgebungslicht.
- Ist die Leitung langsamer als der Film, stockt er weiterhin.

## Dreißigste Rückmeldung: 4K-Stream, „kein unterstütztes Format“ (1.12.48, App 1.0.26)

Rückmeldung vom Handy (Vivaldi, Android) mit 1.12.45 und App 1.0.25: Ein HLS-Stream in 3840×2160 läuft im Player, der Download endet sofort mit `no_supported_variant` (Phase `hlsplan`, Planungsschritt `source_options`, eine Liste gelesen).

### Ursache

Die App nahm bei HLS nur H.264 mit AAC-LC an (`HlsPlaylist.codecClass`) und verwarf jede andere Variante. Nennt ein Stream nur HEVC, AV1 oder VP9, bei 4K üblich, blieb nichts übrig. Welches Format dieser Stream hat, stand nicht in der Diagnose. Dass es daran liegt, folgt aus dem Fehlercode; das genaue Format ist nicht bekannt.

### Was geändert ist

**App 1.0.26** (Repo der App, `DOWNLOADS-P4B.md` Abschnitt 2a):

- HEVC (8 und 10 Bit), AV1 und VP9 werden ohne Umrechnen in die MP4 übernommen, aber nur, wenn das Handy einen Decoder dafür meldet. HE-AAC-Ton geht immer.
- Die Angabe in der Liste entscheidet nur über das Angebot. Vor dem Schreiben zählt, was wirklich in den Stücken steckt, und die fertige Datei muss dasselbe Format haben wie die Quelle.
- Weiter abgelehnt: Dolby-Ton (AC-3, E-AC-3, AC-4), Dolby Vision, FLAC, Verschlüsseltes, Live. Der MP4-Schreiber kann Dolby-Ton nicht ablegen, und ohne Ton wird nie gespeichert.
- Bei gleicher Größe steht H.264 vorn, weil es überall läuft.
- fMP4 mit Bild und Ton im selben Stück liest die App über zwei Lesestellen in denselben Dateien. Dort liegen oft erst alle Bilder und dann der Ton. Vorher musste das ganze Stück in den Arbeitsspeicher, höchstens 32 MiB. Bei 4K reicht das nicht.

**Kadri 1.12.48:**

- Die HLS-Auswahl nennt das Bildformat (H.264, HEVC, AV1, VP9), sobald eine der Qualitäten nicht H.264 ist. Sie zeigt bis zu 24 statt 12 Einträge, weil Streams mit zwei Formaten doppelt so viele haben.
- Klare Meldung statt „Kein unterstütztes Format (H.264/AAC)“: alte App (bitte aktualisieren), Handy spielt das Format nicht ab, oder nur mit Dolby-Ton vorhanden.
- Diagnose: „Formate der Liste: …“ in festen Wörtern und bei den Helfer-Fähigkeiten die Bildformate des Handys. `channel/channel-downloads.js` und `src/080` nehmen nur Wörter aus einer festen Liste an, nie Text des Streams.
- Läuft ein Plan ab, startet Kadri nach dem neuen Planen nur dieselbe Auswahl im selben Bildformat.

Alte App mit neuem Kadri und neue App mit altem Kadri arbeiten weiter zusammen. Unverändert: Abrufe ohne Cookies und Anmeldung, Bindung an die Quelle, Sperren, DASH-Bedingungen, Berechtigungen.

### Nachweis

App, mit den echten Media3-Klassen am Rechner; jede Datei wird mit ihrer Quelle verglichen (Bilderzahl, Länge, Ton zu Bild):

| Quelle | Ergebnis |
|---|---|
| HEVC in fMP4, Ton getrennt und im selben Stück | gleich |
| HEVC 10 Bit mit HDR-Kennzeichnung | gleich, Kennzeichnung bleibt |
| HEVC in TS | gleich |
| HEVC 3840×2160, 45 Mbit/s, 20 s, Stücke bis 48 MB, Bild und Ton zusammen, 48 MiB Arbeitsspeicher | gespeichert, 600 Bilder; vor der Änderung noch bei 192 MiB abgelehnt |
| dasselbe in TS, 96 MiB Arbeitsspeicher | gespeichert, 600 Bilder |
| AV1 in fMP4 | gleich |
| VP9 mit Opus in fMP4 | gleich |
| HE-AAC in TS und fMP4 | gleich |
| HEVC, AV1, VP9 ohne Decoder auf dem Gerät | abgelehnt, keine Datei |
| E-AC-3 | abgelehnt, keine Datei, nie stumm |

App: hlsmux 64/64, hls 317/317, DASH-Laden 59/59, DASH-Zusammensetzen 18/18, einfache Downloads 14/14, Netz 45/45. Alle 9 dafür ausgesuchten Rückbauten am MP4-Schreiber schlagen an, dazu 6 an der HLS-Auswahl.

Kadri mit der ausgelieferten Erweiterung: HLS 115/115 (Auswahl, 4K-HEVC bis zum fertigen Auftrag, Absagen für AV1 ohne Decoder, Dolby-Ton und Unbekanntes), Kopplung 74/74, Downloads 44/44, DASH 40/40.

Regression: Chrome 1481/1482 (unverändert rot: `test_p0a_native_hls_completeness` 29/30), Vorschau und Sitzungsgrenze 357/357, Gesten 241/241, DASH-Matrix 104/104, alle 62 Node-Prüfungen. Firefox 162: Player, Speichern und Kanal 236/236, große Dateien 84/84, Eingrenzung der Abrufe 11/11, Paket 15/15.

### Grenzen

- Nicht auf dem Handy getestet. Der 4K-Film ist ein künstliches Testbild von 20 Sekunden, die übrigen Testfilme sind klein (320×180).
- Hat der Stream des Anlasses nur Dolby-Ton oder Dolby Vision, bleibt es bei der Ablehnung. Die Diagnose nennt es dann.
- HEVC und AV1 spielen nicht auf jedem anderen Gerät. Ältere Fernseher und Rechner können die Datei womöglich nicht öffnen.
- Streams mit Teilstücken aus einer einzigen Datei (`EXT-X-BYTERANGE`) und mit Unterbrechungen (`EXT-X-DISCONTINUITY`) lehnt die App weiterhin ab.
