"""H2-C – Hauptplayer: steuerbare MP4-Wiedergabe in der echten Produktoberfläche (KADRI_EXT = dist/chrome: geschlossenes
Shadow-DOM, Bedienung nur über echte Mausklicks an CDP-ermittelten Lagen, Zustand über CDP).

Je Fall: echter Tipp auf Kadris Knopf → welcher Wiedergabeweg entsteht, und was tatsächlich geht:
  Start (Bild, Zeit läuft) · Ton (dekodierte Tonbytes wachsen, Element nicht stumm) · Pause/Weiter („Wiedergabe“ 2×) ·
  „10 s vor“ / „10 s zurück“ · Sprung über die Positionsleiste an eine VORHER NICHT GEPUFFERTE Stelle (Ziel erreicht, läuft
  weiter, Ton wächst weiter) · Schließen (Player weg, danach keine Abrufe Kadris) · Wiederöffnen (die Seite spielt wieder –
  der Nutzer startet sie selbst, Kadri startet ein Original mit Netzadresse nicht – erneuter Tipp, Start)
Messwerte: Startzeit (Tipp → Bild läuft), Spulzeit (Klick → Zielposition läuft), Puffer (max. Sekunden voraus/gesamt), Abrufe
und Bytes je Rolle am Server (getrennt: probe = Typprobe bytes=0-4095 · ctl = übrige Abrufe mit Sec-Fetch-Dest empty
(Kadris kontrollierte Bereichsabrufe) · element = Elementabrufe (Sec-Fetch-Dest video/audio; Seite oder natives Kadri) ·
preflight = OPTIONS) und Kadris tatsächlich gelesene Bytes (Diagnosezähler) – getrennt von den gesendeten.
Sicherheitsinvariante (immer geprüft): Kadris Hauptelement trägt nie eine Netzadresse als Quelle.
Fälle (Loopback-Server Port 8798, www./cdn.kadri-a.test):
  A1 VP9/Opus, Index vorn, gleiches Origin     A2 VP9/Opus, Index hinten, fremd + CORS     A3 VP9/Opus fragmentiert (mfra), gleiches Origin
  B1 H.264/AAC, Index vorn, gleiches Origin    B2 H.264/AAC, Index hinten, fremd + CORS    B3 H.264/AAC fragmentiert, fremd + CORS
  G1 große H.264/AAC (720p, 120 s, ~45 MB, mit Zeitmarke im Bild), gleiches Origin – ohne die Datei vorher ganz zu laden
Sprungprüfung (je Fall vorwärts und rückwärts an ungepufferte Stellen): Soll vor der Aktion aus der Referenzdauer der Datei
(ffprobe) und der auf ganze Pixel gerundeten Klicklage in der nutzbaren Reglerbreite (Breite − 2 × 7 px); Ist aus dem ersten
nach dem Sprung gezeigten Bild (requestVideoFrameCallback) – bei G1 aus der Bildnummer im Bild (Zeitmarke), sonst aus der
Präsentationszeit. Toleranz 0,5 s plus die zwischen Landung und Bild verstrichene Wiedergabezeit. Kein Bild/keine
Zeitmarke lesbar oder Ziel vorher gepuffert = INVALID (Messung trägt nicht), Bild klar daneben = FAIL (Playerfehler).
  X1 fremd, CORS ohne lesbare Content-Range  X2 fremd ohne CORS    (die Seite darf nicht lesen: eigener Player, Kadris Hintergrund liest anonym)
Vergleich: derselbe Prüfer gegen die Stände 638ba06 (natives Laden) und ad25493 (Variante B) – Klassen und Messwerte."""
import collections, hashlib, http.server, json, os, re, threading, time
from pathlib import Path

import h2c_media
from common import WEB, check, done, exit_code, invalid, launch, shutdown, sync_playwright
from h2c_ui import click, ctlstats, functions, kadri, meas, open_once, orig

