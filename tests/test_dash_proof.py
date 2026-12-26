# DASH-Beleg am Videoelement (src/062) im echten Browser mit Test-Erweiterung und Desktop-Helfer: Angeboten wird nur der Stream,
# dessen Stücke wirklich in DIESEM Video ankommen. Geprüft werden fremde Videos (gleiche Länge/anderes Raster, andere Länge/
# gleiches Raster), ein zweites laufendes Video und ein Wechsel der Quelle, während die Rückfrage offen ist – jeweils ohne Abruf
# oder Auftrag beim Helfer – sowie der gute Fall über das Menü im Kadri-Player bis zur Datei.
# Medien: synthetisch (Testbild + Sinuston, VP9 + Opus in WebM), hier mit ffmpeg erzeugt. Aufruf mit Fallnamen: nur diese.
import os, re, sys, time, json, threading, http.server, urllib.parse, subprocess, tempfile
from common import *   # noqa: E402

TMP = tempfile.mkdtemp(prefix='kadri-dash-proof-')
def make(name, secs, seg):
    d = os.path.join(TMP, name); os.mkdir(d)
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=%d' % secs, '-f', 'lavfi', '-i', 'sine=f=700:sample_rate=48000:d=%d' % secs,
                    '-c:v', 'libvpx-vp9', '-b:v', '150k', '-deadline', 'realtime', '-cpu-used', '8', '-g', '25', '-keyint_min', '25', '-c:a', 'libopus', '-b:a', '48k', '-fflags', '+bitexact',
                    '-f', 'dash', '-seg_duration', str(seg), '-use_template', '1', '-use_timeline', '1', '-dash_segment_type', 'webm',
                    '-init_seg_name', 'init-$RepresentationID$.webm', '-media_seg_name', 'chunk-$RepresentationID$-$Number%05d$.webm', os.path.join(d, 'manifest.mpd')], check=True)
for a in (('b', 24, 4), ('x5', 24, 5), ('x27', 27, 4)): make(*a)
PORT = 8797
VID = 'http://127.0.0.1:%d' % PORT
HITS = []
# play: was im Video läuft (hidden = sein Manifest sieht Kadri nicht: es steckt in einer JSON-Antwort) · tease: Manifest, dessen
# Stücke die Seite daneben lädt, ohne sie einzuspielen (Vorladen/Vorschau eines anderen Videos)
CASES = {
    'gut':     {'play': 'b'},
    'raster':  {'play': 'x5', 'hidden': 1, 'tease': 'b'},
    'laenge':  {'play': 'x27', 'hidden': 1, 'tease': 'b'},
    'zweites': {'play': 'b', 'second': 1},
    'wechsel': {'play': 'b'},
}
want = [a for a in sys.argv[1:] if a in CASES] or list(CASES)
PAGE = '''<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Mein Testvideo</title></head>
<body style="margin:0;background:#000"><video id=v muted playsinline style="width:100%%;height:70vh;display:block"></video><video id=w muted loop playsinline style="width:40%%;display:none"></video>
<script src="/lib/own.js"></script><script>
document.cookie = "sess=GEHEIM; path=/";
const C = %s, v = document.getElementById("v"), w = document.getElementById("w");
const cfg = (k, hidden) => Object.assign({ video: v, vid: "0", aid: "1", mode: "main" }, hidden ? { inline: "/api/" + k + ".json" } : { mpd: "/m/" + k + "/manifest.mpd" });
(async () => {
  if (C.second) { w.style.display = "block"; w.src = "/clip.mp4"; await w.play().catch(() => {}); }
  S4A.start(cfg(C.play, C.hidden));
  if (C.tease) {
    while (!(S4A.players[0] && S4A.players[0].ready)) await new Promise((r) => setTimeout(r, 20));
    await (await fetch("/m/" + C.tease + "/manifest.mpd")).text();
    for (let i = 1; i <= 6; i++) for (const t of [0, 1]) await (await fetch("/m/" + C.tease + "/chunk-" + t + "-0000" + i + ".webm")).arrayBuffer();
  }
})();
window.__switch = () => S4A.start(cfg("x5", 1)).then(() => 1);
</script></body></html>'''
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); parts = u.path.strip('/').split('/')
        HITS.append({'path': u.path, 'browser': bool(self.headers.get('Sec-Fetch-Mode')), 'cookie': self.headers.get('Cookie') or '', 'auth': self.headers.get('Authorization') or ''})
        body, ct = None, 'application/octet-stream'
        if u.path == '/page.html': body, ct = (PAGE % json.dumps(CASES[q['m']])).encode(), 'text/html; charset=utf-8'
        elif u.path == '/lib/own.js': body, ct = open(os.path.join(WEB, 's4a', 'own.js'), 'rb').read(), 'text/javascript'
        elif u.path == '/clip.mp4': body, ct = open(os.path.join(WEB, 'clip.mp4'), 'rb').read(), 'video/mp4'
        elif parts[0] == 'api': body, ct = json.dumps({'mpd': open(os.path.join(TMP, parts[1][:-5], 'manifest.mpd'), encoding='utf-8').read(), 'base': '/m/%s/' % parts[1][:-5]}).encode(), 'application/json'
        elif parts[0] == 'm' and re.fullmatch(r'\w+', parts[1]) and re.fullmatch(r'[\w.-]+', parts[2]) and os.path.isfile(os.path.join(TMP, parts[1], parts[2])):
            body = open(os.path.join(TMP, parts[1], parts[2]), 'rb').read(); ct = 'application/dash+xml' if parts[2].endswith('.mpd') else 'video/webm'
            if parts[2].startswith('chunk-'): time.sleep(0.12)   # Laufzeit wie im echten Netz
        self.send_response(200 if body is not None else 404); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body or b'')))
        self.send_header('Cache-Control', 'no-store'); self.end_headers()
        try: self.wfile.write(body or b'')
        except OSError: pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
