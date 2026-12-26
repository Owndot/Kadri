"""Vorschaubild beim Spulen: groß und scharf genug, rechtzeitig unterm Finger, und aus der kleinen Fassung, wenn es eine gibt.

Film 6 Minuten in 1080p (3 Mbit/s) und 360p; in der Bildmitte je 10 s eine Farbe (daran wird das Bild geprüft). Alle 16 ms wird
festgehalten, was unter dem Finger zu sehen ist: Stelle des Bildes, abgedunkelt oder nicht, Bildpunkte, Größe des Kastens.
  mp4    eine Datei mit zwei Fassungen: die Bilder kommen aus der kleinen („zweites Video“), der Film bleibt die große
  einzel nur die große Datei · fremd: die „kleine Fassung“ ist ein anderes Video (andere Länge) – wird nie gezeigt
  haus   beide Fassungen liegen bei der angemeldeten Seite selbst (Cookie gesetzt): die kleine wird trotzdem ohne Cookie gelesen
  hls    drei Stufen (144p/360p/1080p): Bilder aus der kleinsten Stufe, die für den Kasten reicht
  VIEW_ONLY=mp4:gut,hls:mittel   einzelne Fälle   ·   VIEW_MESS=1   nur messen   ·   VIEW_CPU=5   Rechenleistung eines Handys"""
import http.server, os, subprocess, tempfile, threading, time
from pathlib import Path

from common import check, done, launch, real_tap, sync_playwright
from h2c_ui import bar_box, show_ctl

PORT = 8873
SITE, CDN = 'http://www.kadri-a.test:%d' % PORT, 'http://cdn.kadri-b.test:%d' % PORT
NETS = {'gut': (40e6, 0.04), 'mittel': (8e6, 0.12), 'schlecht': (3.2e6, 0.25)}   # Bit/s, Laufzeit
ONLY = [x for x in os.environ.get('VIEW_ONLY', '').split(',') if x]
MESS = bool(os.environ.get('VIEW_MESS'))
WAIT = {n: float(os.environ.get('VIEW_WAIT', w)) for n, w in (('gut', 5), ('mittel', 12), ('schlecht', 8))}
SHOT = os.environ.get('SHOT_DIR')
CPU = float(os.environ.get('VIEW_CPU', '1'))
TMP = Path(tempfile.gettempdir()) / 'kadri-sicht-v1'
D = 360
COLORS = ['c00000', '00c000', '0000c0', 'c0c000', 'c000c0', '00c0c0']


def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)


