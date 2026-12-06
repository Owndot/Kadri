"""DNR-Regel 80 (Cookie-Entfernung für Kadris eigene Anfragen) rund um die angemeldete Typprobe – echte Erweiterung.

Echter Service Worker, echte Server (tests/auth_probe_servers.py), Hostabbildung wie in test_p0a_auth_nogo_ext.py.
Die Typprobe hält der Server in der Kopfphase fest (ext=delay); die Sitzungsregeln werden aus einer Erweiterungsseite
gelesen (chrome.declarativeNetRequest.getSessionRules), damit sie auch bei gestopptem Service Worker sichtbar sind.
Gemessen und geprüft:
  - während der Kopfphase: Regel 80 nimmt genau die Site aus (erwartet, Voraussetzung)
  - Tab während der Kopfphase geschlossen: Ausnahme danach entfernt
  - Service Worker während der Kopfphase hart gestoppt (CDP): Zustand im gestoppten Zustand nur protokolliert;
    nach dem Neustart ist die Ausnahme entfernt, bevor ein weiterer Kadri-Abruf stattfindet; ein danach gestellter
    Kadri-Abruf an eine andere Site trägt keine Cookies
Nicht prüfbar hier: Browserabsturz, natürliche Leerlaufbeendigung (unter CDP bleibt der SW wach), Inkognito."""
import json, time, urllib.parse

import auth_probe_servers as S
from common import R, check, done, exit_code, launch, results, shutdown, sync_playwright, real_tap

A = 'http://www.kadri-a.test:8791/'
CA = 'http://cdn.kadri-a.test:8791/'
B = 'http://www.kadri-b.test:8791/'
CB = 'http://cdn.kadri-b.test:8791/'
OPEN = "button[aria-label='Im Videoplayer öffnen']"


def q(sel):
    return '%s.querySelector("%s")' % (R, sel.replace('"', '\\"'))


def page_for(src, base=A):
    return base + 'page?src=' + urllib.parse.quote(src, safe='')


def open_and_tap(pg, url):
    pg.goto(url)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
    pg.wait_for_function('() => !!%s' % q(OPEN), timeout=15000)
    # H1 P3-1: echter Tipp (Maus über CDP, isTrusted) statt HTMLElement.click() – nur echte Eingabe gibt die angemeldete
    # Typprobe frei. Erreicht er den Knopf nicht, bricht der Prüfer ab (unvollständig, kein PASS).
    if not real_tap(pg):
        raise RuntimeError('H1: echter Tipp erreicht Kadris Knopf nicht')


def rules(ext_page):
    r = ext_page.evaluate('() => chrome.declarativeNetRequest.getSessionRules()')
    strip = [x for x in r if x['id'] == 80]
    return {'excluded': (strip[0]['condition'].get('excludedRequestDomains') or []) if strip else None,
            'temp': [x['id'] for x in r if 1000 <= x['id'] <= 900000]}


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def sw_versions(ctx, pg):
    cdp = ctx.new_cdp_session(pg)
    versions = []
    cdp.on('ServiceWorker.workerVersionUpdated', lambda e: versions.extend(e.get('versions', [])))
    cdp.send('ServiceWorker.enable')
    return cdp, versions


