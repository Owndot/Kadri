# Gemeinsames für die Tests der Erweiterung: Webserver mit den Testseiten, Zähler für den alten Helfer-Port, echter Kanal-Helfer,
# Chromium mit geladener Erweiterung (dist/test – wie dist/chrome, nur mit offenem Shadow-DOM).
import http.server, threading, functools, json, os, re, sys, tempfile, time, urllib.parse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, 'web')
EXT = os.environ.get('KADRI_EXT') or os.path.join(HERE, '..', 'dist', 'test')
PORT = 8790
B = 'http://127.0.0.1:%d/' % PORT
R = 'document.querySelector("[data-kadri-test]").shadowRoot'   # Oberfläche des Players (nur im Test-Bau offen)

results = []
SECRET_HITS = []   # Anfragen an /secret (darf Kadri über eine Weiterleitung nie erreichen)
HEADER_BARRIERS = {}  # tag -> Event, explicit server-side header release
HDR_HITS = []      # Anfragen an /hdr?tag=…: welche Header kamen tatsächlich beim Server an (Host, Cookie, Authorization)
def check(name, ok, info=''):
    results.append(bool(ok))
    print(('OK   ' if ok else 'FAIL ') + name + ('  – ' + str(info) if info != '' else ''), flush=True)
# P0-B (Re-Audit, INVALID-Status): ein Fall, dessen Voraussetzung oder notwendige Positivkontrolle nicht erreicht wurde, ist
# weder bestanden noch durchgefallen. Er wird getrennt gezählt (nicht im Nenner von PASS/FAIL) und macht den Lauf ungültig
# (Exitcode 2, wenn nichts durchgefallen ist). Nicht ausgeführte Fälle (Abschnitt übersprungen) ebenso getrennt.
INVALID = []
NOT_RUN = []
def invalid(name, info=''):
    INVALID.append(name)
    print('INVALID ' + name + ('  – ' + str(info) if info != '' else ''), flush=True)
def not_run(name, info=''):
    NOT_RUN.append(name)
    print('NICHT AUSGEFÜHRT ' + name + ('  – ' + str(info) if info != '' else ''), flush=True)
def guarded(name, ok, precondition, info='', why=''):
    """check() nur, wenn die Voraussetzung bzw. notwendige Positivkontrolle erfüllt ist – sonst INVALID (nie PASS)."""
    if not precondition:
        invalid(name, why or info)
        return None
    check(name, ok, info)
    return bool(ok)
def online():
    """Im abgeschotteten Prüfnetz (nur lo) meldet der Browser „offline“, und dann wartet Kadri absichtlich viel länger. Ein Netzgerät ohne
    Gegenstelle genügt für „online“; außerhalb eines eigenen Netzes fehlt das Recht dazu – dort ist es auch nicht nötig."""
    import fcntl, socket, struct
    try:
        f = os.open('/dev/net/tun', os.O_RDWR); fcntl.ioctl(f, 0x400454ca, struct.pack('16sH', b'kadri0', 0x1002)); s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        fcntl.ioctl(s, 0x8916, struct.pack('16sHH4s8x', b'kadri0', socket.AF_INET, 0, socket.inet_aton('10.9.9.1')))
        fcntl.ioctl(s, 0x8914, struct.pack('16sH', b'kadri0', 0x1043)); return f
    except OSError:
        return None
def done():
    _RUN['done'] = True
    print('ERGEBNIS: %d von %d' % (sum(results), len(results)), flush=True)
    if INVALID or NOT_RUN:
        print('STATUS: PASS %d, FAIL %d, INVALID %d, NICHT AUSGEFÜHRT %d' % (sum(results), len(results) - sum(results), len(INVALID), len(NOT_RUN)), flush=True)
def exit_code():
    """0 nur, wenn alles bestanden und nichts ungültig ist; 1 bei FAIL; 2 bei ungültigem Lauf ohne FAIL."""
    if not all(results): return 1
    if INVALID or NOT_RUN or not results: return 2
    return 0