PORT = 8798
CDN = 'http://cdn.kadri-a.test:%d/' % PORT
WWW = 'http://www.kadri-a.test:%d/' % PORT
ONLY = set(x for x in os.environ.get('H2C_ONLY', '').split(',') if x)
W = Path(WEB)
FILES = {'vp_fs': W / 'h2b/prog_fs.mp4', 'vp_tail': W / 'h2b/prog_tail.mp4', 'vp_frag': W / 'h2b/frag.mp4',
         'avc_fs': W / 'h2c/avc_fs.mp4', 'avc_tail': W / 'h2c/avc_tail.mp4', 'avc_frag': W / 'h2c/avc_frag.mp4'}
DATA = {}
REF = {}   # Referenz je Medium für die Sprungprüfung: Dauer aus der Datei (ffprobe), Zeitmarke im Bild (nur G1)
CASES = {
    'A1': dict(file='vp_fs', page=CDN), 'A2': dict(file='vp_tail', page=WWW, cors='expose'), 'A3': dict(file='vp_frag', page=CDN),
    'B1': dict(file='avc_fs', page=CDN), 'B2': dict(file='avc_tail', page=WWW, cors='expose'), 'B3': dict(file='avc_frag', page=WWW, cors='expose'),
    'G1': dict(file='large', page=CDN),
    'X1': dict(file='avc_fs', page=WWW, cors='plain', bg=True), 'X2': dict(file='avc_fs', page=WWW, cors='none', bg=True),
}
LOG = []
LOCK = threading.Lock()


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def hdr_cors(self, c):
        o = self.headers.get('Origin')
        if not o or c.get('cors', 'none') == 'none':
            return {}
        h = {'Access-Control-Allow-Origin': o, 'Vary': 'Origin'}
        if c.get('cors') == 'expose':
            h['Access-Control-Expose-Headers'] = 'Content-Range, Content-Length, ETag'
        return h

    def rec(self, cid, **kv):
        # Rolle aus Sec-Fetch-Dest (die Prüforigins gelten per Startschalter als sicherer Kontext, sonst sendet Chromium auf
        # http keine Fetch-Metadaten): video/audio = Medienelement (Seite oder natives Kadri), empty = Skriptabruf (Kadri).
        # Ohne Kennung: „unklar“ – nie geraten.
        ae = self.headers.get('Accept-Encoding', '')
        r = dict(cid=cid, t=time.time(), dest=self.headers.get('Sec-Fetch-Dest', ''), origin=bool(self.headers.get('Origin')),
                 range=self.headers.get('Range', ''), ae=ae, sent=0, cookie=bool(self.headers.get('Cookie')), **kv)
        r['role'] = ('preflight' if kv.get('method') == 'OPTIONS' else 'element' if r['dest'] in ('video', 'audio') else
                     'unklar' if r['dest'] != 'empty' else 'probe' if r['range'] == 'bytes=0-4095' else 'resolve' if r['range'] == 'bytes=0-1' else 'ctl')
        with LOCK:
            LOG.append(r)
        return r

    def out(self, status, body, hd, r=None):
        self.send_response(status)
        for k, v in hd.items():
            self.send_header(k, v)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        try:
            for i in range(0, len(body), 65536):
                self.wfile.write(body[i:i + 65536])
                if r is not None:
                    r['sent'] += min(65536, len(body) - i)
        except OSError:
            if r is not None:
                r['aborted'] = True

    def do_OPTIONS(self):
        cid = self.path.split('/')[2] if self.path.startswith('/m/') else ''
        c = CASES.get(cid.split('-')[0], {})
        self.rec(cid, method='OPTIONS')
        hd = self.hdr_cors(c)
        if hd:
            hd.update({'Access-Control-Allow-Methods': 'GET', 'Access-Control-Allow-Headers': 'range, if-range', 'Access-Control-Max-Age': '600'})
        self.out(204, b'', hd)

    def do_GET(self):
        path, _, q = self.path.partition('?')
        if path == '/view':
            c = CASES[q.split('-')[0]]
            body = ('<!doctype html><body style="margin:0"><video id=v autoplay loop playsinline muted style="width:100%%;height:225px" src="%sm/%s/v.mp4"></video>'
                    % (CDN, q)).encode()
            return self.out(200, body, {'Content-Type': 'text/html', 'Cache-Control': 'no-store'})
        if not path.startswith('/m/'):
            return self.out(404, b'', {})
        cid = path.split('/')[2]
        c = CASES[cid.split('-')[0]]
        data = DATA[c['file']]
        r = self.rec(cid, method='GET')
        hd = dict(self.hdr_cors(c), **{'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store',
                                         'ETag': DATA['etag:' + c['file']], 'Last-Modified': 'Mon, 01 Jan 2024 00:00:00 GMT'})
        rg = self.headers.get('Range', '')
        if rg.startswith('bytes='):
            x, _, y = rg[6:].partition('-')
            lo = int(x or 0); hi = min(int(y) if y else len(data) - 1, len(data) - 1)
            hd['Content-Range'] = 'bytes %d-%d/%d' % (lo, hi, len(data))
            return self.out(206, data[lo:hi + 1], hd, r)
        return self.out(200, data, hd, r)




