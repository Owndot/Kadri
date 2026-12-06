# Re-Audit P0-B (NO-GO-Korrekturen) B3 – eigener Vertragsprüfer, unabhängig von den Entwicklerprüfern.
# Echter Chromium, echte MediaSource/loadstart/emptied, echte Resource-Timing-Zeitpunkte (eigener Beobachter, eigene
# Testwahrheit: welche Stücke die Testseite wann angefragt und erfolgreich angehängt hat), echte Quelltexte src/060
# (Medienepoche) und src/038 (dashNow, dashHitAdmit, dashBindDecision) eines Arbeitsbaums.
# Komponentenprüfer: die Abschnitte laufen in der Seitenwelt der Testseite (nicht in Kadris isolierter Welt). Fälle, die
# performance.now der Seite verändern, sind Komponentensimulationen; in der Erweiterung kann die Seite die Uhr der isolierten
# Welt nicht verändern (siehe Bericht).
#   python3 y_b3_contract.py <kadri-arbeitsbaum> <fixture-dir (make_b1_fixtures.sh)>
import http.server, json, os, sys, threading, time, urllib.parse
from playwright.sync_api import sync_playwright

WT, FX = sys.argv[1], sys.argv[2]
PORT = 8796
s060 = open(os.path.join(WT, 'src', '060-quellen-zuordnung.js'), encoding='utf-8').read()
s038 = open(os.path.join(WT, 'src', '038-dash-manifest.js'), encoding='utf-8').read()
ea = s060.index('  // ---------- S4b-4: Medien-Epoche'); eb = s060.index('\n', s060.index('const dashFromOf = (v) =>'))
da = s038.index('  const DASH_RUN = 3'); db = s038.index('  // =====', da)
CUT = s060[ea:eb] + '\n' + s038[da:db]
NEW = 'dashHitAdmit' in s038
res = []
def check(name, ok, info=''):
    res.append(bool(ok)); print(('OK   ' if ok else 'FAIL ') + name + ('  - ' + json.dumps(info, default=str)[:600] if info != '' else ''), flush=True)
def info(name, x): print('INFO ' + name + ' ' + json.dumps(x, default=str)[:600], flush=True)

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/page.html': body, ct = PAGE.encode(), 'text/html; charset=utf-8'
        else:
            f = os.path.normpath(os.path.join(FX, u.path.lstrip('/').replace('fx/', '', 1)))
            if not f.startswith(os.path.abspath(FX)) or not os.path.isfile(f): self.send_response(404); self.end_headers(); return
            body, ct = open(f, 'rb').read(), 'video/mp4'
        if 'delay' in q: time.sleep(int(q['delay']) / 1000)
        self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store'); self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass

