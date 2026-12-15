# Testprotokolle zu Kadri · a6e734b

Die Dateien dokumentieren die Entwicklung ab 8108afd. Der Produktcode entspricht b67624e. Der folgende Commit a6e734b enthält ausschließlich Dokumentation. Die Prüfungen liefen im damaligen Arbeitsbaum vor Abschluss der Commits. Bei der Zusammenstellung dieser Unterlagen gab es keinen erneuten Produktlauf. Die Prüfsummen wurden beim Export erstellt.

## Herkunft und Vollständigkeit

- **01-Python** enthält acht unveränderte Abschlussprotokolle aus tests/out. Die Summen ergeben 111 von 111. test_guard.py führt Node-Prüfungen aus, die anderen sieben Programme verwenden Chromium.
- **02-Node** enthält 34 unveränderte Ausgabedateien zu den 35 direkt unter tests/ liegenden Programmen mit der Endung check.js. Für confidential_names_check.js existiert nur die Konsolenausgabe in 05. Die 26 und 28 Prüfungen beider Bauwächter gehören bereits zu diesen Programmen.
- **03-Firefox-Simulation** enthält zwei weitere Aufrufe mit firefox/background.js. Sie verwenden simulierte APIs.
- **04-Ungueltiger-Vorlauf** enthält das gesicherte Original des ersten H1-Laufs einschließlich Server-Traceback. Die Positivkontrolle im eingebetteten Video wurde nicht erreicht. Ein Zusammenhang mit dem Verbindungsabbruch ist ungeklärt. Der vollständige Lauf ist ungültig. Der unveränderte Prüfer erreichte bei zwei späteren Durchgängen je 10/10. Das letzte Protokoll steht in 01.
- **05-Konsolenabschriften** gibt die noch verfügbaren Ausgaben der beiden Basisprüfungen, des Namensschutzes und der abschließenden Testauswahl aus der damaligen Konsole wieder. Diese Textdateien wurden für die Übergabe zusammengestellt. Die Basisprüfung des Dialogs verwendete bereits den neuen Prüfer am alten Build. Der HLS-Test erhielt später eine vierte Zusicherung. Vergleiche deshalb auch die Einzelprüfungen.
- **06-Umgebung** dokumentiert den lokalen Browserstarter und die Schleife für 32 Node-Programme als Text. Absolute Pfade gelten für die damalige Testumgebung. Die beiden Artefaktprüfer und der Namensschutz liefen separat.
- **Index.csv** listet Pfad, Herkunft, Programm, Ergebnis, Dateigröße und SHA-256. Die erfassten Aufrufe dienen der Zuordnung. Die Rohdateien enthalten je nach Prüfer unterschiedlich detaillierte Angaben.

Der Testläufer schreibt bei jeder Wiederholung dieselben Dateinamen. Frühere Zwischenläufe einschließlich der drei Klick-Timeouts im Vollbild wurden dabei überschrieben. Der Architekturbericht beschreibt den Befund. Das Archiv enthält alle 45 noch vorhandenen Originalprotokolle dieser Auswahl. Es gibt keine vollständige historische Aufzeichnung aller Zwischenläufe. Die Ausgaben können synthetische Adressen, lokale Verzeichnisse, Cookie-Namen und technische Kennungen enthalten.

## Wiederholung

Die Aufrufe stehen im Architekturbericht und im Index. Die Tests benutzen lokale synthetische Medien und Testserver. Verwendet wurden Linux, Node 24.22.3, Python 3.12.14, Playwright 1.62.0 und Chrome for Testing 151.0.7922.34. Für eigene Läufe eine separate Arbeitskopie und eine isolierte Zwischenablage verwenden. Die 111 Einzelprüfungen und die Node-Programme überlappen sich. Sie dürfen nicht zu einer Gesamtzahl unabhängiger Prüfungen addiert werden.

Für test_mp4.py fehlte die Java-Testumgebung der Helfer-App. Reales Firefox, ein Android-Gerät und die vollständige Python-Suite wurden nicht geprüft. H1 bleibt bis zur unabhängigen Nachprüfung gesperrt.
