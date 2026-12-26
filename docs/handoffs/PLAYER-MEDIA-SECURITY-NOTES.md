# Sicherheitsnotiz zu Direktmodus und Medienleser

Ergänzung zu `PLAYER-MEDIA-COMPATIBILITY.md`. Gilt für Produktstand `494ebe3` (1.12.19), unverändert bis `03a51d6`. Teststand, keine Freigabe.

## 1. HLS-Restrisiko im Direktmodus und der H2-Blocker N6/N7

**Es ist dieselbe Risikoklasse.** N6 (Hauptliste verweist auf dieselbe Adresse) und N7 (Medienliste mit Init und Stücken unter derselben Adresse) nutzen dieselbe Lücke: Folgeabrufe an der bereits bekannten Adresse sind nicht als HLS erkennbar. Der Auslöser ist ein anderer.

| | H2-Blocker N6/N7 | Restrisiko im Direktmodus |
|---|---|---|
| Ladendes Element | Kadris eigenes Videoelement | Videoelement der Seite |
| Auslöser | Kadri setzte die Netzadresse und startete den Abruf | Die Seite lädt bereits. Kadri springt, setzt fort oder ändert das Tempo |
| Anmeldedaten | wie bei jedem Elementabruf des Browsers | wie beim Player der Seite, Kadri fügt nichts hinzu |
| Voraussetzung | Start in Kadri | Seite spielt schon, Kadri darf selbst nicht lesen, alle Teile liegen unter exakt der Adresse des Videos |
| Andere Adressen (N1 bis N5) | 0 nach der Behebung | Freies Spulen endet, sobald eine fremde Teiladresse sichtbar ist |
| Status | behoben, 0 native Abrufe durch Kadris Element | nicht ausgeschlossen |

**Was sich an der H2-Garantie ändert:** Für Kadris eigenes Element gilt sie unverändert, es lädt nie eine Netzadresse nativ. Für das Element der Seite galt bisher zusätzlich: Kadri startet und verstellt es nicht, wenn es eine Netzadresse hat. Der Direktmodus lockert diese zweite Regel. Ein Sprung bei „Spulen frei“ löst einen nativen Bereichsabruf an der Adresse aus, die das Element schon lädt. Kadri kann dessen Antwort und eine dabei neue Weiterleitung nicht prüfen. H2 hatte einen früheren Beleg derselben Adresse nicht als ausreichend gewertet. Der Laufzeitbeleg `elemLoadsOneFile` ist also schwächer als die H2-Garantie.

**Messung:** HLS mit Selbstbezug in fünf Servervarianten (Antwort 200 oder 206, verschiedene Größenangaben). Desktop-Chromium spielte keine davon ab, der Direktmodus wurde deshalb nicht erreicht. Das passt zum alten N7-Befund (`decoded: false`), beweist aber nicht, dass der Fall unmöglich ist. Android wurde nicht gemessen.

**Strengere Alternative ohne Umbau:** freies Spulen nur bei Medien, die die Seite selbst liefert. Dann entfällt das Restrisiko beim Spulen, und die Fälle „Direkt, frei“ mit Netzadresse werden „Direkt, begrenzt“. Nicht umgesetzt, Produktentscheidung.

## 2. Anonyme Nachfrage nach HTTP 401

**Mit der Sitzungsgrenze vereinbar, aber eine Erweiterung des bisherigen Ablaufs.**

- H1 verbietet, einen abgelehnten **Sitzungsauftrag** der Brücke anonym zu ersetzen. `media-range` ist nie ein Sitzungsauftrag: Der Zweck steht nicht in `SESSION_PURPOSES`, `anonymous` ist im Hintergrund fest auf `true` gesetzt.
- Bei einer fremden Medienadresse war schon die erste Anfrage anonym. Die Nachfrage ändert nur den Transport: ohne `Origin`-Kopfzeile, mit der Origin der Seite als Referer, so wie ein Videoelement anfragt. Rechte kommen nicht hinzu.
- Antwortet die Origin der Seite selbst mit 401 oder 403, fragt Kadri nicht nach.
- Die Nachfrage erfolgt einmal. Nur wenn nach einer Weiterleitung das Ziel 401 oder 403 meldet, folgt genau eine zweite direkt an dieses Ziel, ebenfalls anonym.
- „Kein Ersatzabruf“ bei App-Übergabe und „Hier speichern“ gilt unverändert. Diese Wege benutzen `media-range` nicht.

