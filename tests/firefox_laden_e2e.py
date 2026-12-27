"""Große Dateien im echten Firefox: Lädt Kadris Player sie zügig, und bleibt das Video der Seite dabei unberührt?

Firefox lädt ein angehaltenes Video weiter, wenn die Leitung nicht deutlich schneller ist als der Film; das Original der Seite nahm Kadri so
die halbe Leitung weg. Seit 1.12.46 ist es währenddessen geparkt (src/063) und Kadri liest ohne Pausen zwischen den Abrufen (src/127 flowRead).
Seit 1.12.47 zeigt Kadri große Dateien hier über das Video der Seite selbst (tests/firefox_seite_e2e.py); „evp-ffeigen“ = 1 hält diese Fälle beim
eigenen Player.
Der Server hier hat eine einstellbare gemeinsame Bandbreite, eine Laufzeit je Anfrage und fährt jede Verbindung langsam an.

  leitung    17 Mbit/s, 80 ms, Film mit 12 Mbit/s, Umleitung auf einen fremden Server ohne Freigabe: kaum Stocken, Seitenvideo lädt nichts mehr
  zurueck    springen, schließen: Die Seite spielt an dieser Stelle weiter, merkt vom Parken nichts; danach noch einmal öffnen
  schatten   wie zurueck, das Video liegt in einem Schattenbaum der Seite
  platz      Video ohne feste Höhe: Die Seite dahinter verrutscht nicht, danach stehen ihre Maße wieder allein da
  gewechselt die Seite lädt währenddessen ein anderes Video: Es gehört ganz ihr, Kadris Player schließt
  gestartet  die Seite startet ihr Video immer wieder: bleibt still, lädt höchstens kurz
  einzeln    Server erlaubt nur einen Abruf zugleich (429): läuft trotzdem
  scheitert  Server weist Kadri mitten im Film ab: Das Video der Seite übernimmt im Player an derselben Stelle
Aufruf: firefox_laden_e2e.py <fall>. Voraussetzungen wie firefox_player_e2e.py. Das ist kein Gerätetest."""
import http.server, itertools, os, subprocess, sys, tempfile, threading, time

CASE = (sys.argv[1:] or ['leitung'])[0]
sys.argv = [sys.argv[0], 'sendet', 'mp4', 'um', 'handy']
import firefox_player_e2e as t   # noqa: E402
from common import check, done   # noqa: E402

FILM = os.path.join(tempfile.gettempdir(), 'kadri-laden-v1.mp4')
if not os.path.exists(FILM):   # 100 s, 12 Mbit/s mit Füllbytes (schnell erzeugt)
    p = FILM + '.%d.mp4' % os.getpid()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=100', '-f', 'lavfi', '-i', 'sine=f=300:d=100', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast',
                    '-g', '50', '-b:v', '12M', '-minrate', '12M', '-maxrate', '12M', '-bufsize', '6M', '-x264-params', 'nal-hrd=cbr:force-cfr=1:scenecut=0', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', p], check=True)
    os.replace(p, FILM)
FILES = {'/m/gross.mp4': FILM}
MBIT, RTT = (17, .08) if CASE == 'leitung' else (45, .02)
LOCK, FREE, LOG, CID, REFUSE = threading.Lock(), [0.0], [], itertools.count(1), [False]


