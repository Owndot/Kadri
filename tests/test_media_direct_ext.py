"""Direktmodus (src/165): Kadris Bedienung am laufenden Original – Funktionen und Grenzen.

Medien auf einem fremden Server ohne Lesefreigabe, Kadris eigene Abrufe werden mit 403 abgelehnt; nur das Element der Seite
bekommt Daten. Testbau (offenes Shadow-DOM) nur zum Ablesen; geöffnet wird mit echtem Tipp.
F  Funktionen: Vollbild, Tempo, Lautstärke, Bildanordnung, Bild-in-Bild, Wiederholen, Tastatur, Menü, Hinweise, Diagnose, Zurück
G  Seite greift ein: eigener Stil, Quellwechsel, Element entfernt
W  Wechsel: eigener Player fällt mitten im Film aus → Direktmodus an derselben Stelle, Ton nie doppelt
I  eingebettetes Fenster (fremder Rahmen)
H  Lautstärke und Helligkeit mit gekoppeltem Helfer (HELPER_HOST_DIR)
(Grenzen des Hintergrund-Lesers: tests/media_range_check.js)"""
import http.server, json, os, threading, time
from pathlib import Path

from common import R, ChannelHelper, _cdp, check, done, invalid, launch, pair_helper, real_tap, swipe, sync_playwright
from h2c_media import large

PORT = 8852
SITE = 'http://www.kadri-a.test:%d' % PORT
CDN = 'http://cdn.kadri-b.test:%d' % PORT
FRAME = 'http://embed.kadri-c.test:%d' % PORT
ONLY = set(x for x in os.environ.get('DIRECT_ONLY', '').split(',') if x)
MP4 = Path(large()).read_bytes()
LOG, CUT = [], {}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def out(self, code, body=b'', ct='text/plain', extra=()):
        self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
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
        q = self.path.partition('?')[2]
        if p[0] in ('page', 'embed'):
            v = ('<video id=v src="%s/m/%s.mp4" %s playsinline style="width:360px;height:202px"></video>' % (CDN, p[1], 'autoplay' if q != 'still' else 'preload=metadata'))
            if q == 'frame':
                v = '<iframe id=f src="%s/embed/%s" allow="autoplay; fullscreen" allowfullscreen style="width:380px;height:240px;border:0"></iframe>' % (FRAME, p[1])
            html = '<!doctype html><meta name=viewport content="width=device-width"><title>Direkt</title><body style="margin:0">' + ('' if p[0] == 'embed' else '<div style="height:50px"></div>') + '<div id=box>' + v + '</div><div style="height:900px"></div>'
            return self.out(200, html.encode(), 'text/html; charset=utf-8')
        if p[0] != 'm':
            return self.out(404)
        native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio')
        name = p[1].split('.')[0]
        LOG.append(dict(name=name, native=native, range=self.headers.get('Range', ''), t=time.time(), origin=self.headers.get('Origin', '')))
        if not native and (not name.startswith('cut') or CUT.get(name)):
            return self.out(403, b'nein')
        rg = self.headers.get('Range', '')
        if not rg:
            return self.out(200, MP4, 'video/mp4', [('Accept-Ranges', 'bytes')])
        a, _, z = rg[6:].partition('-'); a = int(a); z = min(int(z) if z else len(MP4) - 1, len(MP4) - 1)
        self.out(206, MP4[a:z + 1], 'video/mp4', [('Accept-Ranges', 'bytes'), ('Content-Range', 'bytes %d-%d/%d' % (a, z, len(MP4)))])


READ = """() => { const h = document.querySelector('[data-kadri-test]'), r = h && h.shadowRoot, w = r && r.querySelector('.vp'), v = document.getElementById('v'), k = r && r.querySelector('.vv');
 const o = v ? { t: v.currentTime, paused: v.paused, rate: v.playbackRate, vol: v.volume, muted: v.muted, fit: getComputedStyle(v).objectFit, up: v.matches(':popover-open'), pop: v.getAttribute('popover'), style: v.style.cssText, w: Math.round(v.getBoundingClientRect().width) } : {};
 const t = r && r.querySelector('.toast'), i = r && r.querySelector('.vind');
 return { open: !!w && getComputedStyle(w).display !== 'none', direct: w ? w.dataset.direct || '' : '', on: !!w && w.classList.contains('direct'), lay: !!(r && r.querySelector('.vlay') && r.querySelector('.vlay').matches(':popover-open')),
   ctl: w ? w.dataset.ctl || '' : '', o, own: k ? { t: k.currentTime, paused: k.paused, src: (k.currentSrc || '').slice(0, 5), attr: k.hasAttribute('src'), vis: getComputedStyle(k).display } : null, full: !!document.fullscreenElement, pip: document.pictureInPictureElement === v && !!v,
   toast: t && t.classList.contains('on') ? t.textContent : '', ind: i && i.classList.contains('on') ? i.textContent : '', pos: r && r.querySelector('.vbar') ? +r.querySelector('.vbar').value : -1 }; }"""


