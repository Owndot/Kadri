"""Nur im isolierten Loopback-Netz. Je Aufruf ein Fall mit eigenem Profil."""
import http.server
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

import common as C
import h2c_ui as U

assert {n for _, n in socket.if_nameindex()} == {'lo'}
case = sys.argv[1]
assert case in ('initial','same','repeat','full', 'master', 'variant', 'segment', 'fresh', 'guest', 'open', 'overlap', 'cache')
# Synthetische Kennung für den Qualitätsadapter. Keine DNS-Abfrage.
W = 'http://www.fixture-4-j236jv.org:8788'
B = 'http://cdn.kadri-b.test:8788'
root = Path(os.environ['TMPDIR'])
media = {(c, ext): (root / (('kadri-h2c-' + c + '-v1.mp4') if ext == 'mp4' else c + '.ts')).read_bytes()
         for c in ('red', 'blue') for ext in ('mp4', 'ts')}
hls = case in ('master', 'variant', 'segment', 'fresh')
master = (B if case in ('variant', 'segment') else W) + '/master.m3u8'
variant = (B if case == 'segment' else W) + '/level.m3u8'
guest = B + '/film.mp4'
end = W + '/end.mp4'
hold = W + '/hold.mp4'
choices = {
    'guest': [guest, end], 'open': [W + '/first.mp4', hold, end],
    'overlap': [guest, hold, end], 'cache': [guest, end], 'repeat': [guest,end], 'same': [guest,end], 'initial': [hold,end], 'fresh': []
}.get(case, [guest])
rows = []
release = threading.Event()
held = threading.Event()
sent = threading.Event()
zero = time.monotonic()


def ms():
    return round(1000 * (time.monotonic() - zero))