class Srv(t.Srv):
    timeout = 30

    def setup(self):
        super().setup(); self.cwnd, self.last, self.fresh = 14600, 0, True; self.connection.setsockopt(6, 1, 1)

    def do_GET(self):
        p = self.path.split('?')[0]
        if self.fresh:
            self.fresh = False; time.sleep(2 * RTT)   # Aufbau der Verbindung
        if p.startswith('/r/'):
            time.sleep(RTT)
        if p not in FILES:
            return super().do_GET()
        SIZE = os.path.getsize(FILES[p])
        t.REQ.append(dict(at=self.connection.getsockname()[0], path=p, **{k.lower(): v for k, v in self.headers.items()}))
        r = self.headers.get('Range', ''); a, _, z = r[6:].partition('-') if r else ('0', '', '')
        own = bool(z)   # (Firefox fragt für ein Videoelement immer bis zum Ende der Datei, Kadri immer mit beiden Grenzen)
        a = int(a); z = min(int(z) if z else SIZE - 1, SIZE - 1)
        with LOCK:
            busy = sum(1 for x in LOG if x['own'] and not x['end'])
            e = dict(t=time.time(), p=p, own=own, a=a, n=z - a + 1, got=0, end=0, marks=[], with_=busy + 1 if own else 0); LOG.append(e)
        time.sleep(RTT)
        if own and (REFUSE[0] or CASE == 'einzeln' and busy):
            e['end'] = time.time(); e['no'] = True
            return self.out(403 if REFUSE[0] else 429, b'nein')
        if time.time() - self.last > .3:
            self.cwnd = 14600
        try:
            self.send_response(206 if r else 200)
            for k, v in [('Content-Type', 'video/mp4'), ('Content-Length', str(z - a + 1)), ('Accept-Ranges', 'bytes'), ('ETag', '"e"')] + ([('Content-Range', 'bytes %d-%d/%d' % (a, z, SIZE))] if r else []):
                http.server.BaseHTTPRequestHandler.send_header(self, k, v)
            self.end_headers(); self.wfile.flush()
            with open(FILES[p], 'rb') as f:
                f.seek(a); left = z - a + 1
                while left > 0:
                    w = min(left, self.cwnd); t1 = time.time(); sent = 0
                    while sent < w:
                        c = f.read(min(16384, w - sent))
                        with LOCK:
                            now = time.time(); FREE[0] = max(now, FREE[0]) + len(c) * 8 / (MBIT * 1e6); q = FREE[0] - now
                        time.sleep(max(0, q)); self.wfile.write(c); self.wfile.flush(); sent += len(c); e['got'] += len(c); e['marks'].append((time.time(), len(c)))
                    left -= w; d = time.time() - t1
                    if left and d < RTT:
                        time.sleep(RTT - d); self.cwnd = min(self.cwnd * 2, 6 << 20)
        except OSError:
            self.close_connection = True
        e['end'] = self.last = time.time()


def page_bytes(since, until=1e12):
    """Bytes, die das Videoelement der Seite seit einem Zeitpunkt abgenommen hat."""
    return sum(n for e in LOG if not e['own'] for (w, n) in e['marks'] if since <= w < until)


EVENTS = "['abort','emptied','loadstart','suspend','durationchange','loadedmetadata','loadeddata','canplay','play','playing','pause','seeking','seeked','error','ended','resize']"
SRC = t.at(t.A, '/r/%s/m/gross.mp4' % t.B)
VIDEO = '<video id=v src="%s" autoplay playsinline preload="metadata" style="width:360px;height:202px"></video>' % SRC
WATCH = ("<script>localStorage.setItem('evp-ffeigen','1');window.E=[];const watch=(x)=>%s.forEach(n=>{x.addEventListener(n,()=>E.push([n,x.currentTime,x.readyState]));if(x.id==='v')window.addEventListener(n,(e)=>{if(e.target===x)E.push(['w:'+n,x.currentTime,x.readyState])},true)});" % EVENTS)
if CASE == 'schatten':
    BODY = '<div id=h></div>' + WATCH + "const s=h.attachShadow({mode:'open'});s.innerHTML='%s';window.v=s.querySelector('video');watch(v)</script>" % VIDEO
else:
    BODY = VIDEO + WATCH + 'watch(v)</script>'
CTL = "(%s.querySelector('.vp')||{dataset:{}}).dataset" % t.R
FILM_AT = "const k=%s.querySelector('.vv'),b=k.buffered;let a=0;for(let i=0;i<b.length;i++)if(b.start(i)<=k.currentTime+.1&&b.end(i)>k.currentTime)a=b.end(i)-k.currentTime;return [k.currentTime,a,k.readyState,k.paused]" % t.R
CLOSED = 'E.splice(0).map(x=>x[0])'
RESET = ('emptied', 'loadstart', 'abort', 'loadedmetadata', 'loadeddata', 'durationchange', 'error', 'w:emptied', 'w:loadstart', 'w:loadedmetadata')


