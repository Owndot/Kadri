# Kadri · Streams nicht beobachtbarer Player

Korrektur der Befunde N1, N3, N4, N5 und N6 aus der Abschlussprüfung von `9c3061a7aa018b8a3e8ba02c885f3edb9d5c1243`. Beta-Stand, keine Produktionsfreigabe. Entwickelt und geprüft von derselben Stelle, daher keine unabhängige Abnahme.

## Verhalten

| Punkt | Änderung |
|---|---|
| N1 | Kadri ordnet den Stream auch zu, wenn der Seitenplayer nicht über `window.Hls` erreichbar ist: gebündeltes hls.js, ES-Modul, Shaka, Start im selben Skript, Shadow DOM. Lange und signierte Listen zählen vollständig |
| N3 | „Zurück“ schließt den Player im Vollbild auch dann, wenn die Seite vorher `pushState` aufgerufen hat. Springt die Seite nur zu einem Anker, bleibt er offen |
| N4 | Android-Anleitung: B1 (nur Adresse), B2 (Ton nach dem Wechsel zuerst prüfen), HG (gebündelter Player). Testseite und Vorlage passen dazu |
| N5 | Die Vorschauprüfung wartet, bis genug abgespielt ist |
| N6 | Facebook mit VP9 und Bereichsfreigabe spielt eigenständig und ist wieder ein regulärer Fall |

## Regel für N1

Der direkt beobachtete hls.js-Puffer bleibt der erste Weg. Nur ohne diesen Befund gilt die Zuordnung, und nur wenn **alles** zutrifft:

1. Das Video gehört zur einzigen offenen MediaSource des Dokuments. `chrome/page.js` antwortet darauf nur auf Nachfrage und ohne Adresse.
2. Die Seite hat genau eine HLS-Familie gelesen (Hauptliste mit Stufen, Ton und Untertiteln) und kein MPD.
3. Mindestens ein Bildsegment daraus wurde laut Netzprotokoll des Browsers von der Seite geladen.
4. Die bekannte Länge widerspricht dem Video nicht (Toleranz 3 s oder 2 %).
5. Keine Liste wurde verdrängt, denn dann wäre „genau eine“ nicht mehr belegt.

Das Ergebnis wird nicht gemerkt, sondern jedes Mal neu geprüft. Sonst bleibt es beim Spiegeln ohne App-Ziel. Speichergrenzen: 40 Listen, je 20.000 Einträge und 4 Mio. Zeichen, zusammen 8 Mio. Zeichen.

## Grenzen

- **Mehrere Streams im selben Dokument** spiegeln bei nicht beobachtbaren Playern. Das betrifft Seiten, die ohne Neuladen zum nächsten Video wechseln, und HLS-Vorwerbung. Ein Neuladen der Seite hilft.
- Wechselt die Seite im Spiegelbetrieb selbst das Medium, schließt Kadri weiterhin (N2).
- Firefox hat keinen Seitenadapter, HLS-Blobs spiegeln dort.
- Kein Gerätetest. Die Belege zum Player stammen aus Desktop-Chromium mit synthetischen Medien.

## Prüfung

`tests/test_stream_binding_ext.py` enthält acht eindeutige und sechs mehrdeutige Fälle. Auf `9c3061a` sind die drei dort wiederholten eindeutigen Fälle rot. Rückbauten in Wegwerfkopien: Ohne die Prüfungen auf eine zweite MediaSource, eine zweite Familie oder die Blob-Art werden die passenden Fälle rot, ohne die Längenprüfung ist der Fall ungültig (keine eigene Wiedergabe). Shaka 4.11.7 wurde mit dem Auditprüfer gemessen und ist nicht Teil der regulären Prüfer.

**Gesamtlauf auf `b967285`:** 52 Programme, kein FAIL. Einziger ungültiger Fall ist eine IPv6-Weiterleitung in `test_h1n_redirect_boundary_ext`, weil die Umgebung kein IPv6 hat (300 von 300 übrigen Prüfungen bestanden).

**Android-14-Emulator ohne Hardwarebeschleunigung, Helper `05690ae`:** Erweiterungspaket und APK lassen sich koppeln, die Kopplung übersteht einen Neustart der App und ein Update der Erweiterung, die Lautstärke wird gesetzt. Gerätetests mit dem Code von `2ad5a4e` und `05690ae`, die sich nur im Hinweistext unterscheiden: Kanal 16/16, Netzschutz 9/9, MP4 12/12, DASH 5/5, HLS 8/9. Der rote HLS-Fall war ein Abbruch im Decoder des Emulators. Die Wiederholung speicherte und dekodierte alle zehn Formate, ihre Schlussmeldung fehlt wegen meines Zeitlimits.

**Befund ohne Änderung:** Ist der gemeinsame Speicher noch nicht eingehängt, verweigert der Helper den Start („Interrupted download cleanup failed“). „Starten“ behebt das.

## Eigener Fehler in `b982007`

Die erste Fassung von N3 schloss den Player im Vollbild bei **jedem** `popstate`, also auch beim Sprung der Seite zu einem Anker. Der vollständige Lauf auf `9313c5a` fand das: `test_address_playback_ext` war dreimal ungültig. Behoben in `0975032`: Die Navigation API unterscheidet einen Schritt zurück von einem Sprung. `tests/test_history_back_ext.py` hält beide Richtungen fest. `9c3061a` scheitert dort an „Zurück“ (2 von 6), `9313c5a` an den Ankern (4 von 6).

## DASH-Fall r2

Zwei rote Prüfungen in einem Lauf unter Last waren ein Wettlauf im Test, kein Produktfehler. Ein alter Lader soll nach dem Medienwechsel weiterladen, damit zwei MPD konkurrieren. Im roten Lauf hatte er Tonstück 4 schon vor dem Wechsel angefordert. Danach blieben ihm zwei Stücke, die Zuordnung verlangt drei in Folge. Damit gab es keine Konkurrenz, und die Diagnose nannte zu Recht einen anderen Grund. Ohne Bindung, Angebot oder Auftrag blieb es in beiden Fällen. Seit `b967285` behält der alte Lader einen festen Rest für die Zeit nach dem Wechsel.

## Testpaket

Erweiterung „Kadri P4 TEST“ aus einem frischen Bau mit `tools/p4test/pack-extension.py`, App `de.evp.helfer.p4test` aus dem Helper-Repo mit `tools/p4test/build-unsigned.sh` und `sign.sh`, Wegwerf-Schlüssel mit zwei Tagen Laufzeit. Die feste Erweiterungs-ID bleibt bei Updates gleich. Jede neue APK verlangt eine Neuinstallation und neue Kopplung. `release/production-policy.json` bleibt `UNAPPROVED`.

Ein Testlauf legt in `dist/chrome` den Ordner `_metadata` ab, der nicht ins Paket gehört. Darum immer frisch bauen.
