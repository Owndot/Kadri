"""Firefox auf dem Handy, nachgestellt im echten Firefox: detaillierte Lupe, DASH-Vorschau und Bildtest.

Auf Android fehlen dem Browser die direkte Dekodierung (WebCodecs), und kopierte Videobilder kommen meist leer an. Beides wird hier im
Inhaltsskript nachgestellt (sonst liefe der Test am Fehler vorbei):
  leer  Kopieren und WebGL geben nichts heraus     gl  nur WebGL gibt Bilder heraus     bild  gewöhnliches Kopieren geht
Aufruf: firefox_lupe_e2e.py <film> <leer|gl|bild>
  mp4, frag, hls   eigener Player, Lupe        dash      Seite spielt DASH selbst, Adressen unverändert: Vorschau mit Lupe
  um               wie dash, aber die Seite schreibt jede Stückadresse um: nur mit Bildvergleich (gl, bild), sonst nie ein Bild
  falsch           Manifest eines anderen Films gleicher Länge: nie ein Bild daraus
  kurz             Adressen und Stücke stimmen, aber das Manifest nennt eine andere Länge als das Video: nie ein Bild daraus
  standbild        Standbild speichern: gl, bild → Datei mit genau diesem Bild; leer → Hinweis statt leerer Datei
Filme mit Bildnummer im Bild wie tests/test_preview_zoom_ext.py (werden dort erzeugt). Das ist kein Gerätetest."""
import base64, http.server, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path

KIND, MODE = (sys.argv[1:] + ['mp4', 'leer'][len(sys.argv) - 1:])[:2]
TMP = Path(tempfile.gettempdir()) / 'kadri-lupe-v1'
if __name__ == '__main__':   # (vor common: das belegt einen Port)
    if not (TMP / 'fertig').exists(): subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_preview_zoom_ext.py')], env=dict(os.environ, ZOOM_MAKE='1'))
    assert (TMP / 'fertig').exists()
    if not (TMP / 'a' / 'frag.mp4').exists():
        t = str(TMP / 'a' / ('frag%d.mp4' % os.getpid())); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(TMP / 'a' / 'a.mp4'), '-c', 'copy', '-movflags', '+frag_keyframe+empty_moov+default_base_moof+global_sidx', t], check=True); os.replace(t, TMP / 'a' / 'frag.mp4')
sys.argv = [sys.argv[0], 'spielen', 'mp4', 'handy']
os.environ.update(MOZ_HEADLESS_WIDTH='412', MOZ_HEADLESS_HEIGHT='915')   # Bildschirm eines Handys (der Player öffnet im Vollbild)
import firefox_player_e2e as ff   # noqa: E402
from common import HERE, check, done   # noqa: E402
from selenium.webdriver.common.actions.action_builder import ActionBuilder   # noqa: E402

D, FPS, CDN = 180, 24, ff.at(ff.B)
LOG = []
OWN = lambda mpd, frm, token, more='': ("<video id=v autoplay playsinline loop style='width:360px;height:202px'></video><script src='/lib/own.js'></script><script>S4A.start({ video: document.getElementById('v'), mpd: '%s/m/%s/manifest.mpd', "
                                        "mode: 'main', vid: '0', aid: '2'%s%s });%s</script>" % (CDN, mpd, ', token: true' if token else '', ", from: '%s'" % frm if frm else '', more))
FILE = lambda leaf: '<video id=v src="%s/m/a/%s" autoplay playsinline style="width:360px;height:202px"></video>' % (CDN, leaf)
PAGES = {'mp4': FILE('a.mp4'), 'standbild': FILE('a.mp4'), 'frag': FILE('frag.mp4'), 'dash': OWN('a', '', False), 'um': OWN('a', '', True), 'falsch': OWN('b', 'a', False), 
         # (die Seite gibt dem Video die wahre Länge, 180 s; das Manifest sagt 175)
         'kurz': "<script>{const P=MediaSource.prototype,d=Object.getOwnPropertyDescriptor(P,'duration');Object.defineProperty(P,'duration',{configurable:true,get(){return d.get.call(this)},set(){d.set.call(this,180)}})}</script>" + OWN('kurz', '', False),
         'hls': "<video id=v autoplay playsinline style='width:360px;height:202px'></video><script src='/lib/hls.js'></script><script>const h=new Hls();h.loadSource('%s/m/a/x.m3u8');h.attachMedia(v)</script>" % CDN}
