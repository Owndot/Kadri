"""Prüfer des Prototyps (c) mp4ctl.js – echter Chromium (ohne Erweiterung), eigener Loopback-Server (Port 8797,
*.kadri-a.test → 127.0.0.1), synthetische Medien aus tests/web/h2b (40 s VP9/Opus: progressiv mit moov vorne bzw. hinten,
fragmentiert). Ressourcentypen über CDP (Network.requestWillBeSent: Fetch vs. Media) – „Media“ wäre ein nativer Abruf.
Aufruf (isoliertes Netz empfohlen):  cd tests && python3 -u ../docs/handoffs/h2-sichere-wiedergabe/prototyp/pruefe_prototyp.py
Fälle:
  C1 progressiv, moov vorne      Start, Spulen auf 25 s, begrenzter Puffer, Teilabruf (nicht die ganze Datei)
  C2 progressiv, moov hinten     Start (moov über Kopfzeilen gefunden), Spulen
  C3 fragmentiert                Durchreichen je moof/mdat, Spulen über tfdt-Index
  C4 HLS-Liste als .mp4/video/mp4  Bytekontrolle lehnt vor der Übergabe ab; genau 1 Abruf; 0 Media-Abrufe
  C5 beschädigt (stsz-Zähler)    abgelehnt, nichts übergeben
  C6 Quelle ändert Gesamtgröße   abgelehnt mitten im Abspielen
  C7 Abbruch                     Schließen während eines gedrosselten Abrufs: Server sieht den Abbruch, danach kein Abruf
  C8 Sitzung gleiches Origin     Cookie-geschützte Datei spielt (credentials same-origin)
  C9 fremdes Origin ohne CORS    kein Zugriff → abgelehnt, kein Rückfall (0 Media-Abrufe, video ohne Netzadresse)
  C10 fremdes Origin mit CORS    spielt (CDN-MP4 mit CORS und Access-Control-Expose-Headers: Content-Range)
  C10b dito ohne Expose-Headers  abgelehnt (Content-Range im Seitenkontext nicht lesbar) – Grenze, kein Rückfall
  C12 fragmentiert ohne mfra     Spulen über schrittweises Lesen der moof-Köpfe
  C11 Server ohne Range (200)    abgelehnt (kein Laden der ganzen Datei)"""
import http.server, json, os, struct, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'tests'))
from playwright.sync_api import sync_playwright   # noqa: E402

PORT = 8797
WWW = 'http://www.kadri-a.test:%d/' % PORT
CDN = 'http://cdn.kadri-a.test:%d/' % PORT
M = HERE.parents[3] / 'tests/web/h2b'
F = {n: (M / n).read_bytes() for n in ('prog_fs.mp4', 'prog_tail.mp4', 'frag.mp4')}
F['frag_nomfra.mp4'] = F['frag.mp4'][:F['frag.mp4'].rfind(b'mfra') - 4]   # gleiche Fragmente, ohne Index am Ende
LOG, LOCK = [], threading.Lock()
RES = {'pass': 0, 'fail': 0}


def corrupt(d):   # stsz-Probenzahl der ersten Spur um 1 erhöhen
    i = d.find(b'stsz')
    d = bytearray(d); n = struct.unpack('>I', d[i + 12:i + 16])[0]; d[i + 12:i + 16] = struct.pack('>I', n + 1)
    return bytes(d)