**Neu gegenüber H1:** Beginnt ein Seitenabruf an der eigenen Origin mit Sitzung und wird er wegen einer Weiterleitung auf eine fremde Origin unlesbar oder abgelehnt, liest der Hintergrund dieselbe Startadresse anonym. Dasselbe gilt, wenn der Abruf ohne lesbare Antwort scheitert. Das ist ein anonymer Ersatz auf Seitenebene, den es vorher nicht gab. Der Öffnungsvorgang bleibt danach dauerhaft anonym und kehrt nicht zur Sitzung zurück. Der umgekehrte Weg, von anonym zu angemeldet, existiert nicht.

## 3. Grenzen des Hintergrundabrufs `media-range`

| Bereich | Grenze |
|---|---|
| Ziele | Nur `http` und `https`, höchstens 8192 Zeichen, keine Zugangsdaten in der Adresse. Eine https-Seite kann keine http-Adresse anfragen. |
| Eigenes Netz | Lokale Namen und private IP-Adressen gesperrt. Ausnahme wie bisher: Die Seite liegt selbst auf genau diesem Host. |
| Weiterleitungen | Erster Abruf folgt ihnen. Ziele im eigenen Netz sperrt eine Browserregel vor dem Senden. Eine Weiterleitung von https auf http wird verworfen, der http-Schritt selbst ist dann aber schon gesendet. Folgebereiche einer Datei gehen nur an die festgelegte Endadresse und folgen keiner Weiterleitung. |
| Anmeldedaten | Immer `credentials: 'omit'`. Eine Browserregel entfernt zusätzlich Cookie und Authorization. Hinaus geht höchstens die Origin der Seite als Referer, bei `no-referrer` keiner. |
| Datenmenge | Je Bereich höchstens 2 MiB. HLS-Liste oder ganzes Stück höchstens 24 MiB, sonst verworfen. Ignoriert der Server den Bereich, höchstens 4096 Bytes. Zeitgrenze 15 s, bei ganzen Stücken 30 s. |
| Antwort | Status, Endadresse, sechs feste Kopfzeilen und die Bytes, nur an Kadris abgeschottetes Skript. Die Seite erhält sie nicht. |
| Berechtigungen | Keine neue Berechtigung. Genutzt wird das vorhandene Hostrecht `<all_urls>`. Absender muss Kadris Skript in einem aktiven Dokument eines Tabs sein. |
| Schlüssel | HLS-Schlüssel werden nie über den Hintergrund geholt. |

**Offene Punkte**
- Ein öffentlicher Name, der im DNS auf eine private IP-Adresse zeigt, wird nicht erkannt. Das gilt wie bisher für alle Hintergrundabrufe.
- Es gibt keine Gesamtmenge je Film, nur Grenzen je Abruf.
- Die Bindung an das Öffnen des Players liegt im Inhaltsskript. Der Hintergrund prüft Absender und Auftrag, nicht den Fingertipp.

## 4. Übergabe an die Seite beim Schließen (1.12.20)

**Anlass:** Rückmeldung vom Gerät. Nach dem Schließen stand das Video der Seite an der Stelle, an der der Player geöffnet wurde. H2 (b) verbot jeden Sprung und Start an einem Element mit Netzadresse, auch bei nachgewiesenen Dateien.

**Neue, enge Ausnahme (`origProvenFile`, src/260):** Kadri stellt das Element der Seite nur dann auf die Stelle im Player und lässt es laufen, wenn alles zugleich gilt:
- Kadri hat die ersten Bytes genau dieser Adresse selbst gelesen und als MP4 oder WebM erkannt. Endung, Content-Type und Angaben der Seite zählen nicht.
- Kein Videoelement des Dokuments hat etwas anderes geladen als seine eigene Quelle.
- Dauer endlich, gleiche Länge wie im Player, Stelle laut Browser erreichbar.
- Element, Dokument und Quelle sind unverändert (`origStartGuard`, bei jeder Abfrage neu geprüft).

