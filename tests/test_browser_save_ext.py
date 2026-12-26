# Der Server weist Kadri Helper ab, gibt dem Browser dieselbe Datei aber ohne Anmeldung (Praxisfall HTTP 403): Kadri speichert
# sie dann selbst im Browser – anonym, in Stücken, vollständig oder gar nicht, ohne Rückfrage nach Cookies.
# Echter Helfer-Kern, echte Kopplung, lokaler Medienserver.   test_browser_save_ext.py [abweisung] [netz] [fehler] [bedienung] [karte] [merken] [wechsel] [formen] [ziel] [datei] [uebernahme]
import http.server, threading, time, urllib.parse, sys, re, os, struct, random
from common import *
CLIP = open(WEB + '/clip.mp4', 'rb').read(); WEBM = open(WEB + '/clip.webm', 'rb').read()
rnd = random.Random(7)
BIG = CLIP + struct.pack('>I4s', 9 * 2 ** 20 + 12345 + 8, b'free') + rnd.randbytes(9 * 2 ** 20 + 12345)   # ~9,8 MB, abspielbar
SITE, CDN, OWN = 'http://www.kadri-a.test:8791', 'http://cdn.kadri-b.test:8791', 'http://media.kadri-a.test:8791'   # Seite, fremder und eigener Medienserver
HITS, LOCK, COUNT = [], threading.Lock(), {}
class M(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def out(self, code, body, ctype='text/plain', hd={}):
        self.send_response(code); self.send_header('Content-Type', ctype)
        for k, x in hd.items(): self.send_header(k, x)
        self.send_header('Content-Length', str(len(body))); self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); h = self.headers
        dest = h.get('Sec-Fetch-Dest', ''); who = 'helfer' if not h.get('Sec-Fetch-Mode') else 'video' if dest in ('video', 'audio') else 'kadri' if dest == 'empty' else 'seite'
        if u.path.startswith('/p/'):
            f = (OWN if 'eigen' in q or 'login' in q else CDN) + '/f/%s?%s' % (u.path[3:], u.query)
            v = '<video id=v muted autoplay playsinline loop src="%s" style="width:100%%;display:block"></video>' % f
            if 'rahmen' in q: v = '<iframe src="/p/%s?%s" style="width:100%%;height:300px" allow="autoplay"></iframe>' % (u.path[3:], u.query.replace('rahmen', 'x'))
            return self.out(200, ('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Mein Video</title><body style="margin:0">' + v +
                '<script>window.seen=[];new MutationObserver(l=>l.forEach(m=>m.addedNodes.forEach(n=>{if(n.tagName==="A")seen.push(n.href)}))).observe(document,{childList:true,subtree:true});'
                'document.addEventListener("click",e=>{if(e.target.tagName==="A")seen.push("klick "+e.target.href)},true)</script>').encode(), 'text/html', {'Set-Cookie': 'sess=GEHEIM; Path=/; Domain=kadri-a.test'})
        if not u.path.startswith('/f/'): return self.out(404, b'')
        rng = h.get('Range', ''); m = re.match(r'^bytes=(\d+)-(\d*)$', rng)
        with LOCK:
            HITS.append(dict(who=who, path=self.path, range=rng, cookie=h.get('Cookie', ''), auth=h.get('Authorization', ''), ref=h.get('Referer', ''), ua=h.get('User-Agent', '')))
            c = COUNT.setdefault((self.path, who), [0]); c[0] += 1; n = c[0]
        frei = 'offen' in q or 'zielfrei' in q and 'ziel' in q or 'nurbereich' in q and m or 'nureigen' in q and not h.get('User-Agent', '').startswith('Mozilla/')
        if who == 'helfer' and not frei: return self.out(403, b'nein')
        if 'login' in q and 'sess=' not in h.get('Cookie', ''): return self.out(403, b'login')
        if who == 'seite' and 'dokument' in q:   # antwortet nur beim Aufruf als Seite anders
            if q['dokument'] == '403': return self.out(403, b'<title>Verboten</title>nein', 'text/html')
            return self.out(302, b'', hd={'Location': SITE + '/p/anderswo'})
        if 'umleitung' in q and 'ziel' not in q: return self.out(302, b'', hd={'Location': self.path + '&ziel=1'})
        b = WEBM if '.webm' in u.path else BIG; ct = 'video/webm' if '.webm' in u.path else 'video/mp4'; tag = '"a1"'
        big = who == 'kadri' and m and int(m.group(1)) >= 512 << 10   # (erst nach dem ersten Stück)
        if who == 'kadri':
            if 'zu' in q: return self.out(403, b'zu')
            if 'ref' in q and SITE not in h.get('Referer', ''): return self.out(403, b'ref')
            if 'ohneref' in q and h.get('Referer'): return self.out(403, b'ref')
            if 'html' in q and m: return self.out(206, b'<html>Fehler</html>' * 40, 'video/mp4', {'Content-Range': 'bytes 0-759/760'})
            if 'kopf' in q: b = CLIP[:struct.unpack('>I', CLIP[:4])[0]]
            if 'tausch' in q and big: tag = '"b2"'
            if 'weg' in q and big: return self.out(410, b'weg')
            if 'wackel' in q and big and n % 3 == 0: return self.out(503, b'')
            if 'abriss' in q and big and n % 3 == 0:
                self.close_connection = True; self.connection.shutdown(2); return
            if 'falsch' in q and big:
                a = int(m.group(1)); return self.out(206, b[a:a + 100000], ct, {'Content-Range': 'bytes %d-%d/%d' % (a + 1, a + 100000, len(b)), 'ETag': tag})
            if 'langsam' in q and big: time.sleep(1.2)
        if 'nurganz' in q and who == 'kadri' or not m: return self.out(200, b, ct, {'ETag': tag})
        a = int(m.group(1)); z = min(int(m.group(2)) if m.group(2) else len(b) - 1, len(b) - 1)
        if a >= len(b): return self.out(416, b'')
        self.out(206, b[a:z + 1], ct, {'Content-Range': 'bytes %d-%d/%d' % (a, z, len(b)), 'ETag': tag, 'Accept-Ranges': 'bytes'})
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), M); srv.daemon_threads = True; srv.handle_error = lambda *a: None; threading.Thread(target=srv.serve_forever, daemon=True).start()
DLB = "button[aria-label='Video speichern']"
HELP, SAVE = 'Mit Kadri Helper herunterladen', 'Im Browser herunterladen'
# Karte „Video wird im Browser gespeichert“ (Text und Zustand), sonst der letzte Hinweis
CARD = '() => { const h = document.querySelector("[data-kadri-test]"), c = h && h.shadowRoot && h.shadowRoot.querySelector(".bsc"); return c && c.classList.contains("on") && c.getBoundingClientRect().height > 40 ? c.innerText.replace(/\\n+/g, " | ") : ""; }'
TOASTS = '() => { const h = document.querySelector("[data-kadri-test]"), t = h && h.shadowRoot && h.shadowRoot.querySelector(".toast"); return (%s)() || (t ? t.textContent : ""); }' % CARD
ITEMS = '() => Array.from(%s.querySelectorAll(".dlm .dli")).map(b => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")])' % R
PNAMES = '() => Array.from(%s.querySelectorAll(".vmlist .vmi")).map(b => b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent)' % R   # Download-Blatt im Player
ppick = lambda pg, l: pg.evaluate('(l) => { const b = Array.from(%s.querySelectorAll(".vmlist .vmi")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === l); if (b) b.click(); return !!b; }' % R, l)
pick_ = lambda pg, l: pg.evaluate('(l) => { const b = Array.from(%s.querySelectorAll(".dlm .dli")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === l); if (b) b.click(); return !!b; }' % R, l)
hits = lambda who, path='': [x for x in list(HITS) if x['who'] == who and path in x['path']]
part = sys.argv[1:] or ['abweisung', 'netz', 'fehler', 'bedienung', 'karte', 'merken', 'wechsel', 'formen', 'ziel', 'datei', 'uebernahme']
helper = ChannelHelper(); helper.cmd('downloads 8791'); helper.cmd('hls on')   # wie die echte App (nimmt Seitenherkunft und Browser-Kennung an)
with sync_playwright() as p:
    ctx, sw, udir = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN, OWN))]); pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    check('Helfer gekoppelt', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    dialogs, files = [], []
    leave = []
    pg.on('dialog', lambda d: ((leave if d.type == 'beforeunload' else dialogs).append(d.message or d.type), d.dismiss())); pg.on('download', lambda d: files.append(d))
    def go(name, q):
        del HITS[:], dialogs[:], files[:]; COUNT.clear()
        if 'merk' not in q: sw.evaluate('() => chrome.storage.local.remove("gm:saveSites")')   # jeder Fall mit unbekanntem Server
        pg.goto(SITE + '/p/%s?%s' % (name, q)); fr = pg
        if 'rahmen' in q: pg.wait_for_timeout(700); fr = pg.frames[-1]
        fr.wait_for_function('() => { const v = document.getElementById("v"); return v && v.currentTime > 0.4; }', timeout=15000)
        fr.evaluate('() => { document.getElementById("v").muted = false; }')
    def menu():
        pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot && h.shadowRoot.querySelector("%s"); }' % DLB, timeout=12000)
        pg.evaluate('() => %s.querySelector("%s").click()' % (R, DLB)); end = time.time() + 8
        while time.time() < end:
            it = pg.evaluate(ITEMS)
            if it: return it
            pg.wait_for_timeout(100)
        return []
    def watch(until, secs=25):
        end = time.time() + secs; seen = []
        while time.time() < end:
            try: t = pg.evaluate(TOASTS)
            except Exception: t = None   # Seite wechselt gerade (Rückkehr nach einem abgelehnten Browser-Download)
            if t and (not seen or seen[-1] != t): seen.append(t)
            if until(seen): break
            pg.wait_for_timeout(60)
        return seen
    fin = lambda s: any('Der Browser lädt die Datei' in x or 'Gespeichert in den Downloads' in x or 'Video gespeichert' in x or 'Speichern im Browser fehlgeschlagen' in x or 'abgebrochen' in x for x in s)
    shut = lambda: pg.evaluate('() => { const b = %s.querySelector(".dlm .dlx"); if (b) b.click(); }' % R)
    def start(label=HELP):
        it = menu(); ok = pick_(pg, label); return it, ok
    def got():
        for _ in range(40):
            if files: break
            pg.wait_for_timeout(100)
        return open(files[0].path(), 'rb').read() if files else b''
    def anon(name):   # was Kadri selbst abruft: nie Cookies oder Anmeldung
        k = hits('kadri'); size = [int(b) - int(a) + 1 for a, b in (re.match(r'bytes=(\d+)-(\d+)', x['range']).groups() for x in k if x['range'])]
        check(name + ': kein Abruf mit Cookies oder Anmeldung, Stücke höchstens 2 MiB', k and not any(x['cookie'] or x['auth'] for x in k) and all(s <= 2 << 20 for s in size), [len(k), max(size or [0])])

    if 'abweisung' in part or 'netz' in part:
        for name, q, src in [c for g, c in [('abweisung', ('Kadri Helper abgewiesen', 'x=1', BIG)), ('abweisung', ('… Medienserver derselben Seite (Cookies vorhanden)', 'eigen=1', BIG)), ('abweisung', ('… nur mit Referer der Seite', 'ref=1', BIG)), ('abweisung', ('… nur ohne Referer', 'ohneref=1', BIG)), ('netz', ('… mit Weiterleitung', 'umleitung=1', BIG)),
                             ('netz', ('… Server ohne Teilbereiche', 'nurganz=1', BIG)), ('netz', ('… Server antwortet zwischendurch mit 503', 'wackel=1', BIG)), ('netz', ('… Verbindung reißt ab', 'abriss=1', BIG))] if g in part]:
            go('clip.mp4', q); it, ok = start(); s = watch(fin, 40); b = got()
            check(name + ': Datei bitgleich gespeichert', ok and b == src, [len(b), s[-2:], [i[0] for i in it]])
            check(name + ': Name nach dem Seitentitel, genau eine Datei', len(files) == 1 and files[0].suggested_filename == 'Mein Video.mp4', [f.suggested_filename for f in files])
            check(name + ': keine Rückfrage nach Cookies', not dialogs and len(hits('helfer')) >= 1, dialogs)
            anon(name)
            check(name + ': die Seite sieht weder Verweis noch Klick', pg.evaluate('() => seen.length') == 0, pg.evaluate('() => seen'))
    if 'abweisung' in part:
        # derselbe Server im selben Dokument: kein zweiter vergeblicher Umweg über Kadri Helper
        go('clip.mp4', 'x=1'); start(); watch(fin, 40); got(); n = len(hits('helfer')); del files[:]; pg.wait_for_timeout(2600)
        start(SAVE); s = watch(fin, 40)
        check('Zweites Mal auf derselben Seite: gleich im Browser, Kadri Helper wird nicht mehr gefragt', got() == BIG and len(hits('helfer')) == n, [n, len(hits('helfer')), s[-1:]])
        go('clip.mp4', 'rahmen=1'); start(); s = watch(fin, 40)
        check('Video in einem eingebetteten Fenster: ebenso gespeichert, Hinweis im Hauptfenster', got() == BIG and any('Gespeichert' in x for x in s), s)
    if 'fehler' in part:
        for name, q, why in [('Datei ändert sich unterwegs', 'tausch=1', 'geändert'), ('Datei verschwindet', 'weg=1', 'HTTP 410'), ('Server liefert falsche Teile', 'falsch=1', 'falsche Teile'),
                             ('Fehlerseite statt Video', 'html=1', 'keine Videodatei'), ('nur der Dateikopf', 'kopf=1', 'keine vollständige Videodatei')]:
            go('clip.mp4', q); start(); s = watch(fin, 30); pg.wait_for_timeout(500)
            check(name + ': keine Datei, ehrlicher Grund', not files and any('fehlgeschlagen' in x and why in x for x in s), [len(files), s[-2:]])
            anon(name)
        go('clip.mp4', 'login=1'); start(); s = watch(lambda s: bool(dialogs), 20); pg.wait_for_timeout(1500)
        check('Anmeldung nötig: nichts wird gespeichert, Cookies nur nach ausdrücklicher Bestätigung (hier abgelehnt)', len(dialogs) == 1 and not files and not any(x['cookie'] for x in hits('kadri')), [dialogs, len(files)])
        n = len(files); go('clip.mp4', 'offen=1'); start(); pg.wait_for_timeout(5000)
        check('Kadri Helper darf: sie lädt wie bisher, Kadri ruft selbst nichts ab', len(hits('helfer')) >= 1 and not files and not [x for x in hits('kadri') if x['range'].startswith('bytes=0-524287')] and len(helper.cmd('dl-files').split(' ')) == 2, helper.cmd('dl-files'))
    if 'bedienung' in part:
        go('clip.mp4', 'x=1'); it, ok = start(SAVE); s = watch(fin, 40)
        check('Eintrag „Im Browser“: lädt ohne Kadri Helper', ok and got() == BIG and not hits('helfer'), [len(files), s[-1:]]); anon('Eintrag')
        go('clip.webm', 'x=1'); it, ok = start(SAVE); s = watch(fin, 40)
        check('WebM (Kadri Helper kann es nicht): im Browser gespeichert, richtige Endung', ok and got() == WEBM and files[0].suggested_filename == 'Mein Video.webm', [len(files), s[-1:], [i[0] for i in it]])
        go('clip.mp4', 'langsam=1'); start(); watch(lambda s: any('%' in x for x in s), 15); it = menu()
        check('Während des Speicherns: Stand und Abbruch im Menü', it and it[0][0] == 'Wird im Browser gespeichert' and '%' in it[0][1] and any(i[0] == 'Speichern abbrechen' for i in it) and not any(i[0] == SAVE for i in it), it)
        pick_(pg, 'Speichern abbrechen'); s = watch(fin, 8); pg.wait_for_timeout(1500); n = len(hits('kadri')); pg.wait_for_timeout(2500)
        check('Abgebrochen: keine Datei, keine weiteren Abrufe', not files and len(hits('kadri')) == n and any('abgebrochen' in x for x in s), [len(files), n, len(hits('kadri')), s])
        # aus dem Player: gleicher Weg, Player bleibt bedienbar
        go('clip.mp4', 'x=1')
        pg.evaluate('() => %s.querySelector("button[aria-label=\'Im Videoplayer öffnen\']").click()' % R)
        pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.readyState >= 2; }' % R, timeout=15000)
        ok = False
        for _ in range(40):
            pg.evaluate('() => { const l = %s.querySelector(".vmlist"); if (l && l.children.length) return; const b = %s.querySelector(".vp button[aria-label^=Herunterladen]"); if (b) b.click(); }' % (R, R)); pg.wait_for_timeout(200)
            ok = ppick(pg, HELP)
            if ok: break
        s = watch(fin, 40)
        check('Aus dem Player: im Browser gespeichert, Player bleibt offen, keine Rückfrage', ok and got() == BIG and not dialogs and pg.evaluate('() => !!%s.querySelector(".vp .vv")' % R), [ok, len(files), s[-2:]])
        d = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
        check('Diagnose nennt beides: Abweisung von Kadri Helper und das Speichern im Browser', 'http_403' in d and 'nicht nötig (ohne Anmeldung erreichbar)' in d and 'danach im Browser gespeichert: fertig' in d, d[-420:])
    card = lambda: pg.evaluate(CARD)
    press = lambda sel: pg.evaluate('(s) => { const b = %s.querySelector(".bsc " + s); if (b && b.offsetParent !== null) b.click(); return !!b; }' % R, sel)
    def until(f, secs=15):
        end = time.time() + secs
        while time.time() < end:
            x = f()
            if x: return x
            pg.wait_for_timeout(60)
        return None
    book = lambda: sw.evaluate('() => chrome.storage.local.get("gm:saveSites").then((x) => x["gm:saveSites"] || null)')
    if 'karte' in part:
        def refused():   # als gescheitert gelistete Aufträge im Erweiterungsmenü (Teile davor hinterlassen eigene)
            po = ctx.new_page(); po.goto('chrome-extension://%s/popup.html' % sw.url.split('/')[2]); po.wait_for_timeout(900)
            n = po.evaluate('() => document.getElementById("app").innerText').count('Fehlgeschlagen: Server lässt Kadri Helper nicht zu'); po.close(); pg.bring_to_front(); return n
        fails0 = refused()
        go('clip.mp4', 'langsam=1'); start(); first = until(card) or ''; seen = [first]; gap = 0; end = time.time() + 40
        while time.time() < end and 'Video gespeichert' not in seen[-1]:
            t = card(); gap += not t
            if t and t != seen[-1]: seen.append(t)
            pg.wait_for_timeout(50)
        pct = [int(m.group(1)) for m in (re.search(r'(\d+) %', x) for x in seen) if m]
        check('Karte steht ohne Lücke von der Abweisung bis zum Ergebnis, Prozent steigen', 'Video wird im Browser gespeichert' in first and not gap and 'Video gespeichert' in seen[-1] and pct == sorted(pct) and len(set(pct)) >= 3, [gap, pct, seen[-1]])
        check('Karte erklärt die Meldung von Kadri Helper, nennt MB und danach Name und Ort', 'Fehlermeldung der App kannst du ignorieren' in first and any(' MB' in x for x in seen) and 'Mein Video.mp4' in seen[-1] and 'Downloads des Browsers' in seen[-1], [first, seen[-1]])
        rgb = pg.evaluate('() => { const s = getComputedStyle(%s.querySelector(".bsc")); return [s.backgroundColor, s.color]; }' % R)
        check('Karte ist auf weißer Seite lesbar (fester dunkler Grund, weiße Schrift)', '30, 32, 42, 0.96' in rgb[0] and rgb[1] == 'rgb(255, 255, 255)', rgb)
        press('.bsx'); check('Karte lässt sich schließen', until(lambda: not card(), 3))
        go('clip.mp4', 'langsam=1'); start(); until(lambda: '%' in card()); pg.mouse.click(200, 500)
        pg.evaluate('() => { setTimeout(() => { location.href = "/p/clip.mp4?weiter=1"; }, 50); }'); until(lambda: leave, 5)
        check('Seite verlassen während des Speicherns: der Browser fragt nach, bleiben speichert weiter', len(leave) == 1 and 'weiter' not in pg.url and 'gespeichert' in card(), [leave, pg.url])
        press('.bsb'); s = watch(fin, 5); pg.wait_for_timeout(1500); n = len(hits('kadri')); pg.wait_for_timeout(1500)
        check('Abbrechen in der Karte: keine Datei, keine weiteren Abrufe, Karte weg', not files and len(hits('kadri')) == n and not card(), [len(files), card(), s[-1:]])
        go('clip.mp4', 'weg=1'); start(); t = until(lambda: 'fehlgeschlagen' in card() and card()) or ''; n = len(hits('kadri'))
        press('.bsb'); again = until(lambda: len(hits('kadri')) > n, 5); pg.wait_for_timeout(600); until(lambda: 'fehlgeschlagen' in card())
        check('Fehlschlag: Karte bleibt mit Grund stehen, „Erneut versuchen“ versucht es erneut', 'HTTP 410' in t and 'keine Datei' in t and 'Erneut versuchen' in t and again, [t, n, len(hits('kadri'))])
        # Erweiterungsmenü: Stand statt Fehlermeldung, Abbrechen von dort
        go('clip.mp4', 'langsam=1'); start(); until(lambda: '%' in card())
        tab = sw.evaluate('() => chrome.tabs.query({}).then((l) => l.find((t) => /kadri-a/.test(t.url)).id)')
        po = ctx.new_page(); po.goto('chrome-extension://%s/popup.html?tab=%d' % (sw.url.split('/')[2], tab)); po.wait_for_selector('#saving .dl', timeout=5000); po.wait_for_timeout(600)
        t = po.evaluate('() => document.getElementById("app").innerText')
        # vorher: einmal gespeichert (Fehler der App erledigt), einmal abgebrochen, einmal gescheitert (beide bleiben ehrlich stehen)
        check('Erweiterungsmenü: Speichern mit Stand; nur wirklich gescheiterte Aufträge gelten als Fehler', 'Speichern im Browser' in t and 'Seite offen lassen' in t and t.count('Fehlgeschlagen: Server lässt Kadri Helper nicht zu') == fails0 + 2 and 'http' not in t, t)
        po.evaluate('() => document.querySelector("#saving button").click()'); po.wait_for_timeout(500); po.close(); pg.bring_to_front(); pg.wait_for_timeout(1500)
        check('… Abbrechen von dort wirkt', not files and not card(), [len(files), card()])
    if 'merken' in part:
        go('clip.mp4', 'x=1'); start(); watch(fin, 40); got(); b = book() or {}
        check('Gemerkt: genau ein Eintrag, weder Server noch Seite im Klartext', len(b.get('m', {})) == 1 and not re.search('kadri|test|http', str(b)), b)
        go('clip.mp4', 'merk=1'); it, ok = start(SAVE); watch(fin, 40)
        check('Nach dem Neuladen: der Knopf lädt über den Browser statt über Kadri Helper, kein vergeblicher Versuch', got() == BIG and ok and not any(i[0] == HELP for i in it) and [i[0] for i in it].count(SAVE) == 1 and not hits('helfer'), [it, len(hits('helfer'))])
        go('clip.mp4', 'merk=2&zu=1'); start(SAVE); t = until(lambda: 'fehlgeschlagen' in card() and card()) or ''
        check('Gibt der Server auch dem Browser nichts mehr: Grund, vergessen, Rückweg zur Kadri Helper', 'HTTP 403' in t and HELP in t and not (book() or {}).get('m') and not hits('helfer'), [t, book()])
        press('.bsb'); check('… der Knopf fragt wieder Kadri Helper', until(lambda: hits('helfer'), 8) is not None, len(hits('helfer'))); pg.wait_for_timeout(1500)
        old = dict(b, m={k: v - 15 * 86400000 for k, v in b['m'].items()}); sw.evaluate('(o) => chrome.storage.local.set({ "gm:saveSites": o })', old)
        go('clip.mp4', 'merk=3'); it = menu()
        check('Nach 14 Tagen: wieder zuerst Kadri Helper', any(i[0] == HELP for i in it), it)
        sw.evaluate('() => chrome.storage.local.set({ "gm:saveSites": "quatsch" })'); go('clip.mp4', 'merk=4'); it, ok = start(); watch(fin, 40)
        check('Beschädigter Merkzettel: verhält sich wie unbekannt, wird ersetzt', ok and got() == BIG and len((book() or {}).get('m', {})) == 1, [it, book()])
    APP = 'Trotzdem mit Kadri Helper versuchen'
    MORE = lambda sel: pg.evaluate('(s) => Array.from(%s.querySelectorAll(s + " .dsr .dro")).map((b) => b.querySelector("span > span").textContent)' % R, sel)   # Zeilen unter „Mehr“
    if 'formen' in part:
        # Weist der Server die App ab, versucht sie es selbst in weiteren Formen (neue Kadri Helper); erst dann speichert der Browser
        saved = lambda: helper.cmd('dl-files')
        for name, q, n in (('nur wie ein Videoplayer', 'nurbereich=1', 2), ('nur unter ihrem eigenen Namen', 'nureigen=1', 4)):
            go('clip.mp4', q); before = saved(); it, ok = start(); until(lambda: saved() != before, 20); pg.wait_for_timeout(1500); k = hits('helfer')
            check('Server lässt die App %s zu: die App lädt selbst, nichts im Browser' % name, ok and saved() != before and not files and len(k) == n and not (book() or {}).get('m'), [n, [(x['range'], x['ref'][:12], x['ua'][:7]) for x in k], len(files)])
            check('… ohne Cookies und ohne Anmeldung', not any(x['cookie'] or x['auth'] for x in k))
        go('clip.mp4', 'x=1'); start(); s = watch(fin, 40); b = book() or {}; k = hits('helfer')
        check('In jeder Form abgewiesen: vier Anfragen der App, dann von selbst im Browser', got() == BIG and len(k) == 4 and len(set((x['range'], x['ref'], x['ua']) for x in k)) == 4 and len(b.get('m', {})) == 1, [len(k), len(files), s[-1:]])
        go('clip.mp4', 'merk=1'); it = menu(); l = [i[0] for i in it]
        check('Danach: der Knopf lädt über den Browser (nur ein solcher Eintrag, mit Grund), der Versuch mit der App steht unter „Mehr“', l[0] == SAVE and 'die App lässt dieser Server nicht zu' in it[0][1] and l.count(SAVE) == 1 and HELP not in l and APP in MORE('.dlm'), [it, MORE('.dlm')])
        pick_(pg, APP); s = watch(fin, 40)
        check('„Trotzdem mit Kadri Helper versuchen“ fragt die App wirklich; abgewiesen: weiter im Browser', len(hits('helfer')) == 4 and got() == BIG, [len(hits('helfer')), len(files), s[-1:]])
        go('clip.mp4', 'merk=2&offen=1'); before = saved(); start(APP); until(lambda: saved() != before, 20); pg.wait_for_timeout(800)
        check('… lässt der Server sie jetzt zu: die App lädt, nichts im Browser', saved() != before and not files and len(hits('helfer')) == 1, [len(files), len(hits('helfer'))])
        # aus dem Player: dieselben zwei Einträge
        go('clip.mp4', 'merk=3'); pg.evaluate('() => %s.querySelector("button[aria-label=\'Im Videoplayer öffnen\']").click()' % R)
        pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.readyState >= 2; }' % R, timeout=15000)
        rows = lambda: pg.evaluate(PNAMES)
        def open_menu():
            if not rows(): pg.evaluate('() => { const b = %s.querySelector(".vp button[aria-label^=Herunterladen]"); if (b) b.click(); }' % R); pg.wait_for_timeout(250)
            return APP in rows()
        until(open_menu, 15); l = rows()
        check('Player: dasselbe Blatt', l[0] == SAVE and l.count(SAVE) == 1 and HELP not in l and APP in MORE('.vmlist'), [l, MORE('.vmlist')])
        ppick(pg, APP); s = watch(fin, 40)
        d = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
        check('… der Versuch aus dem Player läuft über die App, die Diagnose nennt alle vier Antworten', len(hits('helfer')) == 4 and got() == BIG and 'Versuche der App 403 / 403 / 403 / 403' in d, [len(hits('helfer')), d[:260]])
        # Was eine ältere App nicht bekam, darf die neue einmal versuchen
        salt = b['s']; site = 'kadri-b.test'; import hashlib
        alt = lambda z: hashlib.sha256((salt + '|' + site + z).encode()).hexdigest()[:24]
        check('Merkzettel unterscheidet alte und neue App (nur Prüfsummen)', any(alt('|a%d' % i) in b['m'] for i in (1, 2)) and alt('|a0') not in b['m'], b)
        sw.evaluate('(o) => chrome.storage.local.set({ "gm:saveSites": o })', dict(s=salt, m={alt('|a0'): int(time.time() * 1000) - 5000})); go('clip.mp4', 'merk=4'); it = menu()
        check('Von einer älteren App gemerkt: die neue darf es zuerst versuchen', it and it[0][0] == HELP and APP not in [i[0] for i in it], it)
    if 'datei' in part:
        FILE, rules = SAVE, lambda: sw.evaluate('() => chrome.declarativeNetRequest.getSessionRules().then((l) => l.filter((r) => r.id >= 1000).length)')
        for name, q in (('fremder Medienserver', 'x=1'), ('Weiterleitung auf die Endadresse', 'umleitung=1'), ('Medienserver derselben Seite (Cookies vorhanden)', 'eigen=1'), ('nur mit Referer der Seite', 'ref=1'),
                        ('nur ohne Referer', 'ohneref=1'), ('nur ohne Referer, mit Weiterleitung', 'ohneref=1&umleitung=1'), ('in einem eingebetteten Fenster', 'rahmen=1')):
            go('clip.mp4', q); url = pg.url; it, ok = start(FILE); s = watch(lambda s: any('Browser lädt die Datei' in x or 'nicht möglich' in x for x in s), 20); b = got(); k = hits('seite')
            check('Als Datei, %s: der Browser lädt sie bitgleich, Name nach dem Seitentitel' % name, ok and b == BIG and len(files) == 1 and files[0].suggested_filename == 'Mein Video.mp4', [len(b), [f.suggested_filename for f in files], s[-2:], [i[0] for i in it]])
            check('… genau ein Abruf als Datei, an die Endadresse, ohne Cookies und ohne Anmeldung', len(k) == 1 and not k[0]['cookie'] and not k[0]['auth'] and ('umleitung' not in q or 'ziel=1' in k[0]['path']) and ('ohneref' in q) == (not k[0]['ref']), k)
            check('… die Seite steht noch, das Video ist da, sie hat nichts bemerkt; keine Regel bleibt stehen', pg.url == url and pg.title() == 'Mein Video' and pg.evaluate('() => seen.length') == 0 and rules() == 0 and not hits('helfer'), [pg.url, rules()])
        t = ctx.new_page(); t.goto(CDN + '/f/clip.mp4?x=1'); t.wait_for_timeout(500)
        check('Dieselbe Adresse von Hand geöffnet: unverändert als Video, kein Download', t.evaluate('() => !!document.querySelector("video")') and len(files) == 1); t.close()
        go('clip.webm', 'x=1'); start(FILE); b = got()
        check('WebM: richtige Endung', b == WEBM and files[0].suggested_filename == 'Mein Video.webm', [f.suggested_filename for f in files])
        go('clip.mp4', 'x=1'); pg.evaluate('() => { document.title = "Käse „50 %“ / ../Test: 日本 😀\u202egpj.exe"; }'); start(FILE); b = got()
        check('Sonderzeichen im Titel: brauchbarer Name, Endung bleibt .mp4, kein Pfad', b == BIG and files[0].suggested_filename.endswith('.mp4') and 'Käse' in files[0].suggested_filename and not re.search('[/\u202e]', files[0].suggested_filename), [f.suggested_filename for f in files])
        go('clip.mp4', 'html=1'); url = pg.url; start(FILE); s = watch(lambda s: any('fehlgeschlagen' in x for x in s), 15); pg.wait_for_timeout(500)
        check('Keine Videodatei: kein Aufruf, ehrlicher Grund', not hits('seite') and not files and pg.url == url and any('keine Videodatei' in x for x in s), s)
        for name, q in (('leitet ihn weiter', 'dokument=weiter'), ('lehnt ihn ab', 'dokument=403')):
            go('clip.mp4', q); url = pg.url; start(FILE); s = watch(fin, 40); k = hits('seite'); b = got()
            check('Server %s: kein Folgeabruf, zurück auf der Seite, dort speichert Kadri die Datei von selbst' % name, b == BIG and len(files) == 1 and pg.url == url and pg.title() == 'Mein Video' and len(k) == 1 and rules() == 0 and not hits('helfer'), [pg.url, s[-2:], [x['path'] for x in k], len(files)])
            anon('Server %s' % name); go('clip.mp4', q + '&merk=1'); it, ok = start(FILE); s = watch(lambda s: bool(files), 25)
            check('… beim nächsten Mal gleich so, ohne den vergeblichen Versuch', got() == BIG and not hits('seite'), [len(files), len(hits('seite')), ok, [i[0] for i in it], s[-3:]])
    if 'uebernahme' in part:
        # aus der Karte: der Browser übernimmt das laufende Speichern
        del leave[:]
        go('clip.mp4', 'langsam=1'); start(); until(lambda: '%' in card()); press('.bsb:nth-of-type(2)'); t0 = time.time(); s = watch(lambda s: bool(files), 15); dt = round(time.time() - t0, 1); b = got(); pg.wait_for_timeout(1500); n = len(hits('kadri')); pg.wait_for_timeout(1500)
        check('Karte „Vom Browser laden lassen“: der Browser übernimmt, das Speichern in der Seite hört auf, keine Rückfrage', b == BIG and len(files) == 1 and len(hits('kadri')) == n and not card() and not dialogs and not leave, [dt, s, len(files), len(b), n, len(hits('kadri')), card(), dialogs, leave])
    if 'ziel' in part:
        saved = lambda: helper.cmd('dl-files')
        go('clip.mp4', 'umleitung=1&zielfrei=1'); before = saved(); it, ok = start(); until(lambda: saved() != before, 25); pg.wait_for_timeout(1500); k = hits('helfer')
        check('Nur die Startadresse weist die App ab: zweiter Auftrag mit der Endadresse, die App lädt selbst', ok and saved() != before and not files and 'ziel=1' in k[-1]['path'] and [('ziel=1' in x['path']) for x in k].count(True) == 1 and not card(), [[x['path'][-30:] for x in k], len(files), card()])
        check('… ohne Cookies, Kadri speichert nichts selbst', not any(x['cookie'] or x['auth'] for x in k) and not [x for x in hits('kadri') if x['range'].startswith('bytes=0-524287')])
        until(lambda: (book() or {}).get('m'), 5); b = book() or {}
        check('Gemerkt (nur Prüfsumme): künftig gleich die Endadresse', len(b.get('m', {})) == 1 and not re.search('kadri|test|http', str(b)), b)
        go('clip.mp4', 'umleitung=1&zielfrei=1&merk=1'); before = saved(); it, ok = start(); until(lambda: saved() != before, 25); k = hits('helfer')
        check('Beim nächsten Mal: ein einziger Auftrag, gleich angenommen', ok and saved() != before and len(k) == 1 and 'ziel=1' in k[0]['path'], [x['path'][-40:] for x in k])
        go('clip.mp4', 'umleitung=1&merk=2'); start(); s = watch(fin, 40); k = hits('helfer'); b = book() or {}
        check('Gemerkte Endadresse inzwischen abgewiesen: nur dieser eine Auftrag, dann speichert der Browser', got() == BIG and len(files) == 1 and len(k) in (1, 4) and all('ziel=1' in x['path'] for x in k), [len(k), len(files), s[-1:]])
        check('… gemerkt wird jetzt nur noch „abgewiesen“', len(b.get('m', {})) == 1, b)
        go('clip.mp4', 'umleitung=1'); start(); s = watch(fin, 40); k = [x['path'] for x in hits('helfer')]
        n = [sum('ziel=1' not in x for x in k), sum('ziel=1' in x for x in k)]
        check('Start- und Endadresse weisen die App ab: genau zwei Aufträge, dann speichert der Browser', got() == BIG and len(files) == 1 and n in ([1, 2], [4, 8], [1, 1], [4, 4]), [n, len(files), s[-1:]])
        # aus dem Player: Menü und Diagnose folgen dem zweiten Auftrag
        go('clip.mp4', 'umleitung=1&zielfrei=1'); pg.evaluate('() => %s.querySelector("button[aria-label=\'Im Videoplayer öffnen\']").click()' % R)
        pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.readyState >= 2; }' % R, timeout=15000)
        rows = lambda: pg.evaluate(PNAMES)
        def open_menu():
            if not rows(): pg.evaluate('() => { const b = %s.querySelector(".vp button[aria-label^=Herunterladen]"); if (b) b.click(); }' % R); pg.wait_for_timeout(250)
            return HELP in rows()
        until(open_menu, 15); l = rows(); before = saved(); ppick(pg, HELP); until(lambda: saved() != before, 25); pg.wait_for_timeout(2500)
        d = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
        check('Aus dem Player: ebenso, die Diagnose nennt den zweiten Versuch', saved() != before and not files and 'zweiter Versuch mit der Endadresse' in d and 'Zustand done' in d and SAVE in l, [d[:200], l])
    if 'wechsel' in part:
        # Tipp genau beim Weiterwischen: die neue Quelle steht erst 0,9 s später fest
        neu = 'v.src="%s/f/clip.mp4?neu=1"; v.play().then(() => { v.muted = false; })' % CDN
        swap = 'const o=document.getElementById("v"), v=document.createElement("video"); v.id="v"; v.playsInline=true; v.muted=true; v.style.cssText="width:100%;height:300px;display:block"; o.replaceWith(v); '
        clear = 'const v=document.getElementById("v"); v.removeAttribute("src"); v.load(); '
        for name, js in (('Quelle neu gesetzt', clear + 'setTimeout(() => { ' + neu + ' }, 900)'), ('Video-Element ersetzt', swap + 'setTimeout(() => { ' + neu + ' }, 900)')):
            go('clip.mp4', 'x=1'); pg.evaluate('() => { ' + js + ' }'); pg.wait_for_timeout(60); it, t0 = menu(), time.time()
            ok = pick_(pg, SAVE); watch(fin, 20)
            check(name + ' während des Tipps: das neue Video wird angeboten und gespeichert, nicht das alte', ok and got() == BIG and hits('kadri') and hits('seite') and all('neu=1' in x['path'] for x in hits('seite') + [x for x in hits('kadri') if x['range'] in ('bytes=0-524287', 'bytes=0-4095')]), [it, [x['path'] for x in hits('kadri')][:3]])
        go('clip.mp4', 'x=1'); pg.evaluate('() => { ' + clear + ' }'); pg.wait_for_timeout(60); t0 = time.time(); it = menu(); dt = time.time() - t0
        check('Kommt keine neue Quelle: nach gut 2 s ehrliche Auskunft, keine Datei angeboten', it and 'Keine speicherbare Videodatei' in it[0][0] and dt < 4 and not any(i[0] in (HELP, SAVE) for i in it), [round(dt, 2), it])
    ctx.close()
helper.stop(); done()
