"""Verlauf bei offenem Player im Vollbild: Anker-Sprünge der Seite lassen ihn offen, „Zurück“ schließt nur ihn.
Echte Bedienung, geschlossener Chromium-Bau, nur Loopback."""
import http.server
import os
from pathlib import Path
import socket
import threading

import common as C
import h2c_ui as U
from test_media_identity_ext import H, tap, ready
from test_stream_binding_ext import Server

PUSH = "history.pushState({}, '', '/view/new?p=2')"
# fall: (Schritte der Seite, danach „Zurück“ des Browsers, Player offen)
CASES = {
    'Anker': (["location.hash = 'a'"], False, True),
    'Anker nach replaceState': (["history.replaceState({}, '', '?q=3')", "location.hash = 'b'"], False, True),
    'Anker nach pushState': ([PUSH, "location.hash = 'c'"], False, True),
    'Anker ersetzt': (["location.replace('#d')"], False, True),
    'Zurück nach pushState': ([PUSH], True, False),
    'Zurück nach Anker': (["location.hash = 'e'"], True, False),
}


def case(pg, name):
    steps, back, stays = CASES[name]
    pg.goto(H.W + '/page/global')
    pg.evaluate("start('a')")
    pg.evaluate("window.v = document.getElementById('v')")
    ready(pg)
    tap(pg)
    pg.wait_for_timeout(1200)
    if not U.kadri(pg).get('main') or not pg.evaluate('!!document.fullscreenElement'):
        return C.invalid(name, 'Player nicht im Vollbild')
    for step in steps:
        pg.evaluate(step)
        pg.wait_for_timeout(400)
    if back:
        pg.evaluate('window.__same = true')
        pg.go_back()
    pg.wait_for_timeout(1200)
    if back and not pg.evaluate('window.__same === true'):
        return C.check(name + ': Seite bleibt', False, pg.url)
    is_open = bool(U.kadri(pg).get('main'))
    C.check(name + (': Player bleibt offen' if stays else ': Player schließt, Seite bleibt'), is_open == stays, is_open)


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        return C.invalid('Loopback erforderlich')
    media = Path(os.environ['KADRI_HLS_FIXTURES'])
    with http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server) as srv, C.sync_playwright() as pw:
        srv.hls = (Path(__file__).resolve().parents[1] / 'vendor/hls.min.js').read_bytes()
        srv.media = {'/' + str(p.relative_to(media)): p.read_bytes() for p in media.glob('a/*')}
        srv.hits, srv.extra = [], {}
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        ctx, _, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                            '--unsafely-treat-insecure-origin-as-secure=' + H.W])
        try:
            for name in CASES:
                pg = ctx.new_page()
                try:
                    case(pg, name)
                except Exception as err:
                    C.invalid(name, type(err).__name__ + ' ' + str(err)[:160])
                finally:
                    pg.close()
        finally:
            ctx.close()
            srv.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