Das ist strenger als „Spulen frei“ im Direktmodus, dort fehlt die eigene Leseprobe. In allen anderen Fällen, auch bei nativem HLS, bleibt das Element unberührt. Kadri merkt sich dann die Stelle im Speicher des Dokuments und macht beim nächsten Öffnen dort weiter.

**Restrisiko:** dieselbe Klasse wie in Abschnitt 1. Ein Server müsste Kadri unter derselben Adresse eine passende MP4 zeigen, dem Element aber eine HLS-Liste, deren Stücke alle unter genau dieser Adresse liegen. Liegt ein Stück woanders, unterbleibt der Sprung (Test `twoface`). Diese Ausnahme gehört zur offenen H2-Frage und ist **nicht freigegeben**.

**Seitenbild beim Öffnen:** Bis der eigene Player bereit ist, zeigt Kadri bei nicht spiegelbaren Quellen das laufende Element der Seite. Kadri startet und verstellt es dabei nicht, es entstehen keine zusätzlichen Abrufe des Elements.

**Hintergrundleser:** Die Typprobe über den Hintergrund liest 64 KiB statt 4 KiB, und ihre Antwort dient als erster Bereich des Lesers. Damit entfällt ein Abruf. Ihre Verwendung ist auf denselben Öffnungsvorgang, einmal und zehn Sekunden begrenzt. Alle Grenzen aus Abschnitt 3 gelten unverändert.

## 5. Beleg „lädt genau eine Datei“ und Vorschaubilder (1.12.21)

**Beleg:** Bis 1.12.20 war jede fremde Adresse mit Auslöser `video` ein Veto. Der Browser meldet so aber auch Startbilder (`poster`) und Vorschauclips. Folge: Spulsperre im Direktmodus und keine Rückgabe der Stelle beim Schließen, obwohl kein HLS im Spiel war. Kein Veto sind jetzt nur:

| Abruf | Bedingung |
|---|---|
| Startbild | steht genau so als `poster` an einem Videoelement und endet nicht wie eine Liste oder ein Medienstück |
| Quelle eines anderen Videoelements | wie bisher, jetzt auch in offenen Shadow-Bereichen |
| Tonelement | Auslöser `audio`; das Element der Seite ist immer ein Videoelement |
| früherer Abruf | zuletzt begonnen vor dem ersten `loadstart` dieser Quelle; ist der Zeitpunkt unbekannt, bleibt das Veto |

Unterlisten und Stücke eines HLS-Videos beginnen erst nach `loadstart` und bleiben ein Veto. Gegenproben: natives und getarntes HLS mit Startbild und Clip (`test_player_touch_ext.py`), Stück oder Liste als Startbild ausgegeben (`h2b_native_decision_check.js`, Teil F). Ein einzelner Clip in einem losgelösten Element, der erst nach dem Bild des Films startet, sperrt seit 1.12.23 nicht mehr (Abschnitt 6, Reihenfolge). Startet er früher oder sind es mehrere, bleibt die Bedienung begrenzt.

**Restrisiko:** Eine Seite kann ein HLS-Stück ohne Medienendung zugleich als Startbild eintragen und den Beleg damit täuschen. Sie könnte ihr eigenes Element allerdings auch selbst verstellen. Der Beleg gehört zur offenen H2-Frage und ist **nicht freigegeben**.

**Vorschaubilder (`Mp4Peek`):** Beim Spulen liest Kadri je Stelle ein Schlüsselbild (höchstens 2 MiB) über den laufenden MP4-/WebM-Leser: dieselbe festgelegte Endadresse, dieselbe Betriebsart, dieselbe Prüfung jeder Antwort. Keine neue Adresse, keine Anmeldung zusätzlich, kein natives Laden. Der Leser endet mit dem Player. Im Direktmodus lädt Kadri kein zweites Video; dort springt das große Bild mit, bei begrenzter Bedienung nur im geladenen Teil.

## 6. Beleg bei Weiterleitungen (1.12.23)

Eine zweite Adresse ist kein Veto, wenn einer dieser Belege vorliegt (`src/040` `elemRedirected`):

