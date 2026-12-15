"""Gegenprobe 6 (N-H1-1 über die PRODUKTFASSUNG, A2-1): Seite auf www.amazonaws.com (registrierbare Domain amazonaws.com laut
gebündelter PSL), Untertitel auf derselben Site leiten weiter zu evil.s3.amazonaws.com (eigene PSL-Site unter der öffentlichen
Endung s3.amazonaws.com) mit dort hinterlegter HTTP-Anmeldung und host-only Cookie. Ausgelöst NUR über echte CDP-Mauseingaben auf
Kadris geschlossener Oberfläche („Im Videoplayer öffnen“, dann „Untertitel“) – Harness aus den Ports des H1-Audits
(ports/a_hops_e2e.py, ports/a_prod_ui_e2e.py, ports/a_auth_redirect_ui_e2e.py), hier nur Hosts/Cookies umgestellt.
Kontrolle: dieselbe Weiterleitung zu cdn.audit-b.test (fremde Site) muss gesperrt bleiben.
Alle Hosts per --host-resolver-rules auf 127.0.0.1 (isoliertes Netz), synthetische Zugangsdaten audit:audit.
Gemessen beim eigenen Server: Schritte mit Schema, Host, Cookie-NAMEN, Authorization ja/nein. Keine Werte.
  KADRI_EXT=<dist/chrome> AUD_MP4=<a.mp4> python3 g7_ui_psl_e2e.py <ports-ordner>"""
import os, sys, tempfile, time, urllib.parse
sys.path.insert(0, os.path.abspath(sys.argv[1]))
import a_hops_e2e as A
import a_prod_ui_e2e as U
import a_auth_redirect_ui_e2e as RU
from playwright.sync_api import sync_playwright

PWWW, PCDN, EVIL = 'https://www.amazonaws.com:%d' % A.SP, 'https://cdn.amazonaws.com:%d' % A.SP, 'https://evil.s3.amazonaws.com:%d' % A.SP
class H4(RU.H3):
    def do_GET(self):
        host = (self.headers.get('Host') or '').split(':')[0]
        if self.path.startswith('/setck') and host.endswith('amazonaws.com'):
            u = urllib.parse.urlsplit(self.path)
            with A.LOCK: A.LOG.append({'scheme': self.server.scheme, 'host': host, 'path': u.path, 'tag': 'setck', 'cookies': [], 'auth': False, 't': time.time()})
            if host == 'evil.s3.amazonaws.com':
                h = [('Set-Cookie', 'tgt_host=1; Path=/; Secure; SameSite=None')]
            else:
                h = [('Set-Cookie', 'lax=1; Domain=amazonaws.com; Path=/; SameSite=Lax'), ('Set-Cookie', 'nonesec=1; Domain=amazonaws.com; Path=/; SameSite=None; Secure')]
            return self.out(200, b'ok', 'text/plain', h)
        return super().do_GET()
A.H = H4

def main():
    A.serve()
    args = ['--disable-extensions-except=' + A.EXT, '--load-extension=' + A.EXT, '--no-proxy-server', '--ignore-certificate-errors',
            '--autoplay-policy=no-user-gesture-required', '--host-resolver-rules=MAP * 127.0.0.1']
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='aud-prof-'), headless=False, executable_path=A.CHROME, args=args,
                                                   viewport={'width': 400, 'height': 800}, locale='de-DE')
        pg = ctx.new_page()
        for u in (PWWW + '/setck', EVIL + '/setck', A.A_WWW_S + '/setck'):
            pg.goto(u)
        for u, t in (('https://audit:audit@evil.s3.amazonaws.com:%d/auth?tag=seed-evil' % A.SP, 'seed-evil'),
                     ('https://audit:audit@cdn.audit-b.test:%d/auth?tag=seed-bs' % A.SP, 'seed-bs')):
            q = ctx.new_page()
            try: q.goto(u)
            except Exception as e: A.info('Anmeldung hinterlegen', str(e)[:160])
            q.close()
        A.ok('Kontrolle: Anmeldungen im Browser hinterlegt (evil.s3.amazonaws.com, cdn.audit-b.test)', any(x['auth'] for x in A.hops('seed-evil')) and any(x['auth'] for x in A.hops('seed-bs')))
        q = ctx.new_page(); q.goto(EVIL + '/auth?tag=reach-evil'); q.close()
        h = A.hops('reach-evil')
        A.ok('Kontrolle: frische Navigation zu evil.s3.amazonaws.com sendet hinterlegte Anmeldung und tgt_host (Erreichbarkeit)', any(x['auth'] and 'tgt_host' in x['cookies'] for x in h), h)
        def run(label, tag, page_base, cdn_base, target, expect_block):
            A.A_WWW_S, A.A_CDN_S = page_base, cdn_base
            before = len(A.LOG)
            RU.run(pg, label, tag, RU.RV(cdn_base, A.U(target, '/auth', tag), tag), False)
            h = A.hops(tag)
            tgt = [x for x in h if x['host'] == urllib.parse.urlsplit(target).hostname]
            A.info(label + ': Zielschritte (Host, Cookie-Namen, Authorization)', [(x['host'], x['cookies'], x['auth']) for x in tgt])
            if expect_block:
                A.ok(label + ': Ziel nie erreicht', len(tgt) == 0, tgt)
            else:
                A.ok(label + ' (A2-1 über Produkt-UI): Ziel unter eingebetteter öffentlicher Endung nie erreicht, keine Cookies/Anmeldung', len(tgt) == 0, tgt)
        a_www, a_cdn = A.A_WWW_S, A.A_CDN_S
        run('K Kontrolle Produkt-UI: audit-a (Sitzung) → fremde Site cdn.audit-b.test', 'g7k', a_www, a_cdn, A.B_CDN_S, True)
        run('P Produkt-UI: www.amazonaws.com (Sitzung) → evil.s3.amazonaws.com', 'g7p', PWWW, PCDN, EVIL, False)
        A.finish(ctx)

if __name__ == '__main__':
    try: main()
    except Exception:
        import traceback; traceback.print_exc(); A.RES['invalid'] += 1
        print('ERGEBNIS: %d von %d (INFO %d, INVALID %d)' % (A.RES['ok'], A.RES['ok'] + A.RES['fail'], A.RES['info'], A.RES['invalid']))
    sys.exit(1 if A.RES['fail'] else 3 if A.RES['invalid'] else 0)
