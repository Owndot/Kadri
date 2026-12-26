"""Vorschaubild beim Spulen: Wie schnell erscheint ein Bild, wie schnell das richtige – bei gutem und schlechtem Netz?

Film 5 Minuten (je 10 s eine Farbe, Bildinhalt wird geprüft), gemeinsame Drossel für alle Medienabrufe (Bandbreite + Laufzeit).
Je Fall: öffnen, WAIT s ansehen, erster Zug (Finger bleibt liegen), zweiter Zug, schnelles Hin und Her. Echte Berührungen (CDP).
Sofort heißt: ein Bild aus der Nähe oder das graue Ladefeld. Ein Bild, das mehr als 10 s von der Fingerstelle weg ist, darf nie dastehen.
Fälle cap und direkt: Nur die Seite kennt bzw. liest die Datei. Dort läuft der Film beim Ziehen weiter und das Vorschaufeld zeigt nur die Zeit;
mit der Einstellung „Spul-Vorschau: Im Bild“ (Zusatz +) springt dafür das große Bild mit.
  SPEED_ONLY=mp4:schlecht,hls:gut   einzelne Fälle   ·   SPEED_WAIT=3   ·   SPEED_MESS=1   nur messen, nichts werten"""
import http.server, os, subprocess, tempfile, threading, time
from pathlib import Path

from common import R, check, done, launch, real_tap, sync_playwright
from h2c_ui import bar_box, show_ctl

PORT = 8867
SITE, CDN = 'http://www.kadri-a.test:%d' % PORT, 'http://cdn.kadri-b.test:%d' % PORT
NETS = {'gut': (30e6, 0.04), 'schlecht': (1.6e6, 0.3), 'mies': (0.75e6, 0.6)}   # Bit/s, Laufzeit
ONLY = [x for x in os.environ.get('SPEED_ONLY', '').split(',') if x]
WAIT = float(os.environ.get('SPEED_WAIT', '4'))
MESS = bool(os.environ.get('SPEED_MESS'))
TMP = Path(tempfile.gettempdir()) / 'kadri-tempo-v2'
D = 300
COLORS = ['c00000', '00c000', '0000c0', 'c0c000', 'c000c0', '00c0c0', 'c06000', '6000c0', '00c060', '808080', 'c08080', '8080c0']


def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)