| Beleg | Bedingung |
|---|---|
| Reihenfolge | Bildmaße der Quelle waren bekannt, bevor die erste fremde Adresse begann. Eine HLS-Liste allein ergibt kein Bild. Je Quelle ist nur ein Ziel (Origin und Pfad) erlaubt, auch bei früheren Quellen der Seite |
| Ziel gesehen | Kadris anonymer Abruf der Quelle wurde zur selben Origin und zum selben Pfad geleitet, ein Bild ist da und es gibt insgesamt genau eine fremde Adresse |

Fehlt eine Zeitangabe, bleibt die Bedienung begrenzt. Gegenproben bleiben begrenzt: HLS, getarntes HLS, weitergeleitetes HLS und HLS mit Bereichen einer einzigen Datei, auch hinter einer Weiterleitung. Kadri sendet dafür nichts zusätzlich und nutzt keine Anmeldung.

**Restrisiko:** Eine Liste mit eingebettetem erstem Stück (`data:`) hätte ein Bild ohne fremden Abruf. Danach fiele sie erst mit der zweiten fremden Adresse auf. Der Beleg gehört zur offenen H2-Frage und ist **nicht freigegeben**.

## 7. Vorschau beim Spiegeln und Öffnen vor dem ersten Laden (1.12.26)

- **Gespiegeltes Video:** Beim Ziehen springt das Element der Seite nur, wenn `origDriveOk` gilt (Daten aus dem Datenstrom der Seite). Die kleine Vorschau ist eine Kopie des Bildes, Kadri lädt nichts. Sonst bleibt es bei der Zeit.
- **Facebook/Instagram mit einzelner Datei:** jetzt Direktmodus statt nur ansehen, ausschließlich bei `origFullDrive()`. Damit gilt die geduldete, **nicht freigegebene** H2-Abschwächung auch dort, wo bisher trotz lesbarer Datei nur gespiegelt wurde. Ohne Lesefreigabe war das schon seit 1.12.19 so.
- **Quelle vor dem ersten Laden:** `loadingOwn` nimmt nur die Adresse, die am Element selbst steht und gerade geladen wird. Fehler, `NETWORK_NO_SOURCE`, Quellwechsel und `srcObject` schließen sie aus. Kadri liest sie über dieselben geprüften Wege, anonym außerhalb der eigenen Origin.
- **HLS:** Das Seitenvideo läuft weiter, bis Kadri die Liste gelesen hat. Kadri startet oder verstellt es dabei nicht.

## 8. Vorschaubilder und Helfer-Downloads (1.12.27)

- **Einzelbilder aus Streams:** Jeder Abruf geht durch `hlsRequest` mit der Sitzungsentscheidung des Öffnungsvorgangs und wird je Adresse
  neu geprüft (`playbackAllowed`, gleiche Quelle, gleicher Player). Nur anonyme Teilbereiche im Hintergrundleser. Verschlüsselte Listen,
  verschlüsselte Pakete und Live-Listen werden hier nicht gelesen. Kein Schlüsselabruf.
- **Einzelbilder aus Dateien:** derselbe Leser wie der Film (`Mp4Ctl`), dieselben Grenzen, eigener Abbruch je Bild.
- **Gespiegeltes Facebook-/Instagram-Video:** Kadri liest anonym nur Inhaltsverzeichnis und einzelne Bilder der fertigen Datei, wenn sie
  dieselbe Video-Kennung trägt wie die laufenden Stücke. Weicht die Länge ab, wird sie verworfen. Kein natives Laden, die
  H2-Sperre bleibt unverändert.
- **Zusätzliche Abrufe:** Das Raster im Hintergrund ist neu. Es liest nur aus der Quelle, die gerade spielt, höchstens 4 MB je Video
  und nicht im Datensparmodus. Bei gespiegelten Facebook-/Instagram-Videos ist die Quelle die fertige Datei desselben Videos.
- **Bild und Zeit:** Direkt nach einem Sprung wird ein Bild nur gemerkt, wenn der Browser genau diese Stelle meldet oder der Sprung
  mindestens 250 ms her ist.
- **Helfer-Download von Facebook/Instagram:** Der Beleg ist die Video-Kennung in den Stücken, die in genau dieses Element geladen werden.
  Bei schwachem Beleg muss zusätzlich die Länge passen, bei Widerspruch gibt es kein Angebot. Weiterhin ohne Cookies.
