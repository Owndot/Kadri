# Kadri · Diagnose und Datenschutz

Dieser Ordner bündelt die Unterlagen zur unabhängigen Prüfung von `dev/privacy-lifecycle`.
Der Prüfstand endet mit `a6e734b`. Der nachfolgende Übergabecommit ergänzt ausschließlich diesen Ordner.
H1 bleibt bis zum unabhängigen Re-Audit auf NO-GO. Firefox, Gates 2–4 und die DASH-Einschränkungen bleiben gesperrt.

## Unterlagen

| Datei | Inhalt |
|---|---|
| [Architekturbericht](Architekturbericht-a6e734b.md) | Kopie des [Berichts im Projekt](../../diagnose-datenschutz.md). Die relativen Verweise im Bericht funktionieren am ursprünglichen Speicherort. |
| [Entscheidungen und Prüfvorschläge](Architekturentscheidungen-a6e734b.pdf) | Fünf Entscheidungen mit Vor- und Nachteilen sowie offene Prüfkriterien |
| [Diff gegenüber der Basis](Kadri-8108afd-a6e734b.diff.gz) | Vollständiger Git-Diff über die beiden unveränderten Commits, mit gzip komprimiert |
| [Testprotokolle und Grenzen](Testprotokolle/LESEN.md) · [Dateiindex](Testprotokolle/Index.csv) | Herkunft und Ergebnis jedes einzelnen Nachweises |
| [Testprotokolle als ZIP](Testprotokolle-a6e734b.zip) | Das ursprüngliche Archiv mit allen Dateien aus [Testprotokolle](Testprotokolle/) |
| [Prüfnachweis](Pruefnachweis.md) | Git-Objekte, Prüfumfang, Vertraulichkeitsprüfung und Anleitung zur Verifikation |
| [SHA256SUMS](SHA256SUMS) | Prüfsummen für diese Übergabe, relativ zu diesem Ordner |

## Einordnung der Ergebnisse

Die [acht Abschlussprotokolle](Testprotokolle/01-Python/) weisen 111 von 111 Prüfungen aus.
Die 35 separat ausgeführten Node-Programme sind in [34 Originaldateien](Testprotokolle/02-Node/)
und der [Konsolenabschrift des Namensschutzes](Testprotokolle/05-Konsolenabschriften/confidential_names_check.txt)
dokumentiert. Die Testmengen überschneiden sich. Die 54 Prüfungen der beiden Bauwächter zählen bereits dazu.

Beim [ersten H1-Lauf](Testprotokolle/04-Ungueltiger-Vorlauf/first-tap.log) fehlte die Positivkontrolle
für das eingebettete Video. Dieser Lauf bleibt ungültig. Der [Abschlusslauf](Testprotokolle/01-Python/test_h1_trusted_tap_ext.log)
erreichte 10 von 10. Die Ursache des früheren Ausfalls ist offen. Teile der Zwischenprotokolle wurden
bei Wiederholungen überschrieben. Die [Konsolenabschriften](Testprotokolle/05-Konsolenabschriften/)
sind separat gekennzeichnet. Die [Firefox-Simulationen](Testprotokolle/03-Firefox-Simulation/)
decken keinen echten Firefox-Browser ab. Android-Gerätetest, Java-Helfer für test_mp4.py und vollständiger
Python-Testlauf stehen aus.

## Ursprüngliches Offline-Paket

[Die damalige Anleitung](Originalpaket/LESEN.md) und [das damalige Prüfsummenverzeichnis](Originalpaket/SHA256SUMS)
dokumentieren das Layout des früheren Downloads. Die Pfade darin gelten für das alte Paket.
Der Git-Branch enthält die Historie des damaligen Bundles. Eine zusätzliche Kopie der Git-Objekte im
Repository ist entbehrlich. Das Verfahren zum lokalen Erzeugen eines eigenständigen Bundles steht im Prüfnachweis.
