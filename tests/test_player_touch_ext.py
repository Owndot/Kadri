"""Rückmeldung vom Gerät zu 1.12.20: Spulsperre ohne Grund, Bedienung reagiert manchmal nicht auf Tippen, keine Vorschaubilder.

L  Spulsperre: Der Server lehnt Kadri ab, der Browser darf laden (Direktmodus). Eine einzelne Datei muss frei spulbar bleiben,
   auch wenn die Seite Startbilder, Vorschauclips oder fehlgeschlagene Quellen lädt. Gegenproben: echtes und getarntes HLS
T  Tippen: Finger liegt auf, während Kadri die Bedienung umbaut; danach muss jeder Tipp die Leisten zeigen und ausblenden
N  Längenanzeige: „Live“ nur bei echten Live-Streams, nie während des Ladens (Rückmeldung zu 1.12.21)
V  Vorschaubilder an nie gesehenen Stellen; Bildinhalt geprüft (der Prüffilm trägt je Abschnitt eine eigene Farbe)
S  Ziehen auf der Leiste: Das Video läuft überall einfach weiter (eigener Player, beim Laden, Direktmodus, gespiegelt), nur das
   kleine Bild zeigt die Fingerstelle; ein einziger Sprung beim Loslassen, keiner beim Abbrechen (Rückmeldung zu 1.12.29)
Testbau, echte Berührungen (CDP). Medienserver auf fremder Origin mit Laufzeit LAT."""
import http.server, os, subprocess, tempfile, threading, time
from pathlib import Path

from common import R, check, done, invalid, launch, real_tap, sync_playwright
from h2c_ui import bar_box, click, show_ctl

PORT = 8857
SITE = 'http://www.kadri-a.test:%d' % PORT
CDN = 'http://cdn.kadri-b.test:%d' % PORT
LAT = float(os.environ.get('TOUCH_LAT', '0.15'))
ONLY = set(x for x in os.environ.get('TOUCH_ONLY', '').split(',') if x)
TMP = Path(tempfile.gettempdir()) / 'kadri-touch-v4'
LOG = []
WORKER = [None]
SINCE = [0]
T0 = time.time()
# 12 Abschnitte zu 10 s, je eine Farbe
COLORS = ['c00000', '00c000', '0000c0', 'c0c000', 'c000c0', '00c0c0', 'c06000', '6000c0', '00c060', '808080', 'c08080', '8080c0']


def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)