class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def emit(self, code, data=b'', mime='video/mp4', **extra):
        try:
            self.send_response(code)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Type', mime)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Expose-Headers', 'Content-Range')
            for k, v in extra.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass

    def do_OPTIONS(self):
        self.emit(204, **{'Access-Control-Allow-Headers': 'Range, X-Page, If-Range'})

    def do_GET(self):
        key = self.path[1:].split('.')[0]
        if key == 'view':
            page = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
            <body style="margin:0"><video id=v autoplay muted loop playsinline style="width:100%;height:225px"></video>
            <script type="application/json" id="api">{"videoUrl":"ORIGIN/get_media"}</script>
            <script>(async()=>{
              const pageFetch=u=>fetch(u,{headers:{'X-Page':'1'}});
              if (HLS) await (await pageFetch("MASTER")).text();
              v.src=URL.createObjectURL(await (await pageFetch("blobdata")).blob());
              await v.play()
            })()</script>""".replace('ORIGIN', W).replace('HLS', json.dumps(hls)).replace('MASTER', master if hls else 'unused')
            return self.emit(200, page.encode(), 'text/html')
        if key not in ('get_media','again','end','film','hold','first','master','level','part','blobdata'):
            return self.emit(404)
        rg = self.headers.get('Range', '')
        native = self.headers.get('Sec-Fetch-Dest') in ('audio','video')
        role = ('page' if self.headers.get('X-Page') else 'native' if native else
                'probe' if rg == 'bytes=0-4095' else 'resolve' if rg == 'bytes=0-1' else
                'ctl' if rg else 'adapter' if key in ('get_media','again') else 'hls')
        login = bool(self.headers.get('Cookie'))
        host = 'W' if 'http://' + self.headers['Host'] == W else 'B'
        row = [ms(), host, key, role, int(login), 0]
        rows.append(row)

        def reply(code, *args, **kw):
            row[5] = code
            self.emit(code, *args, **kw)
            if (key == 'hold' and held.is_set() and not sent.is_set()) or (case == 'same' and key == 'end' and not login):
                row.append(ms())
                sent.set()

        if key in ('get_media','again'):
            items = choices if key == 'get_media' else [end]
            data = [dict(videoUrl=u, format='mp4', quality=[1080,720,360][i]) for i,u in enumerate(items)]
            return reply(200, json.dumps(data).encode(), 'application/json')
        if key == 'master':
            text = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=320x180\n' + variant + '\n'
            return reply(200, text.encode(), 'application/vnd.apple.mpegurl')
        if key == 'level':
            text = '#EXTM3U\n#EXT-X-TARGETDURATION:21\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:20,\n' + W + '/part.ts\n#EXT-X-ENDLIST\n'
            return reply(200, text.encode(), 'application/vnd.apple.mpegurl')
        color = 'blue' if login and role != 'page' else 'red'
        if key == 'part':
            return reply(200, media[color,'ts'], 'video/mp2t')
        if key == 'blobdata':
            return reply(200, media['red','mp4'], 'application/octet-stream')
        if key == 'film' and (hls or case in ('cache','repeat','same')) and role == 'ctl':
            return reply(401)
        if key == 'end' and case in ('cache','repeat','same') and not login:
            if case == 'same':
                held.set()
                release.wait(18)
            return reply(401)
        if key == 'hold' and role == ('ctl' if case in ('open','initial') else 'probe'):
            held.set()
            release.wait(18)
        data = media[color,'mp4']
        if case == 'full' and key == 'film':
            return reply(200, data)
        if not rg:
            return reply(200, data)
        a, b = rg[6:].split('-')
        lo, hi = int(a), min(len(data)-1, int(b or len(data)))
        return reply(206, data[lo:hi+1], **{'Content-Range':f'bytes {lo}-{hi}/{len(data)}'})


def demand(cond, msg):
    if not cond:
        raise ValueError(msg)


def item(pg, label):
    pg.wait_for_timeout(350)
    cdp = C._cdp(pg)
    doc = cdp.send('DOM.getDocument', {'depth':-1, 'pierce':True})['root']
    for n in C._find(doc, lambda x: x.get('nodeName')=='BUTTON', []):
        if 'menuitemradio' not in n.get('attributes', []):
            continue
        if (n.get('children') or [{}])[0].get('nodeValue') != label:
            continue
        q = cdp.send('DOM.getBoxModel', {'nodeId':n['nodeId']})['model']['border']
        pg.mouse.click(sum(q[::2])/4, sum(q[1::2])/4)
        return
    raise ValueError('Menü ' + label)


def choose(pg, quality):
    demand(U.click(pg, 'Mehr'), 'Mehr')
    item(pg, 'Qualität')
    item(pg, quality)
    print('Klick', ms(), quality)


def frame(pg):
    for _ in range(35):
        pg.wait_for_timeout(150)
        v = U.kadri(pg).get('main') or {}
        if not v.get("paused") and v.get('src') == 'blob' and not v.get('obj') and v.get('rs',0) >= 3 and v.get('t',0) > 0:
            c = U.color((U.frame_now(pg) or {}).get('rgb'))
            if c in ('rot','blau'):
                print('Bild', ms(), c)
                return c
    return '-'


def run(pg):
    pg.goto(W + '/view')
    pg.wait_for_function('v.currentTime>1 && v.readyState>=3',timeout=15000)
    pg.evaluate('v.muted=false')
    pg.wait_for_timeout(1400)
    start = len(rows)
    demand(any(r[2]=='get_media' for r in rows) and all(r[3] in ('adapter','page') for r in rows), 'Vorbereitung')
    if hls:
        kinds = []
        wire = pg.context.new_cdp_session(pg)
        wire.send('Network.enable')

        def observe(event):
            url = event['request']['url']
            for role in ('film.mp4', 'master.m3u8', 'level.m3u8', 'part.ts'):
                if url in (W + '/' + role, B + '/' + role):
                    kinds.append(event['type'] + '/' + role.split('.')[0])
        wire.on('Network.requestWillBeSent', observe)
    print('Auswahl', ms())
    demand(C.real_tap(pg), 'Tipp')
    if case == 'full':
        pg.wait_for_timeout(2200)
        seq = rows[start:]
        demand(seq and seq[0][2:]==["film","probe",0,200],"200")
        C.check("kein zweiter Vollabruf", sum(r[2]=="film" for r in seq)==1)
        C.check("bleibt anonym", not any(r[4] for r in seq))
        return
    if hls:
        pg.wait_for_timeout(2800)
        seq = rows[start:]
        print('CDP', *kinds)
        wire.detach()
        demand([k.split('/')[1] for k in kinds] == [r[2] for r in seq], 'CDP-Zuordnung')
        if case == 'fresh':
            demand([r[2] for r in seq[:3]] == ['master','level','part'], 'HLS-Kette')
            C.check('HLS direkt', all(r[4] for r in seq) and frame(pg)=='blau')
        else:
            demand([r[2:6] for r in seq[:2]] == [['film','probe',0,206],['film','ctl',0,401]], 'MP4 anonym')
            prefix = {'master':[], 'variant':['master'], 'segment':['master','level']}[case]
            demand([r[2] for r in seq[2:2+len(prefix)]] == prefix, 'HLS-Vorlauf')
            C.check('kein Sitzungsversand nach MP4', not any(r[4] for r in seq))
            C.check('Sperre W vor Versand', all(r[1]=='B' for r in seq))
        return
    if case == 'initial':
        demand(held.wait(4), 'erste Anfrage')
        demand(U.click(pg,'Mehr'), 'Mehr')
        pg.wait_for_timeout(350)
        cdp = C._cdp(pg)
        doc = cdp.send('DOM.getDocument', {'depth':-1, 'pierce':True})['root']
        items = [n['children'][0].get('nodeValue') for n in C._find(doc, lambda x:
                 x.get('nodeName')=='BUTTON' and 'menuitemradio' in x.get('attributes', []), [])]
        demand(len(items)>1, 'Menü')
        print('Einträge',len(items),'Qualität', 'Qualität' in items)
        demand('Qualität' not in items, 'Menü bereits aktiv')
        release.set()
        demand(sent.wait(2), 'Antwortversuch')
        C.check('Direkt nach Freigabe', frame(pg)=='blau')
        return
    if case == 'same':
        demand(held.wait(4), 'anonyme Probe')
    elif case in ('cache','repeat'):
        pg.wait_for_timeout(2100)
        demand(any(r[2:6]==['end','probe',0,401] for r in rows[start:]), 'Leerbefund')
    else:
        first = frame(pg)
        demand(first == ('blau' if case == 'open' else 'rot'), 'Startfarbe')
        if case in ('open','overlap'):
            choose(pg, '720p')
            demand(held.wait(3), 'offene erste Anfrage')
        choose(pg, '360p' if case != 'guest' else '720p')
        pg.wait_for_timeout(650)
        demand(any(r[2]=='end' for r in rows[start:]), 'Wechsel')
        if case == 'open':
            release.set()
            demand(sent.wait(2), 'Antwortversuch')
        C.check('Gastwiedergabe nach Qualitätswechsel', frame(pg)=='rot')
    seq = rows[start:]
    cut = next(i for i,r in enumerate(seq) if r[2]=='end') if case=='open' else 0
    C.check('Versandfolge', all(r[4] for r in seq[:cut]) and not any(r[4] for r in seq[cut:]))
    demand(U.click(pg,'Schließen'), 'Schließen')
    pg.wait_for_timeout(800)
    demand(not U.kadri(pg).get('vp'), 'noch offen')
    if case == 'repeat':
        pg.evaluate('v.play()')
        pg.wait_for_timeout(1100)
        mark = len(rows)
        print('Wiederwahl', ms())
        demand(C.real_tap(pg), 'zweiter Gasttipp')
        pg.wait_for_timeout(1800)
        demand(any(r[2:6]==['film','ctl',0,401] for r in rows[mark:]), 'erneute Auswahl')
        C.check('Gasttreffer', all(r[3]!='probe' and not r[4] for r in rows[mark:]))
        demand(U.click(pg,'Schließen'), 'zweites Schließen')
        pg.wait_for_timeout(800)
    pg.evaluate("""u=>{history.pushState(null,'','/view?neu');api.textContent=JSON.stringify({videoUrl:location.origin+'/again/get_media'});
                      v.src=u;v.muted=true;return v.play()}""", end)
    pg.wait_for_timeout(1600)
    pg.evaluate('v.muted=false')
    again = len(rows)
    print('Neuwahl', ms())
    demand(C.real_tap(pg), 'neuer Tipp')
    pg.wait_for_timeout(500)
    if case in ('overlap','same'):
        demand(any(r[2:4]==['end','ctl'] for r in rows[again:]), 'neuer Controller')
        release.set()
        demand(sent.wait(2), 'alte Probe')
    blue = frame(pg)=='blau'
    pg.wait_for_timeout(900)
    demand(any(r[2:4]==['end','ctl'] for r in rows[again:]), 'Controller W')
    C.check('neue Auswahl', blue and all(r[4] for r in rows[again:]))
    C.check('kein nativer Ersatz', not any(r[3]=='native' for r in seq+rows[again:]))


server = http.server.ThreadingHTTPServer(('127.0.0.1',8788),Site)
threading.Thread(target=server.serve_forever,daemon=True).start()
with C.sync_playwright() as p:
    ctx,_,_ = C.launch(p,extra_args=['--host-resolver-rules=MAP * 127.0.0.1','--no-proxy-server',
                                    '--unsafely-treat-insecure-origin-as-secure='+W+','+B])
    ctx.add_cookies([dict(url=u,name='demo',value='1') for u in (W,B)])
    try:
        run(ctx.pages[0])
    except ValueError as e:
        C.invalid(case, str(e))
    finally:
        release.set()
        ctx.close()
        print(case, json.dumps(rows))
server.shutdown()
C.done()
raise SystemExit(C.exit_code())