# P0-B NO-GO F-T-2: verlässlicher Exitcode für JEDES Prüfprogramm, das common verwendet – zentral beim Prozessende, nicht
# durch ein sys.exit() in jeder Datei. Vertrag: 0 nur bei PASS (done() erreicht, mindestens ein Check, kein FAIL, nichts
# ungültig oder nicht ausgeführt); 1 bei FAIL oder Absturz (nicht abgefangene Ausnahme, auch nach done()); 2 bei INVALID bzw.
# nicht ausgeführten Pflichtfällen oder ohne einen einzigen Check; 3, wenn done() nie erreicht wurde (vorzeitiges Ende, auch
# über ein frühes sys.exit(0)) oder im reinen Messmodus. Der Vertrag macht einen Exitcode nur strenger, nie lockerer: ein
# expliziter Exitcode ≠ 0 des Programms bleibt; ein expliziter Exitcode 0 trotz FAIL/INVALID/fehlendem Abschluss wird ersetzt.
# Ein Abbruch von außen (SIGTERM/SIGKILL, z. B. timeout) endet ohnehin ≠ 0.
import atexit
_RUN = {'done': False, 'exc': False, 'measure': ''}
_prev_excepthook = sys.excepthook
def _excepthook(t, v, tb):
    _RUN['exc'] = True
    _prev_excepthook(t, v, tb)
sys.excepthook = _excepthook
# H3 (N-T-1): eine nicht abgefangene Ausnahme in einem Thread des Prüfprogramms ist ebenfalls ein Absturz (Exitcode 1), auch
# nach done(). (Ausnahmen in Handlern von http.server laufen über socketserver.handle_error, nicht hierüber.) Nicht abfangbar
# bleibt nur os._exit – dagegen prüft exit_contract_check.py statisch, dass kein Prüfprogramm es verwendet.
import threading
_prev_thread_hook = threading.excepthook
def _thread_excepthook(a):
    _RUN['exc'] = True
    _prev_thread_hook(a)
threading.excepthook = _thread_excepthook
def measurement_only(why):
    """Messmodus ohne Prüfurteil: Ende mit Exitcode 3 (nie PASS)."""
    _RUN['measure'] = why
    sys.exit(3)
def final_code():
    if _RUN['exc']: return 1
    if _RUN['measure']: return 3
    if not _RUN['done']: return 3
    return exit_code()
@atexit.register
def _enforce_exit_contract():
    code = final_code()
    if _RUN['exc']:   # Absturz (Haupt- oder Nebenthread): nie PASS – ein Exitcode 0 wird zu 1
        try: sys.stdout.flush(); sys.stderr.flush()
        except Exception: pass
        os._exit(1)
    if _RUN['measure']: print('STATUS: MESSUNG (%s) – kein Prüfurteil, kein PASS' % _RUN['measure'], flush=True)
    elif not _RUN['done']: print('STATUS: UNVOLLSTÄNDIG – Abschluss (done) nicht erreicht, kein PASS', flush=True)
    if code != 0:
        try: sys.stdout.flush(); sys.stderr.flush()
        except Exception: pass
        os._exit(code)

