"""H2-C – MP4-Datenschutz am kontrollierten Weg (ersetzt den Speicher-/Hinweisteil von test_mp4, der an den eigenen
nativen Start gebunden war). TESTBAU (KADRI_EXT = dist/test): Diagnose und Menü werden wie in test_mp4 über das offene
Shadow-DOM gelesen; Tipp und Bedienung echt.

Quellen tragen Geheimnisse in Pfad und Abfrage (sig=SECRET-…, token=…). Geprüft nach jedem Ablauf:
  Speicher   chrome.storage.local/.session der Erweiterung, localStorage/sessionStorage der Seite – keine Adresse, kein Pfad,
             kein Token
  Hinweise   jeder Hinweis/Anzeigetext im Player (MutationObserver) – ohne Adresse/Token
  Menü       Download-Menü – ohne Adresse/Token
  Diagnose   anonymisierte Fassung ohne Hosts, Ports, Pfade, Abfragen, Token, Dateinamen; der Zustand des kontrollierten
             Wegs steht darin („MP4 kontrolliert: …“), die Vollfassung enthält Adressteile (Kontrolle des Tests)
Abläufe: P1 gleiche Origin, kontrolliert gespielt (blob:) · P2 Ablehnung: HLS-Liste statt MP4 (Hinweis mit Grund) ·
P3 Fehler nach dem Start (Content-Range verschoben → Spiegelung/Hinweis) · P4 fremde Quelle ohne CORS (Hinweis)
Kontrollen: K0 negativ – frisches Profil vor jeder Kadri-Aktion: Speicher ohne Treffer; K1 positiv (synthetisch) – ein
Kanarienwert mit Adresse und Token im Erweiterungsspeicher wird vom selben Suchmuster gefunden, danach entfernt."""
import http.server, json, os, re, threading, time
from pathlib import Path

from common import R, WEB, check, done, exit_code, invalid, launch, real_tap, shutdown, sync_playwright
from h2c_ui import kadri, meas, wait_play

PORT = 8801
CDN = 'http://cdn.kadri-a.test:%d/' % PORT
WWW = 'http://www.kadri-a.test:%d/' % PORT
W = Path(WEB)
FS = (W / 'h2c/avc_fs.mp4').read_bytes()
SEG = sorted(p.name for p in (W / 'hls2/a').glob('seg*.m4s'))
LEAK = re.compile(r'kadri-a\.test|8801|127\.0\.0\.1|https?:|/media/|priv-[a-z]+\.mp4|\.mp4\b|SECRET|abc123def|sig=|token=')
# Speicher: wie test_mp4 (Pfad, Datei, Token, Abfrage) – ein Seitenhost darf als Seiteneinstellung vorkommen
STORE_LEAK = re.compile(r'/media/|priv-[a-z]+\.mp4|\.mp4\b|SECRET|abc123def|sig=|token=')
CASES = {
    'P1': dict(page=CDN, q='sig=SECRET-P1&token=abc123def456ghi789'),
    'P2': dict(page=CDN, q='sig=SECRET-P2&token=abc123def456ghi789', mode='hls'),
    'P3': dict(page=CDN, q='sig=SECRET-P3&token=abc123def456ghi789', mode='late'),
    'P4C': dict(page=WWW, q='sig=SECRET-P4&token=abc123def456ghi789', cors=True),
    'P4': dict(page=WWW, q='sig=SECRET-P4&token=abc123def456ghi789', cors=False),
}
CNT = {}


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def handle(self):
        try:
            super().handle()
        except OSError:
            pass

    def out(self, code, body, hd):
        self.send_response(code)
        for k, v in hd.items():
            self.send_header(k, v)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_GET(self):
        path, _, q = self.path.partition('?')
        if path == '/view':
            case, _, rest = q.partition('&')
            c = CASES[case.split('-')[0]]
            src = '%smedia/%s/priv-%s.mp4?%s' % (CDN, case, case.lower().split('-')[0], c['q'])
            body = ('<!doctype html><title>Privat-Testseite</title><body style="margin:0"><video id=v autoplay loop playsinline muted '
                    'style="width:100%%;height:225px" src="%s"></video>' % src).encode()
            return self.out(200, body, {'Content-Type': 'text/html', 'Cache-Control': 'no-store'})
        if not path.startswith('/media/'):
            return self.out(404, b'', {})
        case = path.split('/')[2]
        c = CASES[case.split('-')[0]]
        hd = {'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store', 'ETag': '"priv-v1"'}
        if self.headers.get('Origin') and c.get('cors', True):
            hd.update({'Access-Control-Allow-Origin': self.headers['Origin'], 'Access-Control-Expose-Headers': 'Content-Range, Content-Length, ETag'})
        dest = self.headers.get('Sec-Fetch-Dest', '')
        rg = self.headers.get('Range', '')
        script = dest == 'empty'
        n = CNT[case] = CNT.get(case, 0) + (1 if script and rg != 'bytes=0-4095' else 0)
        if script and c.get('mode') == 'hls' and rg != 'bytes=0-4095':
            pl = ('#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:2\n' + ''.join('#EXTINF:2,\n%s\n' % s for s in SEG) + '#EXT-X-ENDLIST\n').encode()
            hd['Content-Range'] = 'bytes 0-%d/%d' % (len(pl) - 1, len(pl))
            return self.out(206, pl, hd)
        m = re.match(r'bytes=(\d+)-(\d*)$', rg)
        if not m:
            return self.out(200, FS, hd)
        lo = int(m.group(1)); hi = min(int(m.group(2)) if m.group(2) else len(FS) - 1, len(FS) - 1)
        shift = 512 if (c.get('mode') == 'late' and script and n > 6) else 0
        hd['Content-Range'] = 'bytes %d-%d/%d' % (lo + shift, hi + shift, len(FS))
        return self.out(206, FS[lo:hi + 1], hd)


