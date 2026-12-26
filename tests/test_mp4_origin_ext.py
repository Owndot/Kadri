"""MP4: echte Auswahl einer endungslosen MP4 im Produktbau, ohne nativen Kadri-Start."""
import http.server
import re
import threading
from pathlib import Path

import common as C
import h2c_ui as U

VIDEO = (Path(C.WEB) / 'h2c/avc_fs.mp4').read_bytes()
URL = 'http://127.0.0.1:8791'
FILE = '/media/unique-origin?sig=TEST-CANARY%2Fa+b&x=1&x=2'
RELEASE = threading.Event()
PHASE = ['zu']   # zu: jede Form der App abgewiesen · langsam: tröpfelt bis zum Abbruch · frei
HITS = []


class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == '/view':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(('<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">'
                              '<script type="application/ld+json">{"@type":"VideoObject",'
                              '"contentUrl":"http://127.0.0.1:8791/media/other.mp4"}</script>'
                              '<video id=v muted autoplay playsinline loop style="width:100%" src="' + FILE + '"></video>').encode())
            return
        if not self.path.startswith('/media/'):
            return self.send_error(404)
        browser = bool(self.headers.get('Sec-Fetch-Mode'))
        HITS.append((browser, self.path == FILE, bool(self.headers.get('Cookie')),
                     bool(self.headers.get('Authorization')), bool(self.headers.get('Referer'))))
        # Beim ersten Versuch verlangt der Server eine Anmeldung: weder die App noch ein Abruf ohne Cookies bekommt die Datei
        # (bekäme der Browser sie ohne Anmeldung, speicherte Kadri sie dort weiter – test_browser_save_ext.py)
        if PHASE[0] == 'zu' and (not browser or not self.headers.get('Cookie')):
            self.send_response(403)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        match = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
        lo, hi = 0, len(VIDEO) - 1
        if match:
            lo, hi = int(match[1]), min(hi, int(match[2] or hi))
        self.send_response(206 if match else 200)
        if match:
            self.send_header('Content-Range', f'bytes {lo}-{hi}/{len(VIDEO)}')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('ETag', '"synthetic"')
        self.send_header('Content-Type', 'video/mp4')
        self.send_header('Content-Length', str(hi - lo + 1))
        self.end_headers()
        try:
            if not browser and PHASE[0] == 'langsam':
                # Der Abbruchtipp ist asynchron. Bis zum bestätigten Abbruch
                # kontinuierlich wenige Bytes liefern, nie die ganze Datei freigeben.
                step = max(512, len(VIDEO) // 400)
                while lo <= hi and not RELEASE.wait(0.1):
                    self.wfile.write(VIDEO[lo:lo + step])
                    self.wfile.flush()
                    lo += step
                return
            self.wfile.write(VIDEO[lo:hi + 1])
        except OSError:
            pass


def menu(pg, label="Mit Kadri Helper herunterladen"):
    cdp = C._cdp(pg)
    doc = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    texts, point = [], None
    for n in C._find(doc, lambda x: x.get('nodeName') == 'BUTTON', []):
        attrs = n.get('attributes', []); a = dict(zip(attrs[::2], attrs[1::2]))
        if 'vmi' not in a.get('class', '').split():
            continue
        text = a.get('aria-label') or ''.join(d.get('nodeValue', '') for d in C._find(n, lambda x: x.get('nodeType') == 3, []))
        texts.append(text)
        if text.startswith(label):
            q = cdp.send('DOM.getBoxModel', {'nodeId': n['nodeId']})['model']['border']
            point = (sum(q[::2]) / 4, sum(q[1::2]) / 4)
    return texts, point


def how(pg):
    """Zeile unter dem Knopf „Herunterladen“."""
    doc = C._cdp(pg).send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    hit = lambda x: 'dhow' in dict(zip(x.get('attributes', [])[::2], x.get('attributes', [])[1::2])).get('class', '').split()
    return ' '.join(d.get('nodeValue', '') for n in C._find(doc, hit, []) for d in C._find(n, lambda x: x.get('nodeType') == 3, []))


def run(ctx, sw, helper):
    pg = ctx.pages[0]
    if C.pair_helper(ctx, sw.url.split('/')[2], helper) != 'Verbunden':
        return C.invalid('Kopplung')
    pg.bring_to_front()
    ctx.add_cookies([dict(url=URL, name='demo', value='1')])
    pg.goto(URL + '/view')
    pg.wait_for_function('v.currentTime > 1')
    pg.evaluate('v.muted = false')
    pg.wait_for_timeout(1600)
    if not C.real_tap(pg):
        return C.invalid('Tipp')
    pg.wait_for_timeout(3500)
    k = U.kadri(pg)
    print('Pfad', U.ctlstats(k).get('path'))
    if ((k.get('main') or {}).get('src') != 'blob' or not k['main']['w'] or k['main']['paused']
            or not any(h[0] and h[2] for h in HITS)):
        return C.invalid('MP4-Kontrollweg mit Browsersitzung')
    if not U.click(pg, 'Herunterladen (z. B. mit YTDLnis)'):
        return C.invalid('Downloadknopf')
    pg.wait_for_timeout(1300)
    items, point = menu(pg)
    entries = [t for t in items if t.startswith('Mit Kadri Helper herunterladen')]
    C.check('Genau ein Angebot, eigene MSE-Wiedergabe, Typprüfung bleibt beim Helper',
            len(entries) == 1 and how(pg) == 'mit Kadri Helper', [entries, how(pg)])   # (ohne Beleg stünde „laut Seite, nicht geprüft“ dabei)
    C.check('Angebot einer endungslosen MP4, kein automatischer Helper-Abruf', bool(point) and all(h[0] for h in HITS))
    if not point:
        return C.invalid('kein Eintrag')
    def wait_text(text):
        for _ in range(60):
            if text in U.kadri(pg).get('toast', {}).get('text', ''):
                return True
            pg.wait_for_timeout(200)
        return False

    def choose(label):
        if not U.click(pg, 'Herunterladen (z. B. mit YTDLnis)'):
            return False
        for _ in range(25):
            pg.wait_for_timeout(250)
            _, pos = menu(pg, label)
            if pos:
                pg.mouse.click(*pos)
                return True
        return False

    def exact(n):
        return [h for h in HITS if not h[0]] == [(False, True, False, False, False)] * n

    pg.mouse.click(*point)
    # Nach 403 fragt die App dieselbe Datei je nach Angaben der Seite ein- bis dreimal in anderer Form an (seit App 1.0.21), nie mit Cookie oder Anmeldung
    refused = wait_text('Server lässt Kadri Helper nicht zu')
    k = [h for h in HITS if not h[0]]
    C.check('403 bleibt sichtbar, nur die vorgesehenen Anfragen (hier zwei Formen) an genau diese Datei, ohne Cookie und Anmeldung, keine Datei',
            refused and len(k) == 2 and all(h[1] and not h[2] and not h[3] for h in k) and helper.cmd('dl-files') == 'FILES', k)
    HITS[:] = [h for h in HITS if h[0]]
    PHASE[0] = 'langsam'
    if not choose('Mit Kadri Helper herunterladen'):
        return C.invalid('Auswahl nach 403')
    pg.wait_for_timeout(1700)
    C.check('Zweite bewusste Auswahl erzeugt eine Teil-Datei', exact(1) and helper.cmd('dl-parts') == 'PARTS 1')
    try:
        if not choose('Download abbrechen'):
            return C.invalid('Abbruch')
        C.check('Abbruch ohne Teil-Datei und Ergebnis',
                wait_text('Abgebrochen') and helper.cmd('dl-parts') == 'PARTS 0' and helper.cmd('dl-files') == 'FILES')
    finally:
        RELEASE.set()
    PHASE[0] = 'frei'
    if not choose('Mit Kadri Helper herunterladen'):
        return C.invalid('Auswahl nach Abbruch')
    for _ in range(50):
        pg.wait_for_timeout(200)
        if helper.cmd('dl-files') != 'FILES':
            break
    files = list((Path(helper.state) / 'downloads').iterdir())
    C.check('Je Tipp genau die unveränderte Auswahl ohne Cookie, Authorization oder Referer', exact(2))
    C.check('Nach erneuter Auswahl exakt eine bytegleiche Datei',
            len(files) == 1 and helper.cmd('dl-parts') == 'PARTS 0' and files[0].read_bytes() == VIDEO)
    C.check('Fremde Datei aus Seitendaten nie angefragt', bool(HITS) and all(h[1] for h in HITS))
    store = sw.evaluate('async () => JSON.stringify([await chrome.storage.local.get(null), await chrome.storage.session.get(null)])')
    store += pg.evaluate('JSON.stringify([localStorage,sessionStorage])')
    toast = U.kadri(pg).get('toast', {}).get('text', '')
    leak = re.compile('unique-origin|TEST-CANARY|sig=|/media/')
    C.check('Menü, letzter Hinweis und Speicher ohne Pfad oder Signatur',
            bool(leak.search(FILE)) and not leak.search(store + ''.join(items) + toast))


def main():
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    helper = C.ChannelHelper()
    try:
        if not helper.ready.startswith('READY') or helper.cmd('downloads 8791') != 'DOWNLOADS on':
            return C.invalid('Helper')
        with C.sync_playwright() as p:
            ctx, sw, _ = C.launch(p)
            try:
                run(ctx, sw, helper)
            finally:
                ctx.close()
    finally:
        RELEASE.set()
        helper.stop()
        server.shutdown()
        server.server_close()
        C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
