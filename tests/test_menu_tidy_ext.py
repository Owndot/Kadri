# Aufgeräumtes Speichern-Menü: oben nur die laufende Datei mit ihrer Qualität und der Weg über den Browser, alles andere hinter
# „Weitere Möglichkeiten …“ – andere Dateien mit Qualität oder Nummer im Titel. Geprüft wird, was man wirklich SIEHT (Höhe > 0),
# am Knopf auf der Seite, in einem eingebetteten Fenster (Auswahl erscheint im Hauptfenster), im Player und auf Englisch; und
# dass ein Tipp auf eine andere Datei genau diese lädt.
#   test_menu_tidy_ext.py            alle    ·   test_menu_tidy_ext.py seite | rahmen | player | englisch
import http.server, threading, time, urllib.parse, sys, re
from common import *
MP4 = open(WEB + '/clip.mp4', 'rb').read(); HITS = []
def video(k):   # laufende Datei + drei andere: Qualität laut title, laut Dateiname, gar keine
    f = lambda n, a='': '<source src="http://127.0.0.1:8791/f/%s?k=%s" type="video/mp4"%s>' % (n, k, a)
    return ('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Seite</title><body style="margin:0">'
            '<video id=v muted autoplay playsinline loop style="width:100%;display:block">' + f('eins.mp4', ' size="1080"') + f('zwei.mp4', ' title="720p HD"') + f('film_480.mp4') + f('vier.mp4', ' title="Sommer 2023"') + '</video>')
class M(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def out(self, code, body, ctype, hd={}):
        self.send_response(code); self.send_header('Content-Type', ctype)
        for k, x in hd.items(): self.send_header(k, x)
        self.send_header('Content-Length', str(len(body))); self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/p/rahmen': return self.out(200, b'<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Rahmen</title><body style="margin:0"><iframe src="http://localhost:8792/p/v?k=rahmen" style="width:100%;height:300px;border:0" allow="autoplay; fullscreen"></iframe>', 'text/html')
        if u.path == '/p/v': return self.out(200, video(q['k']).encode(), 'text/html')
        if not u.path.startswith('/f/'): return self.out(404, b'', 'text/plain')
        if not self.headers.get('Sec-Fetch-Mode'): HITS.append((q.get('k'), u.path[3:]))
        hd = {'Accept-Ranges': 'bytes', 'ETag': '"m%d"' % len(MP4)}; m = re.match(r'^bytes=(\d+)-(\d*)$', self.headers.get('Range', ''))
        if not m: return self.out(200, MP4, 'video/mp4', hd)
        a = int(m.group(1)); z = min(int(m.group(2)) if m.group(2) else len(MP4) - 1, len(MP4) - 1)
        self.out(206, MP4[a:z + 1], 'video/mp4', dict(hd, **{'Content-Range': 'bytes %d-%d/%d' % (a, z, len(MP4))}))
for port in (8791, 8792):
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), M); srv.daemon_threads = True; srv.handle_error = lambda *a: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
def until(f, secs=12):
    end = time.time() + secs
    while time.time() < end:
        x = f()
        if x: return x
        time.sleep(0.1)
    return None
