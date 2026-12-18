"""H2 (b) – MP4-Funktionsmessung in der echten Produktoberfläche (KADRI_EXT = dist/chrome: geschlossenes Shadow-DOM, Bedienung
nur über echte Mausklicks an CDP-ermittelten Knopflagen, Zustand über CDP).

Messung, keine Abnahme: Je Fall wird festgehalten, WELCHER Wiedergabeweg entsteht und welche Funktionen tatsächlich gehen.
  Klassen: eigener Player (Kadri dekodiert selbst: src blob:/http) · Spiegel steuerbar (srcObject, Kadri steuert das
           Original) · Spiegel nur ansehen (srcObject, Bedienung wirkt nur auf die Anzeige) · Seite spielt (Start gesperrt,
           Hinweis, kein Player)
  Funktionen: Start (Bild in Kadri läuft) · Spulen („10 s vor“ springt im gesteuerten Element) · Pause/Weiter
           („Wiedergabe“ zweimal) · Wiederöffnen (Schließen, erneuter Tipp: gleiche Klasse, Start)
Fälle (synthetische Medien tests/web/h2b, 40 s VP9/Opus, eigener Loopback-Server Port 8796):
  R1 reguläre MP4, fremdes Origin (Seite www, Medien cdn, ohne CORS)      R2 dito, Element crossorigin=anonymous + CORS
  R3 reguläre MP4, gleiches Origin                                         R4 reguläre MP4 mit Index am Ende, fremdes Origin
  L1 nur mit Anmeldung (Cookie der Site), fremdes Origin (same-site)       L2 nur mit Anmeldung, gleiches Origin
  S1 MediaSource-Seite (fragmentierte MP4 über MSE, blob:)                 H1 HLS-Seite (Medienliste, Kadri: kontrolliertes hls.js)
Sicherheitsinvariante (geprüft, über CDP): Kadris Hauptelement trägt nie eine Netzadresse (http/https) als Quelle – weder beim
Öffnen noch beim Wiederöffnen. Der Serverzähler der Elementabrufe nach dem Tipp ist hier nur Information: Chromium teilt den
Medienpuffer zwischen Elementen derselben Adresse im selben Renderer (Stand 638ba06: eigener Player lädt nativ, der Server sieht
dabei meist keinen neuen Abruf). Den Schutzbeleg am Server liefert tests/test_h2b_no_native_ext.py (eigene Adressen je Fall).
Gegenmessung: Stand 638ba06 (eigener Player für MP4) mit demselben Prüfer."""
import collections, http.server, json, os, threading, time
from pathlib import Path

from common import WEB, _cdp, _find, button_center, check, done, exit_code, launch, real_tap, shutdown, sync_playwright

