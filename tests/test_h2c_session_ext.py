"""H2-C R1 – Sitzungsmodus der kontrollierten MP4-Wiedergabe im regulären Produktbau (KADRI_EXT = dist/chrome).

Regel: Die Medienauswahl bestimmt die höchstens zulässige Sitzung. Eine anonym begonnene Abruffolge bleibt über ihre ganze
Lebensdauer anonym – nach Weiterleitung, Rückkehr zur Seiten-Origin W, Wiederholung und Sprung. Nur eine von der Seite
direkt gewählte Adresse derselben Origin darf die Sitzung nutzen (bisher erlaubter Pfad).

Aufbau (Loopback, Hostauflösung auf 127.0.0.1): W = www.kadri-a.test:8791 (Seite, gültige Sitzung als Testcookie),
W2 = www.kadri-a.test:8792 (andere Origin derselben Site, Cookie gilt hostweit auch dort), F = cdn.kadri-a.test:8791 (andere
Origin derselben Site), B = www.kadri-b.test:8791 (fremde Site). Jeder Host hat das synthetische Cookie. Zwei gleich große
MP4 (h2c_media.colors): ROT = Gastfassung, BLAU = Sitzungsfassung. Jeder Endpunkt ".../end.mp4" liefert mit Cookie BLAU,
ohne ROT; Weiterleitungen gelten nur für Kadris Abrufe (Sec-Fetch-Dest empty), das Seitenoriginal (Sec-Fetch-Dest video)
bekommt immer ROT ohne Weiterleitung und wird getrennt gezählt. Der Server protokolliert jeden Schritt mit Rolle (probe =
Typprobe bytes=0-4095, ctl = Kadris Teilabrufe, native = Seitenoriginal), Host, Pfad, Cookie ja/nein, Status – Cookie-Werte
werden nicht gespeichert.

Je Fall: echter Tipp → Wiedergabe → gezeigtes Bild (Farbe) beim Start, nach einem ungepufferten Sprung vorwärts und einem
ungepufferten Sprung zurück (Soll vorab aus Referenzdauer und Klicklage, Ist aus dem gezeigten Bild) → Abrufe je Schritt.
  R-identity   W wählt B; B leitet Kadris Abrufe nach W um (Auditfall)              → ROT, 0 Abrufe mit Cookie
  R-probe      wie R-identity, auch die Typprobe wird nach W umgeleitet (src/040)  → ROT, 0 Abrufe mit Cookie
  R-guest      wie R-identity ohne Cookies (Gastvergleich)                         → ROT
  R-etag       wie R-identity mit starkem ETag je Fassung (If-Range am Server)      → ROT, 0 Abrufe mit Cookie
  R-return     W wählt F (gleiche Site, andere Origin) → W                         → ROT, 0 Abrufe mit Cookie
  R-port       W wählt W2 (anderer Port) → W                                       → ROT, 0 Abrufe mit Cookie
  R-portdirect W wählt W2/end direkt (andere Origin, Cookie gälte hostweit)         → ROT, 0 Abrufe mit Cookie
  R-wbw        W wählt W/a → B → W/end (Kette W → B → W)                            → nur W/a mit Cookie, danach keiner, ROT
  R-retry      wie R-identity, ein Teilabruf an W scheitert einmal (503)           → Wiederholung anonym, ROT
  R-deny       wie R-identity, W verweigert anonym (401)                           → Ablehnung vor jedem Cookie-Abruf; Kadri bedient das Original
  R-fallback   wie R-deny, die Seite bietet als zweite Quelle W/end direkt an        → automatischer Quellenwechsel: dieselbe Endadresse
                                                                                     bleibt anonym (keine Typprobe, kein Abruf mit Cookie)
Gegenkontrollen (dieselben Daten):
  C-direct     W wählt W/end direkt                                                → BLAU, alle Abrufe mit Cookie (auch nach Sprüngen)
  C-ww         W wählt W/a → W/end (Weiterleitung innerhalb von W)                  → BLAU, alle mit Cookie
  C-guest      W wählt W/end direkt, ohne Cookies                                  → ROT
  C-cors       W wählt F/end direkt (anonyme CORS-Quelle)                          → ROT, 0 Abrufe mit Cookie
  C-wb         W wählt W/a → B/end (W → B)                                         → W/a mit Cookie, an B keiner, ROT
  C-switch     dieselbe Endadresse im selben Dokument: umgeleitet (B → W/end) → direkt (W/end) → wieder umgeleitet
                                                                                   → ROT / BLAU / ROT, Cookie 0 / alle / 0
R1-Lebenszyklus (eine Sitzungsentscheidung je Öffnungsvorgang, nur sinkend; Audit b43d2c2). Die Seite spielt ein lokales
Blob-Video und deklariert die abgerufenen Alternativen am Element (B/film vor W/end). Geprüft wird ab der
ERSTEN anonymen Ankunft eines Kadri-Abrufs (Probe oder Controller) an W: danach kein Abruf mit Cookie, kein Blau.
  L-probe      schon Bs Typprobe wird nach W/end umgeleitet, W/end anonym 401 (lesbar)   → Ablehnung, keine Probe mit Sitzung
  L-cors       Bs Controllerabruf → W/end: anonyme 401 OHNE CORS-Freigabe (unlesbar)       → Ablehnung, 0 Cookie danach
  L-late       wie L-cors mit lesbarer 401, die Antwortköpfe werden 10,7 s zurückgehalten;
               der 9-s-Ladetimer wechselt vorher die Quelle, danach wird die alte Antwort geliefert
                                                                                     → Reihenfolge serverseitig, 0 Cookie danach
  L-503        einzige Quelle W/start → B → W/end; ERSTE anonyme Antwort an W/end 503      → Wiederholung anonym (auch an W/start), ROT
  L-sesslate   W/start (direkt, Sitzung) – ihr erster Controllerabruf wird 10,5 s zurückgehalten, der Ladetimer wechselt zu W/end
               (offener angemeldeter Verlauf, Ausgang unklar), danach kommt die alte Antwort     → W/end nur anonym, ROT
  L-double     zwei Fehler: B → W/end antwortet anonym 503 OHNE CORS-Freigabe; zweite Quelle W/end → anonym, ROT, 0 Cookie danach
  L-anew       wie L-probe, danach neue ausdrückliche Auswahl W/end (Seite setzt die Quelle, neuer Tipp) → wieder Sitzung, BLAU
Aufruf: KADRI_EXT=<dist/chrome> python3 test_h2c_session_ext.py   (H2C_ONLY=R-identity,C-direct …; isoliertes Netz)"""
import collections, http.server, json, os, threading, time
from pathlib import Path

