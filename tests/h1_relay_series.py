"""N-H1-9 – vorab festgelegte, vollständige Wiederholungsreihe des Relaisfalls (H1 P3-1) aus test_h1_trusted_tap_ext.py.

Festgelegt VOR dem Lauf (nicht nachträglich anpassbar, Aufruf ohne Parameter für die Reihe des Nachweises):
  - N = 10 Durchgänge (H1_RELAY_N überschreibt das nur für Probeläufe; ein solcher Lauf ist kein Nachweis).
  - Je Durchgang ein NEUES Browserprofil (eigener Start), synthetische Cookies, dieselben lokalen Server.
  - Je Durchgang eine Positivkontrolle (CORS-fähige MP4: echter Tipp oben öffnet Kadris Player für das Video im iframe)
    und ein Prüffall (MP4 ohne CORS: keine angemeldete Typprobe aus dem eingebetteten Dokument). Reihenfolge abwechselnd:
    ungerade Durchgänge Positivkontrolle zuerst, gerade Prüffall zuerst.
  - Jeder Versuch wird protokolliert (OK, FAIL, INVALID mit Stufe und Zustand: frame / video / knopf / Tipp). Kein
    Versuch wird wiederholt, verworfen oder umbenannt.
  - Bestanden nur, wenn alle 2·N Versuche gültig und OK sind (also mindestens 10 gültige Positiv- und 10 gültige
    Negativkontrollen ohne einen einzigen FAIL oder INVALID). Sonst: Reihe nicht bestanden (Exit 1 bei FAIL, 3 bei INVALID).

  KADRI_EXT=<dist/test> python3 tests/h1_relay_series.py   (im isolierten Netz: nur Loopback)"""
import json, os, sys, time

import auth_probe_servers as S
import test_h1_trusted_tap_ext as T
from common import check, done, invalid, launch, shutdown, sync_playwright

N = int(os.environ.get('H1_RELAY_N', '10'))
ARGS = ['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1', '--ignore-certificate-errors', '--no-proxy-server']
CASES = {'Positivkontrolle': ('h1frc.mp4', ''), 'Prüffall': ('h1fr.mp4', '?nocors=1')}


def main():
    rows = []
    S.start()
    try:
        with sync_playwright() as p:
            for k in range(1, N + 1):
                order = ['Positivkontrolle', 'Prüffall'] if k % 2 else ['Prüffall', 'Positivkontrolle']
                t0 = time.time()
                try:
                    ctx, sw, _ = launch(p, extra_args=ARGS)
                except Exception as e:
                    for kind in order:
                        rows.append(dict(run=k, kind=kind, result='INVALID', why='Browserstart: ' + str(e)[:80], m={}))
                        print('VERSUCH %s' % json.dumps(rows[-1], ensure_ascii=False), flush=True)
                    continue
                try:
                    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                    ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                                     {'name': 'strict', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'Strict'}])
                    for kind in order:
                        name, q = CASES[kind]
                        try:
                            res, why, m = T.relay_case(pg, kind, name, q)
                        except Exception as e:
                            res, why, m = 'INVALID', 'Ausnahme: ' + str(e)[:120], {}
                        rows.append(dict(run=k, kind=kind, result=res, why=why, m=m))
                        print('VERSUCH %s' % json.dumps(rows[-1], ensure_ascii=False, sort_keys=True), flush=True)
                        nm = 'Relais Durchgang %d %s: %s' % (k, kind, why)
                        if res == 'INVALID': invalid(nm, why)
                        else: check(nm, res == 'OK')
                        if kind == 'Positivkontrolle':
                            T.close_any(pg)
                finally:
                    ctx.close()
                print('DURCHGANG %d: %.1f s' % (k, time.time() - t0), flush=True)
    finally:
        S.stop()
    cnt = {}
    for r in rows:
        cnt.setdefault(r['kind'], {}).setdefault(r['result'], 0)
        cnt[r['kind']][r['result']] += 1
    print('REIHE N=%d (%s): %s' % (N, 'Nachweis' if 'H1_RELAY_N' not in os.environ else 'Probelauf, KEIN Nachweis', json.dumps(cnt, ensure_ascii=False, sort_keys=True)), flush=True)
    fail = any(r['result'] == 'FAIL' for r in rows)
    inval = any(r['result'] != 'OK' for r in rows) or len(rows) != 2 * N
    ok = not fail and not inval and all(cnt.get(k, {}).get('OK', 0) >= N for k in CASES) and N >= 10
    print('ERGEBNIS: %s' % ('BESTANDEN – %d gültige Positiv- und %d gültige Negativkontrollen, kein FAIL, kein INVALID' % (N, N) if ok else
                            'NICHT BESTANDEN' + (' (FAIL)' if fail else '') + (' (INVALID/unvollständig)' if inval else '') + (' (N < 10)' if N < 10 else '')), flush=True)
    # Exitcode-Vertrag (tests/common.py): jeder Versuch als Check bzw. INVALID; Reihenurteil zusätzlich als eigener Check.
    if len(rows) != 2 * N: invalid('Reihe vollständig (%d Versuche)' % (2 * N), len(rows))
    check('Reihe N=%d: je %d gültige Positiv- und Negativkontrollen' % (N, N), ok)
    done()
    return 0 if ok else (1 if fail else 3)


if __name__ == '__main__':
    c = main()
    shutdown()
    sys.exit(c)
