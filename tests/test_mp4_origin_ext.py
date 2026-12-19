"""MP4: echte Auswahl einer Originalquelle im Produktbau, ohne nativen Kadri-Start."""
import http.server
import re
import threading
from pathlib import Path

import common as C
import h2c_ui as U

VIDEO = (Path(C.WEB) / 'h2c/avc_fs.mp4').read_bytes()
URL = 'http://127.0.0.1:8791'
FILE = '/media/unique-origin.mp4?sig=TEST-CANARY&x=1&x=2'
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
                              '<video id=v muted autoplay playsinline loop style="width:100%" src="' + FILE + '"></video>').encode())
            return
        if not self.path.startswith('/media/'):
            return self.send_error(404)
        browser = bool(self.headers.get('Sec-Fetch-Mode'))
        HITS.append((browser, self.path == FILE, bool(self.headers.get('Cookie')),
                     bool(self.headers.get('Authorization')), bool(self.headers.get('Referer'))))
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
            self.wfile.write(VIDEO[lo:hi + 1])
        except OSError:
            pass


def menu(pg):
    cdp = C._cdp(pg)
    doc = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    texts, point = [], None
    for n in C._find(doc, lambda x: x.get('nodeName') == 'BUTTON', []):
        attrs = n.get('attributes', [])
        if 'vmi' not in dict(zip(attrs[::2], attrs[1::2])).get('class', '').split():
            continue
        text = ''.join(d.get('nodeValue', '') for d in C._find(n, lambda x: x.get('nodeType') == 3, []))
        texts.append(text)
        if text.startswith('Mit Helper herunterladen'):
            q = cdp.send('DOM.getBoxModel', {'nodeId': n['nodeId']})['model']['border']
            point = (sum(q[::2]) / 4, sum(q[1::2]) / 4)
    return texts, point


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
    C.check('Quellennachweis im Menü: keine behauptete eigene Dateiwiedergabe',
            any('laut Seite' in t and 'diese Wiedergabe' not in t for t in items if t.startswith('Mit Helper herunterladen')))
    C.check('Angebot einer Originalquelle, kein automatischer Helper-Abruf', bool(point) and all(h[0] for h in HITS))
    if not point:
        return C.invalid('kein Eintrag')
    pg.mouse.click(*point)
    pg.wait_for_timeout(4000)
    hits = [h for h in HITS if not h[0]]
    files = helper.cmd('dl-files').split()[1:]
    C.check('Ein Abruf der unveränderten Auswahl ohne Cookie, Authorization oder Referer',
            hits == [(False, True, False, False, False)])
    C.check('Genau eine gespeicherte Datei', len(files) == 1 and files[0].endswith(':' + str(len(VIDEO))))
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
        helper.stop()
        server.shutdown()
        server.server_close()
        C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
