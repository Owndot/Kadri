"""Real product UI on one page. Two posts share an element and duration, never a master."""
import http.server
import os
from pathlib import Path
import socket
import tempfile
import threading
import time

import common as C
import h2c_ui as U
import hls_reopen_fixture
import test_h2c_hls_session_ext as H

PAGE = b'''<!doctype html><meta charset=utf-8><body style="margin:0">
<video id=v autoplay loop playsinline muted style="width:100%;height:225px"></video>
<script>
window.selectPost = async path => {
  const pageFetch = u => fetch(u,{headers:{'X-Page':'1'}});
  await (await pageFetch(path)).arrayBuffer();
  const b = await (await pageFetch(path.slice(0,3)+'original')).blob();
  v.replaceChildren(...[URL.createObjectURL(b),path].map(src=>Object.assign(document.createElement('source'),{src})));
  v.load(); await v.play();
};
</script>'''


class Server(H.Srv):
    def do_GET(self):
        if self.path == '/view':
            return self.send(200, PAGE, {'Content-Type': 'text/html'})
        path = self.path
        page = self.headers.get('X-Page')
        role = 'page' if page else 'native' if self.headers.get('Sec-Fetch-Dest') in ('video', 'audio') else 'load'
        self.server.log.append((role, path))
        if path == '/a/show.mp4':
            # HLS under .mp4, only identified by the player's own probe.
            if page:
                return self.send(200, b'fixture', {'Content-Type': 'application/octet-stream'})
            path = '/a/index.m3u8'
        if path.endswith('/original'):
            path = path[:-8] + 'source.mp4'
        if path not in self.server.files:
            return self.send(404, b'', {})
        body = self.server.files[path]
        headers = {'Content-Type': 'video/mp4' if path.endswith('.mp4') else
                   'application/vnd.apple.mpegurl' if path.endswith('.m3u8') else 'video/mp2t'}
        rg = self.headers.get('Range')
        if rg in ('bytes=0-1', 'bytes=0-4095'):
            end = min(len(body) - 1, int(rg.split('-')[1]))
            headers['Content-Range'] = f'bytes 0-{end}/{len(body)}'
            return self.send(206, body[:end + 1], headers)
        self.send(200, body, headers)


def menu(pg):
    cdp = C._cdp(pg)
    root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    items = {}
    for node in C._find(root, lambda x: x.get('nodeName') == 'BUTTON', []):
        at = node.get('attributes', [])
        if 'menuitemradio' in at:
            key = (node.get('children') or [{}])[0].get('nodeValue')
        elif 'menuitem' in at and 'aria-label' in at:   # Knopf und kleine Ziele des Download-Blatts
            key = at[at.index('aria-label') + 1]
        else:
            continue
        if key:
            items[key] = node['nodeId']
    return items


def pick(pg, key):
    node = menu(pg).get(key)
    if not node:
        return False
    s = C._cdp(pg)
    s.send('DOM.scrollIntoViewIfNeeded', {'nodeId': node})
    pg.wait_for_timeout(200)
    q = s.send('DOM.getBoxModel', {'nodeId': node})['model']['border']
    pg.mouse.click(sum(q[0::2]) / 4, sum(q[1::2]) / 4)
    pg.wait_for_timeout(400)
    return True


