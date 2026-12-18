"""Zusatzbeobachter für den unveränderten N-Prüfer. Nur Klassen und Zähler."""
import collections
import http.server
import json
import re
import runpy
import common

launch = common.launch
tap = common.real_tap
live = set()
counts = collections.Counter()


def observe(p, *args, **kwargs):
    ctx, sw, path = launch(p, *args, **kwargs)
    pg = ctx.pages[0]
    net = ctx.new_cdp_session(pg)
    net.send('Network.enable')

    def event(e):
        m = re.search(r'/c/([A-Z]\w*)-(\d+-\d+)/([a-z-]+)', e['request']['url'])
        if m:
            case, _, name = m.groups()
            part = name if name in ('a', 'b', 't') else 'rest'
            key = (case, 'tap' if case in live else 'pre', e['type'], part)
            counts['/'.join(key)] += 1
    net.on('Network.requestWillBeSent', event)
    return ctx, sw, path


def act(pg):
    live.add(pg.url.split('?')[-1].split('-')[0])
    return tap(pg)


parse = http.server.BaseHTTPRequestHandler.parse_request


def headers(handler):
    ok = parse(handler)
    if ok:
        m = re.match(r'/c/([A-Z]\w*)-.*?/a\.',handler.path)
        h = handler.headers
        if m and h.get('Sec-Fetch-Dest')=='empty' and h.get('Sec-Fetch-Site')=='none':
            rg = h.get('Range')
            kind = '4k' if rg=='bytes=0-4095' else '2B' if rg=='bytes=0-1' else 'range' if rg else 'full'
            print('BG',m.group(1),kind,bool(h.get('Cookie')),flush=True)
    return ok


http.server.BaseHTTPRequestHandler.parse_request = headers
common.launch = observe
common.real_tap = act
try:
    runpy.run_path('tests/test_h2c_no_native_ext.py', run_name='__main__')
finally:
    print('CDP', json.dumps(counts, sort_keys=True))
