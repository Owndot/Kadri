# Unabhängige Abnahme H2-C App-Übergabe – Belege und Wiederholung

Gegenstand: `dev/h2c-explicit-output` @ d84cc6039c0321e93ea34afcbbe43e1e857e6a3e (Produkt und Tests = 0d24059add4e573d6428da003eb15dd2c72c55b9), Basis `fix/h2c-hls-session-boundary` @ 5b15ea68fde679ce0c8a8307d0ffe93e1e495cf8, Voraudit `audit/h2c-hls-session-boundary-review` @ 7f81ce49ceb25ff321730acdbd034973df08560d (nicht in der Kandidatenhistorie).

Dateien:
- `abnahme.py` ist der eigene Prüfstand. Er nutzt die unveränderten Hilfen `tests/common.py`, `tests/h2c_ui.py` und `tests/test_h2c_hls_session_ext.py`, im Produktbau `dist/chrome`, mit echtem Tipp, frischen Profilen und nur Loopback.
- `messwerte.txt` enthält die bereinigten Ausgaben aller Läufe, die der Bericht nennt.

Umgebung: Linux, Chrome for Testing 158.0.8127.88, Playwright (Python, sync), Node, ffmpeg, OpenSSL. `<loopback>` ist eine Hülle, die nur Loopback aktiviert, Proxy-Variablen entfernt und einen X-Server bereitstellt (wie `NS_WRAP` im Voraudit).

```bash
# Stände bauen (Produkt- und Testbau)
for t in <basis> <kand>; do (cd $t && node tools/build.js && node tools/build.js --test); done
sha256sum <kand>/dist/chrome/content.js   # 0cda3b06f371e59f… (Testcommit 0d24059 identisch)
sha256sum <basis>/dist/chrome/content.js  # 7861672fc35f174c…

# Medien (wie Voraudit-README): rote/blaue 80-s-MP4 über h2c_media.colors(), dazu red/blue.ts (20 s), picture.ts, sound.ts, live.m3u8
export TMPDIR=<medien>

# Eigener Prüfstand, alle Fälle (Kandidat) bzw. Auswahl (Basis)
A=<kand>/docs/handoffs/audit-h2c-explicit-output
KADRI_EXT=<kand>/dist/chrome <loopback> env TMPDIR=$TMPDIR PYTHONPATH=<kand>/tests python3 -u $A/abnahme.py
KADRI_EXT=<basis>/dist/chrome <loopback> env ABN_ONLY=observe,reclose PYTHONPATH=<kand>/tests TMPDIR=$TMPDIR python3 -u $A/abnahme.py
KADRI_EXT=<basis>/dist/chrome <loopback> env ABN_ONLY=app,app-plain,direct,synthetic,foreign,timeout PYTHONPATH=<kand>/tests TMPDIR=$TMPDIR python3 -u $A/abnahme.py
KADRI_EXT=<basis>/dist/chrome <loopback> env ABN_HOLDSTART=1 ABN_ONLY=reopen-same,reopen-other,double,epoch PYTHONPATH=<kand>/tests TMPDIR=$TMPDIR python3 -u $A/abnahme.py

# Unveränderter Voraudit-Prüfer (aus 7f81ce4), je Fall ein Prozess
F=<audit>/docs/handoffs/audit-h2c-hls-session-boundary/folge.py
for f in range label mixed; do KADRI_EXT=<basis>/dist/chrome <loopback> env TMPDIR=$TMPDIR PYTHONPATH=<kand>/tests python3 -u $F $f; done
for f in range range label mixed suffix direct quality close; do KADRI_EXT=<kand>/dist/chrome <loopback> env TMPDIR=$TMPDIR PYTHONPATH=<kand>/tests python3 -u $F $f; done

# HLS-Sitzungsgrenze (Produktbau), Regression im Testbau, Node-Modelle
(cd <kand>/tests && KADRI_EXT=<kand>/dist/chrome <loopback> env TMPDIR=$TMPDIR python3 -u test_h2c_hls_session_ext.py)
for t in test_h1n_redirect_ui_ext.py test_h2c_app_output_ext.py test_p0a_redirect_provenance.py; do
  (cd <kand>/tests && KADRI_EXT=<kand>/dist/test <loopback> python3 -u $t); done
(cd <basis>/tests && KADRI_EXT=<basis>/dist/test <loopback> python3 -u test_h1n_redirect_ui_ext.py)
for m in <kand>/tests/*_check.js; do (cd <kand> && node $m); done   # ff_net_check/guard_check mit firefox|chrome/background.js

# Rückbauten in isolierten Kopien (git archive von d84cc60), danach node tools/build.js
# M1 src/170 nach refreshDl:  try { const mu = st.mode === 'own' ? st.cur : ''; if (mu && needsResolve(mu)) finalUrl(mu, mediaOutputFor(mu, null, orig)); } catch (e) {}
# M2 src/180 appMenuItem.fn vor sendVideoToApp:  if (Date.now() > 0) return;
KADRI_EXT=<m1>/dist/chrome <loopback> env ABN_ONLY=observe,app-plain PYTHONPATH=<kand>/tests TMPDIR=$TMPDIR python3 -u $A/abnahme.py   # erwartet FAIL
KADRI_EXT=<m2>/dist/chrome <loopback> env ABN_ONLY=app-plain,direct,synthetic PYTHONPATH=<kand>/tests TMPDIR=$TMPDIR python3 -u $A/abnahme.py   # erwartet FAIL
```

Messhinweis: Die synchrone Playwright-API stellt Ereignisse erst beim nächsten API-Aufruf zu. Der Prüfstand wartet darum mit `wait_for_timeout`. Zeiten von Übergaben stammen aus `wallTime` von CDP, Zeiten von Abrufen vom Server. Ereigniszeiten des Erweiterungshintergrunds dienen nur zur Zählung.
