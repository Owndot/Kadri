# Kadri · H2-C – steuerbare MP4-Wiedergabe im Hauptplayer (Desktop-Chromium)

| | |
|---|---|
| Arbeitsbranch | `dev/h2c-controlled-mp4` – **nur lokal**. Für diesen Branch liegt keine Push-Freigabe vor. |
| Ausgangsstand | `ad25493` (Variante B, `fix/h2-native-media-throttle`, freigegeben gepusht). Vergleich außerdem mit `638ba06` (nativer MP4-Start). |
| Neue Commits | `b862405` wirkungslose angemeldete Typprobe entfernt · `98fc770` kontrollierte MP4-Wiedergabe (MediaSource) · `9e52d26` Browserprüfer · `a6a60b3` Prüferkorrektur (Einzelauswahl E4b) · dieser Bericht mit Nachweisen. Volle SHA in §11. |
| Umgebung | Linux, Chrome for Testing 158.0.8127.88 (spielt H.264/AAC über MediaSource; gemessen), eigenes Profil und eigener Netz-Namespace je Prüfer (nur Loopback), nur synthetische Hosts, Cookies und Medien. Produktnachweise am **Produktbau** (`dist/chrome`, geschlossenes Shadow-DOM). Testbau-Läufe (`dist/test`) und der Modelllauf mit geöffnetem Gate sind gekennzeichnet. |

**H2 bleibt offen bis zur unabhängigen Prüfung. Keine Selbstfreigabe.**

Die Schutzgrenze aus Variante B bleibt: Kadri gibt seinem Element nie eine Netzadresse. Es gibt keine erweiterten Sitzungsrechte und keinen neuen privilegierten Abrufweg. P0-A, P0-B, H1 (mit allen 34 Mandantengrenzen) und H3 bleiben wirksam. Unverändert sind Berechtigungen, Helper, Wire-Protokoll, Signierung, Userscript-Verhalten und die produktive DASH-Sperre; Gates 2–4 bleiben zu. `chrome/background.js` ist **byte-gleich** mit `ad25493`. Es gab keinen Push, keinen PR, keinen Merge und kein Release.

Lesart: **PASS/FAIL** = Ergebnis eines hier gelaufenen Prüfers (Datei unter `h2c-controlled-mp4/ergebnisse/`). **INVALID** = Vorbedingung nicht erreicht, nichts gemessen. **MEAS** = Messgröße ohne Urteil.

## 0. Ergebnis in Kürze

| | `638ba06` | `ad25493` (Variante B) | **neuer Stand** |
|---|---|---|---|
| MP4 im eigenen Player über den echten Kadri-Knopf | ja, **nativ mit Netzadresse** | nein (Spiegel ohne Steuerung bzw. Hinweis) | **ja, über MediaSource (`blob:`)**: Bild, Ton, Pause, Weiter, ±10 s, Sprung an ungepufferte Stelle, Schließen, Wiederöffnen |
| Hauptplayer-Prüfer (Produktbau, 19 Prüfungen) | 0/19 (Netzadresse am Element) | 11/19 | **19/19** |
| Von Kadri ausgelöste native Abrufe (N1–N8) | rot (N6 1 Variante, N7 4 Stücke) | 0 | **0** (15/15, Kontrolle ohne Kadri-Aktion PASS) |
| Fehlerfälle ohne ungeschützten Rückfall | – | – | **39/39** (HLS/MPD statt MP4, Wechsel, fehlerhafte Teilantwort, ignorierte Range, Abbruch, Grenze, Wiederöffnen, Navigation, Spulen, stockende Quelle) |
| H.264/AAC und VP9/Opus Bild-Ton-Gleichlauf (Testbau) | – | – | **6/6**, Abweichung zur nativen Wiedergabe ≤ 18,6 ms (Grenze 45 ms) |
| Angemeldete Kadri-Typproben bei ausgeschlossenem MP4-Pfad | 1 je Tipp | 1 je Tipp | **0** (Server gezählt; Positivkontrolle an `ad25493` und per Gegenmutation) |
| H1-Oberfläche: Downloadvertrag · Cookie-Kontext · Weiterleitungen | messbar | 1 + INVALID 7 · 125 + INVALID 2 · 5 + INVALID 6 | **19/19 · 130/130 · 15/15** (Ablehnung und erlaubter Kontrollfall) |
| Gegenmutationen | – | – | **14/14 erkannt** (§8; historische Läufe mit Lücken erhalten) |

## 1. Umsetzung

### 1.1 Weg

`src/127-player-mp4.js` (Klasse `Mp4Ctl`) spielt eine als Datei belegte MP4 im Hauptplayer der Erweiterung ab. Der Weg:

1. Die eigene Typprobe belegt „Datei“.
2. Der Controller liest die Datei in **Teilbereichen** im Seitenkontext (`fetch`, Range). Es läuft höchstens ein Abruf gleichzeitig, ohne Hintergrund und ohne Erweiterungsrechte.
3. Er prüft die Struktur und übergibt nur geprüfte Fragmente an eine eigene MediaSource.
4. Das Element erhält ausschließlich deren `blob:`-Adresse. Diese wird beim Öffnen der MediaSource sofort widerrufen.