# ---------- Webserver (mit Range – Videos sollen springen können) ----------
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        if 'nopip' in self.path:   # wie Facebook: Bild-in-Bild für die ganze Seite verboten (andere Verbote bleiben)
            self.send_header('Permissions-Policy', 'picture-in-picture=(), camera=()')
        super().end_headers()
    def send_head(self):
        # Weiterleitung ins eigene Netz (für den Schutz-Test): öffentliche Adresse → 127.0.0.1
        p0 = self.path.split('?')[0]
        if p0 == '/redir-lan':
            self.send_response(302); self.send_header('Location', 'http://127.0.0.1:%d/secret' % PORT); self.send_header('Content-Length', '0'); self.end_headers()
            return None
        if p0 == '/secret':
            SECRET_HITS.append(self.headers.get('Host', ''))
        q = dict(urllib.parse.parse_qsl(self.path.partition('?')[2]))
        if p0 in ('/hdr', '/redir', '/setc', '/slow'):
            if p0 == '/hdr':
                HDR_HITS.append({'tag': q.get('tag', ''), 'host': self.headers.get('Host', ''), 'cookie': self.headers.get('Cookie', ''), 'auth': self.headers.get('Authorization', ''), 'ref': self.headers.get('Referer', '')})
            if p0 == '/slow':
                HDR_HITS.append({'tag': q.get('tag', ''), 'host': self.headers.get('Host', ''), 'cookie': self.headers.get('Cookie', ''), 'auth': self.headers.get('Authorization', ''), 'ref': self.headers.get('Referer', '')})
                barrier = HEADER_BARRIERS.get(q.get('tag', ''))
                if barrier is not None:
                    if not barrier.wait(10):
                        self.send_error(504, 'test barrier not released')
                        return None
                else:
                    time.sleep(int(q.get('ms', '1000')) / 1000)
            if p0 == '/redir':
                self.send_response(302); self.send_header('Location', q.get('to', '/')); self.send_header('Content-Length', '0'); self.end_headers()
                return None
            body = b'ok'
            self.send_response(200); self.send_header('Content-Type', 'text/plain')
            if p0 == '/setc':   # Cookie der Seite (für alle Unteradressen, wenn d= angegeben)
                self.send_header('Set-Cookie', 'c=%s; Path=/%s%s' % (q.get('v', '1'), ('; Domain=' + q['d']) if q.get('d') else '', '; SameSite=None; Secure' if q.get('s') else ''))
            self.send_header('Content-Length', str(len(body))); self.end_headers()
            import io
            return io.BytesIO(body)
        # /stream/…: dieselben Dateien wie hls/, aber die Haupt-Liste OHNE Endung (nur am Content-Type erkennbar)
        p0 = self.path.split('?')[0]
        if p0.startswith('/stream/'):
            # (auch die Unter-Liste ohne Endung: „index“ statt „index.m3u8“)
            name = p0[len('/stream/'):] or 'master'
            lists = {'master': 'master.m3u8', 'index': 'index.m3u8'}
            fn = os.path.join(WEB, 'hls', lists.get(name, name))
            if not os.path.isfile(fn): self.send_error(404); return None
            body = open(fn, 'rb').read()
            if name in lists: body = body.replace(b'index.m3u8', b'index?q=1')
            ct = 'application/vnd.apple.mpegurl' if name in lists else self.guess_type(fn)
            self.send_response(200)
            self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body))); self.end_headers()
            import io
            return io.BytesIO(body)
        path = self.translate_path(self.path.split('?')[0])
        rng = self.headers.get('Range')
        if not rng or not os.path.isfile(path): return super().send_head()
        size = os.path.getsize(path)
        m = re.match(r'bytes=(\d*)-(\d*)', rng)
        start = int(m.group(1) or 0); end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
        f = open(path, 'rb'); f.seek(start)
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(path)); self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size)); self.send_header('Content-Length', str(end - start + 1))
        self.end_headers(); self._rem = end - start + 1
        return f
    def copyfile(self, src, dst):
        rem = getattr(self, '_rem', None)
        if rem is None: return super().copyfile(src, dst)
        while rem > 0:
            c = src.read(min(65536, rem))
            if not c: break
            try: dst.write(c)
            except Exception: break
            rem -= len(c)
        self._rem = None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Q, directory=WEB))
threading.Thread(target=srv.serve_forever, daemon=True).start()

