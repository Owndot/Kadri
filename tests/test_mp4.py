# Direkte MP4-Downloads über Kadri Helper (Phase C3) im echten Chromium mit Kadri (dist/test) gegen den echten
# ChannelServer UND die echte Download-Engine der Kadri Helper (Desktop-Harness, Download-Modus; nur die Android-Ablage
# ist ein Ordner). Medien von einem eigenen Testserver (127.0.0.1:8791, tests/web/clip.mp4 = VP9 in MP4).
# Geprüft: kein Eintrag ohne Kopplung; Start nur nach Tipp; öffentliche MP4; Fortschritt (Player-Menü, Kadri-Menü);
# Doppeltipp; Neustart des Service Workers; Abbruch; Verbindungsabbruch; Neustart des Helfers; Neustart des Browsers;
# fehlende Speicherberechtigung (Android 8–9); Seite mit Anmeldung (kontrollierter Fehler, nie Cookies); keine URL in
# Speicher, Hinweisen oder Menü; der alte Port bleibt unberührt.
#   HELPER_HOST_DIR=<Helper-Repository: tests/java/channel/build.sh OUT>
import http.server, threading, time, json, urllib.parse, html
from common import *
from common import check as report


def check(name, ok, info=''):
    # Auch ein fehlgeschlagener Test darf keine synthetische Signatur oder
    # Sitzungsdaten aus einer Diagnose, einer URL oder Serverbeobachtung drucken.
    if re.search(r'(?i)secret|alt-[ab]|sig(?:=|%3d)|token(?:=|%3d)|sess=|abc123|authorization:|cookie:', str(info)):
        info = '[vertrauliche Prüfdaten ausgeblendet]'
    report(name, ok, info)


# ---------- Medienserver (Range für den Browser; langsam nur für den Helfer = Anfragen ohne Sec-Fetch-Mode) ----------
CLIP = open(os.path.join(WEB, 'clip.mp4'), 'rb').read()
MHITS = []
# Der Prüfer verlangt einen noch laufenden Download beim Wiederöffnen.
# Bei langsamen Browserstarts die Übertragung bis zur Messung drosseln.
restart_streaming = threading.Event()
restart_observed = threading.Event()
restart_finished = threading.Event()
BROWSER_GATES = {}  # path -> (request observed, release response); only for the loading-candidate regression
class M(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/c3-loading.html':
            # Real element identity. Hold only Kadri's later fetch, never the page video.
            body = (b'<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">'
                    b'<title>Loading candidate</title><body><video id=v muted autoplay playsinline loop '
                    b'style="width:100%;display:block" src="/videos/pending.mp4"></video></body>')
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.end_headers()
            self.wfile.write(body); return
        if u.path == '/c3-iframe.html':
            ad = ('<iframe style="width:300px;height:170px" src="' + html.escape(q['ad'], quote=True) + '"></iframe>') if q.get('ad') else ''
            body = ('<!doctype html><title>Frame host</title><iframe allow="autoplay; fullscreen" style="width:100%;height:700px" src="' + html.escape(q['frame'], quote=True) + '"></iframe>' + ad).encode()
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.end_headers()
            self.wfile.write(body); return
        if u.path == '/c3-ad.html':
            # Werbung in eigenem Fenster: eigenes Video mit eigener MP4 (darf nie dem Hauptvideo zugeordnet werden)
            body = ('<!doctype html><title>Ad</title><video muted autoplay loop playsinline style="width:100%" preload=auto>'
                    '<source src="http://127.0.0.1:8791/videos/ad.mp4" type="video/mp4" size="1080"></video>').encode()
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.end_headers()
            self.wfile.write(body); return
        # Öffentliche Gerätetestseite unverändert aus dem Repository (Seite, hls.js, HLS-Material, 60-s-MP4): hier, weil der
        # Desktop-Harness des Helfers nur diesen Testport erlaubt
        static = None
        if u.path.startswith(('/public/', '/hls/')) or u.path in ('/hls.min.js', '/mp4.html'):
            fp = os.path.normpath(os.path.join(WEB, u.path.lstrip('/')))
            if not fp.startswith(WEB + os.sep) or not os.path.isfile(fp):
                self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
            static = open(fp, 'rb').read()
        browser = bool(self.headers.get('Sec-Fetch-Mode'))
        MHITS.append({'path': u.path, 'dest': self.headers.get('Sec-Fetch-Dest'), 'query': u.query, 'browser': browser, 'cookie': self.headers.get('Cookie', ''), 'auth': self.headers.get('Authorization', ''), 'ref': self.headers.get('Referer', ''), 'range': self.headers.get('Range', '')})
        gate = BROWSER_GATES.get(u.path) if browser and self.headers.get('Sec-Fetch-Dest') == 'empty' else None
        if gate:
            gate[0].set()
            if not gate[1].wait(15): return
        # Vergleichsabrufe der Diagnose (seit b40e3f5: A ohne Cookies/Referer, B mit Referer ohne Cookies, je eine normale
        # GET-Anfrage ohne Range): hier wie ein Server, der ohne Sitzung 404 gibt
        if browser and q.get('anon404') == '1' and not self.headers.get('Range') and not self.headers.get('Cookie'):
            self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        if not browser and q.get('late404') == '1':   # Helfer bekommt 404 erst nach 4 s (Player ist dann schon zu)
            time.sleep(4); self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        if not browser and q.get('missing') in ('404', '410'):
            self.send_response(int(q['missing'])); self.send_header('Content-Length', '0'); self.end_headers(); return
        if q.get('auth') == '1' and 'sess=' not in (self.headers.get('Cookie') or ''):
            self.send_response(403); self.send_header('Content-Length', '0'); self.end_headers(); return
        data = CLIP if static is None else static
        ctype = 'video/mp4' if static is None else {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.m3u8': 'application/vnd.apple.mpegurl',
                                                    '.mp4': 'video/mp4', '.m4s': 'video/iso.segment'}.get(os.path.splitext(u.path)[1], 'application/octet-stream')
        start, end, code = 0, len(data) - 1, 200
        m = re.match(r'bytes=(\d*)-(\d*)$', self.headers.get('Range') or '')
        if m: start = int(m.group(1) or 0); end = min(int(m.group(2)) if m.group(2) else len(data) - 1, len(data) - 1); code = 206
        self.send_response(code)
        self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(end - start + 1)); self.send_header('ETag', '"kadri-clip-v1"' if static is None else '"kadri-static-%d"' % len(data))
        self.send_header('Accept-Ranges', 'bytes'); self.send_header('Cache-Control', 'no-store'); self.send_header('Access-Control-Allow-Origin', '*')
        # Der kontrollierte MP4-Pfad muss bei fremder Origin den Bereich validieren können.
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, ETag')
        if code == 206: self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, len(data)))
        self.end_headers()
        body = data[start:end + 1]; rate = 0 if browser else int(q.get('rate', '0'))
        try:
            if not rate: self.wfile.write(body); return
            step = max(1024, rate // 10)
            restart = u.path == '/videos/browser.mp4'
            for i in range(0, len(body), step):
                self.wfile.write(body[i:i + step])
                self.wfile.flush()
                if restart:
                    restart_streaming.set()
                    if i + step >= len(body):
                        restart_finished.set()
                    if i >= 50000 and not restart_observed.is_set():
                        restart_observed.wait(0.45)
                time.sleep(0.1)
        except Exception: pass
msrv = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), M); msrv.daemon_threads = True
threading.Thread(target=msrv.serve_forever, daemon=True).start()
helper_hits = lambda p: [x for x in MHITS if x['path'] == p and not x['browser']]
page = lambda src, login=False: B + 'mp4.html?' + ('login=1&' if login else '') + 'src=' + urllib.parse.quote(src)

