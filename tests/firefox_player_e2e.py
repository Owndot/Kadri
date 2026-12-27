"""Kadri im echten Firefox (Selenium + geckodriver): Player, Vorschau, Speichern, Kadri Helper und was dabei wirklich über die Leitung geht.

  spielen <mp4|frag|webm|hls|dash>     öffnen, läuft weiter, Ladeanzeige, springen, Vorschaubild, Speichern-Menü
  sendet <mp4|webm|hls> <fremd|um|privat>   Medienserver ohne CORS-Freigabe (hls: mit); um: Umleitung auf einen anderen Server;
                                       privat: Umleitung ins eigene Netz. Keine Cookies, keine Kennung, keine Erweiterungsadresse nach außen
  speichern <gut|nein|gleich>          Download-Manager; Server weist die Navigation ab → Kadri speichert in der Seite; eigene Herkunft mit Anmeldung
  helfer <mp4|hls|dash>                Testpaket gegen den echten ChannelServer: koppeln, Helligkeit, Lautstärke, Download, Angriffe
  Zusatz „handy“: Touch und Kennung von Firefox für Android (Vorschau dort ohne Bildkopie). Das ist kein Gerätetest.
  Zusatz „gross“ (mp4): derselbe Ablauf mit einem 1440p-Film – Kadri zeigt dann das Video der Seite selbst (src/170 pageFirst).

Vorher: node tools/build.js --test --test-firefox --firefox-helfer. Läuft in einem eigenen Netz (unshare -rn, lo aktiv), weil der Test
eigene Adressen (198.18.0.1–3) belegt. FIREFOX_BIN, HELPER_HOST_DIR (helfer), DASHJS (dist/dash.all.min.js, nur dash), BILDER=<ordner>."""
import fcntl, http.server, io, os, queue, shutil, socket, struct, subprocess, sys, tempfile, threading, time

ARGS = [a for a in sys.argv[1:] if a not in ('handy', 'gross')]
PHONE, BIG = 'handy' in sys.argv, 'gross' in sys.argv
CASE, KIND, WHAT = (ARGS + ['spielen', 'mp4', 'fremd'][len(ARGS):])[:3]
MEDIA = 'mp4' if CASE == 'speichern' or KIND == 'dash' else KIND
if CASE == 'speichern':
    WHAT = KIND if len(ARGS) > 1 else 'gut'
sys.argv = [sys.argv[0], 'anzeige', MEDIA]
from common import HERE, check, done, online   # noqa: E402
import test_buffer_ext as film   # noqa: E402  (Film, Server mit Bereichsabrufen)
from selenium import webdriver   # noqa: E402
from selenium.webdriver.common.actions.action_builder import ActionBuilder   # noqa: E402
from selenium.webdriver.common.actions.pointer_input import PointerInput   # noqa: E402
from selenium.webdriver.firefox.options import Options   # noqa: E402

ROOT, DIST, OUT = os.path.join(HERE, '..'), os.path.join(HERE, '..', 'dist'), os.environ.get('BILDER', '')
A, B, C, PORT = '198.18.0.1', '198.18.0.2', '198.18.0.3', film.PORT
at = lambda host, path='': 'http://%s:%d%s' % (host, PORT, path)
SITE = at('127.0.0.1') if CASE == 'helfer' else at(A)   # (der Prüfhelfer lädt nur von 127.0.0.1)
FILE = 'gross-1440.mp4' if BIG else film.FILES[MEDIA]


def big():   # 1440p, 40 s, kleine Bitrate
    out = film.TMP / 'gross-1440.mp4'; p = str(out) + '.%d.mp4' % os.getpid()
    if not out.exists():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=2560x1440:r=25:d=40', '-f', 'lavfi', '-i', 'sine=f=300:d=40', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-level', '5.1',
                        '-g', '50', '-b:v', '3M', '-maxrate', '3M', '-bufsize', '3M', '-c:a', 'aac', '-movflags', '+faststart', p], check=True)
        os.replace(p, out)
    return str(out)


CORS = CASE in ('spielen', 'helfer') or MEDIA == 'hls'
REQ, PAGE, NO_NAV = [], [''], CASE == 'speichern' and WHAT == 'nein'
ADDON = [None]   # (tests/firefox_lupe_e2e.py: eigene Ausgabe mit nachgestelltem Verhalten von Android)


