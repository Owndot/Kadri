# Kadri

**Kadri** ist ein schlanker Vollbild-Video-Player als Browser-Erweiterung: Ein Knopf am laufenden Video öffnet es
in einem eigenen Player mit Wischgesten, Spul-Vorschau, Untertiteln, Ambient-Licht, Sleep-Timer und Download über
YTDLnis. Für Vivaldi und Chrome auf Android (und am Computer), dazu eine Firefox-Fassung, bisher nur als Testpaket (siehe [Firefox](#firefox-testpaket)).

Kadri ist die Erweiterungs-Fassung des Userscripts „Video-Assistent“. Beide teilen Skriptteile. Kadri enthält zusätzlich eigene Funktionen.

## Installieren in Vivaldi auf Android

1. **Entpacken:** Die Datei `kadri-chrome-<Version>.zip` aufs Handy laden und entpacken. Es entsteht ein Ordner mit
   `manifest.json` darin.
2. **Desktop-Ansicht einschalten:** In Vivaldi im Menü **Desktop-Seite** einschalten. Vivaldi verlangt das beim
   Verwalten von Erweiterungen.
3. **Ordner laden:** Über das Puzzle-Symbol in der Adressleiste **Erweiterungen verwalten** öffnen, dann
   **Entwicklermodus** einschalten. Danach **Entpackt laden** wählen und den entpackten Ordner auswählen.
4. **Userscript abschalten:** Den Video-Assistent in Violentmonkey ausschalten, sonst laufen beide. Laufen doch
   beide, gewinnt der, der zuerst startet, und der andere bleibt still.

Für ein **Update** einen neuen Ordner entpacken und in der Erweiterungsliste bei Kadri auf **Neu laden** tippen,
oder den alten Ordner ersetzen. Kadri aktualisiert sich nie von selbst.

## Was kann Kadri?

- **Player:** Datei-Videos und Streams (HLS über das mitgelieferte hls.js), Vollbild, Drehen, Zoom per Doppeltipp.
  - Wischen spult und regelt die Lautstärke.
  - Wo Kadri das Video nicht selbst laden kann, spiegelt es das Video der Seite.
- **Richtiger Stream:** Kadri liest die Stream-Listen mit, die die Seite lädt, und erkennt so den Stream, der wirklich
  läuft. Das gilt auch, wenn die Seite schon das nächste Video vorlädt oder das Video wechselt, ohne neu zu laden
  (z. B. ARD-Mediathek).
- **Facebook und Instagram:** Ist sicher, welches Video läuft, spielt Kadri die fertige Datei mit Ton selbst ab. Dann
  gehen Bild-in-Bild, Hintergrund und Spulen wie auf jeder anderen Seite. Sonst spiegelt Kadri das Video der Seite.
  Auch dann geht Bild-in-Bild, weil Kadri vor der Seite verbirgt, dass sie im Hintergrund ist.
- **Reels:** Am Ende hält Kadri an und bricht den Countdown „Nächstes Reel“ ab. Teilen nimmt das laufende Reel.
- **Mehr Seiten:** Kadri erkennt Streams auch dann, wenn ihre Adresse nicht danach aussieht oder die Seite sie im
  Hintergrund lädt.
- **Download und Teilen:** Download über YTDLnis oder das Teilen-Menü, Speichern im Browser.
  - HLS-Streams speichert Kadri Helper ab App 1.0.26 auch in HEVC, AV1 und VP9 (oft bei 4K), wenn das Handy das Format abspielt. Streams nur mit Dolby-Ton gehen nicht.
- **Manuell kopieren** kannst du einen Link oder die anonyme Diagnose, wenn der Browser die Zwischenablage
  sperrt und Kadri den Text markiert anzeigt. Die Markierung lange drücken und „Kopieren“ wählen
  oder Strg+C drücken. Ein Link kann persönliche Angaben enthalten.
- **Menü im Puzzle-Symbol:** Kadri für die Seite an- oder ausschalten, Zustand von Kadri Helper, Diagnose.
- **Einstellungsseite:** alle Einstellungen des Players an einem Ort, dazu die Seitenlisten: wo Kadri aus ist, wo nur
  der Download erscheint, welche Seiten YTDLnis kennt.

## Mit und ohne Kadri Helper

Kadri funktioniert ohne die App Kadri Helper (früher „Video-Assistent Helper“). Was nur mit ihr geht, ist dann ausgeblendet:

| | ohne Helfer | mit Helfer |
|---|---|---|
| Lautstärke (rechts wischen) | – (ausgeblendet) | echte Lautstärke des Handys, fein abgestuft |
| Helligkeit (links wischen) | – (ausgeblendet) | echte Bildschirmhelligkeit, ganz unten „Auto“ |
| Download-Menü | YTDLnis, Teilen, Browser | wie ohne Helfer (Downloads über die App sind auf dem Integrationszweig vorübergehend aus) |
| Einstellung „Kadri Helper“ | – | an/aus |

**Integrationszweig `feature/helper-channel-control` (nicht freigegeben):** Kadri spricht mit Kadri Helper nur noch über einen
gekoppelten, verschlüsselten Kanal (SPAKE2 + Noise KK, `127.0.0.1:47899`) und nur mit Steuerbefehlen für Helligkeit und
Lautstärke. Koppeln: in Kadri Helper „Code anzeigen“, in Kadris Einstellungen unter „Kadri Helper koppeln“ den 8-stelligen
Code eingeben. Der alte Port 47811 und der alte Schlüssel entfallen; in Firefox gibt es den Kanal nur im gesonderten Testpaket.
Siehe [HELPER-CHANNEL-INTEGRATION.md](HELPER-CHANNEL-INTEGRATION.md).

## Firefox (Testpaket)

Player (MP4, WebM, HLS), Ladeanzeige, Spulen, Vorschaubild und Speichern im Browser arbeiten in Firefox wie in Vivaldi. Zwei Pakete:

- `dist/firefox`: die normale Fassung, ohne Kadri Helper.
- `dist/firefox-helfer` (`node tools/build.js --firefox-helfer`): **Testpaket „Kadri Firefox-Test“**, dazu Kadri Helper (koppeln, Helligkeit, Lautstärke, Downloads). Eigene Kennung, eigene Kopplung.

Beide sind nicht von Mozilla signiert. Normales Firefox nimmt sie deshalb nur vorübergehend an: am Computer `about:debugging` → „Dieser Firefox“ → „Temporäres Add-on laden“ → `manifest.json` wählen (gilt bis zum Schließen von Firefox).

Unterschiede zu Vivaldi und Chrome:

- Nichts, was eine Anmeldung braucht, läuft über den Hintergrund. Dateien genau derselben Adresse wie die Seite speichert der Browser selbst mit deiner Anmeldung, Untertitel dieser Adresse liest das Fenster selbst.
- Große Dateien (über 1080p oder über rund 5 Mbit/s) zeigt Kadri in Firefox über das Video der Seite selbst: Es wird nur einmal geladen und läuft nach dem Schließen ohne Sprung weiter. Das gilt nur, wenn die Seite nachweislich genau diese eine Datei spielt, sonst bleibt es beim eigenen Player. Der Dialog-Verstärker braucht den eigenen Player, Kadri wechselt dafür von selbst.
- Firefox lädt ein angehaltenes Video weiter. Solange Kadris eigener Player eine Datei spielt, hält Kadri deshalb das Laden des Videos auf der Seite an und gibt es beim Schließen an deiner Stelle zurück.
- Firefox auf dem Handy gibt Videobilder oft nicht zum Kopieren heraus. Vorschau und detaillierte Lupe zeigen dort deshalb ein kleines eigenes Video statt kopierter Bilder.
- Ob das Kopieren doch geht, prüft Kadri bei jedem Video selbst. Nur dann gibt es dort ein Standbild, und nur dann Vorschau und Download bei DASH-Streams, deren Adressen die Seite umschreibt.

## Für Entwickler

Siehe [ENTWICKLUNG.md](ENTWICKLUNG.md). Kurz: `node tools/build.js` baut `dist/`. `node tools/build.js --test &&
tests/run_all.sh` testet in Chromium mit geladener Erweiterung.

## Lizenz

GPL-3.0 (siehe `LICENSE`). Enthält [hls.js](https://github.com/video-dev/hls.js) unter der Apache-Lizenz 2.0
(siehe `vendor/hls.LICENSE`).