PAGE = '''<!doctype html><title>b3c</title><body><video id=v muted playsinline style="width:320px"></video><div id=host></div><script>
let navAt = Date.now();
// steuerbare Dokumentachse NUR für die Komponentenfälle (Seitenwelt der Testseite): Versatz und Rücksprung ab dem n-ten Aufruf
const __pn = performance.now.bind(performance); let __off = 0, __stepAt = -1, __step = 0, __calls = 0;
performance.now = () => { __calls++; if (__stepAt >= 0 && __calls >= __stepAt) { __off += __step; __stepAt = -1; } return __pn() + __off; };
window.axis = (off) => { __off = off; };
window.stepAfter = (n, d) => { __calls = 0; __stepAt = n; __step = d; };
window.calls = () => __calls;
const E = {};
''' + CUT + '''
Object.assign(E, { dashEpochNote, dashEpochOf, dashFromOf, dashBindDecision });
try { Object.assign(E, { dashNow, dashHitAdmit, dashNavMark, dashEpochEvent, dashEpochWatch }); } catch (e) {}
window.E = E;
window.clockBroken = () => { try { return dashClockBroken; } catch (e) { return null; } };
window.HITS = [];
new PerformanceObserver((l) => l.getEntries().forEach((e) => {
  const m = /\\/fx\\/([bc])\\/chunk-0-(\\d+)\\.m4s/.exec(e.name); if (!m) return;
  window.HITS.push({ mpd: m[1], rep: 0, idx: Number(m[2]) - 1, s: performance.timeOrigin + e.startTime, t: performance.timeOrigin + e.responseEnd });
})).observe({ type: 'resource', buffered: true });
window.decide = (v, mpd) => E.dashBindDecision({ manifests: [{ key: 'M', hits: window.HITS.filter((h) => h.mpd === mpd), duration: 0, checkable: true }],
  from: E.dashFromOf(v), now: Date.now(), video: { duration: 0, othersPlaying: false } }).M;
window.decideRaw = (hits, from) => E.dashBindDecision({ manifests: [{ key: 'M', hits: hits, duration: 0, checkable: true }], from: from, now: Date.now(), video: {} }).M;
window.epoch = (v) => E.dashEpochOf(v);
window.APP = []; // Testwahrheit: erfolgreich angehängte Bytes je Element-Generation der Testseite
window.attach = (v) => new Promise((ok) => { const ms = new MediaSource(); v.src = URL.createObjectURL(ms);
  ms.addEventListener('sourceopen', () => ok(ms.addSourceBuffer('video/mp4; codecs="avc1.4d401e"')), { once: true }); });
window.app = (sb, u) => fetch(u).then((r) => r.arrayBuffer()).then((b) => new Promise((ok, no) => {
  let bad = false; sb.addEventListener('error', () => { bad = true; }, { once: true }); sb.addEventListener('abort', () => { bad = true; }, { once: true });
  sb.addEventListener('updateend', () => { if (bad) no('append'); else { APP.push(b.byteLength); ok(b.byteLength); } }, { once: true }); sb.appendBuffer(b); }));
window.get = (u) => fetch(u).then((r) => r.arrayBuffer()).then((b) => b.byteLength);
window.sleep = (ms) => new Promise((r) => setTimeout(r, ms));
window.frames = (v) => { const q = v.getVideoPlaybackQuality(); return { total: q.totalVideoFrames, t: v.currentTime }; };
window.rgb = (v) => { const c = document.createElement('canvas'); c.width = 16; c.height = 9; const x = c.getContext('2d'); x.drawImage(v, 0, 0, 16, 9);
  const d = x.getImageData(0, 0, 16, 9).data; let r = 0, g = 0, b = 0; for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; }
  const n = d.length / 4; return [Math.round(r / n), Math.round(g / n), Math.round(b / n)]; };
window.trustedProbe = () => new Promise((ok) => { const v = document.createElement('video'); const out = {};
  v.addEventListener('loadstart', (e) => { out.real = typeof e.isTrusted + ':' + e.isTrusted; ok(out); }, { once: true });
  const s = new Event('x'); out.synth = typeof s.isTrusted + ':' + s.isTrusted; v.src = 'data:,'; });
</script></body>'''

srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = 'http://127.0.0.1:%d' % PORT
seg = lambda m, n, extra='': '%s/fx/%s/chunk-0-%05d.m4s%s' % (B, m, n, extra)
init = lambda m: '%s/fx/%s/init-0.m4s' % (B, m)
V = 'document.getElementById("v")'

