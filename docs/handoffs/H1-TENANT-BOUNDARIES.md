# Kadri · H1-Mandantengrenzen (Audit `41c610e`)

| | |
|---|---|
| Branch | `dev/h1-tenant-boundaries` |
| Basis | `f39e466d8454ac4153a49b2356b9d8015ebca27c`. Audit `41c610e` (`audit/h1-contract-closure-review`, **nicht** gemergt) |
| Getesteter Stand | Commit `27c4abf219faf69cfee3dff207dd65174bd39cd0` (Baum `b7a1d645…`; Code, Prüfer). Der Doku-Commit darauf ändert keinen Code. `vendor/psl.js` SHA-256 `8f5534e0…`. Neubau aus dem Commit = getesteter Bau: `dist/{test,chrome,firefox,test-firefox}` ohne Metadaten/ZIP `238c5c2b…`; `make-psl.js` erzeugt `psl.js` byteweise gleich |
| Umgebung | Linux, Chrome for Testing 158, isoliertes Netz nur mit Loopback, nur synthetische Hosts und Cookies |

**Keine Selbstfreigabe.** H1 nimmt ausschließlich die unabhängige Abnahme ab. H2/H3, P0-C, P1, DASH-Zulassung, Gates 2–4 und alle Plattform- und Freigabesperren bleiben geschlossen.

## 1. Befund und Entscheidung

Seit `f610c72` fragen die Aufrufer die gebündelte PSL. Diese kennt 5 der 34 ausdrücklich getrennten Hosting-Endungen aus `SHARED_SUFFIX` nicht: glitch.me, wordpress.com, tumblr.com, neocities.org, b-cdn.net. Für diese fünf entstand Sitzungsbedarf über Mandanten hinweg. Meine Gegenprobe (§3.2) zeigt, dass schon **vor** dem Delta auch der Hintergrund selbst `a.T → b.T` mit Sitzung ausführte, direkt wie über Weiterleitung. Das Problem lag also in der gemeinsamen Site-Definition und nicht nur bei den Aufrufern.

**Architektur: eine Regelmenge, strengere Trennung gewinnt.**

- **Einzige Quelle der Mandantenliste** bleibt `SHARED_SUFFIX` in `src/070`. Auch das Userscript ohne PSL nutzt sie.
- **`tools/make-psl.js`** übernimmt sie als zusätzliche normale Regeln (`KADRI_TENANT_SUFFIXES`) in dieselbe `vendor/psl.js`. Die PSL-Daten bleiben unverändert.
- **Längste passende Regel:** Die Auswertung wählt sie, also stets die feinere Grenze. Eine Mandantenendung kann eine PSL-Grenze nur verfeinern, nie vergröbern.
- **Selbstprüfung des Generators:** Er schreibt nichts, wenn eine PSL-Ausnahme (`!`) eine Mandantenendung aufhebt, wenn irgendeine Site gröber als nach der reinen PSL würde oder wenn eine Endung nicht trennt.
- **Durchgängigkeit:** Alle Site-Entscheidungen hängen an `pslBase`/`pslBoundary` aus genau dieser Datei:
  - Aufrufer: `ownSite`, `needsResolve`, Typprobe-Vorauswahl über das eingebettete `content.js`;
  - direkte Sitzungsentscheidung: `sessionContractRefusal`, `sessionRefusal`;
  - Weiterleitungsschutz vor dem Versand: Sperrregeln 82/85 (`boundRules`);
  - Endadressprüfung: `inSessionBoundary`;
  - Typprobe: `typeProbeRefusal`;
  - Firefox: Vertrag und Kopfzeilenschutz `onBeforeSendHeaders`;
  - Helfer-Freigabeliste.
  Eine zweite Implementierung gibt es nicht.
- **Folge für die Endung selbst:** Ein Dokument direkt auf einer Mandantenendung (z. B. `wordpress.com`) hat keine darstellbare Sitzungsgrenze mehr. Ein Sitzungswunsch wird dort vor dem Abruf abgelehnt, wie schon bei `github.io`.

Die längenbasierte Heuristik (`abc.de`) wird bewusst **nicht** zurückgeholt. Sie ist keine ausdrückliche Mandantengrenze, und der Audit bewertet die PSL-Korrektur dort als nachvollziehbar.