def run(ctx):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    res = {}
    for i, case in enumerate([c for c in CASES if not ONLY or c in ONLY]):
        c = CASES[case]
        if c['file'] not in DATA:
            invalid('%s: Medium fehlt (%s)' % (case, c['file'])); continue
        cid = '%s-%d-%d' % (case, i, int(time.time() * 1000) % 100000)
        pg.goto(c['page'] + 'view?' + cid)
        try:
            pg.wait_for_function('document.getElementById("v").currentTime > 1.0 && document.getElementById("v").readyState >= 3', timeout=25000)
        except Exception:
            res[case] = dict(error='Seite spielt nicht'); meas(case, **res[case]); continue
        pg.evaluate('document.getElementById("v").muted = false')
        time.sleep(2.5)
        t_tap = time.time()
        netsrc = []
        cls, seen, start_s = open_once(pg)
        netsrc.append((seen.get('main') or {}).get('src') in ('http', 'https'))
        k = kadri(pg)
        r = dict(cls=cls, start_s=start_s, hint=seen.get('ind') or seen.get('toast'), ctl0=ctlstats(k))
        if cls.startswith('eigener Player'):
            r['fn'] = functions(pg, k, REF.get(c['file']))
            peak = kadri(pg)
            mm = peak.get('main') or {}
            r['bufTotal'] = round(sum(b - a for a, b in mm.get('buf', [])), 1)
            r['ctl'] = ctlstats(peak)
            netsrc.append(mm.get('src') in ('http', 'https'))
            t_close = time.time()
            r['closeClick'] = click(pg, 'Schließen'); time.sleep(2.0)
            r['closed'] = not (kadri(pg).get('main'))
            time.sleep(2.0)
            r['kadriReqAfterClose'] = sum(1 for e in LOG if e['cid'] == cid and e['t'] > t_close + 0.5 and e['role'] in ('probe', 'ctl', 'resolve'))
            o = orig(pg)
            r['origAfterClose'] = o
            # Wiederöffnen: die Seite spielt wieder (Nutzer startet sie selbst), erneuter Tipp
            if o['paused']:
                pg.evaluate('document.getElementById("v").play()')
                time.sleep(1.5)
            t_re = r['_t_re'] = time.time()
            cls2, seen2, start2 = open_once(pg)
            netsrc.append((seen2.get('main') or {}).get('src') in ('http', 'https'))
            r['reopen'] = dict(cls=cls2, start_s=start2)
            if cls2.startswith('eigener Player'):
                a = kadri(pg).get('main') or {}; time.sleep(1.2); b = kadri(pg).get('main') or {}
                r['reopen'].update(progress=b.get('t', 0) > a.get('t', 0) + 0.5, sound=b.get('ab', 0) > a.get('ab', 0))
                click(pg, 'Schließen'); time.sleep(1.5)
        else:
            time.sleep(3)
            r['mainAfter'] = (kadri(pg).get('main') or {}).get('src')
        def net(lo, hi):
            live = [e for e in LOG if e['cid'] == cid and lo <= e['t'] < hi]
            return {role: dict(n=sum(1 for e in live if e['role'] == role), sent=sum(e['sent'] for e in live if e['role'] == role))
                    for role in sorted(set(e['role'] for e in live))}
        r['net'] = net(t_tap, r.get('_t_re', 1e12))   # erstes Öffnen samt Bedienung und Schließen
        # abgedeckte Bytebereiche (Vereinigung der angefragten Bereiche von Typprobe und Kadris Teilabrufen, erstes Öffnen):
        # misst „ohne die Datei ganz zu laden“ unabhängig davon, wie oft ein Sprung verworfene Stellen erneut liest
        spans = []
        for e in LOG:
            if e['cid'] == cid and t_tap <= e['t'] < r.get('_t_re', 1e12) and e['role'] in ('probe', 'ctl') and e['range'].startswith('bytes='):
                a_, _, b_ = e['range'][6:].partition('-')
                spans.append((int(a_), min(int(b_) if b_ else len(DATA[c['file']]) - 1, len(DATA[c['file']]) - 1) + 1))
        cov, hi = 0, 0
        for a_, b_ in sorted(spans):
            a_ = max(a_, hi)
            if b_ > a_:
                cov += b_ - a_
            hi = max(hi, b_)
        r['coverage'] = cov
        if '_t_re' in r:
            r['netReopen'] = net(r.pop('_t_re'), 1e12)
        r['fileBytes'] = len(DATA[c['file']])
        r['kadriNetSrc'] = netsrc
        res[case] = r
        meas(case, **r)
        pg.goto('about:blank'); time.sleep(0.5)
    if os.environ.get('H2C_DUMP'):
        print('AE', collections.Counter((e['dest'], e['ae'], e['range'][:12], e['origin']) for e in LOG).most_common(20))
    verdict(res)