- **Fenster mit leerem Startdokument:** Die Herkunft kommt vom Browser, nie aus der Seite, und gilt nur für Helfer-Downloads und anonyme
  Leseabrufe, nie für eine Sitzung.

Offen und **nicht freigegeben** bleibt die H2-Abschwächung (Abschnitte 5 bis 7).

## 9. Speichern im Browser (1.12.28)

- **Keine neuen Rechte, kein neuer Netzweg.** Genutzt werden `media-range` und, bei Servern ohne Teilbereiche, `browser-download` ausdrücklich
  mit `anonymous: true`. Netzschutz, Schutz privater Adressen und Prüfung jeder Endadresse gelten unverändert. Nie Cookies, auch nicht auf der eigenen Site.
- **Nur nach einem Tipp.** Die automatische Fortsetzung gehört zu einem Helfer-Download, den der Nutzer selbst gestartet hat. Ein vorgefundener
  Auftrag löst sie nicht aus.
- **Keine Umgehung.** Kadri ruft als Browser ab, der es ist. (Die Helfer-App schickt seit dem Anfragekontext Browser-Kennung und Seitenherkunft mit, siehe Abschnitt 11.) Lehnt er auch den Browser ohne Anmeldung ab, wird nichts gespeichert.
  Bei 429 und 451 geht es nicht im Browser weiter. Verschlüsselte Medien werden nicht entschlüsselt.
- **Referer:** Origin der Seite. Lehnt der Server das ab, genau ein Versuch ganz ohne Referer, nie mit einem anderen.
- **Die Seite erfährt nichts.** Die Daten bleiben in Kadris Bereich, der Verweis zum Speichern steht nie im Dokument.
- **Weniger Rückfragen nach Cookies:** Variante C der Diagnose entfällt, sobald ein Abruf ohne Cookies gelingt.

## 10. Gemerkte Server und bleibende Anzeige (1.12.29)

- **Was gespeichert wird:** je Server eine auf 24 Hex-Zeichen gekürzte SHA-256-Prüfsumme aus Zufallswert und registrierbarer Domain sowie die Zeit, höchstens 40 Einträge,
  14 Tage gültig, im Speicher der Erweiterung. Webseiten können ihn nicht lesen. Der Zufallswert liegt daneben: Wer den Speicher der Erweiterung hat, kann
  vermutete Domains nachprüfen. Es ist eine Sparsamkeit, keine Verschlüsselung.
- **Privates Fenster:** Es wird nichts dauerhaft gespeichert, der Eintrag gilt nur im Dokument. Ist der Zustand nicht feststellbar, gilt das Fenster als privat.
- **Wann gemerkt wird:** nur wenn die App 401/403 bekam und derselbe Abruf im Browser ohne Cookies gelang. Eine Seite kann damit höchstens erreichen,
  dass für ihren Server der Browser statt der App benutzt wird; Rechte, Cookies oder Ziele ändern sich nicht.
- **Erweiterungsmenü:** Die Nachricht `kadri-save` nimmt nur die Erweiterung selbst an, nur im Hauptfenster. Sie liefert Stand, Titel und Kennung des
  Auftrags, keine Adresse, und kann nur abbrechen.
- **Kennungen erledigter App-Aufträge** (höchstens 20, ohne Adresse) liegen im selben Speicher, damit das Menü sie nicht als Fehler führt.
- **Unverändert:** Netzwege, Rechte im Manifest, anonyme Abrufe, Vollständigkeitsprüfung und die Helfer-App.

## 11. Spulen ohne Mitspringen, weitere Versuche der Helfer-App (1.12.30)

- **Direktmodus, Vorschaubild:** Kadri liest anonym nur Inhaltsverzeichnis und einzelne Schlüsselbilder der Datei, die das Element nachweislich lädt
  (`elemLoadsOneFile`), über den geprüften Hintergrundleser. Hat der Server Kadri schon abgewiesen, fragt es nicht erneut. Bilder einer früheren Quelle werden
  verworfen (`sideSrc`). Weniger Sprünge am Element der Seite bedeuten weniger native Folgeabrufe. Die H2-Abschwächung bleibt **nicht freigegeben**.
