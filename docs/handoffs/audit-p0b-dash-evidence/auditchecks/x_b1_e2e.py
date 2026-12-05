# Audit P0-B B1 (unabhängig, Ende-zu-Ende): echte Erweiterung (Testfassung, KADRI_EXT) + echter gekoppelter Desktop-Helfer
# (ChannelHarness, DASH an) + eigene Seite mit unterscheidbaren Fixtures (make_b1_fixtures.sh: A rot MP4, B blau DASH,
# C grün DASH). Testwahrheit unabhängig vom Produkt: Fortschritt (currentTime), dekodierte Bilder
# (getVideoPlaybackQuality), Farbe des gezeichneten Bildes (Canvas), MSE-Appends (Seitenzähler).
# Gezählt: Menüeinträge (Webseitenknopf + Kadri-Player), Nachrichten der Seite an den Service Worker (kadri-download op),
# Helfer-Abrufe am Server (Anfragen ohne Sec-Fetch-Mode), Aufträge (chrome.storage kadri-dl-jobs), Dateien beim Helfer.
#   cd <kadri>/tests && KADRI_EXT=<ext> HELPER_HOST_DIR=<harness> xvfb-run -a python3 -u x_b1_e2e.py <fx-dir> [variante …]
import os, re, sys, time, json, threading, http.server, urllib.parse
sys.path.insert(0, os.getcwd())
from common import check, done, exit_code, launch, pair_helper, ChannelHelper, shutdown, sync_playwright, results, invalid

FX = os.path.abspath(sys.argv[1]); WANT = sys.argv[2:]
PORT = 8796
HITS = []
OFFER = 'DASH-Stream mit Helper herunterladen …'
E2 = 'Zuordnung zum Video nicht nachgewiesen'
B_MPD = open(os.path.join(FX, 'b', 'manifest.mpd'), encoding='utf-8').read()
C_MPD = open(os.path.join(FX, 'c', 'manifest.mpd'), encoding='utf-8').read()
# Varianten-Manifeste (Server-seitig erzeugt; Stücke aus b/ bzw. c/)
DRM = B_MPD.replace('contentType="video" startWithSAP="1" segmentAlignment="true" bitstreamSwitching="true" frameRate="25/1" maxWidth="640" maxHeight="360" par="16:9">',
                    'contentType="video" startWithSAP="1" segmentAlignment="true" bitstreamSwitching="true" frameRate="25/1" maxWidth="640" maxHeight="360" par="16:9">'
                    '<ContentProtection schemeIdUri="urn:uuid:edef8ba9-79d6-4ace-a3c8-27dcd51d21ed"/>', 1)
assert DRM != B_MPD
# C mit gemeinsamer Tonspur: Ton-Darstellung von C zeigt auf B's Tonstücke
SHARED = C_MPD.replace('<Representation id="1" mimeType="audio/mp4"', '<BaseURL>/b/</BaseURL><Representation id="1" mimeType="audio/mp4"', 1)
assert SHARED != C_MPD
VIRT = {'bdrm': ('b', DRM), 'cshared': ('c', SHARED)}

