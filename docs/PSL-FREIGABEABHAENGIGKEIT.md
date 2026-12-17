# Public Suffix List als Freigabeabhängigkeit

Seit H1 (A2-1) hängt die Sitzungsgrenze von Kadri direkt an der gebündelten Public Suffix List (PSL). Daraus folgen:

- welche Ziele zur Site eines Dokuments gehören (`pslBase`);
- welche eingebetteten fremden Teilbäume die DNR-Regel 85 sperrt (`pslBoundary(site).nested`);
- ob eine Sitzungsgrenze überhaupt darstellbar ist (`pslBoundary(site) !== null`);
- seit dem H1-Vertragsabschluss auch, ob ein Aufrufer im Inhaltsskript eine Sitzung **wünscht** (`ownSite` → `baseDomain` → `pslBase`). Dafür bettet `tools/build.js` (`pslInline`) `vendor/psl.js` byteweise in jedes `dist/*/content.js` ein. Aufrufer und Hintergrund treffen so dieselbe Site-Entscheidung (siehe `docs/handoffs/H1-CONTRACT-CLOSURE.md`).

Ist sie nicht darstellbar, lehnt Kadri einen Sitzungsauftrag vor dem ersten Netzabruf ab (siehe `docs/handoffs/H1-FINALIZATION.md`).

Eine fehlerhafte oder veraltete Liste verschiebt die Grenze, also bei jeder Erneuerung vorsichtig sein. Je nach Richtung des Fehlers gibt es zu viel Sitzung, wenn eine neue öffentliche Endung fehlt, oder unnötige Ablehnungen. **Jede Änderung an `vendor/public_suffix_list.dat` oder `vendor/psl.js` ist deshalb freigabepflichtig** und braucht die Prüfungen unten.

## Stand (gebündelt)

| | |
|---|---|
| Quelle | offizielle Liste, `https://publicsuffix.org/list/public_suffix_list.dat` (laut Dateikopf ausschließlich von dort zu beziehen) |
| Lizenz | Mozilla Public License 2.0 (`vendor/psl.LICENSE`) |
| Version / Datum | **Die Datei trägt keine Versions- oder Datumskennung.** Belegt ist nur der Zeitraum. Der jüngste Datumseintrag in den Kommentaren ist 2026-09-01; ins Repository kam die Liste mit Commit `c559dfa` (2026-10-24) und blieb seitdem unverändert. Welcher Upstream-Stand genau gebündelt ist, ist **nicht belegt** (offen, siehe unten). |
| `vendor/public_suffix_list.dat` | SHA-256 `d3e6243b51695327984abb3e2a5aa7077096867f75121e031e6a5a3840ca8bcd`, 16 560 Zeilen |
| `vendor/psl.js` | SHA-256 `525f48350c18ccb3343a491e84518eada0b94f0e54bda0697f2ae593c372703d`, erzeugt von `tools/make-psl.js`. Der Kopf nennt den Listen-Hash. |
| Regeln | 10 397, davon 10 077 normale, 312 Platzhalter (`*.`) und 8 Ausnahmen (`!`) |

## Kennzahlen (korrigiert)

Reproduzierbar mit `node tools/psl-stats.js`. Gezählt wird nach dieser Definition:

- **Site**: registrierbare Domain `s` mit `pslBase(s) === s`, für die `pslBoundary(s)` eine DNR-Grenze liefert. Endungen selbst (`github.io`) und Sites unter einer Regel `*.site` liefern `null`.
- **Sites mit eingebetteten fremden Endungen**: 155.
- **Minimale fremde Teilbäume** über alle diese Sites (Einträge in `nested`, also das, was Regel 85 sperrt): 1 168.
- **Platzhalterknoten innerhalb darstellbarer Sites** (Regeln `*.Q`, deren Knoten `Q` zu einer darstellbaren Site gehört, z. B. `compute.amazonaws.com`): 165. Sitzungsziele dort lehnt Kadri ab.

**Korrektur:** Die Zahl „842 solcher Sites“ in `docs/handoffs/H1-INTEGRATED-HARDENING.md` (Abschnitt 1) lässt sich nicht reproduzieren und wird zurückgezogen. Unter keiner der nachträglich geprüften Definitionen ergibt sich 842; die Ergebnisse waren 1 009, 454 und 385. Mit der Definition oben gilt: **155 Sites, 1 168 minimale Teilbäume**. An der Sicherheitsaussage ändert das nichts, denn die Grenze wird je Site aus der Liste berechnet und nicht aus einer Zählung.

## Neuerzeugung

1. Die Liste ausschließlich von `https://publicsuffix.org/list/public_suffix_list.dat` laden und als `vendor/public_suffix_list.dat` ablegen. Abrufdatum, Upstream-Commit (falls bekannt) und SHA-256 im Commit festhalten.
2. `node tools/make-psl.js` ausführen. Das schreibt `vendor/psl.js` mit dem Listen-Hash im Kopf neu; der Bau kopiert die Datei nur (als `psl.js` für den Hintergrund und eingebettet in `content.js`).
3. `node tools/psl-stats.js` ausführen und die Kennzahlen hier sowie in `tests/psl_release_check.js` nachführen. Abweichungen sind zu begründen: Neue Sites mit eingebetteten Endungen bedeuten neue Sperr-Teilbäume, neue Endungen neue Ablehnungen.
4. Bauen: `node tools/build.js --test --test-firefox`.

## Pflichtprüfungen bei jeder Änderung

| Prüfung | Was sie belegt |
|---|---|
| `node tests/psl_release_check.js` | Hash im Kopf = Liste; Neuerzeugung byteweise identisch; `dist/*/psl.js` = `vendor/psl.js`; `dist/*/content.js` enthält `vendor/psl.js` byteweise genau einmal; Kennzahlen = dokumentiert. Gegenprobe: eine entfernte Regel ergibt 3 FAIL; ein Bau ohne Einbettung 4 FAIL. |
| `node tests/h1p_psl_boundary_check.js` | `pslBase`/`pslBoundary`-Fälle, Sitzungsfreigabe an PSL-Grenzen |
| `node tests/h1n_bridge_boundary_check.js chrome/background.js` | Vertrag im Modell, darunter alle Platzhalterknoten innerhalb von Sites (Ablehnung ohne Abruf) |
| `node tests/guard_check.js chrome/background.js`, `node tests/guard_check.js firefox/background.js`, `node tests/ff_net_check.js firefox/background.js` | Fremd-Site-Erkennung in beiden Hintergründen |
| `tests/test_h1p_psl_boundary_ext.py` (echtes Chrome, isoliertes Netz) | DNR-Durchsetzung inklusive Weiterleitungen an PSL-Grenzen und Suffix-Dokumenten |
| `tests/test_h1n_redirect_boundary_ext.py` (echtes Chrome) | Weiterleitungsketten über Site-Grenzen |

## Offen

- **Upstream-Stand nicht belegt.** Für eine Freigabe sollte der gebündelte Hash einem Upstream-Commit des PSL-Repositorys zugeordnet werden. Diese Umgebung hatte keinen Zugriff auf publicsuffix.org; auch das PSL-Repository liegt außerhalb des zugelassenen Bereichs.
- **Kein Aktualisierungszyklus festgelegt.** Eine veraltete Liste behandelt neu registrierte private Endungen (z. B. Hosting-Plattformen) noch als Teil der Eltern-Site. Die Sitzung reicht dann über eine Grenze, die die aktuelle Liste ziehen würde.
