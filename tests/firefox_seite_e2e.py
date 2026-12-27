"""Große Dateien im echten Firefox: Kadri zeigt das Video der Seite selbst (src/170 pageFirst, src/165) – ein Laden, dieselbe Stelle danach.

  bedienung    12-Mbit/s-Film, der Server leitet jeden Abruf an eine neue Adresse um: öffnet ohne Unterbrechung, lädt den Film nicht noch einmal;
               Pause, Spulen, Vorschaubild, Tempo, Speichern-Menü; nach dem Schließen läuft er ohne Sprung weiter, das Element ist wie vorher
  riesig       1440p mit kleiner Bitrate: sofort, ohne die Datei vorher auszuwerten
  klein        kleine Datei: eigener Player wie bisher; sein Bild wird nicht mehr abgegriffen, das Umgebungslicht ist trotzdem da
  stockt       kleine Datei, der Server bremst nur Kadri: Nach wiederholtem Stocken übernimmt das Video der Seite an derselben Stelle
  dialog       Dialog-Verstärker eingeschaltet: Der eigene Player übernimmt an derselben Stelle (nur er kann den Ton bearbeiten)
  frueh        beim Laden schon gespult: beginnt an dieser Stelle
  gewechselt   die Seite lädt währenddessen ein anderes Video: Es gehört ganz ihr, Kadris Player schließt
  fremd        ein Videoelement der Seite holt auch etwas von ganz anderer Adresse: kein Beleg, also der eigene Player
Aufruf: firefox_seite_e2e.py <fall> [rechner]. Voraussetzungen wie firefox_player_e2e.py. Das ist kein Gerätetest."""
import http.server, io, sys, tempfile, threading, time
from PIL import Image

CASE = (sys.argv[1:] or ['bedienung'])[0]; DESK = 'rechner' in sys.argv
sys.argv = [sys.argv[0], 'seite']
import firefox_laden_e2e as l   # noqa: E402
from firefox_laden_e2e import check, done, t   # noqa: E402
from selenium.webdriver.common.actions.action_builder import ActionBuilder   # noqa: E402

t.PHONE = not DESK
SMALL = t.film.TMP / t.FILE
l.FILES['/m/riesig.mp4'] = str(t.film.TMP / 'gross-1440.mp4'); l.FILES['/m/klein.mp4'] = str(SMALL)
l.MBIT, l.RTT = 45, .06
SLOW = [False]


class Srv(l.Srv):
    def do_GET(self):
        p, _, q = self.path.partition('?')
        if p.startswith('/get_file/'):   # wie viele Videoseiten: jede Umleitung mit neuer Kennung
            time.sleep(l.RTT); return self.out(302, b'', 'text/html', [('Location', t.at(t.B, '/remote_control.php?time=%d&file=%s' % (time.time() * 1000, p.rstrip('/').split('/')[-1])))])
        if p == '/remote_control.php':
            self.path = '/m/' + q.split('file=')[1]
        if p == '/anderswo.txt':
            return self.out(200, b'x' * 1000, 'text/plain')
        r = self.headers.get('Range', '')
        if SLOW[0] and r and r.split('-')[-1]:
            time.sleep(2.6)
        return super().do_GET()


NAME = {'riesig': 'riesig.mp4', 'klein': 'klein.mp4', 'stockt': 'klein.mp4'}.get(CASE, 'gross.mp4')
SRC = t.at(t.A, '/get_file/7/%s/' % NAME)
VIDEO = '<video id=v src="%s" autoplay playsinline preload="metadata" style="width:360px;height:202px"></video>' % SRC
DIRECT = "%s.querySelector('.vp').classList.contains('direct')" % t.R
NOW = 'return [v.currentTime,v.readyState,v.paused,v.muted]'
HERE_AT = "const r=%s,w=r.querySelector('.vp'),m=w.classList.contains('direct')?v:r.querySelector('.vv');return [m.currentTime,m.readyState,m.paused,w.classList.contains('direct')]" % t.R
ATTR = "return [(v.getAttribute('style')||'').replace(/[\\s;]+$|\\s/g,''),v.hasAttribute('autoplay'),v.getAttribute('popover'),v.hasAttribute('controls'),v.getAttribute('preload'),v.playbackRate,v.volume,v.muted]"
film_bytes = lambda since: sum(n for e in l.LOG if e['own'] for (w, n) in e['marks'] if w >= since)


def direct(f, name='Kadri zeigt das Video der Seite'):
    ok = f.wait(DIRECT, 12); check(name, ok, f.js("const d=%s.querySelector('.vp').dataset;return JSON.stringify(d)" % t.R)); return ok


