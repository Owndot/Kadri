"""H1 N-H1-5 – Dokumentidentität bei Rückkehr aus dem Back/Forward-Cache (BFCache), mit und ohne Zwischenabruf.

Frage (unabhängige Abnahme 5d4ddac): Behält ein aus dem BFCache wiederhergestelltes Dokument seine Kennung und bekommt
es – als aktives Hauptdokument – seine Sitzung, während ein neues Dokument (Reload) eine neue Kennung erhält? Offen war
der Fall MIT Abruf im Zwischendokument: Die Rückkehr kam dort nie aus dem BFCache (einmal `CacheFlushed`).

Aufbau: eigener lokaler HTTP-Server OHNE Cache-Control: no-store (sonst schließt Chrome die Seite vom BFCache aus), eine
synthetische Cookie-Sitzung (Wert 1), echte Testfassung (KADRI_EXT). Gemessen wird:
  - beim Server: Anzahl Anfragen je Marke und Cookie-NAMEN;
  - im Service Worker (zusätzlicher, rein beobachtender onConnect-Hörer): je Brückenanfrage Lebenszyklus, Hauptfenster
    und Dokumentkennung – die Kennungen werden nur im Prüfer verglichen (gleich/ungleich), nie ausgegeben;
  - per CDP (Page.backForwardCacheNotUsed): warum eine Rückkehr NICHT aus dem BFCache kam; dazu pageshow.persisted.
Die Bereitschaft des Inhaltsskripts wird ohne Netzabruf geprüft (Anfrage an eine ungültige Adresse: Ablehnung im
Hintergrund durch guard, kein Abruf, keine Regeländerung).

Szenarien je frischem Profil, jedes dreimal (alle Versuche protokolliert):
  K  Kontrolle: A (Abruf) → B (kein Abruf) → Zurück → Abruf → Neu laden → Abruf
  S  Zwischenabruf: in B ein Sitzungsauftrag über Kadri
  N  Zwischenabruf: in B ein ausdrücklich anonymer Auftrag über Kadri
  P  Zwischenabruf: in B ein eigener Abruf der Seite (nicht über Kadri)
  R  nur Regeländerung: in B kein Abruf, aber eine Sitzungsregel der Erweiterung wird hinzugefügt und wieder entfernt
     (Kennung außerhalb Kadris Bereich, Bedingung trifft nie zu) – Ursachenprobe für `CacheFlushed`
Eine Rückkehr, die nicht aus dem BFCache kam, ist KEIN bestandener Wiederherstellungstest: Dann sind die
Wiederherstellungszusicherungen INVALID (mit Grund), geprüft wird nur, dass die Rückkehr als NEUES Dokument (neue
Kennung) behandelt wird.

  KADRI_EXT=<dist/test> python3 tests/test_h1f_bfcache_ext.py   (im isolierten Netz: nur Loopback)"""
import http.server, json, socketserver, threading, time, urllib.parse

import os, tempfile

import common
from common import check, done, exit_code, invalid, shutdown, sync_playwright

PORT = 18931
A = 'http://www.kadri-a.test:%d' % PORT
LOG = []
SEQ = [0]
PAGE = ('<!doctype html><meta charset="utf-8"><title>%s</title><body><p>%s</p><script>window.__ps = [];'
        'addEventListener("pageshow", (e) => window.__ps.push(e.persisted));</script></body>')


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        names = sorted(c.split('=', 1)[0].strip() for c in (self.headers.get('Cookie') or '').split(';') if '=' in c)
        LOG.append({'path': u.path, 'tag': q.get('tag', ''), 'cookies': names})
        if u.path in ('/a', '/b'):
            body = (PAGE % (u.path[1:], u.path[1:])).encode()
            ctype = 'text/html; charset=utf-8'
        elif u.path == '/s.vtt':
            body, ctype = b'WEBVTT\n\n00:00.000 --> 00:01.000\nx\n', 'text/vtt'
        else:
            self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', A)
        self.send_header('Access-Control-Allow-Credentials', 'true')
        self.end_headers()
        self.wfile.write(body)


class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


BRIDGE = '''(o) => new Promise((res) => {
  const id = "n" + Math.random().toString(36).slice(2);
  const on = (e) => { const d = e.data; if (d && d.kadriTestRes && d.kadriTestRes.id === id) { removeEventListener("message", on); res(d.kadriTestRes); } };
  addEventListener("message", on);
  postMessage({ kadriTestXhr: Object.assign({ id }, o.req) }, "*");
  setTimeout(() => { removeEventListener("message", on); res({ error: "keine Antwort" }); }, o.wait);
})'''
OBS_ON = '''() => { if (self.__kadriDoc) return true; self.__kadriDoc = [];
  chrome.runtime.onConnect.addListener((p) => { if (p.name !== "kadri-xhr") return; const s = p.sender || {};
    const rec = { doc: s.documentId, life: s.documentLifecycle, frame: s.frameId, tag: "", reply: [] }; self.__kadriDoc.push(rec);
    const pm = p.postMessage.bind(p); p.postMessage = (m) => { rec.reply.push(m && m.t === "error" ? "error:" + m.msg : String(m && m.t)); return pm(m); };
    p.onMessage.addListener((m) => { if (m && m.t === "req") { try { rec.tag = new URL(m.url).searchParams.get("tag") || ""; } catch (e) {} } }); });
  return true; }'''
