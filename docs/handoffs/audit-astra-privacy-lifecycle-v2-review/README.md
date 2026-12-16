# Prüfnachweise – Übernahmeprüfung Datenschutz/Lifecycle v2

Gehört zu [INDEPENDENT-REVIEW-ASTRA-PRIVACY-LIFECYCLE-V2.md](../INDEPENDENT-REVIEW-ASTRA-PRIVACY-LIFECYCLE-V2.md).
Geprüft: `dev/privacy-lifecycle-v2` @ `4794dced666567a5ed759a49b6b04b433e13542e` gegen v1 `5ed05838c85f6e1ff675f5696b78d6413293535d`
(Basis `8108afd` nur für Astras Produktprüfer). Alle Läufe stammen aus einem frischen Klon und wurden selbst ausgeführt.
Jeder Stand liegt in einem eigenen Worktree mit frischem `node tools/build.js --test`, und Umgebung und Browserstarter sind für v1 und v2 gleich.

| Pfad | Inhalt |
|---|---|
| `ergebnisse/00-umgebung.txt` | Werkzeuge, Browserstarter, Helper-Pin und Harness-Hashes |
| `ergebnisse/01-identitaet-build.txt` | Commits, Pfade, unveränderte Netz-/Manifestdateien, Build-Vergleich v1→v2, Determinismus |
| `ergebnisse/10-gegenproben/` | Astras v2-Prüfer (`test_diag_privacy.py`, `test_diag_prod_ext.py`, `diag_privacy_check.js`) gegen v2, v1 und Basis |
| `ergebnisse/20-eigene/` | `own_v2-{v2,v1}-{prod,test}.log` (eigener v2-Prüfer), unveränderter v1-Auditprüfer auf v2, echter BFCache auf v2, URL-Grenzfälle |
| `ergebnisse/30-sync/` | `sync_src_check.sh` inkl. Gegenprobe mit dem v1-Skript; realer, rein lesender Vergleich gegen den Helper-Pin |
| `ergebnisse/40-regression/` | gezielte angrenzende Regression (v2: 14 Programme, v1: Gegenläufe), alle 35 Node-Prüfer + 2 Firefox-Modelle |
| `pruefer/own_v2_checks.py` | eigener Prüfer (siehe Kopf der Datei) |
| `pruefer/kadri-chromium` | Browserstarter: Netz nur 127.0.0.1, 127.0.0.2, localhost; `diag.test` → 127.0.0.1 |

Die v1-Auditprüfer (`own_diag_checks.py`, `own_bfcache_check.py`, `url_edge_check.js`, `kadri-chromium-bfcache`) wurden unverändert vom
Auditref `75c29bf` verwendet. Sie werden hier nicht erneut abgelegt.

## Aufruf

```bash
export KADRI_CHROMIUM=<pfad>/kadri-chromium            # Chromium-Pfad im Starter anpassen
for m in prod test; do OWN_MODE=$m xvfb-run -a python3 pruefer/own_v2_checks.py <worktree>/tests; done
# Teilläufe: OWN_PART=clip|http|life|player
```

**Fehlerinjektion** gibt es nur in den Abschnitten C und P. Dort ersetzt eine Warteschlange im isolierten Inhaltsskript `navigator.clipboard.writeText`.
- Gibt der Prüfer einen Auftrag frei, schreibt die **echte** API; der Inhalt wird danach mit `readText()` geprüft.
- Lehnt er einen Auftrag ab, entsteht ein `NotAllowedError`, etwa wie bei fehlender Aktivierung.

**F13** blendet `window.navigation` nur in Kadris isolierter Welt aus. So lässt sich ein Browser ohne Navigation API nachstellen; der Browserschalter war wirkungslos. Produktlogik wird nirgends ersetzt.

## Bereinigung

Lokale Pfade sind ersetzt: `<SCRATCH>`, `<V1>`, `<V2>`, `<BASE>`, `<VENV>`, `<TMP>`. JVM-Zeilen `Picked up …_OPTIONS` (Proxy-Umgebung des Containers) sind entfernt.
Keine Ergebniszeile ist verändert. Das Protokoll des Harness-Baus ist nicht abgelegt, nur seine Hashes.
Alle Adressen, Cookies und Kennungen sind synthetisch: Loopback, `*.test`, `PRIV*`.

```bash
cd docs/handoffs/audit-astra-privacy-lifecycle-v2-review && sha256sum -c SHA256SUMS
```
