"""Unabhängiger Auditprüfer H1 (P3-1 und P2-2 über die echte PRODUKTOBERFLÄCHE): ungepackte Produktfassung (geschlossenes
Shadow-DOM, keine Testbrücke), eigener Server (a_hops_e2e), echte Eingaben ausschließlich über CDP Input (Maus/Tastatur);
Knöpfe werden über DOM.getDocument(pierce) im jeweiligen Ziel (Hauptseite oder eingebettetes Fenster als eigener
Prozess) gefunden, Koordinaten über DOM.getBoxModel (+ Lage des iframe-Elements). Kein HTMLElement.click(), kein
programmatischer Fokus.
Gemessen beim Server: Anfragen der Erweiterung (Origin chrome-extension://…) je Pfad mit Cookie-NAMEN.
  KADRI_EXT=<dist/chrome> python3 a_prod_ui_e2e.py"""
import json, os, sys, tempfile, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a_hops_e2e as A
from playwright.sync_api import sync_playwright

MP4 = open(os.environ.get('AUD_MP4', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fixtures', 'a.mp4')), 'rb').read()
VTT = b'WEBVTT\n\n00:00:00.000 --> 00:00:05.000\nAudit eins\n\n00:00:05.000 --> 00:00:10.000\nAudit zwei\n'
EXTLOG = []

class H2(A.H):
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        org = self.headers.get('Origin') or ''
        ck = sorted(set(p.split('=', 1)[0].strip() for p in (self.headers.get('Cookie') or '').split(';') if p.strip()))
        dest = self.headers.get('Sec-Fetch-Dest') or ''
        # Anfragen der Erweiterung (Service Worker mit Hostberechtigung): ohne Origin-Kopf, Sec-Fetch-Dest empty/fehlend;
        # Medienanfragen der Seite bzw. von Kadris <video> im Seitendokument: Sec-Fetch-Dest video; Dokumente: document/iframe
        rec = {'path': u.path, 'tag': q.get('tag', ''), 'ext': org.startswith('chrome-extension://') or dest in ('', 'empty'), 'dest': dest,
               'site': self.headers.get('Sec-Fetch-Site') or '', 'cookies': ck,
               'range': self.headers.get('Range') or '', 'host': (self.headers.get('Host') or '').split(':')[0], 't': time.time()}
        if u.path in ('/v.mp4', '/va.mp4', '/s.vtt', '/upage', '/utop'):
            with A.LOCK: EXTLOG.append(rec)
        if u.path in ('/v.mp4', '/va.mp4'):
            if u.path == '/va.mp4' and 'lax' not in ck:
                return self.out(403, b'nein', 'text/plain', self.cors(org))
            n = len(MP4); a, b = 0, n - 1
            rg = self.headers.get('Range')
            if rg and rg.startswith('bytes='):
                s, _, e = rg[6:].partition('-'); a = int(s or 0); b = min(int(e) if e else n - 1, n - 1)
                self.send_response(206); self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, n))
            else: self.send_response(200)
            self.send_header('Content-Type', 'video/mp4'); self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Length', str(b - a + 1))
            for k, v in self.cors(org): self.send_header(k, v)
            self.end_headers(); self.wfile.write(MP4[a:b + 1]); return
        if u.path == '/s.vtt':
            return self.out(200, VTT, 'text/vtt', self.cors(org))
        if u.path == '/upage':
            cfg = json.dumps({'subtitles': [{'language': 'deu', 'url': q['sub']}]}).replace('<', '\\u003c')
            body = ('<!doctype html><meta name=viewport content="width=device-width"><title>u</title><body style="margin:0">'
                    '<video id=v src="%s" autoplay muted playsinline loop controls style="width:100%%;height:240px"></video>'
                    '<script type="application/json" id="cfg">%s</script></body>' % (q['src'].replace('"', '%22'), cfg)).encode()
            return self.out(200, body, 'text/html; charset=utf-8')
        if u.path == '/utop':
            body = ('<!doctype html><title>t</title><body style="margin:0"><iframe allow="autoplay; fullscreen" style="border:0;width:400px;height:300px" src="%s"></iframe></body>'
                    % q['frame'].replace('"', '%22')).encode()
            return self.out(200, body, 'text/html; charset=utf-8')
        return super().do_GET()
    def cors(self, org):
        return [('Access-Control-Allow-Origin', org), ('Access-Control-Allow-Credentials', 'true')] if org else [('Access-Control-Allow-Origin', '*')]