MIRROR = KIND in ('dash', 'um', 'falsch', 'kurz')
CT = {'.ts': 'video/mp2t', '.m3u8': 'application/vnd.apple.mpegurl', '.mpd': 'application/dash+xml', '.webm': 'video/webm', '.mp4': 'video/mp4'}

# Vor dem Inhaltsskript: was Firefox auf Android anders macht
ANDROID = """(() => { const isV = (x) => !!x && x.tagName === 'VIDEO', C = CanvasRenderingContext2D.prototype, d = C.drawImage, MODE = '%s';
 if (MODE !== 'bild') C.drawImage = function (s, ...a) { if (isV(s)) return; return d.call(this, s, ...a); };
 if (MODE === 'leer') { const G = WebGLRenderingContext.prototype, t = G.texImage2D; G.texImage2D = function (...a) { return isV(a[5]) ? t.call(this, a[0], a[1], a[2], 1, 1, 0, a[3], a[4], null) : t.apply(this, a); }; }
 globalThis.VideoDecoder = undefined; globalThis.EncodedVideoChunk = undefined; })();
"""


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a): pass

    def out(self, code, body=b'', ct='text/plain', extra=()):
        try:
            self.send_response(code)
            for k, v in [('Content-Type', ct), ('Content-Length', str(len(body))), ('Access-Control-Allow-Origin', '*'), *extra]: self.send_header(k, v)
            self.end_headers(); self.wfile.write(body)
        except OSError: self.close_connection = True

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'seite': return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Lupe</title><body style="margin:0"><div style="height:50px"></div>' + PAGES[KIND]).encode(), 'text/html; charset=utf-8', [('Set-Cookie', 'sitz=geheim')])
        if p[0] == 'lib': return self.out(200, open(os.path.join(HERE, 'web', 's4a', 'own.js') if p[1] == 'own.js' else os.path.join(ff.DIST, 'chrome', 'hls.min.js'), 'rb').read(), 'text/javascript; charset=utf-8')
        token = p[0] == 't'
        if token: z = p[1][::-1].replace('-', '+').replace('_', '/'); p = base64.b64decode(z + '=' * (-len(z) % 4)).decode().strip('/').split('/')
        if p[0] != 'm' or len(p) != 3: return self.out(404)
        if p[1:] == ['kurz', 'manifest.mpd']:   # 5 s kürzer angegeben, sonst dasselbe Raster
            t = (TMP / 'a' / p[2]).read_text(encoding='utf-8'); return self.out(200, re.sub(r'mediaPresentationDuration="[^"]*"', 'mediaPresentationDuration="PT2M55S"', t).encode(), CT['.mpd'])
        f = TMP / ('a' if p[1] == 'kurz' else p[1]) / p[2]
        if not f.exists(): return self.out(404)
        native, rg, n = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio'), self.headers.get('Range', ''), f.stat().st_size
        a, z = 0, n - 1
        if rg: x, _, y = rg[6:].partition('-'); a = int(x); z = min(int(y) if y else n - 1, n - 1, a + (2 << 20) if native else n - 1)
        LOG.append(dict(dir=p[1], leaf=f.name, token=token, ref=self.headers.get('Origin') or self.headers.get('Referer'), secret=any(self.headers.get(k) for k in ('Cookie', 'Authorization')), size=z - a + 1))
        with open(f, 'rb') as h: h.seek(a); body = h.read(z - a + 1)
        self.out(206 if rg else 200, body, CT.get(f.suffix, 'application/octet-stream'), [('Accept-Ranges', 'bytes'), ('ETag', '"e"')] + ([('Content-Range', 'bytes %d-%d/%d' % (a, z, n))] if rg else []))