def opened(f):
    f.d.get(t.SITE + '/seite'); f.wait('v.currentTime > .5', 20)
    f.wait(t.BUTTON, 15); time.sleep(.5); q = f.js('return ' + t.BUTTON); check('Kadris Knopf erscheint', q)
    f.js('E.length=0'); f.tap(*q); t0 = time.time(); check('Player öffnet', f.wait(t.OPEN, 8)); f.w, f.h = f.js('return [innerWidth,innerHeight]')
    return t0


def playing(f, name='eigener Player läuft'):
    ok = f.wait("(()=>{const k=%s.querySelector('.vv');return k.currentTime>1&&k.readyState>=3&&!k.paused&&(k.currentSrc||'').startsWith('blob:')})()" % t.R, 20)
    check(name, ok, f.js(FILM_AT)); return ok


def seek(f, share):
    f.controls(); x, y, w = f.js("const q=%s.querySelector('.vbar').getBoundingClientRect();return [q.left,q.top+q.height/2,q.width]" % t.R)
    f.drag([(x + w * n, y) for n in (.02, share / 2, share)], pause=.1)


def close(f):
    f.controls(); q = f.button('^(Schließen|Zurück)', True); f.tap(*q); check('Player schließt', f.wait('!' + t.OPEN, 6))


def line(f):
    t0 = opened(f); first = None; still = 0; rows = []
    while time.time() - t0 < 24:
        p, a, rd, _ = f.js(FILM_AT); now = time.time() - t0; rows.append((round(now, 1), round(p, 1), round(a, 1), rd))
        if first is None and rd >= 3 and p > 0: first = now
        elif first is not None and rd < 3: still += now - rows[-2][0]
        time.sleep(.2)
    own = [e for e in LOG if e['own']]; end = time.time(); show = rows[::len(rows) // 8]
    check('Bild nach höchstens 6 s', first is not None and first < 6, first)
    check('hängt danach zusammen höchstens 2,5 s (1.12.45: rund 8 s)', still < 2.5, (round(still, 1), show))
    check('Vorrat wächst trotz knapper Leitung', rows[-1][2] > 3 and rows[-1][1] > 15, show)
    check('Video der Seite ist geparkt', f.js('return ' + CTL + '.park') == 'an')
    check('Video der Seite lädt nicht nebenher', page_bytes(t0 + 5) == 0 and not [e for e in LOG if not e['own'] and e['t'] > t0 + 1], page_bytes(t0 + 5))
    got = sum(n for e in own for (w, n) in e['marks'] if w > t0 + 5) * 8 / 1e6 / (end - t0 - 5)
    check('Kadri nutzt die Leitung (mindestens 80 %)', got > .8 * MBIT, round(got, 1))
    check('Abrufe: nie über 2 MiB, höchstens drei für den Film zugleich', all(e['n'] <= 2 << 20 for e in own) and max(sum(1 for x in own if x['n'] > 200000 and x['t'] <= e['t'] and (x['end'] or end) > e['t']) for e in own) <= 3)
    check('Dateianfang nur einmal über den Hintergrund gelesen', len([e for e in own if e['a'] == 0]) == 2, [(e['a'], e['n']) for e in own if e['a'] == 0])
    mine = [r for r in t.REQ if r['path'] == '/m/gross.mp4' and r.get('range', '').split('-')[-1]]
    check('ohne Cookies, Kennung und Erweiterungsadresse', mine and not [r for r in mine if 'cookie' in r or 'authorization' in r or 'x-kadri-bind' in r or 'moz-extension' in str(r)], len(mine))
    ev = f.js('return ' + CLOSED); check('Seite sieht nur, dass ihr Video angehalten wurde', 'pause' in ev and not [e for e in ev if e in RESET], ev)


def back(f):
    for turn in (1, 2):
        opened(f) if turn == 1 else None
        if turn == 2:
            q = f.wait(t.BUTTON, 10); time.sleep(.5); q = f.js('return ' + t.BUTTON) or q; f.js('E.length=0'); f.tap(*q); check('öffnet ein zweites Mal', f.wait(t.OPEN, 8))
        playing(f, 'eigener Player läuft (%d.)' % turn); check('Video der Seite ist geparkt (%d.)' % turn, f.wait(CTL + ".park==='an'", 5))
        n = f.js('return [v.readyState,v.paused,v.currentTime,v.currentSrc===%r,v.networkState]' % SRC); check('geparkt: keine Daten, angehalten, Adresse und Stelle bleiben', n[0] == 0 and n[1] and n[2] > .4 and n[3] and n[4] == 1, n)
        t1 = time.time(); seek(f, .5 if turn == 1 else .75); time.sleep(2.5); a = f.js(FILM_AT); check('Sprung in die Mitte', (40 if turn == 1 else 65) < a[0] < (62 if turn == 1 else 88) and a[2] >= 3, a)
        check('Video der Seite lädt nicht (%d.)' % turn, page_bytes(t1) == 0, page_bytes(t1))
        close(f)
        ok = f.wait('v.readyState>=3&&!v.paused&&Math.abs(v.currentTime-%f)<9' % (a[0] + 3), 10); check('Seite spielt an deiner Stelle weiter (%d.)' % turn, ok, (a[0], f.js('return [v.currentTime,v.readyState,v.paused]')))
        z = f.js('return v.currentTime'); time.sleep(1.5); y = f.js("return [v.currentTime,v.muted,v.getAttribute('preload'),v.hasAttribute('autoplay'),v.style.opacity,v.playbackRate]")
        check('läuft wirklich, mit Ton, Einstellungen der Seite unverändert', y[0] > z + .8 and y[1:] == [False, 'metadata', True, '', 1], y)
        ev = f.js('return ' + CLOSED); check('Seite hat vom Neuladen nichts gemerkt (%d.)' % turn, not [e for e in ev if e in RESET] and 'seeked' in ev and 'play' in ev, ev)


def box(f):
    # Höhe aus dem Film · ganz ohne Maße (nur begrenzt) · von der Seite selbst mit Seitenverhältnis: dort ändert Kadri nichts
    for n, (css, keep) in enumerate([('width: 300px; height: auto;', False), ('max-width: 320px;', False), ('width: 300px; aspect-ratio: 16 / 9;', True)]):
        f.js('return 1'); f.d.get(t.SITE + '/seite'); f.wait('v.currentTime > .5', 20)
        f.js("v.setAttribute('style',%r);const d=document.createElement('div');d.style.height='3000px';document.body.append(d);window.M=()=>{const r=v.getBoundingClientRect();return [r.x,r.y,r.width,r.height,document.documentElement.scrollHeight,scrollY].map(Math.round)}" % css)
        f.wait(t.BUTTON, 15); time.sleep(.6); a = f.js('return M()'); q = f.js('return ' + t.BUTTON); f.tap(*q); check('Player öffnet (%s)' % css, f.wait(t.OPEN, 8)); f.w, f.h = f.js('return [innerWidth,innerHeight]')
        playing(f); f.wait(CTL + ".park==='an'", 5); time.sleep(.3); b = f.js('return [M(),v.readyState,v.getAttribute("style")]')
        check('geparkt: Platz und Seitenlänge wie vorher', b[1] == 0 and b[0] == a, (a, b)); check('Maße nur festgehalten, wenn nötig', (b[2] == css) == keep, b[2])
        close(f); f.wait('v.readyState>=3&&!v.paused', 10); time.sleep(.3); c = f.js('return [M(),v.getAttribute("style")]')
        check('danach: gleicher Platz, Maße der Seite unverändert', c[0] == a and c[1].replace(' ', '') == css.replace(' ', ''), (a, c))


def changed(f):
    opened(f); playing(f); f.wait(CTL + ".park==='an'", 5); f.js('E.length=0;v.src=%r' % t.at(t.B, '/m/gross.mp4?anderes'))
    check('Kadris Player schließt', f.wait('!' + t.OPEN, 5))
    check('das neue Video startet von selbst', f.wait('v.readyState>=3&&!v.paused&&v.currentTime>.5&&/anderes/.test(v.currentSrc)', 10), f.js('return [v.currentTime,v.readyState,v.paused,v.currentSrc]'))
    y = f.js("return [v.getAttribute('preload'),v.hasAttribute('autoplay')]"); check('Einstellungen der Seite sind zurück', y == ['metadata', True], y)
    ev = f.js('return ' + CLOSED); check('Seite bekommt die Meldungen ihres neuen Videos', all(x in ev for x in ('emptied', 'loadstart', 'loadedmetadata')), ev)


def pushed(f):
    opened(f); playing(f); f.wait(CTL + ".park==='an'", 5); time.sleep(1); t1 = time.time()
    f.js('v.play().catch(()=>{})'); time.sleep(2); y = f.js('return [v.paused,v.readyState]'); check('von der Seite gestartet: wieder still und geparkt', y == [True, 0], y)
    n = page_bytes(t1 + 1); check('… und lädt nicht weiter', n == 0, n)
    for _ in range(4): f.js('v.play().catch(()=>{})'); time.sleep(.7)
    time.sleep(1); y = f.js('return v.paused'); check('immer wieder gestartet: bleibt angehalten, Kadri gibt das Parken auf', y and f.js(FILM_AT)[2] >= 3 and f.wait(t.OPEN, 1), y)
    p = f.js(FILM_AT)[0]; time.sleep(2); check('Kadris Film läuft weiter', f.js(FILM_AT)[0] > p + 1)
    close(f); check('Seite spielt danach weiter', f.wait('v.readyState>=3&&!v.paused', 10), f.js('return [v.currentTime,v.readyState,v.paused]'))


def single(f):
    opened(f); playing(f); time.sleep(12); a = f.js(FILM_AT); no = [e for e in LOG if e.get('no')]
    check('läuft weiter, obwohl der Server nur einen Abruf zugleich erlaubt', a[0] > 9 and a[2] >= 3, a)
    film = [e for e in LOG if e['own'] and e['n'] > 200000]   # (ein Vorschaubild darf dem Film dazwischenkommen, ein zweiter Filmabruf nicht)
    late = [e for e in film if no and e['t'] > no[0]['t'] + 3 and any(x is not e and x['t'] <= e['t'] and (x['end'] or 1e12) > e['t'] for x in film)]
    check('nach der Ablehnung liest der Film einzeln weiter', not late, (len(no), len(late)))


def refused(f):
    opened(f); playing(f); f.wait(CTL + ".park==='an'", 5); time.sleep(1); REFUSE[0] = True; seek(f, .6); time.sleep(1)
    ok = f.wait("v.readyState>=3&&!v.paused&&v.currentTime>45", 25); check('das Video der Seite übernimmt an deiner Stelle', ok, f.js('return [v.currentTime,v.readyState,v.paused,%s]' % ("%s.querySelector('.vp').className" % t.R)))
    check('Kadris Player bleibt offen', f.js('return ' + t.OPEN)); p = f.js('return v.currentTime'); time.sleep(2); check('läuft', f.js('return v.currentTime') > p + 1)


if __name__ == '__main__':
    t.net(); t.online()
    s = http.server.ThreadingHTTPServer(('0.0.0.0', t.PORT), Srv); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start()
    t.PAGE[0] = '<!doctype html><meta name=viewport content="width=device-width"><title>Mein Film</title><body style="margin:0"><div style="height:50px"></div>' + BODY
    fox = t.Fox(tempfile.mkdtemp())
    if CASE == 'leitung': fox.d.get(t.at(t.A, '/keks')); fox.d.get(t.at(t.B, '/keks'))
    try: dict(leitung=line, zurueck=back, schatten=back, platz=box, gewechselt=changed, gestartet=pushed, einzeln=single, scheitert=refused)[CASE](fox)
    finally: fox.d.quit()
    done()