PORT = 8796
CDN = 'http://cdn.kadri-a.test:%d/' % PORT
WWW = 'http://www.kadri-a.test:%d/' % PORT
ONLY = set(x for x in os.environ.get('H2B_ONLY', '').split(',') if x)
M = Path(WEB) / 'h2b'
FILES = {n: (M / n).read_bytes() for n in ('prog_fs.mp4', 'prog_tail.mp4', 'frag.mp4')}
HLS = Path(WEB) / 'hls2/a'
LOG = []
PHASE = {}
NETSRC = []   # je Öffnungsvorgang mit Player: Quelle des Hauptelements eine Netzadresse?
LOCK = threading.Lock()
CASES = {
    'K': dict(file='prog_fs.mp4', page=WWW, tap=False),
    'R1': dict(file='prog_fs.mp4', page=WWW),
    'R2': dict(file='prog_fs.mp4', page=WWW, cors=True),
    'R3': dict(file='prog_fs.mp4', page=CDN),
    'R4': dict(file='prog_tail.mp4', page=WWW),
    'L1': dict(file='prog_fs.mp4', page=WWW, login=True),
    'L2': dict(file='prog_fs.mp4', page=CDN, login=True),
    'S1': dict(file='frag.mp4', page=WWW, mse=True),
    'H1': dict(file='', page=WWW, hls=True),
}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def send(self, data, typ='video/mp4', status=200, **hd):
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', typ)
        self.send_header('Content-Length', str(len(data)))
        for k, v in hd.items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def cors(self):
        o = self.headers.get('Origin')
        return {'Access-Control-Allow-Origin': o, 'Access-Control-Allow-Credentials': 'true', 'Vary': 'Origin'} if o else {}

    def do_GET(self):
        path, _, q = self.path.partition('?')
        if path == '/view':
            cid = q; c = CASES[cid.split('-')[0]]
            if c.get('hls'):
                body = ('<!doctype html><body style="margin:0"><video id=v autoplay loop playsinline muted style="width:100%%;height:225px"></video>'
                        '<script src="/hls.min.js"></script><script>const v = document.getElementById("v"); const h = new Hls(); h.loadSource("%sm/%s/index.m3u8"); h.attachMedia(v);</script>' % (CDN, cid))
            elif c.get('mse'):
                body = ('<!doctype html><body style="margin:0"><video id=v autoplay loop playsinline muted style="width:100%%;height:225px"></video><script>(async () => {'
                        'const v = document.getElementById("v"); const ms = new MediaSource(); v.src = URL.createObjectURL(ms);'
                        'await new Promise(r => ms.addEventListener("sourceopen", r, {once: true}));'
                        'const sb = ms.addSourceBuffer(\'video/mp4; codecs="vp09.00.10.08, opus"\');'
                        'const b = await (await fetch("%sm/%s/%s", {credentials: "include"})).arrayBuffer();'
                        'sb.appendBuffer(b); await new Promise(r => sb.addEventListener("updateend", r, {once: true})); ms.endOfStream(); v.play().catch(() => {}); })()</script>' % (CDN, cid, c['file']))
            else:
                login = '<script>document.cookie = "sess=1; domain=kadri-a.test; path=/"</script>' if c.get('login') else ''
                body = ('<!doctype html><body style="margin:0">%s<video id=v autoplay loop playsinline muted %s style="width:100%%;height:225px" src="%sm/%s/%s"></video>'
                        % (login, 'crossorigin=anonymous' if c.get('cors') else '', CDN, cid, c['file']))
            return self.send(body.encode(), 'text/html')
        if path == '/hls.min.js':
            return self.send((Path(WEB) / 'hls.min.js').read_bytes(), 'text/javascript')
        if not path.startswith('/m/'):
            return self.send(b'', 'text/plain', 404)
        _, _, cid, name = path.split('/', 3)
        c = CASES[cid.split('-')[0]]
        r = self.headers.get('Range', '')
        org = self.headers.get('Origin', '')
        # probe: Kadris Probe (2 Byte / angemeldet 4 KB) · cors: Abruf mit Origin (Skript der Seite, hls.js, CORS-Element der
        # Seite, Kadris eigene Probe ohne Bereich) · element: Elementabruf ohne Origin (natives Laden – Seite oder Kadri)
        kind = 'probe' if r in ('bytes=0-1', 'bytes=0-4095') else 'cors' if org else 'element'
        rec = dict(cid=cid, phase=PHASE.get(cid, 'pre'), kind=kind, name=name, range=r, t=time.time())
        with LOCK:
            LOG.append(rec)
        hd = self.cors()
        if c.get('login') and 'sess=1' not in self.headers.get('Cookie', ''):
            rec['denied'] = True
            return self.send(b'', 'text/plain', 403, **hd)
        if c.get('hls'):
            if name == 'index.m3u8':
                return self.send((HLS / 'index.m3u8').read_bytes(), 'application/vnd.apple.mpegurl', **hd)
            return self.send((HLS / name).read_bytes(), **hd)
        data = FILES[name]
        if r.startswith('bytes='):
            x, _, y = r[6:].partition('-')
            lo = int(x or 0); hi = min(int(y) if y else len(data) - 1, len(data) - 1)
            return self.send(data[lo:hi + 1], status=206, **dict(hd, **{'Content-Range': 'bytes %d-%d/%d' % (lo, hi, len(data)), 'Accept-Ranges': 'bytes'}))
        return self.send(data, **dict(hd, **{'Accept-Ranges': 'bytes'}))


