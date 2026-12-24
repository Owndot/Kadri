"""Rückgabe an die Seite und Startzeit bei echten Netzlaufzeiten.

Anlass (Rückmeldung vom Gerät): (1) Nach dem Schließen stand das Video der Seite noch dort, wo der Player geöffnet wurde –
nicht dort, wo man im Player war. (2) Der Player brauchte spürbar lange bis zum ersten bewegten Bild.
Medienserver auf fremder Origin mit Laufzeit LAT je Anfrage und begrenzter Datenrate je Verbindung. Testbau, echter Tipp.
R  Rückgabe: Stelle, Lauf und Ton nach dem Schließen; Gegenproben: natives HLS, getarntes HLS (auch mit MP4 nur für Kadri),
   ausgetauschte Quelle – dort kein Sprung, stattdessen merkt sich Kadri die Stelle
S  Start: Zeit bis zum bewegten Bild, Zeit bis zum eigenen Player, Anfragen davor"""
import http.server, os, subprocess, tempfile, threading, time
from pathlib import Path

from common import R, check, done, invalid, launch, real_tap, sync_playwright
from h2c_media import large
from h2c_ui import bar_box, show_ctl

PORT = 8853
SITE = 'http://www.kadri-a.test:%d' % PORT
CDN = 'http://cdn.kadri-b.test:%d' % PORT
LAT, RATE = float(os.environ.get('RET_LAT', '0.2')), 1500000
ONLY = set(x for x in os.environ.get('RET_ONLY', '').split(',') if x)
TMP = Path(tempfile.gettempdir()) / 'kadri-return-v1'
LOG = []


def make():
    if (TMP / 'fertig').exists():
        return
    TMP.mkdir(exist_ok=True)
    ff = ['ffmpeg', '-v', 'error', '-y', '-i', large(), '-c', 'copy']
    subprocess.run(ff + ['-movflags', '+faststart', str(TMP / 'front.mp4')], check=True)
    subprocess.run(ff + [str(TMP / 'tail.mp4')], check=True)
    subprocess.run(ff + ['-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod', '-hls_segment_filename', str(TMP / 's%d.ts'), str(TMP / 'x.m3u8')], check=True)
    (TMP / 'fertig').touch()