Eingebunden in `src/170` (`startCtl`/`ctlStop`, je Ladeschritt genau ein Controller). Ablehnung → nächste Quelle bzw. Spiegelung wie Variante B, **nie** nativer Start.

- **Progressiv**: Index vorn oder hinten. Kadri baut Init-Segment, `moof` und `mdat`-Kopf selbst aus dem einmal gelesenen Index. Aus der Datei stammen nur Probendaten an geprüften Stellen.
- **Fragmentiert**: `sidx`, `mfra` oder ein begrenzter Suchlauf. Jedes `moof`/`mdat` wird vollständig gegen die Struktur geprüft und dann durchgereicht.
- **Codecs**: H.264 (`avc1`/`avc3`), VP9, AV1; AAC und Opus. Jede Kombination wird vorher mit `MediaSource.isTypeSupported` geprüft.

### 1.2 Sicherheitsgrenzen (Auftrag 1–3)

| Grenze | Umsetzung | Beleg |
|---|---|---|
| Keine Netzadresse am Element, kein nativer Rückfall | Fehler, Abbruch, Zeitüberschreitung, falsches Format und Codec führen zu `onFail` → nächste Quelle/Spiegel. `blob:` ist sofort widerrufen; `st.cur` bleibt die Netzadresse (Downloadziel und Identität unverändert). | Hauptprüfer 19/19 (Invariante je Fall), Schutz 39/39, `h2b_native_decision_check` 34/34, Mutation M2, M9 |
| Teilantworten | 206, `Content-Range` genau wie angefragt, gleiche Gesamtgröße, passende Länge, dieselbe Endadresse (nach dem ersten Abruf festgehalten, danach `redirect: 'error'`), gleicher Typ, gleiche Validatoren (ETag, Last-Modified). Gleiches Origin mit starkem ETag: `If-Range`. | E2, E2b, E3; Modell 86/86; Mutation M3, M4 |
| Ignorierte Range | 200 auf den ersten Abruf → Körper sofort verworfen, Kadri liest 0 Bytes. Meldet schon die eigene Typprobe 200, folgt **kein** Controllerabruf. | E4, E4b; Mutation M5, M14 |
| Fehlende Validatoren | Siehe §1.3. | E2b PASS, E2c MEAS |
| Ressourcen | Bereich ≤ 2 MiB, Kopf 64 KiB, `moov` ≤ 16 MiB, ≤ 1 Mio. Proben, Probe ≤ 4 MiB, Fragment ≤ 16 MiB, ≤ 50 000 Boxen, ≤ 16 Spuren, Puffer 24 s voraus / 12 s zurück, 15 s je Abruf, 2 Wiederholungen je Bereich und 8 insgesamt (nur vorübergehende Fehler). *Seit 1.12.41 gibt der Player mehr vor (bis 120 s / 45 s, höchstens 48 MB / 16 MB) und sitzt Netzaussetzer aus, siehe PLAYER-MEDIA-OPEN-ARCHITECTURE, dreiundzwanzigste Rückmeldung.* | E5, E6; Mutation M7, M11 |
| HLS-Listen, MPDs, Unvollständiges | Inhaltserkennung vor jeder Übergabe; HLS/MPD → Ablehnung und dokumentweite Typnotiz. | E1, E1b; Mutation M8 |
| Abbruch veralteter Arbeit | Epoche plus `AbortController`: Spulen, Schließen, Quellenwechsel und Navigation beenden laufende Abrufe sofort, verwerfen Anhänge und geben Puffer frei. | E7–E11; Mutation M6, M12 |
| Sitzung | Gleiches Origin: `credentials: 'same-origin'`, also derselbe schon zulässige Sitzungspfad wie die eigene Probe. Fremde Origins: anonym (`omit`) und nur mit CORS und lesbarem `Content-Range`. Ein Fehlschlag ändert weder Rechte noch Sitzungsmodus. | L1, L2, X1, X2, B2; Mutation M10 |

### 1.3 Garantie ohne Validatoren

Ohne ETag und Last-Modified bindet der Controller jede Antwort an dieselbe Endadresse, Gesamtgröße und denselben Typ:

- **Andere Größe:** wird vor dem Lesen des Körpers erkannt (E2b PASS).
- **Gleich große, ausgetauschte Datei:** ist protokollseitig nicht erkennbar. Weil Kadri Container und Fragmentköpfe aus dem einmal geprüften Index selbst erzeugt, kann sie nur **falsche Probendaten an geprüften Stellen** liefern. Das führt zu einem Dekoderfehler und damit zur Ablehnung. Gemessen in E2c: „MediaSource lehnt die Daten ab“, danach Spiegel.
- **Nie möglich:** ein anderer Container, eine Liste oder ein Netzverweis gelangt an den Player.

Restrisiko: Bis zum Dekoderfehler können wenige Bilder aus der falschen Datei zu sehen sein.

### 1.4 Oberfläche (ehrliche Einschränkungen)

Abgelehnte Quellen zeigen den Grund. Beispiele:

- „MP4 nicht kontrolliert abspielbar – Server liefert keine Teilbereiche (Range ignoriert)“
- „Gespiegelt – Kadri steuert dieses Seitenvideo nicht – MP4: …“
- „Dieses Video lässt sich hier nicht im eigenen Player zeigen – Teilbereichsangabe nicht lesbar (Content-Range ohne CORS-Freigabe)“
- „… – fremde Quelle ohne Freigabe: weder lesbar noch spiegelbar“

Die Diagnose (voll und anonym) nennt Zustand, Weg, Codecs und Zählwerte, nie Adressen. Englische Texte gibt es für die Rahmensätze; die Einzelgründe sind deutsch (§10).

### 1.5 Wirkungslose angemeldete Typprobe (Auftrag 4, Commit `b862405`)

In der Erweiterung konnte der Dateibeleg der angemeldeten Probe seit Variante B keine Aktion mehr tragen. Seit H2-C spielt der kontrollierte Pfad nur gleiches Origin mit der Sitzung der eigenen Probe oder fremde Quellen anonym. Die angemeldete Probe hat daher keinen Zweck mehr: `authProbeUseful()` ist in der Erweiterung falsch, im Userscript unverändert wahr.

- **Ergebnis:** null angemeldete Kadri-Proben. Das Budget bleibt unberührt, der Verzicht steht in der Diagnose.
- **Unverändert:** echter Tipp, Einmalbeleg, Drossel und Hintergrundcode (byte-gleich).
- **Serverzähler L1** (fremde Login-MP4): neu 0 Cookie-Abrufe und 0 Hintergrundabrufe. An `ad25493` derselbe Fall: 1 Hintergrundabruf mit Cookie (Positivkontrolle, Pfad erreichbar). Gegenmutation M1 (Gate wieder offen) wird von L1 erkannt.
- **Modelllauf mit geöffnetem Gate** (gekennzeichnet, nicht Produkt; `ergebnisse/modelllauf-gate-offen/`): `test_h1_trusted_tap_ext`, `test_p0a_auth_dnr/nogo/prod/type_probe_ext` und `test_p0b_m9_header_lifetime_ext` (27/27) haben **dieselben FAIL/INVALID-Listen wie `ad25493`**. Zwei frühere FAILs bestehen jetzt (iframe-Relais-Positivkontrolle, eingebettete CORS-MP4 dekodiert), weil der kontrollierte Pfad dort spielt. Damit wirken echter Tipp, Einmalbudget und Drossel als Mechanismus unverändert. Drossel zusätzlich: `h2n_throttle_store` 41/41, `h2_probe_throttle` 27/27, Audit-`drossel.js` „zugelassen: false“.

## 2. Hauptplayer: Vergleich `638ba06` · `ad25493` · neu (Produktbau)

`test_h2c_mp4_ext.py` bedient alles über den echten Kadri-Knopf und echte Mausklicks.

- **Fälle:**
  - A1–A3: VP9/Opus, Index vorn, hinten, fragmentiert.
  - B1–B3: H.264 High mit B-Frames + AAC, ebenso.
  - G1: groß, 1280×720, 120 s, 45,6 MB.
  - X1: fremd mit CORS, aber `Content-Range` nicht freigegeben.
  - X2: fremd ohne CORS.
- **Sprung:** „ungepuffert“ ist ein Klick auf die Zeitleiste hinter das Puffer-Ende; gemessen wird bis zur Wiedergabe an der tatsächlich angesteuerten Stelle. Bewertet wird nur Kadris Element, nicht die weiterlaufende Seite.
- **Netz:** je Rolle getrennt gezählt (Element, eigene Probe, Controllerbereiche); erstes Öffnen und Wiederöffnen getrennt.

| Fall | `638ba06` | `ad25493` | neu: Klasse | Start s | Sprung ungepuffert ms | Puffer s | Kadri-Abrufe · gelesen / Datei |
|---|---|---|---|---|---|---|---|
| A1 | nativ | Spiegel | MediaSource | 0,85 | 218 | 40 | 23 · 592 KB / 548 KB |
| A2 | nativ | Hinweis | MediaSource | 0,77 | 227 | 40 | 27 · 665 KB / 548 KB |
| A3 | nativ | Spiegel | MediaSource | 0,81 | 205 | 40 | 25 · 610 KB / 545 KB |
| B1 | nativ | Spiegel | MediaSource | 0,79 | 212 | 40 | 22 · 1,04 MB / 1,01 MB |
| B2 | nativ | Hinweis | MediaSource | 0,78 | 224 | 38 | 26 · 1,12 MB / 1,01 MB |
| B3 | nativ | Hinweis | MediaSource | 0,75 | 344 | 12 | 33 · 0,95 MB / 1,00 MB |
| G1 | nativ | Spiegel | MediaSource | 0,79 | 404 | 11 | 31 · 18,5 MB / 45,6 MB |
| X1 | nativ | Hinweis | Hinweis mit Grund | – | – | – | Probe 4 KiB + 1 Bereich 64 KiB |
| X2 | nativ | Hinweis | Hinweis mit Grund | – | – | – | Probe 4 KiB |

Vergleichswerte `638ba06` (nativ): Start 0,72–0,81 s, Sprung 176–352 ms, Puffer ≈ 40 s. Das native Element teilt sich den Mediencache mit dem Seitenelement, daher keine eigenen Abrufe messbar.