OBS = '(t) => (self.__kadriDoc || []).filter((r) => r.tag === t)'
RULE_TOGGLE = '''async () => { const r = { id: 999001, priority: 1, action: { type: "block" }, condition: { requestDomains: ["nie.kadri-unbenutzt.invalid"], tabIds: [-1] } };
  await chrome.declarativeNetRequest.updateSessionRules({ addRules: [r] }); await chrome.declarativeNetRequest.updateSessionRules({ removeRuleIds: [999001] }); return true; }'''


def launch(p, extra_args):
    """Wie common.launch, aber OHNE Playwrights Standardschalter --disable-back-forward-cache (sonst gibt es keinen BFCache)."""
    d = tempfile.mkdtemp(prefix='kadri-bfc-')
    ctx = p.chromium.launch_persistent_context(
        d, headless=False, executable_path=os.environ.get('KADRI_CHROMIUM') or None, ignore_default_args=['--disable-back-forward-cache'],
        args=['--disable-extensions-except=' + common.EXT, '--load-extension=' + common.EXT] + extra_args,
        viewport={'width': 400, 'height': 800}, locale='de-DE')
    sw = ctx.service_workers[0] if ctx.service_workers else None
    if not sw:
        try:
            sw = ctx.wait_for_event('serviceworker', timeout=20000)
        except Exception:
            sw = None
    return ctx, sw, d


def tag():
    SEQ[0] += 1
    return 'b%d' % SEQ[0]


def send(pg, url, anonymous, purpose='subtitle', wait=8000):
    try:
        return pg.evaluate(BRIDGE, {'req': {'url': url, 'method': 'GET', 'kadriPurpose': purpose, 'anonymous': anonymous}, 'wait': wait})
    except Exception as e:
        return {'error': 'evaluate: ' + str(e)[:80]}


def ready(pg, secs=20):
    """Inhaltsskript und Brücke bereit – ohne Netzabruf (guard lehnt eine Nicht-http-Adresse vor jedem Abruf ab)."""
    t0 = time.time()
    while time.time() - t0 < secs:
        r = send(pg, 'kadri-bereit:x', True, '', wait=1500)
        if str(r.get('error', '')).startswith('nicht erlaubt'):
            return True
        time.sleep(0.3)
    return False


def measure(pg, sw, anonymous=False):
    """Ein Untertitelabruf über Kadri → (Antwort, Serverzugriffe, Beobachtung im Service Worker)."""
    t = tag()
    res = send(pg, A + '/s.vtt?tag=' + t, anonymous)
    time.sleep(0.3)
    hits = [x for x in LOG if x['tag'] == t]
    try:
        obs = sw.evaluate(OBS, t)
    except Exception:
        obs = []
    return res, hits, obs