ITEM = 'Mit Kadri Helper herunterladen'
QUAL = re.compile(r'^(\d{3,4}p|Datei \d+)( \(\d+\))?$')   # weitere Dateien stehen unter „Mehr“ mit Qualität oder Nummer
OFFER = lambda l: l == ITEM or bool(QUAL.match(l))
OFFERS = lambda items: [l + ' · ' + sub for l, sub in items if OFFER(l)]
def dl_menu(pg):
    pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dispatchEvent(new MouseEvent("contextmenu", { bubbles: true }))' % R); time.sleep(0.4)
    return pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).map(b => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")])' % R)
def wait_item(pg, pred, secs=12):
    end = time.time() + secs; items = []
    while time.time() < end:
        items = dl_menu(pg)
        if pred(items): return items
        close_menu(pg); time.sleep(0.5)
    return items
def start_item(pg, path, what):
    """Harte Startvoraussetzung vor jedem gestarteten Download: Eintrag vorhanden und Tipp tatsächlich ausgeführt.
    Fehlt etwas, wird das sofort als eigener Fehler mit redigierter Diagnose gemeldet (Zustand des Players, Menü,
    Prüfstand von Kadri Helper) – statt erst als Folgefehler der nachgelagerten Prüfungen. Keine Adressen im Protokoll."""
    items = wait_item(pg, lambda it: any(l == ITEM for l, _ in it))
    shown = any(l == ITEM for l, _ in items)
    diag = '' if shown else player_diag(pg, path)   # Menü des letzten Versuchs ist noch offen
    close_menu(pg)
    check('%s: Startvoraussetzung – Eintrag „%s“ vorhanden' % (what, ITEM), shown, diag)
    if not shown: return False
    dl_menu(pg); ok = pick(pg, ITEM)
    check('%s: Startvoraussetzung – Tipp auf den Eintrag ausgeführt' % what, ok, '' if ok else player_diag(pg, path))
    return ok
HEAD = '() => { const x = %s.querySelector(".vmenu.on .dht span"); return x ? x.textContent : ""; }' % R   # Kopf des Blatts: Qualität · Länge
def pick_res(pg, res):
    """Datei dieser Qualität: der Knopf, wenn der Kopf sie nennt, sonst ihre Zeile unter „Mehr“."""
    return pick(pg, ITEM if pg.evaluate(HEAD).startswith(res) else res)
# Survive page changes, iframes and browser restart. Keep counts only, before output masking.
NOTICE = re.compile(r'(?i)https?:|127[.]0[.]0[.]1|SECRET|[.]mp4\b|sig=|token=|/videos/|abc123')
notice_counts = [0, 0]


def count_notice(text):
    if text.strip():
        notice_counts[0] += 1
        notice_counts[1] += int(bool(NOTICE.search(text)))


def observe_notices(ctx):
    ctx.expose_function('measureNotice', count_notice)


def watch_toasts(pg):
    pg.evaluate('''() => {
      const t = %s.querySelector(".toast");
      if (t.__measured) return;
      t.__measured = true;
      window.__toasts = [];
      const collect = text => {
        if (!text) return;
        window.__toasts.push(text);
        window.measureNotice(text);
      };
      collect(t.textContent);
      new MutationObserver(rows => {
        for (const row of rows) {
          if (row.oldValue) collect(row.oldValue);
          for (const n of row.addedNodes) collect(n.textContent);
        }
        collect(t.textContent);
      }).observe(t, {childList:true, characterData:true, characterDataOldValue:true, subtree:true});
    }''' % R)


def toasts(pg): return pg.evaluate('() => window.__toasts || []')
def wait_toast(pg, text, secs=30):
    end = time.time() + secs
    while time.time() < end:
        if any(text in t for t in toasts(pg)): return True
        time.sleep(0.3)
    return False
def player(pg, url):
    open_player(pg, url); watch_toasts(pg)
def close_player(pg):
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.6)
def files(h): return h.cmd('dl-files').split(' ')[1:]
def playing(pg):
    a = pg.evaluate('() => %s.querySelector(".vv").currentTime' % R); time.sleep(1.0)
    return pg.evaluate('() => %s.querySelector(".vv").currentTime' % R) > a + 0.5
def stop_worker(ctx, pg, sw):
    cdp = ctx.new_cdp_session(pg); versions = []
    cdp.on('ServiceWorker.workerVersionUpdated', lambda e: versions.extend(e.get('versions', [])))
    cdp.send('ServiceWorker.enable')
    for _ in range(100):
        if any(v.get('scriptURL') == sw.url and v.get('status') == 'activated' for v in versions): break
        pg.wait_for_timeout(50)
    c = [v for v in versions if v.get('scriptURL') == sw.url and v.get('status') == 'activated']
    if not c: return False
    cdp.send('ServiceWorker.stopWorker', {'versionId': c[-1]['versionId']}); return True