## 2. Diff (`f39e466..`, Code und Prüfer)

| Datei | Änderung |
|---|---|
| `tools/make-psl.js` | liest `SHARED_SUFFIX` aus `src/070`, prüft Format und Doppelte, schreibt `KADRI_TENANT_SUFFIXES` und dessen SHA-256 in den Kopf, nimmt die Liste in die Regelmenge auf; Selbstprüfung vor dem Schreiben |
| `vendor/psl.js` | neu erzeugt: PSL-Liste unverändert, zusätzlich 34 Mandantenendungen und eine Zeile `R.add` |
| `src/070`, `chrome/background.js`, `firefox/background.js` | nur Kommentare (Quelle, Pflicht zur Neuerzeugung) |
| `tests/h1p_psl_boundary_check.js` | Dichtheit, Gleichlauf und Ausdrückbarkeit jetzt über PSL **und** Mandantenregeln |
| `tests/psl_release_check.js` | Neuerzeugung bezieht `src/070` ein: Eine geänderte Liste ohne Neuerzeugung fällt auf |
| neu `tests/h1t_tenant_boundary_check.js` | Modellprüfer aller Komponenten (§3.1) |
| neu `docs/handoffs/h1-tenant-boundaries/gegenproben/mandanten_soll.py` | Browsernachweis aller 34 Endungen (§3.2) |
| `docs/PSL-FREIGABEABHAENGIGKEIT.md` | Mandantengrenzen, neuer Hash, Pflichtprüfung |

Nicht geändert: Manifeste, Berechtigungen, Helper, Wire-Protokoll, Signierung, Release-Gates, Wunschsemantik, Fehlerarten und Downloadweg aus `f610c72`.

## 3. Messungen

### 3.1 Modell am echten Code (`tests/h1t_tenant_boundary_check.js`, 28/28)

Das Orakel ist die Liste aus `src/070`, nicht `psl.js`. Für jede Endung T gilt: a.T ≠ b.T, cdn.a.T = a.T, T selbst hat keine darstellbare Grenze.

| Bereich | Fälle |
|---|---|
| **Regelquelle:** `psl.js` trägt genau die Liste aus `src/070`; alle vier `dist`-Fassungen betten dieselbe `psl.js` ein | 1 + 4 |
| **Strenge gegenüber reiner PSL:** Site und eingebettete Teilbäume nie gröber, über alle 10 397 Regeln × 3 Ebenen | 52 004 |
| **Abweichung von der reinen PSL** nur unter Mandantenendungen; wirksam neu genau für die fünf Endungen aus dem Audit | 10 |
| **Strenge gegenüber alter Heuristik:** bei allen Mandantenhosts nie gröber | 204 |
| **Aufrufer** `dist/chrome` und `dist/firefox`: `ownSite`/`needsResolve` | je 102, dazu 4 Gegenkontrollen |
| **Chrome direkt:** 6 Zwecke × 34, Sitzung a.T → b.T abgelehnt „andere Site“ | 204 |
| **Chrome direkt:** ausdrücklich anonym zulässig (Gegenkontrolle) | 204 |
| **Chrome direkt:** a.T → cdn.a.T mit Sitzung, `sessionAllowed` (Positivkontrolle) | 204 |
| **Chrome:** Dokument auf T → keine Sitzung | 68 |
| **Chrome, Sperrregeln vor dem Versand:** b.T, T und x.b.T gesperrt; a.T und cdn.a.T frei; Regeln für T verweigert | 68 |
| **Chrome:** Endadressprüfung (34), Typprobe (34) | 68 |
| **Chrome Gegenkontrollen:** kadri-a.test, bbc.co.uk, abc.de mit Sitzung; eu.org getrennt | 4 |
| **Firefox:** Vertrag (68), Kopfzeilenschutz bei Weiterleitung – Cookie nur im eigenen Mandanten (34) | 102 |

