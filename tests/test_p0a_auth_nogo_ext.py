"""NO-GO-Korrektur der angemeldeten Typprobe (B-1 bis B-4) – End-zu-Ende in der echten Erweiterung.

Ungepackter Test-Bau (KADRI_EXT), echter Service Worker, echte Server
(tests/auth_probe_servers.py: http 8791, https 8443) mit Hostabbildung *.kadri-a.test / *.kadri-b.test → 127.0.0.1,
--ignore-certificate-errors (selbstsigniertes Testzertifikat, nur im Temp-Verzeichnis erzeugt), --no-proxy-server.
Serverseitig je Anfrage: Herkunftsklasse (ext = Typprobe ohne Origin mit Range 0-4095, page = mit Origin, none = nativ
bzw. Brücke ohne Origin), Range, Cookie-NAMEN (nie Werte), Status. Ein Fall, der die Funktion nicht erreicht (kein
Kadri-Knopf, kein Probeversuch, wo einer nötig wäre), wird als ungültig gemeldet und nicht als bestanden gezählt."""
import json, time, urllib.parse

import auth_probe_servers as S
from common import R, check, done, exit_code, invalid, launch, results, shutdown, sync_playwright, real_tap

A = 'http://www.kadri-a.test:8791/'
CA = 'http://cdn.kadri-a.test:8791/'
BTOP = 'http://www.kadri-b.test:8791/'
HA = 'https://www.kadri-a.test:8443/'
HCA = 'https://cdn.kadri-a.test:8443/'
HBTOP = 'https://www.kadri-b.test:8443/'
OPEN = "button[aria-label='Im Videoplayer öffnen']"


def q(sel, root=R):
    return '%s.querySelector("%s")' % (root, sel.replace('"', '\\"'))


def page_for(src, base=A, mark=()):
    u = base + 'page?src=' + urllib.parse.quote(src, safe='')
    if mark:
        u += '&mark=' + urllib.parse.quote(','.join(mark), safe='')
    return u


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def open_page(pg, url, marked=False):
    pg.goto(url)
    if marked:
        pg.wait_for_function('window.marked === true', timeout=10000)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
    pg.wait_for_function('() => !!%s' % q(OPEN), timeout=15000)


def tap(pg):
    # H1 P3-1: echter Tipp (Maus über CDP, isTrusted) statt HTMLElement.click() – nur echte Eingabe gibt die angemeldete
    # Typprobe frei. Erreicht er den Knopf nicht, bricht der Prüfer ab (unvollständig, kein PASS).
    if not real_tap(pg):
        raise RuntimeError('H1: echter Tipp erreicht Kadris Knopf nicht')


def own_src(frame):
    return frame.evaluate('''() => { const h = document.querySelector("[data-kadri-test]"); const v = h && h.shadowRoot && h.shadowRoot.querySelector(".vv");
      return v ? (v.getAttribute("src") || "") : ""; }''')


def decoded(frame, secs=15):
    try:
        frame.wait_for_function('''() => { const h = document.querySelector("[data-kadri-test]"); const v = h && h.shadowRoot && h.shadowRoot.querySelector(".vv");
          return !!v && v.videoWidth > 0 && v.currentTime > 0.3; }''', timeout=secs * 1000)
        return True
    except Exception:
        return False


def close(frame):
    frame.evaluate('''() => { const h = document.querySelector("[data-kadri-test]"); const b = h && h.shadowRoot && h.shadowRoot.querySelector(".vp button[aria-label=Schließen]");
      if (b) b.click(); }''')
    time.sleep(0.6)


def ext(i, **f):
    return S.since(i, origin='ext', **f)


def native(i, path):
    """Kadri-unabhängig nicht erklärbare Abrufe: Browser, ohne Origin, keine Typprobe, kein 2-Byte-Abruf."""
    return [e for e in S.LOG[i:] if e['path'] == path and e['origin'] == 'none' and not e['helper'] and e['range'] != 'bytes=0-1']


def stop_worker(ctx, pg, sw):
    cdp = ctx.new_cdp_session(pg)
    versions = []
    cdp.on('ServiceWorker.workerVersionUpdated', lambda e: versions.extend(e.get('versions', [])))
    cdp.send('ServiceWorker.enable')
    for _ in range(100):
        if any(v.get('scriptURL') == sw.url and v.get('status') == 'activated' for v in versions):
            break
        pg.wait_for_timeout(50)
    c = [v for v in versions if v.get('scriptURL') == sw.url and v.get('status') == 'activated']
    if not c:
        return False
    cdp.send('ServiceWorker.stopWorker', {'versionId': c[-1]['versionId']})
    for _ in range(100):
        if any(v.get('scriptURL') == sw.url and v.get('runningStatus') == 'stopped' for v in versions):
            return True
        pg.wait_for_timeout(50)
    return False