def back_on_page(f, at, before):
    l.close(f); time.sleep(.4); a = f.js(NOW); time.sleep(1); b = f.js(NOW)
    check('danach läuft es auf der Seite ohne Sprung weiter', at - .1 <= a[0] < at + 4 and b[0] > a[0] + .7 and not b[2], (at, a, b))
    c = f.js(ATTR); check('Element der Seite ist wie vorher', c == before, (before, c))


def use(f):
    f.d.get(t.SITE + '/seite'); f.wait('v.currentTime > .5', 20); before = f.js(ATTR)
    t0 = l.opened(f); direct(f); time.sleep(1.5); ev = f.js('return ' + l.CLOSED); a = f.js(NOW)
    check('öffnet ohne jede Unterbrechung', not [e for e in ev if e in ('pause', 'w:pause', 'waiting', 'seeking') or e in l.RESET] and not a[2] and a[1] >= 3, (ev, a))
    check('volle Bedienung, mit Ton', f.js('return ' + l.CTL + '.direct') == 'voll' and not a[3])
    f.controls(); q = f.button('^Wiedergabe', True); f.tap(*q); time.sleep(.5); check('Knopf hält an', f.js('return v.paused')); f.shot('pause')
    q = f.button('^Wiedergabe', True); f.tap(*q); time.sleep(.8); check('spielt weiter', not f.js('return v.paused'))
    f.controls(); x, y, w = f.js("const q=%s.querySelector('.vbar').getBoundingClientRect();return [q.left,q.top+q.height/2,q.width]" % t.R)
    p = f.drag([(x + w * n, y) for n in (.05, .2, .35, .5, .6)], up=False, pause=.15); time.sleep(2.5); pics = f.js(t.PICS); f.shot('vorschau')
    b = ActionBuilder(f.d, mouse=p); b.pointer_action.pointer_up(); b.perform(); time.sleep(2); a = f.js(NOW); time.sleep(1); b = f.js(NOW)
    check('Ziehen auf der Leiste springt und spielt weiter', 55 < a[0] < 66 and b[0] > a[0] + .6, (a, b)); check('Vorschaubild beim Ziehen', any(sum(c) > 60 for c in pics), pics)
    f.save_menu(); check('Speichern-Menü mit Download', f.button('^Herunterladen')); f.tap(f.w * .3, f.h * .25); time.sleep(.8); check('Tipp daneben schließt nur das Menü', f.js("return %s&&!%s.querySelector('.vp').classList.contains('menu')" % (t.OPEN, t.R)))
    n = film_bytes(t0); check('Kadri liest nur Inhaltsverzeichnis und Vorschaubilder', n < 9e6, n)
    check('das Video der Seite lädt nicht von vorn', not [e for e in l.LOG if not e['own'] and e['t'] > t0 and e['a'] < 1e6], [(e['a'], e['got']) for e in l.LOG if not e['own'] and e['t'] > t0])
    mine = [r for r in t.REQ if r.get('range', '').split('-')[-1]]; check('Kadris Abrufe ohne Cookies und Kennung', mine and not [r for r in mine if 'cookie' in r or 'x-kadri-bind' in r or 'moz-extension' in str(r)], len(mine))
    back_on_page(f, f.js(NOW)[0], before)


def huge(f):
    f.d.get(t.SITE + '/seite'); f.wait('v.currentTime > .5', 20); before = f.js(ATTR)
    t0 = l.opened(f); direct(f); print('  übernommen nach', round(time.time() - t0, 2), 's')
    n = [(e['a'], e['n']) for e in l.LOG if e['own'] and e['t'] < time.time()]; check('ohne die Datei vorher auszuwerten: nur ihr Anfang gelesen', all(a == 0 and z <= 65536 for a, z in n), n); time.sleep(2)
    a = f.js(NOW); check('läuft', a[1] >= 3 and not a[2], a); back_on_page(f, a[0], before)


