"""Observe the desktop Helper's actual stream plan and transfer after a competing preload."""
import http.server
import os
from pathlib import Path
import socket
import tempfile
import threading
from unittest.mock import patch

import common as C
import h2c_ui as U
from test_media_identity_ext import Server, H, ready, tap, close, menu, pick


class Monitor(Server):
    def do_GET(self):
        if self.headers.get('Sec-Fetch-Dest') is None:
            private = any(self.headers.get(k) for k in ('Cookie', 'Authorization'))
            self.server.orders.append((self.path, private, self.headers.get('Referer', '')))
        elif self.headers.get('Cookie'):
            self.server.session = True
        super().do_GET()


def wait_item(pg, text):
    for _ in range(32):
        pg.wait_for_timeout(250)
        for label in menu(pg):
            if text in label:
                return label
    return ''


def measure(pg, srv, helper):
    pg.goto(H.W + '/view')
    pg.evaluate("select('a')")
    ready(pg)
    tap(pg)
    close(pg)
    pg.evaluate("""async () => {
        for (const f of ['index.m3u8','hi.m3u8','audio.m3u8','hi00.ts','audio00.ts'])
            await (await fetch('/b/'+f)).arrayBuffer();
        history.replaceState({}, '', '/view/change?q=2');
        await v.play();
    }""")
    ready(pg)
    tap(pg)
    frame = U.frame_now(pg) or {}
    C.check('A sichtbar, B einschließlich Ton vorgeladen', U.color(frame.get('rgb')) == 'rot'
            and '/b/audio00.ts' in srv.hits and '/b/hi00.ts' in srv.hits and srv.session)
    U.click(pg, 'Herunterladen (z. B. mit YTDLnis)')
    item = wait_item(pg, 'Stream mit Kadri Helper herunterladen')
    C.check('Kein Auftrag vor der Wahl', not srv.orders)
    if not item or not pick(pg, item):
        return C.check('Streamangebot', False)
    quality = wait_item(pg, '180p')
    plan = [url for url, _, _ in srv.orders]
    C.check('Nur A geplant, noch keine Segmente', plan and plan[0] == '/a/index.m3u8'
            and all(p.startswith('/a/') and p.endswith('.m3u8') for p in plan), len(plan))
    if not quality or not pick(pg, quality):
        return C.check('Auswahl 180p', False)
    for _ in range(100):
        pg.wait_for_timeout(200)
        if helper.cmd('dl-files') != 'FILES':
            break
    files = list((Path(helper.state)/'downloads').glob('*.mp4'))
    paths = {p for p, _, _ in srv.orders}
    segments = {p for p in paths if p.endswith('.ts')}
    wanted = {p for p in srv.media if p.endswith('.ts') and p.startswith(('/a/audio', '/a/lo'))}
    C.check('Nur A, genau die gewählte Stufe und vollständige Tonspur',
            segments == wanted and len(wanted) > 1 and all(p.startswith('/a/') for p in paths),
            [len(segments), len(wanted)])
    C.check('Keine Seitenanmeldedaten', bool(paths) and not any(secret for _, secret, _ in srv.orders))
    C.check('Referer höchstens Herkunft', all(ref in ('', H.W+'/') for _, _, ref in srv.orders),
            [sum(bool(ref) for _, _, ref in srv.orders), len(srv.orders)])
    C.check('Genau eine Datei im Desktop-Harness', len(files) == 1 and files[0].stat().st_size > 0)


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        return C.invalid('Loopback erforderlich')
    folder = Path(os.environ['KADRI_HLS_FIXTURES'])
    with tempfile.TemporaryDirectory() as tmp, http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Monitor) as srv:
        srv.hls = (Path(__file__).resolve().parents[1] / 'vendor/hls.min.js').read_bytes()
        srv.media = {'/'+str(p.relative_to(folder)): p.read_bytes() for p in folder.glob('[ab]/*')}
        srv.hits, srv.orders, srv.session = [], [], False
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        hosts = Path(tmp)/'hosts'
        hosts.write_text('127.0.0.1 localhost www.kadri-a.test\n')
        with patch.dict(os.environ, JAVA_TOOL_OPTIONS='-Djdk.net.hosts.file='+str(hosts)):
            helper = C.ChannelHelper()
        try:
            helper.cmd('downloads %d' % H.P)
            helper.cmd('hls on')
            with C.sync_playwright() as pw:
                ctx, sw, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                                     '--unsafely-treat-insecure-origin-as-secure='+H.W])
                try:
                    if not C.pair_helper(ctx, sw.url.split('/')[2], helper):
                        return C.invalid('Kopplung')
                    ctx.add_cookies([dict(url=H.W, name='demo', value='1')])
                    measure(ctx.new_page(), srv, helper)
                finally:
                    ctx.close()
        finally:
            helper.stop()
            srv.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
