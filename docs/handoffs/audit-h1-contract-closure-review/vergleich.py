"""Lokale Abnahme mit den vorhandenen UI-Fixtures. Aus dem Repository mit PYTHONPATH=tests."""
import os
import socket
import sys
from urllib.parse import quote, urlsplit

if not __debug__ or [n for _, n in socket.if_nameindex()] != ['lo']:
    raise SystemExit('Nur im isolierten Loopback-Netz mit aktiven Assertions ausführen.')

import common as C
import test_h1c_download_contract_ext as T
from test_h1c_download_contract_ext import S

ARGS = ['--host-resolver-rules=MAP * 127.0.0.1', '--ignore-certificate-errors', '--no-proxy-server']


def setup(p):
    ctx, sw, _ = C.launch(p, extra_args=ARGS)
    assert sw and sw.evaluate(T.OBS_ON)
    return ctx, sw, ctx.pages[0]


def cookie(ctx, host):
    ctx.add_cookies([dict(name='fixture', value='1', url='https://' + host + ':8443/',
                          secure=True, sameSite='Lax')])
    assert any(x['name'] == 'fixture' for x in ctx.cookies('https://' + host + ':8443/'))


def sites(p, label):
    ctx, sw, pg = setup(p)
    try:
        for i, suffix in enumerate(('abc.de', 'eu.org', 'wordpress.com', 'neocities.org',
                                    'tumblr.com', 'glitch.me', 'b-cdn.net')):
            a, b = 'a.' + suffix, 'b.' + suffix
            cookie(ctx, b)
            base = 'https://' + a + ':8443/'
            video = 'https://' + b + ':8443/videos/pair%d.mp4' % i
            sub = 'https://' + b + ':8443/subs/pair%d.vtt' % i
            pg.goto(T.page(base, video) + '&sub=' + quote(sub, safe=''))
            pg.wait_for_function('document.getElementById("v").currentTime > 0.5', timeout=20000)
            assert C.real_tap(pg)
            fr = T.player_frame(pg)
            assert fr and fr == pg.main_frame
            fr.wait_for_timeout(1200)
            start = len(S.LOG)
            fr.evaluate('''() => {const r = document.querySelector('[data-kadri-test]').shadowRoot;
                r.querySelector('.vp').classList.add('ctl');
                r.querySelector('button[aria-label=Untertitel]').click();}''')
            fr.wait_for_timeout(1600)
            fr.evaluate('''() => {const r = document.querySelector('[data-kadri-test]').shadowRoot;
                const m = r.querySelector('.vmenu.on'); if (m) m.classList.remove('on');}''')
            with pg.expect_download(timeout=12000) as dl:
                assert T.hier_speichern(fr)
            assert dl.value.path().read_bytes() == S.CLIP
            fr.wait_for_timeout(700)
            for purpose, url in [('subtitle', sub), ('browser-download', video)]:
                path = urlsplit(url).path
                calls = [o for o in sw.evaluate(T.OBS, path) if o['purpose'] == purpose]
                hits = [r for r in S.since(start, path=path) if not r['range']]
                assert len(calls) == len(hits) == 1 and calls[0]['reply'] == ['head', 'done'], (label, i, purpose, len(calls), len(hits))
                hit = hits[0]
                assert hit['host'] == b and hit['status'] == 200 and not hit['auth']
                sent = 'fixture' in hit['cookies']
                assert sent != calls[0]['effAnon']
                print(label, i, purpose, 'cookie', int(sent))
                C.check(label + ' pair %d ' % i + purpose, sent == (label == 'candidate' and i == 0))
    finally:
        ctx.close()


def redirects(p):
    ctx, sw, pg = setup(p)
    try:
        cookie(ctx, 'cdn.kadri-a.test')
        net = ctx.new_cdp_session(pg)
        net.send('Network.enable')
        events = []
        net.on('Network.requestWillBeSent', lambda ev: events.append((ev['type'], urlsplit(ev['request']['url']).path)))
        for i, click in enumerate((False, True, True, False)):
            fin = T.HCB + 'videos/fin%d.mp4' % i
            v = T.HCA + 'r/start%d?to=' % i + quote(fin, safe='')
            sp, tp = urlsplit(v).path, urlsplit(fin).path
            pg.goto(T.page(T.HA, v))
            pg.wait_for_function('document.getElementById("v").currentTime > 0.5', timeout=20000)
            assert C.real_tap(pg)
            fr = T.player_frame(pg)
            assert fr
            fr.wait_for_timeout(1200)
            start, e = len(S.LOG), len(events)
            if click:
                assert T.hier_speichern(fr)
            fr.wait_for_timeout(6500)
            obs = [o for o in sw.evaluate(T.OBS, sp) if o['purpose'] == 'browser-download']
            hits = S.since(start, path=sp)
            targets = S.since(start, path=tp)
            full = [r for r in hits if not r['range']]
            types = [typ for typ, path in events[e:] if path == tp]
            print('redirect', i, 'click', int(click), 'start', [(r['range'], r['dest'], r['mode']) for r in hits],
                  'target', [(r['range'], r['dest'], r['mode']) for r in targets], 'CDP', types, 'downloads requested', len(obs))
            C.check('redirect %d start' % i, len(full) == len(obs) == int(click) and
                    (not click or ('fixture' in full[0]['cookies'] and len(obs[0]['reply']) == 1 and obs[0]['reply'][0].endswith('|boundary'))))
            C.check('redirect %d target' % i, len(types) == len(targets) > 0 and all(t == 'Media' for t in types)
                    and all(r['dest'] == 'video' and r['mode'] == 'no-cors' and r['range'] for r in targets))
    finally:
        ctx.close()


S.start()
try:
    with C.sync_playwright() as pw:
        if sys.argv[1] == 'range':
            redirects(pw)
        else:
            current = C.EXT
            C.EXT = os.environ['BASE_EXT']
            sites(pw, 'base')
            C.EXT = current
            sites(pw, 'candidate')
finally:
    S.stop()
C.done()
C.shutdown()
raise SystemExit(C.exit_code())
