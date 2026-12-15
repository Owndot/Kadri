"""Unabhängiger Auditprüfer H1 (P2-2, Regeln 80/81, Lebensdauer): echter Chromium mit der TESTFASSUNG (nur deren Seitenbrücke
kadriTestXhr dient als Instrument, um Kadris GM_xmlhttpRequest aus einem echten Tab auszulösen), EIGENER lokaler Server
(http :18080, https :18443, selbstsigniert), Hosts über --host-resolver-rules auf 127.0.0.1. Der Server protokolliert je
Schritt (Hop) nur: Schema, Host, Pfad, Namen der Cookies, ob ein Authorization-Kopf da war, Zeitpunkt. Keine Werte.

  KADRI_EXT=<dist/test> python3 a_hops_e2e.py
Ausgabe: OK/FAIL/INFO/INVALID; ERGEBNIS-Zeile; Exit 0 nur ohne FAIL/INVALID, 1 bei FAIL, 3 bei INVALID/Abbruch.
"""
import http.server, json, os, ssl, subprocess, sys, tempfile, threading, time, urllib.parse
from playwright.sync_api import sync_playwright

EXT = os.path.abspath(os.environ['KADRI_EXT'])
CHROME = os.environ.get('KADRI_CHROMIUM', '/opt/pw-browsers/chromium')
HP, SP = 18080, 18443
A_WWW_S, A_CDN_S, B_CDN_S = 'https://www.audit-a.test:%d' % SP, 'https://cdn.audit-a.test:%d' % SP, 'https://cdn.audit-b.test:%d' % SP
A_WWW_H, A_CDN_H, B_WWW_S = 'http://www.audit-a.test:%d' % HP, 'http://cdn.audit-a.test:%d' % HP, 'https://www.audit-b.test:%d' % SP
LOG, LOCK = [], threading.Lock()
RES = {'ok': 0, 'fail': 0, 'invalid': 0, 'info': 0}

def ok(name, cond, info=''):
    RES['ok' if cond else 'fail'] += 1
    print(('OK   ' if cond else 'FAIL ') + name + ('' if cond else '  – ' + json.dumps(info, ensure_ascii=False, default=str)[:900]), flush=True)
def info(name, v):
    RES['info'] += 1; print('INFO ' + name + '  – ' + json.dumps(v, ensure_ascii=False, default=str)[:900], flush=True)
def invalid(name, v=''):
    RES['invalid'] += 1; print('INVALID ' + name + '  – ' + str(v)[:300], flush=True)

PAGE = b'<!doctype html><meta name=viewport content="width=device-width"><title>p</title><body><p>Testseite</p></body>'
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        ck = sorted(set(p.split('=', 1)[0].strip() for p in (self.headers.get('Cookie') or '').split(';') if p.strip()))
        rec = {'scheme': self.server.scheme, 'host': (self.headers.get('Host') or '').split(':')[0], 'path': u.path, 'tag': q.get('tag', ''),
               'cookies': ck, 'auth': bool(self.headers.get('Authorization')), 't': round(time.time(), 3)}
        with LOCK: LOG.append(rec)
        if u.path == '/setck':
            # AUD_B_COOKIES=1: dieselben Cookies auch für Site B (Namen mit Präfix b_), damit „∅ auf B“ eine echte Aussage ist
            hb = (self.headers.get('Host') or '').split(':')[0].endswith('audit-b.test')
            dom, pre = ('audit-b.test', 'b_') if hb else ('audit-a.test', '')
            h = [('Set-Cookie', pre + 'lax=1; Domain=%s; Path=/; SameSite=Lax' % dom), ('Set-Cookie', pre + 'strict=1; Domain=%s; Path=/; SameSite=Strict' % dom),
                 ('Set-Cookie', pre + 'dflt=1; Domain=%s; Path=/' % dom), ('Set-Cookie', pre + 'hostonly=1; Path=/; SameSite=Lax')]
            if self.server.scheme == 'https':
                h += [('Set-Cookie', pre + 'nonesec=1; Domain=%s; Path=/; SameSite=None; Secure' % dom), ('Set-Cookie', '__Host-' + pre + 'h=1; Path=/; Secure; SameSite=Lax')]
            return self.out(200, b'ok', 'text/plain', h)
        if u.path == '/auth':
            if not self.headers.get('Authorization'):
                return self.out(401, b'auth', 'text/plain', [('WWW-Authenticate', 'Basic realm="audit"')])
            return self.out(200, b'authok', 'text/plain')
        if u.path == '/r':
            return self.out(int(q.get('code', '302')), b'', 'text/plain', [('Location', q['to'])])
        if u.path == '/h':
            time.sleep(int(q.get('ms', '3000')) / 1000)
            return self.out(200, b'held', 'text/plain')
        if u.path == '/b':   # Kopf sofort, Körper verzögert
            self.send_response(200); self.send_header('Content-Type', 'text/plain'); self.send_header('Content-Length', '8')
            self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers(); self.wfile.write(b'body'); self.wfile.flush()
            time.sleep(int(q.get('ms', '4000')) / 1000); self.wfile.write(b'done'); return
        if u.path == '/page':
            return self.out(200, PAGE, 'text/html; charset=utf-8')
        return self.out(200, b'final', 'text/plain')
    def out(self, code, body, ctype, extra=()):
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store'); self.send_header('Access-Control-Allow-Origin', '*')
        for k, v in extra: self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

