"""Unabhängiger Prüfer der App-Übergabe (Produktbau, echte Tipps, nur Loopback, synthetische Adressen).
Je Fall getrennt: logischer Auftrag (Port), Serverabruf (vom Server gesendete Bytes), externe Navigation (CDP intent:).
std-*: externer Standardplayer. Im Produkt nicht einstellbar (defaultPlayer fehlt in SETTING_KEYS), darum Baukopie,
in der nur der Quellwert defaultPlayer auf external steht.
Aufruf: KADRI_EXT=<dist/chrome> GR_ONLY=fall,… python3 grenze.py   (PYTHONPATH = tests des Integrationsstands)"""
import gzip, http.server, os, socket, threading, time
import common as C
import h2c_ui as U
import test_h2c_app_output_ext as A
import test_h2c_hls_session_ext as H

K = 65536
# gzip: Chromium verlangt bei Range-Abrufen identity und verwirft andere Kodierungen (gzip_probe.py) → Ablehnung ist richtig.
START = '/' + A.CASE + '/'
# Fall → (Übergabe erwartet?, Weg)
FAELLE = {
    'cl-65535': (True, 'menu'), 'cl-65536': (True, 'menu'), 'cl-65537': (False, 'menu'),
    'chunk-65535': (True, 'menu'), 'chunk-65536': (True, 'menu'), 'chunk-65537': (False, 'menu'),
    'endlos': (False, 'menu'), 'riesig-206': (True, 'menu'), 'bereich-zu-gross': (False, 'menu'),
    'leer': (False, 'menu'), 'gzip-gross': (False, 'menu'), 'gzip-klein': (False, 'menu'),
    'teil-dann-abriss': (False, 'menu'), 'langsam-ok': (True, 'menu'), 'langsam-spaet': (False, 'menu'),
    'html-200': (False, 'menu'), 'login-umleitung': (False, 'menu'), 'umleitung-mpd': (False, 'menu'),
    'std-ok': (True, 'std'), 'std-403': (False, 'std'), 'std-timeout': (False, 'std'), 'std-fremd': (False, 'std'),
    'std-quellwechsel': (False, 'std'), 'std-direkt': (True, 'std'),
    'quellwechsel': (False, 'menu'), 'schliessen-spaet': (False, 'menu'),
}
ONLY = [x for x in os.environ.get('GR_ONLY', '').split(',') if x]
SENT = {}
ARRIVED = threading.Event()


