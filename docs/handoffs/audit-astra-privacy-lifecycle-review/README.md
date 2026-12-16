# Prüfnachweise – unabhängige Prüfung von Astras Datenschutz- und Lifecycle-Paket

Gehört zu [INDEPENDENT-REVIEW-ASTRA-PRIVACY-LIFECYCLE.md](../INDEPENDENT-REVIEW-ASTRA-PRIVACY-LIFECYCLE.md).
Geprüfter Stand: `dev/privacy-lifecycle` @ `5ed05838c85f6e1ff675f5696b78d6413293535d` (Produkt `b67624e`, Prüfstand `a6e734b`),
Basis `8108afd866edf2d180d373acc0c4a64568a9bc70`. Alle Läufe in dieser Prüfung selbst ausgeführt, aus einem frischen Klon,
je Stand in einem eigenen Worktree mit frischem `node tools/build.js --test`. Keine Datei aus Astras Übergabe wird hier
als eigene Ausführung ausgegeben.

## Inhalt

| Pfad | Inhalt |
|---|---|
| `ergebnisse/00-umgebung.txt` | Werkzeugversionen, Abweichungen zu Astras Umgebung, gepinnte Helper-/Player-Hashes |
| `ergebnisse/01-identitaet-integritaet.txt` | Ausgabe aller Identitäts-, Prüfsummen-, Diff-, ZIP- und Baumprüfungen |
| `ergebnisse/02-build-identitaet.txt` | Hashes der gebauten Fassungen (Basis/Spitze, Produkt/Test), Unterschiede, Unverändertheit nach den Läufen |
| `ergebnisse/10-entwicklerpruefer/` | Astras neue Prüfer an der Spitze und an der Basis (`base-*`) |
| `ergebnisse/11-abschlusslauf/` | die acht Python-Programme des Abschlusslaufs (111/111) |
| `ergebnisse/12-node/` | alle 35 `tests/*check.js` sowie die zwei Firefox-Modellläufe (`ff-h1.log`, `ff-h1n.log`) |
| `ergebnisse/20-eigene/` | eigene funktionale Prüfungen (Spitze und Basis, Produkt- und Testfassung), echter BFCache, URL-Grenzfälle |
| `ergebnisse/30-regression/` | Vollsuite (71 Programme), Basisvergleich der nicht grünen Programme, MP4-Einzellauf, Matrix 346/p1/r2, H1-Wiederholungen, Kanal/Helper/Fixtures |
| `pruefer/` | eigene Prüfprogramme und die zwei Browserstarter (Netz nur Loopback) |
| `SHA256SUMS` | Prüfsummen aller Dateien dieses Ordners und des Berichts |

## Eigene Prüfprogramme

- `pruefer/own_diag_checks.py` – 28 Zusicherungen (Produktfassung 24, Testfassung zusätzlich Player/Vollbild). Beobachtung
  ausschließlich von außen: CDP-DOM mit `pierce` (auch geschlossenes Shadow-DOM), `DOM.getNodeForLocation` als Treffertest,
  echte Playwright-Maus und -Tastatur, `navigator.clipboard.readText()` des Testprofils. **Einzige Fehlerinjektion:** OWN-C3/C4
  verzögern im isolierten Inhaltsskript-Kontext `navigator.clipboard.writeText` (Plattform-API) und rufen danach die echte API
  auf; Produktlogik wird nicht ersetzt. OWN-H2 schließt den Player in der Testfassung als **Vorbedingung** synthetisch (wie
  `tests/test_basic.py`), weil der offene Dialog den Schließen-Knopf des Players verdeckt; geprüft wird Kadris Aufräumen.
- `pruefer/own_bfcache_check.py` – echte Navigation und echtes Zurück mit BFCache-Wiederherstellung (`pageshow.persisted`).
  Dafür entfernt `pruefer/kadri-chromium-bfcache` nur Playwrights Schalter `--disable-back-forward-cache`, und der eigene
  Testserver sendet kein `Cache-Control: no-store` (beides verhindert sonst jede BFCache-Wiederherstellung).
- `pruefer/url_edge_check.js` – echte Funktionen aus `src/280` (`diagUrl`, `urlTail`, `typeShort`, `maskUrls`) mit
  synthetischen `PRIV*`-Platzhaltern; `mediaTypeOf` wird als Typbeleg vorgegeben (Anzeigeprüfung, keine Freigabe).

Aufruf (Spitze bzw. Basis jeweils mit eigenem Worktree und gebauter `dist/`):

```bash
export KADRI_CHROMIUM=<pfad>/kadri-chromium   # Starter aus pruefer/, Chromium-Pfad anpassen
OWN_MODE=prod xvfb-run -a python3 pruefer/own_diag_checks.py <worktree>/tests
OWN_MODE=test xvfb-run -a python3 pruefer/own_diag_checks.py <worktree>/tests
KADRI_CHROMIUM=<pfad>/kadri-chromium-bfcache OWN_MODE=prod xvfb-run -a python3 pruefer/own_bfcache_check.py <worktree>/tests
node pruefer/url_edge_check.js <worktree>/src/280-diagnose.js
```

## Bearbeitung der Rohprotokolle

Die Protokolle sind die Ausgaben der Läufe mit genau zwei Bereinigungen, beide vor dem Push:
1. lokale Pfade ersetzt: `<SCRATCH>` (Arbeitsverzeichnis), `<TIP>`/`<BASE>` (Worktrees), `<HOME>`, `<ROOT>`;
2. Zeilen `Picked up JAVA_TOOL_OPTIONS …` / `Picked up _JAVA_OPTIONS …` entfernt (Echo der Container-Proxykonfiguration
   durch die JVM; kein Prüfinhalt).

Keine `OK`/`FAIL`/`INVALID`/`ERGEBNIS`/`STATUS`-Zeile wurde verändert. Alle Adressen, Cookies und Kennungen in den
Protokollen sind synthetisch (Loopback-Testserver, `*.test`, `cdn.example.org`, Platzhalter `PRIV*`). Es wurden keine
realen Nutzerberichte, Konten, Zugangsdaten oder externen Ziele verwendet.

## Prüfsummen

```bash
cd docs/handoffs/audit-astra-privacy-lifecycle-review && sha256sum -c SHA256SUMS
```
