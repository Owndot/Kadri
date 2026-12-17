# H1-Abnahme der Mandantengrenzen

**H1 Desktop-Chromium PASS · Beginn H2/H3 GO für die Entwicklung.** Der letzte Blocker aus dem [Vor-Audit](https://github.com/Owndot/Kadri/blob/41c610ef49fd8e411a5773322da1725063873e68/docs/handoffs/INDEPENDENT-REVIEW-H1-CONTRACT-CLOSURE.md) ist geschlossen. Keine Produkt-, Plattform- oder Releasefreigabe.

Geprüft wurde `dev/h1-tenant-boundaries` bei `9f0502fe22b7f0ccd5994f4b842df95ad3c64356` gegen `f39e466d8454ac4153a49b2356b9d8015ebca27c`. Auf den Code- und Testcommit `27c4abf` folgt nur Dokumentation mit Nachweisen. Eigener Bau und [Entwicklerbericht](H1-TENANT-BOUNDARIES.md) stimmen im Hash der vier Ausgaben überein. [Messwerte](audit-h1-tenant-boundaries-review/messwerte.txt) · [Reproduktion](audit-h1-tenant-boundaries-review/README.md)

## Warum keine Sitzungsgrenze weiter wird

Der [Vergleich mit den Git-Objekten der Basis](audit-h1-tenant-boundaries-review/vergleich.js) bestätigt alle 34 bisherigen Werte von [SHARED_SUFFIX](../../src/070-extern-ytdlnis.js#L66) einschließlich Reihenfolge. Die PSL-Daten, alle 10 397 generierten Regeln und der Auswertungsalgorithmus sind gleich geblieben. Der einzige wirksame Laufzeitunterschied ist das Hinzufügen der 34 Namen zur Menge normaler Regeln. Änderungen in den Hintergrunddateien und in src/070 sind Kommentare.

- **29 Namen** waren bereits normale Regeln. Die erneute Aufnahme ins Set ändert nichts. Bei allen 82 darunterliegenden Regeln blieben Site und darstellbare Grenze in den Vergleichsproben gleich.
- **glitch.me, wordpress.com, tumblr.com, neocities.org, b-cdn.net** sind zweigliedrig. Die jeweilige übergeordnete Endung ist bereits eine PSL-Regel. Am Namen T und darunter gab es jeweils weder normale Regeln noch Platzhalter oder Ausnahmen. Vorher umfasste die darstellbare Site T den ganzen Teilbaum. Jetzt ist T selbst ohne darstellbare Sitzungsgrenze. Jeder Zweig a.T erhält seine eigene Grenze, einschließlich cdn.a.T. Jede erlaubte Kombination lag damit schon in der alten Site. Außerhalb dieser fünf Teilbäume ändert sich keine nutzbare Grenze.

Das begründet die Aussage für den geprüften Datenstand auch jenseits der Testnamen. Sie bezieht sich auf Sitzungsrechte. Ausdrücklich anonyme Abrufe bleiben möglich. Auf T selbst kann eine gewünschte Sitzung jetzt ausfallen. Das ist die beabsichtigte Schutzwirkung.

## Unabhängige Nachweise

Eigene Chromium-Läufe unter Linux mit Chrome for Testing 151.0.7922.34 in isolierten Loopback-Netzen. Alle Hosts, Medien und Cookies waren synthetisch. Die Chrome-158-Protokolle des Entwicklers sind ergänzende Evidenz.

| Ebene | Beobachtung |
|---|---|
| Aufrufer | Dieselbe generierte PSL liegt eingebettet und als Hintergrunddatei vor. Das Modell prüft ownSite und needsResolve für alle 34. UI-Vergleich 28/28 einschließlich historischer Referenz. Bei Untertiteln und „Hier speichern“ über die fünf Grenzen gab es jetzt 0/10 vollständige Abrufe mit Ziel-Cookie, zuvor 10/10. Die Dateien entsprachen dem Testclip. Die reguläre Vergleichssite abc.de behielt die Sitzung, eu.org blieb getrennt. |
| Direkter Auftrag | [Vertragsprüfung](../../chrome/background.js#L395) vor dem Abruf, zusätzlich zur Typprobenprüfung. Modell mit sechs Zwecken × 34. Im Browser je 34 Ablehnungen für a.T → b.T und T → T ohne Servereingang. Ausdrücklich anonym nach b.T und mit Sitzung zum eigenen CDN jeweils erfolgreich. Kein stiller Ersatz. |
| Vor Versand | [Regel 82](../../chrome/background.js#L177) nimmt nur die aktive Site aus der Sperre aus. Bei a.T erfasst die Sperre damit b.T und T. Regeln 83/84 sichern das Schema, 85 sperrt feinere fremde Teilbäume. Bei allen 68 verbotenen Weiterleitungen sah der Server genau einen Start mit Cookie und null Zielanfragen. Eigene und anonyme Weiterleitungen erreichten ihre Ziele mit dem erwarteten Cookie-Verhalten. |
| Nach Empfang | Ein vor Versand blockierter Schritt erreicht die [Endadressprüfung](../../chrome/background.js#L549) gar nicht. Daher zusätzlich den echten Portablauf mit simulierter Antwortadresse geprüft. Je 34 fremde Geschwister, Endungen und Schemawechsel lieferten ausschließlich den Fehler boundary, ohne Lesen des Antworttexts. Alle 34 eigenen CDN-Antworten lieferten head und done. |

Die [Browsermatrix](h1-tenant-boundaries/gegenproben/mandanten_soll.py) bestand mit 277 OK, 0 FAIL, 0 INVALID. Sie kontrolliert vorab das Ziel-Cookie, zählt pro Fall die Eingänge und prüft nach Abschluss für 412 Marken nochmals, ob überhaupt ein Eingang erfolgte. Auf der Basis reproduzierte ich gezielt die fünf betroffenen Gruppen plus github.io. Genau D1, W1, W2 und E1 versagten bei jeder der fünf, dazu die gemeinsame Nachzählung. Alle acht Kontrollen für github.io bestanden.

## Aussagekraft und Grenzen

- PSL-Bau 13/13, Mandantenmodell 28/28, Grenzmodell 18/18 bei 52 471 Prüfhosts. Die Ergänzung des Prüfraums und der Generator-Eingabe in den älteren Tests ist sachgerecht. Die [zehn Mutationsnachweise](h1-tenant-boundaries/ergebnisse/gegenproben/mutationen.txt) zeigen passende Fehler. T6 prüft das Prädikat, T8 braucht die normale Vergleichssite. T9 überspringt Mandantenregeln und bildet keinen allgemeinen Wechsel zur kürzesten Regel ab. Die Nachweise tragen für die konkreten Änderungen.
- Der [Generator](../../tools/make-psl.js) erzeugte das Artefakt bytegleich. Duplikat und kollidierende Ausnahme stoppten ihn vor dem Schreiben. Er nutzt feste Beispiele und denselben Auswerter als Vergleich. Eine synthetische feinere Regel a.glitch.me stoppte ihn ebenfalls, weil b.a.glitch.me dann eine eigene Site ist. Das kann ein künftiges Update zur Prüfung anhalten. Empfohlen sind ein expliziter Vergleich zur letzten genehmigten Liste und getrennte Prüfungen für notwendige Trennung und zulässige Verfeinerung.
- Vorbefunde zu Wunschsemantik, Ersatzabruf und Range bleiben geschlossen. Keine vollständige Regression. Die akzeptierte BFCache-Ausnahme, fehlende allgemeine IPv6-Messung, PSL-Aktualität, Performance und bekannte UI-Schulden bleiben separat. Alle bisherigen Plattform- und Produktfreigabesperren bleiben bestehen.
