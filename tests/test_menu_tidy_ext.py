# Speichern-Blatt (src/096): Bild, Titel und Angaben zum laufenden Video, EIN Knopf „Herunterladen“, darunter höchstens drei Ziele;
# „Mehr“ ist eine eigene Ansicht mit den Gruppen „Andere Dateien dieser Seite“ und „Andere Wege für dieses Video“. Geprüft wird, was
# man wirklich SIEHT (Höhe > 0), am Knopf auf der Seite, in einem eingebetteten Fenster (Blatt erscheint im Hauptfenster), im Player
# und auf Englisch; dass genau die gewählte Datei lädt; und dass „Im Browser“ den Weg nimmt, der klappt.
#   test_menu_tidy_ext.py            alle    ·   test_menu_tidy_ext.py ohne | seite | rahmen | laeuft | eine | player | englisch | weg | pixel
import http.server, threading, time, urllib.parse, sys, re, subprocess, tempfile
from common import *
MP4 = open(WEB + '/clip.mp4', 'rb').read(); HITS = []; NAV = []; CLIPS = {}
PAGE = ('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Abend am See</title><body style="margin:0">'
        '<video id=v muted autoplay playsinline loop style="width:100%;display:block">')
def video(k):   # laufende Datei + drei andere: Qualität laut title, laut Dateiname, gar keine
    if k.startswith('eine') or k.startswith('weg'): return PAGE + '<source src="/f/%s.mp4?k=%s" type="video/mp4"></video>' % (k, k)
    f = lambda n, a='': '<source src="http://127.0.0.1:8791/f/%s?k=%s" type="video/mp4"%s>' % (n, k, a)
    return (PAGE + f('eins.mp4', ' size="1080"') + f('zwei.mp4', ' title="720p HD"') + f('film_480.mp4') + f('vier.mp4', ' title="Sommer 2023"') + '</video>')
class M(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def out(self, code, body, ctype, hd={}):
        self.send_response(code); self.send_header('Content-Type', ctype)
        for k, x in hd.items(): self.send_header(k, x)
        self.send_header('Content-Length', str(len(body))); self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass
    def slow(self):   # Kadri Helper: die Datei tröpfelt, damit der laufende Auftrag zu sehen ist
        self.send_response(200); self.send_header('Content-Type', 'video/mp4'); self.send_header('ETag', '"m%d"' % len(MP4)); self.send_header('Content-Length', str(len(MP4))); self.end_headers()
        try:
            for i in range(0, len(MP4), 4000): self.wfile.write(MP4[i:i + 4000]); time.sleep(.5)
        except Exception: pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); data = CLIPS.get(q.get('k'), MP4)
        if u.path == '/p/rahmen': return self.out(200, ('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Rahmen</title><body style="margin:0"><iframe src="http://localhost:8792/p/v?k=%s" style="width:100%%;height:300px;border:0" allow="autoplay; fullscreen"></iframe>' % q.get('v', 'rahmen')).encode(), 'text/html')
        if u.path == '/p/v': return self.out(200, video(q['k']).encode(), 'text/html')
        if not u.path.startswith('/f/'): return self.out(404, b'', 'text/plain')
        if not self.headers.get('Sec-Fetch-Mode'): HITS.append((q.get('k'), u.path[3:]))
        # wegzu: gibt die Datei nur Abrufen aus einer Seite, nie dem Download-Manager (Aufruf in der Adresszeile)
        if q.get('k') == 'wegzu' and self.headers.get('Sec-Fetch-Dest') == 'document': NAV.append(1); return self.out(403, b'nein', 'text/html')
        if self.headers.get('Sec-Fetch-Dest') == 'document': NAV.append(2)
        if q.get('k') == 'einelang' and not self.headers.get('Sec-Fetch-Mode'): return self.slow()
        hd = {'Accept-Ranges': 'bytes', 'ETag': '"m%d"' % len(data)}; m = re.match(r'^bytes=(\d+)-(\d*)$', self.headers.get('Range', ''))
        if not m: return self.out(200, data, 'video/mp4', hd)
        a = int(m.group(1)); z = min(int(m.group(2)) if m.group(2) else len(data) - 1, len(data) - 1)
        self.out(206, data[a:z + 1], 'video/mp4', dict(hd, **{'Content-Range': 'bytes %d-%d/%d' % (a, z, len(data))}))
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
# nur Sichtbares, je Teil des Blatts; namen: was vorgelesen wird
LOOK = """(css) => { const h = document.querySelector("[data-kadri-test]"), d = h && h.shadowRoot && h.shadowRoot.querySelector(css + " .dls"); if (!d) return null;
  const on = (e) => e.getBoundingClientRect().height > 0, txt = (s) => Array.from(d.querySelectorAll(s)).filter(on).map(e => e.innerText.trim().replace(/\\s*\\n\\s*/g, " | "));
  const pic = d.querySelector(".dpic");
  return { mehr: d.classList.contains("m"), titel: txt(".dht b")[0] || "", fakten: txt(".dht span")[0] || "", bild: !!pic && on(pic) ? Math.round(pic.getBoundingClientRect().width / pic.getBoundingClientRect().height * 100) / 100 : 0,
    hinweise: txt(".dnote"), knopf: txt(".dgo")[0] || "", wie: txt(".dhow")[0] || "", ziele: txt(".dti"), gruppen: txt(".dgr"), zeilen: txt(".dro"), stopp: txt(".dstop"),
    namen: Array.from(d.querySelectorAll("button")).filter(on).map(b => b.getAttribute("aria-label") || b.innerText) }; }"""