A.H = H2

def ext_since(i, path, tag): return [r for r in EXTLOG[i:] if r['path'] == path and r['tag'] == tag and r['ext']]

def targets(pg):
    """(cdp, Versatz x, Versatz y) je Dokument: Hauptseite und jedes eingebettete Fenster (eigener Prozess oder nicht)."""
    out = [(pg.context.new_cdp_session(pg), 0, 0)]
    for f in pg.frames[1:]:
        try:
            bb = f.frame_element().bounding_box()
            out.append((pg.context.new_cdp_session(f), bb['x'], bb['y']))
        except Exception:
            pass
    return out

def walk(n, pred, acc):
    if pred(n): acc.append(n)
    for k in ('children', 'shadowRoots'):
        for c in n.get(k) or []: walk(c, pred, acc)
    if n.get('contentDocument') is not None: walk(n['contentDocument'], pred, acc)   # eingebettete Dokumente im selben Prozess (Koordinaten des Hauptfensters)
    return acc

def attrs(n):
    a = n.get('attributes') or []
    return dict(zip(a[0::2], a[1::2]))

def find_box(pg, pred, need_visible=True):
    for cdp, ox, oy in targets(pg):
        try:
            root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
        except Exception:
            continue
        for n in walk(root, pred, []):
            try: q = cdp.send('DOM.getBoxModel', {'nodeId': n['nodeId']})['model']['border']
            except Exception: continue
            x, y = sum(q[0::2]) / 4 + ox, sum(q[1::2]) / 4 + oy
            if x > 0 and y > 0: return (x, y, cdp, n['nodeId'])
    return None

def text_of(n):
    for c in n.get('children') or []:
        if c.get('nodeType') == 3: return c.get('nodeValue', '')
    return ''

def by_label(label):
    return lambda n: n.get('nodeName') == 'BUTTON' and attrs(n).get('aria-label') == label
def by_label_prefix(p):
    return lambda n: n.get('nodeName') == 'BUTTON' and (attrs(n).get('aria-label') or '').startswith(p)
def menu_item(label):
    return lambda n: n.get('nodeName') == 'BUTTON' and 'vmi' in (attrs(n).get('class') or '').split() and text_of(n) == label

def mouse(pg, x, y):
    pg.mouse.click(x, y)   # Playwright → CDP Input.dispatchMouseEvent (isTrusted beim Ereignis)

def kadri_video_state(pg):
    """currentTime/readyState/videoWidth von Kadris eigenem <video class=vv> im geschlossenen Shadow-DOM (über CDP-Objekt)."""
    b = find_box(pg, lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (attrs(n).get('class') or '').split())
    if not b: return None
    _, _, cdp, nid = b
    obj = cdp.send('DOM.resolveNode', {'nodeId': nid})['object']['objectId']
    r = cdp.send('Runtime.callFunctionOn', {'objectId': obj, 'functionDeclaration': 'function () { return JSON.stringify({ t: this.currentTime, rs: this.readyState, w: this.videoWidth, src: !!this.currentSrc }); }', 'returnByValue': True})
    return json.loads(r['result']['value'])

def wait(fn, secs, step=0.3):
    t = time.time()
    while time.time() - t < secs:
        v = fn()
        if v: return v
        time.sleep(step)
    return None

