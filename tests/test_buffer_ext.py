"""Filmvorrat und Netzaussetzer in der Erweiterung (src/127, src/170, src/230): echter Player, gedrosselte Leitung, Server mit Ausfällen.

  vorrat <mp4|frag|webm|hls>     nach 30 s liegt deutlich mehr voraus als früher (24 s); ein kurzer Netzausfall ist nicht zu sehen; 20 s zurück geht
                                 ohne neuen Abruf
  leer <mp4|frag|webm|hls>       der Ausfall dauert länger als der Vorrat: Meldung, danach geht es im eigenen Player von selbst weiter
  lang <mp4|frag|webm|hls>       45 s ohne Netz: Player und Stelle bleiben, danach geht es von selbst weiter
  sperre mp4                     der Server lässt Kadri nach einem Sprung dauerhaft nicht mehr heran: nach rund zehn Sekunden übernimmt das Video der Seite
Film und Lage wie tests/test_preview_speed_ext.py (wird dort erzeugt, 5 Minuten)."""
import http.server, os, socket, struct, sys, threading, time

ARGS = sys.argv[1:]
from common import check, invalid, done, launch, online, real_tap, sync_playwright
from test_preview_speed_ext import TMP, make

CASE, KIND = (ARGS + ['vorrat', 'mp4'][len(ARGS):])[:2]
PORT = 8869
SITE, CDN = 'http://www.kadri-a.test:%d' % PORT, 'http://cdn.kadri-b.test:%d' % PORT
FILES = {'mp4': 'f.mp4', 'frag': 'frag.mp4', 'webm': 'f.webm', 'hls': 'x.m3u8'}
RATE, LAT = 6e6, 0.06
OFF = ['']   # '' | 'weg' (alles) | 'eigene' (nur Abrufe von Kadri)
LOG, LOCK, FREE = [], threading.Lock(), [0.0]


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def gone(self):
        return OFF[0] == 'weg' or OFF[0] == 'eigene' and self.headers.get('Sec-Fetch-Dest', '') not in ('video', 'audio')

    def cut(self):   # Verbindung hart weg, wie bei einem Netzausfall
        try:
            self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0)); self.connection.close()
        except OSError:
            pass
        self.close_connection = True

    def out(self, code, body=b'', ct='text/plain', extra=(), entry=None):
        try:
            self.send_response(code)
            for k, v in [('Content-Type', ct), ('Content-Length', str(len(body))), ('Access-Control-Allow-Origin', '*'), ('Access-Control-Expose-Headers', 'Content-Range, ETag'), *extra]:
                self.send_header(k, v)
            self.end_headers()
            if entry is None:
                self.wfile.write(body); return
            self.wfile.flush(); self.connection.setsockopt(6, 1, 1)
            for i in range(0, len(body), 8192):
                if self.gone():
                    self.cut(); return
                c = body[i:i + 8192]
                with LOCK:
                    now = time.time(); FREE[0] = max(now, FREE[0]) + len(c) * 8 / RATE; w = FREE[0] - now
                time.sleep(max(0, w)); self.wfile.write(c); self.wfile.flush(); entry['got'] = i + len(c)
        except OSError:
            self.close_connection = True

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page':
            return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Vorrat</title><body style="margin:0"><div style="height:50px"></div>'
                                  '<video id=v src="%s/m/%s" autoplay playsinline style="width:360px;height:202px"></video>' % (CDN, FILES[KIND])).encode(), 'text/html; charset=utf-8')
        if p[0] != 'm' or not (TMP / p[-1]).exists():
            return self.out(404)
        e = dict(leaf=p[-1], own=self.headers.get('Sec-Fetch-Dest', '') not in ('video', 'audio'), range=self.headers.get('Range', ''), cookie='Cookie' in self.headers, got=0, off=OFF[0])
        LOG.append(e)
        if self.gone():
            return self.cut()
        time.sleep(LAT)
        body, ct = (TMP / p[-1]).read_bytes(), {'ts': 'video/mp2t', 'webm': 'video/webm', 'm3u8': 'application/vnd.apple.mpegurl'}.get(p[-1].rsplit('.', 1)[1], 'video/mp4')
        if not e['range']:
            return self.out(200, body, ct, [('Accept-Ranges', 'bytes')], e)
        a, _, z = e['range'][6:].partition('-'); a = int(a); z = min(int(z) if z else len(body) - 1, len(body) - 1)
        self.out(206, body[a:z + 1], ct, [('Accept-Ranges', 'bytes'), ('ETag', '"e"'), ('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body)))], e)


ROOT = "document.querySelector('[data-kadri-test]').shadowRoot"
WATCH = """() => { const r = %s, w = r.querySelector('.vp'), k = r.querySelector('.vv'), v = document.getElementById('v'); window.__w = [];
 setInterval(() => { const own = !k.srcObject && !w.classList.contains('direct'), m = own ? k : k.srcObject ? v : v, b = m.buffered; let a = 0; for (let i = 0; i < b.length; i++) if (b.start(i) <= m.currentTime + .1 && b.end(i) > m.currentTime) a = b.end(i) - m.currentTime;
  const t = r.querySelector('.toast.on'); window.__w.push({ p: performance.now(), t: m.currentTime, own, a, paused: m.paused, say: t ? t.textContent : '', ctl: w.dataset.ctl || '' }); }, 50); }""" % ROOT


def main():
    make(); dev = online()
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    N = CASE + ' ' + KIND
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server', '--unsafely-treat-insecure-origin-as-secure=' + SITE + ',' + CDN])
        ctx.add_cookies([dict(name='sitz', value='geheim', url=CDN)])
        pg = ctx.pages[0]; pg.goto(SITE + '/page/x'); pg.wait_for_function('() => v.currentTime > 1 && !v.paused', timeout=20000)
        try:
            real_tap(pg)
        except Exception:
            pg.wait_for_timeout(500); real_tap(pg)
        pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".vp"); return !!w && getComputedStyle(w).display !== "none"; }', timeout=8000)
        t0 = time.time(); pg.evaluate(WATCH)
        if not pg.evaluate('() => navigator.onLine'):
            invalid(N, 'Browser meldet offline'); ctx.close(); done(); return
        last = lambda: pg.evaluate('() => window.__w[window.__w.length - 1]')
        now = lambda: pg.evaluate('() => performance.now()')
        since = lambda a: pg.evaluate('(a) => window.__w.filter((x) => x.p >= a)', a)
        still = lambda w: round(sum(y['p'] - x['p'] for x, y in zip(w, w[1:]) if y['t'] == x['t'] and not y['paused']))
        loaded = lambda: sum(e['got'] for e in LOG if e['own'] and e['got'] > 60000)
        jump = lambda d: pg.evaluate("(d) => { const k = %s.querySelector('.vv'); window.__z = k.currentTime + d; k.currentTime = window.__z; return performance.now(); }" % ROOT, d)
        if CASE == 'vorrat':
            time.sleep(30); x = last()
            check(N + ': nach 30 s läuft der eigene Player mit deutlich mehr als 24 s Vorrat', x['own'] and x['a'] >= 40, x)
            a = now(); OFF[0] = 'weg'; time.sleep(9); OFF[0] = ''; time.sleep(4); w = since(a)
            check(N + ': 9 s ganz ohne Netz sind nicht zu sehen (kein Halt, keine Meldung, gleicher Player)', still(w) <= 150 and all(q['own'] and not q['paused'] and 'Verbindung' not in q['say'] for q in w), dict(still=still(w), last=w[-1]))
            time.sleep(1); n = loaded(); a = jump(-20); time.sleep(2); w = since(a); z = pg.evaluate('() => window.__z')
            hit = next((round(q['p'] - a) for q in w if q['t'] > z + 0.05), None)
            check(N + ': 20 s zurück geht sofort (unter 0,6 s)', hit is not None and hit < 600, hit)
            if KIND != 'hls':
                span = [e for e in LOG if e['own'] and e['got'] > 60000]
                check(N + ': der eigene Player hat keine Filmstelle doppelt geladen', len({e['range'] for e in span}) == len([e for e in span if not e['off']]) or len(span) - len({e['range'] for e in span}) <= 1, [e['range'] for e in span])
        elif CASE == 'leer':
            time.sleep(8); x = last(); a = now(); OFF[0] = 'weg'; time.sleep(x['a'] + 9); mid = last(); OFF[0] = ''
            back = None; t1 = time.time()
            while time.time() - t1 < 12 and back is None:
                q = last(); back = round(time.time() - t1, 1) if q['t'] > mid['t'] + 0.3 else None; time.sleep(0.1)
            time.sleep(2); w = since(a); z = w[-1]
            check(N + ': ohne Netz spielt der Vorrat bis zum Ende, dann wartet der eigene Player', x['own'] and mid['own'] and mid['t'] - x['t'] >= x['a'] - 1.5 and mid['a'] < 1, dict(vorher=x, mid=mid))
            check(N + ': kommt das Netz zurück, geht es von selbst weiter (unter 9 s, nicht angehalten, kein anderer Weg)', back is not None and back < 9 and z['own'] and not z['paused'], dict(back=back, z=z))
            if KIND != 'hls':
                said = {q['say'] for q in w if q['say']}
                check(N + ': Meldung sagt, dass es von selbst weitergeht', any('von selbst weiter' in s or 'by itself' in s for s in said), said)
        elif CASE == 'lang':
            time.sleep(16); x = last(); a = now(); OFF[0] = 'weg'; time.sleep(45); mid = last(); OFF[0] = ''; time.sleep(6); w = since(a); z = w[-1]
            check(N + ': 45 s ohne Netz: gleicher Player, nie angehalten, nie zurückgesprungen', x['own'] and all(q['own'] and not q['paused'] for q in w) and all(r['t'] >= q['t'] - 0.05 for q, r in zip(w, w[1:])), dict(vorher=x, z=z))
            check(N + ': 6 s nach der Rückkehr des Netzes läuft es wieder und lädt vor', z['t'] > mid['t'] + 1.5 and z['a'] > 1, dict(mid=mid, z=z))
        else:
            time.sleep(14); x = last(); OFF[0] = 'eigene'; a = jump(150); t1 = time.time(); out = None
            while time.time() - t1 < 24 and out is None:
                q = last(); out = round(time.time() - t1, 1) if not q['own'] and q['t'] > 140 and not q['paused'] else None; time.sleep(0.2)
            check(N + ': Server sperrt Kadri dauerhaft aus → nach dem Sprung übernimmt das Video der Seite (8 bis 20 s)', x['own'] and out is not None and 6 <= out <= 20, dict(out=out, last=last()))
        own = [e for e in LOG if e['own'] and e['leaf'] != 'x']
        check(N + ': kein Abruf von Kadri mit Cookies', own and not any(e['cookie'] for e in own), len(own))
        print('  Dauer %.0f s, eigene Abrufe %d' % (time.time() - t0, len(own)))
        ctx.close()
    if dev is not None:
        os.close(dev)
    done()


main()
