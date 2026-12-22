# Unabhängige Nachprüfung der Desktop-Integration nach H2

## Urteil

| Bereich | Urteil | Kleinste nötige Korrektur und Nachweis |
|---|---|---|
| App-Übergabe | **CONDITIONAL** | Eine HTML-Antwort darf eine Auflösung nicht bestätigen (Befund A1). Nachweis: `html-200` und `login-umleitung` aus `grenze.py` grün, `test_app_completion_ext` weiter 55/55. |
| Aussagekraft der Belege | **CONDITIONAL** | Je Programm Commit und Prüfer-Hash ausgeben, das Ergebnis des ersten Laufs beilegen (B1). Kein neuer Gesamtlauf nötig. |
| Interne Gesamtintegration | **CONDITIONAL** | A1 beheben. Als Entwicklungsbasis ist der Stand sofort nutzbar: Gegenüber `d84cc60` ist keine neue Produktregression belegt. |

A1 ist nach der Produktregel ein Blocker für Abnahme und Freigabe. Der Fehler besteht schon in der Basis, das Delta hat ihn nicht eingeführt. Wer die Regel nur auf den HTTP-Abschluss bezieht, käme bei der App-Übergabe auf PASS. Nach dem Wortlaut „fehlendes gültiges Ergebnis … noch ein anderes Ziel“ ist eine Anmeldeseite kein gültiges Ergebnis.

Geprüfte Reichweite: Desktop-Chromium 158, Linux, Loopback, synthetische Daten. Die Messung endet bei der `intent:`-Navigation des Browsers. Ein App-Start auf einem Gerät ist nicht belegt. P0-C, P1, DASH, Gates 2–4 sowie Plattform- und Release-Sperren bleiben geschlossen.

## Identität

- `6e45330` ← `fe17bab` ← … ← `3815422` ← `d84cc60`. Der H2-Audit `5c52f55` ist kein Vorfahr.
- `fe17bab..6e45330` ändert nur Dateien unter `docs/handoffs/`. Darunter ist mit `b1_control.py` ein Prüfer, den es im gemessenen Stand nicht gab. Er zählt nicht zur Bilanz.
- `3815422..fe17bab`: keine Änderung an `src`, `chrome`, `firefox`, `channel`, `tools`, `vendor`.
- Eigener Bau beider Stände: alle 80 Prüfsummen aus `bau.sha256` stimmen, die entpackten Dateien sind gleich. Nur die ZIP-Zeitstempel weichen ab.

## 1. App-Übergabe

**40/55 → 55/55 bestätigt**, gleicher Prüfer, beide Produktbauten. Auf der Basis fallen in `foreign`, `timeout`, `truncated`, `denied` und `large` je drei Prüfungen durch (Navigation, Hinweis, Bedienbarkeit). Dort gab es jeweils einen Auftrag und zwei Navigationen zur Ursprungsadresse, am Kandidaten einen Auftrag und null Navigationen.

**Eigener Prüfer** ([grenze.py](audit-desktop-integration-after-h2/grenze.py), [Messwerte](audit-desktop-integration-after-h2/messwerte.txt)):

| Fall | Basis | Kandidat |
|---|---|---|
| Teilantwort, Abriss nach 1,5 s | 2 Navigationen, die erste 1,5 s **vor** dem Abriss | 0, Hinweis, Player bedienbar |
| Vollständig nach 3 s | Navigation 3 s vor Antwortende | Navigation 20 ms danach |
| Vollständig erst nach 4,7 s | nicht gemessen | 0 |
| Quellenwechsel oder Schließen während des Auftrags | nicht gemessen | 0 |
| Umleitung auf `.mpd` | 0 | 0, mit Hinweis |

Die Basisfälle belegen, dass der Beobachter Übergaben erkennt. Eine Ablehnung nach vorläufigem Erfolg gibt es nicht mehr: Der Kandidat meldet erst nach dem letzten Byte Erfolg, und nach `done` ist die Verbindung beendet.

Mein früherer Prüfer `abnahme.py` läuft am Kandidaten fehlerfrei durch (40/40). `foreign` und `timeout` ergeben null Navigationen bei offenem Player. Im H2-Audit hatte ich diese Übergabe der Ursprungsadresse als offenen Punkt für eine spätere Produktentscheidung geführt. Nach der neuen Entscheidung ist `d84cc60` in diesem Punkt durchgefallen. Die alten Messwerte bleiben unverändert.

### 64-KiB-Grenze

Sie gilt nur für `player-resolve` mit genau `Range: bytes=0-1`. Begrenzt wird der gelieferte Antwortkörper: zuerst nach `Content-Length`, dann nach tatsächlich gelesenen Bytes.

| Fall | Ergebnis |
|---|---|
| 65 535 und 65 536 Byte, mit Längenangabe und in Stücken ohne Länge | Übergabe |
| 65 537 Byte, beide Varianten | keine Übergabe |
| 206 mit 2 Byte aus einer 5-GB-Datei | Übergabe |
| 206 mit 65 537 Byte Bereich | keine Übergabe |
| 40 MiB in Stücken | abgelehnt. Der Server hatte bis dahin 8,4 MB in die Verbindung geschrieben. Begrenzt ist das Lesen, nicht die übertragene Menge. |
| leere Antwort | keine Übergabe |
| gzip | keine Übergabe. Chromium verlangt bei Range-Abrufen `identity` und verwirft die Antwort selbst. |