def make():
    if (TMP / 'fertig').exists():
        return
    TMP.mkdir(exist_ok=True)
    src = []
    for c in COLORS:
        src += ['-f', 'lavfi', '-i', 'color=c=0x%s:s=320x180:r=24:d=10' % c]
    n = len(COLORS)
    chain = ''.join('[%d:v]' % i for i in range(n)) + 'concat=n=%d:v=1,noise=alls=12:allf=t,format=yuv420p[v]' % n
    ff(*src, '-f', 'lavfi', '-i', 'sine=frequency=300:duration=120', '-filter_complex', chain, '-map', '[v]', '-map', '%d:a' % n, '-c:v', 'libx264', '-preset', 'veryfast',
       '-crf', '30', '-g', '96', '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', str(TMP / 'f.mp4'))
    f = str(TMP / 'f.mp4')
    ff('-i', f, '-c', 'copy', '-movflags', 'frag_keyframe+empty_moov+default_base_moof+global_sidx', str(TMP / 'frag.mp4'))
    ff('-i', f, '-c', 'copy', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod', '-hls_segment_filename', str(TMP / 's%d.ts'), str(TMP / 'x.m3u8'))
    ff('-i', f, '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '300k', '-g', '96', '-c:a', 'libopus', str(TMP / 'f.webm'))
    ff('-f', 'lavfi', '-i', 'testsrc=s=320x180:d=0.1', '-frames:v', '1', str(TMP / 'poster.jpg'))
    # große Dateien (der Browser lädt sie nicht auf einmal): Index vorn, Index hinten, HLS mit Bereichen einer einzigen Datei
    ff('-i', f, '-vf', 'noise=alls=22:allf=t', '-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '16', '-g', '48', '-c:a', 'copy', '-movflags', '+faststart', str(TMP / 'big.mp4'))
    ff('-i', str(TMP / 'big.mp4'), '-c', 'copy', str(TMP / 'tail.mp4'))
    ff('-i', f, '-c', 'copy', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod', '-hls_flags', 'single_file', '-hls_segment_filename', str(TMP / 'all.ts'), str(TMP / 'one.m3u8'))
    ff('-i', f, '-c:v', 'copy', '-c:a', 'libmp3lame', '-movflags', '+faststart', str(TMP / 'mp3.mp4'))
    (TMP / 'fertig').touch()


make()
V = '<video id=v src="%s" %s autoplay playsinline style="width:360px;height:202px"></video>'
# Seite spielt über MediaSource; die Länge steht auf „unendlich“, bis die Seite sie nachträgt (window.fix)
MSE = '''<script>const ms=new MediaSource();v.src=URL.createObjectURL(ms);ms.onsourceopen=async()=>{const b=ms.addSourceBuffer('video/mp4; codecs="avc1.42c01e,mp4a.40.2"');
 const d=await (await fetch('/m/open/frag.mp4')).arrayBuffer();b.onupdateend=()=>{b.onupdateend=null;ms.duration=Infinity;window.fix=()=>{ms.duration=b.buffered.end(b.buffered.length-1)+0.1};v.play()};b.appendBuffer(d)};</script>'''
# Name -> (Datei, Server lehnt Kadri ab, Zusatz im Videoelement, weiteres HTML/Skript)
CLIP = "const p=document.createElement('video');p.muted=true;p.src='%s/m/open/f.mp4?vorschau=1';p.play().catch(()=>{});window.keep=p;" % CDN
CASES = {
    'plain': ('f.mp4', True, '', ''),
    'poster': ('f.mp4', True, 'poster="%s/m/pic/poster.jpg"' % CDN, ''),
    'clip': ('f.mp4', True, 'preload=none data-spaet', "<script>%sv.pause();const u=v.src;v.removeAttribute('src');v.load();setTimeout(()=>{v.src=u;v.play()},1200);</script>" % CLIP),
    'cliplate': ('f.mp4', True, '', '<script>setTimeout(()=>{%s},700)</script>' % CLIP),
    'source': ('f.mp4', True, 'SOURCE', ''),
    'shadow': ('f.mp4', True, '', "<div id=h></div><script>h.attachShadow({mode:'open'}).innerHTML='<video muted autoplay src=\"%s/m/open/f.mp4?schatten=1\" style=\"width:60px\"></video>'</script>" % CDN),
    'hlsno': ('x.m3u8', True, 'poster="%s/m/pic/poster.jpg"' % CDN, ''),
    'fakeno': ('fake.mp4', True, 'poster="%s/m/pic/poster.jpg"' % CDN, '<script>%s</script>' % CLIP),
    # (HLS mit Bereichen einer einzigen Datei spielt Chrome nur von der Origin der Seite)
    # Quelle leitet weiter (…/get_file/1.mp4/ → cdn/remote_control.php?t=…), wie viele Videoseiten
    'redir': ('big.mp4', True, '', ''), 'redirtail': ('tail.mp4', True, '', ''), 'redirposter': ('big.mp4', True, 'poster="%s/m/pic/poster.jpg"' % CDN, ''),
    'redirhls': ('x.m3u8', True, '', ''), 'redirbyte': ('one.m3u8', True, '', ''), 'byteno': ('one.m3u8', True, '', ''), 'redirok': ('big.mp4', False, '', ''), 'redirtailok': ('tail.mp4', False, '', ''),
    'mp4': ('f.mp4', False, '', ''), 'frag': ('frag.mp4', False, '', ''), 'webm': ('f.webm', False, '', ''), 'hls': ('x.m3u8', False, '', ''),
    'taps': ('f.mp4', False, '', ''),
    'mp3ton': ('mp3.mp4', False, '', ''),   # lesbar, aber der Ton (MP3) geht nur beim Browser selbst: Direktmodus
    # Kadri bekommt die ersten Antworten spät: Bedienung in der Ladephase
    'slowmp4': ('big.mp4', False, '', ''), 'slowhls': ('x.m3u8', False, '', ''), 'slowno': ('big.mp4', True, '', ''),
    # Seite spielt über MediaSource mit bekannter Länge: Kadri spiegelt sie (wie Facebook)
    'capmse': ('f.mp4', False, 'data-mse', MSE.replace('window.fix=()=>{ms.duration=b.buffered.end(b.buffered.length-1)+0.1};', '').replace('ms.duration=Infinity', 'ms.duration=b.buffered.end(0)')),
    # Der Server lässt auch die Seite warten: Der Knopf erscheint, während ihr Video noch gar nichts geladen hat
    'wartmp4': ('f.mp4', False, '', ''), 'wartno': ('f.mp4', True, '', ''), 'warthls': ('x.m3u8', False, '', ''), 'warthlsno': ('x.m3u8', True, '', ''), 'wartsource': ('f.mp4', True, 'SOURCE', ''),
    'slowbyte': ('big.mp4', False, '', ''),   # gleiche Origin: Seitenbild als Spiegelbild
    'lenmp4': ('f.mp4', False, '', ''), 'lenhls': ('x.m3u8', False, '', ''), 'lenlive': ('live.m3u8', False, '', ''),
    'lenmse': ('f.mp4', False, 'data-mse muted', MSE), 'lenmselive': ('f.mp4', False, 'data-mse muted', MSE),
}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, code, body=b'', ct='text/plain', extra=()):
        self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page':
            f, _, attr, more = CASES[p[1]]
            url = '%s/m/%s/%s' % (SITE if 'byte' in p[1] else CDN, p[1], f) if not p[1].startswith('redir') else '%s/get_file/%s/1.mp4/' % (SITE, p[1])
            tag = V % (url, attr)
            if attr == 'SOURCE':
                tag = '<video id=v autoplay playsinline style="width:360px;height:202px"><source src="%s/m/pic/fehlt.mp4"><source src="%s"></video>' % (CDN, url)
            return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Tippen</title><body style="margin:0"><div style="height:50px"></div>' + tag + more).encode(), 'text/html; charset=utf-8')
        if p[0] == 'get_file':
            LOG.append(dict(name=p[1], leaf='get_file', q='', native=self.headers.get('Sec-Fetch-Dest', '') == 'video', range=self.headers.get('Range', ''), t=time.time(), cookie=''))
            return self.out(302, extra=[('Location', '%s/m/%s/remote_control.php?t=%d' % (SITE if 'byte' in p[1] else CDN, p[1], time.time() * 1000))])
        if p[0] != 'm':
            return self.out(404)
        name, leaf = p[1], p[-1]
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio')
        LOG.append(dict(name=name, leaf=leaf, q=self.path.partition('?')[2], native=native, range=self.headers.get('Range', ''), t=time.time(), cookie=self.headers.get('Cookie', '')))
        slow = name.startswith('slow') and not native and leaf[0] != 's' and sum(1 for e in LOG if e['name'] == name and not e['native'] and e['t'] > SINCE[0]) <= 2
        if slow:
            time.sleep(2.2)
        if name.startswith('wart') and leaf[0] != 's' and time.time() < SINCE[0] + 5:   # erste Antworten erst 5 s nach dem Aufruf
            time.sleep(max(0, SINCE[0] + 5 - time.time()))
        time.sleep(LAT + (2 if name.startswith('len') and not native and leaf[0] != 's' else 0))   # Länge: Kadri bekommt sie spät
        if name == 'pic':
            return self.out(200, (TMP / leaf).read_bytes(), 'image/jpeg') if leaf == 'poster.jpg' else self.out(404)
        if not native and CASES.get(name, ('', False))[1]:
            return self.out(403)
        if leaf == 'live.m3u8':   # echter Live-Stream: rollende Liste ohne Ende, 5 Stücke zu 4 s
            k = min(20, int((time.time() - T0) / 4) % 20)
            return self.out(200, ('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:%d\n' % k + ''.join('#EXTINF:4.0,\ns%d.ts\n' % (k + j) for j in range(5))).encode(), 'application/vnd.apple.mpegurl')
        if leaf == 'remote_control.php':
            leaf = CASES[name][0]
        if leaf == 'one.m3u8':
            return self.out(200, (TMP / leaf).read_bytes(), 'application/vnd.apple.mpegurl')
        if leaf in ('x.m3u8', 'fake.mp4'):
            return self.out(200, (TMP / 'x.m3u8').read_bytes(), 'video/mp4' if leaf == 'fake.mp4' else 'application/vnd.apple.mpegurl')
        body, ct = (TMP / leaf).read_bytes(), {'ts': 'video/mp2t', 'webm': 'video/webm'}.get(leaf.rsplit('.', 1)[1], 'video/mp4')
        rg = self.headers.get('Range', '')
        if not rg:
            return self.out(200, body, ct, [('Accept-Ranges', 'bytes')])
        a, _, z = rg[6:].partition('-'); a = int(a); z = min(int(z) if z else len(body) - 1, len(body) - 1)
        self.out(206, body[a:z + 1], ct, [('Accept-Ranges', 'bytes'), ('ETag', '"e"'), ('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body)))])


READ = """() => { const h = document.querySelector('[data-kadri-test]'), r = h && h.shadowRoot, w = r && r.querySelector('.vp'), k = r && r.querySelector('.vv'), v = document.getElementById('v'), t = r && r.querySelector('.toast');
 const open = !!w && getComputedStyle(w).display !== 'none', ch = open && w.querySelector('.vchrome'), pr = open && w.querySelector('.vprev'), cv = pr && pr.querySelector('canvas');
 let rgb = null; if (cv && pr.classList.contains('img')) { try { const d = cv.getContext('2d').getImageData(cv.width / 2 | 0, cv.height / 2 | 0, 1, 1).data; rgb = [d[0], d[1], d[2]]; } catch (e) { rgb = 'geschützt'; } }
 let gest = null; if (open) { const p = [innerWidth / 2, innerHeight * 0.36]; let e = document.elementFromPoint(p[0], p[1]); while (e && e.shadowRoot) { const x = e.shadowRoot.elementFromPoint(p[0], p[1]); if (!x || x === e) break; e = x; } gest = e && (e.className || e.id || e.tagName); }
 return { open, cls: open ? w.className : '', ctl: !!ch && getComputedStyle(ch).visibility === 'visible', gest, up: v.matches(':popover-open'), direct: w ? w.dataset.direct || '' : '', fs: !!document.fullscreenElement,
  own: k ? k.currentTime : -1, rs: k ? k.readyState : 0, vt: v.currentTime, prev: pr ? { cls: pr.className, t: +(cv && pr.dataset.t || -1), w: pr.clientWidth, rgb } : null, toast: t && t.classList.contains('on') ? t.textContent : '' }; }"""


def st(pg):
    return pg.evaluate(READ)


def until(f, secs=8):
    end = time.time() + secs
    while time.time() < end:
        if f():
            return True
        time.sleep(0.05)
    return False


class Finger:
    def __init__(self, ctx, pg):
        self.c = ctx.new_cdp_session(pg)

    def ev(self, kind, x=0, y=0):
        self.c.send('Input.dispatchTouchEvent', dict(type=kind, touchPoints=[] if kind == 'touchEnd' else [dict(x=x, y=y, id=1)]))

    def tap(self, x, y, hold=0.05):
        self.ev('touchStart', x, y); time.sleep(hold); self.ev('touchEnd')


def begin(ctx, name):
    pg = ctx.new_page(); pg.goto(SITE + '/page/' + name)
    pg.wait_for_function('() => v.currentTime > 1.5 && !v.paused', timeout=30000)
    if not real_tap(pg):
        invalid(name + ' Tipp zugestellt')
    until(lambda: st(pg)['open'], 6)
    return pg


def color_ok(rgb, t):
    c = COLORS[min(11, int(t // 10))]; want = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    return isinstance(rgb, list) and all(abs(a - b) < 45 for a, b in zip(rgb, want))


def shown_rgb(pg):   # Farbe des kleinen Bildes, wie sie wirklich zu sehen ist (die Bildfläche selbst ist nach fremden Bildern nicht lesbar)
    from PIL import Image
    import io
    b = pg.evaluate("() => { const r = document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vprev canvas').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    if b[2] < 20:
        return None
    im = Image.open(io.BytesIO(pg.screenshot())).convert('RGB'); k = im.size[0] / pg.evaluate('() => innerWidth'); x, y = (b[0] + b[2] / 2) * k, (b[1] + b[3] / 2) * k
    return list(im.crop((int(x) - 4, int(y) - 4, int(x) + 4, int(y) + 4)).resize((1, 1), Image.BOX).getpixel((0, 0)))


def diagnosis(ctx, pg, name):   # nach dem Schließen: Der Grund steht in der Diagnose, Adressen nicht
    click(pg, 'Schließen'); until(lambda: not st(pg)['open'], 5); time.sleep(0.5)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write']); pg.bring_to_front()
    WORKER[0].evaluate('async (u) => { const t = (await chrome.tabs.query({})).find((x) => (x.url || "").endsWith(u)); await chrome.tabs.sendMessage(t.id, { t: "kadri-menu" }, { frameId: 0 }); }', '/page/' + name)
    btn = "document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.diag .danon')"
    until(lambda: pg.evaluate('() => !!' + btn), 8); pg.evaluate('() => ' + btn + '.click()'); time.sleep(0.6)
    txt = pg.evaluate('() => navigator.clipboard.readText()'); part = [x for x in txt.split('\n') if x.startswith('  ') or x.startswith('Letzter')]
    want = ['Letzter Player, geschlossen vor', 'Spulen frei', 'Letzte Leseprobe: ', '403'] + (['eine Datei, weitergeleitet', 'nach Weiterleitung'] if name == 'redir' else ['eine Datei'])
    check('D %s: Diagnose nennt den letzten Player mit Grund' % name, all(w in txt for w in want), part)
    check('D %s: Diagnose ohne Adressen' % name, not any(w in txt for w in ('://', 'kadri-', 'get_file', 'remote_control', 'f.mp4', 'cdn')), part)


def limit(ctx, name):
    pg = begin(ctx, name); n0 = len(LOG)
    try:
        if not until(lambda: st(pg)['direct'], 25):
            return check('L %s: Direktmodus erreicht' % name, False, st(pg))
        time.sleep(0.5); s = st(pg); full = name not in ('hlsno', 'fakeno', 'redirhls', 'redirbyte', 'byteno')
        check('L %s: Bedienung %s' % (name, 'frei' if full else 'begrenzt (H2)'), s['direct'] == ('voll' if full else 'begrenzt'), s['direct'])
        show_ctl(pg); x0, x1, y = bar_box(pg); x = x0 + 7 + (x1 - x0 - 14) * 85 / 120
        n1 = len(LOG); f = Finger(ctx, pg); f.tap(x, y); time.sleep(2.5); s = st(pg)
        far = [e['leaf'] for e in LOG[n1:] if e['native'] and e['leaf'].endswith('.ts') and int(e['leaf'][1:-3]) > 15]
        if full:
            check('L %s: Sprung auf 1:25 erreicht' % name, s['vt'] > 83, s)
            if name.startswith('redir'):   # ab hier lädt der Browser unter dem Ziel der Weiterleitung
                got = []
                for t in (35, 110, 60):
                    show_ctl(pg); f.tap(x0 + 7 + (x1 - x0 - 14) * t / 120, y); got.append((t, until(lambda: t - 2 < st(pg)['vt'] < t + 6, 4), st(pg)['toast']))
                check('L %s: auch jeder weitere Sprung' % name, all(g[1] for g in got) and len([e for e in LOG if e['name'] == name and e['native'] and e['leaf'] == 'remote_control.php']) > 2, got)
            if name in ('redir', 'plain'):
                diagnosis(ctx, pg, name)
        else:
            check('L %s: kein ferner nativer Folgeabruf durch Kadri' % name, not far and s['vt'] < 70, dict(far=far, t=s['vt']))
    finally:
        pg.close()


def toggles(pg, f, label):
    s = st(pg); x, y = pg.evaluate('() => [innerWidth / 2, innerHeight * 0.36]')
    if s['ctl']:   # erst ausblenden lassen
        f.tap(x, y); until(lambda: not st(pg)['ctl'], 5); time.sleep(0.5)
    got = []
    for want in (True, False, True):
        f.tap(x, y); got.append(until(lambda: st(pg)['ctl'] == want, 1.5)); time.sleep(0.5)
    check('T %s: jeder Tipp schaltet die Leisten um' % label, all(got), dict(got=got, s=st(pg)))


def taps(ctx):
    # Finger liegt zu verschiedenen Zeiten auf: beim Einblenden, während des Seitenbilds, über das Umschalten hinweg
    for label, at, hold in (('Finger beim Einblenden', 0.0, 0.3), ('Finger über das Umschalten', -1, 0), ('kurzer Tipp im Seitenbild', 0.3, 0.05)):
        pg = begin(ctx, 'taps'); f = Finger(ctx, pg)
        try:
            x, y = pg.evaluate('() => [innerWidth / 2, innerHeight * 0.36]')
            if at < 0:
                until(lambda: st(pg)['up'], 3); time.sleep(0.4); f.ev('touchStart', x, y); time.sleep(0.05)
                was = st(pg)['up']; until(lambda: not st(pg)['up'], 10); time.sleep(0.2); f.ev('touchEnd')
                if not was:
                    invalid('T Finger lag vor dem Umschalten auf')
            else:
                time.sleep(at); f.tap(x, y, hold)
                if at:
                    s = st(pg); check('T Seitenbild: Leisten erscheinen beim Tippen oder waren schon da', s['ctl'] or 'vgone' not in s['cls'], s)
                until(lambda: not st(pg)['up'] and st(pg)['rs'] > 2, 12)
            time.sleep(0.6); toggles(pg, f, label)
        finally:
            pg.close()


# Störungen durch Seite, Browser und Finger rund um das Umschalten; danach muss die Bedienung da sein
SLOWFS = """(ms) => { const P = Element.prototype, o = P.requestFullscreen; P.requestFullscreen = function (x) { return new Promise((r) => setTimeout(r, ms)).then(() => o.call(this, x)); }; }"""
TROUBLE = {
    'swipe': None, 'swipebar': None, 'twofinger': None,
    'slowfs300': SLOWFS.replace('(ms)', '(ms = 300)'), 'slowfs1200': SLOWFS.replace('(ms)', '(ms = 1200)'), 'slowfs3500': SLOWFS.replace('(ms)', '(ms = 3500)'),
    'nofs': '() => { Element.prototype.requestFullscreen = () => Promise.reject(new TypeError("nein")); }',
    'popattr': '() => { new MutationObserver(() => { if (v.hasAttribute("popover")) v.removeAttribute("popover"); }).observe(v, { attributes: true, attributeFilter: ["popover"] }); }',
    'moved': '() => { let n = 0; document.addEventListener("fullscreenchange", () => { if (n++ < 1) setTimeout(() => { const d = document.createElement("div"); document.body.append(d); (d.moveBefore ? d.moveBefore(v, null) : d.append(v)); }, 100); }); }',
    'styled': '() => { const s = document.createElement("style"); s.textContent = "video[popover],[popover]{display:none!important}"; document.head.append(s); }',
    'toplayer': '() => { document.addEventListener("fullscreenchange", () => setTimeout(() => { const d = document.createElement("div"); d.popover = "manual"; d.style.cssText = "position:fixed;inset:0;width:100%;height:100%;background:transparent;border:0"; document.body.append(d); d.showPopover(); }, 200)); }',
# in Kadris Skriptwelt: das erneute Anheben des Seitenvideos scheitert (einmal / immer)
    'raisefail': '() => { const P = HTMLElement.prototype, o = P.showPopover; let n = 0; P.showPopover = function () { if (this.tagName === "VIDEO" && ++n === 2) throw new DOMException("x", "InvalidStateError"); return o.apply(this, arguments); }; }',
    'poponce': '() => { let n = 0; new MutationObserver(() => { if (v.hasAttribute("popover") && n++ < 2) v.removeAttribute("popover"); }).observe(v, { attributes: true, attributeFilter: ["popover"] }); }',
    'cover': None,
}


def kadri_world(ctx, pg, code):   # Vollbild so verzögern, wie Kadri es erlebt: in der Skriptwelt der Erweiterung
    c = ctx.new_cdp_session(pg); found = []
    c.on('Runtime.executionContextCreated', lambda e: found.append(e['context']))
    c.send('Runtime.enable'); time.sleep(0.3)
    ids = [x['id'] for x in found if x.get('origin', '').startswith('chrome-extension://') or x.get('auxData', {}).get('type') == 'isolated' and 'playwright' not in x.get('name', '')]
    for i in ids:
        c.send('Runtime.evaluate', dict(expression='(%s)()' % code, contextId=i))
    return len(ids)


def trouble(ctx, name, page):
    pg = ctx.new_page(); pg.goto(SITE + '/page/' + page); pg.wait_for_function('() => v.currentTime > 1.5 && !v.paused', timeout=30000)
    f = Finger(ctx, pg)
    try:
        if name.startswith('slowfs') or name in ('nofs', 'raisefail'):
            if not kadri_world(ctx, pg, TROUBLE[name]):
                invalid(name + ' Skriptwelt gefunden')
        elif TROUBLE[name]:
            pg.evaluate('(c) => { const e = document.createElement("script"); e.textContent = "(" + c + ")()"; document.head.append(e); }', TROUBLE[name])
        real_tap(pg); until(lambda: st(pg)['open'], 6)
        if name in ('swipe', 'swipebar', 'twofinger'):
            until(lambda: st(pg)['up'], 3); time.sleep(0.4)
            if name == 'swipebar':
                show_ctl(pg); x0, x1, y = bar_box(pg); x = x0 + 60
            else:
                x, y = pg.evaluate('() => [innerWidth * 0.3, innerHeight * 0.36]')
            f.ev('touchStart', x, y)
            if name == 'twofinger':
                f.c.send('Input.dispatchTouchEvent', dict(type='touchStart', touchPoints=[dict(x=x, y=y, id=1), dict(x=x + 60, y=y, id=2)]))
                until(lambda: not st(pg)['up'], 3); time.sleep(0.2)
            else:
                for i in range(12):
                    f.ev('touchMove', x + 6 * i, y); time.sleep(0.12)
            f.ev('touchEnd')
        if name == 'cover':   # die Seite legt eine eigene durchsichtige Ebene über alles
            time.sleep(1); pg.evaluate('() => { const d = document.createElement("div"); d.setAttribute("popover", "manual"); d.style.cssText = "position:fixed;inset:0;width:100%;height:100%;background:transparent;border:0"; document.body.append(d); d.showPopover(); }')
        time.sleep(1.5 if not name.startswith('slowfs') else 0.7)
        x, y = pg.evaluate('() => [innerWidth / 2, innerHeight * 0.36]')
        s = st(pg)
        if s['up'] and s['open']:   # noch mit dem Bild der Seite: Tippen muss schon wirken
            toggles(pg, f, name + ' (Seitenbild)')
        until(lambda: (st(pg)['direct'] if page == 'plain' else not st(pg)['up'] and st(pg)['rs'] > 2), 12); time.sleep(1.2 if name != 'slowfs3500' else 3)
        if name == 'popattr' and page == 'plain':   # die Seite wehrt sich dauerhaft: nie ein Player ohne Bedienung, Seite spielt weiter
            until(lambda: not st(pg)['open'], 6); s = st(pg); t = s['vt']; time.sleep(1)
            return check('T popattr (Direktmodus): Player endet, statt ohne Bedienung zu stehen; Seite läuft weiter', not s['open'] and st(pg)['vt'] > t + 0.4, s)
        toggles(pg, f, name + (' (Direktmodus)' if page == 'plain' else ''))
    finally:
        pg.close()


# Jede Zeitanzeige seit dem Öffnen mitschreiben (auch ganz kurze)
WATCH = """() => { window.seen = []; setInterval(() => { const h = document.querySelector('[data-kadri-test]'), w = h && h.shadowRoot && h.shadowRoot.querySelector('.vp'); if (!w || getComputedStyle(w).display === 'none') return;
 const t = w.querySelectorAll('.vtime'), k = w.querySelector('.vv'), s = t[1].textContent, l = seen[seen.length - 1]; if (!l || l[0] !== s) seen.push([s, t[0].textContent, k.readyState, Math.round(performance.now())]); }, 16); }"""


def length(ctx, name):
    pg = ctx.new_page(); pg.goto(SITE + '/page/' + name); pg.wait_for_function('() => v.currentTime > 1.5 && !v.paused', timeout=30000)
    try:
        pg.evaluate("() => { v.muted = false; }"); time.sleep(0.5); pg.evaluate(WATCH); real_tap(pg)
        if not until(lambda: st(pg)['open'], 6):
            invalid('N %s offen: %s' % (name, st(pg)))
        end = 'Live' if 'live' in name else '1:59' if name == 'lenhls' else '2:00'
        if name == 'lenmse':
            show_ctl(pg); time.sleep(1); pg.evaluate('() => fix()')
        until(lambda: (show_ctl(pg), pg.evaluate('() => seen.length && seen[seen.length - 1][0]') == end)[1] and (name.startswith('lenmse') or st(pg)['rs'] > 2), 15)
        time.sleep(1); seen = pg.evaluate('() => seen'); texts = [x[0] for x in seen]; print('MESSUNG %s: %s' % (name, seen))
        check('N %s: am Ende „%s“' % (name, end), texts[-1] == end, texts)
        if end != 'Live':
            check('N %s: nie „Live“ bei einem normalen Video' % name, not any('live' in x.lower() for x in texts), texts)
        if name == 'lenmp4':
            check('N lenmp4: Länge steht schon da, während Kadri lädt', texts[0] == '2:00' or texts[1:2] == ['2:00'] and seen[1][2] == 0, seen)
    finally:
        pg.close()


def early(ctx, name, act):   # B  Bedienung, solange die eigene Kopie noch lädt
    SINCE[0] = time.time(); pg = begin(ctx, name); f = Finger(ctx, pg); lab = 'B %s %s: ' % (name, act)
    pic = lambda s: s['vt'] if s['direct'] or s['up'] or s['rs'] < 1 else s['own']   # Stelle des sichtbaren Bildes
    try:
        time.sleep(0.5); show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / 120
        s = st(pg); n = len(LOG)
        if s['rs'] > 0 or s['direct']:
            return invalid(lab + 'lädt noch', s)
        if act in ('tipp', 'zug', 'halten'):
            f.ev('touchStart', X(4), y)
            if act == 'tipp':
                f.ev('touchEnd'); time.sleep(0.2); show_ctl(pg); f.ev('touchStart', X(85), y)
            else:
                for i in range(1, 11):
                    f.ev('touchMove', X(4 + 8.1 * i), y); time.sleep(0.04)
            s = st(pg); check(lab + 'Leiste folgt dem Finger, während Kadri lädt', act == 'tipp' or (s['rs'] == 0 and pg.evaluate(KNOB) > 0.6), dict(knob=pg.evaluate(KNOB), s=s))
            if act == 'halten':   # Finger bleibt liegen, bis die eigene Kopie da ist
                until(lambda: st(pg)['rs'] > 0 or st(pg)['direct'], 12); time.sleep(0.4); f.ev('touchMove', X(86), y); time.sleep(0.2)
            t0 = time.time(); f.ev('touchEnd')
            if name in ('slowmp4', 'slowno') and act != 'halten':
                ok = until(lambda: abs(st(pg)['vt'] - 86) < 4, 2); check(lab + 'Bild der Seite springt sofort mit', ok and st(pg)['rs'] == 0, dict(ms=int((time.time() - t0) * 1000), s=st(pg)))
            low = []
            until(lambda: low.append(round(pic(st(pg)), 1)) or (st(pg)['rs'] > 2 and not st(pg)['up'] and st(pg)['own'] > 89) or (st(pg)['direct'] and st(pg)['vt'] > 89), 14); s = st(pg)
            check(lab + 'spielt danach an der gewählten Stelle', 88 < pic(s) < 100, s)
            if name == 'slowmp4':
                check(lab + 'kein Sprung zurück', min(low[3:] or [0]) > 82, low[:12])
            if name == 'slowhls':
                far = [e['leaf'] for e in LOG[n:] if e['native'] and e['leaf'].endswith('.ts') and int(e['leaf'][1:-3]) > 15]
                check(lab + 'natives HLS der Seite nicht verstellt', not far, far)
        elif act == 'wisch':   # über das Bild wischen
            a = st(pg)['vt']; vw, vh = pg.evaluate('() => [innerWidth, innerHeight]'); f.ev('touchStart', vw * .3, vh * .3)
            for i in range(1, 11):
                f.ev('touchMove', vw * (.3 + .04 * i), vh * .3); time.sleep(0.04)
            s = st(pg); f.ev('touchEnd'); check(lab + 'Wischen über das Bild wirkt sofort', s['rs'] == 0 and until(lambda: st(pg)['vt'] > a + 20, 1), dict(vorher=a, s=st(pg)))
            until(lambda: st(pg)['rs'] > 2 and not st(pg)['up'], 12); time.sleep(1); s = st(pg)
            check(lab + 'eigene Kopie läuft dort weiter', a + 22 < s['own'] < a + 55 and not pg.evaluate("() => document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vp .vv').paused"), dict(vorher=a, s=s))
        elif act == 'zu':   # spulen und gleich wieder schließen: die Seite steht an der gewählten Stelle
            f.ev('touchStart', X(85), y); f.ev('touchEnd'); time.sleep(0.3); show_ctl(pg); click(pg, 'Schließen'); time.sleep(1.5); s = st(pg)
            if name == 'slowhls':   # natives HLS verstellt Kadri nicht (H2): gemerkt, das nächste Öffnen macht dort weiter
                check(lab + 'Seite bleibt an ihrer Stelle', not s['open'] and s['vt'] < 15, s)
                pg.evaluate('() => v.play()'); real_tap(pg); ok = until(lambda: st(pg)['rs'] > 2 and 84 < st(pg)['own'] < 95, 14); check(lab + 'nächstes Öffnen macht an der gewählten Stelle weiter', ok, st(pg))   # (die Seite startet selbst: v.play oben)
            else:
                check(lab + 'Seite läuft nach dem Schließen an der gewählten Stelle', not s['open'] and 84 < s['vt'] < 92, s)
        elif act == 'vor':
            a = st(pg)['vt']; click(pg, '10 s vor'); ok = until(lambda: st(pg)['vt'] > a + 9.5, 1.5); s = st(pg)
            check(lab + '10 s vor wirkt sofort', ok, dict(vorher=a, s=s)); until(lambda: st(pg)['rs'] > 2 and not st(pg)['up'], 12); time.sleep(1); s = st(pg)
            check(lab + 'eigene Kopie läuft dort weiter', s['own'] > a + 10, dict(vorher=a, s=s))
        else:
            click(pg, 'Wiedergabe'); time.sleep(0.4); a = st(pg)['vt']; time.sleep(0.8); b = st(pg)['vt']; check(lab + 'Pause wirkt sofort', b - a < 0.1, (a, b))
            until(lambda: st(pg)['rs'] > 2, 12); time.sleep(1.5); s = st(pg); time.sleep(0.7); check(lab + 'bleibt nach dem Laden angehalten, an derselben Stelle', abs(st(pg)['own'] - s['own']) < 0.05 and abs(s['own'] - a) < 1.5, dict(a=a, s=s))
            click(pg, 'Wiedergabe'); time.sleep(1.5); check(lab + 'Abspielen läuft weiter', st(pg)['own'] > s['own'] + 0.7, (s['own'], st(pg)['own']))
    finally:
        pg.close()


def firstview(ctx, name):   # E  kleine Vorschau beim allerersten Ziehen gleich nach dem Öffnen
    SINCE[0] = time.time(); pg = begin(ctx, name); f = Finger(ctx, pg)
    vis = lambda: (lambda p: 'img' in p['cls'].split() and 'timeonly' not in p['cls'].split() and 'noimg' not in p['cls'].split() and p['t'])(st(pg)['prev'])
    try:
        time.sleep(0.3); show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / 120; rs = st(pg)['rs']; out = []
        for t in (85, 35):   # erster Zug, Finger bleibt liegen; dann gleich der zweite
            show_ctl(pg); f.ev('touchStart', X(4 if t == 85 else 85), y)
            for i in range(1, 9):
                f.ev('touchMove', X((4 if t == 85 else 85) + (t - (4 if t == 85 else 85)) * i / 8), y); time.sleep(0.03)
            t0 = time.time(); ok = until(lambda: abs((vis() or -99) - t) < 5.1, 9); out.append((t, ok, round(time.time() - t0, 1))); s = st(pg)
            if os.environ.get('TOUCH_SHOT'):
                pg.screenshot(path='%s-%s-%d.png' % (os.environ['TOUCH_SHOT'], name, t))
            if t == 85:
                lbl = pg.evaluate("() => document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vprev b').textContent")
            f.ev('touchEnd'); time.sleep(0.4)
        d = int(lbl.split('+')[-1].split(' ')[0].replace('1:', '')) + (60 if '+1:' in lbl else 0) if '+' in lbl else 0
        check('E %s: angezeigter Sprung zählt ab der Ausgangsstelle' % name, 65 < d < 85, lbl)
        print('MESSUNG E %s: rs beim ersten Ziehen %d, %s, %s' % (name, rs, out, s['prev']))
        check('E %s: kleine Vorschau schon beim ersten Ziehen, ohne den Finger zu bewegen' % name, all(o[1] for o in out), out)
    finally:
        pg.close()


LAYER = '''() => { const w = document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vp'), c = w.querySelector('.vlayer'); if (!c) return null;
 const a = c.getBoundingClientRect(), pics = [...w.querySelectorAll('.vv,.vposter')].filter(x => x !== c && getComputedStyle(x).display !== 'none' && x.compareDocumentPosition(c) & 2);
 return { full: Math.abs(a.width - innerWidth) < 2 && Math.abs(a.height - innerHeight) < 2, show: getComputedStyle(c).display !== 'none' && c.style.visibility === 'visible', ratio: Math.round(c.width / c.height * 100) / 100, over: !pics.length }; }'''


def swipe(ctx, name, hold):   # G  Wischen über das Video: das große Bild ist überall dasselbe, eine Ebene deckt es ganz ab
    SINCE[0] = time.time(); pg = begin(ctx, name); f = Finger(ctx, pg); lab = 'G %s%s: ' % (name, ' (bis fertig geladen)' if hold else '')
    try:
        time.sleep(0.6); vw, vh = pg.evaluate('() => [innerWidth, innerHeight]'); rs = st(pg)['rs']; mode = st(pg)['direct']
        f.ev('touchStart', vw * .25, vh * .3); lay = []; spots = []
        for i in range(1, 25):
            f.ev('touchMove', vw * (.25 + .025 * min(i, 24)), vh * .3); time.sleep(0.05); lay.append(pg.evaluate(LAYER))
        if hold:
            until(lambda: st(pg)['rs'] > 2 and not st(pg)['up'], 12); f.ev('touchMove', vw * .84, vh * .3)
        time.sleep(1.2); lay.append(pg.evaluate(LAYER)); png = str(TMP / ('g-%s-%d.png' % (name, os.getpid()))); pg.screenshot(path=png)
        from PIL import Image
        im = Image.open(png).convert('RGB'); W, H = im.size; pw, ph = (W, W * 9 / 16) if W * 9 / 16 < H else (H * 16 / 9, H)
        spots = [tuple(int(x) for x in im.crop((int(W / 2 + pw * a) - 5, int(H / 2 + ph * b) - 5, int(W / 2 + pw * a) + 5, int(H / 2 + ph * b) + 5)).resize((1, 1), Image.BOX).getpixel((0, 0))) for a in (-.47, -.2, .2, .47) for b in (-.46, .46)]
        t = max(st(pg)['vt'], st(pg)['own']) if not hold else st(pg)['own']
        check(lab + 'ein einziges, volles Bild an der richtigen Stelle', all(color_ok(list(c), t) for c in spots), dict(t=t, spots=spots))
        bad = [x for x in lay[2:] if not x or not x['full'] or not x['show'] or not x['over'] or abs(x['ratio'] - 1.78) > .02]
        check(lab + 'Schutzebene deckt das Bild die ganze Zeit ab', not bad, dict(rs=rs, direct=mode, fehlt=len(bad), von=len(lay) - 2, bsp=bad[:1]))
        f.ev('touchEnd'); time.sleep(0.45); mid = pg.evaluate(LAYER)
        check(lab + 'Ebene bleibt, bis die großen Zahlen weg sind, und verschwindet dann', bool(mid) and until(lambda: pg.evaluate(LAYER) is None, 4), mid)
        pos = lambda: st(pg)['own'] if hold else max(st(pg)['vt'], st(pg)['own'])
        a = pos(); time.sleep(1); check(lab + 'läuft danach weiter', pos() > a + 0.5, a)
    finally:
        pg.close()


STATE = "() => { const k = document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vv'); return { vp: v.paused, vr: v.playbackRate, vm: v.muted, kp: k ? k.paused : null, kr: k ? k.playbackRate : 0, t: v.currentTime }; }"


def waiting(ctx, name):   # N  Tipp auf Kadris Knopf, bevor die Seite selbst etwas geladen hat: danach volle Bedienung
    SINCE[0] = time.time(); pg = ctx.new_page(); f = Finger(ctx, pg); lab = 'N %s: ' % name; S = lambda: pg.evaluate(STATE)
    try:
        pg.goto(SITE + '/page/' + name, wait_until='domcontentloaded'); pg.evaluate('() => { v.play().catch(() => {}); }')
        if not real_tap(pg) or pg.evaluate('() => v.readyState') != 0:
            return invalid(lab + 'Tipp vor dem Laden')
        opened = until(lambda: st(pg)['open'], 2); time.sleep(0.5); a = st(pg)
        check(lab + 'Player geht auf und bleibt offen', opened and a['open'] and not a['toast'], a)
        limited = name == 'warthlsno'
        ok = until(lambda: max(st(pg)['own'], st(pg)['vt']) > 1 and (st(pg)['direct'] or st(pg)['own'] > 1), 12); a = st(pg)
        mirror = pg.evaluate("() => !!document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vv')?.srcObject")
        check(lab + 'spielt danach mit Bedienung, nicht nur gespiegelt', ok and not mirror and a['direct'] == ('' if name in ('wartmp4', 'warthls') else 'begrenzt' if limited else 'voll'), (mirror, a))
        T = lambda: st(pg)['vt'] if st(pg)['direct'] else st(pg)['own']
        if not limited:
            show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / 120
            f.ev('touchStart', X(4), y)
            for i in range(1, 9):
                f.ev('touchMove', X(4 + 81 * i / 8), y); time.sleep(0.03)
            img = until(lambda: 'img' in st(pg)['prev']['cls'].split() and abs(st(pg)['prev']['t'] - 85) < 6, 6 if not st(pg)['direct'] else 0.5); s = st(pg)['prev']; f.ev('touchEnd')
            if st(pg)['direct']:   # der Server weist Kadri ab: nur die Zeit
                img = not img and 'timeonly' in s['cls'].split()
            check(lab + 'Vorschau beim ersten Ziehen und Sprung', img and until(lambda: 83 < T() < 95, 5), (s, T()))
        if not limited:   # ganz an den Anfang: Dort muss es genauso weiterlaufen (Lader darf nicht hängen)
            show_ctl(pg); x0, x1, y = bar_box(pg); n = len(LOG); f.ev('touchStart', x0 + (x1 - x0) * .7, y)
            for i in range(1, 9):
                f.ev('touchMove', x0 + (x1 - x0) * .7 * (1 - i / 8), y); time.sleep(0.03)
            f.ev('touchEnd'); ok = until(lambda: 0.5 < T() < 6, 6); time.sleep(1.5); own = [(e['leaf'], e['range']) for e in LOG[n:] if not e['native'] and e['range']]
            check(lab + 'zurück an den Anfang spielt weiter, kein Stück mehr als zweimal geladen', ok and T() < 9 and max([own.count(x) for x in own] or [0]) <= 2, (T(), own[:12]))
        show_ctl(pg); click(pg, 'Wiedergabe'); time.sleep(0.4); a = T(); time.sleep(0.6); b = T()
        check(lab + 'Pause wirkt', abs(a - b) < 0.05, (a, b))
        click(pg, 'Schließen'); time.sleep(0.8); check(lab + 'Schließen gibt das Video zurück', not st(pg)['open'] and not st(pg)['up'], st(pg))
    finally:
        pg.close()


COUNT = """() => { const k = document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vv'); window.kn = { v: [], k: [] };
 v.addEventListener('seeking', () => kn.v.push(+v.currentTime.toFixed(1))); k.addEventListener('seeking', () => kn.k.push(+k.currentTime.toFixed(1))); v.addEventListener('pause', () => kn.v.push('pause')); }"""


def scrub(ctx, name, how):   # S  Das Video läuft beim Ziehen weiter, gesprungen wird einmal beim Loslassen
    SINCE[0] = time.time(); pg = begin(ctx, name); f = Finger(ctx, pg); lab = 'S %s %s: ' % (name, how); early_ = name.startswith('slow'); S = lambda: pg.evaluate(STATE)
    mode = lambda: st(pg)['direct'] or ('spiegel' if name == 'capmse' else 'eigen')
    pic = lambda s: s['vt'] if s['direct'] or s['up'] or s['rs'] < 1 or name == 'capmse' else s['own']   # Stelle des sichtbaren Bildes
    try:
        if early_:
            time.sleep(0.4)
        else:
            until(lambda: name == 'capmse' or st(pg)['direct'] or st(pg)['rs'] > 2 and not st(pg)['up'], 25); time.sleep(2)
        show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / 120
        s0 = st(pg); pg.evaluate(COUNT); t0 = time.time(); a = pic(s0); seen = []
        f.ev('touchStart', X(4), y)
        for t in (20, 40, 60, 85):
            f.ev('touchMove', X(t), y); time.sleep(0.25); s = st(pg); seen.append((t, round(pic(s), 1), s['prev']['cls'], s['prev']['t']))
        rest = time.time() + (1.2 if name != 'slowmp4' else 6)   # (beim Laden: bis die eigene Kopie übernommen hat)
        while time.time() < rest:
            time.sleep(0.15); s = st(pg); seen.append((85, round(pic(s), 1), s['prev']['cls'], s['prev']['t']))
        b = pic(st(pg)); dt = time.time() - t0; n = pg.evaluate('() => JSON.parse(JSON.stringify(kn))')
        check(lab + 'Video läuft beim Ziehen weiter', dt * 0.75 - 0.4 < b - a < dt + 1.5 and max(x[1] for x in seen) < 30, dict(modus=mode(), von=a, bis=b, zeit=round(dt, 1), seen=seen[:6]))
        far = [x for x in n['v'] + n['k'] if x == 'pause' or x > 30]
        check(lab + 'kein Sprung zur Fingerstelle, keine Pause, solange der Finger liegt', not [x for x in far if x != 'pause' or not early_], n)   # (beim Übernehmen hält Kadri das Seitenbild an)
        last = seen[-1]; img = 'img' in last[2].split() and 'noimg' not in last[2].split()
        if name in ('plain', 'capmse', 'slowno'):   # hier kennt nur die Seite die Datei: ehrlich nur die Zeit, kein Bild von anderswo
            waits = early_ and 'stale' in last[2].split() and not st(pg)['direct']   # (Kadri versucht es noch: das letzte Bild steht abgedunkelt)
            check(lab + 'ohne lesbare Datei nur die Zeit, kein falsches Bild', (not img or waits) and pg.evaluate("() => document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vprev').classList.contains('on')"), last)
        else:
            check(lab + 'kleines Bild zeigt die Fingerstelle', img and abs(last[3] - 85) < 5.1 and color_ok(shown_rgb(pg), last[3]), (last, shown_rgb(pg)))
        if how == 'ab':   # Abbrechen: Finger weit nach oben
            for i in range(1, 8):
                f.ev('touchMove', X(85), y - 30 * i); time.sleep(0.03)
            c = pic(st(pg)); f.ev('touchEnd'); time.sleep(1); n = pg.evaluate('() => kn'); d = pic(st(pg))
            check(lab + 'Abbrechen: läuft unberührt weiter, kein Sprung', 0.5 < d - c < 2 and not [x for x in n['v'] + n['k'] if x != 'pause' and x > 30], (c, d, n)); return
        k = len(n['v']) + len(n['k']); f.ev('touchEnd')
        ok = until(lambda: 84 < pic(st(pg)) < 95, 8); time.sleep(1.2); n = pg.evaluate('() => kn'); jumps = [x for x in n['v'] + n['k'] if x != 'pause' and x > 30]
        check(lab + 'Loslassen: springt einmal und läuft weiter', ok and 85.3 < pic(st(pg)) < 97 and len(jumps) == 1, (pic(st(pg)), n))
    finally:
        pg.close()


def resting(ctx, name):   # R  Wischen übers Video, Finger ruht: das mitspringende Bild steht, danach läuft es weiter · Tempo · Schließen
    SINCE[0] = time.time(); pg = begin(ctx, name); f = Finger(ctx, pg); lab = 'R %s: ' % name; S = lambda: pg.evaluate(STATE)
    try:
        time.sleep(1.5 if name in ('plain', 'capmse') else 0.4)
        vw, vh = pg.evaluate('() => [innerWidth, innerHeight]'); f.ev('touchStart', vw * .15, vh * .3); s0 = S()['t']
        for i in range(1, 15):
            f.ev('touchMove', vw * (.15 + .05 * i), vh * .3); time.sleep(0.03)
        until(lambda: abs(S()['t'] - s0 - 63) < 3, 3); time.sleep(0.4); a = S(); time.sleep(0.6); b = S()
        check(lab + 'Bild steht unter dem ruhenden Finger', a['vp'] and abs(b['t'] - a['t']) < 0.05 and abs(a['t'] - s0 - 63) < 4, (s0, a, b))
        f.ev('touchEnd'); pos = lambda: max(S()['t'], st(pg)['own'] if name != 'capmse' else 0); p0 = pos()
        check(lab + 'läuft nach dem Loslassen von selbst weiter', until(lambda: pos() > max(p0, a['t']) + 0.8, 12) and pos() < a['t'] + 13, (p0, pos()))
        if name in ('plain', 'capmse'):   # langes Drücken: schneller; Schließen gibt der Seite ihr Tempo zurück
            time.sleep(0.5); f.ev('touchStart', vw * .5, vh * .25); time.sleep(0.8); fast = S()['vr']
            show_ctl(pg); pg.evaluate("() => document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vp button[aria-label=Schließen]').click()"); f.ev('touchEnd'); time.sleep(1); e = S()
            check(lab + 'Tempo wirkt und gilt nach dem Schließen nicht mehr auf der Seite', fast > 1 and e['vr'] == 1, (fast, e))
        else:
            pg.close(); SINCE[0] = time.time(); pg = begin(ctx, name); f = Finger(ctx, pg); time.sleep(0.3)
            r0 = st(pg)['rs']; f.ev('touchStart', vw * .5, vh * .25); time.sleep(0.8); fast = S(); r1 = st(pg)['rs']; f.ev('touchEnd'); time.sleep(0.2)
            check(lab + 'langes Drücken wirkt auch beim Laden', r1 == 0 and fast['vr'] > 1 and S()['vr'] == 1, (r0, r1, fast, S()))
    finally:
        pg.close()


KNOB = "() => +document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vp input[type=range]').value / 1000"


def thumbs(ctx, name):
    pg = begin(ctx, name); f = Finger(ctx, pg)
    try:
        direct = name == 'mp3ton'
        until(lambda: (st(pg)['direct'] if direct else st(pg)['rs'] > 2 and not st(pg)['up']), 25); time.sleep(1.5)
        show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / 120
        if name == 'mp4':   # kurzer Tipp in den geladenen Teil: höchstens das Raster im Hintergrund (ein Bild nach dem anderen, wenige KB)
            k = len(LOG); f.tap(X(6), y); time.sleep(1); tiny = [(round(e['t'] - LOG[k]['t'], 2), int(e['range'][6:].split('-')[1]) - int(e['range'][6:].split('-')[0]) + 1) for e in LOG[k:] if e['name'] == name and not e['native'] and e['range'][-1:].isdigit()]
            check('V mp4: ein Tipp auf die Leiste belegt die Leitung nicht mit Vorschaubildern', sum(n for _, n in tiny if n < 4000) < 100000, tiny[:12]); show_ctl(pg)
        n0 = len(LOG); f.ev('touchStart', X(4), y); res = []
        for t in (25, 65, 105, 45):
            f.ev('touchMove', X(t), y); t0 = time.time()
            if direct:
                ok = until(lambda: abs(st(pg)['prev']['t'] - t) < 5.1 and 'noimg' not in st(pg)['prev']['cls'], 4); time.sleep(0.15); ok = ok and color_ok(shown_rgb(pg), st(pg)['prev']['t'])
            else:
                ok = until(lambda: 'noimg' not in st(pg)['prev']['cls'] and st(pg)['prev']['rgb'] and color_ok(st(pg)['prev']['rgb'], st(pg)['prev']['t']) and abs(st(pg)['prev']['t'] - t) < 5.1, 4)
            s = st(pg); res.append((t, ok, int((time.time() - t0) * 1000), s['prev']))
        if os.environ.get('TOUCH_SHOT'):
            pg.screenshot(path=os.environ['TOUCH_SHOT'])
        pos = lambda: st(pg)['vt' if direct else 'own']; main = pos(); f.ev('touchEnd')
        reqs = [e for e in LOG[n0:] if e['name'] == name and not e['native']]
        size = sum(int(e['range'][6:].split('-')[1]) - int(e['range'][6:].split('-')[0]) + 1 for e in reqs if e['range'])
        print('MESSUNG %s: %s, Abrufe %d, %d KB' % (name, [(r[0], r[2]) for r in res], len(reqs), size // 1024))
        check('V %s: richtiges Bild an jeder nie gesehenen Stelle' % name, all(r[1] for r in res), res)
        check('V %s: der Film selbst springt beim Ziehen nicht' % name, main < 40, main)
        check('V %s: nach dem Loslassen spielt der Film an der neuen Stelle' % name, until(lambda: 46 < pos() < 60, 8), pos())
        check('V %s: keine Cookies' % name, not any(e['cookie'] for e in reqs))
    finally:
        pg.close()


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    ctx, WORKER[0], _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN))])
    for n in ('plain', 'poster', 'clip', 'cliplate', 'source', 'shadow', 'redir', 'redirtail', 'redirposter', 'hlsno', 'fakeno', 'redirhls', 'redirbyte', 'byteno'):
        if not ONLY or n in ONLY:
            limit(ctx, n)
    if not ONLY or 'taps' in ONLY:
        taps(ctx)
    for n in TROUBLE:
        if not ONLY or n in ONLY:
            for page in ('plain', 'taps'):
                trouble(ctx, n, page)
    for n, a in (('slowmp4', 'tipp'), ('slowmp4', 'zug'), ('slowmp4', 'halten'), ('slowmp4', 'vor'), ('slowmp4', 'pause'), ('slowmp4', 'wisch'), ('slowmp4', 'zu'), ('slowhls', 'zug'), ('slowhls', 'halten'), ('slowhls', 'zu'), ('slowno', 'zug'), ('slowno', 'halten')):
        if not ONLY or n in ONLY or n + a in ONLY:
            early(ctx, n, a)
    for n in ('mp4', 'frag', 'webm', 'hls', 'slowmp4', 'slowhls', 'redirok', 'mp3ton'):
        if not ONLY or 'E' + n in ONLY:
            firstview(ctx, n)
    for n, hold in (('mp4', 0), ('hls', 0), ('slowmp4', 0), ('slowmp4', 1), ('slowno', 0), ('plain', 0), ('slowbyte', 0), ('capmse', 0)):
        if not ONLY or 'G' + n + str(hold) in ONLY:
            swipe(ctx, n, hold)
    for n in ('wartmp4', 'wartno', 'warthls', 'warthlsno', 'wartsource'):
        if not ONLY or 'N' + n in ONLY:
            waiting(ctx, n)
    for n in ('slowmp4', 'slowno', 'plain', 'capmse'):
        if not ONLY or 'R' + n in ONLY:
            resting(ctx, n)
    for n, how in (('mp4', 'los'), ('mp4', 'ab'), ('hls', 'los'), ('slowmp4', 'los'), ('slowhls', 'los'), ('slowno', 'los'), ('plain', 'los'), ('plain', 'ab'), ('mp3ton', 'los'), ('capmse', 'los'), ('capmse', 'ab')):
        if not ONLY or 'S' + n in ONLY or 'S' + n + how in ONLY:
            scrub(ctx, n, how)
    for n in ('lenmp4', 'lenhls', 'lenlive', 'lenmse', 'lenmselive'):
        if not ONLY or n in ONLY:
            length(ctx, n)
    for n in ('mp4', 'frag', 'webm', 'hls', 'redirok', 'redirtailok', 'mp3ton'):
        if not ONLY or n in ONLY:
            thumbs(ctx, n)
    ctx.close()
done()