def small(f):
    l.opened(f); l.playing(f); check('eigener Player, nicht das Video der Seite', not f.js('return ' + DIRECT)); time.sleep(2)
    x = f.js("const e=%s.querySelector('video.vamb');return e?!!e.srcObject:null" % t.R); check('das eigene Video wird nicht abgegriffen', not x, x)
    im = Image.open(io.BytesIO(f.d.get_screenshot_as_png())).convert('RGB'); w, h = im.size; g = [max(im.getpixel((w // 2, y))) for y in (int(h * .27), int(h * .31), int(h * .69), int(h * .73))]
    check('Umgebungslicht über und unter dem Bild ist da', min(g) > 8, g); f.shot('licht')
    a = f.js(HERE_AT)[0]; l.close(f); check('Seite spielt an dieser Stelle weiter', f.wait('v.readyState>=3&&!v.paused&&Math.abs(v.currentTime-%f)<5' % (a + 1), 10), (a, f.js(NOW)))


def stalls(f):
    l.opened(f); l.playing(f); l.MBIT = 4; SLOW[0] = True; f.js("window.P=[];setInterval(()=>P.push((()=>{%s})()),100)" % HERE_AT)
    l.seek(f, .5); ok = f.wait(DIRECT, 45); l.MBIT = 45; check('das Video der Seite übernimmt', ok, f.js(HERE_AT)); time.sleep(3)
    P = f.js('return P'); k = next((i for i, x in enumerate(P) if x[3]), 0); a, b = P[k - 1] if k else None, f.js(HERE_AT)
    check('an derselben Stelle', k and abs(P[min(k + 15, len(P) - 1)][0] - a[0]) < 3.5, (a, P[k:k + 20:4])); check('läuft dort weiter', b[3] and b[1] >= 3 and not b[2] and b[0] > a[0] + .5, (a, b))


def dialog(f):
    l.opened(f); direct(f); time.sleep(1); a = f.js(NOW)[0]; f.controls(); f.tap(*f.button('^Mehr', True)); time.sleep(.6); q = f.button('^Dialog-Verst'); check('Eintrag im Menü', q); f.tap(*q)
    ok = f.wait("(()=>{const k=%s.querySelector('.vv');return !%s&&k.readyState>=3&&!k.paused&&k.currentTime>%f})()" % (t.R, DIRECT, a), 12); check('der eigene Player übernimmt', ok, f.js(HERE_AT))
    b = f.js(HERE_AT); check('an derselben Stelle', a - .5 < b[0] < a + 9, (a, b)); check('Video der Seite ist still', f.js('return v.paused'))


def early(f):
    l.RTT = .7; l.opened(f); f.controls(); x, y, w = f.js("const q=%s.querySelector('.vbar').getBoundingClientRect();return [q.left,q.top+q.height/2,q.width]" % t.R)
    if f.js('return ' + DIRECT): check('Vorbedingung: Kadri prüft noch', False)
    f.tap(x + w * .7, y); direct(f); l.RTT = .06; time.sleep(3); a = f.js(NOW); check('beginnt an der gewählten Stelle', 64 < a[0] < 82 and not a[2], a)


def changed(f):
    l.opened(f); direct(f); time.sleep(1); f.js('E.length=0;v.src=%r' % t.at(t.B, '/m/gross.mp4?anderes'))
    check('Kadris Player schließt', f.wait('!' + t.OPEN, 5)); check('das neue Video startet von selbst', f.wait('v.readyState>=3&&!v.paused&&v.currentTime>.5&&/anderes/.test(v.currentSrc)', 10), f.js(NOW))
    c = f.js(ATTR); check('Element der Seite ist wie vorher', c[:5] == ['width:360px;height:202px', True, None, False, 'metadata'], c)
    ev = f.js('return ' + l.CLOSED); check('Seite bekommt die Meldungen ihres neuen Videos', all(x in ev for x in ('emptied', 'loadstart', 'loadedmetadata')), ev)


def foreign(f):   # (Abruf eines Videoelements unter ganz anderer Adresse, das Kadri nicht sieht – wie die Stücke eines Streams)
    f.d.get(t.SITE + '/seite'); f.wait('v.currentTime > .5', 20); f.wait(t.BUTTON, 15)
    f.js("const x=document.createElement('video');x.preload='auto';x.src=%r;window.X=x" % t.at(t.B, '/anderswo.txt')); time.sleep(1.5)
    q = f.js('return ' + t.BUTTON); f.tap(*q); f.wait(t.OPEN, 8); f.w, f.h = f.js('return [innerWidth,innerHeight]'); l.playing(f, 'ohne Beleg: eigener Player'); check('nicht das Video der Seite', not f.js('return ' + DIRECT))


if __name__ == '__main__':
    t.net(); t.film.make(); CASE == 'riesig' and t.big(); t.online()
    s = http.server.ThreadingHTTPServer(('0.0.0.0', t.PORT), Srv); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start()
    t.PAGE[0] = '<!doctype html><meta name=viewport content="width=device-width"><title>Mein Film</title><body style="margin:0"><div style="height:50px"></div>' + VIDEO + l.WATCH.replace("localStorage.setItem('evp-ffeigen','1');", '') + 'watch(v)</script>'
    fox = t.Fox(tempfile.mkdtemp())
    fox.d.get(t.at(t.A, '/keks')); fox.d.get(t.at(t.B, '/keks'))
    try: dict(bedienung=use, riesig=huge, klein=small, stockt=stalls, dialog=dialog, frueh=early, gewechselt=changed, fremd=foreign)[CASE](fox)
    finally: fox.d.quit()
    done()