- **Start und Spulen:** vergleichbar. Start 0,75–0,85 s gegenüber 0,72–0,81 s. Sprung an eine ungepufferte Stelle 205–404 ms gegenüber 176–352 ms; fragmentiert (B3) und groß (G1) liegen am oberen Rand, weil zuerst der Index bzw. ein ganzer Abschnitt ab dem Schlüsselbild geladen wird. Werte des Endlaufs; frühere Läufe lagen im selben Bereich.
- **Puffer:** bewusst begrenzt (24 s voraus, 12 s zurück; seit 1.12.41 sind das die Mindestwerte).
- **Netz:** Der kontrollierte Weg liest selbst. Kleine Dateien liest er ganz (+4–8 % durch Sprünge). Bei G1 liest er 41 % der Datei in der ersten Sitzung (Start, Bedienung, zwei Sprünge); die Datei wird **nicht** vorab ganz geladen. Wiederöffnen liest erneut (G1: 10,6 MB; kein Cache über Sitzungen hinweg).
- **X1/X2 an `638ba06`:** spielten nativ, also ohne CORS-Prüfung. Neu werden sie sicher wie Variante B behandelt.

Dateien: `hauptplayer-neu-produktbau.txt`, `hauptplayer-ad25493-produktbau.txt`, `hauptplayer-638ba06-produktbau.txt`.

### 2.1 Bild-Ton-Gleichlauf (Testbau – Messhilfe, gekennzeichnet)

`test_h2c_av_sync_ext.py` misst im Testbau. Die Messung braucht Zugriff auf Kadris Element; das geht nur im offenen Shadow-DOM. Die Bedienung erfolgt wie im Produkt mit echten Klicks.

- **Medien:** `avc_fs.mp4` (H.264 mit B-Frames + AAC) und `vp9_fs.mp4` (VP9 + Opus mit Vorlauf). Zu jeder vollen Sekunde gibt es ein weißes Bild und gleichzeitig einen 1-kHz-Ton.
- **Bild:** `requestVideoFrameCallback` und Helligkeit.
- **Ton:** AudioWorklet an `captureStream`.
- **Referenz:** native Wiedergabe derselben Datei im selben Browser.

| Medium | Start | nach „10 s vor“ | nach Wiederöffnen |
|---|---|---|---|
| H.264/AAC: Kadri − Referenz | −1,7 ms | +18,6 ms | −2,0 ms |
| VP9/Opus: Kadri − Referenz | −14,1 ms | −2,9 ms | +6,9 ms |

- **Kriterium** |Δ| ≤ 45 ms bei ≥ 4 Paaren: **6/6** (Endlauf).
- **Frühere Läufe:** derselbe Bereich, |Δ| ≤ 13 ms. Die Spanne je Phase lag meist unter 1 ms.
- **Empfindlichkeit:** Gegenmutation M13 (Ton +100 ms in der Fragmentzeit) ergibt 87–103 ms Abweichung zur Referenz und wird erkannt (0/6).

Datei `gleichlauf-testbau.txt`.

## 3. Kein nativer Abruf (N1–N8) und Seitenoriginal

`test_h2c_no_native_ext.py` (Produktbau): **15/15**.

- **N1–N8:** 0 von Kadri ausgelöste native Element-, Varianten- und Stückabrufe, auch an derselben Adresse. 0 Eingrenzungsregeln. Probe, Bereiche und Seitennetz sind am Server getrennt zugeordnet.
- **Kontrolle K1/K7** ohne Kadri-Aktion: PASS.
- **H** (kontrolliertes HLS) und Schließen: PASS.
- **P:** Das von der Seite angehaltene Original startet Kadri nicht. Die MP4 spielt Kadri selbst über `blob:`.
- **V:** Gespiegeltes Original ändert sich nicht durch Kadris Bedienung; keine neue Netzaktivität durch Steuerung des Seitenoriginals.

An `ad25493`: 13/14. P FAIL und V INVALID entsprechen dem alten Verhalten (dort spielte Kadri nicht). In N3b gab es an `ad25493` eine angemeldete Probe (`probe-ext`), neu keine.

Dateien: `ohne-nativ-neu-produktbau.txt`, `ohne-nativ-ad25493-produktbau.txt`.

## 4. Fehlerfälle (Produktbau, `test_h2c_guard_ext.py`): 39/39

Die Seite spielt ein eigenes HLS-Original. Jeder Abruf der MP4 nach dem Tipp ist deshalb Kadri zuzuordnen. Bei allen Fällen geprüft: kein Elementabruf durch Kadri, keine Netzadresse am Element, keine Abrufe nach dem Schließen.