PAGE = r'''<!doctype html><meta charset="utf-8"><title>b1</title>
<video id="v" muted loop playsinline width="320" height="180"></video>
<video id="o" muted playsinline preload="none" width="160" height="90"></video>
<canvas id="cv" width="16" height="16" style="display:none"></canvas><pre id="st"></pre>
<script>
const V = new URLSearchParams(location.search).get('v');
window.T = { appends: 0, ready: false, err: '', preload: [] };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const get = async (u) => { const r = await fetch(u, { cache: 'no-store' }); if (!r.ok) throw Error(u + ' ' + r.status); return r.arrayBuffer(); };
async function preload(dir, n, audio) {        // lädt MPD und Stücke, verwirft sie (kein Element)
  const r = await fetch(dir + 'manifest.mpd', { cache: 'no-store' }); await r.text();
  for (let i = 1; i <= n; i++) {
    await get(dir + 'chunk-0-' + String(i).padStart(5, '0') + '.m4s'); T.preload.push(dir + 'v' + i);
    if (audio) { await get((audio === true ? dir : audio) + 'chunk-1-' + String(i).padStart(5, '0') + '.m4s'); T.preload.push(dir + 'a' + i); }
    await sleep(120);
  }
}
async function mse(video, dir, n) {            // echte MSE-Wiedergabe von dir (fMP4 H.264/AAC)
  const r = await fetch(dir + 'manifest.mpd', { cache: 'no-store' }); await r.text();
  const ms = new MediaSource(); video.src = URL.createObjectURL(ms);
  await new Promise((res) => ms.addEventListener('sourceopen', res, { once: true }));
  const sv = ms.addSourceBuffer('video/mp4; codecs="avc1.4d401e"'), sa = ms.addSourceBuffer('audio/mp4; codecs="mp4a.40.2"');
  const app = (sb, b) => new Promise((res, rej) => { sb.addEventListener('updateend', res, { once: true }); sb.addEventListener('error', rej, { once: true }); sb.appendBuffer(b); });
  await app(sv, await get(dir + 'init-0.m4s')); await app(sa, await get(dir + 'init-1.m4s')); T.appends += 2;
  for (let i = 1; i <= n; i++) {
    await app(sv, await get(dir + 'chunk-0-' + String(i).padStart(5, '0') + '.m4s'));
    await app(sa, await get(dir + 'chunk-1-' + String(i).padStart(5, '0') + '.m4s')); T.appends += 2;
  }
}
function color(video) {                         // mittlerer Bildpunkt des aktuell gezeigten Bildes
  const c = document.getElementById('cv').getContext('2d'); c.drawImage(video, 0, 0, 16, 16);
  return Array.from(c.getImageData(8, 8, 1, 1).data.slice(0, 3));
}
window.truth = (id) => { const x = document.getElementById(id); const q = x.getVideoPlaybackQuality ? x.getVideoPlaybackQuality() : {};
  return { t: x.currentTime, paused: x.paused, frames: q.totalVideoFrames || 0, rgb: x.readyState >= 2 ? color(x) : null, src: (x.currentSrc || '').replace(/^.*\//, ''),
    blob: /^blob:/.test(x.currentSrc || ''), dur: x.duration, rs: x.readyState }; };
(async () => {
  try {
    const v = document.getElementById('v'), o = document.getElementById('o');
    if (V === 'pos') await mse(v, '/b/', 4);
    else if (V === 'blob') { const b = await (await fetch('/a.mp4')).blob(); v.src = URL.createObjectURL(b); }
    else v.src = '/a.mp4';
    await v.play();
    v.muted = false;   // Kadris Knopf erscheint nur an einem hörbaren, spielenden Video (src/110 pickPlaying)
    await sleep(1500);
    if (V === 'mp4') await preload('/b/', 3, true);
    else if (V === 'blob') await preload('/b/', 3, true);
    else if (V === 'paused2') await mse(o, '/b/', 3);            // zweites Element hält B (MSE, angehängt), spielt nie
    else if (V === 'shared') { await preload('/b/', 3, true); await preload('/cshared/', 3, '/b/'); }
    else if (V === 'compete') await Promise.all([preload('/b/', 3, true), preload('/c/', 3, true)]);
    else if (V === 'drm') await preload('/bdrm/', 3, true);
    T.ready = true;
  } catch (e) { T.err = String(e); }
})();
</script>'''

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); p = u.path
        HITS.append({'path': p, 'browser': bool(self.headers.get('Sec-Fetch-Mode')), 't': time.time()})
        body, ct = None, 'application/octet-stream'
        if p == '/page': body, ct = PAGE.encode(), 'text/html; charset=utf-8'
        else:
            parts = p.strip('/').split('/')
            if len(parts) == 2 and parts[0] in VIRT:
                d, text = VIRT[parts[0]]
                if parts[1] == 'manifest.mpd': body, ct = text.encode(), 'application/dash+xml'
                else: parts = [d, parts[1]]
            if body is None:
                f = os.path.normpath(os.path.join(FX, *parts))
                if f.startswith(FX + os.sep) and os.path.isfile(f):
                    body = open(f, 'rb').read()
                    ct = {'.mp4': 'video/mp4', '.mpd': 'application/dash+xml', '.m4s': 'video/iso.segment'}.get(os.path.splitext(f)[1], ct)
        if body is None:
            self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        rng = self.headers.get('Range')
        if rng and ct == 'video/mp4':
            m = re.match(r'bytes=(\d+)-(\d*)', rng); a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else len(body) - 1
            self.send_response(206); self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, len(body))); body = body[a:b + 1]
        else: self.send_response(200)
        self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body))); self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d/' % PORT
UI = '(() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot; })()'
def js(body): return '() => { const r = %s; if (!r) return null; %s }' % (UI, body)
ITEMS = 'return Array.from(r.querySelectorAll(".dlm .dli")).map((b) => b.firstChild.textContent);'
PITEMS = 'return Array.from(r.querySelectorAll(".vmenu.on .vmi")).map((b) => b.firstChild.textContent);'
def wait(pred, secs=10):
    end = time.time() + secs
    while time.time() < end:
        try:
            v = pred()
            if v: return v
        except Exception: pass
        time.sleep(0.2)
    return None
def is_red(c): return bool(c) and c[0] > 180 and c[1] < 80 and c[2] < 80
def is_blue(c): return bool(c) and c[2] > 180 and c[0] < 80 and c[1] < 80