def scenario(p, args, label, mid, run):
    case = '%s (Lauf %d)' % (label, run)
    ctx, sw, _ = launch(p, extra_args=args)
    reasons = []
    try:
        if not sw or not sw.evaluate(OBS_ON):
            invalid(case + ' – Beobachter im Service Worker nicht installiert', ''); return
        ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'}])
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        cdp = ctx.new_cdp_session(pg)
        cdp.send('Page.enable')
        cdp.on('Page.backForwardCacheNotUsed', lambda e: reasons.append(sorted(set(x.get('reason', '?') for x in e.get('notRestoredExplanations', [])))))
        pg.goto(A + '/a')
        if not ready(pg):
            invalid(case + ' – Brücke in A nicht bereit', ''); return
        r1, h1, o1 = measure(pg, sw)
        if not h1 or not o1:
            invalid(case + ' – Ausgangsabruf in A nicht erreicht', dict(hits=len(h1), obs=len(o1))); return
        check(case + ': A, Sitzungsauftrag aus aktivem Hauptdokument → mit Sitzung', h1[0]['cookies'] == ['lax'] and o1[0]['life'] == 'active' and o1[0]['frame'] == 0 and bool(o1[0]['doc']),
              dict(cookies=h1[0]['cookies'], life=o1[0]['life'], frame=o1[0]['frame']))
        pg.goto(A + '/b')
        if not ready(pg):
            invalid(case + ' – Brücke in B nicht bereit', ''); return
        if mid == 'session':
            rb, hb, _ = measure(pg, sw)
            if not hb:
                invalid(case + ' – Zwischenabruf in B nicht erreicht', rb); return
        elif mid == 'anon':
            rb, hb, _ = measure(pg, sw, anonymous=True)
            if not hb or hb[0]['cookies']:
                invalid(case + ' – anonymer Zwischenabruf in B nicht wie erwartet', dict(hits=len(hb), cookies=hb[0]['cookies'] if hb else None)); return
        elif mid == 'page':
            t = tag()
            pg.evaluate('(u) => fetch(u, { credentials: "include" }).then((r) => r.status)', A + '/s.vtt?tag=' + t)
            if not [x for x in LOG if x['tag'] == t]:
                invalid(case + ' – eigener Abruf der Seite in B nicht erreicht', ''); return
        elif mid == 'rule':
            sw.evaluate(RULE_TOGGLE)
        time.sleep(0.5)
        n_reasons = len(reasons)
        # (eine Rückkehr aus dem BFCache löst kein load aus – nur auf den Commit warten)
        pg.go_back(wait_until='commit', timeout=15000)
        pg.wait_for_function('() => location.pathname === "/a" && document.readyState === "complete"', timeout=10000)
        time.sleep(0.5)
        persisted = pg.evaluate('() => window.__ps.slice(-1)[0] === true')
        why = reasons[n_reasons:]
        if not ready(pg):
            invalid(case + ' – Brücke nach der Rückkehr nicht bereit', ''); return
        r2, h2, o2 = measure(pg, sw)
        print('MEAS %s: %s' % (case, json.dumps(dict(bfcache=persisted, notRestored=why, back_cookies=h2[0]['cookies'] if h2 else None,
                                                    back_life=o2[0]['life'] if o2 else None, same_doc_as_A=(o2[0]['doc'] == o1[0]['doc']) if o2 else None), ensure_ascii=False)), flush=True)
        if not h2 or not o2:
            invalid(case + ' – Abruf nach der Rückkehr nicht erreicht', ''); return
        if persisted:
            check(case + ': Rückkehr AUS dem BFCache – ursprüngliche Dokumentkennung, aktiv, Hauptfenster, mit Sitzung',
                  o2[0]['doc'] == o1[0]['doc'] and o2[0]['life'] == 'active' and o2[0]['frame'] == 0 and h2[0]['cookies'] == ['lax'],
                  dict(same=o2[0]['doc'] == o1[0]['doc'], life=o2[0]['life'], cookies=h2[0]['cookies']))
        else:
            invalid(case + ' – Rückkehr kam NICHT aus dem BFCache (kein Wiederherstellungstest)', why)
            check(case + ': Rückkehr ohne BFCache = neues Dokument (neue Kennung), aktiv, mit Sitzung',
                  o2[0]['doc'] != o1[0]['doc'] and o2[0]['life'] == 'active' and h2[0]['cookies'] == ['lax'],
                  dict(same=o2[0]['doc'] == o1[0]['doc'], life=o2[0]['life'], cookies=h2[0]['cookies']))
        pg.reload()
        if not ready(pg):
            invalid(case + ' – Brücke nach Reload nicht bereit', ''); return
        r3, h3, o3 = measure(pg, sw)
        if not h3 or not o3:
            invalid(case + ' – Abruf nach Reload nicht erreicht', ''); return
        check(case + ': Reload = neues Dokument (Kennung ≠ A und ≠ Rückkehr), mit Sitzung',
              o3[0]['doc'] != o1[0]['doc'] and o3[0]['doc'] != o2[0]['doc'] and h3[0]['cookies'] == ['lax'], dict(cookies=h3[0]['cookies']))
        return persisted, why
    finally:
        ctx.close()


def main():
    srv = Srv(('127.0.0.1', PORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    args = ['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server']
    summary = {}
    try:
        with sync_playwright() as p:
            for label, mid in (('K Kontrolle ohne Zwischenabruf', None), ('S Zwischenabruf Sitzungsauftrag über Kadri', 'session'),
                               ('N Zwischenabruf ausdrücklich anonym über Kadri', 'anon'), ('P Zwischenabruf der Seite selbst', 'page'),
                               ('R nur Regeländerung der Erweiterung (kein Abruf)', 'rule')):
                for run in (1, 2, 3):
                    try:
                        r = scenario(p, args, label, mid, run)
                    except Exception as e:
                        invalid('%s (Lauf %d) – Ausnahme: %s' % (label, run, str(e)[:120]), '')
                        r = None
                    summary.setdefault(label, []).append(r)
    finally:
        srv.shutdown()
    print('ZUSAMMENFASSUNG %s' % json.dumps({k: [None if x is None else {'bfcache': x[0], 'notRestored': x[1]} for x in v] for k, v in summary.items()}, ensure_ascii=False), flush=True)
    done()


if __name__ == '__main__':
    main()
    shutdown()
    raise SystemExit(exit_code())