def make():
    if (TMP / 'fertig').exists():
        return
    TMP.mkdir(exist_ok=True); src = ['-f', 'lavfi', '-i', 'testsrc2=s=1920x1080:r=24:d=60']
    for c in COLORS:
        src += ['-f', 'lavfi', '-i', 'color=c=0x%s:s=320x180:r=24:d=10' % c]
    enc = ['-c:v', 'libx264', '-preset', 'ultrafast', '-g', '96', '-keyint_min', '96', '-sc_threshold', '0']
    au = ['-map', '7:a', '-c:a', 'aac', '-b:a', '64k']
    ff(*src, '-f', 'lavfi', '-i', 'sine=frequency=300:duration=60', '-filter_complex',
       ''.join('[%d:v]' % (i + 1) for i in range(6)) + 'concat=n=6:v=1[c];[0:v][c]overlay=800:450,format=yuv420p,split=3[a][b0][d0];[b0]scale=640:360[b];[d0]scale=256:144[d]',
       '-map', '[a]', *au, *enc, '-b:v', '3M', '-maxrate', '3500k', '-bufsize', '3M', str(TMP / 'a.mp4'),
       '-map', '[b]', *au, *enc, '-b:v', '450k', '-maxrate', '550k', '-bufsize', '500k', str(TMP / 'b.mp4'),
       '-map', '[d]', *au, *enc, '-b:v', '120k', '-maxrate', '150k', '-bufsize', '150k', str(TMP / 'd.mp4'))
    for f, o in (('a', 'gross'), ('b', 'klein'), ('d', 'mini')):
        ff('-stream_loop', '5', '-i', str(TMP / (f + '.mp4')), '-c', 'copy', '-t', str(D), '-movflags', '+faststart', str(TMP / (o + '.mp4')))
        ff('-i', str(TMP / (o + '.mp4')), '-c', 'copy', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod', '-hls_segment_filename', str(TMP / (o + '%d.ts')), str(TMP / (o + '.m3u8')))
    ff('-stream_loop', '5', '-i', str(TMP / 'b.mp4'), '-vf', 'hue=h=120', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '96', '-b:v', '300k', '-c:a', 'copy', '-t', '340', '-movflags', '+faststart', str(TMP / 'anderes.mp4'))
    (TMP / 'x.m3u8').write_text('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=220000,RESOLUTION=256x144\nmini.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=620000,RESOLUTION=640x360\nklein.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=3700000,RESOLUTION=1920x1080\ngross.m3u8\n')
    (TMP / 'fertig').touch()


make()
LOG, NET = [], ['gut']
LOCK, FREE = threading.Lock(), [0.0]
TAG = {'mp4': [('gross', 1080), ('klein', 360)], 'einzel': [('gross', 1080)], 'fremd': [('gross', 1080), ('anderes', 360)], 'haus': [('gross', 1080), ('klein', 360)]}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, code, body=b'', ct='text/plain', extra=(), slow=False):
        try:
            self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
            for k, v in extra:
                self.send_header(k, v)
            self.end_headers()
            if not slow:
                return self.wfile.write(body)
            self.wfile.flush(); rate = NETS[NET[0]][0] / 8; self.connection.setsockopt(6, 1, 1)
            for i in range(0, len(body), 16384):   # gemeinsame Leitung
                c = body[i:i + 16384]
                with LOCK:
                    now = time.time(); FREE[0] = max(now, FREE[0]) + len(c) / rate; w = FREE[0] - now
                time.sleep(max(0, w)); self.wfile.write(c); self.wfile.flush()
        except OSError:
            self.close_connection = True

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page':
            src = ''.join('<source src="%s/m/%s.mp4" type="video/mp4" res="%d" label="%dp">' % (SITE if p[1] == 'haus' else CDN, f, r, r) for f, r in TAG.get(p[1], []))
            att = '' if src else ' src="%s/m/x.m3u8"' % CDN
            return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Sicht</title><body style="margin:0"><div style="height:50px"></div>'
                                  '<video id=v%s autoplay playsinline style="width:360px;height:202px">%s</video>' % (att, src)).encode(), 'text/html; charset=utf-8', [('Set-Cookie', 'sitzung=geheim; Path=/')])
        f = TMP / p[-1]
        if p[0] != 'm' or not f.exists():
            return self.out(404)
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio'); rg = self.headers.get('Range', ''); n = f.stat().st_size
        LOG.append(dict(t=time.time(), leaf=f.name, native=native, cookie=self.headers.get('Cookie', ''), size=0)); time.sleep(NETS[NET[0]][1])
        ct = {'ts': 'video/mp2t', 'm3u8': 'application/vnd.apple.mpegurl'}.get(f.suffix[1:], 'video/mp4'); a, z = 0, n - 1
        if rg:
            x, _, y = rg[6:].partition('-'); a = int(x); z = min(int(y) if y else n - 1, n - 1)
        if native: z = min(z, a + (2 << 20))
        with open(f, 'rb') as h: h.seek(a); body = h.read(z - a + 1)
        LOG[-1]['size'] = len(body)
        self.out(206 if rg else 200, body, ct, [('Accept-Ranges', 'bytes'), ('ETag', '"e"')] + ([('Content-Range', 'bytes %d-%d/%d' % (a, z, n))] if rg else []), True)


