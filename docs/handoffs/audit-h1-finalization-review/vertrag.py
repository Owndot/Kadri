"""Zusatzmessung zum H1-Audit. Nur im isolierten Loopback-Netz mit den a2-Fixtures aus eb50d21."""
import os
import socket
import time
from pathlib import Path
from a2_common import S, M, R, launch, nav, open_page, send, sync_playwright, tag

if not __debug__ or [name for _, name in socket.if_nameindex()] != ['lo']:
    raise SystemExit('Loopback-Netz und aktive Assertions erforderlich')
ext = Path(os.environ['A2_EXT']).resolve()
assert (ext/'background.js').read_bytes() == (ext.parent/'chrome/background.js').read_bytes()
purposes = ('subtitle', 'player-resolve', 'attachment-probe', 'browser-download', 'helper-pull', 'diagnose')
rows = []
conflicts = []


def site(h):
    return 'https://' + h + ':28443'


def anonymous(hits):
    return len(hits) == 1 and not any(hits[0][k] for k in ('cookies', 'auth', 'pauth'))


def exercise(ctx, doc, target, path):
    a, b = site(doc), site(target)
    nav(ctx, a + '/hc')
    nav(ctx, b + '/hc')
    if path == '/b':
        # Authentifizierte Kontrollnavigation ausschließlich zum lokalen Testserver.
        nav(ctx, b.replace('://', '://' + S.USER + ':' + S.PASS + '@') + '/b')
    ctl = tag()
    nav(ctx, M(b, ctl, path))
    h = S.by(ctl)
    assert len(h) == 1 and 'tgt_lax' in h[0]['cookies'] and (path != '/b' or h[0]['auth'])
    pg = open_page(ctx, a)
    assert pg
    for purpose in purposes:
        for anon in (False, True):
            start, end = tag(), tag()
            r = send(pg, R(a, M(b, end, path), start), purpose, anon)
            time.sleep(0.3)
            x, y = S.by(start), S.by(end)
            if anon:
                assert anonymous(x) and anonymous(y) and r.get('status') == (401 if path == '/b' else 200)
            else:
                assert not x and not y and set(r) == {'id', 'error'}
                assert r['error'] == 'nicht erlaubt: Sitzungsgrenze nicht darstellbar'
            rows.append(('anonymous' if anon else 'refused', start, end))
    pg.close()


def direct(ctx):
    a, b = site('www.kadri-a.test'), site('www.kadri-b.test')
    for host in (a, b):
        nav(ctx, host + '/hc')
    pg = open_page(ctx, a)
    assert pg
    for purpose in purposes + ('unknown', ''):
        for to in (a, b):
            key = tag()
            r = send(pg, M(to, key), purpose, False)
            hits = S.by(key)
            if to == b and purpose == 'diagnose':
                assert not hits and r.get('error') == 'nicht erlaubt: keine Sitzung in diesem Kontext'
                label = 'refused'
            else:
                assert r.get('status') == 200 and S.MARK + key in r.get('text', '')
                if to == a and purpose in purposes:
                    assert len(hits) == 1 and 'tgt_lax' in hits[0]['cookies']
                    label = 'session'
                else:
                    assert anonymous(hits)
                    label = 'anonymous'
            if label == 'anonymous':
                conflicts.append(('direct', purpose or 'empty', 'own' if to == a else 'foreign'))
            print('direct', purpose or 'empty', 'own' if to == a else 'foreign', label)
            rows.append((label, key, None))
    for value in (None, 0, 'false'):
        key = tag()
        r = send(pg, M(a, key), 'subtitle', value)
        hits = S.by(key)
        assert r.get('status') == 200 and len(hits) == 1
        assert anonymous(hits) if value == 'false' else 'tgt_lax' in hits[0]['cookies']
        print('prelude', 'missing' if value is None else repr(value), 'anonymous' if anonymous(hits) else 'session')
    pg.close()
    pg = open_page(ctx, site('a.eu.org'))
    assert pg
    nav(ctx, site('b.eu.org') + '/hc')
    for purpose in ('subtitle', 'browser-download'):
        key = tag()
        r = send(pg, M(site('b.eu.org'), key), purpose, False)
        assert anonymous(S.by(key)) and r.get('status') == 200 and S.MARK + key in r.get('text', '')
        conflicts.append(('split', purpose, 'foreign'))
        rows.append(('anonymous', key, None))
    pg.close()


S.start(os.environ['A2_CERTS'])
with sync_playwright() as p:
    ctx, _ = launch(p, str(ext))
    try:
        for case in [('github.io', 'x.github.io', '/m'), ('s3.amazonaws.com', 'evil.s3.amazonaws.com', '/m'),
                     ('s3.amazonaws.com', 'victim.s3.amazonaws.com', '/b')]:
            exercise(ctx, *case)
            print('redirect', case[0], case[2], '6 refused, 6 anonymous controls')
        direct(ctx)
        time.sleep(1)
        for label, key, end in rows:
            assert len(S.by(key)) == int(label != 'refused')
            if end:
                assert len(S.by(end)) == int(label != 'refused')
        print('Observed', len(rows), 'cases plus 3 prelude checks')
        print('Unexpected anonymous responses to false', len(conflicts))
    finally:
        ctx.close()
if conflicts:
    raise SystemExit(1)
