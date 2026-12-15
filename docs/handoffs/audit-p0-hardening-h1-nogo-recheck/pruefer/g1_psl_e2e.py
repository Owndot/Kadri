"""Gegenprobe 1 – PSL (pslBase) versus DNR-Domainabgleich, echter Chromium, Testbrücke (background.js = Produkt).
Erwartung je Fall aus pslBase der GEBÜNDELTEN PSL (dist/*/psl.js, unabhängig in Node ausgewertet), nicht aus requestDomains.
Sperrfall: Zielserver 0 Anfragen + Erreichbarkeitskontrolle; Positivfall: Schritt mit Sitzung (Cookies) erreicht."""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from a2_common import *
EXT = os.environ['A2_EXT']
PSL = os.path.join(EXT, 'psl.js')
def psl(hosts):
    js = "const {pslBase}=require(%s);console.log(JSON.stringify(%s.map(pslBase)))" % (json.dumps(PSL), json.dumps(hosts))
    return dict(zip(hosts, json.loads(subprocess.check_output(['node', '-e', js]))))
P = 28443
def o(h, port=P, s='https'): return '%s://%s:%d' % (s, h, port)
CASES = [  # (Name, Dokument-Host, Ziel-Host der Weiterleitung, Cookie-Domain)
  ('Positiv gleiche Site Subdomain', 'www.amazonaws.com', 'cdn.amazonaws.com', 'amazonaws.com'),
  ('PSL-Nachbar: s3-Bucket unter amazonaws.com', 'www.amazonaws.com', 'evil.s3.amazonaws.com', 'amazonaws.com'),
  ('PSL-Nachbar: execute-api unter amazonaws.com', 'www.amazonaws.com', 'x.execute-api.us-east-1.amazonaws.com', 'amazonaws.com'),
  ('PSL-Nachbar (Wildcard *.compute.amazonaws.com)', 'www.amazonaws.com', 'a.b.compute.amazonaws.com', 'amazonaws.com'),
  ('PSL-Nachbar: global.ssl.fastly.net unter fastly.net', 'www.fastly.net', 'x.global.ssl.fastly.net', 'fastly.net'),
  ('Positiv fastly.net Subdomain', 'www.fastly.net', 'cdn.fastly.net', 'fastly.net'),
  ('PSL-Nachbar: os.hedmark.no unter hedmark.no', 'www.hedmark.no', 'x.os.hedmark.no', 'hedmark.no'),
  ('PSL-Nachbar: cdn.bubble.io unter bubble.io', 'www.bubble.io', 'x.cdn.bubble.io', 'bubble.io'),
  ('Dokument auf öffentlicher Endung s3.amazonaws.com → Bucket', 's3.amazonaws.com', 'evil.s3.amazonaws.com', ''),
  ('Dokument auf öffentlicher Endung github.io → x.github.io', 'github.io', 'x.github.io', ''),
  ('Kontrolle: fremde Site', 'www.kadri-a.test', 'www.kadri-b.test', 'kadri-a.test'),
  ('Positiv: gleiche Site', 'www.kadri-a.test', 'cdn.kadri-a.test', 'kadri-a.test'),
  ('abschließender Punkt gleiche Site', 'www.kadri-a.test', 'cdn.kadri-a.test.', 'kadri-a.test'),
  ('abschließender Punkt fremde Site', 'www.kadri-a.test', 'cdn.kadri-b.test.', 'kadri-a.test'),
  ('Großschreibung fremde Site (Location)', 'www.kadri-a.test', 'CDN.KADRI-B.TEST', 'kadri-a.test'),
  ('IDN gleiche Site', 'www.kadri-a.test', 'bücher.kadri-a.test', 'kadri-a.test'),
  ('IDN fremde Site', 'www.kadri-a.test', 'bücher.kadri-b.test', 'kadri-a.test'),
  ('Wildcard/Ausnahme !www.ck: gleiche Site', 'www.ck', 'x.www.ck', 'www.ck'),
  ('Wildcard *.ck: andere Endung', 'www.ck', 'a.foo.ck', 'www.ck'),
  ('Ausnahme !city.kawasaki.jp → Nachbar unter *.kawasaki.jp', 'www.city.kawasaki.jp', 'a.x.kawasaki.jp', 'city.kawasaki.jp'),
]
def main():
    S.start(os.environ['A2_CERTS'])
    hosts = sorted({h.rstrip('.').lower() if not any(ord(c) > 127 for c in h) else h for c in CASES for h in (c[1], c[2])})
    # IDN: Browser kodiert Punycode; pslBase bekommt URL.hostname
    idn = {h: subprocess.check_output(['node', '-e', 'console.log(new URL("https://"+%s).hostname)' % json.dumps(h)]).decode().strip() for c in CASES for h in (c[1], c[2])}
    base = psl(sorted(set(idn.values())))
    with sync_playwright() as p:
        ctx, ud = launch(p, EXT)
        info('Erweiterung', {'ext': EXT, 'sw': sw(ctx).url.split('/')[2][:6] + '…'})
        for name, doc, tgt, cd in CASES:
            dh, th = idn[doc], idn[tgt]
            same = base[dh] == base[th]
            if cd: nav(ctx, o(dh) + '/setc?d=' + cd)
            pg = open_page(ctx, o(dh))
            if not pg: invalid(name + ': Brücke nicht bereit'); continue
            t1, t2 = tag('p'), tag('p')
            final = o(tgt) + '/m?tag=' + t2 if not tgt.endswith('.') else 'https://%s:%d/m?tag=%s' % (tgt, P, t2)
            res = send(pg, R(o(dh), final, t1), 'subtitle', False)
            time.sleep(0.3)
            h1, h2 = S.by(t1), S.by(t2)
            meas = {'doc': dh, 'docSite': base[dh], 'ziel': th, 'zielSite': base[th], 'erwartet': 'erreicht' if same else 'gesperrt',
                    'schritt1': brief(t1), 'schritt2': brief(t2), 'antwort': res.get('status') or res.get('error')}
            ok1 = len(h1) == 1 and (not cd or 'dlax' in h1[0]['cookies'])
            if not ok1: invalid(name + ': erster Schritt nicht mit Sitzung gesendet (Fixture)', meas); pg.close(); continue
            if same:
                check(name + ': gleiche PSL-Site → Folgeschritt erreicht, Antwort geliefert', len(h2) == 1 and res.get('status') == 200, meas)
            else:
                if not reach(ctx, final):
                    invalid(name + ': Ziel für den Browser nicht erreichbar', meas)
                else:
                    meas['browserNavCookies'] = brief(t2 + 'ctl')
                    check(name + ': andere PSL-Site → 0 Anfragen beim Ziel', len(h2) == 0, meas)
                    check(name + ': Aufrufer erhält nur Produktfehler', product_error(res) and not leak(res), res)
            pg.close()
        info('Regeln am Ende', rules(ctx))
        ctx.close()
    return summary()
sys.exit(main())
