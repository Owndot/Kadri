# Kadri · Bedienung und Integrationsreife

**Übernahmekandidat für die gemeinsame Integration. H1 bleibt NO-GO.**
Basis `4794dced666567a5ed759a49b6b04b433e13542e`, Audit `ccff1f7` nur gelesen.
Die v2-Abnahme für Desktop-Chromium gilt weiter. P0-A/P0-B, Plattformgrenzen,
DASH-Zulassung und Gates 2–4 bleiben unverändert.

## Änderungen und Grenzen

- **R-1 und R-5 · `84e11bd`**. Fehlt die Clipboard-API oder lehnt sie ab, zeigt Kadri den
  ausdrücklich angeforderten Link bzw. die anonyme Kurzdiagnose markiert im geschlossenen
  Shadow-DOM. Kein Seitenfeld, kein automatischer Vollbericht, keine Erfolgszusage für
  manuelles Kopieren. Auch Frame-Kurzdiagnosen verwenden diesen Pfad. Ohne Auswahlmenü oder
  Tastatur kann das Kopieren auf einem Gerät unmöglich bleiben. Links können sensible Parameter enthalten.
- Derselbe Kontext schützt laufende Kopien und den Dialog. Ein neuer Seiten-, Medien- oder
  Playerzustand verwirft alte Auswahlen. Die Linkfreigabe wird auch beim manuellen Kopierereignis
  geprüft. Ein erster Test zeigte, dass Kadris Download-Menü beim Schließen selbst zurücknavigiert.
  Nur die Rückkehr vom eigenen Eintrag zur selben Adresse bleibt für die Linkauswahl folgenlos.
  Beim Zusammenführen `090`, `105` und `280` gemeinsam prüfen. Die Sperre unterscheidet
  laufenden Auftrag und offenen Dialog. Eine frühere Linkkopie erhält ihre eigene Rückmeldung.
- **Player · `a7bdf30`**. Bei v2 blieb der Tastaturfokus auf „Mehr“, Escape ließ das Menü offen
  und versteckte Zeilen blieben fokussierbar. Jetzt führen Pfeile, Pos1 und Ende durch das Menü.
  Escape geht eine Ebene zurück, Tab verlässt das Menü. Der Fokus bleibt beim Umschalten einer
  Einstellung auf der Zeile. Die Steuerung bleibt bei Tastaturfokus sichtbar.
  Die Zurücktaste im Menü und die Zeilen erreichen wie beim Download-Menü mindestens 48 CSS-Pixel
  (zuvor 40 bzw. 46). Das kann auf kleinen Displays mehr Scrollen erfordern.
- **R-4**. Die Hinweise zum rein lesenden Quellabgleich sind korrigiert. Im Buildskript
  änderte sich nur ein Kommentar. Keine Änderung an Netzpfaden, Rechten, Helper oder Protokoll.

## Prüfnachweis

Linux, Chrome for Testing 151.0.7922.34, mobile Playwright-Emulation 1.62.0,
Python 3.12.14, Node 24.22.3. Lokale synthetische Medien, isolierte Browserprofile.
Desktop-Helper aus Pin `6e553fcb82b437ce0be487233dd35f41958bade6`.
Der Build mit `node tools/build.js --test` erzeugte Chrome, Firefox und die offene Chrome-Testfassung.

| Geprüfter Pfad | Tatsächliches Ergebnis |
|---|---|
| Kopieren | `test_diag_privacy` 49/49, `test_diag_prod_ext` 13/13. Strg+C und Rücklesen des echten Inhalts, HTTP ohne API, Ablehnung, verspätete Antwort, Wechsel, Vollbild, keine Ersatzfelder. |
| Player | `test_player_menu_access` 18/18 einschließlich 320 × 480 und 480 × 300, `test_basic` 7/7, `test_menu` 7/7. |
| Freigabe, Frames und Download-Menü | `test_p0a_page_link_budget` 13/13 einschließlich später MPD-Sperre, `test_p0a_frame_share_lifecycle` 20/20, `test_frame_ui` 61/61, `test_dl_sheet` 41/41. |
| Schutz und lokale Netze | `test_guard` 61/61, `test_lan` 5/5. Insgesamt 295/295 in elf Python-Programmen. |
| Zusätzliche Auditprüfer | `own_v2_checks.py` aus `ccff1f7` mit `OWN_MODE/OWN_PART` prod/clip 22/22, prod/life 13/13, test/player 5/5. `own_bfcache_check.py` aus `75c29bf` je 3/3 in Produkt und Test mit echtem `pageshow.persisted`. |
| Node | 12/12 ausgewählte Programme mit Exit 0. |