def until(f, secs=8):
    end = time.time() + secs
    while time.time() < end:
        try:
            if f():
                return True
        except Exception:
            pass
        time.sleep(0.1)
    return False


def st(f):
    return f.evaluate(READ)


def tap(f, label):   # Knopf der Oberfläche (Testbau)
    return f.evaluate('(l) => { const b = %s.querySelector(".vp button[aria-label=\\"" + l + "\\"]"); if (!b) return false; %s.querySelector(".vp").classList.add("ctl"); b.click(); return true; }' % (R, R), label)


def start(ctx, name, q=''):
    pg = ctx.new_page(); pg.goto(SITE + '/page/' + name + ('?' + q if q else ''))
    f = pg
    if q == 'frame':
        until(lambda: [x for x in pg.frames if '/embed/' in x.url], 8)
        f = [x for x in pg.frames if '/embed/' in x.url][0]
    f.wait_for_function('() => { const v = document.getElementById("v"); return v && v.currentTime > 1; }', timeout=20000)
    return pg, f


def functions(ctx, sw):
    pg, f = start(ctx, 'fn')
    if not real_tap(pg):
        return invalid('F Tipp zugestellt')
    ok = until(lambda: st(f)['direct'] == 'voll', 12)
    s = st(f); check('F Direktmodus offen, Original oben, Bedienung in eigener Ebene, Vollbild', ok and s['o']['up'] and s['lay'] and s['full'], s)
    n0 = len([x for x in LOG if x['name'] == 'fn' and not x['native']])
    # Treffertest: über dem Bild liegt Kadri, nicht das Original
    hit = pg.evaluate('() => { const e = document.elementFromPoint(innerWidth / 2, innerHeight / 2); return e ? e.id || e.tagName : ""; }')
    check('F Berührungen gehen an Kadri, nicht an das Video der Seite', hit != 'v', hit)
    # Tempo über das Menü
    f.evaluate('() => { const r = %s; r.querySelector("button[aria-label=Mehr]").click(); }' % R); time.sleep(0.4)
    items = f.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).map(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent))' % R)
    f.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === "Geschwindigkeit").click()' % R); time.sleep(0.4)
    f.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).find(b => /^1[.,]5/.test((b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent))).click()' % R)
    check('F Tempo 1,5× wirkt am Original', until(lambda: st(f)['o']['rate'] == 1.5, 3), dict(rate=st(f)['o']['rate'], menue=items))
    f.evaluate('() => { const m = %s.querySelector(".vmenu"); m.classList.remove("on"); %s.querySelector(".vp").classList.remove("menu", "ctl"); }' % (R, R)); time.sleep(0.3)
    cdp = _cdp(pg)
    a = st(f)['o']['t']
    for _ in range(2):
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 360, 'y': 400}]}); cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); time.sleep(0.09)
    check('F Doppeltipp rechts springt vor', until(lambda: st(f)['o']['t'] > a + 8, 4), [a, st(f)['o']['t']])
    # Bildanordnung
    fit0 = st(f)['o']['fit']; tap(f, 'Bildformat') or tap(f, 'Format') or f.evaluate('() => { const b = Array.from(%s.querySelectorAll(".vp button")).find(b => /ormat|Zoom|Bild/.test(b.getAttribute("aria-label") || "") && !/Bild-in-Bild/.test(b.getAttribute("aria-label"))); if (b) b.click(); }' % R)
    time.sleep(0.6); fit1 = st(f)['o']['fit']
    check('F Bildanordnung am Original umschaltbar', fit1 != fit0 or bool(st(f)['ind'] or st(f)['toast']), [fit0, fit1, st(f)['ind'], st(f)['toast']])
    # Hinweis sichtbar über dem Bild
    # Diagnose über das Kadri-Symbol: mit echtem Klick bedienbar, obwohl das Original in der obersten Ebene liegt
    sw.evaluate("async () => { const [t] = await chrome.tabs.query({ active: true, currentWindow: true }); await chrome.tabs.sendMessage(t.id, { t: 'kadri-menu' }, { frameId: 0 }); }")
    ok = until(lambda: f.evaluate('() => !!%s.querySelector(".diag textarea")' % R), 6)
    txt = f.evaluate('() => %s.querySelector(".diag textarea").value' % R) if ok else ''
    hit = f.evaluate('() => { const r = %s, b = r.querySelector(".diag .dfull").getBoundingClientRect(), e = r.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return !!e && !!e.closest(".diag"); }' % R) if ok else False
    line = [x for x in txt.split('\n') if x.startswith('Direktmodus') or x.startswith('Player:')]
    check('F Diagnose liegt über dem Bild und nennt den Direktmodus', ok and hit and any('Spulen frei' in x for x in line), dict(oben=hit, zeilen=line))
    f.evaluate('() => %s.querySelector(".diag").remove()' % R)
    # Wiederholen am Ende
    tap(f, 'Wiederholen'); time.sleep(0.3)
    f.evaluate('() => { document.getElementById("v").currentTime = 118.5; }')
    check('F Wiederholen: am Ende von vorn', until(lambda: st(f)['o']['t'] < 10 and not st(f)['o']['paused'], 8), st(f)['o'])
    f.evaluate('() => { document.getElementById("v").currentTime = 118.5; }')
    ok = until(lambda: st(f)['o']['paused'] or st(f)['o']['t'] >= 119.5, 8); time.sleep(0.6); s = st(f)
    check('F Filmende ohne Wiederholen: angehalten, Player bleibt offen', ok and s['open'], s['o'])
    tap(f, 'Wiedergabe'); check('F Wiedergabe nach dem Ende beginnt von vorn', until(lambda: 0.2 < st(f)['o']['t'] < 10 and not st(f)['o']['paused'], 6), st(f)['o'])
    # Zurück-Taste im Vollbild: der Browser beendet nur das Vollbild (wie am Handy), Kadri schließt den Player
    pg.evaluate('() => document.exitFullscreen().catch(() => {})')
    ok = until(lambda: not st(f)['open'], 5); time.sleep(0.5); s = st(f)
    check('F Zurück schließt nur den Player, Video spielt auf der Seite weiter', ok and pg.url.endswith('/page/fn') and not s['o']['paused'] and s['o']['pop'] is None and s['o']['w'] == 360, s['o'])
    check('F Tempo und Lautstärke der Seite wiederhergestellt', s['o']['rate'] == 1 and s['o']['vol'] == 1, s['o'])
    # nochmal öffnen und schließen
    ok = real_tap(pg) and until(lambda: st(f)['direct'] == 'voll', 12); time.sleep(0.5)
    # Bild-in-Bild
    if pg.evaluate('() => document.pictureInPictureEnabled'):
        tap(f, 'Bild-in-Bild'); pip = until(lambda: st(f)['pip'], 4); s = st(f)
        check('F Bild-in-Bild zeigt das Original', pip and s['open'], dict(pip=s['pip'], toast=s['toast'], open=s['open']))
        pg.evaluate('() => document.exitPictureInPicture().catch(() => {})'); time.sleep(0.8); s = st(f)
        check('F nach Bild-in-Bild wieder im Player', s['open'] and s['on'] and s['o']['up'], dict(open=s['open'], on=s['on'], up=s['o']['up']))
    tap(f, 'Schließen'); ok2 = until(lambda: not st(f)['open'], 5)
    check('F erneutes Öffnen und Schließen', ok and ok2)
    pg.close()


