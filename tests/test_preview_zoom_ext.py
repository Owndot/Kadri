"""Lupe beim Spulen: Zwischenbilder statt nur Schlüsselbilder – und die Vorschau auf Seiten, die ihren DASH-Stream selbst abspielen.

Film 3 Minuten, 24 Bilder/s, Schlüsselbild nur alle 5 s. Jedes Bild trägt oben seine Nummer als Muster aus 12 Feldern. So wird
gemessen, welches Bild des Films wirklich im Vorschaukasten steht – nicht nur, was Kadri dafür hält.
  mp4   eine Datei                            hls   Stream (TS, Stücke 5 s)
  dash  die Seite spielt VP9/WebM selbst und schreibt jede Stückadresse um: Bilder kommen aus der kleinen Stufe des Manifests,
        erst wenn der Bildvergleich passt     falsch  Manifest eines anderen Films gleicher Länge: nie ein Bild daraus
  zwei  wie dash, das Manifest nennt zwei Server, der erste gibt nichts heraus: Bilder vom zweiten
  zu    wie dash, der Server gibt die Stücke unter den Adressen des Manifests nicht heraus: nur schon Gesehenes
  ZOOM_ONLY=mp4:gut,dash:mittel   ·   ZOOM_MESS=1 nur messen   ·   ZOOM_CPU=5   Rechenleistung eines Handys"""
import base64, http.server, os, shutil, subprocess, tempfile, threading, time
from pathlib import Path

import numpy as np

from common import check, done, launch, real_tap, sync_playwright
from h2c_ui import bar_box, show_ctl

PORT = 8879
SITE, CDN = 'http://www.kadri-a.test:%d' % PORT, 'http://cdn.kadri-b.test:%d' % PORT
NETS = {'gut': (40e6, 0.04), 'mittel': (8e6, 0.12), 'schlecht': (2.5e6, 0.25)}
ONLY = [x for x in os.environ.get('ZOOM_ONLY', '').split(',') if x]
MESS, CPU, SHOT = bool(os.environ.get('ZOOM_MESS')), float(os.environ.get('ZOOM_CPU', '1')), os.environ.get('SHOT_DIR')
TMP = Path(tempfile.gettempdir()) / 'kadri-lupe-v1'
D, FPS, N = 180, 24, 180 * 24
LIB = Path(__file__).resolve().parent / 'web' / 's4a'


