"""MA4/P3 am aktuellen Produktweg, ohne Freischalten der alten angemeldeten Typprobe."""
import http.server
import threading

from activation_fixture import ATTACK
import common as C
import h2c_ui as U
import test_mp4_origin_ext as M


class Server(M.Server):
    def do_GET(self):
        if self.path == M.FILE and self.headers.get('Sec-Fetch-Dest') == 'empty':
            self.server.reads.append((bool(self.headers.get('Cookie')), self.headers.get('Range', '')))
        super().do_GET()


def exercise(server, ctx, sw):
    pg = ctx.pages[0]
    cdp = C._cdp(pg)
    ctx.add_cookies([dict(url=M.URL, name='demo', value='1')])
    sw.evaluate("""() => {
        self.orders = [];
        chrome.runtime.onConnect.addListener(p => {
            if (p.name === 'kadri-xhr') p.onMessage.addListener(m => {
                if (m.t === 'req') orders.push(m.purpose);
            });
        });
    }""")
    trials = {}
    for mode in ('script', 'mouse', 'keyboard'):
        server.reads.clear()
        pg.goto(M.URL + '/view')
        pg.wait_for_function('v.currentTime > 1')
        pg.evaluate('v.muted = false')
        pg.wait_for_timeout(1600)
        point = C.button_center(pg)
        if not point or U.kadri(pg).get('vp') or server.reads:
            return C.invalid(mode + ' Ausgangslage')
        if mode == 'script':
            pg.evaluate(ATTACK, point)
        elif mode == 'mouse':
            if not C.real_tap(pg):
                return C.invalid('Echter Tipp fehlt')
        else:
            root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
            buttons = C._find(root, lambda n: n.get('nodeName') == 'BUTTON' and
                              'Im Videoplayer öffnen' in n.get('attributes', []), [])
            if not buttons:
                return C.invalid('Fokusziel fehlt')
            cdp.send('DOM.focus', {'nodeId': buttons[0]['nodeId']})
            pg.keyboard.press('Enter')
        pg.wait_for_timeout(5000)
        k = U.kadri(pg)
        main = k.get('main', {})
        trials[mode] = (bool(k.get('vp')), main.get('src') == 'blob' and main.get('w', 0) > 0
                        and not main.get('paused'), len(server.reads), sum(c for c, r in server.reads if r))
    print('Player, Bild, Skriptabrufe, davon Range mit Sitzung', trials)
    for mode in ('mouse', 'keyboard'):
        opened, playing, n, signed = trials[mode]
        C.check(mode + ' kontrollierte Wiedergabe mit Sitzung', opened and playing and n == signed and n > 1)
    C.guarded('Seitenereignisse lösen weder Player noch Skriptabruf aus', trials['script'] == (False, False, 0, 0),
              all(trials[m][1] and trials[m][3] > 1 for m in ('mouse', 'keyboard')), why='Positivkontrolle fehlt')
    C.check('Weder Hintergrund-Typprobe noch App-Auftrag',
            not set(sw.evaluate('orders')).intersection(('media-type-probe', 'player-resolve')))


def main():
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), Server)
    server.reads = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with C.sync_playwright() as p:
            ctx, sw, _ = C.launch(p)
            try:
                exercise(server, ctx, sw)
            finally:
                ctx.close()
    finally:
        server.shutdown()
        server.server_close()
        C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