| Fall | Ergebnis (MEAS) |
|---|---|
| E1 HLS-Liste als `video/mp4` · E1b MPD | abgelehnt nach 487 bzw. 118 gelesenen Bytes, Grund sichtbar, Spiegel |
| E2 Dateiwechsel nach Start (ETag) | `If-Range` → 200 → abgebrochen, keine v2-Daten angehängt |
| E2b ohne Validatoren, andere Größe | abgelehnt an der Gesamtgröße vor dem Körper |
| E2c ohne Validatoren, gleiche Größe | MEAS: „MediaSource lehnt die Daten ab“ → Spiegel (§1.3) |
| E3 verschobene `Content-Range` nach Start | abgelehnt, Spiegel |
| E4 Range ignoriert (200, 45,6 MB) | 1 Abruf, Kadri liest 0 Bytes, Client beendet. Server sendete 5,4 MB (Kernelpuffer, getrennt gezählt). |
| E4b Range schon bei der Typprobe ignoriert | genau 1 Abruf (Probe), **kein Controllerabruf**. Server sendete 8,9 MB bis zum Abbruch. |
| E5 Verbindungsabbruch im Körper | je Bereich ≤ 3 Versuche (gemessen 2 und 3), dann Ablehnung „Verbindung abgebrochen“ |
| E6 `moov` 20 MiB | abgelehnt nach 65 544 Bytes (Grund „Bereich zu groß“, §10) |
| E7 3× Tipp/Schließen schnell | danach kontrolliert, nie mehr als 1 offener Abruf |
| E8 Navigation beim Laden | 0 neue Abrufe, keine offene Antwort |
| E9 5 Sprünge, gedrosselte Leitung | Wiedergabe an der letzten Stelle; je überholtem Ziel ≤ 1 Abruf, alle vorzeitig beendet |
| E10 stockende Quelle + Sprung | Wiedergabe am Ziel nach 0,98 s; hängender Abruf 0,71 s nach dem Sprung beendet |
| E11 stockende Quelle + Schließen | hängende Verbindung nach 0,72 s beendet |
| L1 Login-MP4 fremder Origin | 0 Cookie-Abrufe, 0 Hintergrund, Hinweis |
| L2 Login-MP4 gleicher Origin | spielt kontrolliert, alle 20 Bereiche mit dem Cookie der Seite, 0 Hintergrund |

Fehlende CORS-Freigabe ist im Hauptprüfer abgedeckt (X1, X2), schnelles Wiederöffnen hier in E7. Datei: `schutz-neu-produktbau.txt`. Der frühere Teillauf an `ad25493` (L-Fälle, Positivkontrolle der angemeldeten Probe) liegt in `schutz-ad25493-L-produktbau.txt`.

## 5. H1 über die echte Oberfläche

Der kontrollierte Pfad macht die früher über den MP4-Player erreichten H1-Prüfungen wieder messbar (Testbau, wie die H1-Prüfer selbst):

| Prüfer | `ad25493` | neu |
|---|---|---|
| `test_h1c_download_contract_ext` | 1 PASS + 7 INVALID | **19/19** |
| `test_h1_cookie_context_ext` | 125 PASS + 2 INVALID | **130/130** |
| `test_h1n_redirect_ui_ext` | 5 PASS + 6 INVALID | **15/15** + 5 INVALID (begründet, unten) |

Zum Weiterleitungsprüfer:

- Der Testserver gab `Content-Range` bisher nicht frei. Damit lehnt der kontrollierte Pfad die fremde Quelle korrekt ab (wie X1).
- Neu ist `h1n_hop_servers.py` `expose=1`. Der Prüfer nutzt es für seine „lesbare Quelle“. Damit erreicht er denselben Produktpfad.
- **Ablehnung:** U1 A → fremde Site B. Untertitel und „Hier speichern“ machen 0 Anfragen an B, kein Download.
- **Erlaubte Kontrollfälle:** U2 und U3. Die Ziele derselben Site werden mit Sitzung erreicht.
- **Historisch** (Regression vor `expose`): 1 PASS + 8 INVALID.
- **Weiter INVALID, begründet:**
  - Die beiden „Typprobe“-Vorbedingungen: Die angemeldete Typprobe ist entfernt (§1.5).
  - Die drei „player-resolve“-Vorbedingungen: Der 2-Byte-Vorababruf entfällt während der kontrollierten Wiedergabe absichtlich (kein Zusatzabruf). „In App öffnen“ löst bei Bedarf weiter auf; das ist der Helper-Pfad, eine Folgeentscheidung.

## 6. MP4-Datenschutz

`test_h2c_mp4_privacy_ext.py` (Testbau): **6/6**. Er ist von der nativen Startbedingung entkoppelt.

- **Kontrollen:** K0 negativ (sauberes Profil). K1 positiv: ein Kanarienwert in `chrome.storage` wird vom Leckprüfer gefunden und dann entfernt.
- **Fälle:** P1 kontrolliert spielend, P2 HLS-Ablehnung, P3 späte `Content-Range`-Störung, P4 fremd ohne CORS.
- **Geprüft:** Erweiterungsspeicher (local/session), Seitenspeicher, alle Hinweistexte (Beobachter vor dem Tipp), Downloadmenü und anonyme Diagnose. Keine Adresse, kein Pfad, kein Hostname.

`test_mp4` (143 Prüfungen an `638ba06`) bleibt unerreichbar:

- **Grund:** Seine Seite :8790 lädt das Medium von :8791 fremd und ohne freigegebenes `Content-Range`. Sein Gegenstand ist der Helper-Direktdownload aus dem laufenden Player; der braucht die Netzadresse am Element (`hdlUrl`).
- **Ersetzt:** durch `test_h2c_mp4_privacy_ext` (Datenschutz) und `test_h1c_download_contract_ext` 19/19 (Downloadvertrag).
- **Offen** (Folgeentscheidung laut Auftrag): Helper-Direktdownload und Fortschritt aus dem kontrollierten Player.