def frames(out, seed):
    """Rohbilder 640x360: bewegter Hintergrund, oben 12 Felder = Bildnummer (hell 1, dunkel 0)."""
    rng = np.random.default_rng(seed); y, x = np.mgrid[0:360, 0:640]
    base = [(110 + 60 * np.sin(x / (37 + 9 * k) + k) * np.cos(y / (29 + 7 * k))).astype(np.float32) for k in range(4)]
    path = np.cumsum(rng.normal(0, 1, (N // FPS + 2, 2)), axis=0) * 60
    noise = rng.integers(0, 14, (8, 360, 640), dtype=np.uint8); uv = np.full((180 * 320 * 2,), 128, np.uint8).tobytes()
    for n in range(N):
        s = n / FPS; i = int(s); f = s - i; cx, cy = path[i] * (1 - f) + path[i + 1] * f; w = (np.sin(s / 7 + seed) + 1) / 2
        g = np.roll(base[(i // 20 + seed) % 4] * w + base[(i // 20 + 1 + seed) % 4] * (1 - w), int(8 * s), 1)
        g = np.where((x - 320 - 250 * np.sin(cx / 90)) ** 2 + (y - 220 - 90 * np.sin(cy / 70)) ** 2 < 70 ** 2, 225, g).astype(np.uint8) + noise[n % 8]
        for b in range(12): g[0:60, 32 + b * 48:80 + b * 48] = 225 if n >> b & 1 else 25
        out.write(g.tobytes()); out.write(uv)


def ff(*a, **k): subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True, **k)


def film(k, seed):
    d = TMP / k; d.mkdir(exist_ok=True); au = ['-f', 'lavfi', '-i', 'sine=frequency=%d:duration=%d:sample_rate=48000' % (300 + 200 * seed, D)]
    vp = lambda i, br: ['-c:v:%d' % i, 'libvpx-vp9', '-b:v:%d' % i, br]
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', '640x360', '-r', str(FPS), '-i', '-', *au,
                          '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'veryfast', '-bf', '2', '-g', '120', '-keyint_min', '120', '-sc_threshold', '0', '-b:v', '900k', '-maxrate', '1200k', '-bufsize', '1500k',
                          '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', str(d / 'a.mp4'),
                          '-filter_complex', '[0:v]split[b0][c0];[c0]scale=256:144[c]', '-map', '[b0]', '-map', '[c]', '-map', '1:a', *vp(0, '500k'), *vp(1, '110k'), '-deadline', 'realtime', '-cpu-used', '8', '-g', '120', '-keyint_min', '120',
                          '-c:a', 'libopus', '-b:a', '48k', '-f', 'dash', '-seg_duration', '5', '-use_template', '1', '-use_timeline', '1', '-dash_segment_type', 'webm',
                          '-init_seg_name', 'init-$RepresentationID$.webm', '-media_seg_name', 'chunk-$RepresentationID$-$Number%05d$.webm', '-adaptation_sets', 'id=0,streams=v id=1,streams=a', str(d / 'manifest.mpd')], stdin=subprocess.PIPE)
    frames(p.stdin, seed); p.stdin.close(); assert p.wait() == 0
    ff('-i', str(d / 'a.mp4'), '-c', 'copy', '-f', 'hls', '-hls_time', '5', '-hls_playlist_type', 'vod', '-hls_segment_filename', str(d / 's%d.ts'), str(d / 'x.m3u8'))


def make():
    if (TMP / 'fertig').exists(): return
    TMP.mkdir(exist_ok=True); L = [threading.Thread(target=film, args=a) for a in (('a', 1), ('b', 2))]
    for t in L: t.start()
    for t in L: t.join()
    (TMP / 'fertig').touch()


make()
if os.environ.get('ZOOM_MAKE'): raise SystemExit(0)
LOG, NET, LOCK, FREE = [], ['gut'], threading.Lock(), [0.0]
OWN = lambda mpd, frm: ("<video id=v autoplay muted playsinline style='width:360px;height:202px'></video><script src='/lib/own.js'></script><script>S4A.start({ video: document.getElementById('v'), mpd: '%s/m/%s/manifest.mpd', mode: 'main', vid: '0', aid: '2', token: true%s });</script>"
                        % (CDN, mpd, ", from: '%s'" % frm if frm else ''))
PAGE = {'mp4': '<video id=v src="%s/m/a/a.mp4" autoplay muted playsinline style="width:360px;height:202px"></video>' % CDN, 'hls': '<video id=v src="%s/m/a/x.m3u8" autoplay muted playsinline style="width:360px;height:202px"></video>' % CDN,
        'dash': OWN('a', ''), 'zwei': OWN('zwei', ''), 'falsch': OWN('b', 'a'), 'zu': OWN('zu', '')}
CT = {'.ts': 'video/mp2t', '.m3u8': 'application/vnd.apple.mpegurl', '.mpd': 'application/dash+xml', '.webm': 'video/webm', '.mp4': 'video/mp4'}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a): pass

    def out(self, code, body=b'', ct='text/plain', extra=(), slow=False):
        try:
            self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body))); self.send_header('Access-Control-Allow-Origin', '*')
            for k, v in extra: self.send_header(k, v)
            self.end_headers()
            if not slow: return self.wfile.write(body)
            self.wfile.flush(); rate = NETS[NET[0]][0] / 8; self.connection.setsockopt(6, 1, 1)
            for i in range(0, len(body), 16384):
                c = body[i:i + 16384]
                with LOCK: now = time.time(); FREE[0] = max(now, FREE[0]) + len(c) / rate; w = FREE[0] - now
                time.sleep(max(0, w)); self.wfile.write(c); self.wfile.flush()
        except OSError: self.close_connection = True

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page': return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Lupe</title><body style="margin:0"><div style="height:50px"></div>' + PAGE[p[1]]).encode(), 'text/html; charset=utf-8', [('Set-Cookie', 'sitzung=geheim; Path=/')])
        if p[0] == 'lib': return self.out(200, (LIB / 'own.js').read_bytes(), 'text/javascript; charset=utf-8')
        opaque = p[0] == 't'
        if opaque: z = p[1][::-1].replace('-', '+').replace('_', '/'); p = base64.b64decode(z + '=' * (-len(z) % 4)).decode().strip('/').split('/')
        if p[0] != 'm' or len(p) != 3: return self.out(404)
        if p[1:] == ['zwei', 'manifest.mpd']:
            t = (TMP / 'a' / p[2]).read_text(encoding='utf-8'); i = t.index('<Period')
            return self.out(200, (t[:i] + ''.join('<BaseURL>%s/m/%s/</BaseURL>' % (CDN, k) for k in ('zu', 'a')) + t[i:]).encode(), CT['.mpd'])
        f = TMP / ('a' if p[1] == 'zu' else p[1]) / p[2]; plain = not opaque and f.suffix == '.webm'
        if not f.exists(): return self.out(404)
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio'); rg = self.headers.get('Range', ''); n = f.stat().st_size
        LOG.append(dict(t=time.time(), dir=p[1], leaf=f.name, own=plain or not opaque and not native and f.suffix in ('.mp4', '.ts'), cookie=self.headers.get('Cookie', ''), auth=self.headers.get('Authorization', ''), size=0)); time.sleep(NETS[NET[0]][1])
        if p[1] == 'zu' and plain: return self.out(403)
        a, z = 0, n - 1
        if rg: x, _, y = rg[6:].partition('-'); a = int(x); z = min(int(y) if y else n - 1, n - 1)
        if native: z = min(z, a + (2 << 20))
        with open(f, 'rb') as h: h.seek(a); body = h.read(z - a + 1)
        LOG[-1]['size'] = len(body)
        self.out(206 if rg else 200, body, CT.get(f.suffix, 'application/octet-stream'), [('Accept-Ranges', 'bytes'), ('ETag', '"e"')] + ([('Content-Range', 'bytes %d-%d/%d' % (a, z, n))] if rg else []), True)