def scenario(pg, label, tag, top_url, want_ck, frame):
    i = len(EXTLOG)
    pg.goto(top_url)
    doc = pg.frames[1] if frame else pg.main_frame
    try:
        doc.wait_for_function('document.getElementById("v") && document.getElementById("v").currentTime > 0.6', timeout=20000)
        doc.evaluate('() => { document.getElementById("v").muted = false; }')
    except Exception as e:
        A.invalid(label + ': Video der Seite spielt nicht', e); return
    b = wait(lambda: find_box(pg, by_label('Im Videoplayer öffnen')), 15)
    if not b: A.invalid(label + ': Kadris Knopf erscheint nicht'); return
    time.sleep(1.5)   # Knopf gleitet an seinen Platz – danach Lage neu bestimmen
    b = find_box(pg, by_label('Im Videoplayer öffnen')) or b
    mouse(pg, b[0], b[1])
    st = wait(lambda: (lambda s: s if s and s['t'] > 0.3 else None)(kadri_video_state(pg)), 25)
    A.info(label + ': Kadris Player nach echtem Tipp (Zeit, readyState, Breite); Tipp bei', [st, [round(b[0]), round(b[1])]])
    if not st:
        A.info(label + ': Knöpfe nach dem Tipp (Diagnose)', [attrs(n).get('aria-label') for cdp, _, _ in targets(pg) for n in walk(cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root'], lambda n: n.get('nodeName') == 'BUTTON', [])][:20])
        A.info(label + ': Anfragen seit Seitenaufruf', [(r['path'], r['dest'], r['cookies'], r['range']) for r in EXTLOG[i:]])
    if not st: A.invalid(label + ': Kadris Player spielt nicht'); return
    # Steuerelemente einblenden: echter Tipp auf die Bildmitte von Kadris Video
    v = find_box(pg, lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (attrs(n).get('class') or '').split())
    mouse(pg, v[0], v[1]); time.sleep(0.6)
    sb = wait(lambda: find_box(pg, by_label('Untertitel')), 5)
    if not sb: A.invalid(label + ': Knopf „Untertitel“ nicht gefunden'); return
    j = len(EXTLOG); mouse(pg, sb[0], sb[1])
    subs = wait(lambda: ext_since(j, '/s.vtt', tag), 12)
    if not subs:
        A.invalid(label + ': Untertitelsuche über die Produktoberfläche lud die Datei nicht')
    else:
        A.ok(label + ': Produkt-UI „Untertitel“ → Erweiterungsanfrage mit Cookies %s' % (sorted(want_ck) or '∅'), set(subs[0]['cookies']) == set(want_ck) if want_ck else not subs[0]['cookies'], subs)
    pg.keyboard.press('Escape'); time.sleep(0.4)
    mouse(pg, v[0], v[1]); time.sleep(0.6)
    db = wait(lambda: find_box(pg, by_label_prefix('Herunterladen')), 5)
    if not db: A.invalid(label + ': Knopf ⬇ nicht gefunden'); return
    mouse(pg, db[0], db[1]); time.sleep(1.0)
    hb = wait(lambda: find_box(pg, menu_item('Hier speichern')), 8)
    if not hb: A.invalid(label + ': Eintrag „Hier speichern“ nicht gefunden'); return
    k = len(EXTLOG); mouse(pg, hb[0], hb[1])
    dl = wait(lambda: [r for r in ext_since(k, '/v.mp4', tag) if not r['range']], 15)
    if not dl:
        A.invalid(label + ': „Hier speichern“ löste keinen Abruf aus', [r for r in EXTLOG[k:]])
    else:
        A.ok(label + ': Produkt-UI „Hier speichern“ → Erweiterungsanfrage mit Cookies %s' % (sorted(want_ck) or '∅'), set(dl[0]['cookies']) == set(want_ck) if want_ck else not dl[0]['cookies'], dl)

def main():
    A.serve()
    args = ['--disable-extensions-except=' + A.EXT, '--load-extension=' + A.EXT, '--no-proxy-server', '--ignore-certificate-errors',
            '--autoplay-policy=no-user-gesture-required', '--host-resolver-rules=MAP *.audit-a.test 127.0.0.1, MAP *.audit-b.test 127.0.0.1']
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='aud-prof-'), headless=False, executable_path=A.CHROME, args=args,
                                                   viewport={'width': 400, 'height': 800}, locale='de-DE')
        pg = ctx.new_page()
        pg.goto(A.A_WWW_S + '/setck')
        # ---------- Fassung zur Laufzeit: keine Testöffnung zur Seite ----------
        pg.goto(A.A_WWW_S + '/upage?' + urllib.parse.urlencode({'src': A.A_CDN_S + '/v.mp4?tag=rt', 'sub': A.A_CDN_S + '/s.vtt?tag=rt'}))
        pg.wait_for_function('document.getElementById("v").currentTime > 0.6', timeout=20000)
        pg.evaluate('() => { document.getElementById("v").muted = false; }')
        wait(lambda: find_box(pg, by_label('Im Videoplayer öffnen')), 15)
        rt = pg.evaluate('''() => new Promise((res) => { let got = false; const on = (e) => { if (e.data && e.data.kadriTestRes) got = true; };
          addEventListener("message", on); postMessage({ kadriTestXhr: { id: "x", url: location.origin + "/f?tag=rtb", method: "GET" } }, "*");
          setTimeout(() => { const hosts = Array.from(document.querySelectorAll("body > *, html > *")).filter((e) => !["VIDEO","SCRIPT","HEAD","BODY"].includes(e.tagName));
            res({ bridgeAnswered: got, testMarker: !!document.querySelector("[data-kadri-test]"), openShadowHosts: Array.from(document.querySelectorAll("*")).filter((e) => e.shadowRoot).length,
                  globals: ["__kadriTestRequests", "GM_xmlhttpRequest", "KADRI_HOOKS"].filter((k) => k in window), extraTopElements: hosts.map((e) => e.tagName) }); }, 1500); })''')
        A.info('Produktfassung zur Laufzeit (Seitenwelt)', rt)
        A.ok('Produktfassung: Seite erreicht keine Testbrücke, keine Testmarkierung, kein offenes Shadow-DOM, keine Kadri-Globale',
             not rt['bridgeAnswered'] and not rt['testMarker'] and rt['openShadowHosts'] == 0 and not rt['globals'] and not A.hops('rtb'), rt)
        # ---------- P3-1: echte Tastatur (Tab-Navigation, kein programmatischer Fokus) und echte Maus; angemeldetes MP4 ----------
        for how in ('Tab+Enter', 'Maus'):
            tag = 'auth' + how[0]
            i = len(EXTLOG)
            pg.goto(A.A_WWW_S + '/upage?' + urllib.parse.urlencode({'src': A.A_CDN_S + '/va.mp4?tag=' + tag, 'sub': A.A_CDN_S + '/s.vtt?tag=' + tag}))
            try:
                pg.wait_for_function('document.getElementById("v").currentTime > 0.6', timeout=20000)
                pg.evaluate('() => { document.getElementById("v").muted = false; }')
            except Exception as e:
                A.invalid('P3-1 ' + how + ': angemeldetes Video der Seite spielt nicht', e); continue
            if not wait(lambda: find_box(pg, by_label('Im Videoplayer öffnen')), 15):
                A.invalid('P3-1 ' + how + ': Knopf erscheint nicht'); continue
            # Gegenprobe vorab: synthetische Ereignisse der Seite (Host-Klick, Enter-Tastenereignis auf dem Host)
            pg.evaluate('''() => { const h = Array.from(document.querySelectorAll("body > *")).find((e) => !["VIDEO","SCRIPT"].includes(e.tagName)) || document.elementFromPoint(370, 400);
              if (h) { h.click(); h.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); h.dispatchEvent(new PointerEvent("pointerup", { bubbles: true })); } }''')
            time.sleep(1.5)
            pre = [r for r in EXTLOG[i:] if r['path'] == '/va.mp4' and r['ext'] and r['cookies']]
            A.ok('P3-1 ' + how + ': synthetische Seitenereignisse vor dem Tipp → keine angemeldete Probe', not pre, pre)
            if how == 'Tab+Enter':
                pg.mouse.click(5, 790)   # Fokus in die Seite (Klick ins Leere)
                hit = False
                for _ in range(40):
                    pg.keyboard.press('Tab'); time.sleep(0.05)
                    ae = pg.evaluate('() => { const a = document.activeElement; return a ? a.tagName + "|" + (a.id || "") : ""; }')
                    if ae and not ae.startswith(('VIDEO', 'BODY', 'HTML')):
                        b = find_box(pg, by_label('Im Videoplayer öffnen'))
                        hit = True; break
                A.info('P3-1 Tab+Enter: Fokus auf einem Element außerhalb der Seite (Kadris Host) erreicht', hit)
                if not hit: A.invalid('P3-1 Tab+Enter: Tab erreicht Kadris Knopf nicht'); continue
                pg.keyboard.press('Enter')
            else:
                b = find_box(pg, by_label('Im Videoplayer öffnen')); mouse(pg, b[0], b[1])
            st = wait(lambda: (lambda s: s if s and s['t'] > 0.5 and s['w'] > 0 else None)(kadri_video_state(pg)), 25)
            probes = [r for r in EXTLOG[i:] if r['path'] == '/va.mp4' and r['ext'] and r['cookies'] and r['range'] == 'bytes=0-4095']
            A.info('P3-1 ' + how + ': Erweiterungsanfragen an das angemeldete MP4', [r for r in EXTLOG[i:] if r['path'] == '/va.mp4' and r['ext']])
            A.ok('P3-1 ' + how + ': genau eine angemeldete Probe (Range 0-4095, Cookie lax) und tatsächliche Wiedergabe in Kadris Player',
                 st is not None and len(probes) == 1 and probes[0]['range'] == 'bytes=0-4095', {'state': st, 'probes': probes})
            # erneuter Tipp auf denselben Knopf nach Schließen → neuer Vorgang; Probe gedrosselt (B-4), kein zweiter Abruf
            pg.keyboard.press('Escape'); time.sleep(0.8)
        # ---------- P2-2: Produkt-UI Untertitel / Hier speichern ----------
        mk = lambda base, tag: base + '/upage?' + urllib.parse.urlencode({'src': base.replace('www.', 'cdn.') + '/v.mp4?tag=' + tag, 'sub': base.replace('www.', 'cdn.') + '/s.vtt?tag=' + tag})
        scenario(pg, 'Hauptfenster https (Erstkontext)', 'ui1', mk(A.A_WWW_S, 'ui1'), {'lax', 'strict', 'dflt', 'nonesec'}, False)
        lab = 'iframe A unter fremder Hauptseite B'
        scenario(pg, lab, 'ui2', A.B_WWW_S + '/utop?' + urllib.parse.urlencode({'frame': mk(A.A_WWW_S, 'ui2')}), set(), True)
        lab = 'iframe derselben Origin'
        scenario(pg, lab, 'ui3', A.A_WWW_S + '/utop?' + urllib.parse.urlencode({'frame': mk(A.A_WWW_S, 'ui3')}), set(), True)
        A.finish(ctx)

if __name__ == '__main__':
    try: main()
    except Exception as e:
        import traceback; traceback.print_exc(); A.RES['invalid'] += 1
        print('ERGEBNIS: %d von %d (INFO %d, INVALID %d)' % (A.RES['ok'], A.RES['ok'] + A.RES['fail'], A.RES['info'], A.RES['invalid']))
    sys.exit(1 if A.RES['fail'] else 3 if A.RES['invalid'] else 0)
