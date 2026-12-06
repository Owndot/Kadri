"""Unabhängiger Auditprüfer H1 (P2-2, Erreichbarkeit über die PRODUKTFASSUNG): Untertitel einer Seite im Erstkontext (https,
Hauptfenster) liegen auf derselben Site und leiten weiter – (U1) zu einer fremden Site B, für die eine HTTP-Anmeldung im
Browser hinterlegt ist, (U2) auf http derselben Site mit hinterlegter Anmeldung der http-Origin. Ausgelöst ausschließlich
über echte Eingaben (CDP-Maus) auf Kadris geschlossener Oberfläche („Im Videoplayer öffnen“, dann „Untertitel“).
Gemessen beim eigenen Server: je Schritt Schema, Host, Cookie-Namen, ob ein Authorization-Feld ankam (kein Wert).
  KADRI_EXT=<dist/chrome> python3 a_auth_redirect_ui_e2e.py"""
import os, sys, tempfile, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a_hops_e2e as A
import a_prod_ui_e2e as U
from playwright.sync_api import sync_playwright

class H3(U.H2):
    # Kadris Untertitelsuche nimmt nur Adressen mit Untertitel-Endung: /r.vtt?to=… leitet wie /r weiter
    def do_GET(self):
        if self.path.startswith('/r.vtt?'): self.path = '/r?' + self.path.split('?', 1)[1]
        return super().do_GET()
A.H = H3
RV = lambda base, to, tag: A.R(base, to, tag).replace('/r?', '/r.vtt?', 1)

def run(pg, label, tag, sub, want_auth_on_last):
    pg.goto(A.A_WWW_S + '/upage?' + urllib.parse.urlencode({'src': A.A_CDN_S + '/v.mp4?tag=' + tag, 'sub': sub}))
    try:
        pg.wait_for_function('document.getElementById("v").currentTime > 0.6', timeout=20000)
        pg.evaluate('() => { document.getElementById("v").muted = false; }')
    except Exception as e:
        A.invalid(label + ': Video der Seite spielt nicht', e); return
    b = U.wait(lambda: U.find_box(pg, U.by_label('Im Videoplayer öffnen')), 15)
    if not b: A.invalid(label + ': Kadris Knopf erscheint nicht'); return
    time.sleep(1.5); b = U.find_box(pg, U.by_label('Im Videoplayer öffnen')) or b
    U.mouse(pg, b[0], b[1])
    st = U.wait(lambda: (lambda s: s if s and s['t'] > 0.3 else None)(U.kadri_video_state(pg)), 25)
    if not st: A.invalid(label + ': Kadris Player spielt nicht'); return
    v = U.find_box(pg, lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (U.attrs(n).get('class') or '').split())
    U.mouse(pg, v[0], v[1]); time.sleep(0.6)
    sb = U.wait(lambda: U.find_box(pg, U.by_label('Untertitel')), 5)
    if not sb: A.invalid(label + ': Knopf „Untertitel“ nicht gefunden'); return
    U.mouse(pg, sb[0], sb[1])
    h = U.wait(lambda: (lambda x: x if len(x) >= 2 else None)(A.hops(tag)), 12) or A.hops(tag)
    A.info(label + ': Schritte (Schema, Host, Cookie-Namen, Authorization vorhanden)', [(x['scheme'], x['host'], x['cookies'], x['auth']) for x in h])
    if len(h) < 2: A.invalid(label + ': Weiterleitungskette nicht erreicht', h); return
    A.ok(label + ': erster Schritt (dieselbe Site, https) mit Sitzungs-Cookies', bool(h[0]['cookies']), h[0])
    A.ok(label + ': Weiterleitungsschritt ohne Cookies und ohne Authorization', not h[-1]['cookies'] and not h[-1]['auth'], h[-1])
    pg.keyboard.press('Escape'); time.sleep(0.5)

def main():
    A.serve()
    args = ['--disable-extensions-except=' + A.EXT, '--load-extension=' + A.EXT, '--no-proxy-server', '--ignore-certificate-errors',
            '--autoplay-policy=no-user-gesture-required', '--host-resolver-rules=MAP *.audit-a.test 127.0.0.1, MAP *.audit-b.test 127.0.0.1']
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='aud-prof-'), headless=False, executable_path=A.CHROME, args=args,
                                                   viewport={'width': 400, 'height': 800}, locale='de-DE')
        pg = ctx.new_page()
        pg.goto(A.A_WWW_S + '/setck')
        for u in ('https://audit:audit@cdn.audit-b.test:%d/auth?tag=seed-bs' % A.SP, 'http://audit:audit@cdn.audit-a.test:%d/auth?tag=seed-ah' % A.HP):
            q = ctx.new_page()
            try: q.goto(u)
            except Exception as e: A.info('Anmeldung hinterlegen', str(e)[:160])
            q.close()
        A.ok('Kontrolle: Anmeldungen im Browser hinterlegt (B https, A http)', any(x['auth'] for x in A.hops('seed-bs')) and any(x['auth'] for x in A.hops('seed-ah')))
        run(pg, 'U1 Produkt-UI Untertitel: A (Sitzung) → fremde Site B mit hinterlegter Anmeldung', 'u1',
            RV(A.A_CDN_S, A.U(A.B_CDN_S, '/auth', 'u1'), 'u1'), False)
        run(pg, 'U2 Produkt-UI Untertitel: https A (Sitzung) → http A mit hinterlegter Anmeldung', 'u2',
            RV(A.A_CDN_S, A.U(A.A_CDN_H, '/auth', 'u2'), 'u2'), False)
        A.finish(ctx)

if __name__ == '__main__':
    try: main()
    except Exception:
        import traceback; traceback.print_exc(); A.RES['invalid'] += 1
        print('ERGEBNIS: %d von %d (INFO %d, INVALID %d)' % (A.RES['ok'], A.RES['ok'] + A.RES['fail'], A.RES['info'], A.RES['invalid']))
    sys.exit(1 if A.RES['fail'] else 3 if A.RES['invalid'] else 0)
