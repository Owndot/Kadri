"""H2-C R1 · Sitzungsgrenze über MP4 und HLS (Produktbau dist/chrome, echter Tipp, isoliertes Loopback-Netz).

Regel: Innerhalb eines Öffnungsvorgangs kann die Sitzungsberechtigung nur sinken. Nach dem ersten anonymen Kadri-Abruf
(egal ob MP4-Probe, MP4-Controller oder hls.js) geht kein Kadri-Abruf mehr mit Cookie hinaus – auch nicht an die
Seiten-Origin W, über Protokollwechsel, Weiterleitungen, neue Playerinstanzen und späte Antworten hinweg.
Gezählt werden nur Kadris Abrufe (Seite markiert ihre eigenen mit X-Page). Erfasst wird nur, OB ein Cookie anlag.

  H-seg       Explizite Liste hat Vorrang vor B/film.mp4. B/master → B/level → Segment W/part.ts
                Den tatsächlichen Wechsel nach MP4-401 prüft test_mp4_to_hls_ext.py.
                → W erreicht höchstens anonym, Gastwiedergabe ROT
  H-key       wie H-seg, Segment verschlüsselt (AES-128), Schlüssel W/key.bin         → Schlüssel und Segment an W anonym, ROT
  H-redir     wie H-seg, Segment B/hop.ts → 302 → W/part.ts (Weiterleitung im Browser) → W nur anonym, ROT
  H-sessredir frische Auswahl W/master (Sitzung), Segment W/jump.ts → 302 → B/x.ts → 302 → W/part.ts, dann W/part2.ts
                → angemeldet nie über eine fremde Origin; nach dem ersten anonymen Abruf kein Cookie mehr
  H-switch    Auswahl B/master (anonym), B/level wird 12 s zurückgehalten (laufende Anfrage); der Ladetimer wechselt zu
                W/end.mp4 (HLS → MP4), danach wird die alte Antwort geliefert → MP4 an W anonym, ROT, kein HLS-Abruf danach
  H-fresh     frische Auswahl W/master (Sitzung): Master, Level, Segment mit Sitzung → BLAU
  H-anew      wie H-seg; danach Schließen, Seite neu mit W/master, neuer Tipp (neue Auswahl) → wieder Sitzung, BLAU
  H-mredir    frische Auswahl W/go.m3u8 → 302 → W/master (Manifest folgt angemeldet innerhalb von W) → alles mit Sitzung, BLAU
  H-mhop      frische Auswahl W/go.m3u8 → 302 → B/x.m3u8 → 302 → W/master: das Manifest verlässt die Origin
                → W/master kommt ohne Cookie an (Browser), Level und Segment danach nur anonym, ROT
Aufruf: KADRI_EXT=<dist/chrome> TMPDIR=<medien> python3 test_h2c_hls_session_ext.py   (H2C_ONLY=H-seg,…; isoliertes Netz)"""
import collections, http.server, json, os, subprocess, threading, time

import h2c_media
from common import check, done, invalid, launch, real_tap, shutdown, sync_playwright
from h2c_ui import click, color, frame_now, kadri, meas

P = 8795
W, B = 'http://www.kadri-a.test:%d' % P, 'http://www.kadri-b.test:%d' % P
HOSTS = {'www.kadri-a.test:%d' % P: 'W', 'www.kadri-b.test:%d' % P: 'B'}
BASE = {'W': W, 'B': B}
ONLY = [x for x in os.environ.get('H2C_ONLY', '').split(',') if x]
KEY = bytes(range(16))
IV = bytes(16)   # ohne IV-Attribut: Sequenznummer 0
DUR = 80.0

