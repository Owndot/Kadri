# Der Server weist die Helfer-App ab, gibt dem Browser dieselbe Datei aber ohne Anmeldung (Praxisfall HTTP 403): Kadri speichert
# sie dann selbst im Browser – anonym, in Stücken, vollständig oder gar nicht, ohne Rückfrage nach Cookies.
# Echter Helfer-Kern, echte Kopplung, lokaler Medienserver.   test_browser_save_ext.py [abweisung] [netz] [fehler] [bedienung]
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
        if who == 'helfer' and 'offen' not in q: return self.out(403, b'nein')
        if 'login' in q and 'sess=' not in h.get('Cookie', ''): return self.out(403, b'login')
        if 'umleitung' in q and 'ziel' not in q: return self.out(302, b'', hd={'Location': self.path + '&ziel=1'})
        b = WEBM if '.webm' in u.path else BIG; ct = 'video/webm' if '.webm' in u.path else 'video/mp4'; tag = '"a1"'
        big = who == 'kadri' and m and int(m.group(1)) >= 512 << 10   # (erst nach dem ersten Stück)
        if who == 'kadri':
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
HELP, SAVE = 'Mit Helper herunterladen', 'Im Browser speichern'
TOASTS = '() => { const h = document.querySelector("[data-kadri-test]"), t = h && h.shadowRoot && h.shadowRoot.querySelector(".toast"); return t ? t.textContent : ""; }'
ITEMS = '() => Array.from(%s.querySelectorAll(".dlm .dli")).map(b => [b.firstChild.textContent, b.querySelector("small") ? b.querySelector("small").textContent : ""])' % R
pick_ = lambda pg, l: pg.evaluate('(l) => { const b = Array.from(%s.querySelectorAll(".dlm .dli")).find(b => b.firstChild.textContent === l); if (b) b.click(); return !!b; }' % R, l)
hits = lambda who, path='': [x for x in list(HITS) if x['who'] == who and path in x['path']]
part = sys.argv[1:] or ['abweisung', 'netz', 'fehler', 'bedienung']
helper = ChannelHelper(); helper.cmd('downloads 8791')
with sync_playwright() as p:
    ctx, sw, udir = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN, OWN))]); pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    check('Helfer gekoppelt', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    dialogs, files = [], []
    pg.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss())); pg.on('download', lambda d: files.append(d))
    def go(name, q):
        del HITS[:], dialogs[:], files[:]; COUNT.clear()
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
            t = pg.evaluate(TOASTS)
            if t and (not seen or seen[-1] != t): seen.append(t)
            if until(seen): break
            pg.wait_for_timeout(60)
        return seen
    fin = lambda s: any('Gespeichert in den Downloads' in x or 'fehlgeschlagen:' in x or 'abgebrochen' in x for x in s)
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
        for name, q, src in [c for g, c in [('abweisung', ('Helfer-App abgewiesen', 'x=1', BIG)), ('abweisung', ('… Medienserver derselben Seite (Cookies vorhanden)', 'eigen=1', BIG)), ('abweisung', ('… nur mit Referer der Seite', 'ref=1', BIG)), ('abweisung', ('… nur ohne Referer', 'ohneref=1', BIG)), ('netz', ('… mit Weiterleitung', 'umleitung=1', BIG)),
                             ('netz', ('… Server ohne Teilbereiche', 'nurganz=1', BIG)), ('netz', ('… Server antwortet zwischendurch mit 503', 'wackel=1', BIG)), ('netz', ('… Verbindung reißt ab', 'abriss=1', BIG))] if g in part]:
            go('clip.mp4', q); it, ok = start(); s = watch(fin, 40); b = got()
            check(name + ': Datei bitgleich gespeichert', ok and b == src, [len(b), s[-2:], [i[0] for i in it]])
            check(name + ': Name nach dem Seitentitel, genau eine Datei', len(files) == 1 and files[0].suggested_filename == 'Mein Video.mp4', [f.suggested_filename for f in files])
            check(name + ': keine Rückfrage nach Cookies', not dialogs and len(hits('helfer')) >= 1, dialogs)
            anon(name)
            check(name + ': die Seite sieht weder Verweis noch Klick', pg.evaluate('() => seen.length') == 0, pg.evaluate('() => seen'))
    if 'abweisung' in part:
        # derselbe Server im selben Dokument: kein zweiter vergeblicher Umweg über die Helfer-App
        go('clip.mp4', 'x=1'); start(); watch(fin, 40); got(); n = len(hits('helfer')); del files[:]; pg.wait_for_timeout(2600)
        start(); s = watch(fin, 40)
        check('Zweites Mal auf derselben Seite: gleich im Browser, die Helfer-App wird nicht mehr gefragt', got() == BIG and len(hits('helfer')) == n, [n, len(hits('helfer')), s[-1:]])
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
        check('Helfer-App darf: sie lädt wie bisher, Kadri ruft selbst nichts ab', len(hits('helfer')) >= 1 and not files and not [x for x in hits('kadri') if x['range'].startswith('bytes=0-524287')] and len(helper.cmd('dl-files').split(' ')) == 2, helper.cmd('dl-files'))
    if 'bedienung' in part:
        go('clip.mp4', 'x=1'); it, ok = start(SAVE); s = watch(fin, 40)
        check('Eintrag „Im Browser speichern“: lädt ohne Helfer-App', ok and got() == BIG and not hits('helfer'), [len(files), s[-1:]]); anon('Eintrag')
        go('clip.webm', 'x=1'); it, ok = start(SAVE); s = watch(fin, 40)
        check('WebM (die Helfer-App kann es nicht): im Browser gespeichert, richtige Endung', ok and got() == WEBM and files[0].suggested_filename == 'Mein Video.webm', [len(files), s[-1:], [i[0] for i in it]])
        go('clip.mp4', 'langsam=1'); start(SAVE); watch(lambda s: len(hits('kadri')) >= 3, 10); it = menu()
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
            ok = pg.evaluate('(l) => { const b = Array.from(%s.querySelectorAll(".vmlist > *")).find(b => b.textContent.startsWith(l)); if (b) b.click(); return !!b; }' % R, HELP)
            if ok: break
        s = watch(fin, 40)
        check('Aus dem Player: im Browser gespeichert, Player bleibt offen, keine Rückfrage', ok and got() == BIG and not dialogs and pg.evaluate('() => !!%s.querySelector(".vp .vv")' % R), [ok, len(files), s[-2:]])
        d = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
        check('Diagnose nennt beides: Abweisung der Helfer-App und das Speichern im Browser', 'http_403' in d and 'nicht nötig (ohne Anmeldung erreichbar)' in d and 'danach im Browser gespeichert: fertig' in d, d[-420:])
    ctx.close()
helper.stop(); done()
