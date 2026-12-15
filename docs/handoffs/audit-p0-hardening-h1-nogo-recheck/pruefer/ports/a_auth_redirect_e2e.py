"""Unabhängiger Auditprüfer H1 (P2-2, HTTP-Anmeldung über Weiterleitungen): Chrome hängt eine im Browser hinterlegte
HTTP-Anmeldung (Basic, Anmeldecache) im Netzwerkstapel an – möglicherweise NACH declarativeNetRequest. Geprüft wird je
Weiterleitungsschritt einer angemeldeten Kadri-Anfrage (Erstkontext https, Zweck subtitle), ob der Server ein
Authorization-Feld sieht. Nur Anwesenheit wird protokolliert (kein Wert). Lokale Zugangsdaten audit:audit, lokale Hosts.
Fälle (jeweils mit Kontrolle, dass die Anmeldung im Browser hinterlegt ist):
  K1  https A (Sitzung) → 302 → http A /auth  (Anmeldung für die http-Origin hinterlegt)   Erwartung H1: kein Authorization (Regel 81)
  K2  https A (Sitzung) → 302 → https B /auth (Anmeldung für B hinterlegt)                Erwartung H1: kein Authorization (fremde Site)
  K3  https A (Sitzung) → 302 → https www.A /auth (dieselbe Site, Anmeldung hinterlegt)   Positivkontrolle: Authorization erlaubt
  K4  direkte anonyme Anfrage an https B /auth                                            Kontrolle: kein Authorization
  K5  Regelstand während K2 (Regel 80 nimmt nur Site A aus)                               INFO
  KADRI_EXT=<dist/test> python3 a_auth_redirect_e2e.py"""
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
        sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker', timeout=20000)
        pg = ctx.new_page()
        pg.goto(A.A_WWW_S + '/setck')
        # Anmeldungen hinterlegen (Navigation mit Zugangsdaten in der Adresse; Server verlangt Basic)
        seeds = {'sa': 'http://audit:audit@cdn.audit-a.test:%d/auth?tag=seed-ah' % A.HP,
                 'sb': 'https://audit:audit@cdn.audit-b.test:%d/auth?tag=seed-bs' % A.SP,
                 'sw': 'https://audit:audit@www.audit-a.test:%d/auth?tag=seed-aw' % A.SP}
        for k, u in seeds.items():
            q = ctx.new_page()
            try: q.goto(u)
            except Exception as e: A.info('Anmeldung hinterlegen ' + k, str(e)[:160])
            q.close()
        for tag in ('seed-ah', 'seed-bs', 'seed-aw'):
            A.ok('Kontrolle: Anmeldung im Browser hinterlegt (%s: Server sah Authorization bei der Navigation)' % tag, any(x['auth'] for x in A.hops(tag)), A.hops(tag))
        pg.goto(A.A_WWW_S + '/page')
        if not A.ready(pg):
            A.invalid('Testbrücke im https-Hauptfenster nicht erreichbar'); return A.finish(ctx)
        call = lambda o: pg.evaluate(A.BRIDGE, o)
        cases = [
            ('K1 https A (Sitzung) → http A /auth (Anmeldung der http-Origin hinterlegt)', A.R(A.A_CDN_S, A.U(A.A_CDN_H, '/auth', 'k1'), 'k1'), 'k1', False),
            ('K2 https A (Sitzung) → https B /auth (Anmeldung für B hinterlegt)', A.R(A.A_CDN_S, A.U(A.B_CDN_S, '/auth', 'k2'), 'k2'), 'k2', False),
            ('K3 https A (Sitzung) → https www.A /auth (dieselbe Site, Positivkontrolle)', A.R(A.A_CDN_S, A.U(A.A_WWW_S, '/auth', 'k3'), 'k3'), 'k3', True),
        ]
        for label, url, tag, allowed in cases:
            r = call({'url': url, 'kadriPurpose': 'subtitle'})
            h = A.hops(tag)
            A.info(label + ': Schritte (Schema, Host, Cookie-Namen, Authorization vorhanden)', [(x['scheme'], x['host'], x['cookies'], x['auth']) for x in h])
            if not allowed:   # (Port N-H1-1) zweiter Schritt nie gesendet, Aufrufer erhält nur einen Fehler
                A.ok(label + ' (Port N-H1-1): zweiter Schritt nie gesendet (0 Anfragen), Aufrufer erhält nur einen Fehler ohne Status',
                     len(h) == 1 and bool(r.get('error')) and not str(r.get('error')).startswith('keine Antwort') and r.get('status') is None, (h, r)); continue
            if len(h) != 2:
                A.invalid(label + ': Schrittzahl %d statt 2' % len(h), r); continue
            if allowed:
                A.ok(label + ': zweiter Schritt mit Authorization (dieselbe Site, erlaubt)', h[1]['auth'], h)
            else:
                A.ok(label + ': zweiter Schritt OHNE Authorization', not h[1]['auth'] and not h[1]['cookies'], h)
        r = call({'url': A.U(A.B_CDN_S, '/auth', 'k4'), 'kadriPurpose': 'subtitle'})
        h = A.hops('k4')
        A.ok('K4 direkte Anfrage an https B /auth aus A (fremde Site, anonym) → kein Authorization', h and not any(x['auth'] or x['cookies'] for x in h), h)
        A.finish(ctx)

if __name__ == '__main__':
    try: main()
    except Exception:
        import traceback; traceback.print_exc(); A.RES['invalid'] += 1
        print('ERGEBNIS: %d von %d (INFO %d, INVALID %d)' % (A.RES['ok'], A.RES['ok'] + A.RES['fail'], A.RES['info'], A.RES['invalid']))
    sys.exit(1 if A.RES['fail'] else 3 if A.RES['invalid'] else 0)