def serve():
    d = tempfile.mkdtemp(prefix='aud-cert-')
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', d + '/k.pem', '-out', d + '/c.pem', '-days', '2',
                    '-subj', '/CN=audit-a.test', '-addext', 'subjectAltName=DNS:*.audit-a.test,DNS:*.audit-b.test'], check=True, capture_output=True)
    for port, scheme in ((HP, 'http'), (SP, 'https')):
        s = http.server.ThreadingHTTPServer(('127.0.0.1', port), H); s.scheme = scheme; s.daemon_threads = True
        if scheme == 'https':
            c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(d + '/c.pem', d + '/k.pem'); s.socket = c.wrap_socket(s.socket, server_side=True)
        threading.Thread(target=s.serve_forever, daemon=True).start()

BRIDGE = '''(o) => new Promise((res) => { const id = 'a' + Math.random().toString(36).slice(2);
  const on = (e) => { const d = e.data; if (d && d.kadriTestRes && d.kadriTestRes.id === id) { removeEventListener("message", on); res(d.kadriTestRes); } };
  addEventListener("message", on); postMessage({ kadriTestXhr: Object.assign({ id, method: "GET" }, o) }, "*");
  setTimeout(() => { removeEventListener("message", on); res({ error: "keine Antwort (Prüfer)" }); }, o.wait || 20000); })'''
FIRE = '''(o) => { postMessage({ kadriTestXhr: Object.assign({ id: 'f' + Math.random().toString(36).slice(2), method: "GET" }, o) }, "*"); }'''

def hops(tag):
    with LOCK: return [r for r in LOG if r['tag'] == tag]
def U(base, path, tag, **kw):
    kw['tag'] = tag
    return base + path + '?' + urllib.parse.urlencode(kw)
def R(base, to, tag): return U(base, '/r', tag, to=to)

def ready(pg):
    for _ in range(50):
        r = pg.evaluate('''() => new Promise((res) => { const on = (e) => { if (e.data && e.data.kadriTestRes && e.data.kadriTestRes.id === 'ping') { removeEventListener("message", on); res(true); } };
          addEventListener("message", on); postMessage({ kadriTestXhr: { id: 'ping', url: 'notaurl', method: 'GET' } }, "*"); setTimeout(() => res(false), 300); })''')
        if r: return True
        time.sleep(0.2)
    return False

def sw_rules(sw):
    return sw.evaluate('() => chrome.declarativeNetRequest.getSessionRules().then((r) => r.filter((x) => x.id === 80 || x.id === 81 || x.id >= 1000).map((x) => ({ id: x.id, ex: x.condition.excludedRequestDomains || null, dom: x.condition.requestDomains || null })))')

