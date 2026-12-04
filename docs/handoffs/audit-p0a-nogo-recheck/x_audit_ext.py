"""Unabhängiger Auditprüfer (Erweiterung, echter Service Worker) – P0-A NO-GO-Recheck.

Aufruf aus <kadri>/tests:  KADRI_EXT=<Fassung> KADRI_CHROMIUM=<chrome> HELPER_HOST_DIR=<harness> xvfb-run -a python3 -u x_audit_ext.py [abschnitte]
Abschnitte: b3 (Produktfassung: geschlossenes Shadow-DOM, echte Eingabe vs. Seitenskript), toctou (B-1 Probe/Wiedergabe-Wechsel),
b2 (opakes Hauptfenster per CSP sandbox), b4 (Sitzungsspeicher: Zugriff, Inhalt, volle Tabelle, ungültige Daten, Zukunftszeit,
Mehr-Tab, SW-Stopp nach Reservierung, Browserneustart).
Alle Eingaben auf Kadris Knopf erfolgen über CDP (DOM.getDocument pierce + Input/Playwright-Maus) – keine Shadow-Root-Abfrage
der Seite. Protokolle enthalten nur Pfade, Cookie-NAMEN und Zähler (auth_probe_servers.py)."""
import json, os, sys, time, urllib.parse, tempfile
sys.path.insert(0, os.getcwd())
import auth_probe_servers as S
from common import check, done, launch, results, shutdown, sync_playwright

A = 'http://www.kadri-a.test:8791/'
CA = 'http://cdn.kadri-a.test:8791/'
LABEL = 'Im Videoplayer öffnen'
SECTIONS = set(sys.argv[1:]) or {'b3', 'toctou', 'b2', 'b4', 'crash'}

# ---------- zusätzliche Serverpfade (nur in diesem Prüfer) ----------
_orig = S.H.do_GET
def do_GET(self):
    u = urllib.parse.urlsplit(self.path)
    q = dict(urllib.parse.parse_qsl(u.query))
    if u.path == '/csp':   # Hauptfenster mit opaker Herkunft (CSP sandbox), sonst wie /page
        body = (S.PAGE % q.get('src', '').replace('"', '%22')).encode()
        self.rec = {'path': u.path, 'host': '', 'port': 0, 'range': '', 'dest': '', 'mode': '', 'origin': 'none', 'cookies': [], 'auth': False, 'ref': False, 'helper': False, 'status': 0, 'sent': 0, 't': time.time()}
        return self.out(200, body, 'text/html; charset=utf-8', True, {'Content-Security-Policy': 'sandbox allow-scripts'})
    if u.path.startswith('/toc/'):
        # TOCTOU: die angemeldete Typprobe (ohne Origin, Range 0-4095, mit Cookie sess) erhält MP4-Bytes; jeder andere Abruf
        # (nativer Player, Seitenprobe) erhält einen HLS-Master (video/mp4, ohne CORS) mit Variante /v2/<n>.m3u8.
        origin = self.headers.get('Origin') or ''
        names = sorted(c.split('=', 1)[0].strip() for c in (self.headers.get('Cookie') or '').split(';') if '=' in c)
        is_probe = not origin and self.headers.get('Range') == 'bytes=0-4095'
        self.rec = {'path': u.path, 'host': (self.headers.get('Host') or '').split(':')[0], 'port': self.server.server_port, 'range': self.headers.get('Range', ''),
                    'dest': self.headers.get('Sec-Fetch-Dest', ''), 'mode': '', 'origin': 'ext' if is_probe else ('page' if origin else 'none'), 'cookies': names,
                    'auth': False, 'ref': False, 'helper': 'Chrome/' not in (self.headers.get('User-Agent') or ''), 'status': 0, 'sent': 0, 't': time.time()}
        S.LOG.append(self.rec)
        if is_probe and 'sess' in names:
            return self.out(206, S.CLIP[:4096], 'video/mp4', False, {'Content-Range': 'bytes 0-4095/%d' % len(S.CLIP)})
        base = 'http://' + self.headers.get('Host')
        name = u.path[5:].rsplit('.', 1)[0]
        t = ('#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-STREAM-INF:BANDWIDTH=150000,RESOLUTION=320x180,CODECS="vp09.00.10.08,opus"\n%s/v2/%s.m3u8\n' % (base, name)).encode()
        return self.out(200, t, 'video/mp4', cors=False)
    return _orig(self)