with sync_playwright() as p:
    br = p.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None, args=['--autoplay-policy=no-user-gesture-required'])
    def fresh():
        pg = br.new_page(); pg.goto(B + '/page.html'); return pg
    def play3(pg, el, mpd, first=1):
        return pg.evaluate('async ([i,a,b,c,el]) => { const v = el === "v" ? document.getElementById("v") : window[el]; const n = [await app(sb, i)]; for (const u of [a,b,c]) n.push(await app(sb, u)); v.play().catch(() => {}); return n; }',
                           [init(mpd), seg(mpd, first), seg(mpd, first + 1), seg(mpd, first + 2), el])

    pg = fresh()
    tp = pg.evaluate('() => trustedProbe()')
    check('isTrusted im echten Browser: echtes loadstart boolean true, synthetisches Ereignis boolean false (kein fehlender Wert)', tp == {'real': 'boolean:true', 'synth': 'boolean:false'}, tp)

    # C1 Positivkontrolle: neue MediaSource, 3 danach angefragte und fehlerfrei angehängte Stücke, dekodiert blau
    pg = fresh()
    pg.evaluate('async () => { window.sb = await attach(%s); }' % V)
    pg.evaluate('() => sleep(20)')
    n = play3(pg, 'v', 'b')
    pg.wait_for_function('() => document.getElementById("v").currentTime > 1.5', timeout=15000)
    fr = pg.evaluate('() => frames(%s)' % V); col = pg.evaluate('() => rgb(%s)' % V); e = pg.evaluate('() => epoch(%s)' % V)
    r = pg.evaluate('() => decide(%s, "b")' % V)
    check('C1 Positivkontrolle: neue MSE, 4 fehlerfreie Appends %s, %d Bilder dekodiert, Bild blau %s, Epoche %s sicher – 3 Treffer, bound' % (n, fr['total'], col, e.get('by')),
          r['hits'] == 3 and r['state'] == 'bound' and fr['total'] > 10 and col[2] > 150 and col[0] < 80 and e.get('safe', True) is not False, {'r': r, 'e': e})

    # C2 ein echtes loadstart am beobachteten Element (Dokument- UND Element-Listener) → genau EINE neue Generation
    if NEW:
        pg = fresh()
        pg.evaluate('() => { E.dashEpochNote(%s); }' % V)
        g0 = pg.evaluate('() => epoch(%s).gen' % V)
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(100); }' % V)
        e1 = pg.evaluate('() => epoch(%s)' % V)
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(100); }' % V)
        e2 = pg.evaluate('() => epoch(%s)' % V)
        # attach: emptied (altes Medium verworfen) + loadstart = 2 echte Ereignisse je Wechsel ab dem zweiten
        check('C2 doppelte Listener (Dokument-Capture + Element): erstes Medium +1 Generation (loadstart), zweites +2 (emptied, loadstart) – kein Ereignis doppelt, keines verschluckt',
              e1['gen'] - g0 == 1 and e2['gen'] - e1['gen'] == 2 and e1['by'] == 'loadstart' and e2['by'] == 'loadstart' and e1['safe'] and e2['safe'], {'g0': g0, 'e1': e1, 'e2': e2})

        # C3 zwei Medienwechsel in derselben Millisekunde (Komponente: Dokumentachse eingefroren, zwei echte Ereignisobjekte)
        pg = fresh()
        x = pg.evaluate('''() => { const v = document.getElementById("v"); const t0 = performance.now(); window.axis(0);
          const frozen = performance.now(); performance.now = () => frozen;
          E.dashEpochEvent({ target: v, type: "loadstart", isTrusted: true }); const a = epoch(v);
          E.dashEpochEvent({ target: v, type: "loadstart", isTrusted: true }); const b = epoch(v); return { a, b }; }''')
        check('C3 zwei Wechsel in derselben ms (eingefrorene Achse): verschiedene Generation bei identischem at/by', x['a']['gen'] != x['b']['gen'] and x['a']['at'] == x['b']['at'], x)

        # C4 Shadow DOM (geschlossen): erstes loadstart unsichtbar → Beobachtungsgrenze; zweites über Element-Listener
        pg = fresh()
        pg.evaluate('''async () => { const h = document.getElementById("host").attachShadow({ mode: "closed" }); const v = document.createElement("video");
          v.muted = true; h.appendChild(v); window.sv = v; window.sb = await attach(v); await sleep(50); }''')
        pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('b', 1), seg('b', 2), seg('b', 3)])
        pg.evaluate('() => sleep(30)')
        ea_ = pg.evaluate('() => epoch(window.sv)')   # erste Beobachtung NACH den drei Abrufen
        r0 = pg.evaluate('() => E.dashBindDecision({ manifests: [{ key: "M", hits: HITS.filter((h) => h.mpd === "b"), duration: 0, checkable: true }], from: E.dashFromOf(window.sv), video: {} }).M')
        pg.evaluate('async () => { window.sb = await attach(window.sv); await sleep(50); }')
        eb_ = pg.evaluate('() => epoch(window.sv)')
        check('C4 Shadow DOM: unsichtbares erstes loadstart → Grenze ab Beobachtung (beobachtet, sicher), frühere Abrufe 0; folgendes loadstart über Element-Listener (neue Generation)',
              ea_['by'] == 'beobachtet' and r0['hits'] == 0 and eb_['by'] == 'loadstart' and eb_['gen'] > ea_['gen'] and eb_['safe'], {'a': ea_, 'r0': r0, 'b': eb_})

        # C5 unterdrücktes loadstart/emptied + frühes kadri-ls: 3 Stücke VOR dem neuen Medium – 0; danach 3 Stücke NACH der Beobachtung
        pg = fresh()
        pg.evaluate('''() => { ["loadstart","emptied"].forEach((t) => window.addEventListener(t, (e) => e.stopImmediatePropagation(), true));
          const v = document.getElementById("v"); E.dashEpochNote(v); v.dispatchEvent(new CustomEvent("kadri-ls", { detail: performance.timeOrigin + 1 })); }''')
        pg.evaluate('() => sleep(30)')
        pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('b', 1), seg('b', 2), seg('b', 3)])
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(30); }' % V)
        r0 = pg.evaluate('() => decide(%s, "b")' % V); e0 = pg.evaluate('() => epoch(%s)' % V)
        n = play3(pg, 'v', 'b', 2)
        r1 = pg.evaluate('() => decide(%s, "b")' % V); e1 = pg.evaluate('() => epoch(%s)' % V)
        check('C5 unterdrücktes loadstart + gefälschtes frühes kadri-ls: 3 vorher angefragte Stücke 0 Treffer (Grenze = beobachteter Quellwechsel, nicht kadri-ls)',
              r0['hits'] == 0 and e0['by'] == 'quellwechsel', {'r0': r0, 'e0': e0})
        info('C5 Vertrag: ohne eigenes loadstart, aber mit beobachtetem Quellwechsel zählen danach angefragte Stücke POSITIV (Kandidat) – Grenze ab Beobachtung, kein rückdatierter Medienstart', {'r1': r1, 'e1': e1, 'appends': n})
        check('C5b konservative Beobachtungsgrenze ist sicher und erlaubt Kandidatenevidenz NUR für danach angefragte Stücke (3 Treffer)', r1['hits'] == 3 and e1['safe'] and e1['by'] == 'quellwechsel', {'r1': r1, 'e1': e1})

        # C6 synthetisches loadstart → unsicher; danach ohne neuen vertrauenswürdigen Anhaltspunkt: bleibt es unsicher?
        pg = fresh()
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(30); }' % V)
        pg.evaluate('() => { %s.dispatchEvent(new Event("loadstart")); }' % V)
        eu = pg.evaluate('() => epoch(%s)' % V)
        pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('b', 1), seg('b', 2), seg('b', 3)])
        ru = pg.evaluate('() => decide(%s, "b")' % V)
        check('C6 synthetisches loadstart: Epoche unsicher, danach angefragte Stücke zählen nicht (epoche-unsicher)', eu['safe'] is False and ru['hits'] == 0 and ru['state'] != 'bound', {'e': eu, 'r': ru})
        # gleiche-Dokument-Navigation (pushState; checkNav → dashNavMark), Medium und Quelle unverändert
        pg.evaluate('() => { history.pushState({}, "", "?n=1"); E.dashNavMark(); }')
        en = pg.evaluate('() => epoch(%s)' % V)
        pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('b', 2), seg('b', 3), seg('b', 4)])
        rn = pg.evaluate('() => decide(%s, "b")' % V)
        info('C6b nach seitengesteuerter Navigation (pushState) ohne Medienereignis: Epoche %s, neue Abrufe %s/%s' % (en['by'], rn['hits'], rn['state']), {'e': en, 'r': rn})
        check('C6b Vertragsprüfung: restriktiv invalidierte Epoche wird ohne vertrauenswürdiges Medienereignis/Quellwechsel NICHT wieder positiv (Navigation per pushState)',
              not (en['safe'] and rn['hits'] > 0), {'e': en, 'r': rn})

        # C7 echter emptied vor späterem loadstart (removeAttribute + load, danach neue MSE) und leerer currentSrc
        pg = fresh()
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(30); }' % V)
        ea_ = pg.evaluate('() => epoch(%s)' % V)
        pg.evaluate('async () => { const v = %s; v.removeAttribute("src"); v.load(); await sleep(50); }' % V)
        eb_ = pg.evaluate('() => ({ e: epoch(%s), cs: %s.currentSrc })' % (V, V))
        pg.evaluate('async ([a,b,c]) => { await get(a); await get(b); await get(c); }', [seg('b', 1), seg('b', 2), seg('b', 3)])
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(30); }' % V)
        ec_ = pg.evaluate('() => epoch(%s)' % V); rc = pg.evaluate('() => decide(%s, "b")' % V)
        check('C7 echtes emptied vor späterem loadstart: zwei Generationen, Stücke zwischen emptied und loadstart zählen nicht für das neue Medium',
              eb_['e']['gen'] > ea_['gen'] and ec_['gen'] > eb_['e']['gen'] and ec_['by'] == 'loadstart' and rc['hits'] == 0, {'a': ea_, 'b': eb_, 'c': ec_, 'r': rc})

        # C8 Achsenbruch: Rücksprung der Dokumentachse VOR der Auswertung → unsicher
        pg = fresh()
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(20); }' % V)
        play3(pg, 'v', 'b')
        ok0 = pg.evaluate('() => decide(%s, "b")' % V)
        pg.evaluate('() => { window.axis(-50); E.dashNow(); }')
        r8 = pg.evaluate('() => decide(%s, "b")' % V); e8 = pg.evaluate('() => epoch(%s)' % V)
        check('C8 Rücksprung der Dokumentachse (50 ms) vor der Auswertung: Epoche unsicher, keine positive Entscheidung (vorher bound)', ok0['state'] == 'bound' and r8['state'] != 'bound' and e8['safe'] is False, {'vorher': ok0, 'r': r8, 'e': e8})
        # C9 Achsenbruch WÄHREND der Auswertung: Grenze (dashFromOf) noch sicher, Rücksprung erst beim dashNow() in dashBindDecision
        pg = fresh()
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(20); }' % V)
        play3(pg, 'v', 'b')
        pg.evaluate('() => sleep(300)')
        r9 = pg.evaluate('''() => { const v = document.getElementById("v"); E.dashNow(); const from = E.dashFromOf(v);   // sichere Grenze ermittelt, Achse unmittelbar davor gelesen
          window.stepAfter(1, -100);   // nächster performance.now-Aufruf (dashNow in dashBindDecision) springt 100 ms zurück (Stücke liegen ≥ 300 ms zurück)
          const r = E.dashBindDecision({ manifests: [{ key: "M", hits: HITS.filter((h) => h.mpd === "b"), duration: 0, checkable: true }], from: from, video: {} }).M;
          return { from: from, broken: window.clockBroken(), r: r, after: E.dashBindDecision({ manifests: [{ key: "M", hits: HITS.filter((h) => h.mpd === "b"), duration: 0, checkable: true }], from: E.dashFromOf(v), video: {} }).M }; }''')
        info('C9 Achsenbruch erst im dashNow() der laufenden Auswertung', r9)
        check('C9 Achsenbruch im selben Auswertungsschritt: keine positive Entscheidung, obwohl die Grenze vorher als sicher ermittelt wurde', r9['r']['state'] != 'bound', r9)
        check('C9b nach dem Bruch: Folgeauswertung im selben Dokument geschlossen (epoche-unsicher)', r9['after']['state'] != 'bound' and r9['after']['reason'] == 'epoche-unsicher', r9['after'])
        # C10 Vorwärtssprung der Dokumentachse (+30 s): kein Bruch; Grenze bleibt, aktuelle Stücke werden „nicht-aktiv“
        pg = fresh()
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(20); }' % V)
        play3(pg, 'v', 'b')
        pg.evaluate('() => { window.axis(30000); }')
        r10 = pg.evaluate('() => decide(%s, "b")' % V)
        check('C10 Vorwärtssprung (+30 s, Komponente): keine Bindung aus veralteter Folge (nicht-aktiv), kein Achsenbruch', r10['state'] != 'bound' and pg.evaluate('() => clockBroken()') is False, r10)
        # C11 Wanduhr verschoben (±2 s): Entscheidung unverändert (Date.now nicht in der Evidenz)
        pg = fresh()
        pg.evaluate('async () => { window.sb = await attach(%s); await sleep(20); }' % V)
        play3(pg, 'v', 'b')
        rs = []
        for d in (0, -2000, 2000):
            rs.append(pg.evaluate('(d) => { const rn = Date.now.bind(Date); const save = Date.now; Date.now = () => rn() + d; const r = decide(document.getElementById("v"), "b"); Date.now = save; return [r.state, r.hits]; }', d))
        check('C11 Wanduhr ±2 s (Simulation, kein Systemuhrtest): Entscheidung identisch %s' % rs, rs[0] == rs[1] == rs[2] == ['bound', 3], rs)

        # C12 Pflichtfälle des Vertrags (Komponente, Achse echt): Grenze 10000 relativ zur Dokumentachse
        pg = fresh()
        k = pg.evaluate('''() => { const T = performance.timeOrigin + performance.now() - 30000; const F = T + 10000, N = E.dashNow(); const h = (s, t, i) => ({ rep: 0, idx: i, s: s, t: t });
          const A = (x) => E.dashHitAdmit(x, F, N);
          const out = {};
          out.pre = decideRaw([h(T + 9600, T + 9650, 0), h(T + 9700, T + 9750, 1), h(T + 9800, T + 9850, 2)], F).hits;
          out.eq = A(h(F, F + 10, 0)); out.after = A(h(F + 0.1, F + 10, 0)); out.sgt = A(h(F + 20, F + 10, 0));
          out.fut1 = E.dashHitAdmit(h(F + 10, N + 1, 0), F, N); out.futEq = E.dashHitAdmit(h(F + 10, N, 0), F, N);
          out.nan = A(h(NaN, F + 10, 0)); out.inf = A(h(F + 1, Infinity, 0)); out.nul = A(h(null, F + 10, 0)); out.miss = A({ rep: 0, idx: 0, t: F + 10 });
          out.noFrom = [E.dashHitAdmit(h(F + 1, F + 2, 0), undefined, N), E.dashHitAdmit(h(F + 1, F + 2, 0), 0, N), E.dashHitAdmit(h(F + 1, F + 2, 0), NaN, N), E.dashHitAdmit(h(F + 1, F + 2, 0), Infinity, N)];
          out.decNoFrom = decideRaw([h(F + 100, F + 150, 0), h(F + 200, F + 250, 1), h(F + 300, F + 350, 2)], undefined).state;
          out.decOk = decideRaw([h(F + 100, F + 150, 0), h(F + 200, F + 250, 1), h(F + 300, F + 350, 2)], F).hits;
          return out; }''')
        check('C12 Pflichtfälle Vertrag: 9600/9700/9800 bei Grenze 10000 → 0; s==from nein; s>from ja; s>t nein; t>now (+1 ms) nein; t==now ja; NaN/Infinity/null/fehlend nein; ohne/0/NaN/Infinity-Grenze nein',
              k['pre'] == 0 and k['eq'] is False and k['after'] is True and k['sgt'] is False and k['fut1'] is False and k['futEq'] is True and
              not any([k['nan'], k['inf'], k['nul'], k['miss']]) and k['noFrom'] == [False] * 4 and k['decNoFrom'] != 'bound' and k['decOk'] == 3, k)
    br.close()
srv.shutdown()
print('ERGEBNIS: %d von %d' % (sum(res), len(res)))
sys.exit(0 if all(res) else 1)