def wait(pred, secs=10):
    end = time.time() + secs
    while time.time() < end:
        try:
            if pred(): return True
        except Exception: pass
        time.sleep(0.15)
    return False
UI = '(() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot; })()'
def js(sel): return '() => { const r = %s; if (!r) return null; %s }' % (UI, sel)
OFFER, E2 = 'DASH-Stream mit Kadri Helper herunterladen …', 'DASH-Stream erkannt – Zuordnung zum Video nicht nachgewiesen'
SEEN = 'Passende Stücke im Netzwerk gesehen – '
helper = ChannelHelper()
check('Kanal-Helfer mit DASH-Engine (WebM)', helper.ready.startswith('READY') and helper.cmd('downloads %d' % PORT) == 'DOWNLOADS on' and helper.cmd('hls on') == 'HLS on' and helper.cmd('dash on') == 'DASH on')
with sync_playwright() as p:
    ctx, sw, udir = launch(p)
    check('Kopplung', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    journal = lambda: sw.evaluate('async () => (await chrome.storage.local.get("kadri-dl-jobs"))["kadri-dl-jobs"] || []')
    app = lambda: [x for x in HITS if not x['browser']]
    head = lambda: pg.evaluate(js('const h = r.querySelector(".dlm .dlh"); return h ? h.textContent : "";')) or ''
    rows = lambda s='.dlm .dli': [x for x in (pg.evaluate(js('return Array.from(r.querySelectorAll("%s")).map((b) => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")]);' % s)) or []) if x[0] != 'Schließen']
    def tap(t, s='.dlm .dli'): return pg.evaluate(js('const b = Array.from(r.querySelectorAll("%s")).find((x) => (x.getAttribute("aria-label") || (x.querySelector("span > span") || x.firstChild).textContent).indexOf(%s) === 0); if (b) b.click(); return !!b;' % (s, json.dumps(t))))
    def close(): pg.evaluate(js('const b = r.querySelector(".dlm .dlx"); if (b) b.click(); return true;')); time.sleep(0.3)
    def sheet():
        wait(lambda: pg.evaluate(js('return !!r.querySelector(".pill.on");')), 12); time.sleep(0.3)
        pg.evaluate(js('r.querySelector(".pill.on button[aria-label=\\"Video speichern\\"]").click(); return true;'))
        wait(lambda: head() == 'Speichern' and rows(), 15)
        return rows()
    def open_case(m, t=5):
        pg.goto(VID + '/page.html?m=' + m); pg.bring_to_front()
        ok = wait(lambda: pg.evaluate('() => document.getElementById("v").currentTime') > t, 25)
        pg.evaluate('() => { document.getElementById("v").muted = false; }'); time.sleep(0.6)
        return ok and pg.evaluate('() => { const v = document.getElementById("v"); return !v.error && /^blob:/.test(v.currentSrc) && v.videoWidth === 320; }')
    for m, sub in (('raster', SEEN + 'sie kommen aber nicht in diesem Video an'), ('laenge', SEEN + 'die Länge passt aber nicht zu diesem Video'), ('zweites', None)):
        if m not in want: continue
        n, j, f = len(app()), journal(), helper.cmd('dl-files')
        truth = open_case(m)
        if m == 'zweites': truth = truth and pg.evaluate('() => !document.getElementById("w").paused')
        teased = len({x['path'] for x in HITS if x['browser'] and '/m/b/chunk-0-' in x['path']}) >= 5
        it = sheet()
        guarded(m + ': kein Angebot, Grund genannt', OFFER not in [x[0] for x in it] and any(x[0] == E2 and (sub is None and 'Videos' in x[1] or x[1] == sub) for x in it), truth and teased, it, 'Testlage nicht hergestellt')
        check(m + ': nichts beim Helfer – kein Abruf, kein Auftrag, keine Datei', len(app()) == n and journal() == j and helper.cmd('dl-files') == f)
        close()
        if m == 'zweites':
            pg.evaluate('() => document.getElementById("w").pause()'); time.sleep(0.5)
            check('zweites: nach dem Anhalten des anderen Videos wird angeboten', OFFER in [x[0] for x in sheet()], rows()); close()
    if 'wechsel' in want:
        truth = open_case('wechsel'); it = sheet()
        check('wechsel: Ausgangslage – Angebot vorhanden', truth and OFFER in [x[0] for x in it], it)
        tap(OFFER); wait(lambda: head() == 'Qualität wählen', 15)
        opts = rows(); tap(opts[0][0] if opts else '-'); ok = wait(lambda: head() == 'Video speichern?', 5)
        n, j, f = len(app()), journal(), helper.cmd('dl-files')
        pg.evaluate('() => window.__switch()'); time.sleep(1.5)
        tap('Ja, speichern'); time.sleep(2.5)
        note = pg.evaluate(js('const t = r.querySelector(".toast"); return t ? t.textContent : "";'))
        check('wechsel: anderes Video während der Rückfrage – „Ja“ startet nichts und sagt das', ok and len(app()) == n and journal() == j and helper.cmd('dl-files') == f and note == 'Quelle hat sich geändert – erneut auswählen', [ok, note, len(app()) - n])
    if 'gut' in want:
        truth = open_case('gut', 2)
        # im Kadri-Player: lange auf ⬇ (Auswahl)
        pg.evaluate(js('r.querySelector(".pill.on button[aria-label=\\"Im Videoplayer öffnen\\"]").click(); return true;'))
        wait(lambda: pg.evaluate(js('return !!r.querySelector("button[aria-label^=Herunterladen]");')), 15); time.sleep(6)
        V = '.vmenu.on .vmi'
        def menu(): pg.evaluate(js('r.querySelector("button[aria-label^=Herunterladen]").dispatchEvent(new MouseEvent("contextmenu", {bubbles: true})); return true;'))
        menu(); wait(lambda: OFFER in [x[0] for x in rows(V)], 10)
        check('gut: Angebot im Menü des Kadri-Players', truth and [x[1] for x in rows(V) if x[0] == OFFER] == ['mit Kadri Helper · Qualität wählbar'], rows(V))
        n, j, f = len(app()), journal(), helper.cmd('dl-files')
        tap(OFFER, V); wait(lambda: any(x[0] == '320 × 180' for x in rows(V)), 15)
        opts = rows(V); tap('320 × 180', V); wait(lambda: 'Ja, speichern' in [x[0] for x in rows(V)], 5); ask = rows(V)
        check('gut: Rückfrage im Player mit Titel, Länge, Qualität, Format; noch kein Auftrag', len(ask) == 3 and ask[0][0] == 'Mein Testvideo' and re.match(r'Länge 0:24 · 320 × 180 · Ton: .*VP9 \+ Opus \(WebM\)$', ask[0][1]) and journal() == j, [opts, ask])
        shot = os.environ.get('SHOT_DIR')
        if shot: pg.screenshot(path=os.path.join(shot, 'dash-rueckfrage-player.png'))
        tap('Ja, speichern', V); wait(lambda: helper.cmd('dl-files') != f, 25)
        new = [x for x in helper.cmd('dl-files').split(' ')[1:] if x not in f.split(' ')[1:]]
        check('gut: genau ein Auftrag und eine WebM-Datei', len(journal()) == len(j) + 1 and len(new) == 1 and '.webm' in new[0], [new, journal()[:1]])
        check('gut: Helfer lädt ohne Cookies und Anmeldung', len(app()) > n and not [x for x in app()[n:] if x['cookie'] or x['auth']])
    check('Keine Seitenfehler', not errs, errs)
    ctx.close()
helper.stop(); srv.shutdown(); shutdown(); done()
