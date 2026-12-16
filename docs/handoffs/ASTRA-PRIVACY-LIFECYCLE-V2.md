# Kadri · Übergabe Datenschutz und Lifecycle v2

**Übernahmekandidat zur unabhängigen Prüfung. H1 bleibt NO-GO gemäß `eb50d21`.**
P0-A/P0-B, gesperrte Plattformen und Gates 2–4 bleiben unverändert. Keine Freigabe.

`dev/privacy-lifecycle-v2` beginnt direkt bei `5ed05838c85f6e1ff675f5696b78d6413293535d`.
[Architektur v1](../diagnose-datenschutz.md) und [unabhängige Prüfung am Auditref](https://github.com/Owndot/Kadri/blob/75c29bf980ea896d2a504c260694258d128c535e/docs/handoffs/INDEPENDENT-REVIEW-ASTRA-PRIVACY-LIFECYCLE.md)
bilden die Grundlage. `8421dd2` schützt den Quellabgleich, `4fb898d` enthält die Produktänderungen und Tests.
`e55764f` ergänzt ausschließlich die Prüfung der umgekehrten Kopierreihenfolge.
Der Auditbranch wurde nur gelesen.

## Entscheidungen und Befunde

- **F-01, F-06 · Zwischenablage.** Eine gemeinsame Sperre pro Dokument schützt Dialog,
  Langdruck, Frame-Relay und Links. Nur eine echte Auswahl per Klick oder Tastatur löst die Vollkopie aus.
  Währenddessen bleibt der Wechsel zur anonymen Fassung möglich. Diese eine vorgemerkte Kopie
  startet erst nach Abschluss und nur bei weiterhin gültiger Auswahl. Eine Komplettsperre
  würde diesen Wechsel verhindern, eine allgemeine Warteschlange könnte Volltexte nachsenden.
  Erst die Bestätigung der anonymen Kopie erzeugt deren Erfolgsmeldung.
- Die Sperre überlebt Wiederöffnen und Playerwechsel. Ohne Browserantwort bleibt sie bestehen.
  Schließen verwirft Vormerkungen. Bereits übergebene Schreibvorgänge können noch abschließen.
  Keine Löschung oder Kontrolle über andere Dokumente und Programme. Verweigert der Browser
  den Zugriff, etwa wegen abgelaufener Nutzeraktivierung, bleibt der Text zur manuellen Kopie
  markiert. Die Warnung nennt eine mögliche Vollfassung in der Zwischenablage. Außerhalb des
  Dialogs entfällt das öffentliche Ersatzfeld samt `execCommand` auch für Links. Bei offener
  Diagnose oder fehlender API melden Kurzbefehle einen Fehler.
- **F-02 · Gültigkeit.** Navigation, Verlauf und Medienwechsel leeren Feld und Kopierstatus.
  Die nächste Auswahl erzeugt einen frischen Bericht. Playeraufbau, Abbau und `pagehide`
  schließen den Dialog. Nur die Sitzung beobachtet Navigation und die betroffenen Videos.
  Der vorhandene 400-ms-Takt und eine Kontrolle vor der Folgekopie ergänzen Ereignisse,
  etwa bei `pushState` ohne Navigation API. Bis zur nächsten sichtbaren Prüfung kann die
  Anzeige nachlaufen. Kein zusätzlicher Timer, History-Patch oder laufender DOM-Scan.
- **F-03, F-09 · Bedienung.** Benannter, nichtmodaler Dialog mit beschriftetem Feld,
  Fokus beim Öffnen und Schließen, Tab und Escape. Im Vollbild bleibt der Schließen-Knopf
  des entsperrten Players erreichbar. Der Dialog kann weitere Bedienelemente überdecken.
- **F-07, F-10, F-12 · Daten.** Warnung vor Hosts, Pfaden und IDs vor der Vollkopie.
  Die Browserzeile enthält Familie, Hauptversion und ggf. Android. Pfadenden wiederholen
  den Host nicht. Synthetische Marker prüfen jede Ausgabezeile in VM und Produkt.
  Freitextmaskierung bleibt heuristisch. Neue URL-Felder vor der Kürzung über `diagUrl` führen.
- **F-05 · Wartung.** `tools/sync-src.sh` vergleicht ausschließlich Namen und Bytes.
  Auch gleiche Dateinamen können lokale Weiterentwicklungen enthalten. Die Übernahme
  erfordert jetzt Handarbeit. Gegen den Helper-Pin unterscheiden sich 20 Teile,
  8 gibt es nur in Kadri und 1 nur im Helper.
- **Zurückgestellt.** F-08 betrifft lokale Registry-Aktualisierungen über
  `pageDlOptions → playerSources → resolve`. Ein reiner Registry-Auszug könnte aktuelle
  Menügründe auslassen. Zuerst gemeinsame Auswertung und Beobachtung trennen, dann Bindung,
  Frische und Menügleichheit prüfen. Bei F-11 bleibt der Container ohne Endung `?`.
  Die Evidenz `file` belegt nur eine Datei. Beides später getrennt anzeigen.

## F-04 · Nachweise

Linux x86-64, Node 24.22.3, Python 3.12.14, Playwright 1.62.0, Chrome for Testing
151.0.7922.34 mit frischen Profilen. Lokale synthetische Medien und Loopback-Server.
Desktop-Helper aus dem unveränderten Pin `6e553fcb82b437ce0be487233dd35f41958bade6`
mit Java 21 und Rust 1.97.0. Kein echtes Android-Gerät und kein Firefox-Lauf.

| Prüfung | Ergebnis |
|---|---|
| Gegenproben | Auf v1 scheiterten OWN-C3 und OWN-F1 (22/24, G1 separat). Der neue Produktprüfer erreicht auf `8108afd` 5/8, auf `5ed0583` 6/8 und auf v2 8/8. Die ursprünglichen vier Prüfungen bleiben erhalten. |
| Eigene Diagnose | `test_diag_privacy.py` 37/37 mit steuerbaren Antworten, Tastatur, History, Medienwechsel, Player und fehlender API. `test_diag_prod_ext.py` 8/8 mit geschlossenem Shadow-DOM und echter Zwischenablage. |
| Unabhängige Prüfer | URL 34/34. `own_bfcache_check.py` je 3/3 in Produkt und Test mit echtem `pageshow.persisted`, entferntem und geleertem Feld sowie Wiederöffnen. |
| Kopieren und Navigation | `own_diag_checks.py` mit cachefähigem Server und angepasstem Wartepunkt 25/25 im Produkt und 29/29 im Testbuild. Im Leerlauf, beim Öffnen, bei Vollkopie und anonymer Kopie je 0 HTTP-Anfragen im Messfenster von 1,5 s. |
| Ausgewählte Regression | `test_basic` 7/7, `test_detect` 4/4, `test_streams` 5/5, `test_guard` 61/61, `test_menu` 7/7, `test_h1_trusted_tap_ext` 10/10, `test_p0a_page_link_budget` 12/12, `test_p0a_frame_share_lifecycle` 20/20. |
| Frame und Helper | `test_frame_ui` 61/61 einschließlich Langdruck, Relay, Verschachtelung und HLS. `test_mp4` 143/143 am finalen Produktstand. Ein vorausgehender Entwicklungslauf erreichte ebenfalls 143/143. |
| Build und Node | Alle 35 Programme in `tests/*check.js` mit Exit 0, darunter die Artefaktwächter 26/26 und 28/28. Zusätzliche Firefox-Modelle H1 200/200 und H1N 20/20. ZIP-Inhalte gegen entpackte Ausgaben geprüft. Gegen v1 änderte sich nur `content.js` in Chrome (30 Dateien) und Firefox (20 Dateien). |
| Sync | `bash tests/sync_src_check.sh` 8/8 in temporären Verzeichnissen inklusive falschem Pfad, fehlenden und abweichenden Dateien, Symlink und leerem Baum. Gegenprobe mit einer Kopie des alten Skripts stoppt im ersten Fall wegen veränderter Dateien. |

### Nicht grüne Läufe und Abgrenzung

- Mit unverändertem `own_diag_checks.py` je ein offenes OWN-G1 wegen `no-store` (Exit 2,
  Produkt 24/24, Testbuild 28/28 ausgeführt). Mit cachefähigen Antworten wartete Playwright
  bei beiden Wiederholungen erfolglos auf ein neues `load` nach Zurück. Beide Läufe sind
  ungültig. Die vollständigen Wiederholungen oben nutzten auf separaten lokalen Ports
  dieselbe Serverkonfiguration wie `own_bfcache_check.py` und in OWN-G ausschließlich
  `pg.go_back(wait_until="commit")`. Sämtliche Assertions, insbesondere `pageshow.persisted`,
  blieben erhalten.
- In einem abgebrochenen Testlauf erwartete OWN-C2 bei zwei schnellen Klicks eine Vollkopie,
  obwohl die anonyme Kopie aktiv bleiben kann. Während der Sperre ist die Vollauswahl
  deaktiviert. Status und Zwischenablage blieben anonym. Die ergänzte
  kontrollierte Prüfung belegt die Sperre, den ausbleibenden Folgeschreibvorgang und den
  erneuten echten Klick nach Abschluss.
- Der erste Frame-Lauf brach wie im Audit nach 29 erfolgreichen Prüfungen mit `IndexError`
  bei `/f/mid.html` ab. Der isolierte Browserstarter erlaubte nur `localhost` und `127.0.0.1`.
  Im vollständigen Lauf wurde auch `127.0.0.2` für den lokalen Zwischenframe zugelassen.
  Test und Assertions blieben unverändert.
- `test_dash_msg` bleibt bei 20/23. Alle Einzelergebnisse entsprechen dem lokalen
  v1-Gegenlauf. Die drei Fehler zur zeitlichen Bindung, Manifesteinordnung und Netzwerkzeile
  stimmen auch mit dem Audit der Basis überein. Die Prüfung auf Adressen in der anonymen
  Ausgabe bestand in beiden Szenarien. Die übrigen nicht grünen Auditprogramme `test_fbown` (11/13) und
  `test_redirect` (22/25) wurden hier nicht erneut ausgeführt. Das historische Ergebnis
  1750/1758 bleibt unverändert.

Die zwölf erfolgreichen Python-Programme umfassen 375 Prüfungen.
Der DASH-Lauf, die unabhängigen Prüfer und Wiederholungen sind darin nicht enthalten.

## Wiederholung und Integration

Mit `node tools/build.js --test` bauen. `KADRI_CHROMIUM` auf den Testbrowser und
`HELPER_HOST_DIR` auf die Ausgabe von `tests/java/channel/build.sh` des Pins setzen.
Die Python-Programme einzeln oder über `TESTS` mit `bash tests/run_all.sh` seriell ausführen.
Die Prüfer aus `docs/handoffs/audit-astra-privacy-lifecycle-review/pruefer/` am Auditref
verwenden. Für beide Python-Prüfer `OWN_MODE=prod` bzw. `test` und den absoluten Pfad zu
`tests/` als Argument angeben. Für BFCache wie im Audit den Playwright-Schalter
`--disable-back-forward-cache` im Browserstarter entfernen. Der URL-Prüfer erhält `src/280-diagnose.js`.
Für `tests/*check.js` die Programme mit Node aufrufen, `guard_check.js` mit
`chrome/background.js`, `ff_net_check.js` mit `firefox/background.js`, alle übrigen ohne
Argumente. Zusätzlich `h1_bridge_context_check.js` und `h1n_bridge_boundary_check.js`
mit `firefox/background.js` ausführen.

Bei der Integration die gemeinsamen Einstiegspunkte in `090`, `100`, `110`, `130` und `280`
mit parallelen Änderungen abgleichen. Die Diagnose ignoriert abgetrennte Videoelemente.
Quellenauswahl, Registry, Netzwerk, Rechte, Helper und Protokoll blieben unverändert.
Deshalb wurden Vollsuite und Playermatrix aus dem Audit hier nicht vollständig wiederholt.
Vor gemeinsamer Abnahme Vollregression, Matrix und Geräteprüfung
nachholen und H1 gesondert bewerten.