## 7. Regression

Die finale Regression lief auf dem Testbau von `a6a60b3`, ohne Neubau während des Laufs: 85 Browser- und Python-Prüfer, je eigener Netz-Namespace, 3 parallel. Dazu alle `tests/*_check.js` und die h1t-Bauvarianten.

Dateien:
- `regression.txt` (vollständige Liste mit Einordnung gegen `ad25493`);
- `regression-roh-auszug/` (abweichende Prüfer);
- `node-pruefer.txt`, `h1t-varianten.txt`.

Ein früherer Zwischenlauf mit Neubauten während des Laufs ist nicht gewertet.

| | Ergebnis |
|---|---|
| `tests/*_check.js` | **44/44 Exit 0**: `h2c_mp4_ctl` 86/86, `h2b_native_decision` 34/34, `h2_probe_throttle` 27/27, `h2n_throttle_store` 41/41, `guard_check` 27/27, `ff_net_check` 19/19, `h1n_bridge_boundary` 374/374, `h1_artifact_guard` 26/26 |
| `h1t_tenant_boundary` | `--test` 27/27, `--test --test-firefox` 28/28 (wie die Basis) |
| Unverändert zu `ad25493` | **73 von 85**. Darunter `test_hls` 24/24, `test_h1n_redirect_boundary_ext` 300/300, `test_dl_sheet` 41/41, `test_redirect` 22/25 (dieselben FAIL), `test_h1f_bfcache_ext` 45 + 9 INVALID, `test_h2b_mp4_function_ext` 8/8, alle DASH-, Mandanten-, Worker-, Popup- und Frame-Prüfer. `test_basic`, `test_attack`, `test_facebook` haben dieselben FAIL wie die Basis (WebM). `test_mp4`, `test_metadata_seek`, `test_h1f_diag_reset_ext` brechen wie die Basis beim Öffnen ab (fremde MP4 ohne lesbare `Content-Range` bzw. WebM; §6). |
| Besser (4) | `test_h1c_download_contract_ext` 19/19, `test_h1_cookie_context_ext` 130/130, `test_h1n_redirect_ui_ext` 15/15, `test_p0a_nocors_extension` 2/2 |
| Erwartet anders, weil die angemeldete Typprobe entfernt ist (6) | `test_h1_trusted_tap_ext` 8/10, `test_p0a_auth_dnr_ext` 1/4, `test_p0a_auth_prod_ext` 4/6, `test_p0a_auth_nogo_ext` 11/17 (einzeln nachgefahren 13/19; das zusätzliche INVALID war ein Ausreißer vor jeder Kadri-Aktion), `test_p0a_auth_type_probe_ext` 16/33, `test_p0b_m9_header_lifetime_ext` 0/10. Jede zusätzliche Zeile verlangt eine angemeldete Probe. **Gate-Modelllauf: alle sechs mit der FAIL/INVALID-Liste der Basis** (§1.5). |
| Überholte Prüferannahme (1) | `test_h2_media_scope_ext` 3/13: prüft die DNR-Eingrenzung nativer Starts, die seit Variante B entfallen ist. Der kontrollierte Weg dekodiert ohne Regeln. Das gilt auch in W1 (Dokument unter einem Service Worker der Seite): Kommt die Antwort von diesem Service Worker, sind es Bytes, die die Seite unter dieser Adresse ohnehin liefern könnte; sie durchlaufen dieselbe Prüfung, ohne Rechte und ohne Netzadresse am Element. M1 „eigene Probe“ ist jetzt PASS (genau ein Abruf). |
| Ersetzt (1) | `test_h2b_no_native_ext` 13/14 (P/V erwarteten „Kadri spielt nicht“) → `test_h2c_no_native_ext` 15/15 |
| `s4a_dash_player_matrix` | 244/323 mit **identischer FAIL-Liste** wie `ad25493`; ohne vollständige Fixtures nicht vergleichbar |
| `test_h2n_native_roles_ext` | 0/2 + 8 INVALID wie die Basis (Zweck übernommen von `test_h2c_no_native_ext`) |

## 8. Gegenmutationen

`werkzeuge/mut_c.py`:

- Je Mutation wird der Arbeitsbaum kopiert, genau eine Ersetzung vorgenommen und neu gebaut.
- Benannte Prüfer laufen am Produktbau; M13 am Testbau, weil die Bild-Ton-Messung ihn braucht.
- „Erkannt“ heißt: Exit ≠ 0 **und** mindestens ein FAIL. `aktiv=True` belegt, dass die Mutation im Bau steht.

