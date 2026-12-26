"""H1 N-H1-8 – Rücksetzfehler der Schutzregeln (DNR) über die echte Oberfläche: Diagnose am Downloadknopf.

Offen aus der unabhängigen Abnahme (5d4ddac): Die vier Fehlertexte der Diagnose waren beobachtet, ein Fehler beim
Zurücksetzen der Kopfphasenregeln aber nicht über die Oberfläche ausgelöst. Der echte Browser lässt
updateSessionRules nicht gezielt scheitern; darum wird GENAU EIN Rücksetzaufruf im Service Worker der Testfassung
abgelehnt (Ersatz des API-Aufrufs zur Laufzeit, nur in diesem Prüfprofil): der erste reine Entfernungsaufruf einer
temporären Regel (Kennung ≥ 1000, ohne hinzugefügte Regeln) – das ist das Zurücksetzen nach dem Abruf.

Ablauf: echter Kanal-Helfer (HELPER_HOST_DIR) lädt eine MP4 und erhält 404; die Diagnose am Downloadknopf ruft
A (ohne Cookies/Referer) und B (mit Referer, ohne Cookies) über Kadris Brücke ab; C wird nicht bestätigt.
Erwartet:
  - A meldet „Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)“ – nicht „Netzwerkfehler“, nicht HTTP 200;
  - B danach normal (HTTP 200), die Grundstellung wird vor B neu hergestellt (keine temporären Regeln am Ende);
  - Gegenprobe ohne Fehlerinjektion: A und B HTTP 200.
Medienserver nur auf 127.0.0.1:8791 (Helfer-Testport), synthetische Datei, keine Adressen in der Ausgabe.

  KADRI_EXT=<dist/test> HELPER_HOST_DIR=<helper> python3 tests/test_h1f_diag_reset_ext.py"""
import http.server, threading, time, json, urllib.parse
from common import *

CLIP = open(os.path.join(WEB, 'clip.mp4'), 'rb').read()
HITS = []


class M(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        browser = bool(self.headers.get('Sec-Fetch-Mode'))
        HITS.append({'path': u.path, 'browser': browser, 'cookie': bool(self.headers.get('Cookie')), 'range': self.headers.get('Range', '')})
        if not browser and q.get('missing') == '404':
            self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        data, start, end, code = CLIP, 0, len(CLIP) - 1, 200
        m = re.match(r'bytes=(\d*)-(\d*)$', self.headers.get('Range') or '')
        if m:
            start = int(m.group(1) or 0); end = min(int(m.group(2)) if m.group(2) else len(data) - 1, len(data) - 1); code = 206
        self.send_response(code)
        self.send_header('Content-Type', 'video/mp4'); self.send_header('Content-Length', str(end - start + 1)); self.send_header('Accept-Ranges', 'bytes')
        self.send_header('ETag', '"kadri-clip-v1"'); self.send_header('Cache-Control', 'no-store'); self.send_header('Access-Control-Allow-Origin', '*')
        # Bereich und Validator müssen auch für den Player auf Port 8790 sichtbar sein.
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, ETag')
        if code == 206:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, len(data)))
        self.end_headers()
        try:
            self.wfile.write(data[start:end + 1])
        except Exception:
            pass


msrv = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), M); msrv.daemon_threads = True
threading.Thread(target=msrv.serve_forever, daemon=True).start()
page = lambda src: B + 'mp4.html?src=' + urllib.parse.quote(src)
ITEM = 'Mit Kadri Helper herunterladen'

# Genau EIN Rücksetzaufruf scheitert: reine Entfernung temporärer Regeln (≥ 1000) ohne hinzugefügte Regeln
INJECT = '''(n) => { const dnr = chrome.declarativeNetRequest; if (!self.__origUpd) self.__origUpd = dnr.updateSessionRules.bind(dnr);
  self.__failReset = n; self.__failed = 0;
  dnr.updateSessionRules = (o) => { const rm = (o && o.removeRuleIds) || [], add = (o && o.addRules) || [];
    if (self.__failReset > 0 && rm.some((id) => id >= 1000) && !add.length) { self.__failReset--; self.__failed++; return Promise.reject(new Error("Prüfprofil: Rücksetzen abgelehnt")); }
    return self.__origUpd(o); };
  return true; }'''