def run(ctx, sw):
    ext_id = sw.url.split('/')[2]
    xp = ctx.new_page()
    xp.goto('chrome-extension://%s/options.html' % ext_id)
    ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                     {'name': 'bsess', 'value': '1', 'domain': '.kadri-b.test', 'path': '/'}])

    # ---------- Tab während der Kopfphase geschlossen ----------
    pg = ctx.new_page()
    open_and_tap(pg, page_for(CA + 'videos/dnr1.mp4?auth=lax&ext=delay&ms=6000'))
    time.sleep(1.5)
    during = rules(xp)
    pg.close()
    time.sleep(1.5)
    after = rules(xp)
    report('Tab geschlossen', during=during, after=after)
    check('Tab in der Kopfphase geschlossen: Ausnahme stand nur während der Kopfphase (kadri-a.test) und ist danach entfernt',
          during['excluded'] == ['kadri-a.test'] and after['excluded'] == [] and not after['temp'], dict(during=during, after=after))

    # ---------- Service Worker in der Kopfphase hart gestoppt ----------
    pg = ctx.new_page()
    cdp, versions = sw_versions(ctx, pg)
    open_and_tap(pg, page_for(CA + 'videos/dnr2.mp4?auth=lax&ext=delay&ms=8000'))
    time.sleep(1.5)
    during = rules(xp)
    c = [v for v in versions if v.get('scriptURL') == sw.url and v.get('status') == 'activated']
    stopped = False
    if c:
        cdp.send('ServiceWorker.stopWorker', {'versionId': c[-1]['versionId']})
        for _ in range(100):
            if any(v.get('scriptURL') == sw.url and v.get('runningStatus') == 'stopped' for v in versions):
                stopped = True
                break
            pg.wait_for_timeout(50)
    time.sleep(2)
    while_stopped = rules(xp)
    # Re-Audit MA5: Neustart des Service Workers OHNE weiteren Kadri-Abruf (harmlose Nachricht der Erweiterungsseite weckt
    # ihn). Danach muss der Start-netGuard die Ausnahme selbst entfernt haben – gemessen am Regelzustand, bevor irgendein
    # neuer Abruf (dessen finally die Regel ebenfalls zurücksetzen würde) stattfindet.
    i0 = len(S.LOG)
    try:
        xp.evaluate('() => new Promise((r) => { try { chrome.runtime.sendMessage({ t: "p0b-wake" }, () => { void chrome.runtime.lastError; r(); }); } catch (e) { r(); } setTimeout(r, 1500); })')
    except Exception:
        pass
    time.sleep(1.5)
    woke = rules(xp)
    quiet = not [e for e in S.LOG[i0:] if e['origin'] == 'ext']
    report('SW-Neustart ohne Abruf', afterWake=woke, noKadriRequest=quiet)
    check('MA5: nach dem Neustart des Service Workers (ohne weiteren Kadri-Abruf) ist die Ausnahme der Kopfphase entfernt',
          stopped and during['excluded'] == ['kadri-a.test'] and quiet and woke['excluded'] == [] and not woke['temp'],
          dict(stopped=stopped, during=during, afterWake=woke, quiet=quiet))
    # Neustart des SW durch einen neuen Kadri-Ablauf, der eine liegengebliebene Ausnahme für kadri-a.test nutzen KÖNNTE:
    # Seite von Site B, Video auf cdn.kadri-b.test, das auf cdn.kadri-a.test weiterleitet. Kadris angemeldeter
    # 2-Byte-Abruf (player-resolve, gleiche Site B) folgt der Weiterleitung; dort muss Regel 80 die A-Cookies entfernen.
    i = len(S.LOG)
    open_and_tap(pg, page_for(CB + 'r/dnr3?to=' + urllib.parse.quote(CA + 'videos/dnr3.mp4', safe=''), base=B))
    time.sleep(5)
    restarted = rules(xp)
    kadri_to_a = [e for e in S.LOG[i:] if e['host'] == 'cdn.kadri-a.test' and e['range'] == 'bytes=0-1']
    report('SW-Stopp', stopped=stopped, during=during, whileStopped=while_stopped, afterRestart=restarted, kadriToA=S.cls(kadri_to_a))
    check('SW in der Kopfphase hart gestoppt: Voraussetzung erfüllt (Ausnahme stand, Stopp bestätigt)', stopped and during['excluded'] == ['kadri-a.test'],
          dict(stopped=stopped, during=during))
    check('Nach dem Neustart: Ausnahme entfernt, keine temporären Regeln', restarted['excluded'] == [] and not restarted['temp'], dict(afterRestart=restarted))
    if kadri_to_a:
        check('Nach dem Neustart: Kadris weitergeleiteter Abruf von Site B erreicht kadri-a.test ohne deren Cookies',
              all(not e['cookies'] for e in kadri_to_a), dict(kadriToA=S.cls(kadri_to_a)))
    else:
        report('SW-Stopp Folgeabruf', reached=False)   # (kein weitergeleiteter Kadri-Abruf entstanden: nur protokolliert)
    pg.close()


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