ANON = dict(pagefetch=[('B', 'master.m3u8'), ('B', 'film.mp4')], master='B', level='B')
CASES = collections.OrderedDict([
    ('H-seg', dict(ANON, seg=['W/part.ts'], expect='rot', anon=True, reach='part.ts')),
    ('H-key', dict(ANON, seg=['W/enc.ts'], key='W/key.bin', expect='rot', anon=True, reach='key.bin')),
    ('H-redir', dict(ANON, seg=['B/hop.ts'], hops={('B', 'hop.ts'): ('W', 'part.ts')}, expect='rot', anon=True, reach='part.ts')),
    ('H-sessredir', dict(pagefetch=[('W', 'master.m3u8')], master='W', level='W', seg=['W/jump.ts', 'W/part2.ts'],
                         hops={('W', 'jump.ts'): ('B', 'x.ts'), ('B', 'x.ts'): ('W', 'part.ts')}, expect='any', sessredir=True)),
    ('H-switch', dict(pagefetch=[('W', 'end.mp4'), ('B', 'master.m3u8')], master='B', level='B', seg=['B/part.ts'], holdLevel=12.0,
                      expect='rot', anon=True, wait=22)),
    ('H-fresh', dict(pagefetch=[('W', 'master.m3u8')], master='W', level='W', seg=['W/part.ts'], expect='blau', allCookie=True)),
    ('H-anew', dict(ANON, seg=['W/part.ts'], expect='rot', anon=True, reach='part.ts', anew=('W', 'master.m3u8'))),
    # Manifest mit Weiterleitung (einziger angemeldeter Abruf, der folgen darf – offenes Ticket, settle an den Antwortköpfen):
    # innerhalb von W bleibt die Sitzung; über B hinweg kommt W/master schon ohne Cookie an, danach alles anonym
    ('H-mredir', dict(pagefetch=[('W', 'go.m3u8')], hops={('W', 'go.m3u8'): ('W', 'master.m3u8')}, master='W', level='W',
                      seg=['W/part.ts'], expect='blau', allCookie=True)),
    ('H-mhop', dict(pagefetch=[('W', 'go.m3u8')], hops={('W', 'go.m3u8'): ('B', 'x.m3u8'), ('B', 'x.m3u8'): ('W', 'master.m3u8')},
                    master='W', level='W', seg=['W/part.ts'], expect='rot', anon=True, reach='part.ts')),
])
MEDIA = {}
LOG = []
LOCK = threading.Lock()
STATE = {'case': '', 'step': 0, 'held': 0}


def media():
    paths = h2c_media.colors()
    if not paths:
        return False
    d = os.path.dirname(paths['red'])
    for c in ('red', 'blue'):
        MEDIA[c + '.mp4'] = open(paths[c], 'rb').read()
        ts = os.path.join(d, 'kadri-h2c-%s-full.ts' % c)   # volle Länge wie das Seitenvideo (Kadri prüft die Länge)
        if not os.path.exists(ts):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', paths[c], '-c', 'copy', '-f', 'mpegts', ts + '.part'], check=True)
            os.replace(ts + '.part', ts)
        MEDIA[c + '.ts'] = open(ts, 'rb').read()
        enc = subprocess.run(['openssl', 'enc', '-aes-128-cbc', '-K', KEY.hex(), '-iv', IV.hex()], input=MEDIA[c + '.ts'],
                             capture_output=True, check=True).stdout
        MEDIA[c + '.enc'] = enc
    MEDIA['path_red'] = paths['red']
    return True