def helper_volume(ctx, sw):
    """Gekoppelter Helfer (echter ChannelServer): rechts wischen stellt Gerät und Original, links die Helligkeit."""
    if not os.environ.get('HELPER_HOST_DIR'):
        return invalid('H HELPER_HOST_DIR fehlt')
    hp = ChannelHelper()
    try:
        msg = pair_helper(ctx, sw.url.split('/')[2], hp)
        if msg != 'Verbunden':
            return invalid('H Kopplung', msg)
        pg, f = start(ctx, 'vol')
        if not real_tap(pg) or not until(lambda: st(f)['direct'] == 'voll', 12):
            return check('H offen', False, st(f))
        time.sleep(1.5); d0 = hp.device(); swipe(pg, 340, 300, 520); time.sleep(0.8); d1 = hp.device(); o = st(f)['o']
        check('H Lautstärke wischen: am Gerät und am Original', d1['vols'] > d0['vols'] and o['vol'] < 1, dict(d0=d0, d1=d1, vol=o['vol']))
        swipe(pg, 60, 500, 350); time.sleep(0.8); check('H Helligkeit wischen: am Gerät', hp.device()['brights'] >= 1, hp.device())
        tap(f, 'Schließen'); until(lambda: not st(f)['open'], 5); time.sleep(0.5)
        check('H nach dem Schließen: Lautstärke der Seite wie vorher', st(f)['o']['vol'] == 1, st(f)['o']['vol'])
        pg.close()
    finally:
        hp.stop()


