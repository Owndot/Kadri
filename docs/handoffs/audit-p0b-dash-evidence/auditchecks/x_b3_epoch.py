# Audit P0-B B3 (unabhängig): strikte Medienepochen im echten Chromium – echte MediaSource, echte loadstart/emptied-Ereignisse,
# echte Resource-Timing-Zeitpunkte (eigener Beobachter, unabhängig nachgebaut), echte Quelltexte src/060 (Medien-Epoche) und
# src/038 (dashBindDecision) eines Arbeitsbaums. Die Testwahrheit (welches Medium welche Stücke angefragt/angehängt hat) kommt
# aus der Testseite selbst (Zeitpunkte und erfolgreiche appendBuffer), nicht aus Kadri.
#   python3 x_b3_epoch.py <kadri-arbeitsbaum> <fixture-dir (make_b1_fixtures.sh)>
import http.server, json, os, re, sys, threading, time, urllib.parse
from playwright.sync_api import sync_playwright

WT, FX = sys.argv[1], sys.argv[2]
PORT = 8795
s060 = open(os.path.join(WT, 'src', '060-quellen-zuordnung.js'), encoding='utf-8').read()
s038 = open(os.path.join(WT, 'src', '038-dash-manifest.js'), encoding='utf-8').read()
ea = s060.index('  // ---------- S4b-4: Medien-Epoche'); eb = s060.index('\n', s060.index('const dashFromOf = (v) =>'))
da = s038.index('  const DASH_RUN = 3'); db = s038.index('  // =====', da)
CUT = s060[ea:eb] + '\n' + s038[da:db]
res = []
def check(name, ok, info=''):
    res.append(bool(ok)); print(('OK   ' if ok else 'FAIL ') + name + ('  - ' + json.dumps(info, default=str)[:700] if info != '' else ''), flush=True)

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/page.html':
            body, ct = PAGE.encode(), 'text/html; charset=utf-8'
        else:
            f = os.path.normpath(os.path.join(FX, u.path.lstrip('/').replace('fx/', '', 1)))
            if not f.startswith(os.path.abspath(FX)) or not os.path.isfile(f): self.send_response(404); self.end_headers(); return
            body, ct = open(f, 'rb').read(), 'video/mp4'
        if 'delay' in q: time.sleep(int(q['delay']) / 1000)
        self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store'); self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass

PAGE = '''<!doctype html><title>b3</title><body><video id=v muted playsinline style="width:320px"></video><script>
let navAt = Date.now();
const E = {};
''' + CUT + '''
Object.assign(E, { dashEpochNote, dashEpochOf, dashFromOf, dashBindDecision });
window.HITS = [];
new PerformanceObserver((l) => l.getEntries().forEach((e) => {
  const m = /\\/fx\\/([bc])\\/chunk-0-(\\d+)\\.m4s/.exec(e.name); if (!m) return;
  const s = performance.timeOrigin + e.startTime, t = performance.timeOrigin + e.responseEnd;
  window.HITS.push({ mpd: m[1], rep: 0, idx: Number(m[2]) - 1, s: s, t: t, at: e.name });
})).observe({ type: 'resource', buffered: true });
window.decide = (v, mpd) => E.dashBindDecision({ manifests: [{ key: 'M', hits: window.HITS.filter((h) => h.mpd === mpd), duration: 0, checkable: true }],
  from: E.dashFromOf(v), now: Date.now(), video: { duration: 0, othersPlaying: false } }).M;
window.epoch = (v) => E.dashEpochOf(v);
window.attach = (v) => new Promise((ok) => { const ms = new MediaSource(); v.src = URL.createObjectURL(ms);
  ms.addEventListener('sourceopen', () => ok(ms.addSourceBuffer('video/mp4; codecs="avc1.4d401e"')), { once: true }); });
window.app = (sb, u) => fetch(u).then((r) => r.arrayBuffer()).then((b) => new Promise((ok, no) => {
  sb.addEventListener('updateend', () => ok(b.byteLength), { once: true }); sb.addEventListener('error', () => no('append'), { once: true }); sb.appendBuffer(b); }));
window.get = (u) => fetch(u).then((r) => r.arrayBuffer()).then((b) => b.byteLength);
window.sleep = (ms) => new Promise((r) => setTimeout(r, ms));
window.realNow = Date.now.bind(Date);
window.clockShift = (d) => { Date.now = () => window.realNow() + d; };
window.frames = (v) => { const q = v.getVideoPlaybackQuality(); return { total: q.totalVideoFrames, dropped: q.droppedVideoFrames, t: v.currentTime,
  buf: v.buffered.length ? v.buffered.end(0) : 0, rs: v.readyState }; };
window.rgb = (v) => { const c = document.createElement('canvas'); c.width = 16; c.height = 9; const x = c.getContext('2d'); x.drawImage(v, 0, 0, 16, 9);
  const d = x.getImageData(0, 0, 16, 9).data; let r = 0, g = 0, b = 0; for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; }
  const n = d.length / 4; return [Math.round(r / n), Math.round(g / n), Math.round(b / n)]; };
</script></body>'''

srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = 'http://127.0.0.1:%d' % PORT
seg = lambda m, n, extra='': '%s/fx/%s/chunk-0-%05d.m4s%s' % (B, m, n, extra)
init = lambda m: '%s/fx/%s/init-0.m4s' % (B, m)

with sync_playwright() as p:
    br = p.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None, args=['--autoplay-policy=no-user-gesture-required'])
    def fresh():
        pg = br.new_page(); pg.goto(B + '/page.html'); return pg
    # 1) Pflichtfall real: drei Stücke von B VOR dem loadstart angefragt und abgeschlossen, danach neue MediaSource
    pg = fresh()
    pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('b', 1), seg('b', 2), seg('b', 3)])
    pg.evaluate('() => sleep(30)')
    pg.evaluate('async () => { window.sb = await attach(document.getElementById("v")); }')
    pg.evaluate('() => sleep(300)')
    r = pg.evaluate('() => decide(document.getElementById("v"), "b")')
    e = pg.evaluate('() => epoch(document.getElementById("v"))')
    hs = pg.evaluate('() => HITS.map((h) => [h.idx, Math.round(h.s), Math.round(h.t)])')
    check('B3 real: drei vor dem loadstart angefragte und abgeschlossene Stücke – 0 gültige Epochentreffer, nicht gebunden', r['hits'] == 0 and r['state'] != 'bound', {'r': r, 'epoch': e, 'hits': hs})
    # 2) Anfrage vor, Antwort nach der Grenze (verzögerte Antwort)
    pg = fresh()
    pg.evaluate('([a,b,c]) => { window.pend = Promise.all([get(a), get(b), get(c)]); }', [seg('b', 1, '?delay=900'), seg('b', 2, '?delay=900'), seg('b', 3, '?delay=900')])
    pg.evaluate('() => sleep(200)')
    pg.evaluate('async () => { window.sb = await attach(document.getElementById("v")); await window.pend; await sleep(200); }')
    r = pg.evaluate('() => decide(document.getElementById("v"), "b")')
    lat = pg.evaluate('() => HITS.map((h) => Math.round(h.t - h.s))')
    check('B3 real: Anfragebeginn vor, Ankunft (verspätet) nach dem loadstart – 0 Treffer', r['hits'] == 0, {'r': r, 'latenz': lat})
    # 3) Positivkontrolle: neue MediaSource, danach drei Stücke angefragt UND erfolgreich angehängt, Wiedergabe dekodiert, blau
    pg = fresh()
    pg.evaluate('async () => { window.sb = await attach(document.getElementById("v")); }')
    pg.evaluate('() => sleep(20)')
    n = pg.evaluate('async ([i,a,b,c]) => { const n = [await app(sb, i)]; for (const u of [a,b,c]) n.push(await app(sb, u)); document.getElementById("v").play().catch(() => {}); return n; }',
                    [init('b'), seg('b', 1), seg('b', 2), seg('b', 3)])
    pg.wait_for_function('() => document.getElementById("v").currentTime > 1.5', timeout=15000)
    fr = pg.evaluate('() => frames(document.getElementById("v"))'); col = pg.evaluate('() => rgb(document.getElementById("v"))')
    r = pg.evaluate('() => decide(document.getElementById("v"), "b")')
    check('B3 Positivkontrolle real: neue MediaSource, 3 danach angefragte und angehängte Stücke (Bytes %s), dekodiert (%d Bilder, t=%.1f s, Bild blau %s) – 3 Kandidatentreffer, gebunden' % (n, fr['total'], fr['t'], col),
          r['hits'] == 3 and r['state'] == 'bound' and fr['total'] > 10 and fr['t'] > 1.5 and col[2] > 150 and col[0] < 80 and all(x > 0 for x in n), {'r': r, 'frames': fr})
    # 4) dasselbe Element, zweite Epoche (emptied + neue MediaSource), identische Adressen: nur neue Abrufe zählen
    pg.evaluate('async () => { const v = document.getElementById("v"); v.pause(); window.sb = await attach(v); }')
    pg.evaluate('() => sleep(20)')
    r0 = pg.evaluate('() => decide(document.getElementById("v"), "b")')
    pg.evaluate('async ([i,a]) => { await app(sb, i); await app(sb, a); }', [init('b'), seg('b', 2)])
    r1 = pg.evaluate('() => decide(document.getElementById("v"), "b")')
    e = pg.evaluate('() => epoch(document.getElementById("v"))')
    check('B3 real: Wiederverwendung desselben Elements, neue MediaSource – alte Treffer zählen nicht (0), danach nur der neue Abruf derselben Adresse (1)', r0['hits'] == 0 and r1['hits'] == 1 and e['by'] in ('loadstart', 'emptied'), {'r0': r0, 'r1': r1, 'e': e})
    # 5) synthetische loadstart/emptied-Ereignisse der Seite: Grenze nur nach hinten (später), nie früher
    pg = fresh()
    pg.evaluate('async () => { window.sb = await attach(document.getElementById("v")); }')
    e0 = pg.evaluate('() => epoch(document.getElementById("v"))')
    pg.evaluate('() => sleep(50)')
    pg.evaluate('() => { const v = document.getElementById("v"); v.dispatchEvent(new Event("emptied")); }')
    e1 = pg.evaluate('() => epoch(document.getElementById("v"))')
    pg.evaluate('() => { const v = document.getElementById("v"); v.dispatchEvent(new CustomEvent("kadri-ls", { detail: navAt + 1 })); }')
    e2 = pg.evaluate('() => epoch(document.getElementById("v"))')
    check('B3: synthetische Ereignisse der Seite verschieben die Grenze nur später (emptied: %s→%s), kadri-ls nach gesehenem Ereignis wirkungslos' % (e0['by'], e1['by']),
          e1['from'] >= e0['from'] and e2 == e1, {'e0': e0, 'e1': e1, 'e2': e2})
    # 6) gefälschte frühe Seitenmeldung (kadri-ls) für ein noch nicht beobachtetes Element, dessen echtes loadstart die Seite
    #    abfängt (window-Capture, stopImmediatePropagation) – Rest-Rückdatierung bis navAt?
    pg = fresh()
    pg.evaluate('() => { window.addEventListener("loadstart", (e) => e.stopImmediatePropagation(), true); window.addEventListener("emptied", (e) => e.stopImmediatePropagation(), true); }')
    pg.evaluate('() => { const v = document.createElement("video"); v.id = "w"; v.muted = true; document.body.appendChild(v); v.dispatchEvent(new CustomEvent("kadri-ls", { detail: navAt + 1 })); }')
    pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('b', 1), seg('b', 2), seg('b', 3)])
    pg.evaluate('() => sleep(30)')
    pg.evaluate('async () => { window.sbw = await attach(document.getElementById("w")); }')
    pg.evaluate('() => sleep(200)')
    r = pg.evaluate('() => decide(document.getElementById("w"), "b")'); e = pg.evaluate('() => epoch(document.getElementById("w"))')
    print('INFO gefälschte frühe kadri-ls bei unterdrücktem loadstart: epoch=%s hits=%s state=%s reason=%s' % (e, r['hits'], r['state'], r['reason']), flush=True)
    check('B3 Härtung: eine seitengesteuerte kadri-ls-Meldung darf ein noch nicht beobachtetes Element nicht vor seinen echten Medienbeginn rückdatieren (0 Treffer)', r['hits'] == 0, {'epoch': e, 'r': r})
    # 7) Uhrensprung rückwärts (Date.now − 2 s nach dem ersten Medium, Resource-Timing-Achse unverändert): neue Epoche erkannt?
    pg = fresh()
    pg.evaluate('async () => { window.sb = await attach(document.getElementById("v")); }')
    pg.evaluate('() => sleep(20)')
    pg.evaluate('async ([i,a,b,c]) => { await app(sb, i); for (const u of [a,b,c]) await app(sb, u); }', [init('b'), seg('b', 1), seg('b', 2), seg('b', 3)])
    ea_ = pg.evaluate('() => epoch(document.getElementById("v"))')
    pg.evaluate('() => clockShift(-2000)')
    pg.evaluate('async () => { window.sb2 = await attach(document.getElementById("v")); }')   # neues Medium (loadstart)
    eb_ = pg.evaluate('() => epoch(document.getElementById("v"))')
    pg.evaluate('() => sleep(1600)')
    r = pg.evaluate('() => decide(document.getElementById("v"), "b")')
    print('INFO Uhr -2 s: Epoche vorher %s, nach neuem Medium %s; Treffer des alten Mediums für das neue: %s (%s)' % (ea_, eb_, r['hits'], r['state']), flush=True)
    check('B3 Uhrenbezug: nach Uhrensprung rückwärts erhält das neue Medium eine erkennbar neue Epoche (at/by verschieden)', (ea_['at'], ea_['by']) != (eb_['at'], eb_['by']), {'vorher': ea_, 'nachher': eb_})
    check('B3 Uhrenbezug: nach Uhrensprung rückwärts zählen Stücke des alten Mediums nicht für das neue', r['hits'] == 0, r)
    # 8) kleiner Uhrenversatz (Date.now 600 ms hinter der Resource-Timing-Achse): Stücke kurz VOR dem loadstart
    pg = fresh()
    pg.evaluate('() => clockShift(-600)')
    pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('c', 1), seg('c', 2), seg('c', 3)])
    pg.evaluate('async () => { window.sb = await attach(document.getElementById("v")); }')
    pg.evaluate('() => sleep(200)')
    r = pg.evaluate('() => decide(document.getElementById("v"), "c")')
    gap = pg.evaluate('() => { const v = document.getElementById("v"); return Math.round(epoch(v).from - Math.max(...HITS.filter((h) => h.mpd === "c").map((h) => h.s))); }')
    print('INFO Uhrenversatz -600 ms: Grenze minus letzter Anfragebeginn (gemischte Achsen) = %s ms, Treffer %s' % (gap, r['hits']), flush=True)
    check('B3 Uhrenbezug: bei Versatz von Date.now gegen Resource Timing (−600 ms) zählen vor dem loadstart angefragte Stücke nicht', r['hits'] == 0, r)
    off = pg.evaluate('() => { const a = []; for (let i = 0; i < 5; i++) a.push(realNow() - (performance.timeOrigin + performance.now())); return a.map((x) => Math.round(x * 1000) / 1000); }')
    print('INFO gemessene Differenz Date.now − (timeOrigin + performance.now()) ohne Eingriff: %s ms' % off, flush=True)
    br.close()
srv.shutdown()
print('ERGEBNIS: %d von %d' % (sum(res), len(res)))
sys.exit(0 if all(res) else 1)