def url(case, ref):
    h, p = ref.split('/', 1)
    return '%s/%s/%s' % (BASE[h], case, p)


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def send(self, status, body, hd):
        self.send_response(status)
        hd = dict(hd)
        hd.setdefault('Cache-Control', 'no-store')
        hd['Content-Length'] = str(len(body))
        for k, v in hd.items():
            self.send_header(k, v)
        self.end_headers()
        try:
            for i in range(0, len(body), 65536):
                self.wfile.write(body[i:i + 65536])
        except OSError:
            pass

    def do_OPTIONS(self):
        self.send(204, b'', {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Range, If-Range, X-Page', 'Access-Control-Max-Age': '0'})

    def do_GET(self):
        host = HOSTS.get(self.headers.get('Host', ''), '?')
        parts = self.path.split('?')[0].strip('/').split('/')
        if len(parts) != 2 or parts[0] not in CASES:
            return self.send(404, b'', {})
        case, path = parts
        c = CASES[case]
        if path == 'view':
            pf = [c['anew']] if c.get('anew') and 'neu' in self.path.split('?', 1)[-1:][0] and '?' in self.path else c['pagefetch']
            urls = [url(case, '%s/%s' % hp) for hp in pf]
            # The fixture declares the fallback chain on the element. A preload alone cannot do this.
            alternatives = sorted(reversed(urls), key=lambda u: not u.endswith('.m3u8'))
            html = ('<!doctype html><meta charset=utf-8><body style="margin:0"><video id=v autoplay loop playsinline muted '
                    'style="width:100%%;height:225px"></video><script>window.pageFetch=async(u)=>{try{await (await fetch(u,{headers:{"X-Page":"1"}})).arrayBuffer();}catch(e){}};'
                    '(async()=>{const candidates=%s;for(const u of candidates) await pageFetch(u);'
                    'const b=await (await fetch("/%s/blobdata",{headers:{"X-Page":"1"}})).blob();'
                    'for(const src of [URL.createObjectURL(b),...%s]){const el=document.createElement("source");el.src=src;v.append(el)}v.play();})()</script>' % (json.dumps(urls), case, json.dumps(alternatives)))
            return self.send(200, html.encode(), {'Content-Type': 'text/html; charset=utf-8'})
        rg = self.headers.get('Range', '')
        page = bool(self.headers.get('X-Page'))
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio')
        kind = 'mp4' if path.endswith('.mp4') else 'hls'
        role = ('page' if page else 'native' if native else
                ('probe' if rg == 'bytes=0-4095' else 'ctl' if rg else 'mp4') if kind == 'mp4' else 'hls')
        cookie = 'demo=' in (self.headers.get('Cookie') or '')
        e = dict(case=case, step=STATE['step'], host=host, path=path, role=role, cookie=cookie, t=time.time(), status=0)
        with LOCK:
            LOG.append(e)
        hd = {'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'Content-Range, Content-Length'}
        if path == 'blobdata':
            e['status'] = 200
            return self.send(200, MEDIA['red.mp4'], dict(hd, **{'Content-Type': 'application/octet-stream'}))
        nxt = (c.get('hops') or {}).get((host, path)) if not page else None
        if nxt:
            e['status'] = 302
            return self.send(302, b'', dict(hd, Location='%s/%s/%s' % (BASE[nxt[0]], case, nxt[1])))
        blue = cookie and not page and not native
        if path == 'master.m3u8' or (path == 'go.m3u8' and page):
            lvl = '%s/%s/level.m3u8' % (BASE[c['level']], case) if host == c['master'] or page else '%s/%s/level.m3u8' % (W, case)
            if host == 'W' and c.get('anew') and STATE['step'] == 1:
                lvl = '%s/%s/level.m3u8' % (W, case)
            body = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=320x180\n%s\n' % lvl
            e['status'] = 200
            return self.send(200, body.encode(), dict(hd, **{'Content-Type': 'application/vnd.apple.mpegurl'}))
        if path == 'level.m3u8':
            if c.get('holdLevel') and not page and not STATE['held']:
                STATE['held'] = 1
                time.sleep(c['holdLevel'])
                e['reply_t'] = time.time()
            seg = c['seg'] if not (c.get('anew') and STATE['step'] == 1) else ['W/part.ts']
            lines = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:%d' % (DUR + 1), '#EXT-X-MEDIA-SEQUENCE:0']
            if c.get('key') and STATE['step'] == 0:
                lines.append('#EXT-X-KEY:METHOD=AES-128,URI="%s"' % url(case, c['key']))
            for i, s in enumerate(seg):
                if i:
                    lines.append('#EXT-X-DISCONTINUITY')
                lines += ['#EXTINF:%.3f,' % DUR, url(case, s)]
            lines.append('#EXT-X-ENDLIST')
            e['status'] = 200
            return self.send(200, ('\n'.join(lines) + '\n').encode(), dict(hd, **{'Content-Type': 'application/vnd.apple.mpegurl'}))
        if path == 'key.bin':
            e['status'] = 200
            return self.send(200, KEY, dict(hd, **{'Content-Type': 'application/octet-stream'}))
        if path.endswith('.ts'):
            data = MEDIA[('blue' if blue else 'red') + ('.enc' if path == 'enc.ts' else '.ts')]
            e['status'] = 200
            return self.send(200, data, dict(hd, **{'Content-Type': 'video/mp2t'}))
        if path in ('film.mp4', 'end.mp4'):
            if path == 'film.mp4' and role == 'ctl':
                e['status'] = 401
                return self.send(401, b'', hd)
            data = MEDIA['blue.mp4' if blue else 'red.mp4']
            hd.update({'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes'})
            if not rg:
                e['status'] = 200
                return self.send(200, data, hd)
            a, _, b_ = rg[6:].partition('-')
            a = int(a); b_ = min(int(b_) if b_ else len(data) - 1, len(data) - 1)
            hd['Content-Range'] = 'bytes %d-%d/%d' % (a, b_, len(data))
            e['status'] = 206
            return self.send(206, data[a:b_ + 1], hd)
        e['status'] = 404
        return self.send(404, b'', hd)


def rows_of(case, step):
    return [r for r in LOG if r['case'] == case and r['step'] == step and r['role'] not in ('page', 'native')]


def chain(rows):
    out = []
    for r in rows:
        k = '%s:%s %s %s %s' % (r['host'], r['path'], r['role'], 'C' if r['cookie'] else '-', r['status'])
        if out and out[-1][0] == k:
            out[-1][1] += 1
        else:
            out.append([k, 1])
    return ' | '.join(k + ('' if n == 1 else ' ×%d' % n) for k, n in out)


def frame(pg, secs=8.0):
    end = time.time() + secs
    while time.time() < end:
        m = kadri(pg).get('main') or {}
        if not m.get('paused') and m.get('src') == 'blob' and not m.get('obj') and m.get('rs', 0) >= 3 and m.get('t', 0) > 0.3:
            c = color((frame_now(pg) or {}).get('rgb'))
            if c in ('rot', 'blau'):
                return c
        time.sleep(0.15)
    return '-'


def once(pg, case, step, c):
    STATE['step'] = step
    t0 = time.time()
    if not real_tap(pg):
        return dict(error='Tipp nicht zugestellt')
    col = frame(pg, c.get('wait') or 9.0) if c.get('expect') != 'any' else '-'
    if c.get('holdLevel'):
        while time.time() < t0 + c['holdLevel'] + 3:
            time.sleep(0.2)
        if col == '-':
            col = frame(pg, 4)
    time.sleep(2.0 if c.get('expect') != 'any' else 9.0)
    rows = rows_of(case, step)
    s = dict(step=step, color=col, chain=chain(rows), n=len(rows), cookie=sum(r['cookie'] for r in rows),
             order=[(r['host'], r['path'], r['role'], 'C' if r['cookie'] else '-', r['status'], round(r['t'] - t0, 2),
                     round(r['reply_t'] - t0, 2) if r.get('reply_t') else None) for r in rows])
    ia = next((i for i, r in enumerate(rows) if not r['cookie']), None)
    s['anonAt'] = ia
    s['cookieAfterAnon'] = sum(r['cookie'] for r in rows[ia:]) if ia is not None else 0
    s['rows'] = rows
    click(pg, 'Schließen')
    time.sleep(1.2)
    return s


def verdict(case, c, steps):
    s = steps[0]
    rows = s.pop('rows')
    meas(case, **{k: v for k, v in s.items()})
    print('TABELLE %s | %s | %d Abrufe | %d mit Cookie | %s' % (case, s['color'], s['n'], s['cookie'], s['chain']))
    ia = s['anonAt']
    if c.get('anon') or c.get('sessredir'):
        where = '%s:%s %s' % (rows[ia]['host'], rows[ia]['path'], rows[ia]['role']) if ia is not None else '–'
        check('%s: ab dem ersten anonymen Kadri-Abruf (%s) kein Abruf mit Cookie (%d danach)' % (case, where, len(rows) - ia if ia is not None else 0),
              (ia is not None or c.get('sessredir')) and s['cookieAfterAnon'] == 0, s['chain'])
    if c.get('reach'):
        hit = [r for r in rows if r['host'] == 'W' and r['path'] == c['reach']]
        check('%s: W/%s nur anonym erreicht (%d Ankünfte, %d mit Cookie)' % (case, c['reach'], len(hit), sum(r['cookie'] for r in hit)),
              bool(hit) and not any(r['cookie'] for r in hit), s['chain'])
        if case == 'H-key':
            seg = [r for r in rows if r['host'] == 'W' and r['path'] == 'enc.ts']
            check('%s: verschlüsseltes Segment W/enc.ts nur anonym (%d)' % (case, len(seg)), bool(seg) and not any(r['cookie'] for r in seg), s['chain'])
    if c.get('sessredir'):
        bad = [r for r in rows if r['host'] == 'B' or (r['host'] == 'W' and r['path'] in ('part.ts', 'part2.ts') and r['cookie'])]
        check('%s: angemeldeter Abruf folgt keiner Weiterleitung über B; W/part*.ts nie mit Cookie' % case, not any(
            r['cookie'] for r in bad) and not any(r['host'] == 'B' for r in rows), s['chain'])
    if case == 'H-switch':
        held = next((r for r in rows if r.get('reply_t')), None)
        after = [r for r in rows if held and r['role'] == 'hls' and r['t'] > held['reply_t']]
        mp4 = [r for r in rows if r['path'] == 'end.mp4']
        check('%s: Wechsel HLS → MP4 bei laufender Anfrage: W/end.mp4 nur anonym (%d Abrufe), kein HLS-Abruf nach der späten Antwort (%d)'
              % (case, len(mp4), len(after)), bool(held) and bool(mp4) and not any(r['cookie'] for r in mp4) and not after
              and min(r['t'] for r in mp4) < held['reply_t'], s['order'][:8])
    if c.get('allCookie'):
        check('%s: frische Auswahl – alle Kadri-Abrufe mit Sitzung (%d/%d)' % (case, s['cookie'], s['n']), s['n'] > 0 and s['cookie'] == s['n'], s['chain'])
    if c['expect'] != 'any':
        check('%s: gezeigtes Bild %s' % (case, c['expect'].upper()), s['color'] == c['expect'], s['color'])
    if c.get('anew'):
        t = steps[1]
        rows1 = t.pop('rows')
        meas(case + '/1', **t)
        print('TABELLE %s/1 | %s | %d Abrufe | %d mit Cookie | %s' % (case, t['color'], t['n'], t['cookie'], t['chain']))
        check('%s/1: neue ausdrückliche Auswahl nach Schließen – HLS an W mit Sitzung (%d/%d), BLAU (%s)' % (case, t['cookie'], t['n'], t['color']),
              t['n'] > 0 and t['cookie'] == t['n'] and t['color'] == 'blau' and all(r['host'] == 'W' for r in rows1), t['chain'])


def run(pg):
    for case, c in CASES.items():
        if ONLY and case not in ONLY:
            continue
        STATE.update(case=case, step=0, held=0)
        try:
            pg.goto('%s/%s/view' % (W, case))
            pg.wait_for_function('document.getElementById("v").currentTime > 1 && document.getElementById("v").readyState >= 3', timeout=20000)
            pg.evaluate('document.getElementById("v").muted = false')
            time.sleep(1.5)
            steps = [once(pg, case, 0, c)]
            if c.get('anew'):
                STATE['step'] = 1
                # neue ausdrückliche Auswahl nach dem Schließen: dieselbe Seite neu aufgerufen, die jetzt nur W/master lädt
                pg.goto('%s/%s/view?neu' % (W, case))
                pg.wait_for_function('document.getElementById("v").currentTime > 1 && document.getElementById("v").readyState >= 3', timeout=20000)
                pg.evaluate('document.getElementById("v").muted = false')
                time.sleep(1.5)
                steps.append(once(pg, case, 1, dict(expect='blau')))
            if any(x.get('error') for x in steps):
                invalid('%s: Ablauf' % case, str([x.get('error') for x in steps]))
                continue
            verdict(case, c, steps)
        except Exception as e:   # Prüfstand, nicht Produkt
            invalid('%s: Ablauf' % case, type(e).__name__ + ': ' + str(e)[:160])
        finally:
            pg.goto('about:blank')
            time.sleep(0.4)


def main():
    if not media():
        invalid('Medien', 'ffmpeg fehlt')
        return done()  # noqa

    class Quiet(http.server.ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            pass
    s = Quiet(('127.0.0.1', P), Srv)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                               '--unsafely-treat-insecure-origin-as-secure=' + ','.join(BASE.values())])
            ctx.add_cookies([dict(url=u, name='demo', value='1') for u in BASE.values()])
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            run(pg)
            ctx.close()
    finally:
        s.shutdown()
        shutdown()
    done()


if __name__ == '__main__':
    main()