# Alle 16 ms: Zeit, Bild sichtbar?, Stelle laut Kadri, Bildnummer aus den Feldern, Zeit unter dem Finger, abgedunkelt?, Größen, Lupe an?
WATCH = """() => { const r = document.querySelector('[data-kadri-test]').shadowRoot, pr = r.querySelector('.vprev'), cv = pr.querySelector('canvas'), bx = pr.querySelector('.vpbox'), wr = pr.closest('.zoom') || pr.parentNode, v = document.getElementById('v'), k = r.querySelector('.vv');
 const num = () => { const x = cv.getContext('2d').getImageData(0, 0, cv.width, Math.max(1, cv.height * 0.12 | 0)), w = cv.width, y = x.height >> 1; let n = 0, ok = true;
  for (let b = 0; b < 12; b++) { const i = 4 * (y * w + Math.round((56 + b * 48) / 640 * w)), g = (x.data[i] + x.data[i + 1] + x.data[i + 2]) / 3; if (g > 90 && g < 165) ok = false; if (g > 127) n |= 1 << b; } return ok ? n : -1; };
 window.__w = []; clearInterval(window.__wi); window.__wi = setInterval(() => { const c = pr.classList, on = c.contains('on'), vis = on && c.contains('img') && !c.contains('noimg') && !c.contains('timeonly'); let n = null; if (vis) try { n = num(); } catch (e) { n = 'zu'; }
  window.__w.push([performance.now(), vis, vis ? +pr.dataset.t : -1, n, window.__at === undefined ? -1 : window.__at, c.contains('stale'), cv.width, bx.offsetWidth, bx.offsetHeight, !!pr.closest('.zoom'), v.currentTime, k ? k.currentTime : 0, on ? pr.querySelector('b').textContent : '']); }, 16); }"""


