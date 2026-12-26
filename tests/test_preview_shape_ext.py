"""Vorschaukasten beim Spulen: von der ersten Anzeige an in der Form des Videos – hochkant, quer, quadratisch und gedreht aufgenommen.

Der Finger liegt sofort nach dem Öffnen auf der Leiste; Kadris eigene Abrufe kommen erst nach LAG Sekunden an (die eigene Kopie kennt ihre
Größe so lange nicht). Alle 20 ms wird der Kasten gemessen: Er darf fehlen (nur die Zeit), aber nie eine andere Form als das Video haben, und das
Bild darin steht richtig herum (oben rot, unten blau). Danach dasselbe noch einmal, wenn alles geladen ist.
  SHAPE_ONLY=mp4:hoch,hls:quer   einzelne Fälle"""
import http.server, os, subprocess, tempfile, threading, time
from pathlib import Path

from common import check, done, launch, real_tap, sync_playwright
from h2c_ui import bar_box, show_ctl

PORT = 8871
SITE = 'http://www.kadri-a.test:%d' % PORT
ONLY = [x for x in os.environ.get('SHAPE_ONLY', '').split(',') if x]
TMP = Path(tempfile.gettempdir()) / 'kadri-form-v1'
LAG = 1.6
FORMS = {'hoch': (360, 640), 'quer': (640, 360), 'quadrat': (480, 480), 'gedreht': (360, 640), 'schmal': (270, 640)}
SHOW = {'hoch': (203, 360), 'quer': (360, 203), 'quadrat': (300, 300), 'gedreht': (203, 360), 'schmal': (200, 474)}


def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)