**Folge für die Funktion:** Server ohne Range-Unterstützung liefern den ganzen Film als 200. Für solche Adressen der eigenen Site ist „In App öffnen“ jetzt gesperrt. Das ist regelkonform, aber ein Funktionsverlust und eine Produktentscheidung.

### A1 – Anmeldeseite geht an die App (Blocker)

Ist die Sitzung abgelaufen und leitet der Server die Mediendatei auf `/login?next=…` derselben Site um (200, HTML), übergibt der Kandidat **die Anmeldeseite** an die App. Dabei schließt er den Player und meldet „Weiterleitung aufgelöst“. Liefert die Medienadresse selbst HTML, geht sie ebenfalls hinaus. Beides ist auf Basis und Kandidat gleich. Die Fehlermeldung im Hintergrund spricht von einer „Medienantwort“, geprüft wird der Inhaltstyp aber nicht.

Korrekturprobe in einer Wegwerfkopie: `text/html` und `application/xhtml+xml` im selben `reject()`-Zweig ablehnen. Ergebnis: beide Fälle null Navigationen, 206 und 65 536 Byte weiter erfolgreich, `test_app_completion_ext` 55/55. Andere Fehlerformate, etwa JSON mit Status 200, deckt diese Probe nicht ab.

### Externer Standardplayer

Der Integrationsbericht nennt eine gespeicherte Einstellung als ungeprüft. **Im Produkt gibt es sie nicht:** `defaultPlayer` fehlt in `SETTING_KEYS`, ein gespeicherter Wert wird ignoriert (gemessen). Der Weg ist nur über eine Quelltextänderung erreichbar. In einer Baukopie mit umgestelltem Quellwert ist der Kandidat 13/13 (Erfolg, 403, fremde Umleitung, Zeitüberschreitung, Quellenwechsel, Direktziel). Dieselbe Kopie der Basis übergibt in allen drei Fehlerfällen.

## 2. Die 22 Programme

**Zahlen.** 168 Programme, 146 mit Exit 0, 6236 PASS, 92 FAIL, 33 INVALID sind aus `programme.tsv` nachgerechnet und stimmen. PASS zählt Ausgabezeilen oder Zähler der Programme. Fünf Programme liefern allein 1801 davon, andere je eine. Die Zahl ist kein Maß für unabhängige Nachweise.

**Erster Lauf und Konsolidierung.**

| | Stand | Ergebnis |
|---|---|---|
| Erster vollständiger Lauf | begonnen mit 165 Programmen bei `6aeee65`, ein Programm musste abgebrochen werden | **nicht veröffentlicht, nicht rekonstruierbar** |
| Konsolidiert | letzte Messung je Programm bis `fe17bab` | 146 / 168 |
| Eigener Einzellauf, 22 rote Programme | Kandidat, ohne Auswahl | 20 von 22 zahlengleich, 2 instabil |
| Derselbe Lauf mit Produkt `d84cc60` und gleichen Prüfern | Basis | alle 22 zahlengleich mit Astra |

**B1.** `desktop_results.py` nimmt je Programm die letzte Messung und prüft nur den Bau, nicht den Stand der Prüfer. Wiederholungen liefen also mit gleichem Produkt, aber teils geänderten Prüfern. Ein Zusammenstellen bester Einzelversuche ist weder belegt noch aus den Unterlagen auszuschließen. Als Ersatz habe ich alle grünen Programme mit nach `6aeee65` geänderten Prüfern einmal am Endstand ausgeführt. Alle stimmen mit der Bilanz überein, darunter der Schutztest (39/39, in drei Teilen). `privacy_browser` brauchte einen zweiten Start, weil in meinem Aufbau der dokumentierte Browserpfad fehlte. Die Änderungen an den Prüfern habe ich gelesen. Keine senkt eine Anforderung, `test_h2c_mp4_privacy_ext` ist strenger geworden. Die übrigen grünen Programme habe ich nicht wiederholt.

**Ursachen** ([Zuordnung je Programm](audit-desktop-integration-after-h2/programme.tsv)):

| Gruppe | Programme | FAIL | INVALID |
|---|---:|---:|---:|
| Neue Produktregression | 0 | 0 | 0 |
| Entfernter Produktweg (angemeldete Typprobe, nativer Start) | 12 | 68 | 21 |
| Belegter Altbefund | 6 | 21 | 0 |
| Fehlerhafter Prüfer | 2 | 3 | 2 |
| Erklärte Browser- oder Messgrenze | 2 | 0 | 10 |
| **Summe** | **22** | **92** | **33** |

**Frühere 36 FAIL und neun INVALID.** Der Namensabgleich mit den archivierten Protokollen geht vollständig auf (45 von 45). 36 FAIL und sechs INVALID bestehen fort, alle durch den entfernten Weg. Drei INVALID (`player-resolve`) sind durch Bedienung im Menü ersetzt. Keiner der 36 gehört zu den 14 MP4-Abweichungen.