make()
PIC = __import__('base64').b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
DATA = {k: (TMP / k).read_bytes() for k in ('front.mp4', 'tail.mp4')}
# Name -> Datei, CORS, Besonderheit
CASES = {'front': ('front.mp4', ''), 'tail': ('tail.mp4', ''), 'cors': ('front.mp4', '*'), 'hls': ('x.m3u8', ''), 'fake': ('x.m3u8', ''), 'twoface': ('front.mp4', ''),
         'paused': ('front.mp4', ''), 'early': ('front.mp4', ''), 'swap': ('front.mp4', ''), 'quick': ('front.mp4', '')}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, code, body=b'', ct='text/plain', extra=(), slow=False):
        self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        try:
            for i in range(0, len(body), 32768):
                self.wfile.write(body[i:i + 32768])
                if slow:
                    time.sleep(32768 / RATE)
        except OSError:
            pass

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page':
            f = CASES[p[1]][0]
            src = '%s/m/%s/%s' % (CDN, p[1], 'clip.mp4' if p[1] == 'fake' else f)
            html = ('<!doctype html><meta name=viewport content="width=device-width"><title>Rueckgabe</title><body style="margin:0"><div style="height:50px"></div>'
                    '<video id=v src="%s" %s playsinline style="width:360px;height:202px"></video>'
                    '<script>window.ev=[];["seeking","play","pause","emptied"].forEach(t=>v.addEventListener(t,()=>ev.push([t,+v.currentTime.toFixed(1)])))</script>') % (src, 'autoplay' + (' poster="%s/bild.jpg"' % CDN if p[1] in ('front', 'hls', 'fake', 'twoface') else ''))
            return self.out(200, html.encode(), 'text/html; charset=utf-8')
        if p[0] == 'bild.jpg':   # Startbild: der Browser meldet es mit Auslöser 'video'
            return self.out(200, PIC, 'image/png')
        if p[0] != 'm':
            return self.out(404)
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio')
        LOG.append(dict(name=p[1], leaf=p[-1], native=native, range=self.headers.get('Range', ''), t=time.time(), cookie=self.headers.get('Cookie', ''), origin=self.headers.get('Origin', '')))
        time.sleep(LAT)
        c = CASES[p[1]]
        if p[1] == 'twoface' and native:   # Kadri bekommt eine MP4, das Element unter derselben Adresse eine HLS-Liste
            c = CASES['fake']
        cors = [('Access-Control-Allow-Origin', '*'), ('Access-Control-Expose-Headers', 'Content-Range, Content-Length, ETag')] if c[1] else []
        if c[0].endswith('m3u8'):
            if not p[-1].endswith('.ts'):
                return self.out(200, (TMP / 'x.m3u8').read_bytes(), 'video/mp4' if p[1] in ('fake', 'twoface') else 'application/vnd.apple.mpegurl')
            body, ct = (TMP / p[-1]).read_bytes(), 'video/mp2t'
        else:
            body, ct = DATA[c[0]], 'video/mp4'
        rg = self.headers.get('Range', '')
        if not rg:
            return self.out(200, body, ct, cors + [('Accept-Ranges', 'bytes')], True)
        a, _, z = rg[6:].partition('-'); a = int(a); z = min(int(z) if z else len(body) - 1, len(body) - 1)
        self.out(206, body[a:z + 1], ct, cors + [('Accept-Ranges', 'bytes'), ('ETag', '"e"'), ('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body)))], True)


# laufende Messung im Seitenkontext: wann ist welches Bild zu sehen, wann bewegt es sich
WATCH = """() => { const T0 = performance.now(), W = window.__w = { open: 0, live: 0, own: 0, gap: 0, both: 0, jump: 0 }; let last = -1, lastAt = 0, po = -1, pk = -1;
 const tick = () => { const h = document.querySelector('[data-kadri-test]'), r = h && h.shadowRoot, w = r && r.querySelector('.vp'), k = r && r.querySelector('.vv'), v = document.getElementById('v'), now = performance.now() - T0;
  if (w && getComputedStyle(w).display !== 'none') { if (!W.open) { W.open = now; lastAt = now; }
   const up = v.matches(':popover-open'), br = r.querySelector('.vbridge'), poster = r.querySelector('canvas.vposter');
   const t = up ? v.currentTime : br && br.readyState >= 2 ? v.currentTime : poster ? -1 : k.readyState >= 2 ? k.currentTime : -1;
   if (t >= 0 && t !== last) { if (!W.live && last >= 0) W.live = now; W.gap = Math.max(W.gap, now - lastAt); if (last >= 0 && Math.abs(t - last) > 0.6 && !W.own) W.jump = Math.max(W.jump, Math.abs(t - last)); last = t; lastAt = now; }
   const so = !v.paused && !v.muted && v.currentTime !== po, sk = !k.paused && !k.muted && k.currentTime !== pk && k.readyState > 2; po = v.currentTime; pk = k.currentTime; if (so && sk) W.both++;
   if (!W.own && !up && !br && !poster && !k.paused && k.readyState > 2 && !k.muted && k.currentTime > 0.2) W.own = now; }
  requestAnimationFrame(tick); }; tick(); }"""
READ = """() => { const h = document.querySelector('[data-kadri-test]'), r = h && h.shadowRoot, w = r && r.querySelector('.vp'), k = r && r.querySelector('.vv'), v = document.getElementById('v'), t = r && r.querySelector('.toast');
 return { open: !!w && getComputedStyle(w).display !== 'none', direct: w ? w.dataset.direct || '' : '', ctl: w ? w.dataset.ctl || '' : '', own: k ? { t: k.currentTime, paused: k.paused, muted: k.muted, rs: k.readyState, d: k.duration } : null,
  v: { t: v.currentTime, paused: v.paused, muted: v.muted, up: v.matches(':popover-open'), pop: v.getAttribute('popover'), style: v.getAttribute('style'), rs: v.readyState }, toast: t && t.classList.contains('on') ? t.textContent : '', w: window.__w, ev: window.ev }; }"""


def css(x):
    return (x or '').replace(' ', '').rstrip(';')


def until(f, secs=8):
    end = time.time() + secs
    while time.time() < end:
        if f():
            return True
        time.sleep(0.08)
    return False


def st(pg):
    return pg.evaluate(READ)


def tap(pg, label):
    return pg.evaluate('(l) => { const b = %s.querySelector(".vp button[aria-label=\\"" + l + "\\"]"); if (!b) return false; b.click(); return true; }' % R, label)


def seek(pg, t):   # echter Tipp auf die Leiste
    show_ctl(pg); x0, x1, y = bar_box(pg); x = x0 + 7 + (x1 - x0 - 14) * t / 120
    pg.mouse.move(x, y); pg.mouse.down(); time.sleep(0.05); pg.mouse.up()


def begin(ctx, name):
    pg = ctx.new_page(); pg.goto(SITE + '/page/' + name)
    pg.wait_for_function('() => v.currentTime > 2 && !v.paused', timeout=30000)
    pg.evaluate(WATCH)
    return pg


def own(pg, secs=20):
    return until(lambda: (st(pg)['w'] or {}).get('own'), secs)


def run(ctx, name):
    pg = begin(ctx, name); n0 = len(LOG)
    try:
        if not real_tap(pg):
            return invalid(name + ' Tipp zugestellt')
        if name == 'early':   # schon während des Ladens wieder zu: die Seite läuft einfach weiter
            until(lambda: st(pg)['open'], 5); time.sleep(0.25); t = st(pg)['v']['t']; tap(pg, 'Schließen'); time.sleep(1.5)
            s = st(pg); check('R early: sofort wieder geschlossen – Seite läuft ohne Sprung weiter, Element wie vorher', not s['open'] and not s['v']['paused'] and t - 0.3 < s['v']['t'] < t + 4 and not s['v']['up'] and s['v']['pop'] is None and css(s['v']['style']) == 'width:360px;height:202px', s)
            return
        if name == 'quick':   # noch während das Bild der Seite gezeigt wird: Bild wirklich oben, Leiste bedienbar
            until(lambda: st(pg)['v']['up'], 5); time.sleep(0.35)
            s = st(pg); shot = max((pg.screenshot() for _ in range(3)), key=len)   # (der Prüffilm blitzt jede Sekunde ein Bild lang weiß)
            hit = pg.evaluate('() => { const r = document.fullscreenElement, o = document.elementsFromPoint(200, 400).map((e) => e.id || e.tagName); return { fs: !!r, o }; }')
            check('S quick: Seitenbild sofort da, bevor der eigene Player bereit ist', s['v']['up'] and not s['v']['paused'] and not (s['w'] or {}).get('own') and len(shot) > 20000, dict(s=s, hit=hit, png=len(shot)))
            seek(pg, 90); ok = until(lambda: st(pg)['own']['t'] > 88 and st(pg)['own']['rs'] > 2 and not st(pg)['own']['paused'], 12); time.sleep(1); s = st(pg)
            check('S quick: Spulen während des Ladens – eigener Player spielt dort mit Ton, Seite still', ok and s['own']['t'] > 88 and not s['own']['muted'] and s['v']['paused'] and not s['v']['up'], s)
            tap(pg, 'Schließen'); check('R quick: Seite steht an deiner Stelle', until(lambda: st(pg)['v']['t'] > 88, 6), st(pg))
            return
        ok = own(pg); s = st(pg); w = s['w']
        reqs = [x for x in LOG[n0:] if x['name'] == name and not x['native']]
        print('MESSUNG %s: bewegtes Bild %d ms, eigener Player %d ms nach dem Öffnen, längstes Standbild %d ms, eigene Abrufe %d, ctl %s' % (name, w['live'] - w['open'], w['own'] - w['open'], w['gap'], len(reqs), s['ctl']))
        if os.environ.get('RET_TRACE'):
            t0 = reqs[0]['t'] if reqs else 0
            print('\n'.join('   %5d ms %s %s' % ((x['t'] - t0) * 1000, x['leaf'], x['range']) for x in reqs))
        check('S %s: eigener Player spielt' % name, ok, s)
        if not ok:
            return
        if name in ('front', 'tail', 'cors'):
            check('S %s: bewegtes Bild sofort (< 700 ms nach dem Tipp)' % name, 0 < w['live'] - w['open'] < 700, w)
            check('S %s: Umschalten ohne längeres Standbild (< 500 ms) und ohne sichtbaren Sprung' % name, w['gap'] < 500 and w['jump'] < 1.2, w)
            check('S %s: Ton nie doppelt' % name, w['both'] <= 2, w)
            check('S %s: Element der Seite nach dem Umschalten wieder an seinem Platz' % name, not s['v']['up'] and s['v']['pop'] is None and css(s['v']['style']) == 'width:360px;height:202px' and s['v']['paused'], s['v'])
        check('S %s: kein Cookie, keine Erweiterungskennung' % name, not any(x['cookie'] or 'extension' in x['origin'] for x in reqs), reqs[:3])
        opened = st(pg)['v']['t']
        seek(pg, 90); ok = until(lambda: st(pg)['own']['t'] > 90.5 and st(pg)['own']['rs'] > 2, 15)
        check('S %s: im Player nach 1:30 gespult' % name, ok, st(pg)['own'])
        if name == 'paused':
            tap(pg, 'Pause'); until(lambda: st(pg)['own']['paused'], 3)
        if name == 'swap':   # Seite tauscht inzwischen die Quelle: nichts verstellen
            pg.evaluate('() => { ev.length = 0; v.src = v.src.replace("/swap/", "/tail/").replace("front", "tail"); v.play(); }'); time.sleep(3)
            s = st(pg); check('R swap: andere Quelle der Seite wird nicht verstellt', not s['open'] and s['v']['t'] < 20 and not any(e[0] == 'seeking' and e[1] > 20 for e in s['ev']), s)
            return
        t = st(pg)['own']['t']; pg.evaluate('() => { ev.length = 0; }'); n1 = len(LOG)
        tap(pg, 'Schließen')
        if name in ('hls', 'fake', 'twoface'):
            note = ''
            for _ in range(20):
                note = st(pg)['toast'] or note; time.sleep(0.15)
            s = st(pg)
            far = [x for x in LOG[n1:] if x['native'] and x['leaf'].endswith('.ts') and int(x['leaf'][1:-3]) > 12]
            check('R %s: natives HLS – Kadri löst keinen Sprung und keine fernen Folgeabrufe aus' % name, not s['open'] and abs(s['v']['t'] - opened) < 4 and not far, dict(s=s, far=far))
            check('R %s: Hinweis nennt deine Stelle' % name, '1:3' in note, note)
            until(lambda: not st(pg)['toast'], 8)
            if real_tap(pg):
                ok = until(lambda: st(pg)['own'] and st(pg)['own']['rs'] > 2 and st(pg)['own']['t'] > 88, 15); check('R %s: erneut geöffnet – weiter an deiner Stelle' % name, ok, st(pg))
            return
        ok = until(lambda: abs(st(pg)['v']['t'] - t) < 4 and st(pg)['v']['rs'] > 2, 8); s = st(pg)
        check('R %s: Seite steht nach dem Schließen an deiner Stelle' % name, ok and not s['open'], s)
        time.sleep(1.2); s2 = st(pg)
        check('R %s: Seite läuft dort mit Ton weiter' % name, not s2['v']['paused'] and not s2['v']['muted'] and s2['v']['t'] > s['v']['t'] + 0.5, s2)
    finally:
        pg.close()


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN))])
    for n in CASES:
        if not ONLY or n in ONLY:
            try:
                run(ctx, n)
            except Exception as e:
                check(n + ': Ablauf', False, repr(e)[:400])
    ctx.close()
srv.shutdown()
done()