- **Berichtigung:** Die App weist sich beim ersten Abruf mit der Browser-Kennung und der Herkunft der Seite aus (Anfragekontext), nicht als eigene App.
- **Weitere Versuche der App:** nur nach HTTP 403 auf den ersten Abruf einer MP4, höchstens drei, jeder einmal, ohne Pause. Nie Cookies, Anmeldung,
  `Sec-*`, `Origin` oder ein nachgebildeter TLS-Fingerabdruck. Bei 401, 404, 410, 429 und Serverfehlern gibt es keine weiteren. Bisher galt: nach 403 nie wieder.
- **HTTP/2** nur in diesen Versuchen, ohne Bündelung über Hostnamen; Adress-, DNS-, Gegenstellen-, Weiterleitungs- und Größenprüfung unverändert.
- **Merkzettel:** zweites Merkmal je Server für Apps mit diesen Versuchen, ebenfalls nur als gesalzene Prüfsumme.
- **Status der App:** zusätzlich nur eine Fähigkeit und die Antwortcodes je Versuch. Keine Adresse, kein Servertext.

## 12. Browser-Download als Datei, Endadresse, Netzschicht von Android (1.12.31)

- **Browser-Download (`fileLoad` in `chrome/background.js`):** nur für ein Inhaltsskript in einem aktiven Dokument dieses Tabs und nur nach einem Tipp in Kadri.
  Die Sitzungsregel trifft allein die Adresszeile dieses Tabs mit genau dieser Adresse und wird spätestens nach 40 s entfernt. Andere Abrufe der Seite und
  dieselbe Adresse in anderen Tabs bleiben unberührt.
  - Adresse: dieselbe Zielprüfung wie bei allen Abrufen des Hintergrunds, keine Zugangsdaten, von HTTPS nie auf HTTP, von öffentlichen Seiten nicht ins eigene Netz.
  - Ohne Anmeldung: `Cookie` und `Authorization` werden entfernt, `Set-Cookie` der Antwort verworfen. Referer höchstens die Herkunft der Seite.
  - Keine Weiterleitung: `Location` und `Refresh` werden entfernt. Geladen wird nur die vorher anonym ermittelte und erneut geprüfte Endadresse.
  - Dateiname: nur Titel und `.mp4`/`.webm`, ohne Pfad, Steuer- und Richtungszeichen. Vorher müssen die ersten Bytes MP4 oder WebM sein.
  - Die Seite erfährt weder Adresse noch Ergebnis.
  - **Restpunkt:** Hat der Nutzer sich bei diesem Server früher über das Anmeldefenster des Browsers (HTTP-Anmeldung) angemeldet, kann der Browser diese Angaben
    selbst ergänzen; das lässt sich aus einer Erweiterung nicht abschalten. Setzt der Browser einen Download später selbst fort, gilt die Regel nicht mehr.
- **Endadresse für die App:** Kadri gibt ihr nach einer Abweisung (401/403) genau einmal die anonym ermittelte Endadresse. Sie wird vorher wie jede
  Medienadresse geprüft und von der App noch einmal. Gemerkt wird nur ein drittes Merkmal je Site als gesalzene Prüfsumme, im privaten Fenster nichts.
- **Netzschicht von Android:** nur in der App, nur nach 403, nur HTTPS, nie über einen eingetragenen Proxy. Restrisiko N7 in `NETWORK-SECURITY-C1.md`
  (Namenswechsel zwischen Prüfung und Verbindungsaufbau; ohne gültiges Zertifikat geht keine Anfrage hinaus).
- **Vorschau:** nur Darstellung, keine neuen Abrufe. Die H2-Abschwächung bleibt **nicht freigegeben**.

## 13. DASH-Download eng geöffnet, zweiter Leser für Vorschaubilder (1.12.32)

- **Entscheidung:** Der Product Owner hat die Sperre P0-A für DASH-Downloads ausdrücklich eng geöffnet. Das weicht vom Sanierungsplan ab, der eine
  unabhängige Abnahme vor jeder Zulassung vorsieht (`P0-SANIERUNGSPLAN-SOL.md`, P0-A und P0-C). Eine solche Abnahme gibt es **nicht**; es bleibt ein Teststand.
