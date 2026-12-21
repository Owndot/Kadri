"""B-1: Serverfenster vor und nach dem zweiten Tipp getrennt, lokaler Produktbau."""
import socket
from urllib.parse import quote

import auth_probe_servers as S
import common as C
import h2c_ui as U

BASE = 'http://www.kadri-a.test:8791/page?src='
CDN = 'http://cdn.kadri-a.test:8791'
PATH = '/sw2/t2late.mp4'


def snapshot(start):
    # Originaldefinition aus test_p0a_auth_nogo_ext.native. Keine URLs oder Cookies ausgeben.
    rows = [e for e in S.LOG[start:] if e['path'] == PATH and not e['helper']]
    return dict(native=sum(e['origin'] == 'none' and e['range'] != 'bytes=0-1' for e in rows),
                ext=sum(e['origin'] == 'ext' for e in rows),
                origin=sum(e['origin'] == 'page' for e in rows))


def trial(ctx, click):
    pg = ctx.pages[0]
    page = BASE + quote(CDN + PATH + '?ext=delay&ms=4000', safe='')
    ctx.add_cookies([dict(name=n, value='1', domain='.kadri-a.test', path='/') for n in ('lax', 'sess2')])
    pg.goto(page)
    pg.wait_for_function('v.currentTime > 0.8')
    pg.evaluate('v.muted = false')
    if click and not C.real_tap(pg):
        raise RuntimeError('Tipp A')
    pg.wait_for_timeout(1000)
    ctx.clear_cookies(name='sess2')
    start = len(S.LOG)
    pg.goto(page + '&mark=' + quote(CDN + '/v2/t2late.m3u8', safe=''))
    pg.wait_for_function('window.marked === true && v.currentTime > 0.8')
    pg.evaluate('v.muted = false')
    before = snapshot(start)
    start = len(S.LOG)
    if click and not C.real_tap(pg):
        raise RuntimeError('Tipp B')
    pg.wait_for_timeout(7000)
    after = snapshot(start)
    print('Klick', click, 'vor Tipp B', before, 'danach', after,
          'Kadri-Netzquelle', (U.kadri(pg).get('main') or {}).get('src') in ('http', 'https'))
    C.check('Originalabruf vor zweiter Aktion, kein nativer Abruf danach (Tipp %s)' % click,
            before['native'] > 0 and not before['ext'] and after['native'] == after['ext'] == 0
            and after['origin'] == int(click)
            and (U.kadri(pg).get('main') or {}).get('src') not in ('http', 'https'))


if __name__ == '__main__':
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        raise RuntimeError('Nur Loopback')
    S.start()
    try:
        with C.sync_playwright() as p:
            for tap in (False, True):
                ctx, _, _ = C.launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server'])
                try:
                    trial(ctx, tap)
                finally:
                    ctx.close()
    finally:
        S.stop()
        C.shutdown()
    C.done()
    raise SystemExit(C.exit_code())