def make():
    if (TMP / 'fertig').exists():
        return
    TMP.mkdir(exist_ok=True); n = D // 10; src = []
    for i in range(n):
        src += ['-f', 'lavfi', '-i', 'color=c=0x%s:s=640x360:r=24:d=10' % COLORS[i % 12]]
    chain = ''.join('[%d:v]' % i for i in range(n)) + 'concat=n=%d:v=1,noise=alls=14:allf=t,format=yuv420p,split=2[a][b0];[b0]scale=320:180[b]' % n
    ff(*src, '-f', 'lavfi', '-i', 'sine=frequency=300:duration=%d' % D, '-filter_complex', chain,
       '-map', '[a]', '-map', '%d:a' % n, '-c:v', 'libx264', '-preset', 'ultrafast', '-b:v', '800k', '-maxrate', '900k', '-bufsize', '900k', '-g', '96', '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', str(TMP / 'f.mp4'),
       '-map', '[b]', '-map', '%d:a' % n, '-c:v', 'libx264', '-preset', 'ultrafast', '-b:v', '220k', '-maxrate', '260k', '-bufsize', '260k', '-g', '96', '-c:a', 'aac', '-b:a', '48k', str(TMP / 'low.mp4'))
    for f, o in (('f', 'h'), ('low', 'l')):
        ff('-i', str(TMP / (f + '.mp4')), '-c', 'copy', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod', '-hls_segment_filename', str(TMP / (o + '%d.ts')), str(TMP / (o + '.m3u8')))
    ff('-i', str(TMP / 'low.mp4'), '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '500k', '-g', '96', '-c:a', 'libopus', str(TMP / 'f.webm'))
    ff('-i', str(TMP / 'f.mp4'), '-c', 'copy', '-movflags', 'frag_keyframe+empty_moov+default_base_moof+global_sidx', str(TMP / 'frag.mp4'))
    (TMP / 'x.m3u8').write_text('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=320000,RESOLUTION=320x180\nl.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=1000000,RESOLUTION=640x360\nh.m3u8\n')
    (TMP / 'fertig').touch()


make()
FILES = {'mp4': 'f.mp4', 'frag': 'frag.mp4', 'webm': 'f.webm', 'hls': 'x.m3u8', 'cap': 'frag.mp4', 'direkt': 'f.mp4'}
MSE = '''<script>const ms=new MediaSource();v.src=URL.createObjectURL(ms);ms.onsourceopen=async()=>{const b=ms.addSourceBuffer('video/mp4; codecs="avc1.42c01e,mp4a.40.2"');
 const get=async(a,z)=>new Uint8Array(await (await fetch('/m/seite/frag.mp4',{headers:{Range:'bytes='+a+'-'+z}})).arrayBuffer());const put=d=>new Promise(r=>{b.onupdateend=r;b.appendBuffer(d)});
 const T=__IDX__;await put(await get(0,T.init-1));ms.duration=300;let busy=false;const have=t=>{for(let i=0;i<v.buffered.length;i++)if(v.buffered.start(i)<=t+0.1&&v.buffered.end(i)>t+0.1)return v.buffered.end(i);return 0};
 const tick=async()=>{if(busy)return;busy=true;try{const t=v.currentTime,e=have(t);if(!e||e-t<12){const at=e||t;let k=T.f.findLastIndex(x=>x[0]<=at+0.05);if(k<0)k=0;const n=T.f[k];if(n)await put(await get(n[1],n[2]-1));}}catch(x){}busy=false;};setInterval(tick,60);v.onseeking=tick;v.play()};</script>'''
LOG, NET = [], ['gut']
LOCK, FREE = threading.Lock(), [0.0]


def index():   # Fragmentlagen für die Seite, die über MediaSource spielt
    b = (TMP / 'frag.mp4').read_bytes(); o, out, init = 0, [], 0
    while o + 8 <= len(b):
        n, t = int.from_bytes(b[o:o + 4], 'big'), b[o + 4:o + 8]
        if t == b'sidx': init = init or o
        if t == b'moof': init = init or o; out.append([len(out) * 4, o, 0])
        if t == b'mdat' and out: out[-1][2] = o + n
        o += n if n else len(b)
    return '{init:%d,f:%s}' % (init, str(out))


IDX = index()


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
            self.wfile.flush(); rate = NETS[NET[0]][0] / 8
            self.connection.setsockopt(6, 1, 1)
            for i in range(0, len(body), 8192):   # gemeinsame Leitung: jedes Stück belegt sie für seine Dauer
                c = body[i:i + 8192]
                with LOCK:
                    now = time.time(); FREE[0] = max(now, FREE[0]) + len(c) / rate; w = FREE[0] - now
                time.sleep(max(0, w)); self.wfile.write(c); self.wfile.flush()
        except OSError:
            self.close_connection = True

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page':
            tag = '<video id=v %s autoplay playsinline style="width:360px;height:202px"></video>' % ('' if p[1] == 'cap' else 'src="%s/m/%s/%s"' % (CDN, p[1], FILES[p[1]]))
            return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Tempo</title><body style="margin:0"><div style="height:50px"></div>' + tag +
                                  (MSE.replace('__IDX__', IDX) if p[1] == 'cap' else '')).encode(), 'text/html; charset=utf-8')
        if p[0] != 'm' or not (TMP / p[-1]).exists():
            return self.out(404)
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio'); leaf = p[-1]
        rg = self.headers.get('Range', '')
        LOG.append(dict(t=time.time(), leaf=leaf, native=native, range=rg, cookie=self.headers.get('Cookie', '')))
        time.sleep(NETS[NET[0]][1])
        if p[1] == 'direkt' and not native:
            return self.out(403)
        body, ct = (TMP / leaf).read_bytes(), {'ts': 'video/mp2t', 'webm': 'video/webm', 'm3u8': 'application/vnd.apple.mpegurl'}.get(leaf.rsplit('.', 1)[1], 'video/mp4')
        if not rg:
            LOG[-1]['size'] = len(body); return self.out(200, body, ct, [('Accept-Ranges', 'bytes')], True)
        a, _, z = rg[6:].partition('-'); a = int(a); z = min(int(z) if z else len(body) - 1, len(body) - 1); LOG[-1]['size'] = z - a + 1
        self.out(206, body[a:z + 1], ct, [('Accept-Ranges', 'bytes'), ('ETag', '"e"'), ('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body)))], True)


# Beobachter in der Seite: alle 25 ms Bildstand, Fingerzeit und Stelle des Films (keine Laufzeit der Fernsteuerung in der Messung)
WATCH = """() => { const r = document.querySelector('[data-kadri-test]').shadowRoot, w = r.querySelector('.vp'), pr = w.querySelector('.vprev'), cv = pr.querySelector('canvas'), k = r.querySelector('.vv'), v = document.getElementById('v');
 window.__w = []; clearInterval(window.__wi); window.__wi = setInterval(() => { const c = pr.classList, vis = c.contains('on') && c.contains('img') && !c.contains('noimg') && !c.contains('timeonly'); let rgb = null;
  if (vis) try { const d = cv.getContext('2d').getImageData(cv.width / 2 | 0, cv.height / 2 | 0, 1, 1).data; rgb = [d[0], d[1], d[2]]; } catch (e) { rgb = 'zu'; }
  window.__w.push([performance.now(), vis ? +pr.dataset.t : -1, rgb, pr.querySelector('b').textContent, c.contains('stale'), k.srcObject || w.classList.contains('direct') ? v.currentTime : k.currentTime, pr.dataset.n || '0',
   c.contains('on') && !vis && pr.querySelector('.vpbox').offsetWidth > 0]); }, 25); }"""
sec = lambda s: sum(int(p) * 60 ** i for i, p in enumerate(reversed(s.split(' ')[0].split(':')))) if s[:1].isdigit() else -1
near = lambda x: x[1] < 0 or abs(x[1] - sec(x[3])) < 11.1   # (10 s, Anzeige in ganzen Sekunden)
right = lambda rgb, t: rgb == 'zu' or (isinstance(rgb, list) and all(abs(a - int(COLORS[int(t // 10) % 12][i:i + 2], 16)) < 48 for a, i in zip(rgb, (0, 2, 4))))


class Finger:
    def __init__(self, ctx, pg):
        self.c = ctx.new_cdp_session(pg)

    def ev(self, kind, x=0, y=0):
        self.c.send('Input.dispatchTouchEvent', dict(type=kind, touchPoints=[] if kind == 'touchEnd' else [dict(x=x, y=y, id=1)]))


def case(ctx, name, net, sw):
    live, name = name.endswith('+'), name.rstrip('+'); sw.evaluate('(p) => chrome.storage.local.set({ "gm:settings": { seekPreview: p } })', 'live' if live else 'thumb')
    NET[0] = 'gut'; pg = ctx.new_page()
    if os.environ.get('SPEED_CON'):   # Meldungen der Seite mitlesen
        pg.on('console', lambda m: print('  ', m.text[:160]))
    pg.goto(SITE + '/page/' + name); lab = '%s%s/%s' % (name, ' im Bild' if live else '', net)
    try:
        pg.wait_for_function('() => v.currentTime > 1 && !v.paused', timeout=20000); NET[0] = net; FREE[0] = 0; n0 = len(LOG)
        try: real_tap(pg)
        except Exception: pg.wait_for_timeout(500); real_tap(pg)   # (Knopf gerade neu gezeichnet)
        pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".vp"); return !!w && getComputedStyle(w).display !== "none"; }', timeout=8000)
        pg.evaluate(WATCH); time.sleep(WAIT); f = Finger(ctx, pg)
        warm = sum(e.get('size', 0) for e in LOG[n0:] if not e['native']) // 1024
        film = pg.evaluate('() => { const w = window.__w, a = w[0], z = w[w.length - 1]; let still = 0; for (let i = 1; i < w.length; i++) if (w[i][5] === w[i - 1][5]) still += w[i][0] - w[i - 1][0]; return [Math.round((z[0] - a[0]) / 100) / 10, Math.round((z[5] - a[5]) * 10) / 10, Math.round(still)]; }')
        show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / D
        if name in ('cap', 'direkt'):
            a = pg.evaluate('() => window.__w[window.__w.length - 1]'); f.ev('touchStart', X(8), y)
            for t in (60, 120, 185): f.ev('touchMove', X(t), y); time.sleep(0.3)
            time.sleep(1.5 if net == 'gut' else 7 if live else 3); w = pg.evaluate('(t) => window.__w.filter((x) => x[0] > t)', a[0]); z = w[-1]; dt = (z[0] - a[0]) / 1000
            if live:
                check('%s: großes Bild steht an der Fingerstelle' % lab, abs(z[5] - 185) < 5, z)
            else:
                check('%s: Film läuft beim Ziehen weiter' % lab, dt * 0.7 - 0.4 < z[5] - a[5] < dt + 1 and max(x[5] for x in w) < 40, (a[5], z[5], round(dt, 1)))
                check('%s: nur Zeit, kein Bild von anderswo' % lab, all(x[1] < 0 or right(x[2], x[1]) and abs(x[1] - 8) < 12 for x in w) and z[1] < 0 and '3:05' in z[3], z)
            f.ev('touchEnd'); time.sleep(0.4 if net == 'gut' else 1.2); z = pg.evaluate('() => window.__w[window.__w.length - 1]')
            check('%s: Loslassen springt genau dorthin' % lab, 183 < z[5] < 189, z); check('%s: ohne Cookies' % lab, not any(e['cookie'] for e in LOG[n0:])); return
        res = []; far = []; at = 8; tz = time.time()
        f.ev('touchStart', X(at), y)
        for t in (185, 65):
            for i in range(1, 7):
                f.ev('touchMove', X(at + (t - at) * i / 6), y); time.sleep(0.02)
            t0 = pg.evaluate('() => performance.now()'); first = good = None; end = time.time() + 9
            while time.time() < end and good is None:
                pg.wait_for_timeout(60); w = pg.evaluate('(t) => window.__w.filter((x) => x[0] > t)', t0 - 5)
                first = next((round(x[0] - t0) for x in w if x[1] >= 0 or x[7]), None)
                good = next((round(x[0] - t0) for x in w if x[1] >= 0 and abs(x[1] - t) < 5.1 and right(x[2], x[1])), None)
            bad = [x for x in w if x[1] >= 0 and x[2] is not None and not right(x[2], x[1])]; far += [x for x in w if not near(x)]
            res.append((t, max(0, first) if first is not None else None, max(0, good) if good is not None else None, len(bad))); at = t; time.sleep(0.25)
        t0 = pg.evaluate('() => performance.now()')
        path = [65, 90, 120, 150, 180, 210, 240, 270, 285, 260, 230, 200, 170, 140, 110, 80, 50, 20, 40, 75, 100]
        for t in path:
            f.ev('touchMove', X(t), y); time.sleep(0.08)
        w = pg.evaluate('(t) => window.__w.filter((x) => x[0] > t)', t0); far += [x for x in w if not near(x)]
        see = sum(1 for x in w if x[1] >= 0) / max(1, len(w)); box = sum(1 for x in w if x[1] >= 0 or x[7]) / max(1, len(w)); f.ev('touchEnd')
        kb = sum(e.get('size', 0) for e in LOG[n0:] if not e['native']) // 1024
        if os.environ.get('SPEED_LOG'):
            print('\n'.join('  %6.2f %s %s %s %d' % (e['t'] - tz, 'nativ' if e['native'] else 'kadri', e['leaf'], e['range'], e.get('size', 0)) for e in LOG[n0:]))
        print('   Film vor dem Ziehen: %s s vergangen, %s s gelaufen, %s ms gestanden' % tuple(film))
        print('MESSUNG %-14s erstes Bild %s ms, richtiges %s ms, beim schnellen Ziehen %d %% mit Bild, gemerkt %s, geladen bis dahin %d KB, danach %d KB' % (lab, [r[1] for r in res], [r[2] for r in res], see * 100, w[-1][6] if w else '?', warm, kb), flush=True)
        if not MESS:
            lim = {'gut': (150, 1200), 'schlecht': (150, 2500), 'mies': (150, 4000)}[net]
            check('%s: sofort ein Bild aus der Nähe oder das Ladefeld' % lab, all(r[1] is not None and r[1] <= lim[0] for r in res), res)
            check('%s: richtiges Bild rechtzeitig' % lab, all(r[2] is not None and r[2] <= lim[1] for r in res), res)
            check('%s: nie ein Bild unter falscher Zeit' % lab, all(r[3] == 0 for r in res), res)
            check('%s: nie ein Bild von weit weg' % lab, not far, (len(far), far[:2]))
            check('%s: beim schnellen Ziehen nie ein leerer Platz' % lab, box > 0.97, (round(box, 2), round(see, 2)))
            check('%s: ohne Cookies' % lab, not any(e['cookie'] for e in LOG[n0:]))
    finally:
        pg.close(); NET[0] = 'gut'


if __name__ == '__main__':   # (Film und Server nutzt auch tests/test_buffer_ext.py)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server',
                                           '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN))])
        for net in ('gut', 'schlecht', 'mies'):
            for name in ('mp4', 'frag', 'webm', 'hls', 'cap', 'direkt', 'cap+', 'direkt+'):
                if (not ONLY and net != 'mies') or '%s:%s' % (name, net) in ONLY:
                    try: case(ctx, name, net, sw)
                    except Exception as e: check('%s/%s Ablauf' % (name, net), False, str(e).split('\n')[0][:200])
        ctx.close()
    done()