# nur Sichtbares: [Titel, Unterzeile]
SEEN = '(css) => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot ? Array.from(h.shadowRoot.querySelectorAll(css)).filter(b => b.getBoundingClientRect().height > 0).map(b => [b.firstChild.textContent, b.querySelector("small") ? b.querySelector("small").textContent : ""]) : []; }'
SHEET, MENU = '.dlm .dli', '.vmenu.on .vmi'
TOP = ['Mit Helper herunterladen', 'Im Browser herunterladen']; MORE, END = 'Weitere Möglichkeiten …', ['Schließen']
FILES = ['Mit Helper herunterladen · 720p', 'Mit Helper herunterladen · 480p', 'Mit Helper herunterladen · andere Datei 4']
part = sys.argv[1:] or ['seite', 'rahmen', 'player', 'englisch']
helper = ChannelHelper(); helper.cmd('downloads 8791')
got = lambda k: [f for x, f in list(HITS) if x == k]
with sync_playwright() as p:
    ctx, sw, udir = launch(p); pg = ctx.pages[0] if ctx.pages else ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    check('Helfer gekoppelt', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    seen = lambda css, fr=None: (fr or pg).evaluate(SEEN, css)
    names = lambda css, fr=None: [l for l, _ in seen(css, fr)]
    def rect(css, l, fr=None):
        return (fr or pg).evaluate('([css, l]) => { const b = Array.from(%s.querySelectorAll(css)).find(b => b.firstChild.textContent === l && b.getBoundingClientRect().height > 0); if (!b) return null; b.scrollIntoView({ block: "nearest" }); const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }' % R, [css, l])
    def press(css, l):   # echter Tipp auf den sichtbaren Eintrag
        xy = rect(css, l)
        if xy: pg.touchscreen.tap(*xy)
        return bool(xy)
    def go(path, k):
        pg.goto('http://127.0.0.1:8791' + path); fr = until(lambda: next((f for f in pg.frames if 'k=' + k in f.url), None))
        fr.wait_for_function('() => { const v = document.getElementById("v"); return v && v.currentTime > 0.5; }', timeout=15000)
        fr.evaluate('() => { document.getElementById("v").muted = false; }'); return fr
    def sheet():
        btn = '() => { const h = document.querySelector("[data-kadri-test]"); const b = h && h.shadowRoot && h.shadowRoot.querySelector("button[aria-label=\'Video speichern\'], button[aria-label=\'Save video\']"); if (b) b.click(); return !!b; }'
        until(lambda: pg.evaluate(btn)); return until(lambda: seen(SHEET)) or []
    for name, path in (('seite', '/p/v?k=seite'), ('rahmen', '/p/rahmen')):
        if name not in part: continue
        fr = go(path, name); it = sheet(); l = [x for x, _ in it]
        check(name + ': oben nur die laufende Datei mit Qualität, der Browser und „Weitere Möglichkeiten …“', l == TOP + [MORE] + END, it)
        check(name + ': … die laufende Datei nennt ihre gemessene Qualität (360p, nicht die behaupteten 1080p) und „diese Wiedergabe“', it and '360p' in it[0][1] and 'diese Wiedergabe' in it[0][1], it[:1])
        n = pg.evaluate('() => history.length'); press(SHEET, MORE); time.sleep(0.5); it = seen(SHEET); l = [x for x, _ in it]
        check(name + ': nach dem Tipp stehen die anderen Dateien da, jede mit Qualität oder Nummer', l[:5] == TOP + FILES and MORE not in l and l[-2:] == ['Teilen …'] + END and len(set(l)) == len(l), it)
        check(name + ': … Qualität aus dem Dateinamen als solche gekennzeichnet, Jahreszahl nicht als Qualität', len(it) > 4 and 'Qualität laut Dateiname' in it[3][1] and 'Dateiname' not in it[2][1] and not re.search(r'\d{3,4}p', it[4][1]), it[2:5])
        check(name + ': … nichts gestartet, kein weiterer Verlaufseintrag, kein neuer Tab', not got(name) and pg.evaluate('() => history.length') == n and len(ctx.pages) == 1, got(name))
        press(SHEET, FILES[1]); until(lambda: got(name)); time.sleep(0.8)
        check(name + ': Tipp auf „480p“ lädt genau diese Datei', set(got(name)) == {'film_480.mp4'} and not seen(SHEET), [got(name), names(SHEET)])
    if 'player' in part:
        go('/p/v?k=player', 'player'); until(lambda: pg.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); const b = h && h.shadowRoot && h.shadowRoot.querySelector("button[aria-label=\'Im Videoplayer öffnen\']"); if (b) b.click(); return !!b; }'))
        pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.readyState >= 2; }' % R, timeout=15000)
        def opened():
            if not names(MENU): pg.evaluate('() => { const b = %s.querySelector(".vp button[aria-label^=Herunterladen]"); if (b) b.click(); }' % R); pg.wait_for_timeout(300)
            return MORE in names(MENU) and names(MENU)
        l = until(opened) or names(MENU)
        check('player: oben nur die laufende Datei, der Browser und „Weitere Möglichkeiten …“', l == TOP + [MORE], seen(MENU))
        flat = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).filter(b => b.getBoundingClientRect().height > 0).map(b => { const r = document.createRange(); r.selectNodeContents(b.firstChild); return new Set(Array.from(r.getClientRects()).map(x => Math.round(x.top))).size; })' % R)
        check('player: jeder Titel steht in einer Zeile (kein Umbruch mitten im Wort)', flat == [1, 1, 1], flat)
        keys = []
        pg.evaluate('() => %s.querySelector(".vmenu.on .vmi").focus()' % R)
        for _ in range(4): pg.keyboard.press('ArrowDown'); keys.append(pg.evaluate('() => { const b = %s.activeElement; return b ? b.firstChild.textContent : ""; }' % R))
        check('player: Pfeiltasten springen nicht auf Eingeklapptes', not any(k in FILES for k in keys) and MORE in keys, keys)
        press(MENU, MORE); time.sleep(0.4); l = names(MENU)
        check('player: nach dem Tipp alle Wege, andere Dateien mit Qualität oder Nummer', l[:5] == TOP + FILES and MORE not in l and l[-1] == 'Teilen …', seen(MENU))
        press(MENU, FILES[2]); until(lambda: got('player')); time.sleep(0.8)
        check('player: Tipp auf „andere Datei 4“ lädt genau diese Datei', set(got('player')) == {'vier.mp4'}, got('player'))
    if 'englisch' in part:
        sw.evaluate('() => chrome.storage.local.set({ "gm:settings": { language: "en" } })'); go('/p/v?k=englisch', 'englisch'); it = sheet(); l = [x for x, _ in it]
        check('englisch: gleiche Aufteilung', l == ['Download with the helper', 'Download in the browser', 'More options …', 'Close'], it)
        press(SHEET, 'More options …'); time.sleep(0.4); it = seen(SHEET)
        check('englisch: andere Dateien und Wege übersetzt', [x for x, _ in it][2:5] == ['Download with the helper · 720p', 'Download with the helper · 480p', 'Download with the helper · other file 4'] and 'quality per file name' in it[3][1]
              and not re.search('[äöüß]|Datei|Seite', ' '.join(a + b for a, b in it)), it)
    check('keine Seitenfehler', not errs, errs); ctx.close()
helper.stop(); done()
