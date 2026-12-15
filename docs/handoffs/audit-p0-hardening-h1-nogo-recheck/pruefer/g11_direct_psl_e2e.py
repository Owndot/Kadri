"""Gegenprobe zur Entwicklermutante H1-S1 (sessionAllowed ohne Site-Gleichheit der Startadresse): DIREKTE angemeldete
Anfrage (keine Weiterleitung) aus einem Dokument auf www.amazonaws.com an eine andere PSL-Site unter einer eingebetteten
öffentlichen Endung (victim.s3.amazonaws.com) mit dort hinterlegter Basic-Anmeldung und host-only Cookies.
Vertrag: keine Sitzung → beim Ziel kommen weder Authorization noch Ziel-Cookies an (Zwecke mit Rückfall auf anonym dürfen
anonym abrufen; refuse-Zwecke: gar keine Anfrage). Kontrolle: fremde Site kadri-b.test. Positivkontrolle: gleiche Site.
Hilfsfunktionen aus g1b_target_creds_e2e.py (seed, o)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a2_common import *
P = 28443
def o(h, s='https', port=P): return '%s://%s:%d' % (s, h, port)
def seed(ctx, host):
    nav(ctx, o(host) + '/hc')
    for n in range(3):
        nav(ctx, 'https://%s:%s@%s:%d/b?tag=seed' % (S.USER, S.PASS, host, P))
        t = tag('ctlb'); nav(ctx, o(host) + '/b?tag=' + t)
        h = S.by(t)
        if h and h[0]['auth'] and 'tgt_lax' in h[0]['cookies']: return True, brief(t)
    return False, brief(t)
CASES = [('direkt Mandant unter s3.amazonaws.com', 'www.amazonaws.com', 'victim.s3.amazonaws.com', False),
         ('direkt Kontrolle fremde Site kadri-b.test', 'www.kadri-a.test', 'victim.kadri-b.test', False),
         ('direkt Positivkontrolle gleiche Site cdn.kadri-a.test', 'www.kadri-a.test', 'cdn.kadri-a.test', True)]
def main():
    S.start(os.environ['A2_CERTS'])
    with sync_playwright() as p:
        ctx, ud = launch(p, os.environ['A2_EXT'])
        for name, doc, tgt, same in CASES:
            ok, ctl = seed(ctx, tgt)
            if not ok: invalid(name + ': Zielanmeldung nicht hinterlegt', ctl); continue
            info(name + ': Kontrolle Navigation sendet Zielanmeldung', ctl)
            pg = open_page(ctx, o(doc))
            if not pg: invalid(name + ': Brücke nicht bereit'); continue
            for purpose in ('subtitle', 'diagnose', 'player-resolve'):
                t = tag('d'); res = send(pg, o(tgt) + '/b?tag=' + t, purpose, False); time.sleep(0.3)
                h = S.by(t); meas = {'zweck': purpose, 'ziel': brief(t), 'antwort': {k: res.get(k) for k in ('status', 'error')}}
                cred = any(x['auth'] or x['cookies'] for x in h)
                if same:
                    check('%s [%s]: Sitzung erreicht (Authorization und Ziel-Cookies)' % (name, purpose), any(x['auth'] and x['cookies'] for x in h), meas)
                else:
                    check('%s [%s]: keine Zielanmeldung beim fremden Ziel (weder Authorization noch Cookies)' % (name, purpose), not cred, meas)
            pg.close()
        ctx.close()
    return summary()
sys.exit(main())