class Server(A.Server):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        if self.path in (START + 'login?next=film', START + 'x.mpd'):
            b = b'<!doctype html><title>Anmeldung</title><form></form>' if 'login' in self.path else b'<MPD></MPD>'
            self.kopf(200, {'Content-Type': 'text/html' if 'login' in self.path else 'application/dash+xml', 'Content-Length': str(len(b))})
            self.wfile.write(b); SENT['end'] = time.time(); self.close_connection = True
            return
        if self.path != START + A.PLAYLIST or self.headers.get('Range') != 'bytes=0-1':
            return super().do_GET()
        m = self.server.mode
        with H.LOCK:
            H.LOG.append(dict(host=H.HOSTS.get(self.headers['Host']), path=A.PLAYLIST, role='resolve',
                              cookie='demo=' in self.headers.get('Cookie', '')))
        SENT.update(bytes=0, end=None, t0=time.time())
        ARRIVED.set()
        try:
            self.antwort(m)
        except OSError:
            SENT['abbruch'] = True
        SENT['end'] = time.time()
        self.close_connection = True

    def kopf(self, status, hd):
        self.send_response(status)
        for k, v in dict({'Content-Type': 'video/mp4', 'Connection': 'close', 'Cache-Control': 'no-store'}, **hd).items():
            self.send_header(k, v)
        self.end_headers()

    def roh(self, b):
        self.wfile.write(b); self.wfile.flush(); SENT['bytes'] += len(b)

    def stueck(self, b):
        self.wfile.write(b'%x\r\n' % len(b) + b + b'\r\n'); self.wfile.flush(); SENT['bytes'] += len(b)

    def antwort(self, m):
        ok = {'Content-Range': 'bytes 0-1/80', 'Content-Length': '2'}
        if m.startswith('cl-'):
            n = int(m[3:]); self.kopf(200, {'Content-Length': str(n)}); return self.roh(b'x' * n)
        if m.startswith('chunk-') or m == 'endlos':
            n = 40 * 1024 * 1024 if m == 'endlos' else int(m[6:])
            self.kopf(200, {'Transfer-Encoding': 'chunked'})
            while n:
                k = min(n, 8192); self.stueck(b'x' * k); n -= k
            return self.wfile.write(b'0\r\n\r\n')
        if m == 'riesig-206':
            self.kopf(206, {'Content-Range': 'bytes 0-1/5000000000', 'Content-Length': '2'}); return self.roh(b'xx')
        if m == 'bereich-zu-gross':
            self.kopf(206, {'Content-Range': 'bytes 0-65536/5000000000', 'Content-Length': str(K + 1)}); return self.roh(b'x' * (K + 1))
        if m == 'leer':
            return self.kopf(200, {'Content-Length': '0'})
        if m.startswith('gzip'):
            b = gzip.compress(b'x' * (K * 4 if m == 'gzip-gross' else 100))
            self.kopf(200, {'Content-Encoding': 'gzip', 'Content-Length': str(len(b))}); return self.roh(b)
        if m == 'teil-dann-abriss':
            self.kopf(206, {'Content-Range': 'bytes 0-1/80', 'Transfer-Encoding': 'chunked'})
            self.stueck(b'x'); time.sleep(1.5); return   # Verbindung endet ohne Schlussstück
        if m in ('langsam-ok', 'langsam-spaet'):
            self.kopf(206, ok); self.roh(b'x'); time.sleep(3.0 if m == 'langsam-ok' else 4.7); return self.roh(b'x')
        if m == 'html-200':
            b = b'<!doctype html><title>Anmeldung</title>'
            self.kopf(200, {'Content-Type': 'text/html', 'Content-Length': str(len(b))}); return self.roh(b)
        if m in ('login-umleitung', 'umleitung-mpd'):
            return self.kopf(302, {'Location': START + ('login?next=film' if m[0] == 'l' else 'x.mpd'), 'Content-Length': '0'})
        if m == 'std-403':
            self.kopf(403, {'Content-Length': '2'}); return self.roh(b'no')
        if m == 'std-fremd':
            return self.kopf(302, {'Location': H.B + START + 'end.mp4', 'Content-Length': '0'})
        if m == 'std-timeout':
            time.sleep(5)
        if m in ('std-quellwechsel', 'quellwechsel', 'schliessen-spaet'):
            time.sleep(2)
        self.kopf(206, ok); self.roh(b'xx')