**Instabile Fälle, die die Bilanz nicht ausweist:**

- `test_p0a_auth_nogo_ext`, eingebetteter B-2-Fall: bei mir einmal zusätzlich FAIL und INVALID. Der Prüfer fängt einen Zugriff auf das noch fehlende Kadri-Element nach 0,2 s ab und meldet „kein Knopf“. Mit korrektem Warten war der Knopf da. Wiederholt 28/30 am Kandidaten, 27/30 auf der Basis.
- `test_metadata_seek`: Astra führt zwei INVALID. In je zehn Läufen gab es am Kandidaten 5 bestanden, 1 FAIL, 4 INVALID, auf der Basis 0, 4 und 6. Beim FAIL beginnt die ausgetauschte Quelle bei 10 s. Nach dem Code verbraucht sie den Sprung, den Kadri für den eigenen Neuversuch vorgemerkt hat. Der Austausch greift von außen in Kadris Element ein. Das geht nur im Testbau. Kein Produktbefund, aber auch kein stabiles INVALID.

**Unvollständige Ursachenangabe.** `test_p0a_auth_probe_binding` meldet bei B-1 zwei native Abrufe und zwei DASH-Kindabrufe. „Fehlende Typprobe“ erklärt das nicht. Gemessen: Das erste Öffnen erreicht den Hook nicht, das zweite verbraucht deshalb die erste Antwort `file`. Der Beleg ist frisch, kein alter wird wiederverwendet. Das betrifft den Quelltest im Userscript-Modus. Im Erweiterungsbau misst `test_p0a_auth_nogo_ext` für dasselbe Dokument null native Abrufe.

**Player-Matrix und Helper.** Beide liefen bei mir mit bestandener Vorprüfung (Helper-Pin `6e553fc`, Player-Hashes, Fixture-Summen): Matrix 346/346, DASH-Planer 565/565, MP4 mit Helper 129/143 wie berichtet. Die Vorprüfung vergleicht den Quellstand des Helpers, aber nicht, ob die gebauten Klassen daraus stammen.

**Heute erreichbare H1- und MP4-Datenschutzaussagen:**

| Beleg | Bau |
|---|---|
| App-Auflösung, Sitzungsgrenze bei HLS und MP4, Schutztest, Originalquelle an den Helper (`test_mp4_origin_ext` 5/5), echte Aktivierung | Produktbau |
| MP4-Datenschutz P1–P3 u. a., „Hier speichern“ (19/19), Diagnose-Rücksetzung (8/8), Regellebensdauer M9 (27/27, simulierter Aufrufer) | nur Testbau |
| Menü bei P4, BFCache nach Kadri-Abruf | nicht messbar |
| Angemeldete Typprobe und deren Ausnahmen | im Produkt nicht mehr erreichbar |

Die anonyme Diagnose in `test_mp4` enthält keine Adressteile. Das FAIL dort betrifft die erwartete Bezeichnung der Bindung.

## 3. Empfehlung

**Notwendig vor einer Abnahme**

1. A1 beheben, mit Produkttest für HTML-Antwort und Umleitung auf eine Anmeldeseite.

**Nächste Produktarbeit**

2. Wiederöffnen: Teils ist die Unterliste statt der Hauptliste ausgewählt und geht dann auch an die App. Mit zwei unterscheidbaren Beiträgen und getrennter Tonspur prüfen.
3. MP4-Bindung und Helferangebot für Dateien ohne Endung und nach verspätetem Laden (Teil der 14 Abweichungen).
4. Entscheidung zu Servern ohne Range: Sperre beibehalten oder nach geprüften Antwortköpfen bestätigen.
5. Verständliche Rückmeldung beim Spiegeln (Zeitanzeige, Vorschau, Menütext).

**Technische Schuld**

6. Die zwölf Programme zum entfernten Weg stilllegen oder auf den heutigen Vertrag umstellen. Solange sie rot bleiben, verdecken 68 erwartete FAIL einen neuen.
7. Prüferwettläufe in `test_p0a_auth_nogo_ext` und `test_metadata_seek` beheben, `test_redirect` auf einen gültigen Zweck umstellen.
8. Commit und Prüfer-Hash je Programm in die Auswertung aufnehmen (B1).
9. Den nicht einstellbaren Schalter `defaultPlayer` entfernen oder als Einstellung anbieten.

## Wiederholung

Umgebung nach `desktop-integration-after-h2/LAUF.md`. Danach im Repository, mit frischem `TMPDIR`:

```bash
KADRI_EXT="$PWD/dist/chrome" PYTHONPATH="$PWD/tests" GR_ONLY=html-200,login-umleitung \
  unshare -Urn python3 tests/desktop_integration.py --isolated \
  python3 -u docs/handoffs/audit-desktop-integration-after-h2/grenze.py
```

Ohne `GR_ONLY` laufen alle Fälle. Die `std-*`-Fälle brauchen eine Baukopie mit `defaultPlayer: 'external'`. `eingebettet.py` läuft mit `dist/test`.
