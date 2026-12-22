"""Wiederholung nur des eingebetteten B-2-Falls aus test_p0a_auth_nogo_ext.py (Ausschnitt, Testbau)."""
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

    def framed(label, top_url, media_path):
        pg.goto(top_url)
        try:
            pg.wait_for_function('() => !!%s' % q(OPEN), timeout=20000)
        except Exception as e:
            print('URSACHE', type(e).__name__, str(e)[:170].replace(chr(10), ' '))
            try:
                pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return !!(h && h.shadowRoot && %s); }' % q(OPEN), timeout=20000); print('NACHGEWARTET: Knopf da')
            except Exception as e2: print('NACHGEWARTET: fehlt', str(e2)[:80])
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

    # Positive Kontrolle: Hauptfenster derselben Site – angemeldete Probe weiterhin möglich
    open_page(pg, page_for(CA + 'videos/t3top.mp4?auth=lax'))
    i = len(S.LOG)
    tap(pg)
    ok = decoded(pg, 15)
    close(pg)
    e = ext(i, path='/videos/t3top.mp4')
    check('B-2 positiv: Hauptfenster derselben Site – eine angemeldete Probe, dekodiert', ok and len(e) == 1 and e[0]['cookies'], dict(decoded=ok, ext=S.cls(e)))
    import os
    for k in range(int(os.environ.get("N", "6"))):
        t0 = time.time()
        r = framed('Wdh %d' % k, top(BTOP, page_for(CA + 'videos/t3anon.mp4')), '/videos/t3anon.mp4')
        check('Wdh %d: Knopf im Hauptfenster, eingebettetes Video dekodiert ohne Sitzung' % k, bool(r) and r[0] and not r[1], round(time.time() - t0, 1))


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
