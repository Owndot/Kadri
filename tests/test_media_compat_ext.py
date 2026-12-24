"""Reale Medienkompatibilität – fremde Medienserver, deren Antworten das Dokument nicht lesen darf.

Anlass: Auf mehreren Seiten lief das Originalvideo, Kadri schloss seinen Player aber mit
  (1) „fremde Quelle ohne Freigabe: weder lesbar noch spiegelbar“  – Medienserver ohne CORS-Freigabe
  (2) „Teilbereichsangabe nicht lesbar (Content-Range ohne CORS-Freigabe)“ – CORS ja, Content-Range nicht freigegeben
Echter Chromium, ungepackte Erweiterung, eigene Loopback-Server. Seite www.kadri-a.test, Medien auf anderen Sites. Jeder
Fall ist eine Serverkonfiguration; geprüft wird die echte Bedienung (Mausklicks auf Kadris Knöpfe), nicht nur das Öffnen.
Erwartete Wege: own  = Kadris eigener Player (kontrolliert, MediaSource)
                voll = Direktmodus am laufenden Original, Spulen überallhin (Laufzeitbeleg: einzelne Datei)
                begrenzt = Direktmodus, Spulen nur im geladenen Teil (natives HLS oder unbelegt)
Sicherheit je Fall: kein Cookie/Authorization in Kadris Abrufen, keine Erweiterungskennung in Origin, höchstens die Origin
als Referer; nach dem Schließen steht das Element der Seite wie vorher (Attribute, Stil, Lage) und läuft weiter.
Gegenprobe: Stand a32b3e6 schließt den Player in den Fällen nocors und crhidden mit genau den gemeldeten Hinweisen."""
import http.server, json, os, subprocess, tempfile, threading, time
from pathlib import Path

from common import _cdp, check, done, invalid, launch, real_tap, sync_playwright
from h2c_media import large
from h2c_ui import bar_box, click, ctlstats, kadri, show_ctl

PORT = 8851
SITE = 'http://www.kadri-a.test:%d' % PORT
B, C, SAME = ('http://%s:%d' % (h, PORT) for h in ('cdn.kadri-b.test', 'edge.kadri-c.test', 'media.kadri-a.test'))
ONLY = set(x for x in os.environ.get('COMPAT_ONLY', '').split(',') if x)
MP4 = Path(large()).read_bytes()
TMP = Path(tempfile.gettempdir()) / 'kadri-compat-v1'   # Prüfmedien, einmal erzeugt
DUR = 120.0
LOG, LOCK = [], threading.Lock()


def make():
    if (TMP / 'fertig').exists():
        return
    TMP.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', large(), '-c', 'copy', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod',
                    '-hls_segment_filename', str(TMP / 's%d.ts'), str(TMP / 'x.m3u8')], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=120', '-f', 'lavfi', '-i', 'sine=d=120',
                    '-c:v', 'libvpx', '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '400k', '-g', '50', '-c:a', 'libvorbis', str(TMP / 'vp8.webm')], check=True)
    (TMP / 'fertig').touch()


make()
VP8 = (TMP / 'vp8.webm').read_bytes()
HLS = (TMP / 'x.m3u8').read_text()

