"""Produktbau, synthetische HLS-Playlist unter einer MP4-Adresse, nur Loopback.

Zwei getrennte Beobachter. Der Server erfasst auch unerwartete Gastabrufe.
Der Browserkontext ordnet den 2-Byte-Abruf dem Service Worker zu.
"""
import http.server
import socket
import threading

import common as C
import h2c_ui as U
import test_h2c_hls_session_ext as H

CASE = 'app-output'
PLAYLIST = 'list.mp4'
SOURCE = H.W + '/' + CASE + '/' + PLAYLIST
H.CASES[CASE] = dict(pagefetch=[('W', PLAYLIST)], master='W', level='B', seg=['W/part.ts'])


class Server(H.Srv):
    def do_GET(self):
        if self.path != '/' + CASE + '/' + PLAYLIST:
            return super().do_GET()
        rg = self.headers.get('Range', '')
        body = ('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=320x180\n'
                + H.B + '/' + CASE + '/level.m3u8\n').encode()
        hd = {'Content-Type': 'application/vnd.apple.mpegurl', 'Accept-Ranges': 'bytes'}
        role = 'page' if self.headers.get('X-Page') else 'hls'
        if role == 'page':
            # Nur den Kandidaten bekannt machen. Die Typprüfung muss im Player erfolgen.
            body, hd = b'fixture', {'Content-Type': 'application/octet-stream'}
        if rg:
            role = {'bytes=0-4095': 'probe', 'bytes=0-1': 'resolve'}.get(rg, 'unexpected')
            size = len(body)
            if role == 'resolve':
                body = body[:2]
            hd['Content-Range'] = 'bytes 0-%d/%d' % (len(body) - 1, size)
        if self.headers.get('Sec-Fetch-Dest') in ('video', 'audio'):
            role = 'native'
        status = 206 if rg else 200
        with H.LOCK:
            H.LOG.append(dict(host=H.HOSTS.get(self.headers['Host']), path=PLAYLIST, role=role,
                              cookie='demo=' in self.headers.get('Cookie', ''), status=status))
        self.send(status, body, hd)


def app_item(pg):
    cdp = C._cdp(pg)
    root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    for node in C._find(root, lambda x: x.get('nodeName') == 'BUTTON', []):
        if 'menuitemradio' not in node.get('attributes', []):
            continue
        if (node.get('children') or [{}])[0].get('nodeValue') in ('In App öffnen', 'Open in app'):
            q = cdp.send('DOM.getBoxModel', {'nodeId': node['nodeId']})['model']['border']
            return sum(q[0::2]) / 4, sum(q[1::2]) / 4
    return None


def run(pg):
    workers = []

    def observe(req):
        if req.service_worker and '/' + CASE + '/' in req.url:
            workers.append((req.url == SOURCE, req.headers.get('range') == 'bytes=0-1'))

    pg.context.on('request', observe)
    pg.goto(H.W + '/' + CASE + '/view')
    pg.wait_for_function('v.currentTime > 1 && v.readyState >= 3')
    pg.evaluate('v.muted = false')
    pg.wait_for_timeout(1500)
    if not any(r['role'] == 'page' and r['host'] == 'W' and r['cookie'] for r in H.LOG):
        return C.invalid('W-Sitzung', 'Seitenkontrolle fehlt')
    if not C.real_tap(pg):
        return C.invalid('Player', 'Tipp fehlt')
    color = H.frame(pg)
    pg.wait_for_timeout(2700)  # auch das Vorwärmen der Vorschau beobachten
    if not U.click(pg, 'Mehr'):
        return C.invalid('Mehr', 'Knopf fehlt')
    pg.wait_for_timeout(500)
    point = app_item(pg)
    if not point:
        return C.invalid('App-Auswahl', 'Menüeintrag fehlt')
    rows = [r for r in H.LOG if r['role'] != 'page']
    print('VOR', H.chain(rows), 'Worker', workers)
    seq = [(r['host'], r['path'], r['cookie']) for r in rows]
    if (not seq or seq[0] != ('W', PLAYLIST, True) or rows[0]['role'] != 'probe'
            or ('B', 'level.m3u8', False) not in seq):
        return C.invalid('Sitzungswechsel', 'angemeldeter Start oder Gastvariante fehlt')
    cut = seq.index(('B', 'level.m3u8', False))
    # Die Vorschau liest ihre Bilder aus der schon geladenen Liste; ein zweites Manifest braucht sie nicht mehr
    C.check('Hauptbild rot, W-Segment für Film und Vorschau anonym',
            color == 'rot' and seq[cut:].count(('W', 'part.ts', False)) >= 2)
    C.check('Ab B keine Sitzung', not any(r['cookie'] for r in rows[cut:]))
    C.check('Kein Vorabauftrag, auch kein anonymer', not workers and
            all(r['role'] in ('probe', 'hls') for r in rows))

    start, seen = len(H.LOG), len(workers)
    pg.mouse.click(*point)
    pg.wait_for_timeout(3000)
    after = H.LOG[start:]
    print('NACH', H.chain(after), 'Worker', workers[seen:])
    C.check('Genau ein ausdrücklicher Worker-Auftrag an W mit Sitzung',
            workers[seen:] == [(True, True)] and len(after) == 1 and
            (after[0]['host'], after[0]['path'], after[0]['role'], after[0]['cookie'], after[0]['status'])
            == ('W', PLAYLIST, 'resolve', True, 206))
    C.check('Übergabe schließt den Player', not U.kadri(pg).get('vp'))


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'} or not H.media():
        return C.invalid('Aufbau', 'Nur Loopback und lokale Testmedien erforderlich')
    server = http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with C.sync_playwright() as p:
            ctx, _, _ = C.launch(p, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                '--unsafely-treat-insecure-origin-as-secure=' + ','.join(H.BASE.values())])
            ctx.add_cookies([dict(url=u, name='demo', value='1') for u in H.BASE.values()])
            run(ctx.pages[0])
            ctx.close()
    finally:
        server.shutdown()
        server.server_close()
        C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