- **Zulassung nur mit** `dash-segments` **und** `element-buffer`: Länge ± 0,5 s, mindestens drei Pufferkanten an den Stückgrenzen dieses
  Manifests (daneben keine, ab fünf passenden höchstens eine je fünf), exakte Stückfolge in der aktuellen Medienepoche, ein laufendes Video, ein passendes Manifest, kein Schutzhinweis.
- **Letzte Prüfung beim Absenden:** `channel/channel-session.js` fragt vor jedem `dashplan` und `dashstart` das auslösende Dokument, auch nach einem neuen
  Verbindungsaufbau. Nein, Fehler und Zeitüberschreitung (3 s) sperren. Kein automatisches Neuplanen.
- **Nie an die App:** Cookies, `Authorization`, Sitzungsdaten. Der Helfer prüft Manifest, Fingerabdruck und Schutz weiterhin selbst.
- **Restrisiko:** Gleiche Länge und gleiche Stückgrenzen bei verschiedenem Inhalt sind nicht unterscheidbar. Eine Seite kann das absichtlich
  herbeiführen; gespeichert würde dann ein anderer Stream derselben Seite. Dagegen steht nur die Rückfrage mit Titel, Länge und Qualität.
- **Zweiter Leser für Vorschaubilder** (`src/230-player-vorschau.js`): nur Adressen, die dieses Videoelement oder dieselbe Medienkennung nennt, immer anonym
  (auch auf angemeldeten Seiten), mit derselben Zielprüfung und denselben Größengrenzen wie der Film. Schreibt nichts auf das Gerät.
- Unverändert: keine Codeeinspeisung in Seiten oder Worker, keine neuen Berechtigungen, keine Umgehung von Schutz. Die H2-Abschwächung bleibt
  **nicht freigegeben**.

## 14. Vorschaubilder über den Dekodierer des Browsers (1.12.33)

- **Keine neue Quelle:** dieselben Adressen, dieselben Prüfungen, weiter anonym bzw. im selben Modus wie der Film. Geändert ist nur, wer das gelesene
  Bild dekodiert und wann ein kleiner Grundstock geholt wird (bis zu 28 Bilder, zusammen etwa 1 MB, nicht bei Datensparen).
- **WebCodecs läuft im Inhaltsskript.** Die Seite sieht weder Bytes noch Bilder. An den Dekodierer gehen nur Schlüsselbilder, die der Leser vorher
  geprüft hat (Lage, Größe bis 2 MB, Codec). Er ist auf H.264 und VP9 beschränkt und wird 8 s nach dem Spulen geschlossen.
- **Nie ein fremdes Bild:** Jedes Bild wird an seiner eigenen Zeitmarke erkannt, sein Seitenverhältnis muss zum Film passen. Sonst übernimmt das Element.
- **Diagnosezeile „DASH-Puffer“:** nur Zahlen, wird allein von der Diagnose aufgerufen (`dash_proof_check.js` prüft das). Die Zulassung für
  DASH-Downloads ist unverändert.
- Unverändert: keine neuen Berechtigungen, keine Codeeinspeisung. Die H2-Abschwächung bleibt **nicht freigegeben**.

## 15. Bildvergleich als DASH-Beleg und Zwischenbilder (1.12.34)

- **Geänderte Zulassung, vom Nutzer entschieden:** Schreibt eine Seite ihre Stückadressen um, darf statt der Adressfolge der Vergleich der Bilder belegen, dass
  das Manifest zu diesem Video gehört. Länge, Pufferkanten, ein Video, ein Manifest, kein Schutz und die Rückfrage gelten weiter. Fehlt eines, bleibt es gesperrt.
- **Neue Abrufe:** wenige Stücke der kleinsten Stufe (höchstens 10 Stücke und 16 MB) und danach einzelne Stücke für die Vorschau. Immer ohne Cookies und
  `Authorization`, mit derselben Zielprüfung wie jede Medienadresse. Ziele stammen nur aus dem gelesenen Manifest, nie aus Ähnlichkeit mit Abrufen der Seite.
  Lehnt der Server ab, folgen höchstens wenige Versuche. Umgeschriebene Adressen der Seite benutzt Kadri nie.
- **Bilder bleiben im Fenster:** Gemerkt werden bis zu 48 Graubilder mit 64×36 Punkten, im Speicher des Inhaltsskripts. Die Seite, die App und die Diagnose
  bekommen sie nicht; die Diagnose nennt nur Zahlen.