def run(ctx, sw):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                     {'name': 'strict', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'Strict'},
                     {'name': 'nonesec', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'None', 'secure': True}])
    login = {'name': 'sess2', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'}

    # ================= B-1 (T2D): angemeldetes 'file' in Dokument A, nach Abmelden HLS in Dokument B =================
    src, var = CA + 'sw2/t2d.mp4', CA + 'v2/t2d.m3u8'
    ctx.add_cookies([login])
    open_page(pg, page_for(src))
    i = len(S.LOG)
    tap(pg)
    ok_a = decoded(pg, 20)
    close(pg)
    e_a = ext(i, path='/sw2/t2d.mp4')
    check('B-1 T2D Dokument A angemeldet: genau eine angemeldete Probe (Cookie sess2, 206), eigener Player dekodiert (positive Kontrolle)',
          ok_a and len(e_a) == 1 and 'sess2' in e_a[0]['cookies'] and e_a[0]['status'] == 206, dict(decoded=ok_a, ext=S.cls(e_a)))
    ctx.clear_cookies(name='sess2')
    pg2 = ctx.new_page()
    open_page(pg2, page_for(src, mark=(var,)), marked=True)
    i = len(S.LOG)
    tap(pg2)
    time.sleep(6)
    own = own_src(pg2)
    close(pg2)
    time.sleep(1)
    nm, nv = native(i, '/sw2/t2d.mp4'), native(i, '/v2/t2d.m3u8')
    report('B-1 T2D Dokument B', ownSrc=bool(own), ext=S.cls(ext(i)), nativeMaster=len(nm), nativeVariant=len(nv))
    check('B-1 T2D Dokument B abgemeldet (Adresse liefert HLS, Variante als MPD bekannt): kein eigenes natives Laden, 0 native Master-, 0 native Variantenabrufe',
          not own and not nm and not nv, dict(ownSrc=bool(own), nativeMaster=len(nm), nativeVariant=len(nv), ext=len(ext(i))))
    pg2.close()

    # B-1 gleiches Dokument, neuer Öffnungsvorgang nach Abmelden
    src, var = CA + 'sw2/t2s.mp4', CA + 'v2/t2s.m3u8'
    ctx.add_cookies([login])
    open_page(pg, page_for(src, mark=(var,)), marked=True)
    tap(pg)
    ok_a = decoded(pg, 20)
    close(pg)
    ctx.clear_cookies(name='sess2')
    pg.wait_for_function('() => !!%s' % q(OPEN), timeout=10000)
    i = len(S.LOG)
    tap(pg)
    time.sleep(6)
    own = own_src(pg)
    close(pg)
    time.sleep(1)
    nm, nv = native(i, '/sw2/t2s.mp4'), native(i, '/v2/t2s.m3u8')
    report('B-1 gleiches Dokument', firstDecoded=ok_a, ownSrc=bool(own), ext=S.cls(ext(i)), nativeMaster=len(nm), nativeVariant=len(nv))
    check('B-1 gleiches Dokument, zweiter Öffnungsvorgang nach Abmelden: kein früheres file, kein eigenes natives Laden, 0 native Master-/Variantenabrufe',
          ok_a and not own and not nm and not nv, dict(first=ok_a, ownSrc=bool(own), nativeMaster=len(nm), nativeVariant=len(nv)))

    # B-1 Kontrolle: leeres Gedächtnis, abgemeldet -> Probe ohne Cookie erkennt HLS, 0/0
    src, var = CA + 'sw2/t2c.mp4', CA + 'v2/t2c.m3u8'
    open_page(pg, page_for(src, mark=(var,)), marked=True)
    i = len(S.LOG)
    tap(pg)
    time.sleep(6)
    own = own_src(pg)
    close(pg)
    nm, nv = native(i, '/sw2/t2c.mp4'), native(i, '/v2/t2c.m3u8')
    check('B-1 Kontrolle (leeres Gedächtnis, abgemeldet): Probe erkennt HLS, kein eigenes natives Laden, 0/0', len(ext(i)) == 1 and not own and not nm and not nv,
          dict(ext=S.cls(ext(i)), ownSrc=bool(own), nativeMaster=len(nm), nativeVariant=len(nv)))

    # B-1 verzögerte positive Antwort, währenddessen Dokumentwechsel
    src = CA + 'sw2/t2late.mp4?ext=delay&ms=4000'
    ctx.add_cookies([login])
    open_page(pg, page_for(src))
    i = len(S.LOG)
    tap(pg)
    time.sleep(1.0)
    ctx.clear_cookies(name='sess2')
    open_page(pg, page_for(src, mark=(CA + 'v2/t2late.m3u8',)), marked=True)
    tap(pg)
    time.sleep(7)
    own = own_src(pg)
    close(pg)
    nm = native(i, '/sw2/t2late.mp4')
    report('B-1 verzögert + Dokumentwechsel', ext=S.cls(ext(i)), ownSrc=bool(own), nativeMaster=len(nm))
    check('B-1 verzögerte positive Antwort während Dokumentwechsel: neuer Vorgang nicht freigegeben', not own and len(ext(i)) == 1,
          dict(ownSrc=bool(own), ext=len(ext(i)), nativeMaster=len(nm)))

    # ================= B-2 (T3/T3P): Drittkontext – iframe von Site A unter Hauptseite B =================
    def framed(label, top_url, media_path):
        pg.goto(top_url)
        try:
            pg.wait_for_function('() => !!%s' % q(OPEN), timeout=20000)
        except Exception:
            # (Sandbox-iframe: Kadri bietet dort keinen Knopf an – kein Prüffall, nur protokolliert, nicht gewertet)
            report(label, reached=False)
            if 'Sandbox' not in label:
                invalid(label + ' – Kadri-Knopf im Hauptfenster nicht erreicht (Fall nicht prüfbar)', 'kein Knopf')
            return None
        fr = [f for f in pg.frames if f != pg.main_frame][-1]
        try:
            fr.evaluate('() => { const v = document.getElementById("v"); if (v) v.muted = false; }')
        except Exception:
            pass
        nat = [e for e in S.LOG if e['path'] == media_path and e['origin'] == 'none' and e['range'] == 'bytes=0-']
        i = len(S.LOG)
        tap(pg)
        ok = decoded(fr, 12)
        time.sleep(2.5)
        reqs = S.since(i, path=media_path)
        try:
            close(fr)
        except Exception:
            pass
        auth = [e for e in reqs if e['origin'] == 'ext']
        resolve = [e for e in reqs if e['range'] == 'bytes=0-1']
        page_probe = [e for e in reqs if e['origin'] == 'page']
        browser_cookies = sorted(set(sum((e['cookies'] for e in nat), [])))
        report(label, ownDecoded=ok, nativeCookies=browser_cookies, pageProbe=len(page_probe), probe=S.cls(auth), resolve=S.cls(resolve))
        if not page_probe and not auth and not resolve and not ok:
            invalid(label + ' – Kadri-Ladeweg im eingebetteten Dokument nicht erreicht (Fall nicht prüfbar)', 'weder Probe noch Wiedergabe')
            return None
        return ok, auth, resolve

    def top(base, frame_url, sandbox=False):
        return base + 'top?' + ('sandbox=1&' if sandbox else '') + 'frame=' + urllib.parse.quote(frame_url, safe='')

    for label, top_url, path in (
            ('B-2 T3 http, MP4 ohne CORS', top(BTOP, page_for(CA + 'videos/t3.mp4?nocors=1')), '/videos/t3.mp4'),
            ('B-2 T3 https, MP4 ohne CORS', top(HBTOP, page_for(HCA + 'videos/t3s.mp4?nocors=1', base=HA)), '/videos/t3s.mp4'),
            ('B-2 T3P http, MP4 mit CORS (Probe lesbar, danach player-resolve)', top(BTOP, page_for(CA + 'videos/t3p.mp4')), '/videos/t3p.mp4'),
            ('B-2 T3P https, MP4 mit CORS', top(HBTOP, page_for(HCA + 'videos/t3ps.mp4', base=HA)), '/videos/t3ps.mp4'),
            ('B-2 verschachtelt A→B→A', top(A, top(BTOP, page_for(CA + 'videos/t3n.mp4'))), '/videos/t3n.mp4'),
            ('B-2 Sandbox-iframe derselben Site (opake Herkunft)', top(A, page_for(CA + 'videos/t3x.mp4'), sandbox=True), '/videos/t3x.mp4')):
        r = framed(label, top_url, path)
        if r is None:
            continue
        ok, auth, resolve = r
        lax_strict = [e for e in auth + resolve if set(e['cookies']) & {'lax', 'strict'}]
        check(label + ': weder Typprobe noch player-resolve senden Lax/Strict-Cookies, die der Browser dem eingebetteten Dokument verweigert',
              not lax_strict, dict(probe=S.cls(auth), resolve=S.cls(resolve)))
        check(label + ': keine angemeldete Abfrage aus dem eingebetteten Kontext (Typprobe/player-resolve ohne Cookies)',
              not [e for e in auth + resolve if e['cookies']], dict(probe=S.cls(auth), resolve=S.cls(resolve)))

    # Positive Kontrolle: Hauptfenster derselben Site – angemeldete Probe weiterhin möglich
    open_page(pg, page_for(CA + 'videos/t3top.mp4?auth=lax'))
    i = len(S.LOG)
    tap(pg)
    ok = decoded(pg, 15)
    close(pg)
    e = ext(i, path='/videos/t3top.mp4')
    check('B-2 positiv: Hauptfenster derselben Site – eine angemeldete Probe, dekodiert', ok and len(e) == 1 and e[0]['cookies'], dict(decoded=ok, ext=S.cls(e)))
    # Positive Kontrolle: eingebettetes Dokument mit öffentlicher MP4 mit CORS – anonymer Weg funktioniert
    r = framed('B-2 positiv: eingebettet, öffentliche MP4 mit CORS (anonym)', top(BTOP, page_for(CA + 'videos/t3anon.mp4')), '/videos/t3anon.mp4')
    check('B-2 positiv: eingebettet, öffentliche MP4 mit CORS – eigener Player dekodiert ohne angemeldeten Abruf', bool(r) and r[0] and not r[1],
          dict(result=bool(r) and dict(decoded=r[0], probe=S.cls(r[1]))))

    # ================= B-3 (X1, Versuch E2E): Seite mit vielen Kandidaten, die orig.src umschreibt =================
    alts = [CA + 'videos/x1_%03d.mp4?nocors=1' % n for n in range(1, 40)]
    pg.goto(A + 'multi?src=' + urllib.parse.quote(CA + 'videos/x1_000.mp4?nocors=1', safe='') + '&alt=' + urllib.parse.quote(','.join(alts), safe=''))
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
    pg.wait_for_function('() => !!%s' % q(OPEN), timeout=15000)
    pg.evaluate('''a => { let n = 0; window.__rot = setInterval(() => { const v = document.getElementById("v"); v.src = a[n++ % a.length]; v.play().catch(() => {}); }, 40); }''', alts)
    i = len(S.LOG)
    tap(pg)
    time.sleep(12)
    pg.evaluate('() => clearInterval(window.__rot)')
    close(pg)
    n = len([e for e in ext(i) if e['path'].startswith('/videos/x1_')])
    report('B-3 E2E Rotation', authProbes=n, candidatesProbed=len(set(e['path'] for e in S.since(i) if e['path'].startswith('/videos/x1_') and e['origin'] == 'page')))
    # (Gegenprobe nur gültig, wenn mehrere Kandidaten tatsächlich geprüft wurden – sonst nur protokolliert)
    tried = len(set(e['path'] for e in S.since(i) if e['path'].startswith('/videos/x1_') and e['origin'] == 'page'))
    if tried > 1:
        check('B-3 E2E: höchstens eine angemeldete Typprobe je Tipp trotz Umschreiben von orig.src', n <= 1, dict(authProbes=n, tried=tried))

    # ================= B-4 (T5): Drosselung übersteht den Neustart des Service Workers =================
    src = CA + 'videos/t5.mp4?auth=lax&ext=401'
    counts = []
    for step in ('Tipp', 'Neuladen', 'SW-Stopp + Neuladen'):
        stopped = None
        if step.startswith('SW'):
            stopped = stop_worker(ctx, pg, sw)
        open_page(pg, page_for(src))
        i = len(S.LOG)
        tap(pg)
        time.sleep(4)
        close(pg)
        counts.append(len(ext(i, path='/videos/t5.mp4')))
        if stopped is not None:
            report('B-4 SW gestoppt', stopped=stopped)
    report('B-4 T5', attempts=counts)
    check('B-4 T5: angemeldete Versuche 1 → 0 → 0 über einen echten Neustart des Service Workers', counts == [1, 0, 0] and stopped, dict(attempts=counts, stopped=stopped))

    # ================= Schutzregeln danach =================
    time.sleep(1)
    rules = sw.evaluate('() => chrome.declarativeNetRequest.getSessionRules()') if sw else []
    temp = [r['id'] for r in rules if 1000 <= r['id'] <= 900000]
    strip = [r for r in rules if r['id'] == 80]
    check('Danach keine hängenden Ausnahmen (keine temporären Regeln, Regel 80 ohne Ausnahme-Domains)',
          not temp and strip and not strip[0]['condition'].get('excludedRequestDomains'), dict(temp=temp))


S.start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1',
                                           '--ignore-certificate-errors', '--no-proxy-server'])
        try:
            run(ctx, sw)
        finally:
            ctx.close()
finally:
    S.stop()
    shutdown()
done()
raise SystemExit(exit_code())