helper = ChannelHelper()
check('echter Kanal-Helfer mit Download-Engine', helper.ready.startswith('READY') and helper.cmd('downloads 8791') == 'DOWNLOADS on')
with sync_playwright() as p:
    ctx, sw, udir = launch(p)
    ext_id = sw.url.split('/')[2]
    observe_notices(ctx)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    # ---------- ohne Kopplung: kein Helfer-Weg, nichts an den Helfer ----------
    player(pg, page('/videos/pub.mp4?sig=SECRET-A'))
    time.sleep(1.5)
    items = [l for l, _ in dl_menu(pg)]; close_menu(pg)
    # Datei von einem anderen Server (127.0.0.1:8791, Seite :8790): seit 1.12.31 lädt der Browser sie über den Hintergrund als Datei
    check('ohne Kopplung: kein Eintrag „%s“; fremder Server: „Im Browser herunterladen“ und „In neuem Tab öffnen“' % ITEM,
          ITEM not in items and 'In neuem Tab öffnen' in items and items.count('Im Browser herunterladen') == 1, items)
    check('ohne Kopplung: Grund im Menü statt stillem Weglassen („nicht gekoppelt“)', any('nicht gekoppelt' in l for l in items), items)
    check('… nichts beim Helfer angefragt', not [x for x in MHITS if not x['browser']] and files(helper) == [])
    # Kopplung bei offenem Player: beim nächsten Öffnen des Menüs wird Kadri Helper erneut gefragt (kein Neuöffnen nötig)
    check('Kopplung über die Einstellungsseite', pair_helper(ctx, ext_id, helper) == 'Verbunden')
    pg.bring_to_front()
    items = wait_item(pg, lambda it: any(l == ITEM for l, _ in it)); close_menu(pg)
    check('nach der Kopplung: Menü fragt erneut, „%s“ erscheint ohne Neuöffnen des Players' % ITEM, any(l == ITEM for l, _ in items), items)
    close_player(pg)

    # ---------- öffentliche MP4: Start nur nach Tipp ----------
    player(pg, page('/videos/pub.mp4?sig=SECRET-A'))
    items = wait_item(pg, lambda it: any(l == ITEM for l, _ in it)); close_menu(pg)
    check('gekoppelt: Eintrag „%s“ im Download-Menü' % ITEM, any(l == ITEM for l, _ in items), items)
    check('… nicht als bloße Angabe der Seite gekennzeichnet (genau diese Datei hat der Browser im Player geladen)', any(l == ITEM and sub == 'mit Kadri Helper' for l, sub in items), items)
    pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").click()' % R); time.sleep(0.5)
    menu_items = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).map(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent))' % R)
    check('Tipp auf ⬇ öffnet nur die Auswahl – kein automatischer Download', ITEM in menu_items and not helper_hits('/videos/pub.mp4'), menu_items)
    ok = pick(pg, ITEM)
    check('öffentliche MP4: Startvoraussetzung – Tipp auf den Eintrag ausgeführt', ok, '' if ok else player_diag(pg, '/videos/pub.mp4'))
    check('Tipp auf den Eintrag startet (Hinweis)', wait_toast(pg, 'Kadri Helper', 5), toasts(pg))
    check('Fertig: Hinweis „Gespeichert in Download/Video-Assistent“', wait_toast(pg, 'Gespeichert in Download/Video-Assistent', 30), toasts(pg))
    check('… Datei beim Helfer, volle Größe, Name = Seitentitel', 'Testclip_MP4.mp4:%d' % len(CLIP) in files(helper), files(helper))
    hh = helper_hits('/videos/pub.mp4')
    check('… genau eine Anfrage des Helfers, ohne Cookie, Authorization, Referer', len(hh) == 1 and not hh[0]['cookie'] and not hh[0]['auth'] and not hh[0]['ref'], len(hh))
    check('… Video läuft weiter', playing(pg))
    # ---------- Seek-Vorschau (P0 Gerätetest D1): gekoppelt, fremde MP4, Modus „kleines Bild“ ----------
    # Getrennt geprüft: Vorschaubild beim Ziehen (zweites Video, kein Sprung des Videos) und der Sprung nach dem Loslassen.
    # Die Vorschau zeigt nur schon gespielte Stellen (Abstand bis 5 s, src/230). Deshalb zuerst genug abspielen lassen.
    pg.wait_for_function('() => %s.querySelector(".vv").currentTime > 6' % R, timeout=20000)
    pg.evaluate('() => %s.querySelector(".vp").classList.add("ctl")' % R)
    bx = pg.evaluate('() => { const b = %s.querySelector(".vbar").getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; }' % R)
    t_before = pg.evaluate('() => %s.querySelector(".vv").currentTime' % R)
    pg.mouse.move(bx[0] + bx[2] * 0.2, bx[1] + bx[3] / 2); pg.mouse.down()
    for i in range(25):
        pg.mouse.move(bx[0] + bx[2] * (0.2 + i * 0.024), bx[1] + bx[3] / 2); time.sleep(0.1)
    time.sleep(0.8)
    pv = pg.evaluate('''() => { const r = %s, p = r.querySelector(".vprev"), v = r.querySelector("video.vpv");
      return { cls: p.className, n: +(p.dataset.n || 0), pvReady: v ? v.readyState : -1, pvErr: v && v.error ? v.error.code : 0 }; }''' % R)
    check('Seek-Vorschau: beim Ziehen sichtbares Vorschaubild (kleines Bild, gekoppelter Helfer, fremde MP4)',
          'on' in pv['cls'] and 'img' in pv['cls'] and 'noimg' not in pv['cls'] and pv['n'] > 0 and not pv['pvErr'], pv)
    pg.mouse.up(); time.sleep(1.0)
    t_after = pg.evaluate('() => %s.querySelector(".vv").currentTime' % R)
    check('… Spulen selbst: nach dem Loslassen springt das Video (getrennt von der Vorschau)', abs(t_after - t_before) > 2, [t_before, t_after])
    close_player(pg)

    # ---------- sichtbare Seiten-Brücke ist noch keine geladene eigene MP4 ----------
    pg.goto('http://127.0.0.1:8791/c3-loading.html')
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
    pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot && h.shadowRoot.querySelector("button[aria-label=\'Im Videoplayer öffnen\']"); }', timeout=15000)
    held, release = threading.Event(), threading.Event()
    BROWSER_GATES['/videos/pending.mp4'] = (held, release)
    try:
        pg.evaluate('() => %s.querySelector("button[aria-label=\'Im Videoplayer öffnen\']").click()' % R)
        check('Testaufbau: eigene MP4-Anfrage angehalten, Seite war bereits geladen', held.wait(5))
        items = dl_menu(pg)
        loading = pg.evaluate('() => %s.querySelector(".vv").readyState' % R)
        check('Ungeladener MP4-Kandidat: kein Helfer-Eintrag trotz sichtbarer Seiten-Brücke', loading == 0 and not any(l == ITEM for l, _ in items), [loading, items])
        check('… kein automatischer Helfer-Abruf', not helper_hits('/videos/pending.mp4'))
        release.set()
        pg.wait_for_function('() => %s.querySelector(".vv").readyState >= 2' % R, timeout=15000)
        # Nur lesen. wait_item würde das Menü immer wieder öffnen und eine fehlende Aktualisierung verdecken.
        for _ in range(60):
            items = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi"), b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent))' % R)
            if ITEM in items: break
            time.sleep(0.2)
        check('Nach geladenem Videobild: Helfer-Eintrag erscheint ohne erneutes Öffnen', ITEM in items, items)
        check('… auch dann nur Angebot, kein Download ohne Tipp', not helper_hits('/videos/pending.mp4'))
        retained = pg.evaluate("""(label) => {
          const selected = Array.from(%s.querySelectorAll('.vmenu.on .vmi')).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === label);
          if (!selected) return false;
          window.previousItem = selected;
          document.getElementById('v').src = '/videos/replacement.mp4';
          return true;
        }""" % R, ITEM)
        pg.wait_for_timeout(650)
        check('Medienwechsel entfernt das Angebot aus dem offenen Menü', retained and pg.evaluate(
            """(label) => !Array.from(%s.querySelectorAll('.vmenu.on .vmi')).some(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === label)""" % R, ITEM))
        pg.evaluate('() => { if (window.previousItem) window.previousItem.click(); }')
        pg.wait_for_timeout(900)
        check('Zurückbehaltener alter Eintrag startet weder altes noch fremdes Video',
              retained and not helper_hits('/videos/pending.mp4') and not helper_hits('/videos/replacement.mp4'))
    finally:
        release.set(); BROWSER_GATES.pop('/videos/pending.mp4', None)
    check('Spieler nach Austausch geschlossen', pg.evaluate('() => !%s.querySelector(".vp")' % R))

    # ---------- Fortschritt, Doppeltipp, Kadri-Menü, Neustart des Service Workers, Abbruch ----------
    player(pg, page('/videos/slow.mp4?rate=30000&sig=SECRET-B'))
    wait_item(pg, lambda it: any(l == ITEM for l, _ in it)); close_menu(pg)
    dl_menu(pg)
    pg.evaluate('(l) => { const b = Array.from(%s.querySelectorAll(".vmenu.on .vmi")).find(b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent) === l); b.click(); b.click(); b.click(); }' % R, ITEM)
    time.sleep(3)
    check('Dreifachtipp: genau ein Download beim Helfer', len(helper_hits('/videos/slow.mp4')) == 1, len(helper_hits('/videos/slow.mp4')))
    it = wait_item(pg, lambda it: any(l.startswith('Kadri Helper: Lädt') and '%' in s for l, s in it))
    check('Fortschritt im Player-Menü (Prozent, MB) und Abbrechen angeboten', any(l.startswith('Kadri Helper: Lädt') and re.search(r'\d+ % · ', s) for l, s in it) and any(l == 'Download abbrechen' for l, _ in it), it)
    check('… statt „%s“ (kein zweiter Start möglich)' % ITEM, not any(l == ITEM for l, _ in it))
    close_menu(pg)
    pm = ctx.new_page(); pm.goto('chrome-extension://%s/popup.html' % ext_id)
    try: pm.wait_for_function('() => /Lädt/.test((document.getElementById("downloads") || {}).textContent || "") && /%/.test(document.getElementById("downloads").textContent)', timeout=10000)
    except Exception: pass
    ptxt = pm.text_content('#downloads') or ''
    check('Kadri-Menü: „Downloads über Kadri Helper“ mit Name und Fortschritt', 'Downloads über Kadri Helper' in ptxt and 'Testclip MP4' in ptxt and '%' in ptxt, ptxt)
    check('… ohne Adresse', not re.search(r'http|127\.0\.0\.1|8791|slow\.mp4|SECRET', ptxt), ptxt)
    check('Popup zeigt keine früheren Erfolge', pm.locator('#downloads .dl[data-state=done]').count() == 0)
    refused = pm.evaluate('''async (u) => {
      const s = (m) => chrome.runtime.sendMessage(Object.assign({ t: 'kadri-download' }, m));
      const jobs = (await s({ op: 'list' })).value || [];
      return [await s({ op: 'start', url: u }), await s({ op: 'find', url: u }), await s({ op: 'status', id: jobs[0].id, cookie: 'a=b' }),
              await s({ op: 'cancel', id: 'X'.repeat(32) }), await s({ op: 'start', url: u, headers: 'x' }), await s({ op: 'eval' })]; }''',
      'http://127.0.0.1:8791/videos/other.mp4')
    check('Hintergrund: Start nur aus Kadris Inhaltsskript, nur feste Felder (Menü, Zusatzfelder, falsche Kennung abgelehnt)',
          all(r and r.get('ok') is False and r['error']['kind'] == 'refused' for r in refused) and not helper_hits('/videos/other.mp4'), refused)
    pm.close()
    b0 = helper.cmd('dl-journal')
    check('Service Worker beendet (MV3) während des Downloads', stop_worker(ctx, pg, sw))
    time.sleep(2.5)
    it2 = wait_item(pg, lambda it: any(l.startswith('Kadri Helper: Lädt') for l, _ in it)); close_menu(pg)
    check('… danach weiter mit echtem Stand (neuer Service Worker fragt dlstatus)', any(l.startswith('Kadri Helper: Lädt') for l, _ in it2) and len(helper_hits('/videos/slow.mp4')) == 1, it2)
    dl_menu(pg); ok = pick(pg, 'Download abbrechen')
    check('Abbruch: Startvoraussetzung – Tipp auf „Download abbrechen“ ausgeführt', ok, '' if ok else player_diag(pg, '/videos/slow.mp4'))
    check('Abbruch: Hinweis „Abgebrochen“', wait_toast(pg, 'Abgebrochen', 15), toasts(pg))
    time.sleep(0.5)
    check('… Teil-Datei beim Helfer entfernt, keine Datei veröffentlicht', helper.cmd('dl-parts') == 'PARTS 0' and len(files(helper)) == 1, files(helper))
    it3 = wait_item(pg, lambda it: any(l == ITEM for l, _ in it)); close_menu(pg)
    check('… danach wieder „%s“ (bewusst neu starten)' % ITEM, any(l == ITEM for l, _ in it3), it3)
    close_player(pg)

    # ---------- Verbindungsabbruch: Kanal neu (Sitzungen weg), Download läuft weiter ----------
    player(pg, page('/videos/drop.mp4?rate=60000'))
    start_item(pg, '/videos/drop.mp4', 'Verbindungsabbruch'); time.sleep(1.5)
    check('Kanal des Helfers neu gestartet', helper.cmd('restart').startswith('READY'))
    check('… Download wird trotzdem fertig gemeldet (Sitzung neu, dlstatus)', wait_toast(pg, 'Gespeichert in Download/Video-Assistent', 30), toasts(pg))
    check('… ein einziger Abruf', len(helper_hits('/videos/drop.mp4')) == 1)
    close_player(pg)

    # ---------- Neustart des Helfers während eines Downloads ----------
    player(pg, page('/videos/crash.mp4?rate=20000'))
    start_item(pg, '/videos/crash.mp4', 'Helfer-Neustart'); time.sleep(2.0)
    state = helper.state; helper.kill()
    time.sleep(2.0)
    helper = ChannelHelper(state)
    check('Helfer-Prozess neu gestartet (Kopplung, Journal und Download-Modus aus dem Zustand)', helper.ready.startswith('READY'))
    check('… Hinweis „Unterbrochen (Kadri Helper neu gestartet)“', wait_toast(pg, 'Unterbrochen', 20), toasts(pg))
    check('… keine Teil-Datei, nicht automatisch neu gestartet', helper.cmd('dl-parts') == 'PARTS 0' and len(helper_hits('/videos/crash.mp4')) == 1)
    close_player(pg)

    # ---------- Neustart des Browsers während eines Downloads ----------
    player(pg, page('/videos/browser.mp4?rate=25000'))
    start_item(pg, '/videos/browser.mp4', 'Browser-Neustart'); time.sleep(2.0)
    check('Browser-Neustart: Übertragung läuft vor dem Schließen',
          restart_streaming.wait(5) and not restart_finished.is_set())
    ctx.close()
    ctx, sw, _ = launch(p, user_dir=udir)
    observe_notices(ctx)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)))
    player(pg, page('/videos/browser.mp4?rate=25000'))
    it4 = wait_item(pg, lambda it: any(l.startswith('Kadri Helper: ') for l, _ in it)); close_menu(pg)
    check('Browser-Neustart: Server überträgt noch beim Ablesen',
          restart_streaming.is_set() and not restart_finished.is_set())
    restart_observed.set()
    check('Browser neu gestartet: Player zeigt den laufenden Auftrag (aus dem Speicher, Stand vom Helfer)', any(l.startswith('Kadri Helper: Lädt') for l, _ in it4), it4)
    check('… fertig gemeldet', wait_toast(pg, 'Gespeichert in Download/Video-Assistent', 30), toasts(pg))
    check('… kein zweiter Start (ein Abruf)', len(helper_hits('/videos/browser.mp4')) == 1)
    close_player(pg)

    # ---------- fehlende Speicherberechtigung (Android 8–9) ----------
    helper.cmd('storage-permission off')
    player(pg, page('/videos/perm.mp4'))
    start_item(pg, '/videos/perm.mp4', 'Speicherberechtigung')
    check('ohne Speicherberechtigung: verständlicher Hinweis', wait_toast(pg, 'Speicherzugriff fehlt', 15), toasts(pg))
    helper.cmd('storage-permission on')
    close_player(pg)

    # ---------- Seite verlangt Anmeldung (Cookie der Seite): kontrollierter Fehler, kein anderer Weg ----------
    # Nur in diesem Fall ist eine Sitzung zum Abspielen nötig. Die Testseite
    # liegt dafür auf der Medien-Origin. Keine Ausnahme für fremde Origins.
    player(pg, page('/videos/login.mp4?auth=1&token=SECRET-C', login=True).replace(B, 'http://127.0.0.1:8791/', 1))
    start_item(pg, '/videos/login.mp4', 'Anmeldung')
    check('Anmeldung verlangt: Hinweis, direkter Download nicht möglich', wait_toast(pg, 'Server lässt Kadri Helper nicht zu', 15), toasts(pg))
    lb = [x for x in MHITS if x['path'] == '/videos/login.mp4']
    check('… Browser spielte MIT Sitzungs-Cookie, der Helfer bekam KEINEN', any(x['browser'] and 'sess=' in x['cookie'] for x in lb) and helper_hits('/videos/login.mp4') and all(not x['cookie'] for x in helper_hits('/videos/login.mp4')), len(lb))
    # (ab Kadri Helper 1.0.21: nach 403 höchstens drei weitere Formen derselben Anfrage – dieselbe Adresse, weiter ohne Cookies)
    lh = helper_hits('/videos/login.mp4')
    check('… kein Wechsel auf einen anderen Weg (nur dieselbe Anfrage ohne Anmeldung, höchstens viermal; kein Browser-Download)', 1 <= len(lh) <= 4 and not any(x['cookie'] or x.get('auth') for x in lh) and not pg.evaluate('() => !!document.querySelector("a[download]")'))
    check('… Wiedergabe unverändert', playing(pg))
    close_player(pg)


    # ---------- echte 404/410: verständlich, einzeln ausblendbar; Journal bleibt unangetastet ----------
    def hdl_diag(pg, want, secs=15):
        end = time.time() + secs; d = ''
        while time.time() < end:
            d = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
            if want in d: return d
            time.sleep(0.3)
        return d
    for code in (404, 410):
        player(pg, page('/videos/missing%d.mp4?missing=%d' % (code, code)))
        start_item(pg, '/videos/missing%d.mp4' % code, 'HTTP %d' % code)
        check('HTTP %d: Datei nicht gefunden' % code, wait_toast(pg, 'Datei nicht gefunden', 15), toasts(pg))
        d = hdl_diag(pg, 'C mit Browsersitzung n')
        check('HTTP %d: Diagnose trennt Helfer- und Browserantwort (Helfer %d, Browser ohne Sitzung 200)' % (code, code),
              ('Grund http_%d' % code) in d and 'A ohne Cookies/Referer HTTP 200 · B mit Referer, ohne Cookies HTTP 200 · C mit Browsersitzung nicht nötig (ohne Anmeldung erreichbar)' in d
              and 'Bindung bound:own-player-loaded' in d, d)
        probe = [x for x in MHITS if x['path'] == '/videos/missing%d.mp4' % code and x['browser'] and not x['range']]
        # Seit b40e3f5 zwei Abrufe (A, B), C ohne Bestätigung nicht. Sicherheitsrelevant: nie Cookie/Authorization/Range, A ohne
        # Referer, ein Referer höchstens die Seite. Ob B hier einen Referer trägt, wird bewusst NICHT erwartet: offener P2-Befund
        # S3D-REF-PRIV (private Ziele wie 127.0.0.1: Kadris Freigaberegel verdrängt die Referer-Regel) – keine Norm, später beheben.
        check('HTTP %d: Vergleichsabrufe genau zweimal (A, B), nie Cookie, Authorization oder Range; A ohne Referer; ein Referer höchstens die Seite; C ohne Bestätigung nicht ausgeführt (Seite hatte ein Sitzungs-Cookie)' % code,
              len(probe) == 2 and not any(x['cookie'] or x['auth'] or x['range'] for x in probe) and any(not x['ref'] for x in probe)
              and all(not x['ref'] or x['ref'].startswith(B) for x in probe), len(probe))
        check('HTTP %d: Diagnose ohne Adresse' % code, not re.search(r'http:|127\.0\.0\.1|missing|\.mp4', d), d)
        check('HTTP %d: Diagnose belegt die Browser-Wiedergabe genau dieser Datei (dekodiertes Bild, Höhe beobachtet)' % code,
              'Identität diese Wiedergabe' in d and 'Höhe observed' in d and re.search(r'Wiedergabe beim Start: Bild 640x360 dekodiert, Bereitschaft [234]', d), d)
        close_player(pg)
    pm = ctx.new_page(); pm.goto('chrome-extension://%s/popup.html' % ext_id)
    missing = pm.locator('#downloads .dl[data-state=failed]').filter(has_text='Datei nicht gefunden')
    try: missing.first.wait_for(timeout=10000)
    except Exception: pass
    check('Popup: zwei echte HTTP-Fehler statt vermeintlich fehlender lokaler Dateien', missing.count() == 2 and 'Fehlgeschlagen:' in (missing.first.text_content() or ''))
    journal_before = sw.evaluate('async () => (await chrome.storage.local.get("kadri-dl-jobs"))["kadri-dl-jobs"]')
    check('Journal unterscheidet HTTP 404 und 410', {'http_404', 'http_410'}.issubset({j.get('reason') for j in journal_before}))
    missing.first.get_by_role('button', name='Fehlermeldung schließen').click()
    pm.wait_for_timeout(500)
    check('Nur gewählter Fehler ausgeblendet', missing.count() == 1)
    pm.reload(); pm.wait_for_timeout(1000)
    check('Ausblenden bleibt nach erneutem Öffnen erhalten', missing.count() == 1)
    journal_after = sw.evaluate('async () => (await chrome.storage.local.get("kadri-dl-jobs"))["kadri-dl-jobs"]')
    check('Schließen verändert weder Downloadjournal noch Fehlerursachen', journal_before == journal_after)
    pm.close()
    # ---------- R3: Fehler erst nach dem Schließen des Players – Diagnose bleibt seitenweit erhalten ----------
    player(pg, page('/videos/late404.mp4?late404=1&sig=SECRET-LATE&token=abc123def456ghi789jkl012'))
    start_item(pg, '/videos/late404.mp4', 'spätes HTTP 404')
    close_player(pg)
    time.sleep(9)   # 4 s Server + Abfrage der Seite alle 2 s
    def anon_diag():
        sw.evaluate("""async () => { const [t] = await chrome.tabs.query({ active: true, currentWindow: true });
          await chrome.tabs.sendMessage(t.id, { t: 'kadri-menu' }, { frameId: 0 }); }""")
        pg.wait_for_function('() => !!%s.querySelector(".diag textarea")' % R, timeout=10000)
        anon0 = pg.evaluate('() => %s.querySelector(".diag textarea").value' % R)   # S4b-4: beim Öffnen anonym
        pg.locator('.diag .dfull').click()   # echte Auswahl der Vollfassung
        full = pg.evaluate('() => %s.querySelector(".diag textarea").value' % R)
        pg.evaluate('() => %s.querySelector(".diag .danon").click()' % R); time.sleep(0.4)
        anon = pg.evaluate('() => %s.querySelector(".diag textarea").value' % R)
        lk0 = re.findall(r'127\.0\.0\.1|https?:|/videos|\.mp4\b|SECRET|sig=|token=', anon0)
        check('Diagnosefenster zeigt beim Öffnen die anonymisierte Fassung (ohne Adressteile)', anon0.startswith('Kadri – anonymisierte Diagnose') and not lk0, [lk0, anon0[:120]])
        pg.evaluate('() => { const b = %s.querySelector(".diag"); if (b) b.remove(); }' % R)
        return full, anon
    full, anon = anon_diag()
    check('R3: Fehler nach Schließen des Players erscheint in der Diagnose (Helfer 404, Vergleich ohne Sitzung)',
          'Grund http_404' in full and 'A ohne Cookies/Referer HTTP 200 · B mit Referer, ohne Cookies HTTP 200 · C mit Browsersitzung nicht nötig' in full, re.findall(r'Helfer-Download:[^|]*', full))
    check('R3: Wiedergabe-Beleg vom Start bleibt; Nachbeobachtung bei geschlossenem Player: nicht prüfbar',
          'Wiedergabe beim Start: Bild 640x360 dekodiert' in full and 'nach dem Fehler: Player zu oder anderes Medium' in full, re.findall(r'Helfer-Download:[^|]*', full))
    check('Anonymisierte Diagnose: Zustand, Grundcode und Vergleich enthalten',
          'anonymisierte Diagnose' in anon and 'Grund http_404' in anon and 'A ohne Cookies/Referer HTTP 200 · B mit Referer, ohne Cookies HTTP 200' in anon and 'Player: geschlossen' in anon, anon)
    leaks = re.findall(r'127\.0\.0\.1|8791|8790|https?:|/videos|late404|missing|\.mp4\b|SECRET|abc123|sig=|token=|Testclip|mp4\.html', anon)
    check('Anonymisierte Diagnose: keine Hosts, Ports, Pfade, Abfragen, Token, Dateinamen oder Seitentitel', not leaks, leaks)
    # mit offenem Player: Quellen anonymisiert (Art, Rolle, Bindung, Qualität), weiterhin ohne Adressteile
    player(pg, page('/videos/pub.mp4?sig=SECRET-A'))
    wait_item(pg, lambda it: any(l.startswith(ITEM) for l, _ in it)); close_menu(pg)
    full2, anon2 = anon_diag()
    leaks2 = re.findall(r'127\.0\.0\.1|8791|8790|https?:|/videos|pub\.mp4|\.mp4\b|SECRET|sig=|Testclip|mp4\.html', anon2)
    check('Anonymisierte Diagnose mit offenem Player: Quellen als Art/Rolle/Bindung, ohne Adressteile',
          'Player: offen' in anon2 and ' mp4:' in anon2 and 'Bindung bound(own-player-loaded)' in anon2 and not leaks2, [leaks2, anon2])
    check('… die interne Diagnose enthält dagegen Adressteile (Kontrolle des Tests)', '127.0.0.1' in full2 or 'pub.mp4' in full2)
    close_player(pg)
    # Server gibt die Datei auch dem Browser ohne Sitzung nicht: Diagnose zeigt das (technische Grenze, kein Ausweichweg)
    player(pg, page('/videos/anon404.mp4?missing=404&anon404=1'))
    start_item(pg, '/videos/anon404.mp4', 'HTTP 404 auch ohne Sitzung')
    d = hdl_diag(pg, 'C mit Browsersitzung n')
    check('Ohne Sitzung auch im Browser 404: Diagnose zeigt es', 'Grund http_404' in d and 'A ohne Cookies/Referer HTTP 404 · B mit Referer, ohne Cookies HTTP 404' in d, d)
    # R3: Wie site-a – Browser-Wiedergabe lief, Helfer und Abruf ohne Sitzung 404. Nach 20 s: passiver Blick auf dieselbe
    # Wiedergabe (kein weiterer Abruf durch Kadri), mit einem der festen Ergebnisse.
    n_before = len([x for x in MHITS if x['path'] == '/videos/anon404.mp4' and not x['browser']]) + len([x for x in MHITS if x['path'] == '/videos/anon404.mp4' and x['browser'] and not x['range']])
    d = hdl_diag(pg, 'nach dem Fehler: ', 5)
    d2 = ''
    end = time.time() + 30
    while time.time() < end:
        d2 = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
        if 'nach dem Fehler: ' in d2 and 'wird 20 s beobachtet' not in d2: break
        time.sleep(0.5)
    check('R3: Ergebnis der passiven Nachbeobachtung (Browser lud weiter / keine neuen Daten / Medienfehler)',
          re.search(r'nach dem Fehler: (Browser lud danach weiter|keine neuen Daten|Browser-Medienfehler)', d2), [d, d2])
    check('… Nachbeobachtung ohne zusätzlichen Abruf (kein Helfer-, kein Vergleichsabruf)',
          len([x for x in MHITS if x['path'] == '/videos/anon404.mp4' and not x['browser']]) + len([x for x in MHITS if x['path'] == '/videos/anon404.mp4' and x['browser'] and not x['range']]) == n_before)
    check('… danach kein weiterer Abruf des Helfers', len(helper_hits('/videos/anon404.mp4')) == 1)
    close_player(pg)

    # ---------- Cross-Origin-iframe: der tatsächliche eigene Player liefert die C3-Quelle ----------
    outer = 'http://127.0.0.1:8791/c3-iframe.html'
    def framed_player(inner):
        # Two real HTTP origins, no route interception; wait for the relevant frame rather than every load event.
        with pg.expect_event('framenavigated', predicate=lambda f: f.url.startswith(inner.split('?')[0].split('#')[0])) as nav:
            pg.goto(outer + '?' + urllib.parse.urlencode({'frame': inner}), wait_until='domcontentloaded')
        frame = nav.value
        frame.wait_for_function('() => { const v = document.getElementById("v"); return v && v.currentTime > 0.8; }', timeout=20000)
        frame.evaluate('() => { document.getElementById("v").muted = false; }')
        # Video im eingebetteten Fenster: Knopf und Auswahl stehen im Hauptfenster (src/035) – dort tippen
        pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot && h.shadowRoot.querySelector(".pill.on button[aria-label=\'Im Videoplayer öffnen\']"); }', timeout=15000)
        time.sleep(0.5)
        xy = pg.evaluate('() => { const r = %s.querySelector(".pill.on button[aria-label=\'Im Videoplayer öffnen\']").getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }' % R)
        pg.touchscreen.tap(xy[0], xy[1])
        frame.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); const v = h && h.shadowRoot && h.shadowRoot.querySelector(".vv"); return v && v.currentTime > 0.3 && v.readyState > 2; }', timeout=25000)   # (Oberfläche im Fenster entsteht erst mit dem Player)
        watch_toasts(frame)
        return frame
    frame = framed_player(page('/videos/frame.mp4?rate=30000'))
    check('Hauptframe ohne Video, Wiedergabe im Cross-Origin-iframe', pg.locator('video').count() == 0 and frame.evaluate('location.origin') != pg.evaluate('location.origin') and playing(frame))
    actual = frame.evaluate('() => %s.querySelector(".vv").currentSrc' % R)
    items = wait_item(frame, lambda it: any(l == ITEM for l, _ in it)); close_menu(frame)
    check('Eigener Player spielt die direkte MP4',
          actual.startswith('blob:') and frame.evaluate('() => %s.querySelector(".vv").videoWidth > 0' % R)
          and any(x['path'] == '/videos/frame.mp4' and x['range'] and x['dest'] == 'empty' for x in MHITS)
          and any(l == ITEM and sub == 'mit Kadri Helper' for l, sub in items))
    check('C3-Angebot auch im iframe; noch kein Download gestartet', any(l == ITEM for l, _ in items) and not helper_hits('/videos/frame.mp4'), items)
    dl_menu(frame); ok = pick(frame, ITEM)
    check('iframe: Startvoraussetzung – Tipp auf den Eintrag ausgeführt', ok, '' if ok else player_diag(frame, '/videos/frame.mp4'))
    pm = ctx.new_page(); pm.goto('chrome-extension://%s/popup.html' % ext_id)
    pm.wait_for_selector('#downloads .dl[data-state=running]', timeout=10000)
    pm.wait_for_selector('#downloads .dl[data-state=done]', timeout=60000)
    check('Popup bestätigt gerade abgeschlossenen iframe-Download', 'Gespeichert' in pm.locator('#downloads .dl[data-state=done]').text_content())
    pm.wait_for_timeout(6000)
    check('Bestätigung verschwindet automatisch', pm.locator('#downloads .dl[data-state=done]').count() == 0)
    done_jobs = sw.evaluate('async () => (await chrome.storage.local.get("kadri-dl-jobs"))["kadri-dl-jobs"].filter(j => j.state === "done")')
    check('Interne abgeschlossene Aufträge bleiben gespeichert', len(done_jobs) >= 3)
    pm.reload(); pm.wait_for_timeout(1000)
    check('Popup öffnet ohne Erfolgshistorie', pm.locator('#downloads .dl[data-state=done]').count() == 0)
    hh = helper_hits('/videos/frame.mp4')
    check('Iframe-Download: einmal und ohne Cookie, Authorization oder Referer', len(hh) == 1 and all(not x['cookie'] and not x['auth'] and not x['ref'] for x in hh), len(hh))
    pm.close(); close_player(frame)

    # HLS spielt ebenfalls im eigenen Player, darf aber nicht an den MP4-Downloader gehen.
    n_helper = len([x for x in MHITS if not x['browser']])
    frame = framed_player(B + 'proof.html#preload')
    items = dl_menu(frame); close_menu(frame)
    check('HLS im iframe spielt, C3-MP4-Eintrag bleibt ausgeschlossen', playing(frame) and not any(l == ITEM for l, _ in items), items)
    check('HLS verursacht keinen automatischen Helfer-Download', len([x for x in MHITS if not x['browser']]) == n_helper)
    close_player(frame)

    # ---------- M02/M04/M05: HLS läuft, dasselbe Videoelement nennt zwei MP4-Dateien ausdrücklich (<source>) ----------
    alt = ['/videos/alt720.mp4', '/videos/alt360.mp4', '/videos/ldjson.mp4', '/videos/other-player.mp4']
    player(pg, B + 'hlsalt.html')
    src0 = pg.evaluate('() => %s.querySelector(".vv").currentSrc.slice(0, 5)' % R)
    check('HLS-Seite: eigener Player spielt den Stream (hls.js), nicht eine der MP4', src0 == 'blob:' and playing(pg), src0)
    items = wait_item(pg, lambda it: len(OFFERS(it)) >= 2)
    offers = OFFERS(items); head = pg.evaluate(HEAD)
    check('Bei laufendem HLS: genau die zwei gebundenen MP4 angeboten (720p am Knopf, 360p unter „Mehr“)', len(offers) == 2 and head.startswith('720p') and offers[0].startswith(ITEM) and offers[1].startswith('360p'), [head, items])
    check('… Init des Streams (als <source type=video/mp4>), JSON-LD-MP4 und Quelle eines anderen Videos nicht angeboten', not any('1080p' in x or '480p' in x for x in offers), offers)
    check('… der Knopf nennt „laut Seite, nicht geprüft“, die andere Datei gilt nicht als dieses Video', 'laut Seite, nicht geprüft' in offers[0] and 'dasselbe Video' not in offers[1] and 'läuft gerade' not in offers[1], offers)
    check('… Menü öffnen lädt nichts (kein Helfer- oder Browserabruf der MP4)', not [x for x in MHITS if x['path'] in alt], [x['path'] for x in MHITS if x['path'] in alt])
    close_menu(pg)
    t0 = pg.evaluate('() => %s.querySelector(".vv").currentTime' % R)
    dl_menu(pg); ok = pick_res(pg, '720p')
    check('HLS-Seite: Startvoraussetzung – Tipp auf die Datei mit 720p ausgeführt', ok, '' if ok else player_diag(pg))
    check('… gespeichert (Hinweis)', wait_toast(pg, 'Gespeichert in Download/Video-Assistent', 30), toasts(pg))
    hh = helper_hits('/videos/alt720.mp4')
    check('… genau ein Abruf der gewählten MP4, ohne Cookie, Authorization, Referer', len(hh) == 1 and not hh[0]['cookie'] and not hh[0]['auth'] and not hh[0]['ref'], len(hh))
    check('… Adresse unverändert (Reihenfolge, doppelte Parameter, %-Escapes)', hh and hh[0]['query'] == 'sig=ALT-A&x=2&x=1&h=a%2Fb')
    check('… keine andere Qualität, kein anderes Video, keine Seitendaten-MP4 abgerufen', not [x for x in MHITS if x['path'] in alt[1:]], [x['path'] for x in MHITS if x['path'] in alt[1:]])
    check('… Datei vollständig beim Helfer (Name = Seitentitel)', any(f.startswith('HLS_mit_MP4') and f.endswith(':%d' % len(CLIP)) for f in files(helper)), files(helper))
    src1 = pg.evaluate('() => %s.querySelector(".vv").currentSrc.slice(0, 5)' % R)
    t1 = pg.evaluate('() => %s.querySelector(".vv").currentTime' % R)
    check('… Wiedergabe bleibt beim HLS-Stream und läuft weiter (keine Umschaltung, kein Sprung zurück)', src1 == 'blob:' and t1 >= t0 and playing(pg), [src1, t0, t1])
    # M06: Menü offen, dann wechselt die Seite das Medium desselben Elements – die alte Auswahl gilt nicht mehr
    items = wait_item(pg, lambda it: any('360p' in x for x in OFFERS(it)))
    check('Medienwechsel: Auswahl vorher angeboten', any('360p' in x for x in OFFERS(items)), items)
    pg.evaluate('''() => {
        window.previousItem = Array.from(%s.querySelectorAll('.vmenu.on .vmi')).find(b => b.textContent.startsWith('360p'));
        const v = document.getElementById('v'); v.removeAttribute('src'); v.load();
    }''' % R)
    pg.wait_for_timeout(300)
    ok = pg.evaluate('() => { const old = window.previousItem; if (!old || old.isConnected) return false; old.click(); return true; }')
    check('… Tipp auf den alten Eintrag: verweigert mit Hinweis, kein Start', ok and wait_toast(pg, 'Quelle hat sich geändert', 5) and not helper_hits('/videos/alt360.mp4'), toasts(pg))
    items = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi"), b => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), b.textContent])' % R)
    check('… danach keine Geister-Einträge aus dem alten Medium', not any('360p' in x for x in OFFERS(items)), items)
    check('Spieler nach Quellenverlust geschlossen', pg.evaluate('() => !%s.querySelector(".vp")' % R))

    # ---------- R2-Nachtest: öffentliche Gerätetestseite mit vollständigen 60-s-MP4 und dem echten Helfer ----------
    pub_sizes = {h: os.path.getsize(os.path.join(WEB, 'public', 'clip-%d-h264.mp4' % h)) for h in (360, 180)}
    player(pg, 'http://127.0.0.1:8791/public/c3-hls-mp4.html')
    src0 = pg.evaluate('() => %s.querySelector(".vv").currentSrc.slice(0, 5)' % R)
    check('Testseite: eigener Player spielt den HLS-Stream', src0 == 'blob:' and playing(pg), src0)
    items = wait_item(pg, lambda it: len(OFFERS(it)) >= 2); close_menu(pg)
    offers = OFFERS(items)
    check('Testseite: Knopf (360p, „laut Seite, nicht geprüft“) und 180p unter „Mehr“', len(offers) == 2 and offers[0].startswith(ITEM) and 'laut Seite, nicht geprüft' in offers[0] and offers[1].startswith('180p'), items)
    for h in (360, 180):
        dl_menu(pg); ok = pick_res(pg, '%dp' % h)
        check('Testseite: Tipp auf %dp ausgeführt' % h, ok, '' if ok else player_diag(pg))
        end = time.time() + 40
        while time.time() < end and not any(f.endswith(':%d' % pub_sizes[h]) for f in files(helper)): time.sleep(0.5)
        check('… %dp vollständig beim Helfer (%d Bytes = 60-s-Testdatei)' % (h, pub_sizes[h]), any(f.endswith(':%d' % pub_sizes[h]) for f in files(helper)), [files(helper), toasts(pg)[-3:], pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)])
        check('… %dp: Auftrag abgeschlossen (Zustand done)' % h, 'Zustand done' in hdl_diag(pg, 'Zustand done', 20))
        hh = helper_hits('/public/clip-%d-h264.mp4' % h)
        check('… %dp: genau ein Helfer-Abruf, ohne Cookie, Authorization, Referer' % h, len(hh) == 1 and not hh[0]['cookie'] and not hh[0]['auth'] and not hh[0]['ref'], len(hh))
    check('Testseite: HLS läuft währenddessen weiter', playing(pg))
    close_player(pg)

    # M03: Hauptframe ohne Video; HLS-Seite im Cross-Origin-iframe, daneben ein Werbe-iframe mit eigener MP4
    n_ad = len([x for x in MHITS if x['path'] == '/videos/ad.mp4' and not x['browser']])
    outer_ad = 'http://127.0.0.1:8791/c3-iframe.html?' + urllib.parse.urlencode({'frame': B + 'hlsalt.html', 'ad': 'http://127.0.0.1:8791/c3-ad.html'})
    with pg.expect_event('framenavigated', predicate=lambda f: f.url.startswith(B + 'hlsalt.html')) as nav:
        pg.goto(outer_ad, wait_until='domcontentloaded')
    fr = nav.value
    fr.wait_for_function('() => { const v = document.getElementById("v"); return v && v.currentTime > 0.8; }', timeout=20000)
    fr.evaluate('() => { document.getElementById("v").muted = false; }')
    # Knopf des Videos im Fenster steht im Hauptfenster (src/035), nicht der des Werbe-iframes
    pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot && h.shadowRoot.querySelector(".pill.on button[aria-label=\'Im Videoplayer öffnen\']"); }', timeout=15000)
    time.sleep(0.5)
    xy = pg.evaluate('() => { const r = %s.querySelector(".pill.on button[aria-label=\'Im Videoplayer öffnen\']").getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }' % R)
    pg.touchscreen.tap(xy[0], xy[1])
    fr.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); const v = h && h.shadowRoot && h.shadowRoot.querySelector(".vv"); return v && v.currentTime > 0.3; }', timeout=25000)   # (Oberfläche im Fenster entsteht erst mit dem Player)
    watch_toasts(fr)
    items = wait_item(fr, lambda it: len(OFFERS(it)) >= 2)
    offers = OFFERS(items)
    check('Cross-Origin-iframe: dieselben zwei MP4 des Videos im Fenster angeboten, nichts aus dem Werbe-iframe', pg.locator('video').count() == 0 and len(offers) == 2 and not any('1080p' in x for x in offers), items)
    dl_menu(fr); ok = pick_res(fr, '360p')
    check('… Tipp startet genau diese Datei (360p)', ok and wait_toast(fr, 'Gespeichert in Download/Video-Assistent', 30) and len(helper_hits('/videos/alt360.mp4')) == 1, toasts(fr))
    check('… Werbung nie an den Helfer', len([x for x in MHITS if x['path'] == '/videos/ad.mp4' and not x['browser']]) == n_ad == 0)
    close_player(fr)

    # ---------- Regression: der Player spielt eine direkte MP4 ohne Dateiendung; die Seite hat dafür keine passende
    # Registrierung (Typ an der Adresse unbekannt). Angeboten wird sie aus der eigenen, nachweislichen Wiedergabe. ----------
    n0 = len(helper_hits('/videos/noext')); pages0 = len(ctx.pages)
    player(pg, page('/videos/noext?id=42')); t0 = len(toasts(pg))
    items = wait_item(pg, lambda it: any(l == ITEM for l, _ in it)); close_menu(pg)
    check('Ohne Dateiendung: „%s“ aus der eigenen Wiedergabe ' % ITEM,
          any(l == ITEM and s == 'mit Kadri Helper' for l, s in items), items)
    check('… Browser-Download auch für eine Datei eines anderen Servers angeboten', any(l == 'Im Browser herunterladen' for l, s in items), items)
    url0 = pg.url
    dl_menu(pg); ok = pick(pg, ITEM)
    end = time.time() + 30
    while time.time() < end and not any('Gespeichert in Download/Video-Assistent' in t for t in toasts(pg)[t0:]): time.sleep(0.2)
    check('… Tipp startet einen Helfer-Auftrag, Datei fertig', ok and any('Gespeichert in Download/Video-Assistent' in t for t in toasts(pg)[t0:]), toasts(pg)[t0:])
    nh = helper_hits('/videos/noext')[n0:]
    check('… genau ein Helfer-Abruf, kein neuer Tab, keine Navigation', len(nh) == 1 and len(ctx.pages) == pages0 and pg.url == url0, (len(nh), len(ctx.pages), pg.url == url0))
    # Derselbe Film über „Im Browser herunterladen“ im Player: der Browser lädt die Datei selbst, der Player bleibt offen
    got = []; pg.on('download', lambda d: got.append(d)); dl_menu(pg); ok = pick(pg, 'Im Browser herunterladen'); end = time.time() + 20
    while time.time() < end and not got: pg.wait_for_timeout(200)
    same = bool(got) and open(got[0].path(), 'rb').read() == CLIP
    check('… „Im Browser herunterladen“ im Player: Datei bitgleich mit Endung .mp4, kein weiterer Helfer-Abruf', ok and same and len(got) == 1 and got[0].suggested_filename.endswith('.mp4') and len(helper_hits('/videos/noext')[n0:]) == 1, (ok, same, len(got)))
    check('… Player läuft weiter, gleiche Seite, kein neuer Tab', playing(pg) and pg.url == url0 and len(ctx.pages) == pages0, (pg.url == url0, len(ctx.pages)))
    close_player(pg)
    # …/123.mp4/ (Schrägstrich am Ende, übliche Form von Video-Seiten): als MP4 erkannt
    player(pg, page('/videos/kvs/123.mp4/?rnd=1'))
    items = wait_item(pg, lambda it: any(l == ITEM for l, _ in it)); close_menu(pg)
    check('Pfad …/123.mp4/: „%s“ angeboten, belegt durch die Wiedergabe' % ITEM, any(l == ITEM and s == 'mit Kadri Helper' for l, s in items), items)
    close_player(pg)
    # ---------- nichts Sensibles gespeichert oder angezeigt ----------
    stored = json.dumps(sw.evaluate('async () => await chrome.storage.local.get(null)'))
    # (Port nur als Teil einer Adresse: bloße Ziffern 8791 kommen zufällig in Zeitstempeln und Kennungen vor)
    leak = r'SECRET|:8791|127\.0\.0\.1|https?:|/videos/|\.mp4'
    check('Speicher der Erweiterung ohne URL, Pfad oder Token', not re.search(leak, stored), [stored[max(0, m.start() - 30):m.end() + 30] for m in re.finditer(leak, stored)][:4])
    print('INFO Ziffern 8791 ohne Adresse:', [stored[max(0, m.start() - 24):m.end() + 12] for m in re.finditer('8791', stored)][:4])
    check('Hinweise ohne URL oder Token', notice_counts[0] > 0 and notice_counts[1] == 0,
          dict(samples=notice_counts[0], leaks=notice_counts[1]))
    check('alter Klartext-Port 47811 nie angesprochen', not LEGACY_HITS, LEGACY_HITS)
    check('keine Fehler der Seite', not errs, errs)
    ctx.close()
helper.stop()
msrv.shutdown()
shutdown()
done()