- **DRM:** Mit `mediaKeys` am Element oder `ContentProtection` im Manifest wird nichts gemerkt und nichts gelesen. Schwarze Bilder zählen nie als Treffer.
- **Das Restrisiko aus Abschnitt 13 sinkt auf diesem Weg:** Gleiche Länge und gleiches Raster genügen dort nicht mehr. Es bleibt: zwei Fassungen desselben Films, die nur an
  ungesehenen Stellen verschieden sind, etwa eine gekürzte Szene mit gleich langem Ersatz. Dagegen steht nur die Rückfrage.
- **Dekodierer:** Er bekommt jetzt auch Zwischenbilder, höchstens acht zugleich in der Warteschlange, mit Zeitgrenze. Die Stücke prüft vorher der eigene Leser
  (Lage, Größe bis 4 MB, Codec, keine verschlüsselten Blöcke).
- **Mehrere Server im Manifest (1.12.35):** Der Bildvergleich gilt jetzt auch dort. Die Bedingungen sind dieselben. Verglichen wird genau eine vollständige
  Auswahl, die auch die Helfer-App annähme; nur sie geht in Vorschau und Download, die App bekommt sie ausdrücklich genannt. Den nächsten Server probiert Kadri nur,
  wenn der vorige gar kein Stück herausgibt, höchstens vier. Belege verschiedener Server werden nie zusammengezählt. Zeigt einer andere Bilder, bleibt es gesperrt.
  Die Grenzen je Video bleiben gleich (10 Stücke, 16 MB). Der Vergleich setzt nach erneutem Tippen fort und liest kein Stück doppelt.
- Unverändert: keine neuen Berechtigungen, keine Codeeinspeisung, keine Cookies an die App. Die H2-Abschwächung bleibt **nicht freigegeben**.

## 16. Manifesttext für die Helfer-App (1.12.36, App 1.0.24)

- **Neu an die App:** der Text des Manifests, das am Video belegt ist, über den bestehenden verschlüsselten Kanal zur gekoppelten App. Bisher ging nur seine Adresse dorthin.
  Cookies, `Authorization` und andere Kopfzeilen gehen weiterhin nie mit.
- **Herkunft des Textes:** Kadri nimmt genau den Text, aus dem es Abdruck und Stückadressen bildet. Er kann aus dem Abruf der Seite selbst stammen. War der Nutzer dort
  angemeldet, können darin persönliche Adressen mit Zugangsmerkmal stehen, wie schon bisher in der Adresse des Manifests. Die App hält den Text komprimiert im Arbeitsspeicher,
  höchstens bis zum Ende des Auftrags, und schreibt ihn in keine Datei, kein Journal, keinen Status. Diagnose und Popup nennen nur feste Wörter.
- **Keine Lockerung der Belege:** Angeboten wird unter denselben Bedingungen wie zuvor. Direkt vor jeder Nachricht mit Text oder Plan fragt der Hintergrund das Fenster, ob
  der Beleg noch gilt.
- **Der Text ist für die App nicht vertrauenswürdig:** Eine Seite könnte ihn fälschen, so wie sie jedes Manifest frei ausliefern kann. Deshalb gelten dieselben Prüfungen wie beim
  eigenen Abruf. Verbotene Ziele (eigenes oder privates Netz), Kopierschutz und Livestream bleiben gesperrt. Grenzen: 180 KB komprimiert, 4 MB entpackt, nie mehr im Speicher.
- **Was wegfällt:** Der zweite, unabhängige Abruf des Manifests durch die App. Er hat nie belegt, dass das Manifest zum Video gehört; das tun die Abruffolge oder der Bildvergleich
  in Kadri. Wo er dasselbe Manifest bringt, bleibt er bei Seiten mit unveränderten Adressen der erste Weg.
- **Weitere Anfrageformen nach 403:** je Manifest, Bild- und Tonspur einmal, dieselben Netzregeln, keine Cookies. Keine Umgehung einer Anmeldung: 401 löst nichts aus.
- Unverändert: keine neuen Berechtigungen, keine Codeeinspeisung. Die H2-Abschwächung bleibt **nicht freigegeben**.
