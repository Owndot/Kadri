"""Unabhängiger Auditprüfer H1 (P2-2, Zweck „diagnose“ über die echte Oberfläche): kontrollierter, fehlgeschlagener
Helfer-Auftrag (gepinnter Desktop-Kanal-Helfer, unverändert; Medienserver antwortet dem Helfer 404, dem Browser 200) und die
Diagnose A/B/C über Kadris Oberfläche (Testfassung). Variante C (Browsersitzung) wird über den echten nativen Dialog
BESTÄTIGT bzw. ABGELEHNT. Gemessen wird beim eigenen Medienserver: je Anfrage Browser/Helfer, Cookie-NAMEN, Range.
Infrastruktur (Start/Kopplung des Helfers, echter Tipp über CDP) aus tests/common.py des geprüften Stands, unverändert
importiert; Server, Fälle und Zusicherungen sind eigene.
  KADRI_EXT=<dist/test> HELPER_HOST_DIR=<harness> KADRI_TESTS=<wt>/tests python3 a_diag_ui_e2e.py"""
import http.server, os, re, sys, threading, time, urllib.parse
sys.path.insert(0, os.environ['KADRI_TESTS'])
import common as C
from playwright.sync_api import sync_playwright

CLIP = open(os.path.join(C.WEB, 'clip.mp4'), 'rb').read()
HITS = []
RES = {'ok': 0, 'fail': 0, 'info': 0, 'invalid': 0}
# Urteil über den Exitvertrag von tests/common.py (0 nur bei vollständigem PASS; INVALID → 2; ohne Abschluss → 3)
def ok(n, c, i=''): C.check(n, bool(c), str(i)[:700])
def info(n, v): RES['info'] += 1; print('INFO ' + n + '  – ' + str(v)[:700], flush=True)
def invalid(n, v=''): C.invalid(n, str(v)[:300])

class M(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        browser = bool(self.headers.get('Sec-Fetch-Mode'))
        ck = sorted(set(p.split('=', 1)[0].strip() for p in (self.headers.get('Cookie') or '').split(';') if p.strip()))
        HITS.append({'path': u.path, 'browser': browser, 'cookies': ck, 'range': self.headers.get('Range') or '',
                     'auth': bool(self.headers.get('Authorization')), 'host': (self.headers.get('Host') or '').split(':')[0]})
        if u.path == '/top.html':   # eigene Hauptseite (Site „localhost“), Video von 127.0.0.1 (andere Site)
            body = ('<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>Fremd</title><body style="margin:0">'
                    '<video id=v muted autoplay playsinline loop style="width:100%%;display:block" src="%s"></video><p style="height:1500px">x</p></body>' % q['src'].replace('"', '%22')).encode()
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
        if not browser and q.get('missing') == '404':
            self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        a, b, code = 0, len(CLIP) - 1, 200
        m = re.match(r'bytes=(\d*)-(\d*)$', self.headers.get('Range') or '')
        if m: a = int(m.group(1) or 0); b = min(int(m.group(2)) if m.group(2) else len(CLIP) - 1, len(CLIP) - 1); code = 206
        self.send_response(code); self.send_header('Content-Type', 'video/mp4'); self.send_header('Content-Length', str(b - a + 1))
        self.send_header('Accept-Ranges', 'bytes'); self.send_header('Cache-Control', 'no-store'); self.send_header('Access-Control-Allow-Origin', '*')
        if code == 206: self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, len(CLIP)))
        self.end_headers()
        try: self.wfile.write(CLIP[a:b + 1])
        except Exception: pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), M); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()

R = C.R
ITEM = 'Mit Helper herunterladen'
def dl_menu(pg):
    pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dispatchEvent(new MouseEvent("contextmenu", { bubbles: true }))' % R); time.sleep(0.4)
    return pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).map(b => b.firstChild.textContent)' % R)
def start_item(pg):
    end = time.time() + 15
    while time.time() < end:
        if ITEM in dl_menu(pg): return C.pick(pg, ITEM)
        C.close_menu(pg); time.sleep(0.5)
    return False
def hdl_diag(pg, want, secs=25):
    end = time.time() + secs; d = ''
    while time.time() < end:
        d = pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dataset.hdlDiag || ""' % R)
        if re.search(want, d): return d
        time.sleep(0.3)
    return d