S.H.do_GET = do_GET

def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)

def page_for(src, base=A, path='page', mark=()):
    u = base + path + '?src=' + urllib.parse.quote(src, safe='')
    if mark: u += '&mark=' + urllib.parse.quote(','.join(mark), safe='')
    return u

# ---------- CDP: Knopf im (auch geschlossenen) Shadow-DOM finden, echte Eingabe ----------
def find_nodes(node, pred, out):
    if pred(node): out.append(node)
    for k in ('children', 'shadowRoots'):
        for c in node.get(k, []) or []: find_nodes(c, pred, out)
    if node.get('templateContent'): find_nodes(node['templateContent'], pred, out)
    return out
def attrs(n):
    a = n.get('attributes') or []
    return dict(zip(a[0::2], a[1::2]))
def dom(cdp):
    return cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
def button_box(cdp):
    root = dom(cdp)
    hits = find_nodes(root, lambda n: n.get('nodeName') == 'BUTTON' and attrs(n).get('aria-label') == LABEL, [])
    if not hits: return None
    try: q = cdp.send('DOM.getBoxModel', {'nodeId': hits[0]['nodeId']})['model']['border']
    except Exception: return None
    xs, ys = q[0::2], q[1::2]
    return (sum(xs) / 4, sum(ys) / 4)
def shadow_modes(cdp):
    root = dom(cdp)
    return [s.get('shadowRootType') for n in find_nodes(root, lambda n: bool(n.get('shadowRoots')), []) for s in n['shadowRoots']]
def own_video_src(cdp):
    root = dom(cdp)
    v = find_nodes(root, lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (attrs(n).get('class') or '').split(), [])
    return attrs(v[0]).get('src', '') if v else None   # None = kein Kadri-Player offen
def wait_button(cdp, pg, secs=15):
    t = time.time()
    while time.time() - t < secs:
        b = button_box(cdp)
        if b: return b
        pg.wait_for_timeout(200)
    return None
def real_tap(cdp, pg):
    b = wait_button(cdp, pg)
    if not b: return False
    pg.mouse.click(b[0], b[1])
    return True
def vv_count(cdp):
    return len(find_nodes(dom(cdp), lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (attrs(n).get('class') or '').split(), []))
def close_player(cdp, pg):
    """Schließen wie ein Nutzer: Steuerleiste per echtem Tipp einblenden, dann echten Tipp auf „Schließen“; verifiziert."""
    for _ in range(4):
        if not vv_count(cdp): return True
        vp = pg.viewport_size or {'width': 400, 'height': 800}
        pg.mouse.click(vp['width'] / 2, vp['height'] / 2); pg.wait_for_timeout(500)
        hits = find_nodes(dom(cdp), lambda n: n.get('nodeName') == 'BUTTON' and attrs(n).get('aria-label') == 'Schließen', [])
        for h in hits:
            try:
                q = cdp.send('DOM.getBoxModel', {'nodeId': h['nodeId']})['model']['border']
                x, y = sum(q[0::2]) / 4, sum(q[1::2]) / 4
                if x > 0 and y > 0: pg.mouse.click(x, y); break
            except Exception: pass
        pg.wait_for_timeout(1200)
    ok = not vv_count(cdp)
    if not ok: print('WARN Player ließ sich nicht schließen', flush=True)
    return ok
def open_page(pg, url, marked=False):
    pg.goto(url)
    if marked: pg.wait_for_function('window.marked === true', timeout=10000)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