Daneben:
- `h1p_psl_boundary_check`: 18/18. Die Dichtheit gilt über 52 471 Prüfhosts, vorher 52 446; die 25 neuen Prüfhosts liegen unter den Mandantenregeln.
- `psl_release_check`: 13/13. Die Kennzahlen 155 / 1 168 / 165 sind unverändert, die Mandantenregeln erzeugen keine neuen eingebetteten Teilbäume.

### 3.2 Echter Browser, alle 34 Endungen (`mandanten_soll.py`, a2-Fixtures aus `eb50d21`)

Dokument a.T, Host-Cookies auf a.T, cdn.a.T und b.T. Jede Messung hat eine eigene Marke beim Server, am Ende werden alle Marken nachgezählt. Je Endung wird vorab geprüft, dass eine Kontrollnavigation zu b.T das Cookie trägt. Ohne diese Vorbedingung wäre ein Abfluss unsichtbar, der Fall wäre INVALID.

| Fall | Soll |
|---|---|
| D1 Sitzungswunsch a.T → b.T | abgelehnt „andere Site“, Fehlerart session, 0 Anfragen |
| D2 ausdrücklich anonym a.T → b.T | 200, 1 Anfrage ohne Cookies |
| D3 Sitzung a.T → cdn.a.T | 200, mit Cookie |
| W1 / W2 Sitzung a.T/r → b.T bzw. → T | Start 1 mit Cookie, **Ziel 0**, Fehlerart boundary |
| W3 Sitzung a.T/r → cdn.a.T | Start und Ziel mit Cookie, 200 |
| W4 anonym a.T/r → b.T | Start und Ziel ohne Cookies, 200 |
| E1 Dokument auf T | abgelehnt „Sitzungsgrenze nicht darstellbar“, 0 Anfragen |

Gegenkontrollen: normale Site mit Sitzung, direkt wie mit Weiterleitung; `eu.org` abgelehnt.

| Stand | Ergebnis |
|---|---|
| **neu** | **277 OK / 0 FAIL / 0 INVALID**, Nachzählung von 412 Marken ohne Abweichung, Exit 0 |
| alter Kandidat `f39e466` (Gegenprobe) | 256 OK / **21 FAIL**, Exit 1: genau die fünf Endungen mit D1, W1, W2 und E1 (Cookie an b.T bzw. T gesendet) sowie die Nachzählung. Die 29 übrigen Endungen bestehen auch dort |

### 3.3 Vergleichsmatrix des Audits (`vergleich.py sites`, unverändert)

| Stand (Basis jeweils `f5616285`) | Ergebnis |
|---|---|
| **neu** | **28/28, Exit 0**: abc.de mit Sitzung (bewusst), eu.org und die fünf Gruppen ohne Ziel-Cookie, jede gespeicherte Datei byteweise gleich dem Clip |
| `f39e466` (Kontrolle der Umgebung) | 18/28, Exit 1, genau die zehn FAILs des Audits |

Aus dem Audit zusätzlich unverändert ausgeführt:
- `modell.js` meldet „explicit groups 34 now same site **0**“, im Audit waren es 5.
- `vergleich.py range` besteht 8/8.

### 3.4 Mutationen (10 von 10 erkannt)

| Mutation | erkannt von |
|---|---|
| T1 Mandantenregeln aus `psl.js` entfernt (= Stand `f39e466`) | h1t, psl_release |
| T2 eine Endung nur in `psl.js` gestrichen | h1t, psl_release |
| T3 Inhaltsskript ohne Mandantenregeln | h1t, psl_release |
| T4 Hintergrund-`psl.js` ohne Mandantenregeln | h1t, psl_release |
| T5 Chrome `baseDomain` fasst Mandanten zusammen | h1t, h1p |
| T6 `inSessionBoundary` ohne Site-Vergleich | h1t |
| T7 Firefox fasst Mandanten zusammen | h1t |
| T8 Aufrufer ohne PSL (alte Längenregel) | h1t, download_soll |
| T9 Generator: PSL-Regel vor Mandantenregel | Generator bricht ab |
| G1 PSL-Ausnahme `!glitch.me` | Generator bricht ab |

### 3.5 Gezielte Regression

Auswahlgrund: Das Delta ändert nur die Regelmenge der Site-Entscheidung. §3.1 belegt, dass sich Ergebnisse ausschließlich unter Mandantenendungen ändern. Wiederholt wurden deshalb nur Prüfer mit Site-, Sitzungs- oder PSL-Bezug.