def diag_part(d):
    m = re.search(r'A ohne Cookies/Referer[^|]*?C mit Browsersitzung [^|·]*', d)
    return m.group(0) if m else ''

def main():
    helper = C.ChannelHelper()
    if not (helper.ready.startswith('READY') and helper.cmd('downloads 8791') == 'DOWNLOADS on'):
        invalid('Helfer startet nicht'); return
    with sync_playwright() as p:
        ctx, sw, udir = C.launch(p, extra_args=['--no-proxy-server'])
        ext_id = sw.url.split('/')[2]
        if C.pair_helper(ctx, ext_id, helper) != 'Verbunden':
            invalid('Kopplung fehlgeschlagen'); return
        pg = ctx.new_page()
        answer = {'v': None, 'shown': 0}
        def on_dialog(dlg):
            answer['shown'] += 1
            if answer['v']: dlg.accept()
            else: dlg.dismiss()
        pg.on('dialog', on_dialog)
        cases = [
            ('Erstkontext, Bestätigung JA', C.B + 'mp4.html?login=1&src=' + urllib.parse.quote('/videos/dyes.mp4?missing=404'), '/videos/dyes.mp4', True),
            ('Erstkontext, Bestätigung NEIN', C.B + 'mp4.html?login=1&src=' + urllib.parse.quote('/videos/dno.mp4?missing=404'), '/videos/dno.mp4', False),
            ('Hauptseite fremde Site (localhost), Medium 127.0.0.1 mit Sitzungs-Cookie, Bestätigung JA',
             'http://localhost:8791/top.html?src=' + urllib.parse.quote('http://127.0.0.1:8791/videos/dfor.mp4?missing=404'), '/videos/dfor.mp4', True),
        ]
        for label, url, path, yes in cases:
            answer['v'] = yes; answer['shown'] = 0
            try:
                C.open_player(pg, url)
            except Exception as e:
                invalid(label + ': Player öffnet nicht', e); continue
            if not start_item(pg):
                invalid(label + ': Eintrag „%s“ nicht erreicht' % ITEM); continue
            d = hdl_diag(pg, r'C mit Browsersitzung (?!: wartet)\S')
            part = diag_part(d)
            info(label + ': Diagnosezeile A/B/C', part or d[:300])
            hh = [x for x in HITS if x['path'] == path and not x['browser']]
            cmp_ = [x for x in HITS if x['path'] == path and x['browser'] and not x['range']]
            info(label + ': Helfer-Abrufe / Vergleichsabrufe (Cookie-Namen)', [len(hh), [x['cookies'] for x in cmp_]])
            if not hh or not part:
                invalid(label + ': Helfer-Fehler oder Diagnose nicht erreicht', [len(hh), d[:200]]); continue
            ok(label + ': Helfer-Abruf ohne Cookies', all(not x['cookies'] and not x['auth'] for x in hh), hh)
            with_ck = [x for x in cmp_ if x['cookies']]
            if label.startswith('Erstkontext, Bestätigung JA'):
                ok(label + ': nativer Dialog gezeigt', answer['shown'] == 1, answer)
                ok(label + ': genau drei Vergleichsabrufe; A und B ohne Cookies, C genau einmal mit Sitzungs-Cookie', len(cmp_) == 3 and len(with_ck) == 1 and with_ck[0]['cookies'] == ['sess'], cmp_)
                ok(label + ': Diagnose meldet C mit Statuscode', re.search(r'C mit Browsersitzung HTTP 200', part), part)
            elif label.startswith('Erstkontext, Bestätigung NEIN'):
                ok(label + ': nativer Dialog gezeigt', answer['shown'] == 1, answer)
                ok(label + ': keine Anfrage mit Cookies (nur A und B)', len(cmp_) == 2 and not with_ck, cmp_)
                ok(label + ': Diagnose meldet C nicht ausgeführt', 'C mit Browsersitzung nicht ausgeführt (nicht bestätigt)' in part, part)
            else:
                info(label + ': nativer Dialog gezeigt (Anzahl)', answer['shown'])
                ok(label + ': keine Vergleichsanfrage mit Cookies', not with_ck, cmp_)
                ok(label + ': Diagnose meldet C nicht als mit Sitzung erfolgt', not re.search(r'C mit Browsersitzung HTTP', part), part)
            try: pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.6)
            except Exception: pass
        try: ctx.close()
        except Exception: pass
    helper.stop()

if __name__ == '__main__':
    main()
    C.done()