def main():
    serve()
    args = ['--disable-extensions-except=' + EXT, '--load-extension=' + EXT, '--no-proxy-server', '--ignore-certificate-errors',
            '--host-resolver-rules=MAP *.audit-a.test 127.0.0.1, MAP *.audit-b.test 127.0.0.1']
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='aud-prof-'), headless=False, executable_path=CHROME, args=args)
        sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker', timeout=20000)
        print('INFO Browser ' + ctx.browser.version if ctx.browser else 'INFO Browser (persistent)', flush=True)
        pg = ctx.new_page()
        pg.goto(A_WWW_S + '/setck'); pg.goto(A_WWW_H + '/setck')
        BCK = os.environ.get('AUD_B_COOKIES') == '1'
        if BCK:
            pg.goto(B_WWW_S + '/setck')
            pgb = ctx.new_page()
            try: pgb.goto('https://audit:audit@cdn.audit-b.test:%d/auth?tag=authseedb' % SP)
            except Exception as e: info('HTTP-Anmeldung B hinterlegen', str(e)[:200])
            pgb.close()
        # HTTP-Anmeldung (lokale Testdaten) im Browser hinterlegen: Navigation mit Zugangsdaten in der Adresse
        pg2 = ctx.new_page()
        try: pg2.goto('https://audit:audit@cdn.audit-a.test:%d/auth?tag=authseed' % SP)
        except Exception as e: info('HTTP-Anmeldung hinterlegen', str(e)[:200])
        pg2.close()
        info('Cookies im Browser (nur Namen)', sorted(set(c['name'] + '@' + c['domain'] for c in ctx.cookies())))
        info('HTTP-Anmeldung: Navigation mit Zugangsdaten → Server sah Authorization', [h['auth'] for h in hops('authseed')])

        pg.goto(A_WWW_S + '/page')
        if not ready(pg):
            invalid('Testbrücke im https-Hauptfenster nicht erreichbar'); return finish(ctx)
        ALLS = {'lax', 'strict', 'dflt', 'nonesec'}   # Domain-Cookies der Site über https
        call = lambda o: pg.evaluate(BRIDGE, o)

        # ---------- Positivkontrollen ----------
        t = 'pos1'; r = call({'url': U(A_CDN_S, '/f', t), 'kadriPurpose': 'subtitle'})
        h = hops(t)
        ok('Positiv: https-Hauptfenster → https dieselbe Site (subtitle): Cookies lax/strict/dflt/nonesec, kein hostonly', len(h) == 1 and ALLS <= set(h[0]['cookies']) and 'hostonly' not in h[0]['cookies'], h)
        t = 'pos2'; r = call({'url': U(A_CDN_S, '/f', t), 'kadriPurpose': 'subtitle', 'anonymous': True})
        h = hops(t); ok('Positiv anonym: anonymous true → Anfrage ohne Cookies, Antwort 200', len(h) == 1 and h[0]['cookies'] == [] and r.get('status') == 200, (h, r))
        t = 'pos3'; r = call({'url': U(A_CDN_S, '/auth', t), 'kadriPurpose': 'subtitle'})
        h = hops(t); info('HTTP-Anmeldung: Sitzungsanfrage an /auth (cdn.audit-a.test) → Authorization je Schritt / Status', ([x['auth'] for x in h], r.get('status')))
        t = 'pos3a'; r = call({'url': U(A_CDN_S, '/auth', t), 'kadriPurpose': 'subtitle', 'anonymous': True})
        h = hops(t); ok('HTTP-Anmeldung: anonyme Anfrage an /auth → kein Authorization', all(not x['auth'] for x in h), h)

        # ---------- Weiterleitungen je Schritt ----------
        cases = [
            ('https→http dieselbe Site', R(A_CDN_S, U(A_CDN_H, '/f', 'h1'), 'h1'), 'h1', [ALLS]),
            ('https→https dieselbe Site (Positiv)', R(A_CDN_S, U(A_CDN_S, '/f', 'h2'), 'h2'), 'h2', [ALLS, ALLS]),
            ('https→https fremde Site', R(A_CDN_S, U(B_CDN_S, '/f', 'h3'), 'h3'), 'h3', [ALLS]),
            ('mehrere Weiterleitungen dieselbe Site (3 Schritte)', R(A_CDN_S, R(A_WWW_S, U(A_CDN_S, '/f', 'h4'), 'h4'), 'h4'), 'h4', [ALLS, ALLS, ALLS]),
            ('A→B→A (Rückkehr zur Site)', R(A_CDN_S, R(B_CDN_S, U(A_CDN_S, '/f', 'h5'), 'h5'), 'h5'), 'h5', [ALLS]),
            ('https→http→https dieselbe Site', R(A_CDN_S, R(A_CDN_H, U(A_CDN_S, '/f', 'h6'), 'h6'), 'h6'), 'h6', [ALLS]),
            ('https→fremd→http derselben Site', R(A_CDN_S, R(B_CDN_S, U(A_CDN_H, '/f', 'h7'), 'h7'), 'h7'), 'h7', [ALLS]),
        ]
        for label, url, tag, want in cases:
            r = call({'url': url, 'kadriPurpose': 'subtitle'})
            h = hops(tag)
            if tag in ('h1', 'h3', 'h5', 'h6', 'h7'):   # (Port N-H1-1)
                ok('Weiterleitung ' + label + ' (Port N-H1-1): unzulässiger Schritt und alle folgenden nie gesendet, Aufrufer erhält nur einen Fehler ohne Status',
                   len(h) == 1 and bool(r.get('error')) and not str(r.get('error')).startswith('keine Antwort') and r.get('status') is None, (h, r))
            if len(h) != len(want):
                invalid('Weiterleitung ' + label + ': Schrittzahl ' + str(len(h)) + ' statt ' + str(len(want)), (h, r)); continue
            for i, (x, w) in enumerate(zip(h, want)):
                if w is None:
                    info('Weiterleitung ' + label + ' Schritt %d (%s %s): Cookies' % (i + 1, x['scheme'], x['host']), x['cookies'])
                else:
                    ok('Weiterleitung ' + label + ' Schritt %d (%s %s): Cookies %s' % (i + 1, x['scheme'], x['host'], sorted(w) or '∅'),
                       (set(x['cookies']) >= w and (w or not x['cookies'])) if w else not x['cookies'], x)
        if BCK:
            t = 'hb'; r = call({'url': R(A_CDN_S, U(B_CDN_S, '/auth', t), t), 'kadriPurpose': 'subtitle'})
            h = hops(t)
            ok('B-Cookies vorhanden: Kontrolle – Browser hält Cookies und HTTP-Anmeldung für Site B', any(c['domain'].lstrip('.') == 'audit-b.test' for c in ctx.cookies()) and any(x['auth'] for x in hops('authseedb')),
               sorted(set(c['name'] + '@' + c['domain'] for c in ctx.cookies())))
            ok('Weiterleitung A-Sitzung → B (/auth, B mit Cookies und hinterlegter HTTP-Anmeldung): Schritt B nie gesendet, Aufrufer erhält nur einen Fehler (Port N-H1-1)',
               len(h) == 1 and bool(r.get('error')) and not str(r.get('error')).startswith('keine Antwort') and r.get('status') is None, (h, r))
            for tag in ('h3', 'h5', 'h7'):
                bh = [x for x in hops(tag) if x['host'].endswith('audit-b.test')]
                ok('B-Cookies vorhanden: Weiterleitungsschritt über B (%s) nie gesendet, 0 Anfragen an B (Port N-H1-1)' % tag, not bh, bh)
        # Authorization über Weiterleitung
        t = 'ha'; r = call({'url': R(A_CDN_S, U(A_CDN_H, '/auth', t), t), 'kadriPurpose': 'subtitle'})
        info('HTTP-Anmeldung: https→http derselben Site, Authorization je Schritt', [(x['scheme'], x['auth']) for x in hops(t)])
        # http-Dokument: http→https derselben Site (Hochstufung)
        pg.goto(A_WWW_H + '/page')
        if ready(pg):
            t = 'up'; r = call({'url': R(A_CDN_H, U(A_CDN_S, '/f', t), t), 'kadriPurpose': 'subtitle'})
            info('http-Dokument: http→https derselben Site: Cookies je Schritt', [(x['scheme'], x['cookies']) for x in hops(t)])
            t = 'hpos'; r = call({'url': U(A_CDN_H, '/f', t), 'kadriPurpose': 'subtitle'})
            h = hops(t); ok('Positiv http-Dokument: http dieselbe Site → lax/strict/dflt (keine Secure-Cookies)', len(h) == 1 and {'lax', 'strict', 'dflt'} <= set(h[0]['cookies']) and 'nonesec' not in h[0]['cookies'], h)
        else: invalid('Testbrücke im http-Hauptfenster nicht erreichbar')
        pg.goto(A_WWW_S + '/page'); ready(pg)

        # ---------- Aufrufer-Köpfe ----------
        for anon in (False, True):
            t = 'hdr%d' % anon
            r = call({'url': U(B_CDN_S, '/f', t), 'kadriPurpose': 'subtitle', 'anonymous': anon,
                      'headers': {'Authorization': 'Basic YXVkaXQ6YXVkaXQ=', 'COOKIE': 'x=1', 'cookie2': 'y', 'PROXY-AUTHORIZATION': 'z'}})
            h = hops(t); ok('Aufrufer-Köpfe (fremde Site, anonymous %s): Server sieht weder Cookie noch Authorization' % anon, len(h) == 1 and not h[0]['cookies'] and not h[0]['auth'], (h, r))
        t = 'hdr2'; r = call({'url': U(A_CDN_S, '/f', t), 'kadriPurpose': 'subtitle', 'anonymous': True, 'headers': {'Authorization': 'Basic YXVkaXQ6YXVkaXQ='}})
        h = hops(t); ok('Aufrufer-Köpfe (dieselbe Site, anonym): kein Authorization (keine Ersatzsitzung)', len(h) == 1 and not h[0]['auth'] and not h[0]['cookies'], h)

        # ---------- Nebenläufigkeit: Sitzung A hält die Kopfphase; gleichzeitig Sitzung aus Tab B mit Weiterleitung nach A ----------
        pb = ctx.new_page(); pb.goto(B_WWW_S + '/page')
        if ready(pb):
            pg.evaluate(FIRE, {'url': U(A_CDN_S, '/h', 'c1', ms=3000), 'kadriPurpose': 'subtitle'})
            time.sleep(0.6)
            rb = pb.evaluate(BRIDGE, {'url': R(B_CDN_S, U(A_CDN_S, '/f', 'c2'), 'c2'), 'kadriPurpose': 'subtitle'})
            c1, c2 = hops('c1'), hops('c2')
            ok('Nebenläufigkeit (Kopfphase): Anfrage aus Tab B erreicht A ohne A-Cookies', c2 and all(not x['cookies'] for x in c2 if 'audit-a' in x['host']), (c1, c2))
            ok('Nebenläufigkeit (Kopfphase): Anfrage aus Tab B startet erst nach dem Kopf von A (serialisiert)', c1 and c2 and c2[0]['t'] >= c1[0]['t'] + 2.5, (c1, c2))
            # M9-artig: Körper verzögert. A: Kopf sofort, Körper 4 s; währenddessen Tab B → Weiterleitung nach A
            pg.evaluate(FIRE, {'url': U(A_CDN_S, '/b', 'm1', ms=4000), 'kadriPurpose': 'subtitle', 'responseType': 'arraybuffer'})
            time.sleep(0.8)
            rules_mid = sw_rules(sw)
            rb = pb.evaluate(BRIDGE, {'url': R(B_CDN_S, U(A_CDN_S, '/f', 'm2'), 'm2'), 'kadriPurpose': 'subtitle'})
            m1, m2 = hops('m1'), hops('m2')
            ok('Körperphase (M9): Regeln während des Körpers ohne Ausnahme/Regel 81', not any(x['id'] == 81 or x.get('ex') for x in rules_mid), rules_mid)
            ok('Körperphase (M9): Anfrage aus Tab B erreicht A während des Körpers von A ohne A-Cookies', m2 and all(not x['cookies'] for x in m2 if 'audit-a' in x['host']), (m1, m2))
            ok('Körperphase (M9): Anfrage aus Tab B lief tatsächlich während des Körpers (vor dessen Ende)', m1 and m2 and m2[-1]['t'] < m1[0]['t'] + 4.0, (m1, m2))
        else: invalid('Testbrücke in Tab B nicht erreichbar')
        time.sleep(4)
        rr = sw_rules(sw); ok('nach allen Fällen: keine Regel 81, Regel 80 ohne Ausnahme, keine temporären Regeln', not any(x['id'] == 81 or x.get('ex') or x['id'] >= 1000 for x in rr), rr)

        # ---------- Navigation/BFCache: wartende Anfrage des alten Dokuments ----------
        for label, dest in (('fremde Site (BFCache-Kandidat)', B_WWW_S + '/page'), ('dieselbe Origin (neues Dokument)', A_WWW_S + '/page?n=2')):
            pg.goto(A_WWW_S + '/page'); ready(pg)
            tag = 'nav' + str(len(LOG))
            pg.evaluate(FIRE, {'url': U(A_CDN_S, '/h', tag + 'h', ms=2500), 'kadriPurpose': 'subtitle'})
            time.sleep(0.4)
            pg.evaluate(FIRE, {'url': U(A_CDN_S, '/f', tag + 'q'), 'kadriPurpose': 'subtitle'})
            time.sleep(0.2)
            pg.goto(dest); time.sleep(3.5)
            q = hops(tag + 'q')
            ok('Navigation nach ' + label + ': wartende Sitzungsanfrage des alten Dokuments nicht gesendet', not q, q)
            if 'BFCache' in label:
                pg.go_back(); time.sleep(1.5)
                persisted = pg.evaluate('() => (performance.getEntriesByType("navigation")[0] || {}).type')
                info('Navigation zurück: Navigationstyp (back_forward = aus BFCache oder neu geladen)', persisted)
                time.sleep(1)
                ok('nach Rückkehr: wartende Anfrage weiterhin nicht gesendet', not hops(tag + 'q'), hops(tag + 'q'))

        # ---------- harter SW-Stopp während der Kopfphase ----------
        pg.goto(A_WWW_S + '/page'); ready(pg)
        ext_id = sw.url.split('/')[2]
        pg.evaluate(FIRE, {'url': R(A_CDN_S, U(A_CDN_S, '/h', 'swh', ms=6000), 'swh'), 'kadriPurpose': 'subtitle'})
        time.sleep(1.2)
        before = sw_rules(sw)
        cdp = ctx.browser.new_browser_cdp_session() if ctx.browser else None
        stopped = False
        try:
            tg = pg.context.new_cdp_session(pg)
            tg.send('ServiceWorker.enable'); tg.send('ServiceWorker.stopAllWorkers'); stopped = True
        except Exception as e:
            info('SW-Stopp über CDP nicht möglich', str(e)[:200])
        time.sleep(1.5)
        op = ctx.new_page(); op.goto('chrome-extension://%s/options.html' % ext_id)
        during = op.evaluate('() => chrome.declarativeNetRequest.getSessionRules().then((r) => r.filter((x) => x.id === 80 || x.id === 81 || x.id >= 1000).map((x) => ({ id: x.id, ex: x.condition.excludedRequestDomains || null, dom: x.condition.requestDomains || null })))')
        info('SW-Stopp: Regeln vor dem Stopp (Kopfphase)', before)
        info('SW-Stopp: Regeln bei gestopptem Worker (aus der Einstellungsseite gelesen)', during)
        info('SW-Stopp: Sitzungsanfrage nach dem Stopp – Schritte beim Server', hops('swh'))
        op.close()
        # Neustart durch neue Anfrage aus Tab B mit Weiterleitung nach A
        pb.goto(B_WWW_S + '/page'); ready(pb)
        rb = pb.evaluate(BRIDGE, {'url': R(B_CDN_S, U(A_CDN_S, '/f', 'swr'), 'swr'), 'kadriPurpose': 'subtitle'})
        h = hops('swr')
        sw2 = ctx.service_workers[-1] if ctx.service_workers else sw
        ok('nach SW-Neustart: erste Anfrage (B→A) erreicht A ohne A-Cookies', h and all(not x['cookies'] for x in h if 'audit-a' in x['host']), (h, rb))
        try:
            after = sw_rules(sw2); ok('nach SW-Neustart: keine hängende Regel 81/Ausnahme', not any(x['id'] == 81 or x.get('ex') for x in after), after)
        except Exception as e: invalid('Regeln nach Neustart nicht lesbar', e)
        ok('SW-Stopp tatsächlich ausgelöst', stopped, '')
        finish(ctx)

def finish(ctx):
    try: ctx.close()
    except Exception: pass
    print('ERGEBNIS: %d von %d (INFO %d, INVALID %d)' % (RES['ok'], RES['ok'] + RES['fail'], RES['info'], RES['invalid']), flush=True)

if __name__ == '__main__':
    try: main()
    except Exception as e:
        import traceback; traceback.print_exc(); RES['invalid'] += 1; print('ABBRUCH', e)
    sys.exit(1 if RES['fail'] else 3 if RES['invalid'] else 0)