# ---------- alter Klartext-Port von Kadri Helper (127.0.0.1:47811) ----------
# Kadri Helper lauscht dort nicht mehr. Ein fremder Dienst könnte es tun – dieser hier zählt jede Anfrage und gibt
# sich als Helfer aus. Kadri darf ihn nie erreichen (LEGACY_HITS bleibt leer).
LEGACY_HITS = []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        LEGACY_HITS.append((self.command, self.path, self.headers.get('X-EVP-Key')))
        b = b'{"ok":true,"overlay":true,"write":true,"dl":true,"proxy":true,"dash":true,"vol":1,"volMax":15,"bright":1}'
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers()
        self.wfile.write(b)
    do_POST = do_GET
hsrv = http.server.ThreadingHTTPServer(('127.0.0.1', 47811), H)
threading.Thread(target=hsrv.serve_forever, daemon=True).start()

# ---------- echte Helfer-Seite des sicheren Kanals (ChannelServer der Kadri Helper auf dem Desktop) ----------
# HELPER_HOST_DIR: Ausgabe von tests/java/channel/build.sh im Helper-Repository. Gerät (Helligkeit, Lautstärke) nachgebildet.
class ChannelHelper:
    # state: Zustand eines früheren Prozesses weiterverwenden (Neustart des Helfers, Phase C3)
    def __init__(self, state=None):
        import subprocess
        d = os.environ.get('HELPER_HOST_DIR')
        if not d: raise RuntimeError('HELPER_HOST_DIR fehlt (Helper-Repository: tests/java/channel/build.sh)')
        self.state = state or tempfile.mkdtemp(prefix='kadri-helper-')
        self.p = subprocess.Popen(['java', '-Djava.library.path=' + os.path.join(d, 'lib'), '-cp', os.path.join(d, 'classes'),
                                   'de.evp.helfer.ChannelHarness', self.state], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                                  env=dict(os.environ, LC_ALL='C.UTF-8'))   # UTF-8-Dateinamen in der Desktop-Ablage
        self.ready = self._line()
    def _line(self):
        while True:
            l = self.p.stdout.readline()
            if not l: raise RuntimeError('Helfer beendet')
            l = l.strip()
            if l and not l.startswith('EVENT ') and not l.startswith('Picked up'): return l
    def cmd(self, c):
        self.p.stdin.write(c + '\n'); self.p.stdin.flush(); return self._line()
    def code(self):
        r = self.cmd('open'); assert re.match(r'^CODE [0-9]{8}$', r), r; return r[5:]
    def device(self):
        return {k: (v == 'true' if v in ('true', 'false') else float(v)) for k, v in re.findall(r'(\w+)=(\S+)', self.cmd('device'))}
    def stop(self):
        try: self.cmd('quit')
        except Exception: pass
        self.p.wait(10)
    def kill(self):
        # hart beenden (wie ein Absturz bzw. Android beendet die App) – Zustand bleibt für einen Neustart
        self.p.kill(); self.p.wait(10)

def pair_helper(ctx, ext_id, helper):
    """Koppelt Kadri über die echte Einstellungsseite mit dem Code des Helfers."""
    o = ctx.new_page(); o.goto('chrome-extension://%s/options.html' % ext_id)
    o.fill('#pairCode', helper.code()); o.click('#pairBtn')
    o.wait_for_function('() => /Verbunden|Connected|abgelehnt|fehl/i.test(document.getElementById("pairMsg").textContent)', timeout=30000)
    msg = o.text_content('#pairMsg'); o.close()
    return msg

