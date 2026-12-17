"""Erkundung: was ruft Chromium nativ ab, wenn die geprüfte Adresse dem Element eine HLS-Liste liefert? (nur Loopback)
Kein Regressionsprüfer; Grundlage der Befunde zur Restmenge an derselben Adresse (Bericht H2-NATIVE-MEDIA-THROTTLE.md).
Aufruf aus tests/ (nutzt tests/common.py): KADRI_EXT=<dist/test> PYTHONPATH=. <ns.sh> python3 -u <pfad>/erkundung_hls_nativ.py <fall> …
Fälle siehe Srv.do_GET (Umgebung NMASTER, NPL steuern die Selbstbezüge)."""
import collections, http.server, json, os, socket, sys, threading, time
from pathlib import Path
import common as c
web = Path(c.WEB)
clip = (web / 'clip.mp4').read_bytes()
H = 'http://cdn.kadri-a.test:8791/'
SITE = 'http://www.kadri-a.test:8791/'
LOG = []
ST = {}
SEG = sorted(p.name for p in (web / 'hls2/a').glob('seg*.m4s'))
MASTER = '#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-STREAM-INF:BANDWIDTH=150000,RESOLUTION=320x180,CODECS="vp09.00.10.08,opus"\n%s\n'


def media_pl(init, segs):
    t = (web / 'hls2/a/index.m3u8').read_text()
    out = []
    i = 0
    for line in t.splitlines():
        if line.startswith('#EXT-X-MAP'):
            out.append('#EXT-X-MAP:URI="%s"' % init)
        elif line.startswith('seg'):
            out.append(segs(i)); i += 1
        else:
            out.append(line)
    return '\n'.join(out) + '\n'


class Srv(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, data, typ='video/mp4', status=200, **hd):
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', typ)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Access-Control-Allow-Origin', '*')
        for k, v in hd.items(): self.send_header(k, v)
        self.end_headers()
        try: self.wfile.write(data)
        except OSError: pass

    def mp4(self, data):
        r = self.headers.get('Range', '')
        if r.startswith('bytes='):
            a, b = r[6:].split('-')
            lo = int(a or 0); hi = min(int(b or len(data) - 1), len(data) - 1)
            return self.send(data[lo:hi + 1], status=206, **{'Content-Range': 'bytes %d-%d/%d' % (lo, hi, len(data)), 'Accept-Ranges': 'bytes'})
        return self.send(data)

    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/view':
            q = self.path.split('?', 1)[1]
            page = ('<!doctype html><body style="margin:0"><video id=v autoplay loop playsinline muted style="width:100%;height:225px" src="' +
                    H + 'c/' + q + '/a.mp4"></video>')
            return self.send(page.encode(), 'text/html')
        if p == '/favicon.ico': return self.send(b'', status=404)
        parts = p.split('/')   # /c/<case>/<name>
        case, name = parts[2], parts[3]
        st = ST.setdefault(case, {'phase': 'pre', 'k': collections.Counter()})
        r = self.headers.get('Range', '')
        kind = ('resolve' if r == 'bytes=0-1' else 'own' if self.headers.get('Origin', '').startswith('http') else
                'extension' if r == 'bytes=0-4095' else 'native')
        st['k'][(st['phase'], kind, name)] += 1
        k = st['k'][(st['phase'], kind, name)]
        rec = dict(case=case, phase=st['phase'], kind=kind, name=name, k=k, range=r, accept=self.headers.get('Accept', ''),
                   dest=self.headers.get('Sec-Fetch-Dest', ''), t=round(time.time(), 3))
        LOG.append(rec)
        mode = case.split('-')[0]
        # vor dem Tipp: Original spielt eine eigene HLS-Liste (keine progressive Datei im Mediencache)
        if st['phase'] == 'pre':
            if name == 'a.mp4' and kind == 'native':
                rec['served'] = 'pre-master'; return self.send((MASTER % 'orig.m3u8').encode())
            if name == 'orig.m3u8':
                rec['served'] = 'pre-pl'; return self.send(media_pl('oinit.mp4', lambda i: 'o' + SEG[i]).encode(), 'application/vnd.apple.mpegurl')
            if name.startswith('o'):
                rec['served'] = 'pre-seg'; return self.send((web / 'hls2/a' / name[1:]).read_bytes())
        if name.startswith('o') and name != 'other.mp4':
            rec['served'] = 'orig-piece'
            if name == 'orig.m3u8': return self.send(media_pl('oinit.mp4', lambda i: 'o' + SEG[i]).encode(), 'application/vnd.apple.mpegurl')
            return self.send((web / 'hls2/a' / name[1:]).read_bytes())
        redirect = mode in ('redir', 'pair', 'pairb')
        if kind != 'native':
            if name == 'a.mp4' and redirect:
                rec['served'] = '302'; return self.send(b'', status=302, Location=H + 'c/' + case + '/b.mp4')
            rec['served'] = 'mp4'; return self.mp4(clip)
        # nativ

        if mode == 'mp4':
            rec['served'] = 'mp4'; return self.mp4(clip)
        if mode == 'redir':
            if name == 'a.mp4': rec['served'] = '302'; return self.send(b'', status=302, Location=H + 'c/' + case + '/b.mp4')
            rec['served'] = 'mp4'; return self.mp4(clip)
        if mode == 'pair':   # Audit: a nativ Master mit Variante b; b nativ Medienliste
            if name == 'a.mp4': rec['served'] = 'master(b)'; return self.send((MASTER % (H + 'c/' + case + '/b.mp4')).encode())
            if name == 'b.mp4': rec['served'] = 'media-pl'; return self.send(media_pl('init.mp4', lambda i: SEG[i]).encode())
        if mode in ('selfvar', 'pairb'):   # erste Antwort an der geladenen Adresse: Master mit Variante = dieselbe Adresse
            me = 'b.mp4' if mode == 'pairb' else 'a.mp4'
            if name == 'a.mp4' and mode == 'pairb': rec['served'] = '302'; return self.send(b'', status=302, Location=H + 'c/' + case + '/b.mp4')
            if name == me:
                if k <= int(os.environ.get('NMASTER', '2')): rec['served'] = 'master(self)'; return self.send((MASTER % (H + 'c/' + case + '/' + me)).encode())
                rec['served'] = 'media-pl'; return self.send(media_pl('init.mp4', lambda i: SEG[i]).encode())
        if mode == 'selfseg':   # Medienliste direkt, Init und Stücke an derselben Adresse
            if name == 'a.mp4':
                npl = int(os.environ.get('NPL', '2'))
                if k <= npl: rec['served'] = 'media-pl(self)'; return self.send(media_pl(H + 'c/' + case + '/a.mp4', lambda i: H + 'c/' + case + '/a.mp4').encode())
                if k == npl + 1: rec['served'] = 'init'; return self.send((web / 'hls2/a/init.mp4').read_bytes())
                rec['served'] = 'seg'; return self.send((web / 'hls2/a' / SEG[(k - npl - 2) % len(SEG)]).read_bytes())
        if name == 'init.mp4' or name.startswith('seg'):
            rec['served'] = 'seg'; return self.send((web / 'hls2/a' / name).read_bytes())
        rec['served'] = '404'; return self.send(b'', status=404)