WATCH = """() => { const r = document.querySelector('[data-kadri-test]').shadowRoot, pr = r.querySelector('.vprev'), cv = pr.querySelector('canvas'), bx = pr.querySelector('.vpbox'), k = r.querySelector('.vv'), v = document.getElementById('v');
 window.__w = []; clearInterval(window.__wi); window.__wi = setInterval(() => { const c = pr.classList, on = c.contains('on'), vis = on && c.contains('img') && !c.contains('noimg') && !c.contains('timeonly'); let rgb = null;
  if (vis) try { const d = cv.getContext('2d').getImageData(cv.width / 2 | 0, cv.height / 2 | 0, 1, 1).data; rgb = [d[0], d[1], d[2]]; } catch (e) { rgb = 'zu'; }
  window.__w.push([performance.now(), vis ? +pr.dataset.t : -1, rgb, on ? pr.querySelector('b').textContent : '', c.contains('stale'), cv.width, bx.offsetWidth, bx.offsetHeight, pr.dataset.n || '0', bx.getBoundingClientRect().top, v.currentTime, k.currentTime, bx.querySelectorAll('video').length > 1]); }, 16); }"""
sec = lambda s: sum(int(p) * 60 ** i for i, p in enumerate(reversed(s.split(' ')[0].split(':')))) if s[:1].isdigit() else -1
right = lambda rgb, t: rgb == 'zu' or all(abs(a - int(COLORS[int(t // 10) % 6][i:i + 2], 16)) < 52 for a, i in zip(rgb, (0, 2, 4)))


def case(ctx, name, net):
    NET[0] = 'gut'; pg = ctx.new_page(); lab = name + '/' + net
    try:
        pg.goto(SITE + '/page/' + name); pg.wait_for_function('() => v.currentTime > 0.8 && !v.paused', timeout=20000); NET[0] = net; FREE[0] = 0; n0 = len(LOG)
        try: real_tap(pg)
        except Exception: pg.wait_for_timeout(500); real_tap(pg)
        pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".vp"); return !!w && getComputedStyle(w).display !== "none"; }', timeout=8000)
        c = ctx.new_cdp_session(pg)
        if CPU > 1: c.send('Emulation.setCPUThrottlingRate', dict(rate=CPU))   # Rechenleistung eines Handys
        pg.evaluate(WATCH); time.sleep(WAIT[net])
        film = pg.evaluate('() => { const w = window.__w; let s = 0; for (let i = 1; i < w.length; i++) if (w[i][10] === w[i - 1][10] && w[i][11] === w[i - 1][11]) s += w[i][0] - w[i - 1][0]; return Math.round(s - w.length * 1.5); }')
        own = lambda: sum(e['size'] for e in LOG[n0:] if not e['native']) // 1024
        warm = own(); show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / D; dpr = pg.evaluate('devicePixelRatio')
        ev = lambda k, t=0: c.send('Input.dispatchTouchEvent', dict(type=k, touchPoints=[] if k == 'touchEnd' else [dict(x=X(t), y=y, id=1)]))
        now = lambda: pg.evaluate('() => performance.now()'); since = lambda t: pg.evaluate('(t) => window.__w.filter((x) => x[0] >= t)', t)
        fit = lambda x, r=4.1: x[1] >= 0 and abs(x[1] - sec(x[3]) - 0.5) <= r   # (Schlüsselbilder alle 4 s, Anzeige in ganzen Sekunden)
        def share(w, f): return round(100 * sum(1 for x in w if f(x)) / max(1, len(w)))
        # 1) gleichmäßiger Zug über drei Viertel der Leiste, dann liegen lassen; 2) zurück
        ev('touchStart', 20); rest, move, dim, errs, wrong = [], [], [], [], []
        for a, z, n in ((20, 312, 48), (312, 96, 30)):
            t0 = now(); s = time.time()
            for i in range(1, n + 1):
                ev('touchMove', a + (z - a) * i / n); time.sleep(max(0, s + i * 0.025 - time.time()))
            t1 = now(); time.sleep(1.3 if net == 'gut' else 1.8); w = since(t0); m = [x for x in w if x[0] <= t1]
            move.append(share(m, fit)); dim.append(share(m, lambda x: x[1] >= 0 and x[4])); errs += [abs(x[1] - sec(x[3])) for x in m if x[1] >= 0]
            rest.append(next((round(x[0] - t1) for x in w if x[0] >= t1 and not x[4] and fit(x, 3.1)), None)); wrong += [x for x in w if x[2] and not right(x[2], x[1])]
        # 3) Feinsuche: kleine Schritte um die Stelle
        t0 = now(); at = 96
        for d in (6, 6, 6, -9, -9, 6, 12, 12, -15):
            at += d; ev('touchMove', at); time.sleep(0.16)
        w = since(t0); fine = share(w, lambda x: not x[4] and fit(x, 3.1)); wrong += [x for x in w if x[2] and not right(x[2], x[1])]; z = w[-1]
        if SHOT: pg.screenshot(path='%s/vorschau-%s-%s.png' % (SHOT, name, net))
        ev('touchEnd'); leafs = {}
        for e in LOG[n0:]:
            if not e['native']: k = e['leaf'].rstrip('0123456789.ts4mpu8') if e['leaf'].endswith('.ts') else e['leaf'].split('.')[0]; leafs[k] = leafs.get(k, 0) + e['size'] // 1024
        err = round(sum(errs) / max(1, len(errs)), 1)
        print('MESSUNG %-15s Zug: %s %% passend, %s %% abgedunkelt, im Mittel %s s daneben · liegen: richtig nach %s ms · Feinsuche %d %% passend · Bild %d px in %dx%d (Dichte %.2f) · gemerkt %s · %d KB vorher, %s KB · Film stand vorher %d ms' %
              (lab, move, dim, err, rest, fine, z[5], z[6], z[7], z[5] / max(1, z[6] * dpr), z[8], warm, leafs, max(0, film)), flush=True)
        if MESS: return
        check(lab + ': nie ein Bild unter falscher Zeit', not wrong, wrong[:2])
        lim = {'gut': (75, 350, 90), 'mittel': (0, 900, 80), 'schlecht': (0, 1700, 25)}[net]
        check(lab + ': der Film stockt nicht wegen der Bilder', film < 900, film)
        check(lab + ': Finger liegt – das richtige Bild ist da', all(r is not None and r <= lim[1] for r in rest), rest)
        if lim[0]: check(lab + ': beim Ziehen meist ein passendes Bild', min(move) >= lim[0], move)
        check(lab + ': Feinsuche zeigt meist sofort das passende Bild', fine >= lim[2], fine)
        check(lab + ': Kasten so klein wie vorgesehen (164 breit), ganz im Bild', z[6] == 164 and 90 <= z[7] <= 94 and z[9] >= 0, z[6:])
        check(lab + ': Bild scharf genug für den Kasten', z[5] >= 1.5 * z[6], (z[5], z[6]))
        check(lab + ': Bilder direkt dekodiert, ohne zweites Videoelement', not any(x[12] for x in since(0)))
        if name in ('mp4', 'haus'): check(lab + ': Bilder aus der kleinen Fassung', leafs.get('klein', 0) > 100, leafs)
        if name == 'hls': check(lab + ': Bilder aus der Stufe, die für den Kasten reicht', leafs.get('mini', 0) > 100, leafs)
        if name == 'haus':   # (Gegenprobe: Der Browser schickt das Cookie hier wirklich mit – beim Film der Seite)
            check(lab + ': angemeldete Seite, die kleine Fassung trotzdem ohne Cookie', any(e['cookie'] and e['native'] for e in LOG) and not any(e['cookie'] for e in LOG if e['leaf'] == 'klein.mp4'),
                  [(e['leaf'], bool(e['cookie']), e['native']) for e in LOG][-12:])
        else: check(lab + ': ohne Cookies', not any(e['cookie'] for e in LOG[n0:]))
    finally:
        pg.close(); NET[0] = 'gut'


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True; srv.handle_error = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN))])
    sw.evaluate('() => chrome.storage.local.set({ "gm:settings": { seekPreview: "thumb" } })')
    for net in NETS:
        for name in ('mp4', 'einzel', 'fremd', 'haus', 'hls'):
            if not ONLY and not (name in ('fremd', 'haus') and net != 'gut' or name == 'einzel' and net == 'schlecht') or '%s:%s' % (name, net) in ONLY:
                try: case(ctx, name, net)
                except Exception as e:
                    import traceback; print(traceback.format_exc()[-600:]) if MESS else None
                    check('%s/%s Ablauf' % (name, net), False, str(e).split('\n')[0][:300])
    ctx.close()
done()