def fall(ctx, sw, m):
    soll, weg = FAELLE[m]
    pg = ctx.pages[0]
    sw.evaluate("""() => { self.auftraege = [];
      chrome.runtime.onConnect.addListener(p => { if (p.name === 'kadri-xhr') p.onMessage.addListener(m => {
        if (m.t === 'req' && m.purpose === 'player-resolve') auftraege.push(new URL(m.url).pathname); }); }); }""")
    nav = []
    cdp = C._cdp(pg); cdp.send('Network.enable')

    def netz(e):
        u = e['request']['url']
        if u.startswith('intent:'):
            nav.append((e['wallTime'], u.split('#Intent')[0].split('/')[-1]))
    cdp.on('Network.requestWillBeSent', netz)
    src = 'master.m3u8' if m == 'std-direkt' else A.PLAYLIST
    H.CASES[A.CASE]['pagefetch'] = [('W', src)]
    H.LOG.clear(); SENT.clear(); ARRIVED.clear()
    pg.goto(H.W + START + 'view')
    pg.wait_for_function('v.currentTime > 1 && v.readyState >= 3')
    pg.evaluate('v.muted = false')
    pg.wait_for_timeout(1400)
    if not C.real_tap(pg):
        return C.invalid(m, 'Tipp nicht zugestellt')
    if weg == 'menu':
        farbe = H.frame(pg)
        pg.wait_for_timeout(700)
        if farbe != 'rot' or not U.click(pg, 'Mehr'):
            return C.invalid(m, 'Player oder Menü fehlt')
        pg.wait_for_timeout(400)
        p = A.app_item(pg)
        if not p or nav or sw.evaluate('auftraege'):
            return C.invalid(m, 'Menüeintrag fehlt oder Vorabauftrag')
        pg.mouse.click(*p)
    if m != 'std-direkt':
        t = time.time()
        while not ARRIVED.is_set() and time.time() - t < 3:
            pg.wait_for_timeout(50)
        if not ARRIVED.is_set():
            return C.invalid(m, 'kein Auflösungsabruf am Server')
    if m.endswith('quellwechsel'):
        pg.wait_for_timeout(300)
        pg.evaluate("() => { v.src = v.currentSrc.split('?')[0] + '?neu=1'; v.play().catch(() => {}); }")
    if m == 'schliessen-spaet':
        pg.wait_for_timeout(300)
        if not U.click(pg, 'Schließen'):
            return C.invalid(m, 'Schließen fehlt')
    pg.wait_for_timeout({'langsam-ok': 3400, 'langsam-spaet': 4500, 'std-timeout': 4500, 'teil-dann-abriss': 1900}.get(
        m, 2300 if 'wechsel' in m or 'spaet' in m else 700))
    toast = (U.kadri(pg).get('toast') or {})
    pg.wait_for_timeout(1700)
    k = U.kadri(pg)
    auf = sw.evaluate('auftraege')
    srv = sum(r['role'] == 'resolve' for r in H.LOG)
    print('MESS', m, dict(auftraege=len(auf), server=srv, gesendet=SENT.get('bytes'), nav=[n for _, n in nav],
          navNachEnde=[round(t - SENT['end'], 2) for t, _ in nav] if SENT.get('end') else None,
          hinweis=toast.get('text') if toast.get('on') else None, player=bool(k.get('vp'))), flush=True)
    if soll is None:
        return
    if soll:
        C.check(m + ': genau das bestätigte Ziel wird übergeben', nav and {n for _, n in nav} == {src} and len(nav) <= 2)
        if SENT.get('end'):
            C.check(m + ': Übergabe erst nach vollständiger Antwort', min(t for t, _ in nav or [(0, 0)]) >= SENT['end'] - 0.05)
    else:
        C.check(m + ': keine externe Navigation', not nav)
        if 'wechsel' not in m and 'schliessen' not in m:
            C.check(m + ': Hinweis', 'nicht geöffnet' in (toast.get('text') or ''))
        if weg == 'menu' and 'wechsel' not in m and 'schliessen' not in m:
            C.check(m + ': Player bleibt offen und bedienbar', bool(k.get('vp')) and U.click(pg, 'Mehr'))
        if weg == 'std' and 'wechsel' not in m:
            t1 = pg.evaluate('v.currentTime'); pg.wait_for_timeout(300)
            C.check(m + ': Seitenvideo läuft weiter', pg.evaluate('v.currentTime') != t1)


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'} or not H.media():
        return C.invalid('Aufbau', 'Loopback und Testmedien erforderlich')
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with C.sync_playwright() as p:
            for m in ONLY or FAELLE:
                srv.mode = m
                ctx, sw, _ = C.launch(p, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                    '--unsafely-treat-insecure-origin-as-secure=' + ','.join(H.BASE.values())])
                try:
                    ctx.add_cookies([dict(url=u, name='demo', value='1') for u in H.BASE.values()])
                    fall(ctx, sw, m)
                except Exception as e:
                    C.invalid(m, type(e).__name__ + ': ' + str(e)[:160])
                finally:
                    ctx.close()
    finally:
        srv.shutdown(); srv.server_close(); C.shutdown()


if __name__ == '__main__':
    main(); C.done(); raise SystemExit(C.exit_code())