TEMP = '() => chrome.declarativeNetRequest.getSessionRules().then((r) => r.filter((x) => x.id >= 1000 && x.id <= 900000).length)'


def dl_menu(pg):
    pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dispatchEvent(new MouseEvent("contextmenu", { bubbles: true }))' % R); time.sleep(0.4)
    return pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).map(b => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")])' % R)


def start_item(pg):
    end = time.time() + 15
    while time.time() < end:
        items = dl_menu(pg)
        if any(l == ITEM for l, _ in items):
            return pick(pg, ITEM)
        close_menu(pg); time.sleep(0.5)
    close_menu(pg)
    return False


def hdl_diag(pg, want, secs=25):
    end = time.time() + secs; d = ''
    while time.time() < end:
        d = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
        if want in d:
            return d
        time.sleep(0.3)
    return d


def close_player(pg):
    pg.evaluate('() => { const b = %s.querySelector("button[aria-label=Schließen]"); if (b) b.click(); }' % R); time.sleep(0.6)


def case(pg, sw, name, inject):
    path = '/videos/%s.mp4' % name
    open_player(pg, page(path + '?missing=404'))
    if inject:
        sw.evaluate(INJECT, 1)
    if not start_item(pg):
        invalid('N-H1-8 %s: Startvoraussetzung – Eintrag „%s“ nicht erreicht' % (name, ITEM), player_diag(pg, path)); close_player(pg); return None
    d = hdl_diag(pg, 'C mit Browsersitzung n')
    failed = sw.evaluate('() => self.__failed || 0') if inject else 0
    m = re.search(r'A ohne Cookies/Referer (.*?) · B mit Referer, ohne Cookies (.*?) · C mit Browsersitzung', d)
    probe = [x for x in HITS if x['path'] == path and x['browser'] and not x['range']]
    print('MEAS %s: %s' % (name, json.dumps(dict(injected=failed, A=m.group(1) if m else None, B=m.group(2) if m else None,
                                                  browserCompare=len(probe), cookies=any(x['cookie'] for x in probe)), ensure_ascii=False)), flush=True)
    if not m:
        invalid('N-H1-8 %s: Diagnose A/B nicht erschienen' % name, d[:200]); close_player(pg); return None
    if inject:
        sw.evaluate('() => { self.__failReset = 0; }')
    close_player(pg)
    return m.group(1), m.group(2), failed, probe, d


helper = ChannelHelper()
check('echter Kanal-Helfer mit Download-Engine', helper.ready.startswith('READY') and helper.cmd('downloads 8791') == 'DOWNLOADS on')
with sync_playwright() as p:
    ctx, sw, udir = launch(p)
    ext_id = sw.url.split('/')[2]
    check('Kopplung über die Einstellungsseite', pair_helper(ctx, ext_id, helper) == 'Verbunden')
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.bring_to_front()
    pg.on('dialog', lambda dlg: dlg.dismiss())   # C (mit Browsersitzung) nie bestätigen
    r = case(pg, sw, 'rst-kontrolle', False)
    if r:
        check('Gegenprobe ohne Fehlerinjektion: A und B HTTP 200', r[0] == 'HTTP 200' and r[1] == 'HTTP 200', r[:2])
    r = case(pg, sw, 'rst-fehler', True)
    if r:
        a, b, failed, probe, d = r
        if failed != 1:
            invalid('N-H1-8: Fehlerinjektion griff nicht genau einmal (%d)' % failed, '')
        else:
            check('N-H1-8 UI: Rücksetzfehler bei A → „Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)“, nicht Netzwerkfehler/HTTP',
                  a == 'Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)', a)
            check('N-H1-8 UI: danach B normal (HTTP 200) – Grundstellung vor B neu hergestellt', b == 'HTTP 200', b)
            check('N-H1-8: Vergleichsabrufe ohne Cookies', not any(x['cookie'] for x in probe), probe)
            check('N-H1-8 UI: Diagnose ohne Adresse', not re.search(r'http:|127\.0\.0\.1|rst-|\.mp4', d), d)
    time.sleep(1)
    check('N-H1-8: am Ende keine temporären Regeln (verwaiste Freigabe von A entfernt)', sw.evaluate(TEMP) == 0, sw.evaluate(TEMP))
    ctx.close()
helper.stop()
msrv.shutdown()
done()
shutdown()
raise SystemExit(exit_code())