def meas(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def kadri(pg):
    """Zustand von Kadris Player über CDP (geschlossenes Shadow-DOM): Hauptvideo, Bedienklasse, Hinweis."""
    for _ in range(5):
        try:
            s = _cdp(pg)
            root = s.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
            out = {}
            for n in _find(root, lambda x: x.get('nodeName') in ('VIDEO', 'DIV'), []):
                a = n.get('attributes', [])
                cls = dict(zip(a[::2], a[1::2])).get('class', '').split()
                role = 'main' if 'vv' in cls and n['nodeName'] == 'VIDEO' else 'vp' if 'vp' in cls and n['nodeName'] == 'DIV' else 'toast' if 'toast' in cls else ''
                if not role or role in out:
                    continue
                obj = s.send('DOM.resolveNode', {'nodeId': n['nodeId']})['object']
                fn = {'toast': 'function(){return {text:this.textContent||"",on:this.classList.contains("on")}}',
                      'vp': 'function(){return {ctl:this.classList.contains("ctl"),cls:this.className}}',
                      'main': 'function(){return {src:(this.currentSrc||this.getAttribute("src")||"").split(":")[0],obj:!!this.srcObject,w:this.videoWidth,t:this.currentTime,paused:this.paused,d:this.duration}}'}[role]
                out[role] = s.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True, 'functionDeclaration': fn})['result']['value']
            return out
        except Exception:
            time.sleep(0.2)
    return {}


def orig(pg):
    return pg.evaluate('() => { const v = document.getElementById("v"); return {paused: v.paused, t: v.currentTime, rs: v.readyState, wall: performance.now() / 1000}; }')


def ctl(pg):
    for _ in range(3):
        k = kadri(pg)
        if (k.get('vp') or {}).get('ctl'):
            return True
        pg.mouse.click(200, 110)
        time.sleep(0.8)
    return bool((kadri(pg).get('vp') or {}).get('ctl'))


def click(pg, label):
    ctl(pg)
    b = button_center(pg, label)
    if not b:
        return False
    pg.mouse.click(b[0], b[1])
    return True


def open_once(pg, cid):
    """Tipp, dann bis 8 s auf eine Entscheidung warten. → Klasse, Zustand"""
    if not real_tap(pg):
        return 'Tipp nicht zugestellt', {}
    t_end, seen = time.time() + 8, {}
    while time.time() < t_end:
        k = kadri(pg)
        m = k.get('main') or {}
        t = k.get('toast') or {}
        if t.get('on') and t.get('text'):
            seen['toast'] = t['text']
        if m.get('w', 0) > 0 and m.get('t', 0) > 0.5:
            seen['main'] = m
            break
        time.sleep(0.3)
    if 'main' in seen:
        m = seen['main']
        NETSRC.append(m.get('src') in ('http', 'https'))
        if not m['obj']:
            return 'eigener Player', seen
        o = pg.evaluate('() => { const v = document.getElementById("v"); return !!v.srcObject || /^blob:/.test(v.currentSrc || ""); }')
        return ('Spiegel steuerbar' if o else 'Spiegel nur ansehen'), seen
    return ('Seite spielt (Start gesperrt)' if seen.get('toast') else 'keine Entscheidung'), seen


def functions(pg, cls):
    """Start, Spulen, Pause/Weiter am tatsächlich gesteuerten Element; Anzeige-Element bei „nur ansehen“."""
    f = {}
    if cls == 'eigener Player':
        get = lambda: kadri(pg).get('main') or {}
    elif cls == 'Spiegel steuerbar':
        get = lambda: orig(pg)
    elif cls == 'Spiegel nur ansehen':
        get = lambda: dict(kadri(pg).get('main') or {}, orig=orig(pg))
    else:
        return {'start': False, 'seek': None, 'pause': None, 'resume': None}
    a = get(); time.sleep(1.0); b = get()
    f['start'] = b.get('t', 0) > a.get('t', 0) + 0.3
    a = get(); w0 = time.time()
    f['seekClick'] = click(pg, '10 s vor'); time.sleep(1.2)
    b = get(); el = time.time() - w0
    f['seek'] = (b.get('t', 0) - a.get('t', 0)) - el > 6
    f['seekDelta'] = round(b.get('t', 0) - a.get('t', 0), 2)
    if cls == 'Spiegel nur ansehen':
        f['origSeekDelta'] = round(b['orig']['t'] - a['orig']['t'], 2)
    f['pauseClick'] = click(pg, 'Wiedergabe'); time.sleep(0.8)
    p1 = get(); time.sleep(1.0); p2 = get()
    f['pause'] = bool(p1.get('paused')) and abs(p2.get('t', 0) - p1.get('t', 0)) < 0.1
    if cls == 'Spiegel nur ansehen':
        f['origAfterPause'] = p2['orig']
    f['resumeClick'] = click(pg, 'Wiedergabe'); time.sleep(0.8)
    r1 = get(); time.sleep(1.0); r2 = get()
    f['resume'] = (not r2.get('paused')) and r2.get('t', 0) > r1.get('t', 0) + 0.3
    return f


