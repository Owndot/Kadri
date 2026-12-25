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
