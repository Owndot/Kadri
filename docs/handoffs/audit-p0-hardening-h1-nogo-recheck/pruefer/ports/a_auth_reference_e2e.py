"""Referenzmessung zu N-H1-1 (Einordnung, kein Prüfurteil über Kadri): Was löst eine Webseite OHNE Kadri-Brücke selbst aus?
Seite https A, im Browser hinterlegte HTTP-Anmeldung für https B und http A. Gemessen beim Server: Authorization vorhanden.
  R1 fetch(B/auth, credentials include, mode no-cors)      R2 fetch(B/auth, credentials include, mode cors)
  R3 <img src=B/auth>                                       R4 fetch(http A/auth) aus https-Seite (gemischter Inhalt)
  R5 Kadri-Brücke (Sitzung) A → 302 → B/auth zum Vergleich (wie a_auth_redirect_e2e K2)
  KADRI_EXT=<dist/test> python3 a_auth_reference_e2e.py"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a_hops_e2e as A
from playwright.sync_api import sync_playwright
def main():
    A.serve()
    args = ['--disable-extensions-except=' + A.EXT, '--load-extension=' + A.EXT, '--no-proxy-server', '--ignore-certificate-errors',
            '--host-resolver-rules=MAP *.audit-a.test 127.0.0.1, MAP *.audit-b.test 127.0.0.1']
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='aud-prof-'), headless=False, executable_path=A.CHROME, args=args)
        pg = ctx.new_page(); pg.goto(A.A_WWW_S + '/setck')
        for u in ('https://audit:audit@cdn.audit-b.test:%d/auth?tag=seed-bs' % A.SP, 'http://audit:audit@cdn.audit-a.test:%d/auth?tag=seed-ah' % A.HP):
            q = ctx.new_page()
            try: q.goto(u)
            except Exception as e: A.info('Anmeldung hinterlegen', str(e)[:160])
            q.close()
        A.ok('Kontrolle: Anmeldungen hinterlegt', any(x['auth'] for x in A.hops('seed-bs')) and any(x['auth'] for x in A.hops('seed-ah')))
        pg.goto(A.A_WWW_S + '/page')
        js = {
            'R1': "fetch(%r, {credentials: 'include', mode: 'no-cors'}).catch(() => {})" % A.U(A.B_CDN_S, '/auth', 'r1'),
            'R2': "fetch(%r, {credentials: 'include', mode: 'cors'}).catch(() => {})" % A.U(A.B_CDN_S, '/auth', 'r2'),
            'R3': "(() => { const i = new Image(); i.src = %r; document.body.appendChild(i); })()" % A.U(A.B_CDN_S, '/auth', 'r3'),
            'R4': "fetch(%r, {credentials: 'include', mode: 'no-cors'}).catch(() => {})" % A.U(A.A_CDN_H, '/auth', 'r4'),
        }
        for k, code in js.items():
            pg.evaluate('() => { ' + code + '; }'); time.sleep(1.2)
            A.info('%s Webseite selbst: Anfragen beim Server (Schema, Host, Authorization)' % k, [(x['scheme'], x['host'], x['auth']) for x in A.hops(k.lower())])
        if A.ready(pg):
            pg.evaluate(A.BRIDGE, {'url': A.R(A.A_CDN_S, A.U(A.B_CDN_S, '/auth', 'r5'), 'r5'), 'kadriPurpose': 'subtitle'})
            A.info('R5 Kadri-Brücke (Sitzung) A → B/auth: Schritte (Schema, Host, Authorization)', [(x['scheme'], x['host'], x['auth']) for x in A.hops('r5')])
        A.finish(ctx)
if __name__ == '__main__':
    try: main()
    except Exception:
        import traceback; traceback.print_exc(); A.RES['invalid'] += 1
    sys.exit(1 if A.RES['fail'] else 3 if A.RES['invalid'] else 0)