- **Node:** alle 38 `tests/*_check.js` Exit 0, dazu Firefox-Varianten guard 21, h1n 44, h1_bridge_context 207 sowie download_soll 33/33. Darunter h1n 374, h1_bridge_context 213, type_probe 58, guard 27, ff_net 19, Vertraulichkeit PASS.
- **Browser:**
  - Hier speichern 19/19, PSL-Grenze 143/143, Cookie-Kontexte 130/130;
  - Weiterleitungsgrenze 300/300 (IPv6 wie bisher „NICHT GEMESSEN“, quittiert);
  - Weiterleitung über die UI 25/25, Typprobe-UI 35/35;
  - Sollmatrix des Vertragsabschlusses 82/82, g7 (Produkt-UI an PSL-Grenzen) 8/8.

**Weiter gültig, nicht wiederholt:** BFCache-Ausnahme (45 OK / 9 INVALID), Relais 21/21, Diagnose-Reset 8/8, g1/g1b und die übrigen Programme aus `h1-contract-closure/ergebnisse`. Das Delta ändert für Hosts außerhalb der 34 Endungen keine Site-Entscheidung (§3.1); diese Programme nutzen keine der fünf neu wirksamen Endungen. Die beiden geschlossenen Blocker aus `619d387` sind nicht berührt: Sollmatrix 82/82, Hier speichern 19/19, h1n 374/374.

## 4. Funktionseinbußen

- Ein Dokument direkt auf glitch.me, wordpress.com, tumblr.com, neocities.org oder b-cdn.net (auch `www.` gegenüber `media.` derselben Endung) bekommt keine gemeinsame Sitzung mehr. Sitzung gibt es nur innerhalb des eigenen Mandanten. Fremde Mandanten laden ausdrücklich anonym oder werden abgelehnt.
- Das gilt bewusst auch dort, wo ein Betreiber alle Unterdomains selbst betreibt. Einzelne Ausnahmen bräuchten eine begründete Freigabe, derzeit gibt es keine.

## 5. Einschränkungen und Restrisiken

- Die Liste der 34 ist eine Produktentscheidung, keine vollständige Liste von Hosting-Anbietern. Neue Plattformen brauchen PSL-Aktualität (Freigabebedingung, offen) oder einen Listeneintrag mit Neuerzeugung.
- `KADRI_TENANT_SUFFIXES` gilt nur für normale Regeln. Platzhalter- oder Ausnahmeformen sind bewusst nicht vorgesehen; der Generator verlangt einfache Endungen.
- Der Hinweis „kein Abruf“ nach Porttrennung mit bereits empfangenem Kopf (Audit, kosmetisch) bleibt unverändert und eine separate Aufgabe. Dasselbe gilt für Performance und Größe der eingebetteten PSL (+1 038 Byte durch Liste und Kopf).
- Nicht gemessen: andere Browserversionen, Firefox-Laufzeit, physische Geräte, allgemeines IPv6.
- Backlog unverändert: `test_redirect` 22/25 und weitere Altfehler.

## 6. Reproduktion

Aus der Repositorywurzel. Werkzeuge liegen unter [`h1-tenant-boundaries/ergebnisse/werkzeuge/`](h1-tenant-boundaries/ergebnisse/werkzeuge/); die Platzhalter `<scratch>` und `<pruefer>` anpassen.

```
node tools/make-psl.js && node tools/build.js --test --test-firefox
node tests/h1t_tenant_boundary_check.js
node tests/psl_release_check.js && node tests/h1p_psl_boundary_check.js
A2_EXT=$PWD/dist/test <ns_a2.sh> python3 -u docs/handoffs/h1-tenant-boundaries/gegenproben/mandanten_soll.py
KADRI_EXT=$PWD/dist/test BASE_EXT=<f5616285>/dist/test PYTHONPATH=$PWD/tests <ns_v.sh> python3 -u <audit>/vergleich.py sites
python3 <mut4.py>
```

Nachweise: [`h1-tenant-boundaries/ergebnisse/`](h1-tenant-boundaries/ergebnisse/).