def close(pg):
    ok = click(pg, 'Schließen')
    time.sleep(2.0)
    return ok and not kadri(pg).get('main')


def run(ctx):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    res = {}
    for i, case in enumerate([c for c in CASES if not ONLY or c in ONLY]):
        c = CASES[case]
        cid = '%s-%d-%d' % (case, i, int(time.time() * 1000) % 100000)
        pg.goto(c['page'] + 'view?' + cid)
        try:
            pg.wait_for_function('document.getElementById("v").currentTime > 1.0 && document.getElementById("v").readyState >= 3', timeout=20000)
        except Exception:
            res[case] = dict(error='Seite spielt nicht'); meas(case, **res[case]); continue
        pg.evaluate('document.getElementById("v").muted = false')
        time.sleep(2.5)   # die Seite puffert ihre 0,5-MB-Datei vollständig (danach braucht ihr Element keinen Abruf mehr)
        PHASE[cid] = 'live'
        t0 = time.time()
        r = dict(page='gleiches Origin' if c['page'] == CDN else 'fremdes Origin')
        if c.get('tap', True):
            del NETSRC[:]
            cls, seen = open_once(pg, cid)
            r.update(cls=cls, toast=seen.get('toast'), fn=functions(pg, cls))
            r['closed'] = close(pg) if cls not in ('Seite spielt (Start gesperrt)', 'keine Entscheidung', 'Tipp nicht zugestellt') else None
            time.sleep(1.0)
            # Wiederöffnen: läuft das Seitenvideo (nötig für Kadris Knopf)? Sonst gilt Wiederöffnen als nicht möglich.
            o = orig(pg)
            if o['paused']:
                r['reopen'] = dict(cls='Seitenvideo angehalten – Knopf erscheint erst, wenn die Seite wieder spielt', origPaused=True)
            else:
                cls2, seen2 = open_once(pg, cid)
                st2 = functions(pg, cls2).get('start') if cls2 not in ('Seite spielt (Start gesperrt)',) else False
                r['reopen'] = dict(cls=cls2, start=st2)
                if cls2 not in ('Seite spielt (Start gesperrt)', 'keine Entscheidung', 'Tipp nicht zugestellt'):
                    close(pg)
        else:
            time.sleep(12)
        live = [e for e in LOG if e['cid'] == cid and e['t'] >= t0]
        r['afterTap'] = dict(collections.Counter('%s%s' % (e['kind'], '-verweigert' if e.get('denied') else '') for e in live))
        r['elementAfterTap'] = sum(1 for e in live if e['kind'] == 'element')
        r['kadriNetSrc'] = list(NETSRC)
        res[case] = r
        meas(case, **r)
        pg.goto('about:blank'); time.sleep(0.5)
    k = res.get('K')
    if k:
        meas('Kontrolle K ohne Tipp (Information)', elementAfterTap=k.get('elementAfterTap'))
    for case in CASES:
        if case == 'K' or case not in res or 'error' in res[case]:
            continue
        r = res[case]
        check('%s: Kadris Hauptelement ohne Netzadresse als Quelle (kein natives Laden; Öffnen und Wiederöffnen)' % case, not any(r['kadriNetSrc']),
              dict(kadriNetSrc=r['kadriNetSrc'], cls=r['cls'], afterTap=r['afterTap']))
    print('TABELLE Fall | Seite | Klasse | Start | Spulen | Pause | Weiter | Wiederöffnen', flush=True)
    for case, r in res.items():
        if case == 'K' or 'error' in r:
            continue
        f = r['fn']
        yn = lambda v: '–' if v is None else ('ja' if v else 'nein')
        print('TABELLE %s | %s | %s | %s | %s | %s | %s | %s' % (case, r['page'], r['cls'], yn(f.get('start')), yn(f.get('seek')), yn(f.get('pause')), yn(f.get('resume')),
              r['reopen'].get('cls') + ('' if r['reopen'].get('start') is None else ', Start ' + yn(r['reopen'].get('start')))), flush=True)


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server'])
        try:
            run(ctx)
        finally:
            ctx.close()
finally:
    srv.shutdown()
    shutdown()
done()
raise SystemExit(exit_code())