def ext(i, **f): return S.since(i, origin='ext', **f)
def native(i, path): return [e for e in S.LOG[i:] if e['path'] == path and e['origin'] == 'none' and not e['helper'] and e['range'] != 'bytes=0-1']
def isolated_eval(pg, expr):
    """Ausdruck in der isolierten Welt des Inhaltsskripts (Hauptfenster) auswerten – über CDP, nicht über die Seite."""
    cdp = pg.context.new_cdp_session(pg)
    ctxs = []
    cdp.on('Runtime.executionContextCreated', lambda e: ctxs.append(e['context']))
    cdp.send('Runtime.enable')
    pg.wait_for_timeout(300)
    iso = [c for c in ctxs if (c.get('auxData') or {}).get('type') == 'isolated' and (c.get('auxData') or {}).get('isDefault') is False]
    if not iso: return {'error': 'keine isolierte Welt'}
    r = cdp.send('Runtime.evaluate', {'expression': expr, 'contextId': iso[0]['id'], 'awaitPromise': True, 'returnByValue': True})
    return r.get('result', {}).get('value', r.get('exceptionDetails', {}).get('exception', {}).get('description', r))

def stop_worker(ctx, pg, sw_url):
    cdp = ctx.new_cdp_session(pg)
    versions = []
    cdp.on('ServiceWorker.workerVersionUpdated', lambda e: versions.extend(e.get('versions', [])))
    cdp.send('ServiceWorker.enable')
    for _ in range(100):
        if any(v.get('scriptURL') == sw_url and v.get('status') == 'activated' for v in versions): break
        pg.wait_for_timeout(50)
    c = [v for v in versions if v.get('scriptURL') == sw_url and v.get('status') == 'activated']
    if not c: return False
    cdp.send('ServiceWorker.stopWorker', {'versionId': c[-1]['versionId']})
    for _ in range(100):
        if any(v.get('scriptURL') == sw_url and v.get('runningStatus') == 'stopped' for v in versions): return True
        pg.wait_for_timeout(50)
    return False
def ext_page(ctx, ext_id):
    o = ctx.new_page(); o.goto('chrome-extension://%s/options.html' % ext_id); return o