SHEET, MENU = '.dlm', '.vmenu.on'
part = sys.argv[1:] or ['ohne', 'seite', 'rahmen', 'laeuft', 'eine', 'player', 'englisch', 'weg', 'pixel']
helper = ChannelHelper(); helper.cmd('downloads 8791')
got = lambda k: [f for x, f in list(HITS) if x == k]
with sync_playwright() as p:
    ctx, sw, udir = launch(p); pg = ctx.pages[0] if ctx.pages else ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    look = lambda css: pg.evaluate(LOOK, css)
    def press(css, name):   # echter Tipp auf den sichtbaren Knopf mit diesem Namen
        xy = pg.evaluate("""([css, n]) => { const b = Array.from(%s.querySelectorAll(css + " .dls button")).find(b => (b.getAttribute("aria-label") || b.innerText).startsWith(n) && b.getBoundingClientRect().height > 0);
          if (!b) return null; b.scrollIntoView({ block: "nearest" }); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }""" % R, [css, name])
        if xy: pg.touchscreen.tap(*xy)
        pg.wait_for_timeout(250); return bool(xy)
    def go(path, k):
        pg.goto('http://127.0.0.1:8791' + path); fr = until(lambda: next((f for f in pg.frames if 'k=' + k in f.url), None))
        fr.wait_for_function('() => { const v = document.getElementById("v"); return v && v.currentTime > 0.5; }', timeout=15000)
        fr.evaluate('() => { document.getElementById("v").muted = false; }'); return fr
    def sheet():
        btn = '() => { const h = document.querySelector("[data-kadri-test]"); const b = h && h.shadowRoot && h.shadowRoot.querySelector("button[aria-label=\'Video speichern\'], button[aria-label=\'Save video\']"); if (b) b.click(); return !!b; }'
        until(lambda: pg.evaluate(btn)); return until(lambda: look(SHEET)) or {}
    def player(k, stop=''):
        go('/p/v?k=' + k, k); until(lambda: pg.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); const b = h && h.shadowRoot && h.shadowRoot.querySelector("button[aria-label=\'Im Videoplayer öffnen\']"); if (b) b.click(); return !!b; }'))
        pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.readyState >= 2; }' % R, timeout=15000)
        def opened():
            if not look(MENU): pg.evaluate('() => { const b = %s.querySelector(".vp button[aria-label^=Herunterladen]"); if (b) b.click(); }' % R); pg.wait_for_timeout(300)
            x = look(MENU); return x and (stop in x['stopp'] if stop else x['wie'] == 'mit Kadri Helper') and x
        return until(opened) or look(MENU) or {}
    def first(n, x, end, title='Abend am See'):   # erste Ansicht bei vier Dateien
        check(n + ': Titel und gemessene Qualität des laufenden Videos (360p, nicht die behaupteten 1080p) mit Länge', x.get('titel') == title and re.fullmatch(r'360p · 0:\d\d', x.get('fakten', '')), x)
        check(n + ': ein Knopf „Herunterladen“ mit Kadri Helper, darunter Im Browser, Teilen, Mehr', [x.get('knopf'), x.get('wie'), x.get('ziele'), x.get('zeilen'), x.get('hinweise')] == ['Herunterladen', 'mit Kadri Helper', ['Im Browser', 'Teilen', 'Mehr'], [], []], x)
        check(n + ': … vorgelesen wird der volle Name', x.get('namen') == ['Mit Kadri Helper herunterladen', 'Im Browser herunterladen', 'Teilen …', 'Mehr'] + end, x.get('namen'))
    def second(n, x, ways):
        check(n + ': „Mehr“ zeigt zwei Gruppen, die Dateien mit Qualität oder Nummer', [x.get('mehr'), x.get('gruppen'), x.get('zeilen'), x.get('knopf'), x.get('ziele')] ==
              [True, ['Andere Dateien dieser Seite | Kann ein anderes Video sein', 'Andere Wege für dieses Video'], ['720p', '480p', 'Datei 4'] + ways, '', []], x)
    OPEN = 'In neuem Tab öffnen | nur ansehen, kein Download'
    if 'ohne' in part:
        go('/p/v?k=eineohne', 'eineohne'); x = sheet()
        check('ohne Kadri Helper: der Knopf lädt über den Browser, der Grund steht dabei', [x.get('knopf'), x.get('wie'), x.get('ziele'), x.get('namen', [''])[0]] == ['Herunterladen', 'über den Browser', ['Teilen', 'Öffnen'], 'Im Browser herunterladen']
              and len(x['hinweise']) == 1 and 'nicht gekoppelt' in x['hinweise'][0], x)
        with pg.expect_download(timeout=30000) as d: press(SHEET, 'Im Browser')
        check('ohne Kadri Helper: Datei vollständig', open(d.value.path(), 'rb').read() == MP4 and not got('eineohne'))
    check('Helfer gekoppelt', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    for name, path in (('seite', '/p/v?k=seite'), ('rahmen', '/p/rahmen')):
        if name not in part: continue
        go(path, name); x = sheet(); first(name, x, ['Schließen'], 'Rahmen' if name == 'rahmen' else 'Abend am See')
        check(name + ': Bild des Videos' + (' in seiner Form' if name == 'seite' else ' fehlt beim eingebetteten Fenster (nur Texte kommen nach oben)'), abs(x.get('bild', 0) - 1.78) < .03 if name == 'seite' else x.get('bild') == 0, x.get('bild'))
        n = pg.evaluate('() => history.length'); press(SHEET, 'Mehr'); second(name, look(SHEET) or {}, [OPEN])
        press(SHEET, 'Zurück'); y = look(SHEET) or {}
        check(name + ': der Pfeil führt zurück zur ersten Ansicht', y.get('mehr') is False and y.get('knopf') == 'Herunterladen', y)
        press(SHEET, 'Mehr'); pg.keyboard.press('Escape'); y = look(SHEET) or {}
        check(name + ': Escape führt aus „Mehr“ zurück und schließt erst dann', y.get('knopf') == 'Herunterladen' and (pg.keyboard.press('Escape'), pg.wait_for_timeout(300), look(SHEET))[2] is None, y)
        check(name + ': … nichts gestartet, kein neuer Tab', not got(name) and len(ctx.pages) == 1 and pg.evaluate('() => history.length') == n, got(name))
        sheet(); press(SHEET, 'Mehr'); press(SHEET, '480p'); until(lambda: got(name)); time.sleep(0.8)
        check(name + ': Tipp auf „480p“ lädt genau diese Datei', set(got(name)) == {'film_480.mp4'} and not look(SHEET), [got(name), look(SHEET)])
    if 'eine' in part:
        go('/p/v?k=eine', 'eine'); x = sheet()
        check('eine: nur eine Datei → „Öffnen“ statt „Mehr“', x.get('ziele') == ['Im Browser', 'Teilen', 'Öffnen'], x)
        press(SHEET, 'Mit Kadri Helper herunterladen'); until(lambda: got('eine')); time.sleep(0.8)
        check('eine: der Knopf lädt die laufende Datei in Kadri Helper', set(got('eine')) == {'eine.mp4'} and not look(SHEET), got('eine'))
        x = sheet()
        if x.get('stopp'): check('eine: läuft sie noch, steht dort „Abbrechen“ statt eines zweiten Starts', x['stopp'] == ['Abbrechen'] and not x['knopf'], x)
    if 'laeuft' in part:
        before = helper.cmd('dl-files'); go('/p/v?k=einelang', 'einelang'); sheet(); press(SHEET, 'Mit Kadri Helper herunterladen'); until(lambda: got('einelang') and pg.evaluate('() => !!%s.querySelector(".toast.on")' % R)); x = sheet()
        run = lambda x: x.get('stopp') == ['Abbrechen'] and not x.get('knopf') and x.get('ziele', [''])[0] == 'Im Browser' and len(x.get('hinweise', [])) == 1 and re.match(r'Kadri Helper: Lädt … \| \d+ % · ', x['hinweise'][0])
        check('läuft: kein Hinweis von eben schimmert hinter dem Blatt durch', not pg.evaluate('() => !!%s.querySelector(".toast.on")' % R))
        check('läuft: Stand mit Prozent und „Abbrechen“ statt eines zweiten Starts', run(x), x)
        press(SHEET, 'Schließen'); y = player('einelang', 'Abbrechen') or {}; y = until(lambda: run(look(MENU) or {}) and look(MENU)) or look(MENU)
        left = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .dnote > *")).map(e => { const r = document.createRange(); r.selectNodeContents(e); return Math.round(r.getBoundingClientRect().left); })' % R)
        check('läuft: im Player ebenso, die Prozente stehen linksbündig unter dem Text', run(y) and len(left) == 2 and left[0] == left[1], [y, left])
        press(MENU, 'Download abbrechen'); n = until(lambda: helper.cmd('dl-parts') == 'PARTS 0', 8)
        check('läuft: „Abbrechen“ beendet den Auftrag, keine neue Datei bleibt', n and helper.cmd('dl-files') == before, [before, helper.cmd('dl-parts'), helper.cmd('dl-files')])
    if 'pixel' in part:   # Seiten nennen gern die lange Kante („1440p“ für 1440×810): ungewöhnliche Größen stehen in Pixeln da, übliche wie gewohnt
        tmp = tempfile.mkdtemp()
        for k, size in (('einequer', '1440x810'), ('einehoch', '810x1440'), ('einekino', '1920x800')):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=%s:r=10:d=6' % size, '-f', 'lavfi', '-i', 'sine=d=6', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', '-movflags', '+faststart', '%s/%s.mp4' % (tmp, k)], check=True)
            CLIPS[k] = open('%s/%s.mp4' % (tmp, k), 'rb').read()
        for k, want in (('einequer', '1440 × 810'), ('einehoch', '810 × 1440'), ('einekino', '1080p')):
            go('/p/v?k=' + k, k); x = sheet(); check('pixel: Seite zeigt ' + want, x.get('fakten') == want + ' · 0:06', x.get('fakten')); press(SHEET, 'Schließen')
        go('/p/rahmen?v=einequer', 'einequer'); x = sheet(); check('pixel: eingebettetes Fenster ebenso', x.get('fakten') == '1440 × 810 · 0:06', x.get('fakten'))
        x = player('einequer'); check('pixel: im Player ebenso', x.get('fakten') == '1440 × 810 · 0:06', x.get('fakten'))
    if 'player' in part:
        x = player('player'); first('player', x, [])
        lines = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .dls button")).filter(b => b.getBoundingClientRect().height > 0).map(b => { const r = document.createRange(); r.selectNodeContents(b.querySelector("span")); return new Set(Array.from(r.getClientRects()).map(q => Math.round(q.top))).size; })' % R)
        box = pg.evaluate('() => { const d = %s.querySelector(".vmenu.on .dls"), b = d.querySelector(".dgo").getBoundingClientRect(), w = d.getBoundingClientRect(); return [Math.round(b.width / w.width * 100), Math.round(b.height), Math.round(Math.abs(b.left + b.right - w.left - w.right))]; }' % R)
        check('player: Knopf kompakt (höchstens zwei Drittel der Breite, Tippfläche 48 px hoch) und mittig', box[0] < 67 and 48 <= box[1] <= 50 and box[2] <= 2, box)
        check('player: jede Beschriftung in einer Zeile', lines == [1, 1, 1, 1], lines)
        pg.evaluate('() => %s.querySelector(".vmenu.on .dgo").focus()' % R); keys = []
        for _ in range(4): pg.keyboard.press('ArrowDown'); keys.append(pg.evaluate('() => %s.activeElement.getAttribute("aria-label")' % R))
        check('player: Pfeiltasten gehen nur über Sichtbares', keys == ['Im Browser herunterladen', 'Teilen …', 'Mehr', 'Mit Kadri Helper herunterladen'], keys)
        press(MENU, 'Mehr'); second('player', look(MENU) or {}, [OPEN, 'Mit deiner Anmeldung speichern | Player bis zum Ende offen lassen'])
        pg.wait_for_timeout(2500); check('player: „Mehr“ bleibt offen, wenn das Menü seinen Stand auffrischt', (look(MENU) or {}).get('mehr') is True, look(MENU))
        # (Android: „Zurück“ beendet zuerst das Vollbild; ohne Vollbild verlässt es den Verlaufseintrag des Players)
        pg.evaluate('() => { if (document.fullscreenElement) document.exitFullscreen(); else history.back(); }'); pg.wait_for_timeout(700); y = look(MENU) or {}
        check('player: die Zurück-Taste führt aus „Mehr“ zur ersten Ansicht, der Player bleibt', y.get('mehr') is False and y.get('knopf') == 'Herunterladen', y)
        press(MENU, 'Mehr'); press(MENU, 'Datei 4'); until(lambda: got('player')); time.sleep(0.8)
        check('player: Tipp auf „Datei 4“ lädt genau diese Datei', set(got('player')) == {'vier.mp4'}, got('player'))
    if 'weg' in part:
        for k, want in (('wegauf', 2), ('wegzu', 1)):
            NAV.clear(); go('/p/v?k=' + k, k); sheet()
            with pg.expect_download(timeout=30000) as d: press(SHEET, 'Im Browser')
            f = open(d.value.path(), 'rb').read()
            check('weg: „Im Browser“ ' + ('gibt die Datei dem Download-Manager' if want == 2 else 'lädt sie selbst weiter, wenn der Server den Download-Manager ablehnt'), f == MP4 and NAV == [want] and d.value.suggested_filename.startswith('Abend am See'), [len(f), NAV, d.value.suggested_filename])
        go('/p/v?k=wegzu', 'wegzu'); sheet()
        with pg.expect_download(timeout=30000) as d: press(SHEET, 'Im Browser')
        check('weg: … beim nächsten Mal gleich, ohne den Umweg', open(d.value.path(), 'rb').read() == MP4 and NAV == [1] and not got(k), NAV)
    if 'englisch' in part:
        sw.evaluate('() => chrome.storage.local.set({ "gm:settings": { language: "en" } })'); go('/p/v?k=englisch', 'englisch'); x = sheet()
        check('englisch: gleiche Aufteilung', [x.get('knopf'), x.get('wie'), x.get('ziele')] == ['Download', 'with Kadri Helper', ['In browser', 'Share', 'More']], x)
        press(SHEET, 'More'); y = look(SHEET) or {}
        check('englisch: „More“ übersetzt', [y.get('gruppen'), y.get('zeilen')] == [['Other files on this page | May be a different video', 'Other ways for this video'], ['720p', '480p', 'File 4', 'Open in new tab | just to watch, no download']], y)
    check('keine Seitenfehler', not errs, errs); ctx.close()
helper.stop(); done()