def player(pg):
    s = c._cdp(pg)
    root = s.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    for n in c._find(root, lambda x: x.get('nodeName') == 'VIDEO', []):
        a = n.get('attributes', [])
        if 'vv' in dict(zip(a[::2], a[1::2])).get('class', '').split():
            obj = s.send('DOM.resolveNode', {'nodeId': n['nodeId']})['object']
            return s.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True,
                          'functionDeclaration': 'function(){return [this.getAttribute("src")||"",this.videoWidth,+this.currentTime.toFixed(1)]}'})['result']['value']
    return []


def run(ctx, sw):
    pg = ctx.pages[0]
    net = []
    cdp = ctx.new_cdp_session(pg)
    cdp.send('Network.enable')
    reqs = {}
    cdp.on('Network.requestWillBeSent', lambda e: (reqs.__setitem__(e['requestId'], e['request']['url']), net.append(('send', e.get('type'), e['request']['url'].replace(H, '')))))
    cdp.on('Network.loadingFailed', lambda e: net.append(('fail', e.get('type'), reqs.get(e['requestId'], '?').replace(H, ''), e.get('blockedReason') or e.get('errorText'))))
    for i, case in enumerate(sys.argv[1:]):
        cid = case + '-' + str(i)
        pg.goto(SITE + 'view?' + cid)
        pg.wait_for_function('v.currentTime>0.9', timeout=20000)
        pg.evaluate('v.muted=false')
        ST[cid]['phase'] = 'live'
        j = len(LOG); net.clear()
        assert c.real_tap(pg)
        pg.wait_for_timeout(6000)
        print('==', case, 'player', player(pg), flush=True)
        for e in LOG[j:]:
            if e['phase'] == 'live' and e['kind'] in ('native', 'own', 'extension', 'resolve'):
                print('  ', e['kind'], e['name'], 'k=%d' % e['k'], e['range'] or '-', e.get('served'), e['dest'] or '', flush=True)
        for n in net:
            if n[1] == 'Media' or n[0] == 'fail':
                print('   cdp', n, flush=True)
        pg.goto('about:blank'); pg.wait_for_timeout(400)


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
with c.sync_playwright() as pw:
    ctx, sw, _ = c.launch(pw, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server'])
    try: run(ctx, sw)
    finally: ctx.close()
srv.shutdown()