# origin: Medienhost · cors: '' | '*' · kein expose: Content-Range bleibt für das Dokument unlesbar
CASES = {
    'nocors':    dict(want='own', via='hintergrund'),
    'crhidden':  dict(want='own', via='hintergrund', cors='*'),
    'cors':      dict(want='own', via='seite', cors='*', expose=True),
    'noext':     dict(want='own', via='hintergrund', path='get/abc', ct='application/octet-stream'),
    'samesite':  dict(want='own', via='hintergrund', origin=SAME),
    'redirect':  dict(want='own', via='hintergrund', redirect=C),
    'privredir': dict(want='voll', redirect='http://127.0.0.1:%d' % PORT, noown=True),
    'referer':   dict(want='own', via='hintergrund', referer=True),
    'refredir':  dict(want='own', via='hintergrund', redirect=C, referer=True),
    'hls':       dict(want='own', kind='hls', path='x.m3u8'),
    'csp':       dict(want=('own', 'voll'), csp="default-src 'self' 'unsafe-inline'; media-src " + B),
    'denied':    dict(want='voll', deny=True),
    'denied401': dict(want='voll', deny=401, cors='*', expose=True),
    'norange':   dict(want='voll', norange=True),
    'nocr':      dict(want='voll', nocr=True),
    'vp8':       dict(want='voll', kind='vp8', path='v.webm', ct='video/webm'),
    'hlsdenied': dict(want='begrenzt', kind='hls', path='x.m3u8', deny=True),
    'fakehls':   dict(want='begrenzt', kind='fake', deny=True),
    'hlsmime':   dict(want='begrenzt', kind='fake', path='x.m3u8', deny=True),
    'styled':    dict(want='voll', deny=True, page='styled'),
}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, code, body=b'', ct='text/plain', extra=()):
        self.send_response(code)
        self.send_header('Content-Type', ct)
        self.send_header('Content-Length', str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        try:
            for i in range(0, len(body), 65536):
                self.wfile.write(body[i:i + 65536])
        except OSError:
            pass

    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        host = 'http://' + self.headers.get('Host', '')
        if p[0] == 'page':
            return self.page(p[1])
        if p[0] != 'm' or len(p) < 3 or p[1] not in CASES:
            return self.out(404)
        name, c, leaf = p[1], CASES[p[1]], p[-1]
        dest = self.headers.get('Sec-Fetch-Dest', '')
        native = dest in ('video', 'audio')
        h = {k.lower(): v for k, v in self.headers.items()}
        ref = h.get('referer', '')
        status = [0]
        with LOCK:
            LOG.append(dict(case=name, leaf=leaf, host=host, native=native, dest=dest, site=h.get('sec-fetch-site', ''), range=h.get('range', ''), cookie=h.get('cookie', ''),
                            auth=h.get('authorization', ''), origin=h.get('origin', ''), ref=ref, t=time.time()))
        cors = [('Access-Control-Allow-Origin', c['cors'])] if c.get('cors') else []
        if c.get('expose'):
            cors.append(('Access-Control-Expose-Headers', 'Content-Range, Content-Length, ETag'))
        if c.get('redirect') and host != c['redirect']:
            return self.out(302, extra=cors + [('Location', c['redirect'] + self.path)])
        if c.get('referer') and not ref.startswith(SITE + '/'):
            return self.out(403, b'hotlink', extra=cors)
        if c.get('deny') and not native:
            return self.out(403 if c['deny'] is True else c['deny'], b'denied', extra=cors)
        kind = c.get('kind', 'mp4')
        ct = c.get('ct', 'video/mp4')
        if kind in ('hls', 'fake'):
            if leaf.endswith('.ts'):
                body, ct = (TMP / leaf).read_bytes(), 'video/mp2t'
            else:
                body = HLS.encode()
                ct = 'video/mp4' if kind == 'fake' else 'application/vnd.apple.mpegurl'
        else:
            body = VP8 if kind == 'vp8' else MP4
        rg = h.get('range', '')
        if rg.startswith('bytes=') and not c.get('norange'):
            a, _, z = rg[6:].partition('-')
            a = int(a or 0); z = min(int(z) if z else len(body) - 1, len(body) - 1)
            if a >= len(body):
                return self.out(416, extra=cors + [('Content-Range', 'bytes */%d' % len(body))])
            head = cors + [('ETag', '"v1"'), ('Accept-Ranges', 'bytes')]
            if not c.get('nocr') or native:
                head.append(('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body))))
            return self.out(206, body[a:z + 1], ct, head)
        return self.out(200, body, ct, cors + ([] if c.get('norange') else [('Accept-Ranges', 'bytes')]))

    def page(self, name):
        c = CASES[name]
        url = '%s/m/%s/%s' % (c.get('origin', B), name, c.get('path', 'clip.mp4'))
        css = 'width:360px;height:202px;display:block'
        if c.get('page') == 'styled':
            css += ';border-radius:18px;margin-top:7px;opacity:.9;transition:all .4s;transform:scale(.98)'
        html = ('<!doctype html><meta name=viewport content="width=device-width"><title>Fall</title><style>video{object-fit:cover!important;max-width:100%%}</style>'
                '<body style="margin:0"><div style="height:60px"></div><div id=box style="overflow:hidden;transform:translateZ(0);opacity:.99;position:relative;width:360px">'
                '<video id=v src="%s" autoplay loop playsinline style="%s"></video></div><p id=after>Text danach</p><div style="height:1500px"></div>'
                '<script>window.ev=[];["emptied","loadstart","abort"].forEach(t=>v.addEventListener(t,()=>ev.push(t)));document.cookie="sid=geheim;path=/";</script>') % (url, css)
        self.out(200, html.encode(), 'text/html; charset=utf-8', [('Set-Cookie', 'top=geheim; Path=/; Domain=kadri-a.test')] +
                 ([('Content-Security-Policy', c['csp'])] if c.get('csp') else []))


SNAP = """() => { const v = document.getElementById('v'), b = document.getElementById('box'), r = v.getBoundingClientRect(), a = document.getElementById('after').getBoundingClientRect();
 return { style: v.style.cssText, popover: v.getAttribute('popover'), controls: v.controls, box: b.style.cssText, rect: [r.x, r.y, r.width, r.height].map(Math.round), after: Math.round(a.y),
   fit: getComputedStyle(v).objectFit, muted: v.muted, vol: v.volume, rate: v.playbackRate, sy: Math.round(scrollY) }; }"""
ORIG = """() => { const v = document.getElementById('v'), r = v.getBoundingClientRect(), b = [];
 for (let i = 0; i < v.buffered.length; i++) b.push([v.buffered.start(i), v.buffered.end(i)]);
 return { t: v.currentTime, paused: v.paused, muted: v.muted, vol: v.volume, rate: v.playbackRate, d: v.duration, rs: v.readyState, sk: v.seekable.length ? [v.seekable.start(0), v.seekable.end(0)] : [], up: v.matches(':popover-open'), rect: [r.x, r.y, r.width, r.height].map(Math.round), buf: b, ev: window.ev.slice() }; }"""


def state(pg):
    """Bedientes Element: eigenes Video oder Original → (weg, zustand)"""
    k = kadri(pg)
    vp = k.get('vp')
    if not vp:
        return 'zu', {}
    if vp.get('up'):
        o = pg.evaluate(ORIG)
        return vp.get('d') or 'direkt', dict(t=o['t'], paused=o['paused'], rate=o['rate'], buf=o['buf'], sk=o['sk'], rs=o['rs'], rect=o['rect'], muted=o['muted'], up=o['up'])
    m = k.get('main') or {}
    if m.get('obj'):
        return 'spiegel', m
    return ('own' if m.get('src') == 'blob' and m.get('w') else 'lädt'), m


def settle(pg, secs=22):
    end, seen = time.time() + secs, ''
    last = None
    while time.time() < end:
        way, m = state(pg)
        k = kadri(pg)
        tx = (k.get('toast') or {})
        if tx.get('on') and tx.get('text'):
            seen = tx['text']
        if way in ('voll', 'begrenzt', 'spiegel') or (way == 'own' and m.get('t', 0) > 0.3 and not m.get('paused')):
            time.sleep(0.5)
            return state(pg) + (seen,)
        if way == 'zu' and last == 'zu' and time.time() > end - secs + 1.5:
            return 'zu', {}, seen
        last = way
        time.sleep(0.15)
    return state(pg) + (seen,)


def moves(pg, secs=1.0):
    a = state(pg)[1].get('t', 0); time.sleep(secs); b = state(pg)[1].get('t', 0)
    return b - a > 0.4 * secs


def until(f, secs=8):
    end = time.time() + secs
    while time.time() < end:
        if f():
            return True
        time.sleep(0.15)
    return False


def seek_bar(pg, frac):
    show_ctl(pg)
    x0, x1, y = bar_box(pg)
    x = x0 + 7 + (x1 - x0 - 14) * frac
    pg.mouse.move(x, y); pg.mouse.down(); time.sleep(0.05); pg.mouse.up()
    return DUR * frac


def run_case(ctx, name, c):
    pg = ctx.new_page()
    try:
        pg.goto(SITE + '/page/' + name)
        try:
            pg.wait_for_function('() => { const v = document.getElementById("v"); return v.currentTime > 1 && !v.paused; }', timeout=20000)
        except Exception:
            invalid(name + ' Voraussetzung: das Original spielt', pg.evaluate(ORIG)); return
        snap = pg.evaluate(SNAP)
        pg.evaluate('() => { window.ev.length = 0; }')
        t0 = pg.evaluate(ORIG)['t']; n0 = len(LOG)
        if not real_tap(pg):
            invalid(name + ' Tipp zugestellt'); return
        way, m, toast = settle(pg)
        want = c['want'] if isinstance(c['want'], tuple) else (c['want'],)
        st = ctlstats(kadri(pg))
        check('%s öffnet: %s' % (name, '/'.join(want)), way in want, dict(way=way, hinweis=toast, ctl=st))
        if os.environ.get('COMPAT_SHOT'):
            show_ctl(pg); time.sleep(0.4); pg.screenshot(path=os.environ['COMPAT_SHOT'] + '/' + name + '.png')
        if way in ('zu', 'lädt'):
            return
        direct = way in ('voll', 'begrenzt')
        check(name + ' läuft weiter an der Stelle der Seite', moves(pg) and state(pg)[1]['t'] >= t0 - 0.5, state(pg)[1].get('t'))
        if direct:
            vp = pg.evaluate('() => [innerWidth, innerHeight]')
            check(name + ' Original bildschirmfüllend in der obersten Ebene, nicht neu geladen', m.get('up') and m['rect'] == [0, 0, vp[0], vp[1]] and not pg.evaluate(ORIG)['ev'], dict(rect=m.get('rect'), ev=pg.evaluate(ORIG)['ev']))
            check(name + ' Ton an nach dem Tipp', not m.get('muted'))
        # Bedienung über Kadris Knöpfe
        click(pg, 'Wiedergabe')
        ok = until(lambda: state(pg)[1].get('paused'), 3); check(name + ' Pause', ok)
        click(pg, 'Wiedergabe')
        ok = until(lambda: not state(pg)[1].get('paused') and moves(pg, 0.5), 5); check(name + ' Weiter', ok)
        a = state(pg)[1]['t']; click(pg, '10 s vor')
        ok = until(lambda: state(pg)[1].get('t', 0) > a + 9 and state(pg)[1].get('rs', 0) >= 3, 8)
        b = state(pg)[1]
        if way == 'begrenzt' and not ok:   # nur so weit, wie geladen
            check(name + ' 10 s vor höchstens bis zum geladenen Rand', b['t'] >= a, [a, b['t'], b['buf']])
        elif c.get('norange'):
            print('MESSUNG norange', dict(vor=[a, b.get('t')], seekable=b.get('sk'), hinweis=(kadri(pg).get('toast') or {}).get('text')), flush=True)
        else:
            check(name + ' 10 s vor', ok, [round(a, 1), round(b.get('t', 0), 1)])
        n1 = len(LOG); pre = state(pg)[1].get('buf')
        goal = seek_bar(pg, 0.8)
        ok = until(lambda: abs(state(pg)[1].get('t', 0) - goal) < 4 and state(pg)[1].get('rs', 0) >= 3 and moves(pg, 0.5), 12)
        b = state(pg)[1]
        if way == 'begrenzt':
            time.sleep(1)
            tx = (kadri(pg).get('toast') or {}).get('text', '')
            far = [x for x in LOG[n1:] if x['case'] == name and x['leaf'].endswith('.ts') and int(x['leaf'][1:-3]) >= 20]
            check(name + ' weiter Sprung ausgeblieben (kein nativer Folgeabruf durch Kadri), Hinweis', not ok and not far and 'geladenen Teil' in tx, dict(t=b.get('t'), vorher=pre, nachher=b.get('buf'), far=[x['leaf'] for x in far], hinweis=tx))
        elif c.get('norange'):   # Server kann keine Bereiche: auch der Browser springt nicht frei – Hinweis statt stillem Misserfolg
            tx = (kadri(pg).get('toast') or {}).get('text', '')
            check(name + ' Spulen über das Geladene hinaus: Hinweis, Video läuft weiter', 'kein freies Spulen' in tx and moves(pg) and b['t'] > a + 5, dict(vorher=a, t=b.get('t'), seekable=b.get('sk'), hinweis=tx))
        else:
            check(name + ' Spulen über die Leiste auf 80 %', ok, [goal, round(b.get('t', 0), 1), b.get('rs')])
            goal = seek_bar(pg, 0.1)
            ok = until(lambda: abs(state(pg)[1].get('t', 0) - goal) < 4 and moves(pg, 0.5), 12)
            check(name + ' Zurückspulen auf 10 %', ok, [goal, round(state(pg)[1].get('t', 0), 1)])
        # Abrufe von Kadri: nie Anmeldung, nie Erweiterungskennung, höchstens Origin als Referer
        mine = [x for x in LOG[n0:] if x['case'] == name and not x['native']]
        bad = [x for x in mine if x['auth'] or 'extension' in x['origin'] or (x['ref'] and x['ref'] not in (SITE + '/',)) or (x['cookie'])]
        check(name + ' Kadris Abrufe anonym, ohne Erweiterungskennung, Referer höchstens Origin', not bad, dict(n=len(mine), bad=bad[:2]))
        if c.get('noown'):   # Weiterleitung ins eigene Gerät: der Hintergrund folgt nicht
            check(name + ' Hintergrund-Leser erreicht das eigene Netz nicht', not [x for x in mine if x['site'] == 'none' and '127.0.0.1' in x['host']], [x['host'] for x in mine])
        if c.get('via'):
            bg = [x for x in mine if x['site'] == 'none']
            check(name + ' Leseweg: ' + c['via'], bool(bg) == (c['via'] == 'hintergrund'), dict(bg=len(bg), seite=len(mine) - len(bg)))
        if way == 'own':
            # Stücke direkt hinter der Stelle der Seite liest ihr angehaltenes Element selbst voraus; Kadris Sprungziele (80 %) lägen weit dahinter
            here = pg.evaluate(ORIG)['t']
            ahead = lambda leaf: leaf.endswith('.ts') and here - 4 <= int(leaf[1:-3]) * 4 <= here + 16
            nat = [x for x in LOG[n1:] if x['case'] == name and x['native'] and not ahead(x['leaf'])]
            check(name + ' kein nativer Folgeabruf während der eigenen Wiedergabe', not nat, [x['leaf'] for x in nat][:4])
        # Schließen: Element der Seite unverändert zurück
        if direct:
            t1 = state(pg)[1]['t']
            click(pg, 'Schließen')
            ok = until(lambda: kadri(pg).get('vp') is None, 4); time.sleep(0.7)
            s2, o2 = pg.evaluate(SNAP), pg.evaluate(ORIG)
            check(name + ' Schließen stellt das Element der Seite wieder her', ok and s2 == snap, {k: [snap[k], s2[k]] for k in snap if snap[k] != s2[k]})
            check(name + ' Seite spielt an der Stelle weiter', not o2['paused'] and o2['t'] >= t1 - 0.5 and not o2['ev'], [t1, o2['t'], o2['paused'], o2['ev']])
    except Exception as e:
        check(name + ' ohne Abbruch', False, repr(e)[:300])
    finally:
        pg.close()


class V6(http.server.ThreadingHTTPServer):
    daemon_threads = True


srv = V6(('127.0.0.1', PORT), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1,MAP *.kadri-c.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, B, C, SAME))])
    for n, c in CASES.items():
        if not ONLY or n in ONLY:
            run_case(ctx, n, c)
    ctx.close()
srv.shutdown()
done()