| Mutation | Prüfer | Lauf 1 | Lauf 2 | Lauf 3 (Endstand) |
|---|---|---|---|---|
| M1 angemeldete Typprobe wieder zugelassen | Schutz L1 | erkannt | – | erkannt (L1: angemeldeter Abruf) |
| M2 nativer Rückfall bei Ablehnung | Schutz E3/E4, `h2b_native_decision` | erkannt | – | erkannt (E3, E4: Netzadresse am Element) |
| M3 Content-Range-Prüfung entfernt | E3 | erkannt | – | erkannt (E3) |
| M4 Validatoren/If-Range entfernt | E2 | erkannt | – | erkannt (E2) |
| M5 200 ohne Abbruch | E4 | **nicht erkannt** | erkannt | erkannt (E4: kein Abbruch) |
| M6 Spulen ohne Abbruch | E9/E10 | **nicht erkannt** | erkannt | erkannt (E10: Ziel erst nach 14,2 s) |
| M7 Körperabbruch nicht vorübergehend | E5, Modell | erkannt | – | erkannt (E5) |
| M8 HLS/MPD-Erkennung entfernt | E1/E1b | erkannt | – | erkannt (E1, E1b) |
| M9 `blob:` nicht widerrufen | Modell | erkannt | – | erkannt (Modell 80/86) |
| M10 fremde Quelle mit Sitzung | Hauptprüfer B2 | erkannt | – | erkannt (B2) |
| M11 `moov`-Grenze 64 MiB | E6 | erkannt | – | erkannt (E6) |
| M12 Schließen ohne Abbruch | E8/E11 | **nicht erkannt** | erkannt | erkannt (E11) |
| M13 Ton +100 ms | Gleichlauf (Testbau) | – | – | erkannt (0/6, +87…103 ms) |
| M14 Typprobenbefund „Range ignoriert“ ungenutzt | E4b | – | – | erkannt (E4b: zweiter Abruf) – erst nach Prüferkorrektur `a6a60b3`; vorher 0 Prüfungen (Lauf-3-Datei) |

**Historisch:** In Lauf 1 blieben M5, M6 und M12 unerkannt. Die Epochenprüfung im Leseschleifen-Pfad verwarf die Daten trotzdem; es fehlte ein Prüfer, der die Netzwirkung misst. Ergänzt wurden das Abbruchkriterium in E4 und die Fälle E10/E11 mit stockender Quelle; danach wurden alle drei erkannt (Lauf 2). Lauf 1 und 2 bleiben als Dateien erhalten.

In Lauf 3 lief M14 zunächst nicht: Mit der Einzelauswahl E4b lud der Prüfer die große Datei nicht (INVALID „Medium fehlt“, 0 Prüfungen). Korrigiert in `a6a60b3`; danach erkannt.

Während der Prüferarbeit gefundener echter Fehler: Ein Verbindungsabbruch mitten im Körper wurde als „Datei nicht auswertbar“ gewertet. Jetzt ist er vorübergehend und begrenzt wiederholt (E5, Modell N17).

Dateien: `mutationen-lauf1.txt`, `mutationen-lauf2.txt`, `mutationen-lauf3.txt`.

## 9. Verhalten außerhalb des Meilensteins

| Weg | Verhalten |
|---|---|
| Userscript | `NATIVE_NET_START` wahr: nativer Dateizweig unverändert, angemeldete Probe unverändert (`authProbeUseful` wahr). Kein Umbau. |
| Firefox-Erweiterung | kontrollierter Weg nicht freigegeben (`mp4cSupported` nur Desktop-Chromium) → Variante B. Nicht im Browser gemessen. |
| HLS (hls.js), Spiegeln | unverändert; Positivkontrolle H PASS, Spiegel in X1/X2/E-Fällen |
| DASH | produktive Sperre unverändert |
| Vorschau, Helper-Direktdownload, Plattformen (z. B. Facebook-Eigenplayer mit MP4) | nicht über den kontrollierten Weg; Folgeentscheidungen laut Auftrag |

## 10. Verbleibende Einschränkungen

- **Formate:** WebM wird nicht kontrolliert abgespielt (`test_basic`, `test_attack`, `test_facebook` nutzen `clip.webm`; ihre FAILs sind dieselben wie an `ad25493`). Komplexe Schnittlisten (mehrere Einträge, Lücken) werden abgelehnt. Bei fragmentierten Dateien wird `elst` durchgereicht.
- **Kein HEVC/AC-3, keine verschlüsselten Spuren.**
- **Fremde Quellen ohne CORS** oder ohne freigegebenes `Content-Range`: Variante B (Spiegel bzw. Hinweis). Fremde Login-MP4: außerhalb, wie beauftragt.
- **Gleich große, ausgetauschte Datei ohne Validatoren:** nur über Dekoderfehler erkannt (§1.3).
- **Ignorierte Range:** Kadri liest 0 Bytes, der Server kann bis zum Abbruch einige MB in Kernelpuffer schreiben (E4 5,4 MB, E4b 8,9 MB auf Loopback).
- **Netzvolumen:** Der kontrollierte Weg liest selbst und hält keinen Cache über das Schließen hinaus. Wiederöffnen liest erneut (G1: 10,6 MB beim Wiederöffnen).
- **Seitenoriginal:** bleibt nach dem Schließen angehalten, wenn Kadri es beim Start angehalten hat. Kadri startet es aus Schutzgründen nicht selbst.
- **Sprache und Schärfe der Gründe:** Einzelgründe der Ablehnung sind nur deutsch. Ein zu großer Filmkopf erscheint als „Bereich zu groß“ statt „Filmkopf zu groß“ (gemeinsame Größenprüfung in `big()`); nach der finalen Messung nicht mehr geändert.
- **Nicht gemessen:** AV1 (zugelassen, aber ohne Testmedium), Firefox, Mobilgeräte, echte CDNs, sehr lange GOPs über 8 MiB je Abschnitt.