HLS = b'#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:4\n#EXT-X-MAP:URI="x.mp4"\n#EXTINF:4,\nx.mp4\n#EXTINF:4,\nx.mp4\n#EXT-X-ENDLIST\n' + b' ' * 70000
CASES = {
    'C1': dict(file='prog_fs.mp4', page=WWW, host=WWW, seek=25),
    'C2': dict(file='prog_tail.mp4', page=WWW, host=WWW, seek=25),
    'C3': dict(file='frag.mp4', page=WWW, host=WWW, seek=25),
    'C4': dict(data=HLS, page=WWW, host=WWW, reject=True),
    'C5': dict(data=corrupt(F['prog_fs.mp4']), page=WWW, host=WWW, reject=True),
    'C6': dict(file='prog_fs.mp4', page=WWW, host=WWW, change_after=4, reject=True),
    'C7': dict(file='prog_fs.mp4', page=WWW, host=WWW, slow_after=3, abort=True),
    'C8': dict(file='prog_fs.mp4', page=CDN, host=CDN, login=True),
    'C9': dict(file='prog_fs.mp4', page=WWW, host=CDN, reject=True),
    'C10': dict(file='prog_fs.mp4', page=WWW, host=CDN, cors=True, expose=True, seek=20),
    'C10b': dict(file='prog_fs.mp4', page=WWW, host=CDN, cors=True, reject=True),
    'C12': dict(file='frag_nomfra.mp4', page=WWW, host=WWW, seek=25),
    'C11': dict(file='prog_fs.mp4', page=WWW, host=WWW, norange=True, reject=True),
}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, data, typ, status=200, hd=None, slow=False):
        self.send_response(status)
        self.send_header('Content-Type', typ); self.send_header('Content-Length', str(len(data))); self.send_header('Cache-Control', 'no-store')
        for k, v in (hd or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            if slow:
                for i in range(0, len(data), 512):
                    self.wfile.write(data[i:i + 512]); self.wfile.flush(); time.sleep(0.1)
            else:
                self.wfile.write(data)
            return True
        except OSError:
            return False

    def do_GET(self):
        p, _, q = self.path.partition('?')
        if p == '/mp4ctl.js':
            return self.out((HERE / 'mp4ctl.js').read_bytes(), 'text/javascript; charset=utf-8')
        if p == '/p':
            c = CASES[q.split('-')[0]]
            ck = '<script>document.cookie = "sess=1; path=/"</script>' if c.get('login') else ''
            body = ('<!doctype html><body style="margin:0">%s<video id=v muted playsinline style="width:320px;height:180px"></video><script src="/mp4ctl.js"></script>'
                    '<script>window.P = new Mp4Ctl(document.getElementById("v"), "%sm/%s/v.mp4", {ahead: 6, behind: 3}); P.open().then(() => document.getElementById("v").play().catch(() => {}));</script>'
                    % (ck, c['host'], q))
            return self.out(body.encode(), 'text/html; charset=utf-8')
        if not p.startswith('/m/'):
            return self.out(b'', 'text/plain', 404)
        cid = p.split('/')[2]; c = CASES[cid.split('-')[0]]
        rng = self.headers.get('Range', '')
        rec = dict(cid=cid, range=rng, origin=self.headers.get('Origin', ''), t=time.time(), done=None)
        with LOCK:
            LOG.append(rec); n = sum(1 for e in LOG if e['cid'] == cid)
        hd = {}
        if c.get('cors'):
            hd['Access-Control-Allow-Origin'] = self.headers.get('Origin', '*')
            if c.get('expose'):
                hd['Access-Control-Expose-Headers'] = 'Content-Range, Content-Length, Accept-Ranges'
        if c.get('login') and 'sess=1' not in self.headers.get('Cookie', ''):
            rec['done'] = 'verweigert'
            return self.out(b'', 'text/plain', 403, hd)
        data = c.get('data') or F[c['file']]
        if c.get('change_after') and n > c['change_after']:
            data = data + b'\0' * 100
        if c.get('norange') or not rng.startswith('bytes='):
            rec['done'] = self.out(data, 'video/mp4', 200, hd)
            return
        x, _, y = rng[6:].partition('-')
        lo = int(x); hi = min(int(y) if y else len(data) - 1, len(data) - 1)
        hd.update({'Content-Range': 'bytes %d-%d/%d' % (lo, hi, len(data)), 'Accept-Ranges': 'bytes'})
        rec['done'] = self.out(data[lo:hi + 1], 'video/mp4', 206, hd, slow=bool(c.get('slow_after')) and n > c['slow_after'] and hi - lo > 4096)


def check(name, ok, info=None):
    RES['pass' if ok else 'fail'] += 1
    print(('OK   ' if ok else 'FAIL ') + name + ('  – ' + json.dumps(info, ensure_ascii=False, default=str)[:600] if info is not None else ''), flush=True)


def state(pg):
    return pg.evaluate('''() => { const v = document.getElementById("v"); return Object.assign({}, P.stats, {t: v.currentTime, w: v.videoWidth,
        src: (v.getAttribute("src") || "").split(":")[0], buffered: Array.from({length: v.buffered.length}, (_, i) => [v.buffered.start(i), v.buffered.end(i)]),
        paused: v.paused, total: P.total}); }''')


def run(pw):
    br = pw.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None, args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server', '--autoplay-policy=no-user-gesture-required'])
    for case, c in CASES.items():
        cid = '%s-%d' % (case, int(time.time() * 1000) % 100000)
        ctx = br.new_context()
        pg = ctx.new_page()
        cdp = ctx.new_cdp_session(pg); cdp.send('Network.enable')
        types = []
        cdp.on('Network.requestWillBeSent', lambda e: types.append(e.get('type')) if '/m/' in e['request']['url'] else None)
        pg.goto(c['page'] + 'p?' + cid)
        if c.get('reject'):
            time.sleep(6 if c.get('change_after') else 3)
            s = state(pg)
            reqs = [e for e in LOG if e['cid'] == cid]
            ok = s['state'] == 'abgelehnt' and 'Media' not in types and s['src'] in ('', 'blob')
            extra = {}
            if case == 'C4':
                ok = ok and len(reqs) == 1 and s['appended'] == 0
            if case == 'C5':
                ok = ok and s['appended'] == 0
            if case == 'C10b':
                ok = ok and 'Content-Range nicht lesbar' in s['error'] and s['appended'] == 0
            if case == 'C11':
                ok = ok and 'Bereichsantwort' in s['error']
            check('%s abgelehnt vor/ohne Übergabe der falschen Daten; kein nativer Abruf (CDP: kein Media), kein Rückfall' % case, ok,
                  dict(error=s['error'], requests=len(reqs), appended=s['appended'], types=sorted(set(types)), src=s['src'], **extra))
        elif c.get('abort'):
            pg.wait_for_function('P.stats.state === "spielt"', timeout=10000)
            time.sleep(1.5)
            t_close = time.time()
            pg.evaluate('P.close()')
            time.sleep(3)
            reqs = [e for e in LOG if e['cid'] == cid]
            inflight = [e for e in reqs if e['t'] < t_close and e['done'] is False]
            after = [e for e in reqs if e['t'] > t_close + 0.05]
            s = state(pg)
            check('C7 Schließen bricht den laufenden (gedrosselten) Abruf ab – Server sieht den Abbruch, danach kein Abruf, Element ohne Quelle',
                  len(inflight) >= 1 and not after and s['src'] == '' and 'Media' not in types, dict(inflightAborted=len(inflight), after=len(after), aborted=s['aborted'], src=s['src']))
        else:
            try:
                pg.wait_for_function('document.getElementById("v").currentTime > 3', timeout=15000)
            except Exception:
                pass
            s1 = state(pg)
            size = s1['total'] or 1
            check('%s Start: Bild läuft (%s), nur Fetch-Abrufe (CDP), Element-Quelle blob:' % (case, s1['path']),
                  s1['t'] > 3 and s1['w'] > 0 and s1['src'] == 'blob' and 'Media' not in types and s1['state'] == 'spielt',
                  dict(t=s1['t'], w=s1['w'], src=s1['src'], types=sorted(set(types)), state=s1['state'], error=s1['error']))
            check('%s begrenzt: gepuffert ≤ 13 s (voraus 6 + zurück 3 + Abschnitt), abgerufen < 60 %% der Datei nach ~3 s' % case,
                  s1['maxBuffered'] <= 13 and s1['bytes'] < 0.6 * size, dict(maxBuffered=round(s1['maxBuffered'], 1), bytes=s1['bytes'], size=size))
            if c.get('seek'):
                pg.evaluate('P.seek(%d)' % c['seek'])
                try:
                    pg.wait_for_function('document.getElementById("v").currentTime > %d' % (c['seek'] + 2), timeout=15000)
                except Exception:
                    pass
                s2 = state(pg)
                check('%s Spulen auf %d s: läuft ab dort weiter (Keyframe-Index), Puffer weiter begrenzt, kein Media-Abruf' % (case, c['seek']),
                      s2['t'] > c['seek'] + 2 and s2['maxBuffered'] <= 13 and 'Media' not in types and s2['state'] == 'spielt',
                      dict(t=round(s2['t'], 2), index=s2.get('index'), buffered=s2['buffered'], maxBuffered=round(s2['maxBuffered'], 1), bytes=s2['bytes'], requests=s2['requests'], error=s2['error']))
            pg.evaluate('P.close()')
        ctx.close()
    br.close()


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as pw:
        run(pw)
finally:
    srv.shutdown()
print('ERGEBNIS: %d von %d' % (RES['pass'], RES['pass'] + RES['fail']), flush=True)
sys.exit(1 if RES['fail'] else 0)
