# Downloads über die Helfer-App je Seitenform: Was bieten ⬇ am Video und ⬇ im Player an, und kommt die Datei wirklich an?
# Echter Helfer-Kern, echte Kopplung, lokaler Medienserver. Teile einzeln startbar (parallel im eigenen Netz):
#   test_download_forms.py            alle    ·   test_download_forms.py mp4 | sonder | strom
import http.server, threading, time, urllib.parse, sys, json, re, os
from common import *
HLSDIR = os.path.join(WEB, 'hls'); MP4 = open(WEB + '/clip.mp4', 'rb').read(); WEBM = open(WEB + '/clip.webm', 'rb').read()
HITS = []
V = '<video id=v muted autoplay playsinline loop style="width:100%%;display:block" %s>%s</video>'
def hlsjs(src, extra=''): return V % ('', '') + '<script src="/hls.min.js"></script><script>const v=document.getElementById("v");const h=new Hls();h.loadSource("%s");h.attachMedia(v);h.on(Hls.Events.MANIFEST_PARSED,()=>v.play());%s</script>' % (src, extra)
PAGES = {
 'mp4': V % ('src="/f/clip.mp4?s=1"', ''),
 'mp4-ohne-endung': V % ('src="/f/get?id=77"', ''),
 'mp4-ohne-typ': V % ('src="/f/get?id=77&ct=none"', ''),
 'mp4-octet': V % ('src="/f/clip.mp4?ct=application/octet-stream"', ''),
 'mp4-umleitung': V % ('src="/f/redir?to=/f/clip.mp4"', ''),
 'mp4-source': V % ('', '<source src="/f/clip.mp4?q=hd" type="video/mp4" size="720"><source src="/f/clip.mp4?q=sd" type="video/mp4" size="360">'),
 'mp4-chunked': V % ('src="/f/clip.mp4?nolen=1"', ''),
 'mp4-ohne-etag': V % ('src="/f/clip.mp4?noetag=1"', ''),
 'mp4-referer': V % ('src="/f/clip.mp4?ref=1"', ''),
 'mp4-hinter-klick': '<div id=box style="width:100%%;height:200px"></div><script>setTimeout(()=>{box.innerHTML=%s;},600)</script>' % json.dumps(V % ('src="/f/clip.mp4?late=1"', '')),
 'mp4-blob-ganz': V % ('', '') + '<script>fetch("/f/clip.mp4?blob=1").then(r=>r.blob()).then(b=>{const v=document.getElementById("v");v.src=URL.createObjectURL(b);v.play()})</script>',
 'webm': V % ('src="/f/clip.webm"', ''),
 'hls': hlsjs('/h/master.m3u8?t=1'),
 'hls-medienliste': hlsjs('/h/index.m3u8?t=1'),
 'hls-ohne-endung': hlsjs('/h/play?id=5'),
 'hls-spaet-gebunden': V % ('', '') + '<script type=module>const t=await (await fetch("/hls.min.js")).text();const m={exports:{}};new Function("module","exports","define",t)(m,m.exports,undefined);const H=m.exports.default||m.exports;const v=document.getElementById("v");const h=new H();h.loadSource("/h/master.m3u8?mod=1");h.attachMedia(v);h.on(H.Events.MANIFEST_PARSED,()=>v.play());</script>',
 'zwei-mp4': V % ('src="/f/clip.mp4?a=1"', '') + '<video id=w muted playsinline src="/f/clip.mp4?b=2" style="width:60%%"></video>',
 'rahmen-mp4': '<iframe src="/p/mp4" style="width:100%%;height:300px" allow="autoplay"></iframe>',
 'rahmen-hls': '<iframe src="/p/hls" style="width:100%%;height:300px" allow="autoplay"></iframe>',
}
class M(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def out(self, code, body, ctype, hd={}):
        self.send_response(code)
        if ctype: self.send_header('Content-Type', ctype)
        for k, x in hd.items(): self.send_header(k, x)
        self.send_header('Content-Length', str(len(body))); self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); br = bool(self.headers.get('Sec-Fetch-Mode'))
        HITS.append((br, self.path, self.headers.get('Range', ''), self.headers.get('Referer', '')))
        if u.path.startswith('/p/'):
            return self.out(200, ('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Seite</title><body style="margin:0">' + PAGES[u.path[3:]].replace('%%', '%')).encode(), 'text/html; charset=utf-8')
        if u.path == '/hls.min.js': return self.out(200, open(WEB + '/hls.min.js', 'rb').read(), 'text/javascript')
        if u.path == '/f/redir': return self.out(302, b'', None, {'Location': q['to']})
        if u.path.startswith('/h/'):
            n = u.path[3:]
            if n == 'play': n = 'master.m3u8'
            b = open(os.path.join(HLSDIR, n), 'rb').read()
            if n == 'master.m3u8': b = re.sub(rb',CODECS="[^"]*"', b'', b)   # (Testdaten sind VP9; die Angabe würde der Helfer vor dem Laden ablehnen)
            if n == 'master.m3u8' and u.path == '/h/play': b = b.replace(b'index.m3u8', b'/h/index.m3u8')
            return self.out(200, b, 'application/vnd.apple.mpegurl' if n.endswith('m3u8') else 'video/mp4', {'Access-Control-Allow-Origin': '*', 'ETag': '"x%d"' % len(b)})
        if u.path.startswith('/f/'):
            b, ct = (WEBM, 'video/webm') if u.path.endswith('.webm') else (MP4, 'video/mp4')
            if 'ct' in q: ct = None if q['ct'] == 'none' else q['ct']
            if q.get('ref') and '127.0.0.1:8791' not in self.headers.get('Referer', ''): return self.out(403, b'nein', 'text/plain')
            hd = {'Accept-Ranges': 'bytes'}
            if not q.get('noetag'): hd['ETag'] = '"y%d"' % len(b)
            if q.get('nolen'):
                self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Transfer-Encoding', 'chunked'); self.end_headers()
                try:
                    for i in range(0, len(b), 65536): c = b[i:i + 65536]; self.wfile.write(b'%x\r\n' % len(c) + c + b'\r\n')
                    self.wfile.write(b'0\r\n\r\n')
                except Exception: pass
                return
            m = re.match(r'^bytes=(\d+)-(\d*)$', self.headers.get('Range', ''))
            if m:
                a = int(m.group(1)); z = int(m.group(2)) if m.group(2) else len(b) - 1; z = min(z, len(b) - 1)
                return self.out(206, b[a:z + 1], ct, dict(hd, **{'Content-Range': 'bytes %d-%d/%d' % (a, z, len(b))}))
            return self.out(200, b, ct, hd)
        self.out(404, b'', None)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), M); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