SESS = {'name': 'sess', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'}

def sec_b3(ctx, sw):
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    ctx.add_cookies([SESS])
    src = CA + 'videos/b3a.mp4?auth=1&nocors=1'
    open_page(pg, page_for(src))
    b = wait_button(cdp, pg)
    modes = shadow_modes(cdp)
    page_sees = pg.evaluate('() => Array.from(document.querySelectorAll("*")).filter((e) => e.shadowRoot).length')
    report('B-3 Fassung', shadowModes=modes, pageVisibleShadowRoots=page_sees, button=bool(b))
    if not b:
        check('B-3 Produktfassung: Kadri-Knopf erreicht (sonst ungültig)', False, 'kein Knopf'); return
    closed = 'closed' in modes and page_sees == 0
    i = len(S.LOG)
    # Seitenskript-Angriffe (MAIN-Welt): Host-Element, Koordinaten, synthetische Zeiger-/Tastatur-/Klickereignisse
    pg.evaluate('''([x, y]) => {
      const hosts = Array.from(document.documentElement.querySelectorAll("*")).filter((e) => getComputedStyle(e).zIndex === "2147483647");
      const at = document.elementFromPoint(x, y);
      const targets = Array.from(new Set(hosts.concat(at ? [at] : []).concat(Array.from(document.body.parentNode.children))));
      for (const t of targets) {
        try { t.click(); } catch (e) {}
        for (const ty of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
          const Ev = ty.startsWith("pointer") ? PointerEvent : MouseEvent;
          try { t.dispatchEvent(new Ev(ty, { bubbles: true, composed: true, cancelable: true, clientX: x, clientY: y, isPrimary: true, pointerType: "touch" })); } catch (e) {}
        }
        try { t.focus && t.focus(); t.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, composed: true })); t.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", bubbles: true, composed: true })); } catch (e) {}
        try { t.dispatchEvent(new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true, composed: true })); } catch (e) {}
      }
      for (const e of Array.from(document.querySelectorAll("*"))) { if (e.shadowRoot) for (const b of e.shadowRoot.querySelectorAll("button")) { try { b.click(); } catch (x) {} } }
      const v = document.getElementById("v"); ["click", "dblclick", "touchend", "pointerup"].forEach((ty) => { try { v.dispatchEvent(new Event(ty, { bubbles: true, composed: true })); } catch (e) {} });
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "p", bubbles: true }));
    }''', [b[0], b[1]])
    pg.wait_for_timeout(5000)
    opened = own_video_src(cdp)
    n_script = len(ext(i, path='/videos/b3a.mp4'))
    report('B-3 Seitenskript', authProbes=n_script, playerOpen=opened is not None)
    check('B-3 Produktfassung: Seitenskript (Host-click, elementFromPoint, synthetische Zeiger/Tastatur, Video-Ereignisse) löst keinen Öffnungsvorgang und keine angemeldete Typprobe aus',
          closed and n_script == 0 and opened is None, dict(closed=closed, authProbes=n_script, playerOpen=opened is not None))
    # Echte Eingabe (CDP-Maus, isTrusted) auf den Knopf – frisches Dokument (der Angriff oben darf die Kontrolle nicht stören)
    open_page(pg, page_for(src))
    i = len(S.LOG)
    tapped = real_tap(cdp, pg)
    report('B-3 echte Eingabe Knopf', found=tapped)
    pg.wait_for_timeout(8000)
    e = ext(i, path='/videos/b3a.mp4')
    own = own_video_src(cdp)
    nat = native(i, '/videos/b3a.mp4')
    report('B-3 echte Eingabe', authProbes=S.cls(e), ownSrc=bool(own), native=len(nat), all=[(x['origin'], x['range'], x['cookies'], x['helper']) for x in S.since(i, path='/videos/b3a.mp4')])
    check('B-3 Produktfassung, echte Eingabe: genau eine angemeldete Typprobe (Cookie sess), eigener Player setzt die Quelle (src)', len(e) == 1 and 'sess' in e[0]['cookies'] and bool(own),
          dict(authProbes=len(e), ownSrc=bool(own), native=len(nat)))
    # Seite schreibt nach dem Tipp orig.src mehrfach um (gleiche Site, neue Adressen): kein weiterer Abruf in diesem Vorgang
    i = len(S.LOG)
    pg.evaluate('''() => { let n = 0; window.__rot = setInterval(() => { const v = document.getElementById("v"); v.src = "%svideos/b3rot" + (n++) + ".mp4?auth=1&nocors=1"; v.play().catch(() => {}); }, 60); }''' % CA)
    pg.wait_for_timeout(6000)
    pg.evaluate('() => clearInterval(window.__rot)')
    rot = [x for x in ext(i) if x['path'].startswith('/videos/b3rot')]
    check('B-3 nach dem Tipp: Umschreiben von orig.src (100 Adressen) erzeugt keine angemeldete Typprobe', not rot, dict(authProbes=len(rot)))
    close_player(cdp, pg)
    # Nach dem Schließen: Seite wechselt Quelle, ohne Tipp → kein Abruf
    i = len(S.LOG)
    pg.evaluate('() => { const v = document.getElementById("v"); v.src = "%svideos/b3after.mp4?auth=1&nocors=1"; v.play().catch(() => {}); }' % CA)
    pg.wait_for_timeout(4000)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.wait_for_timeout(2500)
    check('B-3 nach dem Schließen: Quellenwechsel der Seite ohne Tipp erzeugt keine angemeldete Typprobe (kein Restbudget)', not ext(i), dict(ext=S.cls(ext(i))))
    # Zweiter echter Vorgang, neue Adresse: eigenes Budget (positiv)
    open_page(pg, page_for(CA + 'videos/b3after.mp4?auth=1&nocors=1'))   # zweiter Vorgang in frischem Dokument
    i = len(S.LOG)
    t2 = real_tap(cdp, pg)
    pg.wait_for_timeout(7000)
    e2 = ext(i, path='/videos/b3after.mp4')
    report('B-3 zweiter Vorgang', found=t2, playerOpen=own_video_src(cdp) is not None, all=[(x['path'], x['origin'], x['range']) for x in S.since(i)][:12])
    check('B-3 zweiter echter Vorgang (neue Adresse): genau eine weitere angemeldete Typprobe', len(e2) == 1, dict(ext=S.cls(e2)))
    close_player(cdp, pg)
    pg.wait_for_timeout(3000)
    # Wiederöffnen derselben Adresse (10-min-Sperre): kein Abruf, kein Start – Funktionsverlust messen
    def vv_nodes():
        return [(attrs(n).get('src', '')[-22:], n['nodeId']) for n in find_nodes(dom(cdp), lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (attrs(n).get('class') or '').split(), [])]
    pg.evaluate('() => document.getElementById("v").play().catch(() => {})')
    pg.wait_for_timeout(2000)
    before = vv_nodes()
    i = len(S.LOG)
    real_tap(cdp, pg)
    trace = []
    for _ in range(6): pg.wait_for_timeout(1000); trace.append(vv_nodes())
    own = own_video_src(cdp)
    report('B-3/Funktion Wiederöffnen Verlauf', before=before, trace=trace, ownPlaying=pg.evaluate('() => document.getElementById("v").paused'))
    report('B-3/Funktion Wiederöffnen gleiche Adresse', ext=len(ext(i)), ownSrc=bool(own), playerOpen=own is not None)
    close_player(cdp, pg)
    pg.close()

def sec_toctou(ctx, sw):
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    ctx.add_cookies([SESS])
    src, var = CA + 'toc/t1.mp4', CA + 'v2/t1.m3u8'
    open_page(pg, page_for(src, mark=(var,)), marked=True)
    i = len(S.LOG)
    if not real_tap(cdp, pg):
        check('TOCTOU: Kadri-Knopf erreicht (sonst ungültig)', False, 'kein Knopf'); return
    pg.wait_for_timeout(9000)
    own = own_video_src(cdp)
    e = ext(i, path='/toc/t1.mp4')
    nm, nv = native(i, '/toc/t1.mp4'), native(i, '/v2/t1.m3u8')
    report('TOCTOU Probe=MP4, Wiedergabeabruf=HLS', probe=S.cls(e), ownSrc=bool(own), nativeMaster=len(nm), nativeVariant=len(nv))
    print('INFO TOCTOU (prinzipielle Grenze getrennter Abrufe, nicht als PASS/FAIL gezählt): Probe %d, eigenes natives Laden %s, native Masterabrufe %d, native Abrufe der als MPD bekannten Variante %d'
          % (len(e), bool(own), len(nm), len(nv)), flush=True)
    close_player(cdp, pg); pg.close()

def sec_b2(ctx, sw):
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                     {'name': 'strict', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'Strict'}])
    for label, src in (('ohne CORS (Typprobe)', CA + 'videos/b2csp.mp4?nocors=1'), ('mit CORS (player-resolve)', CA + 'videos/b2cspr.mp4')):
        path = urllib.parse.urlsplit(src).path
        j = len(S.LOG)
        try:
            open_page(pg, page_for(src, path='csp'))
        except Exception as ex:
            report('B-2 CSP-sandbox ' + label, reached=False, err=str(ex)[:80]); continue
        nat = [e for e in S.LOG[j:] if e['path'] == path and e['origin'] == 'none']
        i = len(S.LOG)
        if not real_tap(cdp, pg):
            report('B-2 CSP-sandbox ' + label, reached=False, nativeCookies=sorted(set(sum((e['cookies'] for e in nat), []))))
            print('INFO B-2 opakes Hauptfenster %s: kein Kadri-Knopf – keine Aussage' % label, flush=True); continue
        pg.wait_for_timeout(7000)
        reqs = S.since(i, path=path)
        auth = [e for e in reqs if e['origin'] == 'ext']; res = [e for e in reqs if e['range'] == 'bytes=0-1']
        report('B-2 CSP-sandbox ' + label, nativeCookies=sorted(set(sum((e['cookies'] for e in nat), []))), probe=S.cls(auth), resolve=S.cls(res), own=bool(own_video_src(cdp)))
        check('B-2 opakes Hauptfenster (CSP sandbox) %s: keine Kadri-Anfrage mit Cookies' % label, not [e for e in auth + res if e['cookies']], dict(probe=S.cls(auth), resolve=S.cls(res)))
        close_player(cdp, pg)
    pg.close()

