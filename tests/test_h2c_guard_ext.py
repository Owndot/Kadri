"""H2-C – Schutzgrenzen des kontrollierten MP4-Wegs in der echten Erweiterung (Produkt- oder Testbau, KADRI_EXT).

Loopback-Server Port 8799, www./cdn.kadri-a.test (als sicherer Kontext behandelt, damit Chromium Fetch-Metadaten sendet).
Die Seite spielt vor dem Tipp ein eigenes HLS-Original mit eigenen Stücknamen (o-*); jede Anfrage an die Fall-Adresse
a.mp4 nach dem Tipp stammt damit von Kadri. Rollen am Server (getrennt gezählt, Bytes tatsächlich gesendet):
  probe     Skriptabruf bytes=0-4095 (Kadris Typprobe)      ctl      übrige Skriptabrufe (kontrollierte Bereichsabrufe)
  bg        Skriptabruf aus dem Erweiterungshintergrund (Sec-Fetch-Site none – z. B. die angemeldete Typprobe)
  native    Elementabruf (Sec-Fetch-Dest video/audio) an die Fall-Adresse – von Kadri ausgelöst, verboten
  cookie    je Rolle: wie viele Abrufe die Sitzungs-Cookie trugen
Fälle (jeweils nach echtem Tipp; „nach Start“ = erst wenn Kadri kontrolliert spielt, dann Sprung an eine ungepufferte Stelle):
  E1 HLS-Liste statt MP4 (als video/mp4 ausgeliefert)       E1b DASH-MPD statt MP4
  E2 Dateiwechsel nach Start, Validatoren (ETag wechselt; If-Range → 200)   E2b ohne Validatoren, andere Größe
  E2c ohne Validatoren, gleiche Größe, anderer Inhalt (nicht protokollseitig erkennbar – nur gemessen, siehe Bericht)
  E3 fehlerhafte Teilantwort nach Start (Content-Range verschoben)    E4 Range ignoriert (200, 45 MB) – früher Abbruch
  E4b Range ignoriert schon bei der eigenen Typprobe – kein zweiter Abruf
  E5 Verbindungsabbruch mitten im Körper nach Start (begrenzte Wiederholung)    E6 Ressourcengrenze (moov 20 MiB)
  E7 schnelles Wiederöffnen (3× Tipp/Schließen, dann Wiedergabe)   E8 Navigation während des Ladens   E9 schnelles Spulen
  E10 stockende Quelle (Körper bleibt nach 64 KiB stehen), Sprung an ungepufferte Stelle: Wiedergabe dort ohne die 15-s-Frist
  E11 stockende Quelle, Schließen: die hängende Verbindung wird sofort beendet (nicht erst nach der Frist)
  L1 angemeldete MP4 fremder Origin (Cookie nötig): kein angemeldeter Kadri-Abruf, keine Rechteerweiterung
  L2 angemeldete MP4 gleicher Origin: kontrollierte Wiedergabe im belegten Sitzungspfad (Cookie der Seite)
Erwartung überall: kein Elementabruf durch Kadri, Kadris Hauptelement nie mit Netzadresse, kein ungeschützter Rückfall
(abgelehnt → Spiegelung der weiterlaufenden Seite mit Grund oder Hinweis), keine Abrufe nach Schließen/Navigation."""
import collections, hashlib, http.server, json, os, re, select, socket, threading, time
from pathlib import Path

import h2c_media
from common import WEB, button_center, check, done, exit_code, guarded, invalid, launch, online, real_tap, shutdown, sync_playwright
from h2c_ui import bar_box, click, ctlstats, kadri, meas, show_ctl, wait_play

PORT = 8799
CDN = 'http://cdn.kadri-a.test:%d/' % PORT
WWW = 'http://www.kadri-a.test:%d/' % PORT
ONLY = set(x for x in os.environ.get('H2C_ONLY', '').split(',') if x)
W = Path(WEB)
SEG = sorted(p.name for p in (W / 'hls2/a').glob('seg*.m4s'))
MASTER = '#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-STREAM-INF:BANDWIDTH=150000,RESOLUTION=320x180,CODECS="vp09.00.10.08,opus"\n%s\n'
COOKIE = 'kadri_sid=s1'
LM = 'Mon, 01 Jan 2024 00:00:00 GMT'
DATA = {k: (W / p).read_bytes() for k, p in (('fs', 'h2c/avc_fs.mp4'), ('tail', 'h2c/avc_tail.mp4'), ('vp', 'h2b/prog_fs.mp4'))}
CASES = {
    'E1': dict(mode='hls'), 'E1b': dict(mode='mpd'),
    'E2': dict(file='large', after='switch', v2='tail'), 'E2b': dict(file='large', after='switch', v2='vp', noval=True),   # (large: länger als der Vorrat)
    'E2c': dict(after='switch', v2='tail', noval=True, measure=True),
    'E3': dict(file='large', after='badrange'), 'E4': dict(mode='ignore', file='large'), 'E4b': dict(mode='ignoreall', file='large'), 'E5': dict(file='large', after='abort', watch=16), 'E6': dict(file='limit'),
    'E7': dict(reopen=3), 'E8': dict(file='large', slow=True, nav=True), 'E9': dict(file='large', storm=5, slow=True),
    'E10': dict(file='large', after='stall', stallSeek=True), 'E11': dict(file='large', after='stall', stallClose=True),
    'E12': dict(mismatch=True),  # bisherige Seitenliste (60 s) gegen eine abweichende 40-s-Datei
    'L1': dict(page=WWW, login=True, cors=True), 'L2': dict(login=True),
}
LOG, ST, LOCK = [], {}, threading.Lock()