# ---------- Chromium mit der Erweiterung ----------
def launch(p, user_dir=None, extra_args=None):
    user_dir = user_dir or tempfile.mkdtemp(prefix='kadri-')
    ctx = p.chromium.launch_persistent_context(
        user_dir, headless=False, executable_path=os.environ.get('KADRI_CHROMIUM') or None,   # (lokal: anderes Chromium)
        args=['--disable-extensions-except=' + EXT, '--load-extension=' + EXT, '--autoplay-policy=no-user-gesture-required'] + (extra_args or []),
        viewport={'width': 400, 'height': 800}, is_mobile=True, has_touch=True, device_scale_factor=2, locale='de-DE')
    # Hintergrund der Erweiterung abwarten (startet manchmal erst spät – dann einmal eine Seite öffnen und weiter warten)
    sw = ctx.service_workers[0] if ctx.service_workers else None
    for i in range(2):
        if sw: break
        try: sw = ctx.wait_for_event('serviceworker', timeout=15000)
        except Exception:
            if i: raise
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            pg.goto(B + 'direct.html'); sw = ctx.service_workers[0] if ctx.service_workers else None
    return ctx, sw, user_dir

# ---------- Echte Nutzereingabe (H1 P3-1) ----------
# Kadri gibt die angemeldete Typprobe nur für einen vom Browser als echt gemeldeten Tipp frei (Event.isTrusted). Prüfstände
# tippen darum wie ein Nutzer: Knopfmitte über CDP (DOM.getDocument mit pierce, auch geschlossenes Shadow-DOM der
# Produktfassung) + DOM.getBoxModel, dann die echte Playwright-Maus. Kein HTMLElement.click() (das wäre isTrusted false).
_CDP = {}
def _cdp(pg):
    s = _CDP.get(id(pg))
    if s is None or s[0] is not pg:
        s = (pg, pg.context.new_cdp_session(pg)); _CDP[id(pg)] = s
    return s[1]
def _find(node, pred, out):
    if pred(node): out.append(node)
    for k in ('children', 'shadowRoots'):
        for c in node.get(k, []) or []: _find(c, pred, out)
    return out
def button_center(pg, label='Im Videoplayer öffnen'):
    cdp = _cdp(pg)
    root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    def lab(n):
        a = n.get('attributes') or []
        return n.get('nodeName') == 'BUTTON' and dict(zip(a[0::2], a[1::2])).get('aria-label') == label
    # Box-Koordinaten und Playwrights Maus verwenden dieselben CSS-px des Layout-Sichtbereichs (auch wenn der mobile Browser
    # eine Seite ohne meta viewport herunterskaliert); geprüft wird daher gegen den Layout-Sichtbereich, nicht viewport_size.
    lv = cdp.send('Page.getLayoutMetrics')['cssLayoutViewport']
    for n in _find(root, lab, []):
        try: q = cdp.send('DOM.getBoxModel', {'nodeId': n['nodeId']})['model']['border']
        except Exception: continue
        x, y = sum(q[0::2]) / 4, sum(q[1::2]) / 4
        if 0 < x < lv['clientWidth'] and 0 < y < lv['clientHeight']: return (x, y)
    return None
# H1-NOGO N-H1-9: Ein Tipp gilt erst als ausgeliefert, wenn (1) die Knopflage stabil ist, (2) der Treffertest des Browsers
# (CDP DOM.getNodeForLocation, durchdringt auch geschlossenes Shadow-DOM) an der Tipp-Stelle genau Kadris Knopf oder ein
# Kind davon liefert und (3) im Hauptfenster vom Browser als echt gemeldete pointerdown/pointerup (isTrusted) über das
# getroffene Element laufen (Lauscher der Prüfseite im Hauptwelt-Fenster, keine Produkt-Testöffnung). Ergebnis in LAST_TAP
# (nur Zustände, keine Adressen): status 'zugestellt' | 'kein Knopf' | 'instabil' | 'verdeckt' | 'nicht zugestellt'.
LAST_TAP = {}
_TAP_ARM = """([x, y]) => {
  const el = document.elementFromPoint(x, y), log = [], types = ['pointerdown', 'pointerup', 'click'];
  const f = (e) => log.push({ t: e.type, trusted: e.isTrusted === true, onHit: !!el && e.composedPath().includes(el) });
  types.forEach((t) => window.addEventListener(t, f, true));
  window.__kadriTapProbe = { log, off: () => types.forEach((t) => window.removeEventListener(t, f, true)) };
  return { tag: el ? el.tagName : '', focus: document.hasFocus(), vis: document.visibilityState };
}"""
_TAP_READ = '() => { const p = window.__kadriTapProbe; if (!p) return null; p.off(); delete window.__kadriTapProbe; return p.log; }'
def _button_nodes(pg, label):
    cdp = _cdp(pg)
    root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    def lab(n):
        a = n.get('attributes') or []
        return n.get('nodeName') == 'BUTTON' and dict(zip(a[0::2], a[1::2])).get('aria-label') == label
    ids = set()
    for n in _find(root, lab, []):
        for d in _find(n, lambda _n: True, []): ids.add(d.get('backendNodeId'))
    return ids
