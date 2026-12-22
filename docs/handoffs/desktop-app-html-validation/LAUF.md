# Gezielte Wiederholung

Linux wie in [LAUF.md der Integration](../desktop-integration-after-h2/LAUF.md). Dort die Vorbereitung mit den gepinnten Playwright-, Chrome-, Player- und Helper-Ständen übernehmen. Neue Arbeitsbäume und Ausgabeordner verwenden. Der erste Befehl setzt eine lokale Kopie mit vollständiger Historie und der neuen Korrektur voraus. Die Auditdatei wird mit git show aus dem separaten Objekt gelesen. Sie wird weder integriert noch geändert.

```bash
set -eu
git cat-file -e b5bc2c9460c263a4dc1e8cb85dbdcbc075dc8ca5^{commit} ||
  git fetch --no-tags origin refs/heads/audit/desktop-integration-after-h2-review
root="$PWD"
out="$(mktemp -d)"
git worktree add --detach "$out/base-tree" 6d11fb80dbb3a3e20774732e7575be2db789ab74
git worktree add --detach "$out/current-tree" 93f8737d763d986bed7d52a0e661da252cfe97f0
unset KADRI_REPEAT_OF
export JOBS=3 PYTHONDONTWRITEBYTECODE=1
cd "$out/base-tree"
export PYTHONPATH="$PWD/tests" KADRI_PRODUCT_COMMIT=6e45330531561f43005d75301b0f0a4932651124
node tools/build.js --test
sha256sum --quiet -c docs/handoffs/desktop-integration-after-h2/bau.sha256
rc=0
python3 tests/desktop_integration.py "$out/base" test_app_html_ext audit_app_html || rc=$?
test "$rc" = 1
python3 tests/desktop_results.py "$out/base-report" "$out/base"
cd "$out/current-tree"
export PYTHONPATH="$PWD/tests" KADRI_PRODUCT_COMMIT=22adec1465633e3ee0571f1242932ba8893de36b
node tools/build.js --test
sha256sum --quiet -c "$root/docs/handoffs/desktop-app-html-validation/build.sha256"
python3 tests/desktop_integration.py "$out/first" test_app_html_ext test_app_completion_ext \
  audit_app_limits audit_app_html h2c_app_output_check h1_bridge_context_check h1n_bridge_boundary_check
KADRI_REPEAT_OF="$out/first" python3 tests/desktop_integration.py "$out/repeat" audit_app_html
python3 tests/desktop_results.py "$out/report" "$out/first" "$out/repeat"
echo "$out"
```

Auf der Basis 21 bzw. 6 FAIL erwarten, keine INVALID. Oben wird nur das Fallpaar des Audits als Demonstration wiederholt. Für die hier dokumentierte zweite Messung wurden alle sieben Programme wiederholt. [check-evidence.sh](check-evidence.sh) separat im Repository mit `OUT="$out/control" bash docs/handoffs/desktop-app-html-validation/check-evidence.sh` ausführen. Es erzeugt einen eigenen lokalen Klon. Der absichtlich rote Test zählt nur für diese Kontrolle.

## Leseschlüssel

- Pro Messreihe ein neuer Ordner mit zufälliger Laufkennung. Ohne Vorgänger beginnt eine Reihe. Wiederholungen nennen den unmittelbaren Vorgänger im selben Produkt und Bau. Fehlende Zwischenglieder, doppelte Kennungen und geänderte Rohprotokolle führen zum Abbruch der Auswertung. Startdaten werden vor dem Programm geschrieben. Ein fehlender Abschluss bleibt offen.
- `product` bezeichnet den Quellstand, `commit` den Checkout während der Prüfung. Der Läufer vergleicht Produktquellen und bindet den vorhandenen Bau über `build`. Den Zusammenhang zwischen Quellstand und Bau durch frischen Bau und Prüfsummenvergleich sichern. Der Läufer baut nie selbst.
- `checker` ist SHA-256 des ausgeführten Einstiegsskripts. `suite` umfasst die auf der Platte gelesenen Dateien unter tests, tools, .github/workflows sowie beim Audit die separat materialisierte grenze.py. Python-Caches sind ausgenommen. `dirty` zeigt lokale Git-Unterschiede. Die lokale Inode- und ctime-Prüfung ab 93f8737 ergänzt den Inhaltsvergleich und fließt nicht in den reproduzierbaren Hash ein.
- `suite` und `build` sind SHA-256 über UTF-8 von `json.dumps(datei_hashes, sort_keys=True, separators=(',', ':'))`. Schlüssel sind relative Pfade, Werte die hexadezimalen SHA-256 der Dateien. Der Bau umfasst entpackte Dateien ohne die beiden von Chrome erzeugten Regelindizes. Kein kryptografischer Herkunftsnachweis für externe Werkzeuge, Browser, Helper-Binärdateien oder dynamisch erzeugte Medien.
- Rohprotokoll unter Laufordner plus `log`, gebunden durch `log_sha256`. Privat aufbewahren, ebenso plan.json und die Dateimanifeste. Die Tabellen enthalten keine Rohantworten. Bei einer Auswertung nur die angegebenen Reihen zusammenführen. Ausgelassene komplette Reihen lassen sich ohne ein unabhängiges Register nicht ausschließen.

## Historischer Abgleich

[history.py](history.py) liest ausschließlich die privat erhaltenen Verzeichnisse und die versionierte alte Tabelle. Bei lokal vorhandenen Originalen aus dem Repository `PYTHONPATH="$PWD/tests" python3 docs/handoffs/desktop-app-html-validation/history.py "$ORIGINALS" "$out/historical"` ausführen. Ohne Originale die beiden historischen Tabellen vereinigen und nach `InBilanz=1` filtern. Je Programm Exit und Zähler mit [programme.tsv](../desktop-integration-after-h2/programme.tsv) abgleichen. Das beweist die Zuordnung der Messwerte, keine unbekannten historischen Dateiinhalte.
