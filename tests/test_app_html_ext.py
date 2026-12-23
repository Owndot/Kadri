"""Desktop product build, synthetic loopback. Observe port, network, CDP intent and player independently."""
import http.server
import json
import socket
import threading

import common as C
import h2c_ui as U
import test_h2c_app_output_ext as A
import test_h2c_hls_session_ext as H

PREFIX = '/' + A.CASE + '/'
LOGIN = b'\xef\xbb\xbf  <!DOCTYPE html><html><title>Login</title></html>'
# Target after optional redirect, status, MIME, response bytes (None = real MP4 prefix), allow.
CASES = {
    'login': ('login?next=film', 200, 'text/html; charset=UTF-8', LOGIN, False),
    'inline': ('', 200, 'TeXt/HtMl ; Charset=utf-8', b'OK', False),
    'range': ('', 206, 'Text/HTML;charset=utf-8', b'<!', False),
    'xhtml': ('signin', 206, 'Application/XHTML+XML; charset=utf-8', b'<?', False),
    'missing-html': ('', 200, '', LOGIN, False),
    'generic-html': ('auth', 200, 'application/octet-stream', b' \n<HTML lang="de">', False),
    'contradiction': ('', 200, 'video/mp4', b'<form method="post">', False),
    'fragment': ('', 200, '', b'<p>Fehler</p>', False),
    'spaced': ('', 200, 'video/mp4', b' ' * 1100 + b'<html>', False),
    'problem': ('', 206, 'Application/Problem+JSON; charset=UTF-8', b'xx', False),
    'json': ('', 200, 'application/json', b'{"error":"login"}', False),
    'json-no-type': ('', 200, '', b' \t[{"error":1}]', False),
    'text': ('', 200, 'text/plain', b'Zugriff verweigert', False),
    'text-hidden': ('', 200, 'video/mp4', b'Access denied', False),
    'tiny-markup': ('', 206, '', b'<!', False),
    'wrong-type-media': ('stream', 206, 'text/plain', None, True),
    'playlist': ('stream', 200, 'text/plain', b'#EXTM3U\n#EXTINF:2,\npart.ts\n#EXT-X-ENDLIST', True),
    'media': ('', 206, 'video/mp4', None, True),
    'no-type': ('stream', 206, '', None, True),
    'binary': ('stream', 206, 'application/octet-stream', None, True),
}


class Server(A.Server):
    def do_GET(self):
        target, status, mime, body, _ = CASES[self.server.mode]
        if self.path not in (PREFIX + A.PLAYLIST, PREFIX + target) or self.headers.get('Range') != 'bytes=0-1':
            return super().do_GET()
        with H.LOCK:
            self.server.hits.append((self.path, 'demo=' in self.headers.get('Cookie', '')))
        if target and self.path != PREFIX + target:
            return self.send(302, b'', {'Location': PREFIX + target})
        headers = {'Content-Type': mime} if mime else {}
        if status == 206:
            size = len(H.MEDIA['red.mp4']) if body is None else 5000
            headers['Content-Range'] = 'bytes 0-1/%d' % size
        self.send(status, H.MEDIA['red.mp4'][:2] if body is None else body, headers)


def case(ctx, sw, server, mode):
    target, status, _, _, allow = CASES[mode]
    pg = ctx.pages[0]
    server.mode, server.hits = mode, []
    sw.evaluate("""() => {
      self.orders = 0;
      chrome.runtime.onConnect.addListener(p => p.onMessage.addListener(m => {
        if (m.t === 'req' && m.purpose === 'player-resolve') orders++;
      }));
    }""")
    intents, workers = [], []
    cdp = C._cdp(pg)
    cdp.send('Network.enable')

    def observe(event):
        url = event['request']['url']
        if url.startswith('intent:'):
            intents.append(url.split('#Intent')[0].replace('intent:', 'http:', 1))

    cdp.on('Network.requestWillBeSent', observe)
    ctx.on('request', lambda req: workers.append(req.url) if req.service_worker and PREFIX in req.url else None)
    H.LOG.clear()
    pg.goto(H.W + PREFIX + 'view')
    pg.wait_for_function('v.currentTime > 1 && v.readyState >= 3')
    pg.evaluate('v.muted = false')
    pg.wait_for_timeout(1400)
    if not C.real_tap(pg) or H.frame(pg) != 'rot':
        return C.invalid(mode, 'Kontrollierte Wiedergabe fehlt')
    pg.wait_for_timeout(700)
    if not U.click(pg, 'Mehr'):
        return C.invalid(mode, 'Menü fehlt')
    pg.wait_for_timeout(400)
    point = A.app_item(pg)
    if not point or not any(r['path'] == 'part.ts' and not r['cookie'] for r in H.LOG):
        return C.invalid(mode, 'App-Auswahl oder anonyme Folge fehlt')
    C.check(mode + ' vor Wahl', not (workers or intents or server.hits or sw.evaluate('orders')))
    start = len(H.LOG)
    pg.mouse.click(*point)
    pg.wait_for_timeout(700)
    toast = U.kadri(pg).get('toast') or {}
    pg.wait_for_timeout(1750)  # includes second intent attempt
    orders = sw.evaluate('orders')
    paths = [PREFIX + A.PLAYLIST] + ([PREFIX + target] if target else [])
    expected = [H.W + p for p in paths]
    player = bool(U.kadri(pg).get('vp'))
    interactive = player and bool(U.click(pg, 'Mehr'))
    notice = toast.get('text', '') if toast.get('on') else ''
    print('OBS', json.dumps(dict(case=mode, status=status, orders=orders, workers=len(workers),
                                 http=len(server.hits), intents=len(intents), player=player,
                                 interactive=interactive, notice=notice), ensure_ascii=False))
    C.check(mode + ' Netz', orders == 1 and workers == expected and server.hits == [(p, True) for p in paths]
            and all(r['role'] == 'hls' and not r['cookie'] for r in H.LOG[start:]))
    C.check(mode + ' Ziel', (set(intents) == {expected[-1]} and len(intents) <= 2) if allow else not intents)
    C.check(mode + ' Player', not player if allow else interactive)
    if not allow:
        C.check(mode + ' Hinweis', 'nicht geöffnet' in notice or 'not opened' in notice)


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'} or not H.media():
        return C.invalid('Aufbau', 'Loopback und Medien erforderlich')
    with http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with C.sync_playwright() as pw:
                for mode in CASES:
                    ctx, sw, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1',
                        '--no-proxy-server', '--unsafely-treat-insecure-origin-as-secure=' + ','.join(H.BASE.values())])
                    try:
                        ctx.add_cookies([dict(url=url, name='demo', value='1') for url in H.BASE.values()])
                        case(ctx, sw, server, mode)
                    finally:
                        ctx.close()
        finally:
            server.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