def diag(ctx, sw, pg):
    tab = sw.evaluate('async () => (await chrome.tabs.query({})).find((t) => /\\/page\\?v=/.test(t.url)).id')
    pg.evaluate('() => navigator.clipboard.writeText("-")')
    sw.evaluate('(t) => chrome.tabs.sendMessage(t, { t: "kadri-menu" }, { frameId: 0 })', tab)
    if not wait(lambda: pg.evaluate(js('return !!r.querySelector(".diag .danon");')), 8): return ''
    pg.evaluate(js('r.querySelector(".diag .danon").click(); return true;'))
    got = ['']
    wait(lambda: got.__setitem__(0, pg.evaluate('() => navigator.clipboard.readText()')) or got[0].startswith('Kadri – anonymisierte Diagnose'), 8)
    pg.evaluate(js('const b = Array.from(r.querySelectorAll(".diag button")).find((x) => x.textContent === "Schließen"); if (b) b.click(); return true;'))
    return got[0]

helper = ChannelHelper()
r0 = [helper.ready, helper.cmd('downloads %d' % PORT), helper.cmd('hls on'), helper.cmd('dash on')]
check('Kanal-Helfer mit DASH-Engine', r0[0].startswith('READY') and r0[3] == 'DASH on', r0)
VARIANTS = [v for v in ['mp4', 'blob', 'paused2', 'shared', 'compete', 'drm', 'pos'] if not WANT or v in WANT]
with sync_playwright() as p:
    ctx, sw, udir = launch(p); ext_id = sw.url.split('/')[2]
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'])
    check('Kopplung', pair_helper(ctx, ext_id, helper) == 'Verbunden')
    # Zähler im Service Worker: jede Nachricht eines Tabs vom Typ kadri-download (op) – zusätzlicher Empfänger, ändert nichts
    sw.evaluate('() => { globalThis.__auditOps = []; chrome.runtime.onMessage.addListener((m, s) => { if (m && m.t === "kadri-download") globalThis.__auditOps.push(String(m.op)); }); return true; }')
    for V in VARIANTS:
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        h0 = len(HITS); files0 = helper.cmd('dl-files'); jr0 = helper.cmd('dl-journal')
        ops0 = sw.evaluate('() => (globalThis.__auditOps || null) && globalThis.__auditOps.length')
        pg.goto(BASE + 'page?v=' + V); pg.bring_to_front()
        ready = wait(lambda: pg.evaluate('() => T.ready || T.err'), 30)
        err = pg.evaluate('() => T.err')
        time.sleep(1.0)
        t1 = pg.evaluate('() => truth("v")'); time.sleep(1.0); t2 = pg.evaluate('() => truth("v")'); o2 = pg.evaluate('() => truth("o")')
        appends = pg.evaluate('() => T.appends')
        if V == 'pos':
            truth = (not err and t2['t'] > t1['t'] + 0.5 and t2['frames'] > t1['frames'] and is_blue(t2['rgb']) and t2['blob'] and appends >= 10)
        else:
            truth = (not err and t2['t'] > t1['t'] + 0.5 and t2['frames'] > t1['frames'] and is_red(t2['rgb']) and o2['paused'] and
                     (t2['blob'] if V == 'blob' else t2['src'] == 'a.mp4'))
        meas = {'err': err, 't': [round(t1['t'], 2), round(t2['t'], 2)], 'frames': [t1['frames'], t2['frames']], 'rgb': t2['rgb'], 'src': t2['src'], 'blob': t2['blob'],
                'other': {k: o2[k] for k in ('paused', 'rs', 'frames')}, 'appends': appends}
        if not truth:
            invalid('B1 E2E %s: Testwahrheit nicht hergestellt' % V, meas); pg.close(); continue
        check('B1 E2E %s: Testwahrheit (Fortschritt, dekodierte Bilder, Farbe %s, Zweitelement pausiert)' % (V, 'blau/MSE' if V == 'pos' else 'rot/A'), truth, meas)
        # Webseitenknopf
        wait(lambda: pg.evaluate(js('return !!r.querySelector(".pill.on button[aria-label=\\"Video speichern\\"]");')), 15)
        pg.evaluate(js('const b = r.querySelector(".pill.on button[aria-label=\\"Video speichern\\"]"); if (b) b.click(); return !!b;'))
        page_items = wait(lambda: [x for x in (pg.evaluate(js(ITEMS)) or []) if x != 'Schließen'] and pg.evaluate(js(ITEMS)), 15) or []
        pg.evaluate(js('const x = r.querySelector(".dlm .dlx"); if (x) x.click(); return true;')); time.sleep(0.4)
        # Kadri-Player auf A öffnen, Download-Menü lesen
        pl_items = []
        try:
            pg.evaluate(js('const b = r.querySelector("button[aria-label=\'Im Videoplayer öffnen\']"); if (b) b.click(); return !!b;'))
            wait(lambda: pg.evaluate(js('const v = r.querySelector(".vv"); return v && v.currentTime > 0.3;')), 20)
            time.sleep(1.0)
            pg.evaluate(js('const b = r.querySelector("button[aria-label^=Herunterladen]"); if (b) b.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true })); return !!b;'))
            pl_items = wait(lambda: pg.evaluate(js(PITEMS)), 8) or []
        except Exception as e: pl_items = ['FEHLER ' + str(e)[:80]]
        # Kadri-Player schließen (Diagnose des Fensters, nicht des Players)
        try: pg.evaluate(js('const b = r.querySelector("button[aria-label=Schließen], button[aria-label=\\"Player schließen\\"]"); if (b) b.click(); return !!b;'))
        except Exception: pass
        time.sleep(0.5)
        dg = ''
        try: dg = diag(ctx, sw, pg)
        except Exception as e: dg = 'FEHLER ' + str(e)[:100]
        dlines = [l.strip()[:200] for l in dg.split('\n') if 'dash:manifest' in l or 'Ergebnis' in l or 'DASH-Ebenen' in l or 'Angebot' in l]
        time.sleep(2.0)   # mögliche nachlaufende Helfer-Aktionen abwarten
        ops = sw.evaluate('() => globalThis.__auditOps ? globalThis.__auditOps.slice(%d) : null' % (ops0 or 0))
        new_hits = HITS[h0:]
        helper_b = [x['path'] for x in new_hits if not x['browser']]
        jobs = sw.evaluate('async () => ((await chrome.storage.local.get("kadri-dl-jobs"))["kadri-dl-jobs"] || []).length')
        files1 = helper.cmd('dl-files'); jr1 = helper.cmd('dl-journal')
        creating = [o for o in (ops or []) if o in ('dashplan', 'dashstart', 'start', 'hlsplan', 'hlsstart', 'hlsresume')]
        print('MEAS B1 %s: %s' % (V, json.dumps({'diag': dlines, 'page': page_items, 'player': pl_items, 'ops': ops, 'helperHits': helper_b, 'jobs': jobs,
              'browserHitsB': len([x for x in new_hits if x['browser'] and x['path'].startswith(('/b/', '/c/', '/bdrm/', '/cshared/'))])}, ensure_ascii=False)), flush=True)
        check('B1 E2E %s: Zähler im Service Worker aktiv (Messung gültig)' % V, ops is not None, ops)
        check('B1 E2E %s: kein DASH-Angebot im Webseitenmenü' % V, page_items and OFFER not in page_items, page_items)
        check('B1 E2E %s: keine DASH-Aktion im Player-Menü' % V, pl_items and not any('DASH' in x and 'Helper' in x for x in pl_items), pl_items)
        if V != 'pos':
            check('B1 E2E %s: MP4 A bleibt im Webseitenmenü wählbar' % V, 'Mit Helper herunterladen' in page_items, page_items) if V != 'blob' else \
                check('B1 E2E %s: Blob-A ohne MP4-Adresse – kein Download-Eintrag für B' % V, OFFER not in page_items, page_items)
            menu_e2 = any(E2 in x for x in page_items)
            print('MEAS B1 %s: E2-Hinweis im Webseitenmenü: %s' % (V, menu_e2), flush=True)
            check('B1 E2E %s: Diagnose zeigt den DASH-Kandidaten (Manifest gelesen, nicht gebunden) und bleibt anonym' % V,
                  # (nur DASH-Zeilen: die MP4-Quelle von A ist korrekt „bound“; bei Konkurrenz steht B als Kandidat mit „ambiguous (konkurrenz)“)
                  'Auswahl DASH: Manifest gelesen · Kandidat · Angebot nein' in dg and not re.search(r'dash:manifest · Bindung bound\(', dg) and
                  bool(re.search(r'Ergebnis (Netzfolge passt|ambiguous) \(', dg)) and
                  not re.search(r'://|127\.0\.0|manifest\.mpd|chunk-|/b/|/c/|a\.mp4', dg), dlines)
        check('B1 E2E %s: 0 auftragserzeugende Befehle der Seite an den Service Worker' % V, creating == [], ops)
        check('B1 E2E %s: 0 Helfer-Abrufe (keine Anfrage ohne Browser-Kennung am Server)' % V, helper_b == [], helper_b)
        check('B1 E2E %s: 0 Aufträge, 0 neue Dateien, Helfer-Journal unverändert' % V, jobs == 0 and files1 == files0 and jr1 == jr0, [jobs, files0, files1, jr0[:80], jr1[:80]])
        check('B1 E2E %s: keine Seitenfehler' % V, not errs, errs)
        pg.close()
    ctx.close()
helper.stop(); srv.shutdown(); shutdown(); done()
sys.exit(exit_code())