NUM = """window.__num = (e, W, H) => { const k = window.__k || (window.__k = document.createElement('canvas')); k.width = 640; k.height = 48; const x = k.getContext('2d', { willReadFrequently: true }); x.drawImage(e, 0, 0, W, H * 44 / 360, 0, 0, 640, 48);
 const d = x.getImageData(0, 0, 640, 48).data; if (!d[4 * (24 * 640 + 320) + 3]) return 'springt'; let n = 0, ok = true; for (let b = 0; b < 12; b++) { let g = 0; for (let i = -4; i < 4; i++) { const p = 4 * (24 * 640 + 56 + b * 48 + i); g += (d[p] + d[p + 1] + d[p + 2]) / 24; } if (g > 90 && g < 165) ok = false; if (g > 127) n |= 1 << b; } return ok ? n : -1; };"""
# Alle 30 ms: Zeit, Bild zu sehen?, seine Stelle laut Kadri, Bildnummer im sichtbaren Element, Stelle des Fingers, abgedunkelt?, Lupe an?, Elemente im Kasten, Lupenbild?, Filmzeit
WATCH = NUM + """const R = document.querySelector('[data-kadri-test]').shadowRoot, pr = R.querySelector('.vprev'), bx = pr.querySelector('.vpbox'), cv = pr.querySelector('canvas'), w = R.querySelector('.vp'), k = R.querySelector('.vv');
 window.__w = []; window.__x = null; addEventListener('pointermove', (e) => { window.__x = e.clientX; }, true); addEventListener('touchmove', (e) => { window.__x = e.touches[0].clientX; }, true);
 setInterval(() => { const c = pr.classList, vis = c.contains('on') && c.contains('img') && !c.contains('noimg') && !c.contains('timeonly'), fine = c.contains('fine'), els = [...bx.querySelectorAll('video.vpv')];
  const e = !vis ? null : !c.contains('live') ? cv : fine ? bx.querySelector('.vpf') : els.filter((q) => !q.classList.contains('vpf') && q.videoWidth).pop();
  let n = null; if (e) { try { n = __num(e, e.videoWidth || e.width, e.videoHeight || e.height); } catch (z) { n = 'zu'; } }
  window.__w.push([performance.now(), vis, vis ? +pr.dataset.t : -1, n, window.__x, c.contains('stale'), w.classList.contains('zoom'), els.length, fine, k.srcObject || !k.currentSrc ? v.currentTime : k.currentTime, bx.offsetWidth, bx.offsetHeight]); }, 30);"""


def addon():
    d = tempfile.mkdtemp(); out = os.path.join(d, 'x'); shutil.copytree(os.path.join(ff.DIST, 'test-firefox'), out); f = os.path.join(out, 'content.js')
    s = open(f, encoding='utf-8').read(); b = 'return { list: list, res: res };'; assert s.count(b) == 1
    # (nur zum Ablesen: worauf sich Kadri beim Download stützen würde)
    s = s.replace(b, "try { document.documentElement.dataset.bindung = list.map((e) => { const r = res[e.key]; return r.state + '/' + r.reason + '/' + !!(r.proof && r.proof.ok === true); }).join(); } catch (e) {} " + b)
    open(f, 'w', encoding='utf-8').write(ANDROID % MODE + s); return d, out


def binding(f, lab):   # Download: am Beleg für ihn ändert sich nichts – auf dem Handy kommt nur der Bildvergleich dazu, wenn Firefox Bilder herausgibt
    f.controls(); q = f.button('^Herunterladen', True, 3)
    if q: f.tap(*q); time.sleep(1.5)
    got = str(f.js('return document.documentElement.dataset.bindung')); free = got.startswith('bound/') and got.endswith('/true')
    want = {'dash': free and 'bildvergleich' not in got, 'um': got == 'bound/bildvergleich/true' if MODE != 'leer' else not free}.get(KIND, not free)
    check(lab + 'Download ' + ('frei, belegt durch den Bildvergleich' if KIND == 'um' and MODE != 'leer' else 'frei, belegt wie bisher durch die Adressen' if KIND == 'dash' else 'bleibt gesperrt'), got != 'None' and want, got)