Die alten HTTP-Erwartungen „Kopieren nicht möglich“ aus dem Audit ersetzt der positive
R-1-Nachweis im Repository. Der frühere Frame-Abbruch lag am gesperrten Zwischenframe
auf `127.0.0.2`. Die bekannten v1/v2-Befunde zu `test_dash_msg`, `test_fbown` und
`test_redirect` wurden hier nicht neu bewertet. Die Auswahl deckt die geänderten Kopier-,
Menü- und Lifecycle-Pfade ab. Keine Wiederholung der Vollsuite oder Playermatrix.

Für eine Wiederholung `KADRI_CHROMIUM` auf den Testbrowser und `HELPER_HOST_DIR` auf den
gebauten Desktop-Harness setzen. Die Programme oben mit Endung `.py` seriell über
`TESTS` und `bash tests/run_all.sh` starten. Localhost und beide Loopback-Adressen
`127.0.0.1`, `127.0.0.2` zulassen. Die Auditprüfer erhalten den absoluten Pfad zu `tests/`.
Für BFCache den Playwright-Schalter `--disable-back-forward-cache` im Starter entfernen.

```bash
for name in dash_diag dash_evidence_contract dash_fresh dash_message diag_privacy dl_sheet_unit \
            download_diag frame_ui_result frame_ui_rid referrer frame_ui_relay player_priority
do
  node "tests/${name}_check.js" || exit 1
done
```

## Geräte-Checkliste für die Integration

**Status heute** · Desktop-Chromium mit mobiler Emulation geprüft. Samsung/Android,
Vivaldi und echter Firefox ungeprüft. Auf Samsung mit Vivaldi nur den später freigegebenen
Integrationsbuild in einem leeren Testprofil verwenden. Firefox bleibt gesperrt. Erst bei
separater Freigabe nur unterstützte Player- und Kopierfälle prüfen, ohne Helper-Kanal.

Im isolierten Test-WLAN die eigene lokale Testadresse als `TEST_IP` setzen.
Der folgende Aufruf stellt nur zwei synthetische Dateien bereit. Die Bedienelemente
erlauben das Einschalten des Tons auf dem Gerät.

```bash
site=$(mktemp -d) || exit 1
cp tests/web/clip.webm "$site/"
sed 's/<video /<video controls /' tests/web/direct.html > "$site/direct.html"
python3 -m http.server 8790 --bind "${TEST_IP:?Lokale Testadresse setzen}" --directory "$site"
```

Pro Fall Gerät, OS, Browser, Commit und **bestanden / fehlgeschlagen / ungeprüft** erfassen.
Fehlende Voraussetzungen als ungeprüft markieren. Keine Diagnoseinhalte oder echten Links protokollieren.

- [ ] **Start**. Auf dem Gerät `http://<TEST_IP>:8790/direct.html` öffnen, Wiedergabe und Ton
  einschalten. Kadri-Knopf erscheint. Antippen öffnet den Player mit laufendem Video.
- [ ] **Touch**. „Mehr“ → „Einstellungen“ hochkant und quer öffnen. Zur letzten Zeile scrollen,
  ohne sie auszulösen. Zeile und Rückpfeil bleiben erreichbar. Rückpfeil führt zum Hauptmenü.
- [ ] **Link**. „Mehr“ → „Link teilen“. Bei fehlender API erscheint nur der markierte
  Seitenlink. Lange drücken, „Kopieren“, in eine lokale Testnotiz einfügen und vergleichen.
  Öffnet sich das System-Teilen, abbrechen. Diesen Fall getrennt vom manuellen Weg erfassen.
- [ ] **Kurzdiagnose**. Player schließen, Video mit Ton abspielen, Kadri-Knopf lange drücken.
  Im manuellen Fall die Auswahl kopieren und einfügen. Erwartet wird nur die anonyme Fassung
  ohne Host, Pfad oder Dateinamen. Kein automatischer Vollbericht.
- [ ] **Wechsel**. Bei offener Auswahl neu laden und den Player erneut öffnen. Kein alter
  Text bleibt sichtbar. Auf einer sicheren lokalen Testherkunft die automatische Kopie durch
  Einfügen kontrollieren. Eine Erfolgsmeldung darf erst nach bestätigtem Schreiben erscheinen.
- [ ] **Tastatur, falls vorhanden**. „Mehr“ fokussieren, Enter, Ende, Enter, zweimal Escape.
  Fokus erst im Menü, dann in den Einstellungen, zuletzt auf „Mehr“. Testserver mit Strg+C stoppen.

**Offen** bleiben die gemeinsame Vollregression, Geräte- und Sicherheitsabnahme,
R-2 (konservative Invalidierung), R-3 (ausbleibende Browserantwort), F-08 (lesende
Quellenauswertung) und F-11 (unbekannter Container). Bereits abgeschickte Kopien
kann Kadri weiterhin nicht zurückrufen.