## 11. Stand, Build, Bundle

| | |
|---|---|
| Branch | `dev/h2c-controlled-mp4` (lokal) |
| Code- und Prüferstand | `a6a60b308253a3eec047f6523aa0139c8971854e` (alle Messungen dieses Berichts außer den gekennzeichneten historischen Läufen) |
| Commits | `b8624056c658ac475ee6d285c38b9991d40420b3` Typprobe · `98fc770b66a7b5e2a44acd63e7389aea0b5e5b20` Controller · `9e52d2675c76de8cc3b5cd79e0ed47e4f3090d3f` Browserprüfer · `a6a60b308253a3eec047f6523aa0139c8971854e` Prüferkorrektur · Bericht als Kind-Commit (volle SHA in der Übergabe) |
| Basis | `ad25493` (Elternteil von `b862405`) |
| Build | `node tools/build.js --test` → Kadri 1.12.18 (Skript 19.30, 38 Teile). `dist/chrome/content.js` sha256 `8365854ad396a382fd91ea044ac21fc3dedb7faa3d28c99ee3ecb303e18992e9`; `dist/chrome/background.js` sha256 `51ab11ffc1118b71afaa21f60da8229f5adf7484e8b3fb2b0dc478d2e64714bc` (byte-gleich mit dem Bau von `ad25493`) |
| Bundle | `git bundle` `ad25493..dev/h2c-controlled-mp4`. Geprüft mit `git bundle verify`, Klon aus dem Bundle, Neubau und Vergleich von `content.js` mit dem obigen Hash. Datei und Prüfsumme stehen in der Übergabe. |

## 12. Wiederholung (Astra)

Aus der Wurzel des Branches; `loopback_test` ist die Loopback-Hülle aus dem Audit-README.

```bash
node tools/build.js --test
node tests/h2c_mp4_ctl_check.js ; node tests/h2b_native_decision_check.js                 # 86/86 | 34/34
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2c_mp4_ext.py)        # 19/19 + Tabelle
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2c_guard_ext.py)      # 39/39
(cd tests && loopback_test env KADRI_EXT="$PWD/../dist/chrome" python3 -u test_h2c_no_native_ext.py)  # 15/15
(cd tests && loopback_test python3 -u test_h2c_av_sync_ext.py)          # Testbau, 6/6
(cd tests && loopback_test python3 -u test_h2c_mp4_privacy_ext.py)      # Testbau, 6/6
(cd tests && loopback_test python3 -u test_h1n_redirect_ui_ext.py)      # Testbau, 15/15 + 5 INVALID (§5)
node tests/h2n_throttle_store_check.js ; (cd dist && node <pruefer>/drossel.js)   # 41/41 | „zugelassen: false“
NS_WRAP=<loopback-huelle.sh> python3 docs/handoffs/h2c-controlled-mp4/werkzeuge/mut_c.py   # 14/14 ERKANNT
```

Vergleichsbasis: `git worktree add <dir> ad25493 && (cd <dir> && node tools/build.js --test)`, dann denselben Prüfer mit `KADRI_EXT=<dir>/dist/chrome`; ebenso `638ba06`.

## 13. Empfehlung

H2 gemeinsam neu abnehmen: Variante B als Schutzgrenze und H2-C als Rückgewinn der MP4-Funktion im Hauptplayer.

Für die Abnahme schlage ich vor:

1. Die drei Produktprüfer (§12) unabhängig an `ad25493` und am neuen Stand.
2. Den Gleichlauf auf einem Chromium mit H.264.
3. Die Mutationen M2, M5, M6 und M12 nachvollziehen.

Offene Folgeentscheidungen, nicht Teil dieses Meilensteins:

- Vorschau über denselben Controller;
- Helper-Direktdownload aus dem kontrollierten Player;
- Plattformwege;
- Firefox;
- fremde Quellen ohne CORS bzw. Login-MP4 fremder Origins (nur mit einer gesonderten Entscheidung über Sitzungsrechte).

## 14. Vertraulichkeit

Die Nachweise sind bereinigt:

- Pfade sind durch `<repo>`, `<scratch>`, `<pruefer>`, `<chromium>`, `<home>` und `<tmp>` ersetzt.
- JAVA-Hinweiszeilen sind entfernt.
- Es gibt nur synthetische Hosts, Cookies und Medien (`tests/web/h2c`, mit FFmpeg aus Testbild und Sinuston erzeugt; Befehle in `tests/h2c_media.py`).

Geprüft per Suche über den gesamten Diff `ad25493..HEAD` (Code, Prüfer, Bericht, Nachweise) nach lokalen Pfaden, Kontodaten und Kennungen der Sitzungsumgebung: 0 Treffer. Die Zeichenketten `SECRET`, `token=` und `sig=` in den Prüfern sind synthetische Testwerte, nach denen der Datenschutzprüfer sucht.