def observe(pg, server, intents, path, label, action):
    direct = path.endswith('direkt.m3u8')
    pg.evaluate('v.play()')
    pg.wait_for_function('v.currentTime>0.8 && v.readyState>=3')
    pg.evaluate('v.muted=false')
    pg.wait_for_timeout(1200)
    intents.clear()
    idx = len(server.log)
    if not C.real_tap(pg):
        return C.invalid(label, 'Tipp fehlt')
    rgb = H.frame(pg)
    audio = (U.kadri(pg).get('main') or {}).get('ab', 0)
    pg.wait_for_timeout(2300)  # includes the normal preview warm-up
    main = U.kadri(pg).get('main') or {}
    until = time.monotonic() + 10
    while main.get('muted') and time.monotonic() < until:
        pg.wait_for_timeout(250)
        main = U.kadri(pg).get('main') or {}
    requests = [p for role, p in server.log[idx:] if role == 'load']
    C.check(label + ' Einstiegsadresse', bool(requests) and requests[0] == path
            and all(p.startswith(path[:3]) for p in requests)
            and not any(role == 'native' for role, _ in server.log[idx:]), requests[:5])
    C.check(label + ' Bild', rgb == ('rot' if path.startswith('/a/') else 'blau'))
    C.check(label + ' Ton', main.get('ab', 0) > audio and not main.get('muted') and main.get('vol', 0) > 0
            and (direct or path[:3] + 'audio.m3u8' in requests), (audio, main.get('ab'), main.get('muted')))
    if not U.click(pg, 'Mehr'):
        return C.invalid(label, 'Menü fehlt')
    pg.wait_for_timeout(400)
    quality = pick(pg, 'Qualität')
    if direct:
        C.check(label + ' keine erfundene Qualität', not quality)
    else:
        C.check(label + ' beide Stufen', quality and {'180p', '360p', 'Automatisch'} <= menu(pg).keys())
    if quality:
        before = (U.kadri(pg).get('main') or {}).get('t')
        changed = time.monotonic()
        low = pick(pg, '180p')
        until = time.monotonic() + 6
        while low and time.monotonic() < until:
            if (U.kadri(pg).get('main') or {}).get('w') == 320:
                break
            pg.wait_for_timeout(150)
        C.check(label + ' manuell 180p', low and (U.kadri(pg).get('main') or {}).get('w') == 320)
        after = (U.kadri(pg).get('main') or {}).get('t')
        C.check(label + ' Position beim Stufenwechsel', before is not None and after is not None and
                before - .6 <= after <= before + time.monotonic() - changed + .6, [before, after])
        U.click(pg, 'Mehr')
        pg.wait_for_timeout(400)
    C.check(label + ' kein automatischer Intent', not intents)
    if action == 'app':
        if not pick(pg, 'In App öffnen'):
            return C.invalid(label, 'App-Eintrag fehlt')
        pg.wait_for_timeout(1500)
        C.check(label + ' App-Ziel', 1 <= len(intents) <= 2 and set(intents) == {H.W + path}, intents)
    else:
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(450)
        if U.kadri(pg).get('vp'):
            U.click(pg, 'Schließen')
        pg.wait_for_timeout(600)
    C.check(label + ' geschlossen', not U.kadri(pg).get('vp'))


def run(pg, server, path, label):
    pg.goto(H.W + '/view')
    intents = []
    cdp = C._cdp(pg)
    cdp.send('Network.enable')

    def request(event):
        url = event['request']['url']
        if url.startswith('intent:'):
            intents.append(url.split('#Intent')[0].replace('intent:', 'http:', 1))

    cdp.on('Network.requestWillBeSent', request)
    if label == 'B':
        pg.evaluate('p=>selectPost(p)', '/a/index.m3u8')
        observe(pg, server, intents, '/a/index.m3u8', 'Vor B', 'close')
    pg.evaluate('p=>selectPost(p)', path)
    if label == 'A':
        observe(pg, server, intents, path, label, 'close')
    observe(pg, server, intents, path, 'A neu' if label == 'A' else label, 'app')


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        return C.invalid('Aufbau', 'Loopback nötig')
    with tempfile.TemporaryDirectory() as tmp, http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server) as srv:
        folder = Path(os.environ.get('KADRI_HLS_FIXTURES', tmp))
        if 'KADRI_HLS_FIXTURES' not in os.environ:
            hls_reopen_fixture.generate(folder)
        srv.files = {'/' + str(p.relative_to(folder)): p.read_bytes() for p in folder.glob('[ab]/*')
                     if p.suffix in ('.m3u8', '.mp4', '.ts')}
        srv.log = []
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with C.sync_playwright() as pw:
                ctx, _, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1',
                    '--no-proxy-server', '--unsafely-treat-insecure-origin-as-secure=' + H.W])
                try:
                    for path, label in [('/a/show.mp4', 'A'), ('/b/index.m3u8', 'B'), ('/a/direkt.m3u8', 'Direkt')]:
                        pg = ctx.new_page()
                        run(pg, srv, path, label)
                        pg.close()
                finally:
                    ctx.close()
        finally:
            srv.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
