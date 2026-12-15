"""Unabhängiger Auditprüfer H1: harter Stopp des Service Workers während der Kopfphase einer Sitzungsanfrage.
Misst getrennt (1) Regelstand bei GESTOPPTEM Worker – gelesen aus einer Erweiterungsseite ohne eigenes Skript
(chrome-extension://<id>/manifest.json), deren Öffnen den Worker nicht weckt; Laufzustand über CDP ServiceWorker-Ereignisse –
und (2) den Zustand nach dem Neustart (erste Anfrage danach, Regelstand). Server und Hosts wie a_hops_e2e.py.
  KADRI_EXT=<dist/test> python3 a_swstop_e2e.py"""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a_hops_e2e as A
from playwright.sync_api import sync_playwright

RULES_JS = '() => chrome.declarativeNetRequest.getSessionRules().then((r) => r.filter((x) => x.id === 80 || x.id === 81 || x.id >= 1000).map((x) => ({ id: x.id, ex: x.condition.excludedRequestDomains || null, dom: x.condition.requestDomains || null })))'

def main():
    A.serve()
    args = ['--disable-extensions-except=' + A.EXT, '--load-extension=' + A.EXT, '--no-proxy-server', '--ignore-certificate-errors',
            '--host-resolver-rules=MAP *.audit-a.test 127.0.0.1, MAP *.audit-b.test 127.0.0.1']
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='aud-prof-'), headless=False, executable_path=A.CHROME, args=args)
        sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker', timeout=20000)
        ext_id = sw.url.split('/')[2]
        pg = ctx.new_page(); pg.goto(A.A_WWW_S + '/setck')
        status = {}
        cdp = ctx.new_cdp_session(pg)
        cdp.on('ServiceWorker.workerVersionUpdated', lambda e: [status.__setitem__(v['scriptURL'], v['runningStatus']) for v in e.get('versions', [])])
        cdp.send('ServiceWorker.enable')
        pg.goto(A.A_WWW_S + '/page')
        if not A.ready(pg): A.invalid('Testbrücke nicht erreichbar'); return A.finish(ctx)
        for rnd in range(2):
            tag = 'sw%d' % rnd
            pg.evaluate(A.FIRE, {'url': A.U(A.A_CDN_S, '/h', tag, ms=8000), 'kadriPurpose': 'subtitle'})
            time.sleep(1.0)
            before = sw.evaluate(RULES_JS)
            A.info('Runde %d: Regeln in der Kopfphase (Worker läuft)' % rnd, before)
            cdp.send('ServiceWorker.stopAllWorkers'); time.sleep(1.5)
            st = {k.split('/')[-1]: v for k, v in status.items() if ext_id in k}
            lp = ctx.new_page(); lp.goto('chrome-extension://%s/manifest.json' % ext_id)
            try: during = lp.evaluate(RULES_JS)
            except Exception as e: during = 'nicht lesbar: ' + str(e)[:120]
            time.sleep(0.5)
            st2 = {k.split('/')[-1]: v for k, v in status.items() if ext_id in k}
            lp.close()
            A.info('Runde %d: Laufzustand vor/nach dem Lesen' % rnd, [st, st2])
            A.ok('Runde %d: Worker beim Lesen gestoppt (stopping/stopped, danach stopped, nicht geweckt)' % rnd, st.get('background.js') in ('stopping', 'stopped') and st2.get('background.js') == 'stopped', [st, st2])
            A.info('Runde %d: Regeln bei GESTOPPTEM Worker (verbleibende Ausnahme)' % rnd, during)
            # Anfragen, die die verbleibende Ausnahme nutzen könnten, während der Worker steht: Seiten/Inhaltsskripte sind nicht OWN.
            # Gegenprobe: eine Seite des Tabs ruft A ohne Sitzung (eigene Cookies der Seite gelten unabhängig von Kadri)
            time.sleep(0.5)
            pb = ctx.new_page(); pb.goto(A.B_WWW_S + '/page')
            if not A.ready(pb): A.invalid('Testbrücke in B nicht erreichbar'); continue
            r = pb.evaluate(A.BRIDGE, {'url': A.R(A.B_CDN_S, A.U(A.A_CDN_S, '/f', tag + 'r'), tag + 'r'), 'kadriPurpose': 'subtitle'})
            h = A.hops(tag + 'r')
            A.ok('Runde %d: erste Anfrage nach dem Neustart (B→A) erreicht A ohne A-Cookies' % rnd, h and all(not x['cookies'] for x in h if 'audit-a' in x['host']), (h, r))
            sw2 = ctx.service_workers[-1]
            after = sw2.evaluate(RULES_JS)
            A.ok('Runde %d: nach dem Neustart keine Regel 81 und keine Ausnahme' % rnd, not any(x['id'] == 81 or x.get('ex') for x in after), after)
            A.info('Runde %d: Sitzungsanfrage des gestoppten Workers – Schritte beim Server' % rnd, A.hops(tag))
            pb.close(); sw = sw2
        A.finish(ctx)

if __name__ == '__main__':
    try: main()
    except Exception as e:
        import traceback; traceback.print_exc(); A.RES['invalid'] += 1
        print('ERGEBNIS: %d von %d (INFO %d, INVALID %d)' % (A.RES['ok'], A.RES['ok'] + A.RES['fail'], A.RES['info'], A.RES['invalid']))
    sys.exit(1 if A.RES['fail'] else 3 if A.RES['invalid'] else 0)
