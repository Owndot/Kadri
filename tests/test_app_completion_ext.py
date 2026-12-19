"""Produktbau. W/B wie im HLS-Test, Intent-Messgrenze wie im Audit 5c52f55.
Keine Android-App. Nur synthetische Adressen, isoliertes Loopback.
"""
import http.server
import socket
import threading

import common as C
import h2c_ui as U
import test_h2c_app_output_ext as A
import test_h2c_hls_session_ext as H

START = '/' + A.CASE + '/'
END = START + 'end.mp4'
ARRIVED = threading.Event()
RELEASE = threading.Event()


class Server(A.Server):
    def do_GET(self):
        if self.path not in (START + A.PLAYLIST, END) or self.headers.get('Range') != 'bytes=0-1':
            return super().do_GET()
        mode = self.server.mode
        host = H.HOSTS.get(self.headers['Host'])
        with H.LOCK:
            H.LOG.append(dict(host=host, path=self.path.split('/')[-1], role='resolve',
                              cookie='demo=' in self.headers.get('Cookie', '')))
        ARRIVED.set()
        if mode in ('timeout', 'close'):
            RELEASE.wait(15)
        if mode in ('foreign', 'redirect') and self.path != END:
            return self.send(302, b'', {'Location': (H.B if mode == 'foreign' else H.W) + END})
        if mode == 'truncated':
            self.send_response(206)
            self.send_header('Content-Length', '2')
            self.end_headers()
            self.wfile.write(b'#')
            self.close_connection = True
            return
        if mode == 'denied':
            return self.send(403, b'no', {})
        if mode == 'large':
            return self.send(200, b'x' * 65537, {})
        if mode == 'whole':
            return self.send(200, b'#EXTM3U', {})
        self.send(206, b'#E', {'Content-Range': 'bytes 0-1/80'})


def case(pg, sw, mode):
    # Ausgehende Brückenaufträge zählen, unabhängig von HTTP und Redirects.
    sw.evaluate("""() => {
        self.appOrders = [];
        chrome.runtime.onConnect.addListener(p => {
            if (p.name === 'kadri-xhr') p.onMessage.addListener(m => {
                if (m.t === 'req' && m.purpose === 'player-resolve')
                    appOrders.push([new URL(m.url).pathname, m.anonymous]);
            });
        });
    }""")
    intents, workers = [], []
    cdp = C._cdp(pg)
    cdp.send('Network.enable')

    def net(event):
        url = event['request']['url']
        if url.startswith('intent:'):
            intents.append(url.split('#Intent')[0].replace('intent:', 'http:', 1))

    cdp.on('Network.requestWillBeSent', net)
    pg.context.on('request', lambda req: workers.append(req.url) if req.service_worker and START in req.url else None)
    direct = mode == 'direct'
    src = 'master.m3u8' if direct else A.PLAYLIST
    H.CASES[A.CASE]['pagefetch'] = [('W', src)]
    H.LOG.clear()
    ARRIVED.clear()
    RELEASE.clear()
    pg.goto(H.W + START + 'view')
    pg.wait_for_function('v.currentTime > 1 && v.readyState >= 3')
    pg.evaluate('v.muted = false')
    pg.wait_for_timeout(1400)
    if not C.real_tap(pg):
        return C.invalid(mode, 'Tipp fehlt')
    color = H.frame(pg)
    pg.wait_for_timeout(2200)
    if not U.click(pg, 'Mehr'):
        return C.invalid(mode, 'Menü fehlt')
    pg.wait_for_timeout(400)
    point = A.app_item(pg)
    rows = list(H.LOG)
    if not point or color != 'rot' or not any(r['role'] == 'page' and r['cookie'] for r in rows) or not any(
            r['host'] == 'W' and r['path'] == 'part.ts' and not r['cookie'] for r in rows):
        return C.invalid(mode, 'Menü oder anonyme HLS-Wiedergabe fehlt')
    C.check(mode + ' vor Wahl', not workers and not intents and not sw.evaluate('appOrders')
            and all(r['role'] != 'resolve' for r in rows))
    pg.mouse.click(*point)
    if mode == 'close':
        pg.wait_for_timeout(400)
        if not ARRIVED.is_set() or not U.click(pg, 'Schließen'):
            return C.invalid(mode, 'kein ausstehender Auftrag beim Schließen')
        pg.wait_for_timeout(400)
    pg.wait_for_timeout(4400 if mode == 'timeout' else 550)
    toast = U.kadri(pg).get('toast') or {}
    RELEASE.set()
    pg.wait_for_timeout(1650)
    after = H.LOG[len(rows):]
    orders = sw.evaluate('appOrders')
    http = [(r['host'], r['path'], r['cookie']) for r in after if r['role'] == 'resolve']
    dest = END if mode == 'redirect' else START + src
    good = mode in ('success', 'redirect', 'direct', 'whole')
    expected = [] if direct else [('W', A.PLAYLIST, True)]
    if mode == 'redirect':
        expected.append(('W', 'end.mp4', True))
    print(mode, 'orders', orders, 'server', http, 'worker', len(workers), 'intent', intents, 'toast', toast)
    C.check(mode + ' Auftrag', orders == ([] if direct else [[START + src, False]]))
    worker_urls = [] if direct else [A.SOURCE]
    if mode in ('redirect', 'foreign'):
        # Chromium meldet auch den durch DNR vor Versand gesperrten Hop.
        worker_urls.append((H.B if mode == 'foreign' else H.W) + END)
    C.check(mode + ' Netz ohne Ersatz', http == expected and workers == worker_urls
            and all(r['role'] == 'resolve' or (r['role'] == 'hls' and not r['cookie']) for r in after))
    C.check(mode + ' Intent', (set(intents) == {H.W + dest} and len(intents) <= 2) if good else not intents)
    if good or mode == 'close':
        C.check(mode + ' geschlossen', not U.kadri(pg).get('vp'))
    else:
        C.check(mode + ' Hinweis', toast.get('on') and any(t in toast.get('text', '')
                for t in ('App wurde nicht geöffnet', 'App was not opened')))
        C.check(mode + ' weiter bedienbar', bool(U.kadri(pg).get('vp')) and U.click(pg, 'Mehr'))


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'} or not H.media():
        return C.invalid('Aufbau', 'Loopback und Testmedien erforderlich')
    server = http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with C.sync_playwright() as p:
            for mode in ('success', 'foreign', 'redirect', 'timeout', 'direct', 'close',
                         'truncated', 'denied', 'whole', 'large'):
                server.mode = mode
                ctx, sw, _ = C.launch(p, extra_args=['--host-resolver-rules=MAP * 127.0.0.1',
                    '--no-proxy-server', '--unsafely-treat-insecure-origin-as-secure=' + ','.join(H.BASE.values())])
                try:
                    ctx.add_cookies([dict(url=u, name='demo', value='1') for u in H.BASE.values()])
                    case(ctx.pages[0], sw, mode)
                finally:
                    RELEASE.set()
                    ctx.close()
    finally:
        server.shutdown()
        server.server_close()
        C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
