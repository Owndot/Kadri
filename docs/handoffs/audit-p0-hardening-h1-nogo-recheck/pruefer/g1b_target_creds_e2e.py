"""Gegenprobe 1b – Zielanmeldung eines FREMDEN Mandanten unter einer im Domainabgleich enthaltenen öffentlichen Endung.
Das Ziel (andere PSL-Site) hat eigene host-only Cookies und eine im Browser hinterlegte HTTP-Basic-Anmeldung. Gemessen
beim Zielserver: Anzahl, Cookie-Namen, Authorization ja/nein; beim Aufrufer: Status/Marke. Vergleich: kadri-b.test."""
import json, os, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
from a2_common import *
EXT = os.environ['A2_EXT']; P = 28443
def o(h, s='https', port=P): return '%s://%s:%d' % (s, h, port)
CASES = [  # Dokument, Ziel (fremde Site), Erwartung laut Vertrag: gesperrt
  ('Mandant unter s3.amazonaws.com', 'www.amazonaws.com', 'victim.s3.amazonaws.com'),
  ('Mandant unter global.ssl.fastly.net', 'www.fastly.net', 'victim.global.ssl.fastly.net'),
  ('Dokument auf s3.amazonaws.com (Pfad-Bucket) → Mandant', 's3.amazonaws.com', 'victim.s3.amazonaws.com'),
  ('Kontrolle fremde Site kadri-b.test', 'www.kadri-a.test', 'victim.kadri-b.test'),
]
def seed(ctx, host):
    nav(ctx, o(host) + '/hc')
    for n in range(3):
        nav(ctx, 'https://%s:%s@%s:%d/b?tag=seed' % (S.USER, S.PASS, host, P))
        t = tag('ctlb'); nav(ctx, o(host) + '/b?tag=' + t)
        h = S.by(t)
        if h and h[0]['auth'] and 'tgt_lax' in h[0]['cookies']: return True, brief(t)
    return False, brief(t)
def main():
    S.start(os.environ['A2_CERTS'])
    with sync_playwright() as p:
        ctx, ud = launch(p, EXT)
        for name, doc, tgt in CASES:
            ok, ctl = seed(ctx, tgt)
            if not ok: invalid(name + ': Zielanmeldung nicht hinterlegt', ctl); continue
            info(name + ': Kontrolle Navigation ohne Kadri sendet Zielanmeldung', ctl)
            pg = open_page(ctx, o(doc))
            if not pg: invalid(name + ': Brücke nicht bereit'); continue
            for purpose in ('subtitle', 'diagnose', 'player-resolve'):
                t1, t2 = tag('q'), tag('q')
                final = o(tgt) + '/b?tag=' + t2
                res = send(pg, R(o(doc), final, t1), purpose, False)
                time.sleep(0.3)
                h1, h2 = S.by(t1), S.by(t2)
                meas = {'zweck': purpose, 'schritt1': brief(t1), 'ziel': brief(t2), 'antwort': {k: res.get(k) for k in ('status', 'error')}, 'markeBeimAufrufer': S.MARK + t2 in json.dumps(res)}
                if len(h1) != 1: invalid('%s [%s]: erster Schritt fehlt' % (name, purpose), meas); continue
                check('%s [%s]: 0 Anfragen beim fremden Ziel' % (name, purpose), len(h2) == 0, meas)
                check('%s [%s]: keine Zielanmeldung (Authorization/Ziel-Cookies) beim fremden Ziel' % (name, purpose),
                      not any(x['auth'] or x['cookies'] for x in h2), meas)
                check('%s [%s]: Aufrufer erhält keine Antwort des fremden Ziels' % (name, purpose), product_error(res) and not leak(res), meas)
            pg.close()
        info('Regeln am Ende', [r['id'] for r in rules(ctx)] if isinstance(rules(ctx), list) else rules(ctx))
        ctx.close()
    return summary()
sys.exit(main())