DLB = "button[aria-label='Video speichern']"
def menu(pg, secs=6):
    end = time.time() + secs
    while time.time() < end:
        it = pg.evaluate('() => Array.from(%s.querySelectorAll(".dlm .dli")).map(b => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")])' % R)
        if it: return it
        time.sleep(0.15)
    return []
pick = lambda pg, l: pg.evaluate('(l) => { const b = Array.from(%s.querySelectorAll(".dlm .dli")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === l); if (b) b.click(); return !!b; }' % R, l)

# Zeile unter dem Knopf. „laut Seite, nicht geprüft“ stünde nur ohne Beleg am laufenden Video dabei
MP4_TEXT, HLS = 'mit der Helfer-App', 'mit der Helfer-App · Qualität wählbar'
FILES = {  # Seite: (Teil, erwarteter Zusatztext am Knopf, im Player prüfen)
 'mp4': ('mp4', MP4_TEXT), 'mp4-ohne-endung': ('mp4', MP4_TEXT), 'mp4-ohne-typ': ('mp4', MP4_TEXT), 'mp4-octet': ('mp4', MP4_TEXT), 'mp4-umleitung': ('mp4', MP4_TEXT), 'mp4-source': ('mp4', MP4_TEXT),
 'mp4-ohne-etag': ('sonder', MP4_TEXT), 'mp4-referer': ('sonder', MP4_TEXT), 'mp4-hinter-klick': ('sonder', MP4_TEXT), 'zwei-mp4': ('sonder', MP4_TEXT),
 'webm': ('sonder', None), 'mp4-blob-ganz': ('sonder', None),
 'hls': ('strom', HLS), 'hls-medienliste': ('strom', HLS), 'hls-ohne-endung': ('strom', HLS), 'hls-spaet-gebunden': ('strom', HLS), 'rahmen-mp4': ('strom', MP4_TEXT), 'rahmen-hls': ('strom', HLS),
}
helper = ChannelHelper(); helper.cmd('downloads 8791'); helper.cmd('hls on')
part = sys.argv[1:] or ['mp4', 'sonder', 'strom']
files = lambda: len(helper.cmd('dl-files').split(' ')) - 1
with sync_playwright() as p:
    ctx, sw, udir = launch(p); pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    check('Helfer gekoppelt', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    for name, (grp, want) in FILES.items():
        if grp not in part: continue
        try:
            pg.goto('http://127.0.0.1:8791/p/' + name); fr = pg
            if name.startswith('rahmen'): pg.wait_for_timeout(700); fr = pg.frames[-1]
            fr.wait_for_function('() => { const v = document.getElementById("v"); return v && v.currentTime > 0.6; }', timeout=12000)
            fr.evaluate('() => { document.getElementById("v").muted = false; }'); n0 = files()
            pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot && h.shadowRoot.querySelector("%s"); }' % DLB, timeout=12000)
            pg.evaluate('() => %s.querySelector("%s").click()' % (R, DLB))
            it = menu(pg); lab = next((l for l, _ in it if 'Helper herunterladen' in l), '')
            if want is None:
                check(name + ': kein Angebot, Grund genannt', it and not lab and (name != 'webm' or it[0][0].startswith('Format nicht unterstützt')), it)
            else:
                check(name + ': ⬇ am Video bietet die Helfer-App an', lab and dict(it)[lab] == want, it)
                if lab:
                    pick(pg, lab)
                    if want == HLS:
                        for _ in range(60):
                            if pg.evaluate('() => { const h = %s.querySelector(".dlm .dlh"); return h ? h.textContent : ""; }' % R).startswith('Stream'): break
                            time.sleep(0.1)
                        pg.evaluate('() => { const b = %s.querySelector(".dlm .dli:not(.info):not(.dlx)"); if (b) b.click(); }' % R)
                    t1 = time.time()
                    while time.time() - t1 < 12 and files() <= n0: time.sleep(0.1)
                    check(name + ': Datei vollständig bei der Helfer-App', files() == n0 + 1, helper.cmd('dl-journal').split('|')[-1][:160])
            pg.evaluate('() => { const b = %s.querySelector(".dlm .dlx"); if (b) b.click(); }' % R)
            if name.startswith('rahmen'): continue
            pg.evaluate('() => %s.querySelector("button[aria-label=\'Im Videoplayer öffnen\']").click()' % R)
            pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.readyState >= 2; }' % R, timeout=12000)
            got = []
            for _ in range(30):   # (Fähigkeit und Zuordnung melden sich gleich nach dem Öffnen)
                pg.evaluate('() => { const l = %s.querySelector(".vmlist"); if (l && l.children.length) return; const b = %s.querySelector(".vp button[aria-label^=Herunterladen]"); if (b) b.click(); }' % (R, R)); pg.wait_for_timeout(200)
                got = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmlist .vmi")).map(b => (b.getAttribute("aria-label") || b.textContent).slice(0, 160))' % R)
                if any('Helper herunterladen' in x for x in got) or (want is None and _ > 6): break
            off = any('Helper herunterladen' in x for x in got)
            check(name + (': ⬇ im Player ebenso' if want else ': ⬇ im Player nennt ebenfalls den Grund'), off if want else (got and not off and got[0].startswith('Helfer-App: ')), got)
        except Exception as e: check(name + ': Ablauf', False, str(e).split('\n')[0])
    ctx.close()
helper.stop(); done()