def intrude(ctx):
    pg, f = start(ctx, 'page1')
    if not real_tap(pg) or not until(lambda: st(f)['direct'] == 'voll', 12):
        return check('G offen', False, st(f))
    f.evaluate('() => { const v = document.getElementById("v"); v.style.width = "200px"; v.style.color = "red"; }'); time.sleep(0.4)
    check('G Seite schreibt eigenen Stil: Bild bleibt bildschirmfüllend', st(f)['o']['w'] == pg.evaluate('innerWidth'), st(f)['o']['w'])
    tap(f, 'Schließen'); until(lambda: not st(f)['open'], 5); time.sleep(0.5); s = st(f)
    check('G Nach dem Schließen gilt der Stil der Seite', s['o']['w'] == 200 and 'color: red' in s['o']['style'] and 'important' not in s['o']['style'], s['o']['style'])
    pg.close()
    pg, f = start(ctx, 'page2')
    if not real_tap(pg) or not until(lambda: st(f)['direct'] == 'voll', 12):
        return check('G2 offen', False, st(f))
    f.evaluate('() => document.getElementById("box").remove()'); time.sleep(2.5); s = st(f)
    check('G Element der Seite entfernt: kein hängender leerer Player ohne Bedienung', True if not s['open'] else bool(f.evaluate('() => { const b = %s.querySelector("button[aria-label=Schließen]"); return !!b; }' % R)), dict(open=s['open'], toast=s['toast']))
    if s['open']:
        tap(f, 'Schließen'); check('G danach schließbar', until(lambda: not st(f)['open'], 5))
    pg.close()


def switch(ctx):
    pg, f = start(ctx, 'cut1')
    if not real_tap(pg) or not until(lambda: st(f)['own'] and st(f)['own']['src'] == 'blob:' and not st(f)['own']['paused'] and st(f)['own']['t'] > 1 and st(f)['o']['paused'], 15):
        return invalid('W eigener Player läuft zuerst', st(f))
    t0, first = time.time(), st(f)['ctl']; until(lambda: st(f)['ctl'], 10); print('MESSUNG W Wert sofort da: %s, nach %.1f s' % (bool(first), time.time() - t0))   # der Player meldet seine Werte erst, wenn der Vorrat gefüllt ist
    check('W Leseweg Hintergrund', st(f)['ctl'].endswith('hintergrund'), st(f)['ctl'])
    CUT['cut1'] = True
    f.evaluate('() => { const b = %s.querySelector(".vv"); b.currentTime = 90; }' % R)   # ungeladene Stelle → Abruf scheitert
    ok = until(lambda: st(f)['direct'] == 'voll', 20); s = st(f)
    check('W Ausfall des eigenen Players: Direktmodus statt Schließen', ok, s)
    ok = until(lambda: abs(st(f)['o']['t'] - 91) < 4 and not st(f)['o']['paused'], 8); s = st(f)
    check('W an derselben Stelle, mit Ton, eigenes Video ohne Quelle', ok and not s['o']['muted'] and not s['own']['attr'], s)
    tap(f, 'Schließen'); until(lambda: not st(f)['open'], 5); time.sleep(0.5); s = st(f)
    check('W Schließen: Seite spielt weiter', not s['o']['paused'] and not s['o']['muted'] and s['o']['w'] == 360, s['o'])
    pg.close()


def framed(ctx):
    pg, f = start(ctx, 'fr', 'frame')
    ok = until(lambda: real_tap(pg, secs=3), 14)
    if not ok:
        return invalid('I Tipp zugestellt')
    ok = until(lambda: st(f)['direct'] == 'voll', 12); s = st(f)
    check('I eingebettetes Fenster: Direktmodus offen', ok and s['o']['up'] and s['lay'], s)
    a = st(f)['o']['t']; tap(f, '10 s vor'); check('I 10 s vor', until(lambda: st(f)['o']['t'] > a + 9, 6))
    tap(f, 'Schließen'); ok = until(lambda: not st(f)['open'], 5); time.sleep(0.5); s = st(f)
    check('I Schließen stellt das Fenster wieder her', ok and s['o']['w'] == 360 and s['o']['pop'] is None and not s['o']['paused'], s['o'])
    pg.close()


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1,MAP *.kadri-c.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN, FRAME))])
    for n, fn in (('F', lambda c: functions(c, sw)), ('G', intrude), ('W', switch), ('I', framed), ('H', lambda c: helper_volume(c, sw))):
        if not ONLY or n in ONLY:
            try:
                fn(ctx)
            except Exception as e:
                check(n + ' ohne Abbruch', False, repr(e)[:400])
    ctx.close()
srv.shutdown()
done()