def _hit_on_button(pg, x, y, label):
    try:
        ids = _button_nodes(pg, label)
        hit = _cdp(pg).send('DOM.getNodeForLocation', {'x': int(round(x)), 'y': int(round(y)), 'includeUserAgentShadowDOM': False, 'ignorePointerEventsNone': False})
        return hit.get('backendNodeId') in ids
    except Exception:
        return False
def trusted_tap(pg, label='Im Videoplayer öffnen', secs=15):
    """Echter Tipp mit Zustellnachweis (siehe oben). → Statustext; klickt höchstens einmal."""
    LAST_TAP.clear()
    t, why = time.time(), 'kein Knopf'
    while time.time() - t < secs:
        b = button_center(pg, label)
        if not b: why = 'kein Knopf'; time.sleep(0.2); continue
        pos = [b]
        for _ in range(2):
            time.sleep(0.1); pos.append(button_center(pg, label))
        if any(p is None or abs(p[0] - b[0]) > 1 or abs(p[1] - b[1]) > 1 for p in pos):
            why = 'instabil'; time.sleep(0.2); continue
        if not _hit_on_button(pg, b[0], b[1], label):
            why = 'verdeckt'; time.sleep(0.2); continue
        arm = pg.evaluate(_TAP_ARM, [b[0], b[1]])
        pg.mouse.click(b[0], b[1])
        time.sleep(0.3)
        log = pg.evaluate(_TAP_READ) or []
        down = any(e['t'] == 'pointerdown' and e['trusted'] and e['onHit'] for e in log)
        up = any(e['t'] == 'pointerup' and e['trusted'] and e['onHit'] for e in log)
        LAST_TAP.update(hit=True, focus=arm.get('focus'), visible=arm.get('vis') == 'visible', hostTag=arm.get('tag'),
                        trustedDown=down, trustedUp=up, events=[e['t'] for e in log if e['trusted'] and e['onHit']])
        LAST_TAP['status'] = 'zugestellt' if down and up else 'nicht zugestellt'
        return LAST_TAP['status']
    LAST_TAP['status'] = why
    return why
def real_tap(pg, label='Im Videoplayer öffnen', secs=15):
    """Echter Tipp auf Kadris Knopf (isTrusted = true). True nur bei nachgewiesener Zustellung (LAST_TAP)."""
    return trusted_tap(pg, label, secs) == 'zugestellt'

LAST_OPEN = {}   # Zustand des letzten open_player (nur Booleans, keine Adressen)
def check_direct_webm(pg, label):
    state = pg.evaluate("""() => {
        const r = %s, v = r.querySelector(".vv"), o = document.getElementById("v");
        return [o.currentSrc === new URL("clip.webm", location.href).href, o.paused,
                v.currentSrc.startsWith("blob:"), !v.srcObject, !v.paused, v.readyState >= 2,
                v.webkitVideoDecodedByteCount > 0, v.videoWidth === 640, Math.round(v.duration) === 60,
                (r.querySelector(".vp").dataset.ctl || "").split("|")[1] === "WebM"];
    }""" % R)
    check(label, all(state), state)