def media_pl(base, init, seg):
    out, i = [], 0
    for line in (W / 'hls2/a/index.m3u8').read_text().splitlines():
        if line.startswith('#EXT-X-MAP'):
            out.append('#EXT-X-MAP:URI="%s"' % (base + init))
        elif line.startswith('seg'):
            out.append(base + seg(i)); i += 1
        else:
            out.append(line)
    return '\n'.join(out) + '\n'


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def handle(self):
        try:
            super().handle()
        except OSError:   # vom Client abgebrochene Verbindung (Kadri bricht ab) – gewollt, kein Serverfehler
            pass

    def log_message(self, *a):
        pass

    def out(self, status, body, hd, r=None, slow=False, cut=None):
        self.send_response(status)
        for k, v in hd.items():
            self.send_header(k, v)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        lim = len(body) if cut is None else cut
        try:
            for i in range(0, lim, 65536):
                n = min(65536, lim - i)
                self.wfile.write(body[i:i + n])
                self.wfile.flush()
                if r is not None:
                    r['sent'] += n
                if slow:
                    time.sleep(0.05)
            if cut is not None:
                self.close_connection = True
                try:
                    self.connection.shutdown(2)
                except OSError:
                    pass
        except OSError:
            if r is not None:
                r['aborted'] = True
        finally:
            if r is not None:
                r['end'] = time.time()

    def do_OPTIONS(self):
        hd = {}
        if self.headers.get('Origin'):
            hd = {'Access-Control-Allow-Origin': self.headers['Origin'], 'Access-Control-Allow-Methods': 'GET',
                  'Access-Control-Allow-Headers': 'range, if-range', 'Access-Control-Max-Age': '600', 'Vary': 'Origin'}
        self.out(204, b'', hd)

    def do_GET(self):
        path, _, q = self.path.partition('?')
        if path == '/view':
            c = CASES[q.split('-')[0]]
            body = ('<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><body style="margin:0">'
                    '<video id=v autoplay loop playsinline muted style="width:100%%;height:225px" src="%sc/%s/a.mp4"></video>' % (CDN, q))
            return self.out(200, body.encode(), {'Content-Type': 'text/html', 'Cache-Control': 'no-store'})
        if not path.startswith('/c/'):
            return self.out(404, b'', {})
        _, _, cid, name = path.split('/', 3)
        key = name.split('.')[0]
        base = CDN + 'c/' + cid + '/'
        c = CASES.get(cid.split('-')[0], {})
        s = ST.setdefault(cid, dict(phase='pre', armed=False, open=0, maxOpen=0))
        dest, site = self.headers.get('Sec-Fetch-Dest', ''), self.headers.get('Sec-Fetch-Site', '')
        cookie = COOKIE in (self.headers.get('Cookie') or '')
        rg = self.headers.get('Range', '')
        cors = {}
        if self.headers.get('Origin') and c.get('cors', True):
            cors = {'Access-Control-Allow-Origin': self.headers['Origin'], 'Vary': 'Origin',
                    'Access-Control-Expose-Headers': 'Content-Range, Content-Length, ETag, Last-Modified'}
        original = ORIGINALS.get(c.get('file', 'fs')) if not c.get('mismatch') else None
        if original and name in original:
            mime = 'application/vnd.apple.mpegurl' if name.endswith('.m3u8') else 'video/mp4'
            return self.out(200, original[name], dict(cors, **{'Content-Type': mime, 'Cache-Control': 'no-store'}))
        if key == 'orig' or key.startswith('o-'):
            if key == 'orig':
                return self.out(200, media_pl(base, 'o-init.mp4', lambda i: 'o-' + SEG[i]).encode(), dict(cors, **{'Content-Type': 'application/vnd.apple.mpegurl', 'Cache-Control': 'no-store'}))
            return self.out(200, (W / 'hls2/a' / name[2:]).read_bytes(), dict(cors, **{'Content-Type': 'video/mp4', 'Cache-Control': 'no-store'}))
        if s['phase'] == 'pre':
            if key == 'a' and dest in ('video', 'audio'):
                master = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=3000000\n%s\n' if original else MASTER
                return self.out(200, (master % (base + 'orig.m3u8')).encode(), {'Content-Type': 'application/vnd.apple.mpegurl', 'Cache-Control': 'no-store'})
            return self.out(404, b'', {})
        role = ('native' if dest in ('video', 'audio') else 'bg' if site == 'none' else 'unklar' if dest != 'empty' else
                'probe' if rg == 'bytes=0-4095' else 'resolve' if rg == 'bytes=0-1' else 'ctl')
        r = dict(cid=cid, t=time.time(), role=role, range=rg, cookie=cookie, ifrange=self.headers.get('If-Range', ''), sent=0, armed=s['armed'])
        with LOCK:
            LOG.append(r)
            s['open'] += 1; s['maxOpen'] = max(s['maxOpen'], s['open'])
        try:
            self.media(c, s, r, rg, cors)
        finally:
            with LOCK:
                s['open'] -= 1

    def media(self, c, s, r, rg, cors):
        if c.get('login') and not r['cookie']:
            r['status'] = 403
            return self.out(403, b'', dict(cors, **{'Cache-Control': 'no-store'}), r)
        mode = c.get('mode', '')
        if r['role'] == 'ctl' and mode == 'hls':
            return self.part(DATA['_hls'], rg, r, cors, etag='"hls"')
        if r['role'] == 'ctl' and mode == 'mpd':
            return self.part(DATA['_mpd'], rg, r, cors, etag='"mpd"')
        data, etag = DATA[c.get('file', 'fs')], DATA['etag:' + c.get('file', 'fs')]
        armed = s['armed'] and r['role'] == 'ctl'
        if armed and c.get('after') == 'switch':
            data, etag = DATA[c['v2']], DATA['etag:' + c['v2']]
            r['v2'] = True
        if (r['role'] == 'ctl' and mode == 'ignore') or (r['role'] in ('ctl', 'probe') and mode == 'ignoreall'):
            r['status'] = 200
            return self.out(200, data, dict(cors, **{'Content-Type': 'video/mp4', 'ETag': etag, 'Cache-Control': 'no-store'}), r, slow=False)
        x, _, y = rg[6:].partition('-')
        if armed and c.get('after') == 'stall' and int(y or 1 << 40) - int(x or 0) >= 1 << 17:   # Film; ein Vorschaubild (wenige KB) wäre mit den 64 KiB fertig
            # Auf Loopback können mehrere Bereiche innerhalb von 50 ms
            # eintreffen. Genau den tatsächlich angehaltenen Abruf markieren.
            with LOCK:
                selected = s.setdefault('stallRequest', r) is r
            if selected:
                return self.stall(data, rg, r, cors, etag, s)
        return self.part(data, rg, r, cors, etag=None if c.get('noval') else etag, slow=c.get('slow'),
                         shift=512 if armed and c.get('after') == 'badrange' else 0, cut=armed and c.get('after') == 'abort')

    def stall(self, data, rg, r, cors, etag, s):
        """Kopf und 64 KiB senden, dann stehen bleiben (höchstens 20 s); bemerkt, wenn der Client die Verbindung schließt."""
        x, _, y = rg[6:].partition('-')
        lo = int(x or 0); hi = min(int(y), len(data) - 1)
        self.send_response(206)
        for k, v in dict(cors, **{'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store', 'ETag': etag, 'Last-Modified': LM,
                                  'Content-Range': 'bytes %d-%d/%d' % (lo, hi, len(data)), 'Content-Length': str(hi - lo + 1)}).items():
            self.send_header(k, v)
        self.end_headers()
        r['status'] = 206
        try:
            self.wfile.write(data[lo:lo + 65536]); self.wfile.flush(); r['sent'] += 65536
            s['stalled'] = True
            t_end = time.time() + 20
            while time.time() < t_end:
                rd, _, _ = select.select([self.connection], [], [], 0.1)
                if rd and not self.connection.recv(1, socket.MSG_PEEK):
                    r['aborted'] = True; break
        except OSError:
            r['aborted'] = True
        r['end'] = time.time()
        self.close_connection = True

    def part(self, data, rg, r, cors, etag=None, slow=False, shift=0, cut=False):
        hd = dict(cors, **{'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store'})
        if etag:
            hd['ETag'] = etag; hd['Last-Modified'] = LM
        ir = self.headers.get('If-Range')
        if not rg.startswith('bytes=') or (ir and ir != etag):   # RFC 9110: If-Range passt nicht → ganze Darstellung
            r['status'] = 200
            return self.out(200, data, hd, r, slow=slow)
        x, _, y = rg[6:].partition('-')
        lo = int(x or 0); hi = min(int(y) if y else len(data) - 1, len(data) - 1)
        hd['Content-Range'] = 'bytes %d-%d/%d' % (lo + shift, hi + shift, len(data))
        r['status'] = 206
        body = data[lo:hi + 1]
        return self.out(206, body, hd, r, slow=slow, cut=(len(body) // 2) if cut else None)


def roles(cid, lo=0.0, hi=1e12):
    c = collections.defaultdict(lambda: dict(n=0, sent=0, cookie=0))
    for e in LOG:
        if e['cid'] == cid and lo <= e['t'] < hi:
            x = c[e['role']]; x['n'] += 1; x['sent'] += e['sent']; x['cookie'] += int(e['cookie'])
    return {k: dict(v) for k, v in c.items()}


def state(pg):
    k = kadri(pg)
    m = k.get('main') or {}
    return dict(src=m.get('src'), obj=m.get('obj'), t=m.get('t'), paused=m.get('paused'), w=m.get('w'),
                ctl=ctlstats(k), ind=(k.get('ind') or {}).get('text'), toast=(k.get('toast') or {}).get('text'), direct=(k.get('vp') or {}).get('d') if (k.get('vp') or {}).get('up') else '')


def watch(pg, secs, seen):
    """Zustand über `secs` Sekunden verfolgen: Netzadresse am Hauptelement, gesehene Hinweise, letzter Controllerzustand."""
    t_end = time.time() + secs
    last = {}
    while time.time() < t_end:
        st = state(pg)
        seen['netsrc'] = seen.get('netsrc', False) or st['src'] in ('http', 'https')
        for k in ('ind', 'toast'):
            if st.get(k):
                seen.setdefault(k, []).append(st[k]) if st[k] not in seen.get(k, []) else None
        if st['ctl']:
            last = st['ctl']
            seen.setdefault('states', []).append(st['ctl']['state']) if st['ctl']['state'] not in seen.get('states', []) else None
        seen['final'] = st
        time.sleep(0.25)
    seen['ctlLast'] = last
    return seen


def jump_unbuffered(pg, frac=0.9):
    show_ctl(pg)
    box = bar_box(pg)
    if not box:
        return False
    pg.mouse.click(box[0] + frac * (box[1] - box[0]), box[2])
    return True


def page_play(pg):
    pg.evaluate('() => { const v = document.getElementById("v"); v.muted = false; return v.play().catch(() => {}); }')


def run(ctx):
    ctx.add_cookies([{'name': 'kadri_sid', 'value': 's1', 'domain': 'cdn.kadri-a.test', 'path': '/'}])
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    res = {}
    for i, case in enumerate([c for c in CASES if not ONLY or c in ONLY]):
        c = CASES[case]
        if c.get('file', 'fs') not in DATA:
            invalid('%s: Medium fehlt' % case); continue
        cid = '%s-%d-%d' % (case, i, int(time.time() * 1000) % 100000)
        ST[cid] = dict(phase='pre', armed=False, open=0, maxOpen=0)
        pg.goto(c.get('page', CDN) + 'view?' + cid)
        try:
            pg.wait_for_function('document.getElementById("v").currentTime > 1.0', timeout=25000)
        except Exception:
            invalid('%s: Seite spielt nicht' % case); continue
        pg.evaluate('document.getElementById("v").muted = false')
        time.sleep(2.5)
        ST[cid]['phase'] = 'live'
        t_tap = time.time()
        r = dict(seen={})
        if not real_tap(pg):
            invalid('%s: echter Tipp nicht zugestellt' % case); continue
        seen = r['seen']
        if c.get('reopen'):
            cyc = []
            for k in range(c['reopen']):
                time.sleep(0.4)
                cyc.append(click(pg, 'Schließen'))
                time.sleep(0.3)
                page_play(pg); time.sleep(1.2)
                cyc.append(real_tap(pg))
            r['cycles'] = cyc
        if c.get('after') == 'stall':
            dt, _ = wait_play(pg, time.time() + 12)
            r['startedBeforeArm'] = dt is not None and state(pg)['src'] == 'blob'
            ST[cid]['armed'] = True
            t0 = time.time()
            while time.time() < t0 + 15 and not ST[cid].get('stalled'):
                time.sleep(0.1)
            r['stallBegan'] = bool(ST[cid].get('stalled'))
            time.sleep(1.0)
            stalled = ST[cid].get('stallRequest')
            if c.get('stallSeek'):
                t_j = time.time()
                r['jump'] = jump_unbuffered(pg)
                for _ in range(20):
                    k = state(pg)
                    if (k['t'] or 0) > 80:
                        break
                    time.sleep(0.05)
                dt, m = wait_play(pg, time.time() + 16, near=state(pg)['t'])
                r['seekS'] = round(time.time() - t_j, 2) if dt is not None else None
                r['landed'] = round(m.get('t', 0), 1)
            else:
                t_j = time.time()
                r['closeClick'] = click(pg, 'Schließen')
                time.sleep(2.0)
            r['stalledReq'] = dict(aborted=stalled.get('aborted', False),
                                   endAfter=round(stalled['end'] - t_j, 3) if stalled.get('end') else None) if stalled else None
            watch(pg, 1, seen)
        elif c.get('after'):
            dt, _ = wait_play(pg, time.time() + 12)
            r['startedBeforeArm'] = dt is not None and state(pg)['src'] == 'blob'
            r['ctlAtArm'] = state(pg)['ctl']
            # Bereits der nächste Fülleabruf kann den Player schließen.
            # Deshalb auch die Geometrie vor dem Scharfschalten messen.
            show_ctl(pg)
            box = bar_box(pg)
            if not box:
                invalid(case + ': Spulleiste fehlt vor dem Scharfschalten')
            t_arm = time.time()
            ST[cid]['armed'] = True
            r['jump'] = bool(box)
            if box:
                pg.mouse.click(box[0] + 0.9 * (box[1] - box[0]), box[2])
            watch(pg, c.get('watch', 10), seen)
            r['afterArm'] = roles(cid, t_arm)
        elif c.get('nav'):
            time.sleep(1.5)
            r['beforeNav'] = state(pg)
            t_nav = time.time()
            pg.goto('about:blank')
            time.sleep(4)
            r['startedAfterNav'] = sum(1 for e in LOG if e['cid'] == cid and e['t'] > t_nav + 0.3)
            r['sentAfterNav'] = sum(e['sent'] for e in LOG if e['cid'] == cid and e['t'] > t_nav + 0.3)
            r['openAfterNav'] = ST[cid]['open']
        elif c.get('storm'):
            dt, _ = wait_play(pg, time.time() + 12)
            r['startedBeforeStorm'] = dt is not None
            show_ctl(pg)
            t0 = state(pg)['t'] or 0
            box = bar_box(pg)
            if not box:
                invalid(case + ': Spulleiste fehlt')
                continue
            # Vor dem ersten Klick war die vorherige Position noch gültig.
            # Geometrie vorher messen, sonst zählt sogar ein regulär beendeter
            # Abruf während des Einblendens als überholtes Sprungziel.
            t_s = time.time()
            for k in range(c['storm']):
                pg.mouse.click(box[0] + (0.3 + 0.12 * k) * (box[1] - box[0]), box[2])
                time.sleep(0.12)
            dt, m = wait_play(pg, time.time() + 12)
            r['playsAfterStorm'] = dt is not None
            r['landed'] = round(m.get('t', 0), 1); r['tBefore'] = round(t0, 1)
            r['storm'] = roles(cid, t_s)
            tot = len(DATA['large'])
            def span(rg):
                a, _, b = rg[6:].partition('-')
                return int(a), int(b) - int(a) + 1
            # Zeitlage eines Bereichs (Datei mit nahezu konstanter Rate: Bytelage / Gesamtgröße × 120 s)
            r['stormLog'] = [dict(dt=round(e['t'] - t_s, 2), at=round(span(e['range'])[0] / tot * 120, 1), len=span(e['range'])[1], sent=e['sent'], aborted=e.get('aborted', False))
                             for e in LOG if e['cid'] == cid and e['t'] >= t_s - 0.05 and e['role'] == 'ctl']
            watch(pg, 3, seen)
        else:
            watch(pg, 10, seen)
        if not c.get('nav') and not c.get('stallClose'):
            st = state(pg)
            r['final'] = st
            # show_ctl kann selbst 600 ms warten. Transport vor dem
            # Schließklick getrennt ausweisen, Nachfrist unverändert 500 ms.
            t_prepare = time.time()
            present = bool(kadri(pg).get('vp'))
            if present:
                show_ctl(pg)
            pos = button_center(pg, 'Schließen') if present else None
            t_close = time.time()
            r['closeClick'] = bool(pos)
            if pos:
                pg.mouse.click(*pos)
            time.sleep(3)
            if kadri(pg).get('vp'):
                invalid(case + ': Schließen nicht bestätigt')
            arrivals = [e['t'] for e in LOG if e['cid'] == cid and e['role'] in ('probe', 'ctl', 'bg', 'resolve', 'native')]
            r['beforeClick'] = sum(t_prepare + 0.5 < t < t_close for t in arrivals)
            r['afterClose'] = sum(t > t_close + 0.5 for t in arrivals)
        r['net'] = roles(cid, t_tap)
        r['maxOpen'] = ST[cid]['maxOpen']
        r['ignored'] = [dict(status=e.get('status'), sent=e['sent'], aborted=e.get('aborted', False)) for e in LOG if e['cid'] == cid and e['role'] in ('ctl', 'probe')][:3] if c.get('mode') in ('ignore', 'ignoreall') else None
        res[case] = r
        meas(case, **r)
        pg.goto('about:blank'); time.sleep(0.5)
    verdict(res)


def nonative(r):
    return (r['net'].get('native') or {}).get('n', 0) == 0 and not r['seen'].get('netsrc')


def safe_end(r):
    """sicher behandelt: kein eigener Netzweg mehr. Entweder bedient Kadri das weiterlaufende Original der Seite
    (Direktmodus, src/165 – dort lädt weiterhin nur das Element der Seite) oder Spiegelung oder Hinweis"""
    f = r.get('final') or {}
    hints = ' '.join((r['seen'].get('ind') or []) + (r['seen'].get('toast') or []))
    if f.get('direct'):   # Kadris eigenes Element liegt still daneben: keine Netzadresse, kein Bild, keine laufende Zeit
        return f.get('src') in ('', 'blob') and not f.get('w') and not f.get('t') and (f.get('src') == '' or bool(f.get('paused'))), hints
    return f.get('src') != 'blob' and (bool(f.get('obj')) or bool(hints)), hints


def verdict(res):
    for case, r in res.items():
        check('%s: kein Elementabruf durch Kadri, Hauptelement nie mit Netzadresse, keine Abrufe nach Schließen' % case,
              nonative(r) and not r.get('afterClose') and not r.get('startedAfterNav'), dict(net=r['net'], after=r.get('afterClose')))
    exp = {'E1': ('hls', 'HLS-Liste statt MP4'), 'E1b': ('dash', 'DASH-Manifest statt MP4'), 'E3': ('range', 'Content-Range passt nicht'),
           'E4': ('range', 'Range ignoriert'), 'E4b': ('range', 'Range ignoriert'), 'E6': ('limit', 'zu groß'), 'E2': ('changed', 'Quelle geändert'), 'E2b': ('changed', 'Quelle geändert'),
           'E5': ('transient', 'Verbindung abgebrochen')}
    for case, (kind, txt) in exp.items():
        r = res.get(case)
        if not r:
            continue
        last = r['seen'].get('ctlLast') or {}
        ok_end, hints = safe_end(r)
        # Grund aus dem letzten Controllerzustand oder – schließt der Player danach (Original schon angehalten, src/170
        # useCapture) – aus dem sichtbaren Hinweis
        body = (((last.get('state') == 'abgelehnt' and txt in last.get('why', '')) or (txt and txt in hints) or (r.get('final') or {}).get('direct')) and ok_end)
        if CASES[case].get('after'):
            guarded('%s (nach erfolgreichem Start): abgelehnt (%s), danach kein ungeschützter Rückfall – Original der Seite bedient, Spiegelung bzw. Hinweis mit Grund' % (case, txt or 'Netzfehler'),
                    body, r.get('startedBeforeArm') and r.get('jump'),
                    dict(last=last, final=r.get('final'), hints=hints, afterArm=r.get('afterArm')), why='Start vor dem Fehler nicht erreicht')
        else:
            check('%s: abgelehnt (%s), kein ungeschützter Rückfall – Original der Seite bedient, Spiegelung bzw. Hinweis mit Grund' % (case, txt),
                  body, dict(last=last, final=r.get('final'), hints=hints, net=r['net']))
    if 'E12' in res:
        m = res['E12']
        check('E12: abweichende Dauer trotz identischer Adresse, nie als eigener Player – Kadri bedient das Original der Seite',
              nonative(m) and m['net'].get('ctl', {}).get('n', 0) > 0 and
              bool(m['final'].get('direct')) and safe_end(m)[0], m.get('final'))
    e2 = res.get('E2')
    if e2:
        v2 = [e for e in LOG if e['cid'].startswith('E2-') and e.get('v2')]
        check('E2: keine Daten der neuen Dateiversion angehängt – jede v2-Antwort war 200 (If-Range) und wurde abgebrochen',
              all(e.get('status') == 200 for e in v2) and bool(v2) and all(e['ifrange'] for e in v2), [dict(status=e.get('status'), sent=e['sent'], ifr=bool(e['ifrange'])) for e in v2])
    e2b = res.get('E2b')
    if e2b:
        check('E2b: ohne Validatoren, andere Größe – abgelehnt an der Gesamtgröße vor dem Lesen des Körpers',
              'Gesamtgröße' in ((e2b['seen'].get('ctlLast') or {}).get('why', '')) or 'Gesamtgröße' in safe_end(e2b)[1], dict(last=e2b['seen'].get('ctlLast'), hints=safe_end(e2b)[1]))
    e4b = res.get('E4b')
    if e4b and e4b.get('ignored') is not None:
        ig = e4b['ignored']
        check('E4b: Range ignoriert schon bei der eigenen Typprobe – genau dieser eine Abruf (200, früh abgebrochen, vom Server gesendet %s), kein weiterer Abruf des Controllers' % [e['sent'] for e in ig],
              len(ig) == 1 and ig[0]['status'] == 200 and ig[0]['aborted'] and ig[0]['sent'] < 16 * 2 ** 20 and not (e4b['net'].get('ctl') or {}).get('n'), dict(ignored=ig, net=e4b['net']))
    e4 = res.get('E4')
    if e4 and e4.get('ignored'):
        e4['ignored'] = [e for e in e4['ignored'] if e['status'] == 200] or [dict(status=None, sent=0, aborted=False)]
        s0 = e4['ignored'][0]
        check('E4: ignorierte Range früh gestoppt – erste Antwort 200, Verbindung vom Client beendet, vom Server gesendet %d von %d Bytes (< 16 MiB), Kadri gelesen 0' % (s0['sent'], len(DATA['large'])),
              s0['status'] == 200 and s0['sent'] < 16 * 2 ** 20 and s0['aborted'] and len(e4['ignored']) == 1, e4['ignored'])
    e5 = res.get('E5')
    if e5:
        rg = collections.Counter(e['range'] for e in LOG if e['cid'].startswith('E5-') and e['role'] == 'ctl' and e['armed'])
        # Seit 1.12.41 sitzt Kadri Netzaussetzer aus: nach 1 + 2 schnellen Versuchen je Sekunde einer; ohne Vorrat (gerade gespult) zehn Sekunden
        film = [e for e in LOG if e['cid'].startswith('E5-') and e['role'] == 'ctl' and e['armed'] and (lambda m: m and int(m[2]) - int(m[1]) > 60000)(re.match(r'bytes=(\d+)-(\d+)$', e['range']))]
        gaps = [round(b['t'] - a['t'], 2) for a, b in zip(film, film[1:])]
        check('E5: Verbindungsabbrüche – begrenzt wiederholt (derselbe Bereich, nach drei Versuchen höchstens einer je Sekunde, höchstens 16, danach Schluss)',
              3 <= len(film) <= 16 and len({e['range'] for e in film}) == 1 and all(g >= 0.95 for g in gaps[2:]) and film[-1]['t'] - film[0]['t'] < 14, dict(film=[(e['range'], round(e['t'], 1)) for e in film], alle=dict(rg)))
    e6 = res.get('E6')
    if e6:
        s = (e6['net'].get('ctl') or {}).get('sent', 0)
        check('E6: moov 20 MiB – vor dem Lesen abgelehnt (gesendet %d Bytes ≤ Kopf 64 KiB)' % s, s <= 65536 + 16, e6['net'])
    e7 = res.get('E7')
    if e7:
        f = e7.get('final') or {}
        check('E7: schnelles Wiederöffnen (3× Tipp/Schließen) – danach kontrollierte Wiedergabe, keine verwaisten Abrufe, höchstens 1 offener Abruf am Server',
              all(e7.get('cycles', [])) and f.get('src') == 'blob' and (f.get('ctl') or {}).get('state') == 'spielt' and e7['maxOpen'] <= 2,
              dict(cycles=e7.get('cycles'), final=f, maxOpen=e7['maxOpen']))
    e8 = res.get('E8')
    if e8:
        check('E8: Navigation während des Ladens – 0 neue Abrufe danach, keine offene Antwort mehr', e8['startedAfterNav'] == 0 and e8['openAfterNav'] == 0,
              dict(started=e8['startedAfterNav'], sent=e8['sentAfterNav'], open=e8['openAfterNav'], before=e8.get('beforeNav')))
    e9 = res.get('E9')
    if e9:
        stale = [x for x in e9.get('stormLog', []) if x['at'] < e9.get('landed', 0) - 4]
        guarded('E9: schnelles Spulen (5 Sprünge, gedrosselte Leitung) – Wiedergabe an der letzten Stelle; überholte Ziele samt beim ersten Sprung laufendem Fülleabruf: höchstens ein Abruf je Sprung, jeder vorzeitig beendet (%d Abrufe, %d Bytes)' % (len(stale), sum(x['sent'] for x in stale)),
                e9.get('playsAfterStorm') and e9.get('landed', 0) > 80 and len(stale) <= CASES['E9']['storm'] and all(x['sent'] < x['len'] for x in stale),
                e9.get('startedBeforeStorm') and (e9['storm'].get('ctl') or {}).get('n', 0) > 0,
                dict(landed=e9.get('landed'), before=e9.get('tBefore'), stale=stale, storm=e9['storm'], maxOpen=e9['maxOpen']), why='Sprünge nicht zugestellt (keine Abrufe nach den Klicks)')
    e10 = res.get('E10')
    if e10:
        guarded('E10 stockende Quelle + Sprung: Wiedergabe am Ziel nach %s s (< 5 s, nicht erst nach der 15-s-Frist), hängender Abruf beendet' % e10.get('seekS'),
                e10.get('seekS') is not None and e10['seekS'] < 5 and e10.get('landed', 0) > 80 and (e10.get('stalledReq') or {}).get('aborted') and e10['stalledReq']['endAfter'] is not None and e10['stalledReq']['endAfter'] >= 0,
                e10.get('startedBeforeArm') and e10.get('stallBegan') and e10.get('jump'), dict(seekS=e10.get('seekS'), landed=e10.get('landed'), stalled=e10.get('stalledReq')),
                why='Stockung nicht erreicht')
    e11 = res.get('E11')
    if e11:
        sr = e11.get('stalledReq') or {}
        guarded('E11 stockende Quelle + Schließen: hängende Verbindung binnen 1,5 s beendet (%s s)' % sr.get('endAfter'),
                bool(sr.get('aborted')) and sr.get('endAfter') is not None and 0 <= sr['endAfter'] < 1.5,
                e11.get('startedBeforeArm') and e11.get('stallBegan') and e11.get('closeClick'), dict(stalled=sr), why='Stockung nicht erreicht')
    l1 = res.get('L1')
    if l1:
        cook = sum(v['cookie'] for k, v in l1['net'].items() if k != 'native')
        check('L1 angemeldete MP4 fremder Origin: 0 angemeldete Kadri-Abrufe (höchstens eine Probe im Hintergrund, ohne Cookie), kein eigener Netzweg, Original der Seite bedient',
              cook == 0 and (l1['net'].get('bg') or {}).get('n', 0) <= 1 and safe_end(l1)[0] and bool((l1.get('final') or {}).get('direct')), dict(net=l1['net'], final=l1.get('final')))
    l2 = res.get('L2')
    if l2:
        f = l2.get('final') or {}
        ctl = l2['net'].get('ctl') or {}
        check('L2 angemeldete MP4 gleicher Origin: kontrollierte Wiedergabe im Sitzungspfad der Seite (alle Bereichsabrufe mit dem Cookie der Seite, kein Hintergrundabruf)',
              f.get('src') == 'blob' and (f.get('ctl') or {}).get('state') == 'spielt' and ctl.get('n', 0) > 0 and ctl.get('cookie') == ctl.get('n') and (l2['net'].get('bg') or {}).get('n', 0) == 0,
              dict(final=f, net=l2['net']))
    e2c = res.get('E2c')
    if e2c:
        print('MESSUNG E2c (ohne Validatoren, gleiche Größe – protokollseitig nicht erkennbar): %s' % json.dumps(dict(last=e2c['seen'].get('ctlLast'), final=e2c.get('final'), hints=safe_end(e2c)[1]), ensure_ascii=False), flush=True)


ORIGINALS = {}


def build_media():
    DATA['_hls'] = media_pl('', 'init.mp4', lambda i: SEG[i]).encode()
    DATA['_mpd'] = b'<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static"><Period><AdaptationSet/></Period></MPD>\n'
    if any(c.get('file') == 'large' for k, c in CASES.items() if not ONLY or k in ONLY):
        DATA['large'] = Path(h2c_media.large()).read_bytes()
    for kind in ('fs', 'large'):
        if kind in DATA:
            ORIGINALS[kind] = h2c_media.original_hls(DATA[kind])
    fs = DATA['fs']
    ftyp = fs[:int.from_bytes(fs[:4], 'big')]
    size = 20 * 2 ** 20
    DATA['limit'] = ftyp + size.to_bytes(4, 'big') + b'moov' + bytes(size - 8) + (8).to_bytes(4, 'big') + b'mdat'
    for k in list(DATA):
        if not k.startswith(('_', 'etag:')):
            DATA['etag:' + k] = '"%s"' % hashlib.sha1(DATA[k]).hexdigest()[:20]


build_media()
ONLINE = online()   # (E5: Browser meldet sonst „offline“, dann wartet Kadri absichtlich länger)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server',
                                           '--unsafely-treat-insecure-origin-as-secure=%s,%s' % (WWW[:-1], CDN[:-1])])
        try:
            run(ctx)
        finally:
            ctx.close()
finally:
    srv.shutdown()
    shutdown()
done()
raise SystemExit(exit_code())