def storage(sw, pg):
    ext = sw.evaluate('async () => JSON.stringify([await chrome.storage.local.get(null), chrome.storage.session ? await chrome.storage.session.get(null) : {}])')
    page = pg.evaluate('() => JSON.stringify([Object.assign({}, localStorage), Object.assign({}, sessionStorage)])')
    return ext + page


def watch_texts(pg):
    return pg.evaluate('''() => { const r = %s; window.__txt = window.__txt || [];
      for (const sel of [".toast", ".vind"]) { const t = r.querySelector(sel); if (!t || t.__obs) continue; t.__obs = true;
        new MutationObserver(() => window.__txt.push(t.textContent)).observe(t, { childList: true, characterData: true, subtree: true }); }
      return !!r.querySelector(".toast")?.__obs; }''' % R)


def texts(pg):
    return pg.evaluate('() => (window.__txt || []).filter(Boolean)')


def anon_diag(sw, pg):
    sw.evaluate("""async () => { const [t] = await chrome.tabs.query({ active: true, currentWindow: true });
      await chrome.tabs.sendMessage(t.id, { t: 'kadri-menu' }, { frameId: 0 }); }""")
    pg.wait_for_function('() => !!%s.querySelector(".diag textarea")' % R, timeout=10000)
    anon0 = pg.evaluate('() => %s.querySelector(".diag textarea").value' % R)
    pg.locator('.diag .dfull').click()
    full = pg.evaluate('() => %s.querySelector(".diag textarea").value' % R)
    pg.evaluate('() => { const b = %s.querySelector(".diag"); if (b) b.remove(); }' % R)
    return anon0, full


def dl_menu(pg):
    try:
        pg.evaluate('() => %s.querySelector("button[aria-label^=Herunterladen]").dispatchEvent(new MouseEvent("contextmenu", { bubbles: true }))' % R)
        time.sleep(0.4)
        items = pg.evaluate('() => Array.from(%s.querySelectorAll(".vmenu.on .vmi")).map(b => b.textContent)' % R)
        pg.evaluate('() => { const r = %s; const m = r.querySelector(".vmenu"); if (m) m.classList.remove("on"); r.querySelector(".vp").classList.remove("menu"); }' % R)
        return items
    except Exception:
        return None