def verdict(res):
    for case, r in res.items():
        if 'error' in r:
            continue
        check('%s: Kadris Hauptelement ohne Netzadresse als Quelle (Öffnen, Bedienung, Wiederöffnen)' % case, not any(r['kadriNetSrc']), dict(cls=r['cls'], net=r['net']))
    for case, r in res.items():
        c = CASES[case]
        if 'error' in r:
            continue
        f = r.get('fn') or {}
        ok = (r['cls'] == 'eigener Player (blob/MediaSource)' and f.get('progress') and f.get('sound') and f.get('pause') and f.get('resume') and
              f.get('fwd') and f.get('back') and f.get('seekBar') and f.get('targetBufferedBefore') is False and f.get('soundAfterSeek') and
              r.get('closed') and r.get('kadriReqAfterClose') == 0 and (r.get('reopen') or {}).get('progress') and (r.get('reopen') or {}).get('sound'))
        check('%s: steuerbare MP4 im Hauptplayer – Bild, Ton, Pause, Weiter, ±10 s, Sprung an ungepufferte Stelle (läuft dort mit Ton), sauber geschlossen (danach 0 Abrufe), wiedergeöffnet mit Bild und Ton' % case,
              ok, dict(cls=r['cls'], fn=f, closed=r.get('closed'), after=r.get('kadriReqAfterClose'), reopen=r.get('reopen')))
    # Sprünge: Soll vorab aus Referenzdauer und Klicklage, Ist aus dem gezeigten Bild – je Sprung ein benannter Befund
    for case, r in res.items():
        for sc in ((r.get('fn') or {}).get('seeks') or []):
            name = '%s Sprung %s an %s Stelle: gezeigtes Bild trifft das vorab berechnete Soll %.2f s (Ist %s, %s)' % (
                case, sc['label'], 'noch gepufferte' if sc.get('vorherGepuffert') else 'ungepufferte', sc.get('soll') or -1, sc.get('ist'), 'Zeitmarke' if REF.get(CASES[case]['file'], {}).get('tc') else 'Präsentationszeit')
            if sc.get('verdict') == 'INVALID':
                invalid(name, sc.get('why'))
            else:
                check(name, sc.get('verdict') == 'ok', {k: sc.get(k) for k in ('soll', 'ist', 'abweichung', 'why', 'x', 'breite', 'bild', 'zeitmarkeVsPraesentation')})
    g = res.get('G1')
    if g and 'error' not in g:
        ctlsent = (g['net'].get('ctl') or {}).get('sent', 0) + (g['net'].get('probe') or {}).get('sent', 0)
        # Kriterium: kurz nach dem Start (ctl0) ist erst ein kleiner Teil gelesen. Der Clip ist 120 s lang, der Vorrat darf seit 1.12.41 bis
        # 120 s bzw. 48 MB reichen – am Ende ist er also fast ganz geladen, aber nach Sprung ans Ende und zurück nichts doppelt
        check('G1 große Datei: spielt, bevor sie geladen ist (nach dem Start %d von %d Bytes gelesen, < 40 %%); samt Sprung ans Ende und zurück höchstens 15 %% doppelt (gesendet %d, verschieden %d)'
              % (g['ctl0']['read'], g['fileBytes'], ctlsent, g.get('coverage', 0)),
              g['cls'] == 'eigener Player (blob/MediaSource)' and 0 < g['ctl0']['read'] < g['fileBytes'] * 0.4 and 0 < ctlsent < g.get('coverage', 0) * 1.15, g['net'])
    for case in ('X1', 'X2'):
        r = res.get(case)
        if not r or 'error' in r:
            continue
        mine = [e for e in LOG if e['cid'].startswith(case + '-') and e['role'] in ('probe', 'ctl')]
        page, bg = [e for e in mine if e['origin']], [e for e in mine if not e['origin']]
        check('%s für die Seite nicht lesbar (%s): der Hintergrund liest anonym (0 Cookies), nur begrenzte Bereiche; die Seite fragt je Öffnen höchstens zweimal vergeblich' % (case, CASES[case]['cors']),
              len(bg) > 2 and len(page) <= 4 and not any(e['cookie'] for e in mine) and all(re.fullmatch(r'bytes=\d+-\d+', e['range']) for e in bg),
              dict(seite=len(page), hintergrund=len(bg), cookies=sum(e['cookie'] for e in mine)))
    print('TABELLE Fall | Klasse | Start s | Fortschritt | Ton | Pause | Weiter | +10 | −10 | Sprung ungepuffert (ms) | Schließen | Wiederöffnen | Puffer s | Abrufe Kadri | Bytes Kadri gesendet | Bytes gelesen | Datei', flush=True)
    yn = lambda v: '–' if v is None else ('ja' if v else 'nein')
    for case, r in res.items():
        if 'error' in r:
            continue
        f = r.get('fn') or {}
        kn = sum((r['net'].get(x) or {}).get('n', 0) for x in ('probe', 'ctl', 'resolve'))
        ks = sum((r['net'].get(x) or {}).get('sent', 0) for x in ('probe', 'ctl', 'resolve'))
        print('TABELLE %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s' % (
            case, r['cls'], r['start_s'], yn(f.get('progress')), yn(f.get('sound')), yn(f.get('pause')), yn(f.get('resume')), yn(f.get('fwd')), yn(f.get('back')),
            ('%s (%s)' % (yn(f.get('seekBar')), f.get('seekMs'))) if f else '–', yn(r.get('closed')), (r.get('reopen') or {}).get('cls', '–'),
            r.get('bufTotal', '–'), kn, ks, (r.get('ctl') or {}).get('read', '–'), r['fileBytes']), flush=True)


for k, p in FILES.items():
    DATA[k] = p.read_bytes()
for k, p in FILES.items():
    REF[k] = dict(dur=h2c_media.duration(str(p)), tc=False)
# G1: große Datei mit sichtbarer Zeitmarke (Bildnummer) – Ist-Zeit nach dem Sprung aus dem gezeigten Bild
big = h2c_media.large_tc() if (not ONLY or 'G1' in ONLY) else None
if big:
    DATA['large'] = Path(big).read_bytes()
    REF['large'] = dict(dur=h2c_media.duration(big), tc=True)
for k in list(DATA):
    DATA['etag:' + k] = '"%s"' % hashlib.sha1(DATA[k]).hexdigest()[:20]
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
