# Prüfnachweis zur Übergabe

## Identität

| Gegenstand | Git-ID |
|---|---|
| Basis | `8108afd866edf2d180d373acc0c4a64568a9bc70` |
| Implementierung und Tests | `b67624ee98c8a8d5ceec3abde14547bbd83c2b30` |
| Bericht und Prüfstand | `a6e734bcab8b47a9895fe5b986f4022815552774` |
| Verzeichnisbaum des Prüfstands | `67e431c4bd82d8b2757717347877cb0e503e0eb8` |

Die beiden Vorgängerbeziehungen wurden geprüft. Gegenüber der Basis umfasst der Prüfstand
18 Dateien mit 407 eingefügten und 66 entfernten Zeilen. Der Vergleich der Verzeichnisse
`chrome`, `firefox`, `channel`, `tools`, `vendor`, `.github` und der Datei `package.json` ergab keine Änderungen.
Das gemeinsam genutzte Inhaltsskript unter `src/` hat sich mit `b67624e` geändert.

## Lokale Nachweise

- Das ursprüngliche Bundle ließ sich in einem leeren Git-Repository verifizieren und frisch klonen.
  Die Historie bis einschließlich `a6e734b` umfasst 334 erreichbare Commits. Die vollständige Git-Objektprüfung war erfolgreich.
- Der exportierte Diff ergab nach Anwendung auf den Basisbaum in einem separaten Git-Index die oben genannte Baum-ID.
  Der dekomprimierte Diff und der Bericht stimmen bytegenau mit der Ausgabe von Git überein.
- Die 54 Dateien des ZIP-Archivs wurden mit den entpackten Dateien verglichen. Für die 49 Einträge des Index
  stimmen Größe und SHA-256. 45 Einträge sind Originalprotokolle, vier sind Konsolenabschriften.
  Die übrigen fünf Dateien sind Index, Erläuterung, Prüfsummen und zwei Beschreibungen der Testumgebung.
- Die Tests stammen aus der Entwicklung. Bei der Übergabe wurden Dateien, Herkunft und Integrität geprüft.
  Die Schritte ersetzen keine erneute fachliche Prüfung.

## Vertraulichkeit vor dem Push

Der Vergleich mit der Basis, die Texte der Übergabe, die entpackten Protokolle, die PDF-Seiten und
die PDF-Metadaten wurden auf Hinweise auf Schlüssel, Authentifizierungsdaten, personenbezogene Adressen
und lokale Benutzerpfade geprüft. Die PDF-Datei enthält keine eingebetteten Dateien.
Die auffälligen Treffer stammen aus synthetischen URL-Beispielen, Testbezeichnungen und Pfaden der Testumgebung.
Es wurden keine echten Zugangsdaten identifiziert. Eine Musterprüfung kann unbekannte Geheimnisse übersehen.

Die ursprünglichen Git-Metadaten der beiden geprüften Commits enthalten eine persönliche E-Mail-Adresse.
Sie bleiben mit ausdrücklicher Zustimmung zur öffentlichen Übergabe unverändert. Die Protokolle enthalten
technische Kennungen, lokale Testadressen, Cookie-Namen und einen Traceback mit generischen Laufzeitpfaden.

## Unabhängig überprüfen

Im Wurzelverzeichnis eines Klons des Übergabestands ausführen. Die erste Prüfsummenliste gilt für
diese Übergabe. Die zweite stammt aus dem ursprünglichen Testarchiv.

```bash
d=docs/handoffs/astra-privacy-lifecycle
(cd "$d" && sha256sum -c SHA256SUMS)
(cd "$d/Testprotokolle" && sha256sum -c SHA256SUMS)
git rev-parse a6e734b 'a6e734b^' 'a6e734b^^' 'a6e734b^{tree}'
git diff --stat 8108afd a6e734b
git diff --exit-code a6e734b HEAD -- . ":(exclude)$d/**"
git show a6e734b:docs/diagnose-datenschutz.md | cmp - "$d/Architekturbericht-a6e734b.md"
git diff --no-color --binary --full-index --no-ext-diff --no-textconv 8108afd a6e734b | cmp - <(gzip -dc "$d/Kadri-8108afd-a6e734b.diff.gz")
```

In Bash lässt sich der historische Prüfstand als eigenständiges Bundle aus einem separaten lokalen Klon
mit vollständiger Historie exportieren. Das folgende Beispiel erzeugt einen temporären Klon und verändert
keine Referenz im Ausgangsrepository. Die Paketbytes können je nach Git-Version variieren. Für den Vergleich
sind Commit- und Baum-ID maßgeblich.

```bash
scratch=$(mktemp -d)
git clone --no-local --no-checkout . "$scratch/review"
git -C "$scratch/review" switch --detach a6e734bcab8b47a9895fe5b986f4022815552774
git -C "$scratch/review" bundle create "$scratch/Kadri-a6e734b.bundle" HEAD
git -C "$scratch/review" bundle verify "$scratch/Kadri-a6e734b.bundle"
```