def case(ctx, name, net):
    NET[0] = 'gut'; pg = ctx.new_page(); lab = name + '/' + net; mir = name in ('dash', 'zwei', 'falsch', 'zu')
    try:
        pg.goto(SITE + '/page/' + name); pg.wait_for_function('() => v.currentTime > 0.8 && !v.paused', timeout=20000); pg.evaluate('() => { v.muted = false; }'); FREE[0] = 0; n0 = len(LOG)
        try: real_tap(pg)
        except Exception: pg.wait_for_timeout(500); real_tap(pg)
        pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".vp"); return !!w && getComputedStyle(w).display !== "none"; }', timeout=8000)
        c = ctx.new_cdp_session(pg); pg.evaluate(WATCH)
        if mir: pg.wait_for_function('() => v.currentTime > 17', timeout=30000); time.sleep(2)   # (der Vergleich braucht gesehene Bilder)
        else: time.sleep(2)
        if CPU > 1: c.send('Emulation.setCPUThrottlingRate', dict(rate=CPU))
        NET[0] = net; FREE[0] = 0; show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / D; W = x1 - x0 - 14
        ev = lambda k, x=0, yy=0: c.send('Input.dispatchTouchEvent', dict(type=k, touchPoints=[] if k == 'touchEnd' else [dict(x=x, y=yy or y, id=1)]))
        now = lambda: pg.evaluate('() => performance.now()'); since = lambda t: pg.evaluate('(t) => window.__w.filter((x) => x[0] >= t)', t)
        # An die Stelle ziehen, Finger nach unten (Lupe: 30 s über die ganze Leiste), kurz liegen, dann langsam 9 s weit nach rechts und zurück
        ev('touchStart', X(40)); [(ev('touchMove', X(40 + 5 * i)), time.sleep(0.03)) for i in range(1, 13)]; time.sleep(0.3)
        x = X(100); t0 = now(); m0 = len(LOG)
        for i in range(1, 5): ev('touchMove', x, y + 20 * i); time.sleep(0.03)
        T = 100.0; at = lambda dx: 'window.__at = %f' % (T + dx * 30 / W)
        pg.evaluate(at(0)); time.sleep(1.2 if net == 'gut' else 2.5); lay = since(t0); t1 = now()
        for a, b, n in ((0, 9, 60), (9, -6, 100)):
            for i in range(1, n + 1):
                dx = (a + (b - a) * i / n) / 30 * W; ev('touchMove', x + dx, y + 80); pg.evaluate(at(dx)); time.sleep(0.05)
        w = since(t1); time.sleep(0.6); end = since(0)[-1]
        if SHOT: pg.screenshot(path='%s/lupe-%s-%s.png' % (SHOT, name, net))
        ev('touchEnd'); time.sleep(0.3)
        vis = [q for q in w if q[1]]; bad = [q for q in vis + [q for q in lay if q[1]] if q[3] not in ('zu', -1) and abs(q[3] / FPS - q[2]) > 0.09]
        unread = sum(1 for q in vis if q[3] in ('zu', -1)); err = sorted(abs(q[2] - q[4]) for q in w if q[1] and not q[5]) or [99]
        pics = len({q[3] for q in vis}); near = round(100 * sum(1 for q in w if q[1] and abs(q[2] - q[4]) <= 0.45) / max(1, len(w)))
        first = next((round(q[0] - t0) for q in lay if q[1] and q[9] and abs(q[2] - 100) <= 0.45), None)
        film = [q[11 if not mir else 10] for q in w]; own = sum(e['size'] for e in LOG[m0:] if e['own']) // 1024
        dirs = sorted({e['dir'] for e in LOG[n0:] if e['own'] and e['size'] and e['leaf'].startswith('chunk')})
        print('MESSUNG %-13s verschiedene Bilder auf 15 s: %d · %d %% näher als 0,45 s am Finger · Abstand Mitte %.2f s, 90 %% %.2f s · genaues Bild nach Lupe an: %s ms · Bild %d px in %dx%d · %d KB · falsch %d, unlesbar %d · Lupe %s · Text %s' %
              (lab, pics, near, err[len(err) // 2], err[int(len(err) * .9)], first, end[6], end[7], end[8], own, len(bad), unread, all(q[9] for q in w[2:]), end[12]), flush=True)
        if MESS: return
        check(lab + ': Lupe ist an, nie ein Bild unter falscher Zeit (Bildnummer im Film = Stelle, auf 0,09 s)', all(q[9] for q in w[2:]) and not bad and (not vis or unread < 0.1 * len(vis)), [bad[:2], unread])
        check(lab + ': Film läuft beim Ziehen weiter', film[-1] - film[0] > 4, [film[0], film[-1]])
        mine = [e for e in LOG[n0:] if e['own']]
        check(lab + ': alles ohne Cookies und Anmeldung', mine != [] and not any(e['cookie'] or e['auth'] for e in mine), len(mine))
        if name in ('falsch', 'zu'):
            check(lab + ': kein Bild aus diesem Stream, nur schon Gesehenes oder die Zeit', not [q for q in w if q[1] and not q[5] and q[2] > 40], [q for q in w if q[1] and not q[5]][:1])
            check(lab + ': wenige Versuche, dann Ruhe', len([e for e in mine if e['leaf'].endswith('.webm')]) <= 6, [e['leaf'] for e in mine])
            return
        lim = {'gut': (45, 85, 1200), 'mittel': (25, 60, 2500), 'schlecht': (3, 0, None)}[net]
        check(lab + ': Zwischenbilder – viele verschiedene Bilder auf 15 s (Schlüsselbilder gäbe es 4)', pics >= lim[0], pics)
        check(lab + ': meist näher als eine halbe Sekunde am Finger', near >= lim[1], near)
        if lim[2]: check(lab + ': Finger liegt in der Lupe – das genaue Bild ist da', first is not None and first <= lim[2], first)
        check(lab + ': Kasten so klein wie vorgesehen (164 breit)', end[7] == 164 and 90 <= end[8] <= 94, end[7:9])
        check(lab + ': Bild scharf genug für den Kasten', end[6] >= 1.5 * end[7], end[6:8])
        if mir: check(lab + ': Bilder aus der kleinen Stufe', any(e['leaf'].startswith('chunk-1-') for e in mine) and sum(e['size'] for e in mine if e['leaf'].startswith('chunk-0-')) < 2e6, dirs)
        # Noch einmal in die Lupe, gleiche Stelle: sofort genau, ohne neues Laden
        time.sleep(0.4); show_ctl(pg); m1 = len(LOG); ev('touchStart', X(94)); [(ev('touchMove', X(94 + i)), time.sleep(0.03)) for i in range(1, 7)]; t2 = now()
        for i in range(1, 5): ev('touchMove', X(100), y + 20 * i); time.sleep(0.03)
        time.sleep(0.4); q = since(t2); ev('touchEnd')
        check(lab + ': gleich noch einmal: genaues Bild sofort', next((z[0] - t2 for z in q if z[1] and z[9] and not z[5] and abs(z[2] - 100) <= 0.45), 9e9) <= 450, [q[-1][:5]])
    finally:
        pg.close(); NET[0] = 'gut'


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True; srv.handle_error = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server', '--autoplay-policy=no-user-gesture-required',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN))])
    sw.evaluate('() => chrome.storage.local.set({ "gm:settings": { seekPreview: "thumb" } })')
    for net in NETS:
        for name in PAGE:
            if not ONLY and not (name in ('zwei', 'falsch', 'zu') and net != 'gut') or '%s:%s' % (name, net) in ONLY:
                try: case(ctx, name, net)
                except Exception as e:
                    import traceback; print(traceback.format_exc()[-900:]) if MESS else None
                    check('%s/%s Ablauf' % (name, net), False, str(e).split('\n')[0][:300])
    ctx.close()
done()