def still(f, down):
    f.controls(); f.tap(*f.button('^Mehr', True)); time.sleep(1); q = f.button('^Standbild')
    check('Standbild: Eintrag da', q)
    f.js("k=%s.querySelector('.vv');k.pause()" % ff.R); time.sleep(.6); n = f.js(NUM + "const k=%s.querySelector('.vv');return __num(k,k.videoWidth,k.videoHeight)" % ff.R)
    f.tap(*q); time.sleep(.7); say = str(f.js("const t=%s.querySelector('.toast');return t&&t.textContent" % ff.R)); time.sleep(2); L = os.listdir(down)
    if MODE == 'leer':
        check('Standbild: Hinweis statt leerer Datei', not L and 'gibt das Bild' in say, [L, say]); return
    check('Standbild gespeichert', len(L) == 1 and L[0].endswith('.jpg'), [L, say])
    if L:
        import numpy as np
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(down, L[0]), '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout; g = np.frombuffer(raw, np.uint8)
        got = sum(1 << b for b in range(12) if g.size == 640 * 360 and g.reshape(360, 640)[30, 40 + 48 * b:72 + 48 * b].mean() > 127); check('Standbild: volle Größe, richtig herum, genau dieses Bild', got == n >= 0, [got, n, g.size])


def main():
    ff.net(); keep = ff.online(); srv = http.server.ThreadingHTTPServer(('0.0.0.0', ff.PORT), Srv); srv.daemon_threads = True; srv.handle_error = lambda *a: None; threading.Thread(target=srv.serve_forever, daemon=True).start()   # noqa: F841
    down = tempfile.mkdtemp(); tmp, ff.ADDON[0] = addon(); f = ff.Fox(down); lab = '%s/%s: ' % (KIND, MODE)
    try:
        f.open()
        if KIND == 'standbild': still(f, down); return
        if MIRROR: f.wait('v.currentTime > 21', 40)   # (Belege: gesehene Stücke bzw. Bilder)
        f.controls(); f.js(WATCH); x0, y, W = f.js("const q=%s.querySelector('.vbar').getBoundingClientRect();return [q.left+7,q.top+q.height/2,q.width-14]" % ff.R); X = lambda t: x0 + W * t / D
        now = lambda: f.js('return performance.now()'); since = lambda t: f.js('return window.__w.filter((x) => x[0] >= arguments[0])', t); n0 = len(LOG)
        p = f.drag([(X(40 + 5 * i), y) for i in range(13)], up=False, pause=.03); time.sleep(1.2); before = since(0)[-1]; t0 = now()

        def move(points, pause):
            b = ActionBuilder(f.d, mouse=p, duration=0)
            for q in points: b.pointer_action.move_to_location(*map(int, q)); b.pointer_action.pause(pause)
            b.perform()
        low = min(y + 80, f.js('return innerHeight') - 4); move([(X(100), y + (low - y) * i / 4) for i in range(1, 5)], .03); time.sleep(2.5); t1 = now(); f.shot('lupe-%s-%s' % (KIND, MODE)); sec = lambda dx: dx * 30 / W
        move([(X(100) + W * 9 / 30 * i / 60, low) for i in range(1, 61)], .05); move([(X(100) + W * (9 - 15 * i / 100) / 30, low) for i in range(1, 101)], .05)
        t2 = now(); time.sleep(.6); all_ = since(0); lay, w = [q for q in all_ if t0 <= q[0] < t1], [q for q in all_ if t1 <= q[0] <= t2]
        b = ActionBuilder(f.d, mouse=p); b.pointer_action.pointer_up(); b.perform()
        base = (int(X(100)) - x0) / W * D; at = lambda q: base + sec(q[4] - int(X(100))); vis = [q for q in w if q[1]]
        # Bildnummer im Kasten = die Stelle, die Kadri dafür hält. Kadri vermerkt sie erst mit der Bildmeldung des Browsers (auf vollen Rechnern bis zu 0,3 s
        # nach dem Bild); war der Finger da schon weiter, vermerkt es sie gar nicht. Darum gilt auch ein Bild zwischen dem Vermerk und dem Finger, nie eines außerhalb.
        pos = lambda q: at(q) if q[6] else (q[4] - x0) / W * D
        def between(i, t):
            z = [q for q in all_[max(0, i - 20):i + 20] if q[4]]; L = [q[2] for q in z if q[1]] + [pos(q) for q in z]; return min(L) - .1 <= t <= max(L) + .1
        said = lambda i: [q[2] for q in all_[max(0, i - 2):i + 20]]; idx = {q[0]: i for i, q in enumerate(all_)}
        bad = [q for q in all_ if q[1] and q[3] not in ('zu', 'springt', -1) and min(abs(q[3] / FPS - s) for s in said(idx[q[0]])) > .09 and not between(idx[q[0]], q[3] / FPS)]; dim = sum(1 for q in vis if q[3] in ('zu', -1))
        err = sorted(abs(q[2] - at(q)) for q in vis if not q[5]) or [99]; pics = len({q[3] for q in vis}); late = lambda q: min(abs(q[2] - at(z)) for z in all_[max(0, idx[q[0]] - 40):idx[q[0]] + 1] if z[0] >= q[0] - 600 and z[4]); near = round(100 * sum(1 for q in vis if late(q) <= .45) / max(1, len(w)))
        first = next((round(q[0] - t0) for q in lay if q[1] and q[6] and q[8] and -.1 <= q[2] - base <= .06 and not isinstance(q[3], str) and abs(q[3] / FPS - q[2]) <= .09), None); own = [e for e in LOG[n0:] if not e['token']]
        if ff.OUT: import json; json.dump(all_, open(os.path.join(ff.OUT, 'lupe-%s-%s.json' % (KIND, MODE)), 'w'))
        print('MESSUNG %s%d Bilder auf 15 s · %d %% dicht am Finger · Abstand Mitte %.2f s · genaues Bild nach %s ms · Kasten %dx%d · Elemente höchstens %d · %d KB · falsch %d, unlesbar %d von %d · vorher %s' %
              (lab, pics, near, err[len(err) // 2], first, *all_[-1][10:12], max(q[7] for q in all_), sum(e['size'] for e in own) // 1024, len(bad), dim, len(vis), before[1:4]), flush=True)
        check(lab + 'nie ein Bild unter falscher Zeit', not bad and dim <= .1 * max(1, len(vis)), [bad[:2], dim]); check(lab + 'Lupe ist an, Film läuft weiter', all(q[6] for q in w) and w[-1][9] - w[0][9] > 4, [w[0][9], w[-1][9]])
        check(lab + 'nie Cookies oder Anmeldung an den Medienserver', LOG and not any(e['secret'] for e in LOG), len(LOG))
        if KIND in ('falsch', 'kurz') or KIND == 'um' and MODE == 'leer':
            far = [q for q in all_ if q[1] and not q[5] and q[2] > 45]; check(lab + 'kein Bild aus diesem Stream, nur schon Gesehenes oder die Zeit', not far, far[:1]); binding(f, lab); return
        check(lab + 'Vorschaubild schon vor der Lupe', before[1] and not before[5] and abs(before[2] - 100) <= 2.6, before)
        check(lab + 'Finger liegt: genau das Bild der Stelle', first is not None and first <= 2500, first)
        check(lab + 'Zwischenbilder: viele verschiedene Bilder auf 15 s (Schlüsselbilder gäbe es 4)', pics >= 18, pics); check(lab + 'das Bild folgt dem Finger (höchstens 0,6 s später, auf 0,45 s)', near >= 85, near)
        check(lab + 'Kasten so klein wie vorgesehen', all_[-1][10] == 164 and 90 <= all_[-1][11] <= 94, all_[-1][10:12]); check(lab + 'höchstens zwei zusätzliche Dekodierer, meist einer', max(q[7] for q in all_) <= 3, max(q[7] for q in all_))
        if MIRROR: check(lab + 'Bilder nur aus der kleinen Stufe', any(e['leaf'].startswith('chunk-1-') for e in own) and MODE != 'x', sorted({e['leaf'][:8] for e in own}))
        if MIRROR: binding(f, lab)
        time.sleep(9.5); check(lab + 'danach gibt Kadri die Dekodierer wieder frei', f.js("return %s.querySelectorAll('.vpbox video.vpv').length" % ff.R) == 1)
    finally:
        try: f.d.quit()
        finally: shutil.rmtree(down, ignore_errors=True); shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    try: main()
    except SystemExit: raise
    except Exception as e: check('Ablauf %s %s' % (KIND, MODE), False, str(e).split('\n')[0][:300])
    done()