def make():
    if (TMP / 'fertig').exists():
        return
    TMP.mkdir(exist_ok=True)
    enc = ['-c:v', 'libx264', '-preset', 'ultrafast', '-b:v', '300k', '-g', '48', '-c:a', 'aac', '-b:a', '48k', '-movflags', '+faststart']
    for n, (w, h) in FORMS.items():
        pic = 'color=c=0xc00000:s=%dx%d:r=24:d=60,drawbox=x=0:y=%d:w=%d:h=%d:color=0x0000c0:t=fill,noise=alls=10:allf=t,format=yuv420p' % (w, h, h // 2, w, h // 2)
        f = str(TMP / (n + '.mp4')); src = ['-f', 'lavfi', '-i', pic, '-f', 'lavfi', '-i', 'sine=frequency=300:duration=60']
        if n == 'gedreht':   # wie vom Handy: quer gespeichert, mit Drehangabe
            ff(*src, '-vf', 'transpose=2', *enc, str(TMP / 'roh.mp4')); ff('-display_rotation', '270', '-i', str(TMP / 'roh.mp4'), '-c', 'copy', '-movflags', '+faststart', f)
        else:
            ff(*src, *enc, f)
        ff('-i', f, '-c', 'copy', '-movflags', 'frag_keyframe+empty_moov+default_base_moof', str(TMP / (n + '.frag.mp4')))
        if n in ('hoch', 'quer'):
            ff('-i', f, '-c', 'copy', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod', '-hls_segment_filename', str(TMP / (n + '%d.ts')), str(TMP / (n + '.m3u8')))
            ff('-i', f, '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '300k', '-g', '48', '-c:a', 'libopus', str(TMP / (n + '.webm')))
    (TMP / 'fertig').touch()


make()
LEAF = {'mp4': '%s.mp4', 'webm': '%s.webm', 'hls': '%s.m3u8', 'cap': '%s.frag.mp4', 'direkt': '%s.mp4'}
MSE = '''<script>const ms=new MediaSource();v.src=URL.createObjectURL(ms);ms.onsourceopen=async()=>{const b=ms.addSourceBuffer('video/mp4; codecs="avc1.42c01e,mp4a.40.2"');
 b.onupdateend=()=>{b.onupdateend=null;ms.endOfStream();v.play()};b.appendBuffer(await (await fetch('/m/seite/%s')).arrayBuffer())};</script>'''


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, code, body=b'', ct='text/plain', extra=()):
        try:
            self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
            for k, v in extra:
                self.send_header(k, v)
            self.end_headers(); self.wfile.write(body)
        except OSError:
            self.close_connection = True

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page':
            leaf = LEAF[p[1]] % p[2]
            tag = '<video id=v %s autoplay playsinline style="width:%dpx;height:%dpx"></video>' % (('' if p[1] == 'cap' else 'src="%s/m/%s/%s"' % (SITE, p[1], leaf),) + SHOW[p[2]])
            return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Form</title><body style="margin:0"><div style="height:50px"></div>' + tag +
                                  (MSE % leaf if p[1] == 'cap' else '')).encode(), 'text/html; charset=utf-8')
        if p[0] != 'm' or not (TMP / p[-1]).exists():
            return self.out(404)
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio'); leaf = p[-1]
        if not native and p[1] != 'seite':
            time.sleep(LAG if p[1] != 'hls' else LAG / 3)
        if p[1] == 'direkt' and not native:
            return self.out(403)
        body = (TMP / leaf).read_bytes(); ct = {'ts': 'video/mp2t', 'webm': 'video/webm', 'm3u8': 'application/vnd.apple.mpegurl'}.get(leaf.rsplit('.', 1)[1], 'video/mp4')
        rg = self.headers.get('Range', '')
        if not rg:
            return self.out(200, body, ct, [('Accept-Ranges', 'bytes')])
        a, _, z = rg[6:].partition('-'); a = int(a); z = min(int(z) if z else len(body) - 1, len(body) - 1)
        self.out(206, body[a:z + 1], ct, [('Accept-Ranges', 'bytes'), ('ETag', '"e"'), ('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body)))])


WATCH = """() => { const r = document.querySelector('[data-kadri-test]').shadowRoot, w = r.querySelector('.vp'), pr = w.querySelector('.vprev'), bx = pr.querySelector('.vpbox'), cv = pr.querySelector('canvas'), k = r.querySelector('.vv');
 window.__w = []; clearInterval(window.__wi); window.__wi = setInterval(() => { const c = pr.classList, on = c.contains('on'), box = on && bx.offsetWidth > 0; let px = null;
  if (box && c.contains('img')) try { const g = cv.getContext('2d'), at = (q) => Array.from(g.getImageData(cv.width / 2 | 0, cv.height * q | 0, 1, 1).data.slice(0, 3)); px = [at(.2), at(.8), cv.width / cv.height]; } catch (e) { px = 'zu'; }
  window.__w.push([on, box ? bx.offsetWidth / bx.offsetHeight : 0, px, k.videoWidth, w.classList.contains('direct') ? 'direkt' : k.srcObject ? 'gespiegelt' : 'eigen']); }, 20); }"""


class Finger:
    def __init__(self, ctx, pg):
        self.c = ctx.new_cdp_session(pg)

    def ev(self, kind, x=0, y=0):
        self.c.send('Input.dispatchTouchEvent', dict(type=kind, touchPoints=[] if kind == 'touchEnd' else [dict(x=x, y=y, id=1)]))


def red(c): return c[0] > 120 and c[2] < 80
def blue(c): return c[2] > 120 and c[0] < 80


def case(ctx, kind, form):
    lab = kind + '/' + form; want = FORMS[form][0] / FORMS[form][1]; pg = ctx.new_page(); pg.goto(SITE + '/page/%s/%s' % (kind, form))
    try:
        pg.wait_for_function('() => v.currentTime > 0.6 && !v.paused', timeout=20000)
        try: real_tap(pg)
        except Exception: pg.wait_for_timeout(500); real_tap(pg)
        pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".vp"); return !!w && getComputedStyle(w).display !== "none"; }', timeout=8000)
        pg.evaluate(WATCH); f = Finger(ctx, pg)
        for turn in ('sofort', 'später'):
            show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t
            pg.evaluate('() => { window.__w = []; }')
            f.ev('touchStart', X(0.05), y)
            for t in (0.2, 0.45, 0.6): f.ev('touchMove', X(t), y); time.sleep(0.12)
            time.sleep((LAG * (4 if kind == 'webm' else 1) + 2.4 if turn == 'sofort' else 0.9))   # (WebM: vier Abrufe nacheinander bis zum ersten Bild)
            w = pg.evaluate('() => window.__w'); f.ev('touchEnd')
            on = [x for x in w if x[0]]; box = [x for x in on if x[1]]; wrong = [round(x[1], 2) for x in box if abs(x[1] / want - 1) > 0.06]
            print('   %s %s: %d Messungen, Kasten in %d, eigene Kopie noch ohne Größe in %d, Weg %s' % (lab, turn, len(on), len(box), sum(1 for x in on if not x[3]), w[-1][4] if w else '?'), flush=True)
            check('%s %s: Kasten nie in falscher Form' % (lab, turn), len(on) > 10 and not wrong, (len(wrong), wrong[:3], round(want, 2)))
            pics = [x[2] for x in box if isinstance(x[2], list)]
            check('%s %s: Bild richtig herum und unverzerrt' % (lab, turn), all(red(p[0]) and blue(p[1]) and abs(p[2] / want - 1) < 0.03 for p in pics), [p for p in pics if not (red(p[0]) and blue(p[1]) and abs(p[2] / want - 1) < 0.03)][:1])
            check('%s %s: ein Bild ist da' % (lab, turn), bool(pics) or kind == 'direkt' or kind == 'cap' and turn == 'sofort', len(pics))   # (dort kennt nur die Seite die Datei: Gesehenes oder die Zeit)
            time.sleep(0.6)
    finally:
        pg.close()


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True; srv.handle_error = lambda *a: None   # (abgebrochene Abrufe sind gewollt)
threading.Thread(target=srv.serve_forever, daemon=True).start()
CASES = [('mp4', f) for f in FORMS] + [(k, f) for k in ('webm', 'hls', 'cap', 'direkt') for f in ('hoch', 'quer')] + [('cap', 'gedreht'), ('direkt', 'gedreht')]
with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + SITE])
    sw.evaluate('() => chrome.storage.local.set({ "gm:settings": { seekPreview: "thumb" } })')
    for kind, form in CASES:
        if not ONLY or '%s:%s' % (kind, form) in ONLY:
            try: case(ctx, kind, form)
            except Exception as e: check('%s/%s Ablauf' % (kind, form), False, str(e).split('\n')[0][:200])
    ctx.close()
done()