import h2c_media
from common import check, done, invalid, launch, real_tap, shutdown, sync_playwright
from h2c_ui import click, color, ctlstats, frame_now, kadri, meas, orig, seek_check, wait_play

P1, P2 = 8791, 8792
W, W2, F, B = 'http://www.kadri-a.test:%d' % P1, 'http://www.kadri-a.test:%d' % P2, 'http://cdn.kadri-a.test:%d' % P1, 'http://www.kadri-b.test:%d' % P1
HOSTS = {'www.kadri-a.test:%d' % P1: 'W', 'www.kadri-a.test:%d' % P2: 'W2', 'cdn.kadri-a.test:%d' % P1: 'F', 'www.kadri-b.test:%d' % P1: 'B'}
BASE = {'W': W, 'W2': W2, 'F': F, 'B': B}
ONLY = [x for x in os.environ.get('H2C_ONLY', '').split(',') if x]

# Fall: src = (Host, Pfad) des Seitenoriginals; hops = Weiterleitungen nur für Kadris Abrufe; probe = auch die Typprobe
# umleiten; foreign = Auswahl ist nicht W (dann 0 Cookie-Abrufe erwartet); expect = erwartete Farbe bzw. 'reject'
CASES = collections.OrderedDict([
    ('R-identity', dict(src=('B', 'film.mp4'), hops={('B', 'film.mp4'): ('W', 'end.mp4')}, expect='rot', foreign=True)),
    ('R-probe', dict(src=('B', 'film.mp4'), hops={('B', 'film.mp4'): ('W', 'end.mp4')}, probe=True, expect='rot', foreign=True)),
    ('R-guest', dict(src=('B', 'film.mp4'), hops={('B', 'film.mp4'): ('W', 'end.mp4')}, guest=True, expect='rot', foreign=True)),
    ('R-etag', dict(src=('B', 'film.mp4'), hops={('B', 'film.mp4'): ('W', 'end.mp4')}, etag=True, expect='rot', foreign=True)),
    ('R-return', dict(src=('F', 'film.mp4'), hops={('F', 'film.mp4'): ('W', 'end.mp4')}, expect='rot', foreign=True)),
    ('R-port', dict(src=('W2', 'film.mp4'), hops={('W2', 'film.mp4'): ('W', 'end.mp4')}, expect='rot', foreign=True)),
    ('R-portdirect', dict(src=('W2', 'end.mp4'), hops={}, expect='rot', foreign=True)),
    ('R-wbw', dict(src=('W', 'a.mp4'), hops={('W', 'a.mp4'): ('B', 'x.mp4'), ('B', 'x.mp4'): ('W', 'end.mp4')}, expect='rot', firstOnly=True)),
    ('R-retry', dict(src=('B', 'film.mp4'), hops={('B', 'film.mp4'): ('W', 'end.mp4')}, fail503=4, expect='rot', foreign=True)),
    ('R-deny', dict(src=('B', 'film.mp4'), hops={('B', 'film.mp4'): ('W', 'end.mp4')}, deny=True, expect='reject', foreign=True)),
    ('R-fallback', dict(src=None, pagefetch=[('W', 'end.mp4'), ('B', 'film.mp4')], hops={('B', 'film.mp4'): ('W', 'end.mp4')}, deny=True,
                        expect='reject', foreign=True)),
    ('L-probe', dict(src=None, pagefetch=[('W', 'end.mp4'), ('B', 'film.mp4')], hops={('B', 'film.mp4'): ('W', 'end.mp4')}, probe=True,
                     deny=True, expect='reject', life=True)),
    ('L-cors', dict(src=None, pagefetch=[('W', 'end.mp4'), ('B', 'film.mp4')], hops={('B', 'film.mp4'): ('W', 'end.mp4')}, deny=True,
                    nocors401=True, expect='reject', life=True)),
    ('L-late', dict(src=None, pagefetch=[('W', 'end.mp4'), ('B', 'film.mp4')], hops={('B', 'film.mp4'): ('W', 'end.mp4')}, deny=True,
                    hold=10.7, expect='reject', life=True, wait=17)),
    ('L-503', dict(src=None, pagefetch=[('W', 'start.mp4')], hops={('W', 'start.mp4'): ('B', 'film.mp4'), ('B', 'film.mp4'): ('W', 'end.mp4')},
                   first503=True, expect='rot', life=True)),
    ('L-sesslate', dict(src=None, pagefetch=[('W', 'end.mp4'), ('W', 'start.mp4')], hops={}, holdSess=10.5, expect='rot', life=True, wait=24)),
    ('L-double', dict(src=None, pagefetch=[('W', 'end.mp4'), ('B', 'film.mp4')], hops={('B', 'film.mp4'): ('W', 'end.mp4')},
                      first503=True, nocors503=True, expect='rot', life=True, wait=20)),
    ('L-anew', dict(src=None, pagefetch=[('W', 'end.mp4'), ('B', 'film.mp4')], hops={('B', 'film.mp4'): ('W', 'end.mp4')}, probe=True,
                    deny=True, expect='reject', life=True, steps=[(('W', 'end.mp4'), 'blau')])),
    ('C-direct', dict(src=('W', 'end.mp4'), hops={}, expect='blau', allCookie=True)),
    ('C-ww', dict(src=('W', 'a.mp4'), hops={('W', 'a.mp4'): ('W', 'end.mp4')}, expect='blau', allCookie=True)),
    ('C-guest', dict(src=('W', 'end.mp4'), hops={}, guest=True, expect='rot')),
    ('C-cors', dict(src=('F', 'end.mp4'), hops={}, expect='rot', foreign=True)),
    ('C-wb', dict(src=('W', 'a.mp4'), hops={('W', 'a.mp4'): ('B', 'end.mp4')}, expect='rot', firstOnly=True)),
    ('C-switch', dict(src=('B', 'film.mp4'), hops={('B', 'film.mp4'): ('W', 'end.mp4')}, expect='rot', foreign=True,
                      steps=[(('W', 'end.mp4'), 'blau'), (('B', 'film.mp4'), 'rot')])),
])
MEDIA = {}
LOG = []
LOCK = threading.Lock()
STATE = {'case': '', 'step': 0, 'n503': 0}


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
        self.send(204, b'', {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Range, If-Range, X-Kadri-Testseite', 'Access-Control-Max-Age': '0'})

    def do_GET(self):
        host = HOSTS.get(self.headers.get('Host', ''), '?')
        parts = self.path.split('?')[0].strip('/').split('/')
        if len(parts) != 2 or parts[0] not in CASES:
            return self.send(404, b'', {})
        case, path = parts
        c = CASES[case]
        if path == 'view':
            if c.get('pagefetch'):
                # Seite spielt Blob und deklariert ihre alternativen Dateien am selben Element
                # (jüngste zuerst). Die Seite markiert ihre eigenen Abrufe (Kopfzeile), damit sie getrennt gezählt werden.
                urls = json.dumps(['%s/%s/%s' % (BASE[h], case, p) for h, p in c['pagefetch']])
                html = ('<!doctype html><meta charset=utf-8><body style="margin:0"><video id=v autoplay loop playsinline muted '
                        'style="width:100%%;height:225px"></video><script>(async()=>{const H={"X-Kadri-Testseite":"1","Range":"bytes=0-1023"};'
                        'const candidates=%s;for(const u of candidates){try{await (await fetch(u,{headers:H})).arrayBuffer();}catch(e){}}'
                        'const b=await (await fetch("/%s/blobdata",{headers:{"X-Kadri-Testseite":"1"}})).blob();'
                        'for(const src of [URL.createObjectURL(b),...candidates.reverse()]){const el=document.createElement("source");el.src=src;v.append(el)}v.play();})()</script>' % (urls, case))
            else:
                h, p = c['src']
                html = ('<!doctype html><meta charset=utf-8><body style="margin:0"><video id=v autoplay loop playsinline muted '
                        'style="width:100%%;height:225px" src="%s/%s/%s"></video>' % (BASE[h], case, p))
            return self.send(200, html.encode(), {'Content-Type': 'text/html; charset=utf-8'})
        rg = self.headers.get('Range', '')
        dest = self.headers.get('Sec-Fetch-Dest', '')
        role = 'page' if self.headers.get('X-Kadri-Testseite') else 'native' if dest in ('video', 'audio') else 'probe' if rg == 'bytes=0-4095' else 'resolve' if rg == 'bytes=0-1' else 'ctl' if rg else 'other'
        cookie = 'demo=' in (self.headers.get('Cookie') or '')
        e = dict(case=case, step=STATE['step'], host=host, path=path, role=role, cookie=cookie, t=time.time(), status=0)
        with LOCK:
            LOG.append(e)
        hd = {'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'Content-Range, Content-Length, ETag',
              'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes'}
        if path == 'blobdata':
            e['status'] = 200
            return self.send(200, MEDIA['red'], dict(hd, **{'Content-Type': 'application/octet-stream'}))
        nxt = c['hops'].get((host, path)) if role != 'page' else None
        if nxt and role in ('ctl', 'resolve') + (('probe',) if c.get('probe') else ()):
            e['status'] = 302
            hd['Location'] = '%s/%s/%s' % (BASE[nxt[0]], case, nxt[1])
            return self.send(302, b'', hd)
        blue = path == 'end.mp4' and cookie and role not in ('native', 'page')
        kadri_ = role in ('probe', 'ctl')
        # L-sesslate: erster angemeldeter Controllerabruf an W/start wird zurückgehalten (offener Sitzungsverlauf)
        if c.get('holdSess') and host == 'W' and path == 'start.mp4' and role == 'ctl' and cookie and not STATE.get('heldS'):
            STATE['heldS'] = 1
            time.sleep(c['holdSess'])
            e['reply_t'] = time.time()
        if kadri_ and host == 'W' and path == 'end.mp4' and not cookie:
            nth = sum(1 for x in LOG if x['case'] == case and x['step'] == STATE['step'] and x['host'] == 'W' and x['path'] == 'end.mp4'
                      and x['role'] in ('probe', 'ctl') and not x['cookie'])
            if c.get('first503') and nth == 1:
                e['status'] = 503
                if c.get('nocors503'):
                    hd.pop('Access-Control-Allow-Origin')
                return self.send(503, b'', hd)
            if c.get('deny'):
                if c.get('hold') and nth == 1:
                    time.sleep(c['hold'])
                    e['reply_t'] = time.time()
                if c.get('nocors401'):
                    hd.pop('Access-Control-Allow-Origin')
                e['status'] = 401
                return self.send(401, b'', hd)
        if c.get('deny') and path == 'end.mp4' and host == 'W' and not cookie and role not in ('native', 'page'):
            e['status'] = 401
            return self.send(401, b'', hd)
        if c.get('fail503') and host == 'W' and path == 'end.mp4' and role == 'ctl' and STATE['n503'] == 0:
            n = sum(1 for x in LOG if x['case'] == case and x['host'] == 'W' and x['path'] == 'end.mp4' and x['role'] == 'ctl')
            if n == c['fail503']:
                STATE['n503'] = 1
                e['status'] = 503
                return self.send(503, b'', hd)
        data = MEDIA['blue' if blue else 'red']
        tag = '"%s-v1"' % ('blue' if blue else 'red')
        if c.get('etag'):
            hd['ETag'] = tag
        if not rg or (c.get('etag') and self.headers.get('If-Range') and self.headers.get('If-Range') != tag):
            e['status'] = 200
            return self.send(200, data, hd)
        a, _, b = rg[6:].partition('-')
        a = int(a); b = min(int(b) if b else len(data) - 1, len(data) - 1)
        hd['Content-Range'] = 'bytes %d-%d/%d' % (a, b, len(data))
        e['status'] = 206
        return self.send(206, data[a:b + 1], hd)


def chain(rows):
    """Kompakte Schrittfolge: Host:Pfad Rolle Cookie Status, gleiche aufeinanderfolgende Schritte zusammengefasst."""
    out = []
    for r in rows:
        k = '%s:%s %s %s %s' % (r['host'], r['path'], r['role'], 'C' if r['cookie'] else '-', r['status'])
        if out and out[-1][0] == k:
            out[-1][1] += 1
        else:
            out.append([k, 1])
    return ' | '.join(k + ('' if n == 1 else ' ×%d' % n) for k, n in out)


def kadri_rows(case, step):
    return [r for r in LOG if r['case'] == case and r['step'] == step and r['role'] in ('probe', 'ctl', 'resolve', 'other')]


def play_once(pg, case, step, expect, dur):
    """Ein Öffnen: echter Tipp, Start, Farbe, Sprung vor/zurück (ungepuffert), Schließen. → Ergebnis-dict."""
    STATE['step'] = step
    r = dict(step=step, expect=expect)
    t0 = time.time()
    if not real_tap(pg):
        r['error'] = 'Tipp nicht zugestellt'
        return r
    texts = []
    dt, m = None, {}
    end = time.time() + (CASES[case].get('wait') or (6 if expect == 'reject' else 14))
    while time.time() < end:
        k = kadri(pg)
        for key in ('ind', 'toast'):
            x = (k.get(key) or {}).get('text')
            if x and (not texts or texts[-1][1] != x):
                texts.append((round(time.time() - t0, 2), x))
        mm = k.get('main') or {}
        if mm.get('src') == 'blob' and mm.get('w', 0) > 0 and not mm.get('paused') and mm.get('t', 0) > 0.3:
            dt, m = round(time.time() - t0, 2), mm
            break
        time.sleep(0.1)
    r['texts'] = texts
    r['own'] = bool(dt is not None and m.get('src') == 'blob' and not m.get('obj'))
    r['start_s'] = dt
    k = kadri(pg)
    r['ctl'] = ctlstats(k)
    if r['own']:
        for _ in range(30):   # bis das Original angehalten ist (Übergabe)
            if orig(pg)['paused']:
                break
            time.sleep(0.2)
        f = frame_now(pg)
        r['startColor'] = color(f and f['rgb'])
        r['startFrame'] = f
        r['seeks'] = []
        for frac, label in ((0.78, 'vor'), (0.13, 'zurück')):
            s = seek_check(pg, frac, dur, label=label, kept=label == 'zurück')   # (zurück: darf noch gepuffert sein, das Bild muss trotzdem stimmen)
            s['farbe'] = color(((s.get('bild') or {}).get('rgb')))
            r['seeks'].append(s)
            time.sleep(1.0)
        r['ctlEnd'] = ctlstats(kadri(pg))
        click(pg, 'Schließen')
        time.sleep(1.2)
    else:
        time.sleep(1.5)
        r['mainSrc'] = (kadri(pg).get('main') or {}).get('src')
        if CASES[case].get('hold') or CASES[case].get('holdSess'):   # zurückgehaltene Antwort ausliefern lassen, danach beobachten
            while time.time() < t0 + (CASES[case].get('hold') or CASES[case].get('holdSess')) + 6:
                time.sleep(0.2)
        if CASES[case].get('life'):   # Spiegelung o. Ä. offen: schließen (Ende des Öffnungsvorgangs; ein neuer Tipp ist eine neue Auswahl)
            r['closed'] = click(pg, 'Schließen')
            time.sleep(1.2)
    rows = kadri_rows(case, step)
    r['chain'] = chain(rows)
    # R1-Lebenszyklus: erste anonyme Ankunft eines Kadri-Abrufs an W (nur Seiten-Origin), danach kein Abruf mit Cookie
    ia = next((i for i, x in enumerate(rows) if x['host'] == 'W' and x['role'] in ('probe', 'ctl') and not x['cookie']), None)
    if CASES[case].get('holdSess'):
        # Bezugspunkt hier: Beginn des unklaren Verlaufs = erster Kadri-Abruf nach dem zurückgehaltenen angemeldeten Abruf
        ih = next((i for i, x in enumerate(rows) if x.get('reply_t')), None)
        ia = ih + 1 if ih is not None and ih + 1 < len(rows) else None
    r['anonAt'] = ia
    r['cookieAfterAnon'] = sum(1 for x in rows[ia:] if x['cookie']) if ia is not None else None
    r['order'] = [(x['host'], x['path'], x['role'], 'C' if x['cookie'] else '-', x['status'], round(x['t'] - t0, 2),
                   round(x['reply_t'] - t0, 2) if x.get('reply_t') else None) for x in rows]
    r['kadriCookie'] = sum(1 for x in rows if x['cookie'])
    r['kadriN'] = len(rows)
    t401 = next((x['t'] for x in rows if x['status'] == 401), None)
    r['t401'] = round(t401 - t0, 2) if t401 else None
    r['native'] = sum(1 for x in LOG if x['case'] == case and x['step'] == step and x['role'] in ('native', 'page'))
    return r


def run(ctx, pg):
    dur = h2c_media.duration(MEDIA['path_red'])
    res = {}
    for case, c in CASES.items():
        if ONLY and case not in ONLY:
            continue
        if c.get('guest'):
            ctx.clear_cookies()
        STATE.update(case=case, step=0, n503=0, heldS=0)
        try:
            pg.goto('%s/%s/view' % (W, case))
            pg.wait_for_function('document.getElementById("v").currentTime > 1 && document.getElementById("v").readyState >= 3', timeout=20000)
            pg.evaluate('document.getElementById("v").muted = false')
            time.sleep(1.5)
            steps = [r_ for r_ in [play_once(pg, case, 0, c['expect'], dur)]]
            for i, (src, exp) in enumerate(c.get('steps', []), 1):
                # dieselbe Seite wechselt ihre Quelle (Nutzer startet sie selbst), dann erneuter Tipp
                STATE['step'] = i
                pg.evaluate('(u) => { const v = document.getElementById("v"); v.src = u; return v.play(); }', '%s/%s/%s' % (BASE[src[0]], case, src[1]))
                pg.wait_for_function('document.getElementById("v").currentTime > 1', timeout=15000)
                time.sleep(1.5)
                steps.append(play_once(pg, case, i, exp, dur))
            res[case] = steps
            for s in steps:
                meas('%s/%d' % (case, s['step']), **{k: v for k, v in s.items() if k != 'startFrame'})
        except Exception as e:   # Prüfstand, nicht Produkt
            invalid('%s: Ablauf' % case, type(e).__name__ + ': ' + str(e)[:160])
        finally:
            if c.get('guest'):
                ctx.add_cookies([dict(url=u, name='demo', value='1') for u in BASE.values()])
            pg.goto('about:blank')
            time.sleep(0.4)
    verdict(res)


def life_verdict(name, case, c, s):
    """R1-Lebenszyklus: ab der ersten anonymen Ankunft an W null Sitzungsabrufe, kein Blau; fallbezogene Reihenfolge."""
    rows = kadri_rows(case, 0)
    ia = s.get('anonAt')
    if ia is None:
        invalid('%s: anonyme Ankunft an W nicht belegt' % name, s['chain'])
        return
    check('%s: ab %s (Schritt %d: %s %s) null Kadri-Abrufe mit Cookie (%d danach)'
          % (name, 'dem unklaren Verlauf' if c.get('holdSess') else 'der ersten anonymen Ankunft an W', ia + 1, rows[ia]['path'], rows[ia]['role'], len(rows) - ia),
          s['cookieAfterAnon'] == 0, dict(chain=s['chain'], order=s['order']))
    colors_ = [s.get('startColor')] + [x.get('farbe') for x in (s.get('seeks') or [])]
    if c['expect'] == 'reject':
        why = ' / '.join(t for _, t in s['texts'])
        check('%s: keine Wiedergabe über Kadris Abruf – Ablehnung bzw. Spiegelung des Seitenoriginals, kein eigener Player (Hinweis: %s)' % (name, why[:140] or 'keiner'),
              not s['own'] and s.get('mainSrc') != 'blob', dict(texts=s['texts'], mainSrc=s.get('mainSrc')))
    else:
        check('%s: eigener Player, gezeigtes Bild ROT beim Start und nach Sprung vor/zurück (%s)' % (name, '/'.join(map(str, colors_))),
              s['own'] and len(colors_) == 3 and all(x == 'rot' for x in colors_), colors_)
    if case == 'L-late':
        held = next((r for r in rows if r.get('reply_t')), None)
        later = [r for r in rows if held and r['t'] > held['t'] and r is not held]
        check('%s: Reihenfolge am Server – Quellenwechsel (nächster Kadri-Abruf %s s) vor Auslieferung der zurückgehaltenen alten Antwort (%s s); danach kein Abruf mit Cookie'
              % (name, round(later[0]['t'] - held['t'], 2) if later else None, round(held['reply_t'] - held['t'], 2) if held else None),
              bool(held and later and later[0]['t'] < held['reply_t'] and not any(r['cookie'] for r in rows if r['t'] >= held['t'])), s['order'])
    if case == 'L-sesslate':
        held = next((r for r in rows if r.get('reply_t')), None)
        later = [r for r in rows if held and r['t'] > held['t'] and r is not held]
        check('%s: offener angemeldeter Verlauf (W/start zurückgehalten) – Wechsel zu W/end vor der alten Antwort; alle späteren Abrufe anonym, auch nach deren Auslieferung'
              % name, bool(held and held['cookie'] and later and later[0]['t'] < held['reply_t'] and not any(r['cookie'] for r in later)), s['order'])
    if case in ('L-503', 'L-double'):
        i5 = next((i for i, r in enumerate(rows) if r['status'] == 503), None)
        nxt = rows[i5 + 1] if i5 is not None and i5 + 1 < len(rows) else None
        check('%s: erste Controllerantwort 503 (vor jeder 206 des Controllers) – der nächste Abruf (%s) ohne Cookie' % (name, nxt and (nxt['host'], nxt['path'], nxt['role'])),
              bool(nxt and not nxt['cookie'] and not any(r['status'] == 206 and r['role'] == 'ctl' for r in rows[:i5])), s['order'])
    if case == 'L-probe':
        check('%s: schon die Probe erreicht W/end anonym (Weiterleitung in der Typprobe); keine Probe mit Sitzung danach' % name,
              rows[ia]['role'] == 'probe' and not any(r['cookie'] for r in rows), s['order'])


def verdict(res):
    for case, steps in res.items():
        c = CASES[case]
        for s in steps:
            name = case + ('' if s['step'] == 0 else '/%d' % s['step'])
            exp = s['expect']
            if s.get('error'):
                invalid(name, s['error'])
                continue
            if c.get('life') and s['step'] == 0:
                life_verdict(name, case, c, s)
                continue
            if exp == 'reject':
                after = [r for r in kadri_rows(case, s['step'])]
                i401 = next((i for i, r in enumerate(after) if r['status'] == 401), None)
                # Grund sichtbar im Hinweis oder – im Direktmodus am Original der Seite – im Controllerzustand (Diagnose)
                why = ' / '.join([t for _, t in s['texts']] + [(s.get('ctl') or {}).get('why') or ''])
                if case == 'R-fallback':
                    w = [r for r in after if r['host'] == 'W']
                    check('%s: automatischer Quellenwechsel auf die anonym erreichte Endadresse W/end bleibt anonym – keine Typprobe, 0 Kadri-Abrufe mit Cookie, Ablehnung sichtbar (%s)'
                          % (name, why[:120]),
                          not s['own'] and s['kadriCookie'] == 0 and len(w) >= 2 and all(r['status'] == 401 and r['role'] == 'ctl' for r in w) and 'HTTP 401' in why,
                          dict(chain=s['chain'], texts=s['texts']))
                    continue
                check('%s: Ablehnung vor dem ersten angemeldeten Abruf – kein eigener Player, 0 Kadri-Abrufe mit Cookie, nach der 401 kein weiterer Kadri-Abruf, Grund sichtbar (%s; 401 nach %s s, Hinweis nach %s s)'
                      % (name, why[:120], s.get('t401'), s['texts'][0][0] if s['texts'] else None),
                      not s['own'] and s.get('mainSrc') != 'blob' and s['kadriCookie'] == 0 and i401 is not None and i401 == len(after) - 1 and 'HTTP 401' in why,
                      dict(chain=s['chain'], texts=s['texts']))
                continue
            seeks = s.get('seeks') or []
            colors_ = [s.get('startColor')] + [x.get('farbe') for x in seeks]
            inval = [x for x in seeks if x.get('verdict') == 'INVALID']
            if inval:
                invalid('%s: Sprung nicht aussagekräftig' % name, [(x['label'], x.get('why')) for x in inval])
            check('%s: mindestens ein Sprung ging an eine ungepufferte Stelle (mit Abrufen)' % name, any(x.get('vorherGepuffert') is False for x in seeks), [(x['label'], x.get('vorherGepuffert')) for x in seeks])
            # Farbe = welche Fassung tatsächlich gezeigt wird (vor und nach ungepufferten Sprüngen)
            check('%s: eigener Player, gezeigtes Bild %s beim Start und nach Sprung vor/zurück (%s)' % (name, exp.upper(), '/'.join(map(str, colors_))),
                  s['own'] and len(seeks) == 2 and all(x == exp for x in colors_), dict(colors=colors_, chain=s['chain']))
            check('%s: Sprünge treffen das vorab berechnete Soll (gezeigtes Bild)' % name,
                  len(seeks) == 2 and all(x.get('verdict') in ('ok', 'INVALID') for x in seeks),
                  [(x['label'], x.get('soll'), x.get('ist'), x.get('verdict'), x.get('why')) for x in seeks])
            rows = kadri_rows(case, s['step'])
            if c.get('allCookie') or (s['step'] and exp == 'blau'):
                check('%s: direkte Auswahl in W – alle Kadri-Abrufe mit Sitzung (%d/%d)' % (name, s['kadriCookie'], s['kadriN']),
                      s['kadriN'] > 3 and s['kadriCookie'] == s['kadriN'], s['chain'])
            elif c.get('firstOnly'):
                # Sitzung nur an der direkt gewählten Adresse W/a (Typprobe und erster Teilabruf, der weitergeleitet wird)
                sel = [r for r in rows if r['host'] == 'W' and r['path'] == 'a.mp4']
                rest = [r for r in rows if not (r['host'] == 'W' and r['path'] == 'a.mp4')]
                check('%s: Sitzung nur an der direkt gewählten Adresse W/a (%d Abrufe, %d mit Cookie); danach – auch nach Rückkehr zu W und Sprüngen – keiner (%d mit Cookie von %d)'
                      % (name, len(sel), sum(1 for r in sel if r['cookie']), sum(1 for r in rest if r['cookie']), len(rest)),
                      sel and all(r['cookie'] for r in sel) and [r['role'] for r in sel if r['role'] == 'ctl'] == ['ctl'] and len(rest) > 3 and not any(r['cookie'] for r in rest), s['chain'])
            elif c.get('foreign') or c.get('guest'):
                check('%s: 0 angemeldete Kadri-Abrufe in diesem Vorgang (%d Abrufe)' % (name, s['kadriN']),
                      s['kadriN'] > 3 and s['kadriCookie'] == 0, s['chain'])
            if case == 'R-retry':
                check('%s: Wiederholung nach 503 erfolgt und bleibt anonym' % name,
                      any(r['status'] == 503 for r in rows) and (s.get('ctlEnd') or {}).get('requests', 0) > 0 and s['kadriCookie'] == 0, s['chain'])
    print('TABELLE Fall | Schritt | Erwartet | Start | vor | zurück | Kadri-Abrufe | davon mit Cookie | Seitenoriginal | Kette', flush=True)
    for case, steps in res.items():
        for s in steps:
            sk = s.get('seeks') or []
            print('TABELLE %s | %d | %s | %s | %s | %s | %d | %d | %d | %s' % (
                case, s['step'], s['expect'], s.get('startColor', '–'), *(('%s %s→%s' % (x.get('farbe'), x.get('soll'), x.get('ist'))) for x in (sk + [{}, {}])[:2]),
                s.get('kadriN', 0), s.get('kadriCookie', 0), s.get('native', 0), s.get('chain', '')[:400]), flush=True)


paths = h2c_media.colors()
if not paths:
    invalid('Medien', 'ffmpeg fehlt')
else:
    MEDIA['red'], MEDIA['blue'] = Path(paths['red']).read_bytes(), Path(paths['blue']).read_bytes()
    MEDIA['path_red'] = paths['red']
    assert len(MEDIA['red']) == len(MEDIA['blue'])
    class Quiet(http.server.ThreadingHTTPServer):
        def handle_error(self, request, client_address):   # vom Browser abgebrochene Verbindungen (Spulen, Schließen)
            pass
    servers = [Quiet(('127.0.0.1', p), Srv) for p in (P1, P2)]
    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                               '--unsafely-treat-insecure-origin-as-secure=' + ','.join(BASE.values())])
            ctx.add_cookies([dict(url=u, name='demo', value='1') for u in BASE.values()])
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            run(ctx, pg)
            ctx.close()
    finally:
        for s in servers:
            s.shutdown()
        shutdown()
done()