def open_player(pg, url):
    LAST_OPEN.clear()
    pg.goto(url)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }'); time.sleep(1.0)
    pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot && h.shadowRoot.querySelector("button[aria-label=\'Im Videoplayer öffnen\']"); }', timeout=15000)
    real_tap(pg)   # (H1 P3-1: echter Tipp statt HTMLElement.click())
    pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.currentTime > 0.3; }' % R, timeout=25000)
    # (nahtloser Start: bis die eigene Kopie aufgeholt hat, läuft die Seite sichtbar weiter – dann still)
    # Ob die Brücke wirklich endete, wird festgehalten (LAST_OPEN) statt verschluckt: Tests mit harten
    # Startvoraussetzungen geben es bei einem Fehlschlag in ihrer Diagnose aus.
    try: pg.wait_for_function('() => !%s.querySelector(".vbridge")' % R, timeout=12000); LAST_OPEN['bridge_ended'] = True
    except Exception: LAST_OPEN['bridge_ended'] = False
    time.sleep(0.6)

def settings(pg):
    """Einstellungen öffnen und die Einträge liefern: [(Name, Wert)]"""
    pg.evaluate('() => { const r = %s; r.querySelector(".vp").classList.add("ctl"); if (r.querySelector(".vmenu.on")) { r.querySelector(".vmenu").classList.remove("on"); r.querySelector(".vp").classList.remove("menu"); } r.querySelector("button[aria-label=Mehr]").click(); }' % R)
    time.sleep(0.35)
    pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === "Einstellungen").click()' % R)
    time.sleep(0.35)
    return pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).map(b => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")])' % R)
def pick(pg, label):
    return pg.evaluate('(l) => { const b = Array.from(%s.querySelectorAll(".vmenu.on .vmi")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === l); if (b) b.click(); return !!b; }' % R, label)
def player_diag(pg, path=None):
    """Redigierter Zustand des eigenen Players für Fehlermeldungen: keine Adressen, Cookies oder Serverantworten.
    path: erwarteter Pfad der Quelle – ausgegeben wird nur, ob currentSrc dazu passt (Boolean)."""
    d = pg.evaluate('''(p) => { const r = %s; const v = r.querySelector(".vv"); const b = r.querySelector("button[aria-label^=Herunterladen]");
      let match = null; if (v && p) { try { match = v.currentSrc !== "" && new URL(v.currentSrc).pathname === p; } catch (e) { match = false; } }
      return { readyState: v ? v.readyState : null, paused: v ? v.paused : null, ended: v ? v.ended : null,
        error: v && v.error ? v.error.code : null, srcObject: !!(v && v.srcObject), sourceMatch: match,
        bridge: !!r.querySelector(".vbridge"), menu: Array.from(r.querySelectorAll(".vmenu.on .vmi")).map((x) => (x.getAttribute("aria-label") || (x.querySelector("span > span") || x.firstChild).textContent)),
        hdl: b ? (b.dataset.hdl || "none") : null, hdlGen: b ? Number(b.dataset.hdlGen || 0) : null }; }''' % R, path)
    d['bridgeEndedAtOpen'] = LAST_OPEN.get('bridge_ended')
    return d
def close_menu(pg):
    pg.evaluate('() => { const r = %s; r.querySelector(".vmenu").classList.remove("on"); r.querySelector(".vp").classList.remove("menu"); }' % R)

def swipe(pg, x, y0, y1):
    pg.mouse.move(x, y0); pg.mouse.down(); pg.mouse.move(x, y1, steps=8); pg.mouse.up(); time.sleep(0.5)
def side(pg):
    return pg.evaluate('() => { const s = %s.querySelector(".vside"); return s ? [s.className, (s.querySelector("b") || {}).textContent || ""] : null; }' % R)

def shutdown():
    srv.shutdown(); hsrv.shutdown()