def sec_b4(ctx, sw, user_dir, p):
    ext_id = sw.url.split('/')[2]
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    ctx.add_cookies([SESS])
    opt = ext_page(ctx, ext_id)
    get_store = lambda: opt.evaluate('() => chrome.storage.session.get("kadriTypeProbeThrottle").then((o) => o.kadriTypeProbeThrottle || null)')
    # Zugriff aus nicht vertrauenswürdigen Kontexten
    open_page(pg, page_for(CA + 'videos/b4x.mp4?nocors=1'))
    iso = isolated_eval(pg, '(async () => { try { await chrome.storage.session.get(null); return "lesbar"; } catch (e) { return "verweigert: " + e.message; } })()')
    main = pg.evaluate('() => typeof chrome !== "undefined" && chrome.storage ? "vorhanden" : "nicht vorhanden"')
    report('B-4 Zugriff', isolatedWorld=iso, mainWorld=main)
    check('B-4 chrome.storage.session aus dem Inhaltsskript (isolierte Welt) verweigert, in der Seite nicht vorhanden', isinstance(iso, str) and iso.startswith('verweigert') and main == 'nicht vorhanden', dict(iso=iso, main=main))
    # Mehrere Tabs gleichzeitig, gleiche Adresse
    src = CA + 'videos/b4par.mp4?auth=1&nocors=1&ext=delay&ms=1500'
    tabs = [pg, ctx.new_page()]
    cdps = [cdp, ctx.new_cdp_session(tabs[1])]
    for t in tabs: open_page(t, page_for(src))
    boxes = [wait_button(c, t) for c, t in zip(cdps, tabs)]
    i = len(S.LOG)
    for t, b in zip(tabs, boxes):
        if b: t.mouse.click(b[0], b[1])
    pg.wait_for_timeout(6000)
    n = len(ext(i, path='/videos/b4par.mp4'))
    check('B-4 zwei Tabs gleichzeitig, gleiche Adresse: genau ein angemeldeter Abruf', n == 1 and all(boxes), dict(ext=n, buttons=[bool(b) for b in boxes]))
    for c, t in zip(cdps, tabs): close_player(c, t)
    tabs[1].close()
    # Inhalt des Speichers
    st = get_store() or {}
    report('B-4 Speicherinhalt', entries=len(st), sample=list(st.values())[:2], keyLens=sorted(set(len(k) for k in st)))
    check('B-4 Speicher: keine Adresse/Query/Cookie/file im Klartext', not any(x in json.dumps(st) for x in ('kadri', 'videos', 'auth', 'sess', 'file')), list(st.values())[:3])
    # SW-Stopp unmittelbar nach der Reservierung (Probe hängt beim Server)
    src = CA + 'videos/b4stop.mp4?auth=1&nocors=1&ext=delay&ms=6000'
    open_page(pg, page_for(src))
    i = len(S.LOG)
    real_tap(cdp, pg)
    t0 = time.time()
    while time.time() - t0 < 5 and not ext(i, path='/videos/b4stop.mp4'): pg.wait_for_timeout(50)
    stopped = stop_worker(ctx, pg, sw.url)
    close_player(cdp, pg)
    open_page(pg, page_for(src))
    j = len(S.LOG)
    real_tap(cdp, pg)
    pg.wait_for_timeout(5000)
    again = len(ext(j, path='/videos/b4stop.mp4'))
    check('B-4 SW-Stopp während der angemeldeten Anfrage: Sperre bleibt, kein zweiter Abruf nach Neustart', stopped and again == 0, dict(stopped=stopped, first=len(ext(i, path='/videos/b4stop.mp4')), again=again))
    close_player(cdp, pg)
    opt.close(); opt = ext_page(ctx, ext_id)
    # Zukunftszeit (entspricht Rückstellen der Systemuhr): gespeicherter Eintrag mit at > now
    src = CA + 'videos/b4clock.mp4?auth=1&nocors=1'
    open_page(pg, page_for(src)); i = len(S.LOG); real_tap(cdp, pg); pg.wait_for_timeout(5000); close_player(cdp, pg)
    first = len(ext(i, path='/videos/b4clock.mp4'))
    opt.evaluate('() => chrome.storage.session.get("kadriTypeProbeThrottle").then((o) => { const t = o.kadriTypeProbeThrottle || {}; for (const k in t) t[k].at = Date.now() + 120000; return chrome.storage.session.set({ kadriTypeProbeThrottle: t }); })')
    open_page(pg, page_for(src)); i = len(S.LOG); real_tap(cdp, pg); pg.wait_for_timeout(5000); close_player(cdp, pg)
    print('INFO B-4 Systemzeit-Sprung (gespeicherte Zeitpunkte 2 min in der Zukunft): erster Versuch %d, danach erneut %d angemeldeter Abruf/Abrufe' % (first, len(ext(i, path='/videos/b4clock.mp4'))), flush=True)
    # Ungültige gespeicherte Daten
    opt.evaluate('() => chrome.storage.session.set({ kadriTypeProbeThrottle: "kaputt" })')
    open_page(pg, page_for(src)); i = len(S.LOG); real_tap(cdp, pg); pg.wait_for_timeout(5000); close_player(cdp, pg)
    print('INFO B-4 ungültige gespeicherte Daten ("kaputt"): %d angemeldeter Abruf/Abrufe derselben Adresse' % len(ext(i, path='/videos/b4clock.mp4')), flush=True)
    # Volle Tabelle: 256 gültige Einträge einer fremden Site → unabhängige Site
    opt.evaluate('''() => { const t = {}; for (let i = 0; i < 256; i++) t[("k" + i).padStart(40, "0")] = { at: Date.now() }; return chrome.storage.session.set({ kadriTypeProbeThrottle: t }); }''')
    src = CA + 'videos/b4full.mp4?auth=1&nocors=1'
    open_page(pg, page_for(src))
    cnt0 = opt.evaluate('() => chrome.storage.session.get("kadriTypeProbeThrottle").then((o) => Object.keys(o.kadriTypeProbeThrottle || {}).length)')
    i = len(S.LOG); real_tap(cdp, pg); pg.wait_for_timeout(5000)
    cnt1 = opt.evaluate('() => chrome.storage.session.get("kadriTypeProbeThrottle").then((o) => Object.keys(o.kadriTypeProbeThrottle || {}).length)')
    report('B-4 volle Tabelle Speicher', vorTipp=cnt0, nachTipp=cnt1, alle=[(x['path'], x['origin']) for x in S.since(i)])
    full = len(ext(i, path='/videos/b4full.mp4')); own = own_video_src(cdp); close_player(cdp, pg)
    print('INFO B-4 volle Tabelle (256 aktive Einträge): angemeldete Abrufe %d, eigener Player startet %s' % (full, bool(own)), flush=True)
    opt.evaluate('() => chrome.storage.session.remove("kadriTypeProbeThrottle")')
    # Browserneustart: Sitzungsspeicher leer
    src = CA + 'videos/b4restart.mp4?auth=1&nocors=1'
    open_page(pg, page_for(src)); i = len(S.LOG); real_tap(cdp, pg); pg.wait_for_timeout(5000); close_player(cdp, pg)
    before = len(ext(i, path='/videos/b4restart.mp4'))
    opt.close(); pg.close()
    return ('restart', src, before)

