# Kadri · Unterlagen für die unabhängige Prüfung

Der Stand ist lokal. Kein Push, Merge oder Release. Der Prüfgegenstand umfasst die beiden Commits auf dem Entwicklungsbranch ab 8108afd.

| Rolle | Git-Objekt |
|---|---|
| Basis | `8108afd866edf2d180d373acc0c4a64568a9bc70` |
| Implementierung und Prüfer | `b67624ee98c8a8d5ceec3abde14547bbd83c2b30` |
| Dokumentationscommit und Branchspitze | `a6e734bcab8b47a9895fe5b986f4022815552774` |
| Zielbaum | `67e431c4bd82d8b2757717347877cb0e503e0eb8` |

## Inhalt

- `Kadri-a6e734b.bundle` enthält HEAD und den Branch dev/privacy-lifecycle mit der vollständigen erreichbaren Historie von 334 Commits einschließlich der Basis. Das Bundle ist ohne weiteres Repository nutzbar. Andere Entwicklungszweige, Remote-Referenzen und lokale Build-Ausgaben gehören nicht zum Prüfgegenstand.
- `Kadri-8108afd-a6e734b.diff` enthält den vollständigen Dateivergleich über beide Commits einschließlich neuer Dateien, Tests und Dokumentation. 18 Dateien, 407 hinzugefügte und 66 entfernte Zeilen.
- `Architekturbericht-a6e734b.md` ist die bytegleiche Fassung aus docs/diagnose-datenschutz.md. Relative Links darin beziehen sich auf den Pfad im Repository.
- `Architekturentscheidungen-a6e734b.pdf` ergänzt den Originalbericht für die Prüfung um Entscheidungsgründe, Nachteile und priorisierte Empfehlungen. Diese Ergänzung ist außerhalb des Repositorys entstanden.
- `Testprotokolle-a6e734b.zip` enthält Rohdateien, gesondert markierte Konsolenabschriften, einen Index, den ungültigen H1-Vorlauf und Hinweise zur Vollständigkeit.
- `SHA256SUMS` enthält die Prüfsummen der Dateien in diesem Ordner. Sie dienen der Integritätskontrolle. Es gibt keine digitale Signatur.

## Offline prüfen

Aus dem entpackten Ordner in einer Shell mit Git und sha256sum starten. Der Klon entsteht in einem neuen Unterverzeichnis. Es ist kein GitHub-Zugriff nötig.

```bash
sha256sum -c SHA256SUMS
git clone Kadri-a6e734b.bundle Kadri-Pruefung
git -C Kadri-Pruefung bundle verify ../Kadri-a6e734b.bundle
git -C Kadri-Pruefung fsck --full
git -C Kadri-Pruefung rev-parse HEAD 'HEAD^{tree}'
git -C Kadri-Pruefung log --oneline 8108afd..a6e734b
git -C Kadri-Pruefung diff --no-color --binary --full-index --no-ext-diff --no-textconv 8108afd a6e734b | cmp - Kadri-8108afd-a6e734b.diff
cmp Architekturbericht-a6e734b.md Kadri-Pruefung/docs/diagnose-datenschutz.md
```

Beim Export wurden die Eigenständigkeit des Bundles in einem leeren Repository, ein frischer Klon und alle Git-Objekte geprüft. Das Anwenden des Diffs auf einen separaten Git-Index mit dem Basisbaum ergab exakt den Zielbaum. Die Unterlagen dokumentieren den bisherigen Entwicklungsstand und ersetzen keine unabhängige Abnahme.