def run(ctx, sw):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto(CDN + 'view?P1-x')
    k0 = storage(sw, pg)
    check('K0 negativ: frisches Profil vor jeder Kadri-Aktion – Speicher ohne Adresse/Token', not STORE_LEAK.findall(k0), STORE_LEAK.findall(k0)[:5])
    sw.evaluate("async () => chrome.storage.local.set({ 'h2c-canary': 'http://cdn.kadri-a.test:8801/media/x/priv-x.mp4?sig=SECRET-CANARY&token=abc123def' })")
    k1 = storage(sw, pg)
    sw.evaluate("async () => chrome.storage.local.remove('h2c-canary')")
    k1b = storage(sw, pg)
    check('K1 positiv (synthetisch): Kanarienwert mit Adresse und Token im Erweiterungsspeicher wird gefunden, nach Entfernen nicht mehr',
          bool(STORE_LEAK.findall(k1)) and not STORE_LEAK.findall(k1b), dict(found=sorted(set(STORE_LEAK.findall(k1))), after=STORE_LEAK.findall(k1b)))
    res = {}
    for i, case in enumerate([c for c in CASES if not os.environ.get('H2C_ONLY') or c in os.environ['H2C_ONLY'].split(',')]):
        c = CASES[case]
        cid = '%s-%d' % (case, i)
        pg.goto(c['page'] + 'view?' + cid)
        try:
            pg.wait_for_function('document.getElementById("v").currentTime > 1.0', timeout=20000)
        except Exception:
            invalid('%s: Seite spielt nicht' % case); continue
        pg.evaluate('document.getElementById("v").muted = false')
        time.sleep(2.5)
        try:
            pg.evaluate('() => { window.__txt = []; }')
            before = watch_texts(pg)   # Hinweisfeld besteht schon vor dem Tipp – schnelle Ablehnungen nicht verpassen
        except Exception:
            before = False
        if not real_tap(pg):
            invalid('%s: Tipp nicht zugestellt' % case); continue
        try:
            pg.wait_for_function('() => !!%s.querySelector(".vp")' % R, timeout=8000)
            during = watch_texts(pg)
        except Exception:
            during = False
        dt, m = wait_play(pg, time.time() + 10)
        if c.get('mode') == 'late' and dt is not None:   # Fehler erst nach dem Start: Sprung an eine ungepufferte Stelle
            pg.evaluate('() => { const v = %s.querySelector(".vv"); v.currentTime = 36; }' % R)
        time.sleep(5)
        k = kadri(pg)
        now = [x for x in ((k.get('ind') or {}).get('text'), (k.get('toast') or {}).get('text')) if x]
        r = dict(src=(k.get('main') or {}).get('src'), started=dt is not None, texts=list(dict.fromkeys(texts(pg) + now)), menu=dl_menu(pg) if k.get('vp') else None)
        try:
            r['anon'], full = anon_diag(sw, pg)
            r['fullHasAddr'] = bool(re.search(r'kadri-a\.test|priv-', full))
            r['ctlLine'] = (re.findall(r'MP4 kontrolliert: [^|\n]*', r['anon']) or [''])[0]
            if os.environ.get('H2C_DUMP'):
                print('DUMP', case, re.findall(r'(?:MP4 kontrolliert|Natives Laden)[^|]*', full), re.findall(r'(?:MP4 kontrolliert|Natives Laden)[^|]*', r['anon']), flush=True)
        except Exception as e:
            r['anon'], r['fullHasAddr'], r['ctlLine'] = '', None, 'Diagnose nicht erreichbar: ' + type(e).__name__
        if case == 'P4' and k.get('vp'):
            check('P4 ohne CORS darf keinen Player zurücklassen', False)
        if not (before and during and r['menu'] and r['anon'] and r['fullHasAddr'] is not None):
            # Kein Menü bei sofortiger Ablehnung. Beobachter vor dem Tipp und
            # positive Ablehnungs- und Diagnosekontrolle sind hier zwingend.
            if case == 'P4' and before and not k.get('vp') and r['texts'] and r['anon']:
                check('P4 ohne offenen Player: Speicher, beobachtete Hinweise und anonyme Diagnose',
                      r['fullHasAddr'] is True and not STORE_LEAK.search(storage(sw, pg))
                      and not any(LEAK.search(t) for t in r['texts']) and not LEAK.search(r['anon']))
                check('P4: begründete Ablehnung, kein Player und kein Menü',
                      dt is None and any('nicht' in t or 'ohne Freigabe' in t for t in r['texts'])
                      and pg.evaluate('() => !%s.querySelector(".vp, .vmenu.on")' % R))
                continue
            invalid(case + ': Beobachter, Menü oder Diagnose nicht vollständig messbar',
                    dict(before=before, during=during, menu=bool(r['menu']), diag=bool(r['anon'])))
            continue
        r['store'] = storage(sw, pg)
        leaks = dict(store=STORE_LEAK.findall(r['store']), texts=[t for t in r['texts'] if LEAK.search(t)], menu=[t for t in (r['menu'] or []) if LEAK.search(t)],
                     anon=LEAK.findall(r['anon']))
        r['leaks'] = leaks
        res[case] = r
        meas(case, **{x: r[x] for x in ('src', 'started', 'texts', 'menu', 'ctlLine', 'fullHasAddr', 'leaks')})
        pg.goto('about:blank'); time.sleep(0.5)
    exp = {'P1': ('kontrolliert gespielt', lambda r: r['src'] == 'blob' and 'spielt' in r['ctlLine']),
           'P2': ('Ablehnung HLS statt MP4, Grund sichtbar', lambda r: r['src'] != 'blob' and any('HLS-Liste statt MP4' in t for t in r['texts'] + [r['ctlLine']])),
           'P3': ('Fehler nach Start, Grund sichtbar', lambda r: r['started'] and any('Content-Range' in t for t in r['texts'] + [r['ctlLine']])),
           'P4C': ('fremd mit CORS, Menü-Kontrolle', lambda r: r['src'] == 'blob' and 'spielt' in r['ctlLine']),
           'P4': ('fremd ohne CORS, Hinweis', lambda r: r['src'] != 'blob' and bool(r['texts']))}
    for case, (label, pre) in exp.items():
        r = res.get(case)
        if not r:
            continue
        lk = r['leaks']
        ok_pre = pre(r)
        check('%s (%s): Speicher, Hinweise, Menü und anonymisierte Diagnose ohne Host, Port, Pfad, Abfrage, Token oder Dateinamen' % (case, label),
              ok_pre and not any(lk.values()) and r['fullHasAddr'] is True, dict(pre=ok_pre, leaks=lk, ctl=r['ctlLine'], texts=r['texts'][:4], fullHasAddr=r['fullHasAddr']))


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server',
                                           '--unsafely-treat-insecure-origin-as-secure=%s,%s' % (WWW[:-1], CDN[:-1])])
        try:
            run(ctx, sw)
        finally:
            ctx.close()
finally:
    srv.shutdown()
    shutdown()
done()
raise SystemExit(exit_code())