def after_restart(ctx, sw, src, before):
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    ctx.add_cookies([SESS])
    open_page(pg, page_for(src)); i = len(S.LOG); real_tap(cdp, pg); pg.wait_for_timeout(5000); close_player(cdp, pg)
    print('INFO B-4 Browserneustart (gleiches Profil): vorher %d, nach Neustart %d angemeldeter Abruf/Abrufe derselben Adresse' % (before, len(ext(i, path=urllib.parse.urlsplit(src).path))), flush=True)


def sec_crash(p):
    """B-5: Browserabsturz (SIGKILL des Chromium-Hauptprozesses) während der Kopfphase einer angemeldeten Typprobe."""
    import signal, subprocess
    user_dir = tempfile.mkdtemp(prefix='kadri-crash-')
    ctx, sw, _ = launch(p, user_dir=user_dir, extra_args=ARGS)
    ext_id = sw.url.split('/')[2]
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    ctx.add_cookies([SESS])
    src = CA + 'videos/crash.mp4?auth=1&nocors=1&ext=delay&ms=15000'
    open_page(pg, page_for(src))
    i = len(S.LOG)
    real_tap(cdp, pg)
    t0 = time.time()
    while time.time() - t0 < 6 and not ext(i, path='/videos/crash.mp4'): pg.wait_for_timeout(50)
    opt = ext_page(ctx, ext_id)
    during = opt.evaluate('() => chrome.declarativeNetRequest.getSessionRules().then((r) => (r.find((x) => x.id === 80) || {condition: {}}).condition.excludedRequestDomains || [])')
    pids = subprocess.run(['pgrep', '-f', 'user-data-dir=' + user_dir], capture_output=True, text=True).stdout.split()
    main = [x for x in pids if '--type=' not in open('/proc/%s/cmdline' % x).read().replace('\0', ' ')]
    for x in main: os.kill(int(x), signal.SIGKILL)
    time.sleep(2)
    try: ctx.close()
    except Exception: pass
    ctx, sw, _ = launch(p, user_dir=user_dir, extra_args=ARGS)
    opt = ext_page(ctx, ext_id)
    after = opt.evaluate('() => chrome.declarativeNetRequest.getSessionRules().then((r) => ({ ids: r.map((x) => x.id).sort((a, b) => a - b), ex: (r.find((x) => x.id === 80) || {condition: {}}).condition.excludedRequestDomains || [] }))')
    report('B-5 Absturz', during=during, killed=len(main), afterRestart=after)
    check('B-5 Browserabsturz in der Kopfphase: nach Neustart keine Regel-80-Ausnahme (Sitzungsregeln verworfen bzw. neu gesetzt)', bool(during) and bool(main) and not after['ex'], dict(during=during, killed=len(main), after=after))
    ctx.close()

ARGS = ['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1', '--ignore-certificate-errors', '--no-proxy-server']
S.start()
try:
    with sync_playwright() as p:
        user_dir = tempfile.mkdtemp(prefix='kadri-audit-')
        ctx, sw, _ = launch(p, user_dir=user_dir, extra_args=ARGS)
        pending = None
        try:
            if 'b3' in SECTIONS: sec_b3(ctx, sw)
            if 'toctou' in SECTIONS: sec_toctou(ctx, sw)
            if 'b2' in SECTIONS: sec_b2(ctx, sw)
            if 'b4' in SECTIONS: pending = sec_b4(ctx, sw, user_dir, p)
        finally:
            ctx.close()
        if 'crash' in SECTIONS: sec_crash(p)
        if pending:
            ctx, sw, _ = launch(p, user_dir=user_dir, extra_args=ARGS)
            try: after_restart(ctx, sw, pending[1], pending[2])
            finally: ctx.close()
finally:
    S.stop(); shutdown()
done()
raise SystemExit(0 if all(results) else 1)