class Srv(film.Srv):
    def send_header(self, k, v):
        if CORS or not k.lower().startswith('access-control'):
            super().send_header(k, v)

    def do_GET(self):
        p = self.path.split('?')[0]
        REQ.append(dict(at=self.connection.getsockname()[0], path=p, **{k.lower(): v for k, v in self.headers.items()}))
        if p == '/seite':
            return self.out(200, PAGE[0].encode(), 'text/html; charset=utf-8')
        if p == '/keks':
            return self.out(200, b'<title>k</title>', 'text/html', [('Set-Cookie', 'sitz=geheim; Path=/')])
        if p.startswith('/r/'):   # /r/<adresse>/<pfad>: Umleitung
            host, _, rest = p[3:].partition('/')
            return self.out(302, b'', 'text/plain', [('Location', at(host, '/' + rest))])
        if p in ('/hls.js', '/dash.js'):
            return self.out(200, open(os.path.join(DIST, 'chrome', 'hls.min.js') if p == '/hls.js' else os.environ['DASHJS'], 'rb').read(), 'text/javascript')
        if p.startswith('/m/d/'):
            body, r = open(os.path.join(HERE, 'web', 'public', 's3d-dash', os.path.basename(p)), 'rb').read(), self.headers.get('Range', '')
            if r:
                a, _, z = r[6:].partition('-')
                a, z = int(a), min(int(z) if z else len(body) - 1, len(body) - 1)
                return self.out(206, body[a:z + 1], 'video/mp4', [('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body))), ('Accept-Ranges', 'bytes')])
            return self.out(200, body, 'application/dash+xml' if p.endswith('.mpd') else 'video/mp4')
        if NO_NAV and p.startswith('/m/') and 'text/html' in self.headers.get('Accept', ''):
            return self.out(403, b'nein', 'text/html')
        return super().do_GET()


def page(src):
    tag = '<video id=v %s autoplay playsinline %s style="width:360px;height:202px"></video>'
    if KIND == 'dash':
        video = tag % ('', 'loop') + '<script src=/dash.js></script><script>const p=dashjs.MediaPlayer().create();p.initialize(v,"%s",true)</script>' % src
    elif MEDIA == 'hls':
        video = tag % ('', '') + '<script src=/hls.js></script><script>const h=new Hls();h.loadSource("%s");h.attachMedia(v)</script>' % src
    else:
        video = tag % ('src="%s"' % src, '')
    return '<!doctype html><meta name=viewport content="width=device-width"><title>Mein Film</title><body style="margin:0"><div style="height:50px"></div>' + video


def net():   # zwei Server im „Internet“ und ein dritter, nur im abgeschotteten Prüfnetz
    for i, ip in enumerate((A, B, C)):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        fcntl.ioctl(s, 0x8916, struct.pack('16sHH4s8x', b'lo:%d' % (i + 1), socket.AF_INET, 0, socket.inet_aton(ip)))


UUID = '6f1d2c3b-4a59-4e68-8b77-9c0d1e2f3a4b'
R = "document.querySelector('[data-kadri-test]').shadowRoot"
OPEN = "(()=>{const h=document.querySelector('[data-kadri-test]'),w=h&&h.shadowRoot.querySelector('.vp');return !!w&&getComputedStyle(w).display!=='none'})()"
BUTTON = ("(()=>{const h=document.querySelector('[data-kadri-test]'),b=h&&h.shadowRoot.querySelector(\"button[aria-label='Im Videoplayer öffnen']\");if(!b)return null;"
          "const q=b.getBoundingClientRect();return q.width>5&&getComputedStyle(b).visibility!=='hidden'?[q.left+q.width/2,q.top+q.height/2]:null})()")
STATE = ("const r=%s,w=r.querySelector('.vp'),k=r.querySelector('.vv'),m=!!k.srcObject||/direct|orig/.test(w.className);"
         "return {klasse:w.className,ctl:w.dataset.ctl||'',src:(k.currentSrc||'').slice(0,5),t:m?v.currentTime:k.currentTime,w:(/direct/.test(w.className)?v:k).videoWidth,zahl:r.querySelector('.vload').textContent}" % R)
PICS = ("const r=%s,o=[];for(const e of r.querySelectorAll('canvas,img,video.vpv')){const q=e.getBoundingClientRect(),c=getComputedStyle(e);if(q.width<60||q.width>innerWidth*.95||c.visibility==='hidden'||!(+c.opacity>0))continue;"
        "try{const k=document.createElement('canvas');k.width=k.height=8;const x=k.getContext('2d');x.drawImage(e,0,0,8,8);o.push([...x.getImageData(4,4,1,1).data].slice(0,3))}catch(z){}}return o" % R)


class Fox:
    def __init__(self, down):
        o = Options(); o.add_argument('-headless')
        if os.environ.get('FIREFOX_BIN'):
            o.binary_location = os.environ['FIREFOX_BIN']
        prefs = {'network.proxy.type': 0, 'media.autoplay.default': 0, 'media.autoplay.blocking_policy': 0, 'intl.accept_languages': 'de', 'dom.security.https_first': False, 'dom.securecontext.allowlist': A,
                 'browser.download.folderList': 2, 'browser.download.dir': down, 'browser.download.useDownloadDir': True, 'browser.download.always_ask_before_handling_new_types': False,
                 'extensions.webextensions.uuids': '{"kadri-firefox-test@owndot":"%s"}' % UUID, 'app.normandy.enabled': False, 'network.captive-portal-service.enabled': False, 'network.connectivity-service.enabled': False}
        if CASE == 'helfer' or WHAT == 'privat':   # Firefox fragt sonst selbst nach dem Zugriff aufs eigene Netz – hier soll Kadris eigener Schutz stehen
            prefs.update({'network.lna.enabled': False, 'network.lna.blocking': False})
        if PHONE:
            prefs.update({'general.useragent.override': 'Mozilla/5.0 (Android 16; Mobile; rv:162.0) Gecko/162.0 Firefox/162.0', 'dom.w3c_touch_events.enabled': 1, 'dom.maxtouchpoints.testing.value': 5})
        for k, v in prefs.items():
            o.set_preference(k, v)
        if CASE == 'helfer':
            os.environ['MOZ_REMOTE_ALLOW_SYSTEM_ACCESS'] = '1'   # (nur so darf Selenium die Seiten der Erweiterung öffnen)
        self.d = webdriver.Firefox(options=o); self.d.set_script_timeout(20); self.d.set_window_size(500, 950)
        self.d.install_addon(os.path.abspath(ADDON[0] or os.path.join(DIST, 'test-firefox-helfer' if CASE == 'helfer' else 'test-firefox')), temporary=True)

    def js(self, code, *a):
        return self.d.execute_script(code, *a)

    def wait(self, code, t=15):
        end = time.time() + t
        while time.time() < end:
            try:
                r = self.js('return (%s)' % code)
                if r:
                    return r
            except Exception:
                pass
            time.sleep(.2)
        return None

    def drag(self, points, up=True, pause=.02):
        p = PointerInput('touch' if PHONE else 'mouse', 'f'); b = ActionBuilder(self.d, mouse=p, duration=60); a = b.pointer_action
        a.move_to_location(*map(int, points[0])); a.pointer_down(); a.pause(.06)
        for q in points[1:]:
            a.move_to_location(*map(int, q)); a.pause(pause)
        if up:
            a.pointer_up()
        b.perform(); return p

    def tap(self, x, y):
        self.drag([(x, y)])

    def shot(self, name):
        if OUT:
            os.makedirs(OUT, exist_ok=True); self.d.save_screenshot(os.path.join(OUT, 'firefox-%s-%s%s.png' % ('-'.join(ARGS + ['gross'] * BIG), name, '-handy' if PHONE else '')))

    def seen(self):   # Vorschaubild vom Bildschirm gelesen (fremder Film der Seite: die Zeichenfläche gibt nichts heraus)
        from PIL import Image
        q = self.js("const e=[...%s.querySelectorAll('canvas,img')].find(e=>{const q=e.getBoundingClientRect(),c=getComputedStyle(e);return q.width>60&&q.width<innerWidth*.5&&c.visibility!=='hidden'&&+c.opacity>0});if(!e)return null;const b=e.getBoundingClientRect();return [b.left+b.width*.4,b.top+b.height*.4]" % R)
        return [list(Image.open(io.BytesIO(self.d.get_screenshot_as_png())).convert('RGB').getpixel(tuple(map(int, q))))] if q else []

    def open(self):
        self.d.get(SITE + '/seite'); self.wait('v.currentTime > 1 && !v.paused', 15)
        q = self.wait(BUTTON, 15); check('Kadris Knopf erscheint', q)
        if not q:
            self.d.quit(); done(); sys.exit()
        time.sleep(1); q = self.js('return ' + BUTTON) or q; self.tap(*q); check('Player öffnet', self.wait(OPEN, 8)); time.sleep(4)
        self.w, self.h = self.js('return [innerWidth,innerHeight]')

    def controls(self):
        has = lambda: self.js("return %s.querySelector('.vp').classList.contains('ctl')" % R)
        end = time.time() + 9
        while has() and time.time() < end:
            time.sleep(.1)
        for _ in range(4):
            self.tap(self.w / 2, self.h * .25); time.sleep(.6)
            if has():
                return

    def button(self, text, label=False, t=6):
        return self.wait("(()=>{const b=[...%s.querySelectorAll('button')].filter(b=>b.getBoundingClientRect().height>0).find(b=>/%s/.test(%s));if(!b)return null;const q=b.getBoundingClientRect();return [q.left+q.width/2,q.top+q.height/2]})()"
                         % (R, text, "b.getAttribute('aria-label')||''" if label else 'b.textContent.trim()'), t)

    def save_menu(self):
        self.controls(); q = self.button('^Herunterladen', True); self.tap(*q); time.sleep(1.5); self.shot('menue')


def play(f):
    PAGE[0] = page(at(B, '/m/' + ('d/manifest.mpd' if KIND == 'dash' else FILE))); f.open()
    a = f.js(STATE); time.sleep(3); b = f.js(STATE); check('läuft im Player weiter', b['t'] > a['t'] + 2 and b['w'] > 0, (a['t'], b))
    f.controls(); f.shot('player'); c = f.js(STATE); check('Ladeanzeige', c['zahl'].startswith(('Geladen bis', 'Bis zum')), c['zahl'])
    f.controls(); x, y, w = f.js("const q=%s.querySelector('.vbar').getBoundingClientRect();return [q.left,q.top+q.height/2,q.width]" % R)
    p = f.drag([(x + w * n, y) for n in (.1, .2, .3, .4, .5)], up=False, pause=.2); time.sleep(3); pics = f.js(PICS) or f.seen(); f.shot('vorschau')
    b = ActionBuilder(f.d, mouse=p); b.pointer_action.pointer_up(); b.perform(); time.sleep(3)
    dur = 20 if KIND == 'dash' else 40 if BIG else 300; t = f.js(STATE)['t']; time.sleep(2)
    check('Ziehen auf der Leiste springt und spielt weiter', dur * .4 < t < dur * .85 and f.js(STATE)['t'] > t + 1, t)
    check('Vorschaubild beim Ziehen', any(sum(c) > 60 for c in pics), pics)   # (DASH auf dem Handy: mit dem Beleg über Adressen, Länge und Stückgrenzen; ausführlich in firefox_lupe_e2e.py)
    if KIND == 'hls':    # Einen HLS-Stream speichert nur Kadri Helper (Fall „helfer hls“): ohne App kein Knopf (src/180, wie in Chrome)
        f.controls(); check('Speichern ohne App: kein Knopf', not f.button('^Herunterladen', True, 2) and f.button('^Mehr', True)); return
    f.save_menu()
    if KIND == 'dash':   # DASH ebenso (Fall „helfer dash“): der Knopf ist da, ohne App kommt ein Hinweis
        check('Speichern ohne App: Hinweis statt Menü', 'Datei zum Herunterladen' in str(f.js("const t=%s.querySelector('.toast');return t&&t.textContent" % R)))
    else:
        check('Speichern-Menü', f.button('^(Herunterladen|Im Browser)'))


def sends(f):
    src = {'fremd': at(B, '/m/' + FILE), 'um': at(B, '/r/%s/m/%s' % (C, FILE)), 'privat': at(B, '/r/127.0.0.1/m/' + FILE)}[WHAT]
    PAGE[0] = page(src)
    for h in (A, B, C, '127.0.0.1'):
        f.d.get(at(h, '/keks'))
    REQ.clear(); f.open(); time.sleep(3); a = f.js(STATE)
    if WHAT != 'privat':
        check('Kadri zeigt das Video der Seite' if BIG else 'eigener Player läuft', (' direct' in a['klasse'] if BIG else a['src'] == 'blob:') and a['t'] > 2 and a['w'] > 0, a)
    own = [r for r in REQ if r.get('sec-fetch-dest') not in ('video', 'audio', 'document') and r['path'].startswith(('/m/', '/r/'))]
    check('keine Cookies von Kadri an den Medienserver', own and not any('cookie' in r for r in own), len(own))
    check('Kennung der Bindung verlässt den Browser nie', not any('x-kadri-bind' in r for r in REQ))
    check('keine Erweiterungsadresse in irgendeiner Kopfzeile', not any('moz-extension' in str(x) for r in REQ for x in r.values()))
    check('Referer höchstens die Herkunft der Seite', all(r.get('referer') in (None, SITE + '/') for r in own), sorted({str(r.get('referer')) for r in own}))
    if WHAT == 'um' and MEDIA != 'hls':
        check('nach der Umleitung auf einen anderen Server kein Referer', any(r['at'] == C and 'referer' not in r for r in own))
    if WHAT == 'privat':
        check('Kadris Hintergrund erreicht das eigene Netz nie', not any(r['at'] == '127.0.0.1' and r['path'].startswith('/m/') and r.get('sec-fetch-dest') != 'video' and 'origin' not in r for r in REQ))


def saves(f, down):
    PAGE[0] = page(at(A if WHAT == 'gleich' else B, '/m/' + FILE))
    for h in (A, B):
        f.d.get(at(h, '/keks'))
    f.open(); REQ.clear(); f.save_menu()
    if WHAT == 'gleich':
        f.tap(*f.button('^Mehr')); time.sleep(1); q = f.button('^Mit deiner Anmeldung speichern'); check('Eintrag mit Anmeldung', q)
    else:
        q = f.button('^(Herunterladen|Im Browser)')
    f.tap(*q); end, new = time.time() + 25, []
    while time.time() < end:
        new = os.listdir(down)
        if new and not any(x.endswith('.part') for x in new) and all(os.path.getsize(os.path.join(down, x)) for x in new):
            break
        time.sleep(.2)
    time.sleep(.5); want = (film.TMP / FILE).read_bytes()
    check('Datei vollständig im Download-Ordner', len(new) == 1 and open(os.path.join(down, new[0]), 'rb').read() == want, new)
    check('Seite und Player stehen noch', f.js('return location.pathname') == '/seite' and f.wait(OPEN, 2))
    own = [r for r in REQ if r['path'].startswith('/m/')]
    check('eigene Herkunft: mit der Anmeldung der Seite' if WHAT == 'gleich' else 'fremder Server: kein Cookie', any('cookie' in r for r in own) == (WHAT == 'gleich'))
    check('keine Kennung und keine Erweiterungsadresse nach außen', not any('x-kadri-bind' in r or 'moz-extension' in str(r) for r in own))


class Helper:
    """Der echte ChannelServer der App (Desktop-Prüfstand, nur das Gerät ist nachgebildet)."""
    def __init__(self):
        d = os.environ['HELPER_HOST_DIR']; self.state = tempfile.mkdtemp(); self.q = queue.Queue()
        self.p = subprocess.Popen(['java', '-Djava.library.path=' + d + '/lib', '-cp', d + '/classes', 'de.evp.helfer.ChannelHarness', self.state], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ, LC_ALL='C.UTF-8'))
        threading.Thread(target=lambda: [self.q.put(x.strip()) for x in self.p.stdout if x.strip() and not x.startswith('EVENT')], daemon=True).start()
        self.first = self.q.get(timeout=20)

    def cmd(self, c):
        self.p.stdin.write(c + '\n'); self.p.stdin.flush(); return self.q.get(timeout=20)

    def device(self):
        return dict(x.split('=') for x in self.cmd('device').split()[1:])

    def close(self):
        self.p.kill(); self.p.wait(); shutil.rmtree(self.state, ignore_errors=True)


ATTACK = """const cb=arguments[1],o=Object.assign({id:'a'+Math.random(),anonymous:true},arguments[0]);const f=e=>{const r=e.data&&e.data.kadriTestRes;if(r&&r.id===o.id){removeEventListener('message',f);cb(r)}};
addEventListener('message',f);postMessage({kadriTestXhr:o},'*');setTimeout(()=>cb(null),8000)"""


def helper(f):
    h, ext = Helper(), 'moz-extension://%s/' % UUID; text = lambda i: f.js('return document.getElementById(arguments[0]).textContent', i)
    try:
        check('Prüfhelfer bereit', h.first.startswith('READY') and h.cmd('downloads %d' % PORT) == 'DOWNLOADS on' and (KIND == 'mp4' or h.cmd('hls on') + h.cmd('dash on') == 'HLS onDASH on'))
        f.d.get(ext + 'options.html'); f.wait("document.getElementById('pairState').textContent.length>3"); check('zuerst nicht gekoppelt', text('pairState') == 'Nicht gekoppelt', text('pairState'))

        def pair(code):
            f.js("document.getElementById('pairMsg').textContent='';document.getElementById('pairCode').value=arguments[0];document.getElementById('pairBtn').click()", code)
            f.wait("!['','Koppelt …'].includes(document.getElementById('pairMsg').textContent)"); time.sleep(.6); return text('pairMsg')
        code = h.cmd('open').split()[1]; r = pair(('0' if code[0] == '9' else str(int(code[0]) + 1)) + code[1:]); check('falscher Code: keine Kopplung', r != 'Verbunden' and text('pairState') == 'Nicht gekoppelt', r)
        r = pair(h.cmd('open').split()[1]); check('richtiger Code: gekoppelt, von der App bestätigt', r == 'Verbunden' and text('pairState').startswith('Gekoppelt') and h.cmd('list').endswith(':confirmed'), r); f.shot('koppeln')
        f.d.get(ext + 'popup.html'); time.sleep(2); check('Menü: verbunden', text('helper').strip() == 'Kadri Helper: verbunden', text('helper'))
        PAGE[0] = page('/m/' + ('d/manifest.mpd' if KIND == 'dash' else FILE)); f.d.get(SITE + '/keks'); f.open(); g = h.device(); check('Player meldet sich bei der App', int(g['beats']) > 0, g)
        if PHONE:
            for name, x, to, ok in (('links: Helligkeit', .12, .3, lambda a, b: a['bright'] != b['bright'] and b['overriding'] == 'true'), ('rechts: Lautstärke', .88, .4, lambda a, b: int(b['vols']) > int(a['vols']))):
                a = h.device(); f.drag([(f.w * x, f.h * (.65 + (to - .65) * i / 12)) for i in range(13)]); time.sleep(1.2); b = h.device(); check('Wischen ' + name + ' kommt am Gerät an', ok(a, b), (a, b))
        REQ.clear(); f.save_menu(); f.tap(*f.button('^Herunterladen')); files, end, steps = '', time.time() + 40, ['^\\d+p', '^Ja, speichern'] if KIND != 'mp4' else []
        while time.time() < end:
            files = h.cmd('dl-files')
            if len(files.split(' ')) > 1:
                break
            q = steps and f.button(steps[0], t=.4)
            if q:
                steps.pop(0); f.shot('wahl%d' % len(steps)); f.tap(*q)
            time.sleep(.3)
        check('Download über Kadri Helper liegt in der Ablage der App', len(files.split(' ')) > 1, files); app = [r for r in REQ if '/m/' in r['path'] and 'sec-fetch-dest' not in r and 'sec-fetch-mode' not in r]
        check('die App lädt selbst und ohne Cookies', app and not any('cookie' in r or 'authorization' in r for r in app), len(app))
        f.d.get(at(A, '/seite')); f.wait("document.querySelector('[data-kadri-test]')"); time.sleep(1)
        for u, m in (('http://127.0.0.1:47899/p1/ch/hs', 'POST'), ('http://127.0.0.1:47899/p1/ch/hs', 'GET'), ('http://127.0.0.1:47811/ping', 'GET'), (at(B, '/r/127.0.0.1/p1/ch/hs'), 'GET')):
            r = f.d.execute_async_script(ATTACK, {'url': u, 'method': m}); check('Webseite kommt über Kadri nicht ins eigene Netz: %s %s' % (m, u[7:]), r and 'error' in r and 'status' not in r, r)
        f.d.get(ext + 'options.html'); time.sleep(1); f.js("window.confirm=()=>true;document.getElementById('forgetBtn').click()"); time.sleep(1); check('Kopplung entfernen', text('pairState') == 'Nicht gekoppelt', text('pairState'))
    finally:
        h.close()


def main():
    net(); film.make(); BIG and big(); film.RATE = 30e6; keep = online()   # noqa: F841  (offen lassen)
    srv = http.server.ThreadingHTTPServer(('0.0.0.0', PORT), Srv); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
    down = tempfile.mkdtemp(); f = Fox(down)
    try:
        if CASE == 'speichern':
            saves(f, down)
        else:
            {'spielen': play, 'sendet': sends, 'helfer': helper}[CASE](f)
    finally:
        try:
            f.d.quit()
        finally:
            shutil.rmtree(down, ignore_errors=True)
    done()


if __name__ == '__main__':
    main()
