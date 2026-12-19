"""P0-B NO-GO §9 M9: Lebensdauer der DNR-Ausnahme (Regel 80) und des headerGate bei verzögerter Antwort – Messung.

Echte Erweiterung (Test-Bau), echter Service Worker, echte Server (tests/auth_probe_servers.py), Auslöser ist der
bestehende angemeldete Typprobe-Weg (Tipp auf „Im Videoplayer öffnen“, gleiche Site → Sitzung geht mit). KEIN neuer
Abrufweg, keine Instrumentierung des Hintergrunds: der Hintergrundcode bleibt unverändert. Gelesen wird nur
  - der Regelzustand (chrome.declarativeNetRequest.getSessionRules) aus einer Erweiterungsseite alle 20 ms
    (Zeitstempel Date.now(), dieselbe Systemuhr wie der Server),
  - das Serverprotokoll: Ankunft der Anfrage (t) und Sendezeitpunkt des Kopfes (th).
Das headerGate selbst ist nicht direkt sichtbar; seine Freigabe wird an der Ankunft einer konkurrierenden, zweiten
angemeldeten Probe (andere Site) gemessen.

Fälle:
  A  Kopf verzögert (ext=delay, 4 s) + konkurrierende Probe von Site B während der Kopfphase
  B  Kopf sofort, Körper verzögert (ext=slowbody, 4 s): Ausnahme endet mit dem Kopf, nicht mit dem Körper
  C  Abbruch: Tab während der Kopfphase geschlossen
  D  Zeitlimit: Kopf erst nach 13 s (> Probenzeitlimit 10 s) + konkurrierende Probe während der Wartezeit
  E  Worker-Stopp während der Kopfphase (CDP), danach Wecken ohne Kadri-Abruf
  F  Körper verzögert (5 s) + konkurrierende Probe während des Body-Reads (Gate-Belegung im Body-Read)
  G  Abbruch (Tab geschlossen) während des Body-Reads + danach konkurrierende Probe
  H  Worker-Stopp während des Body-Reads, danach Wecken ohne Kadri-Abruf
Ausgabe je Fall: MEAS-Zeile mit allen Zeitpunkten (ms relativ zur Ankunft der Anfrage) und Prüfungen der Obergrenzen.
"""
import json, sys, time, urllib.parse

import auth_probe_servers as S
from common import R, check, done, exit_code, launch, shutdown, sync_playwright, real_tap

A = 'http://www.kadri-a.test:8791/'
CA = 'http://cdn.kadri-a.test:8791/'
B = 'http://www.kadri-b.test:8791/'
CB = 'http://cdn.kadri-b.test:8791/'
OPEN = "button[aria-label='Im Videoplayer öffnen']"
SLACK = 600   # ms: Obergrenze zwischen Ereignis (Kopf, Abbruch) und sichtbarer Entfernung der Ausnahme (Abfrage alle 20 ms)


def q(sel):
    return '%s.querySelector("%s")' % (R, sel.replace('"', '\\"'))


def page_for(src, base=A):
    return base + 'page?src=' + urllib.parse.quote(src, safe='')


def open_and_tap(pg, url):
    pg.goto(url)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
    pg.wait_for_function('() => !!%s' % q(OPEN), timeout=15000)
    if sys.argv[1:] == ['--diagnostic-bridge']:
        # Separater Infrastrukturtest, KEIN UI-Nachweis für die alte Typprobe.
        # Der synthetische Aufrufer nutzt den regulären Diagnosezweck.
        # Gleiche Range nur zur Auswahl der Antwort im lokalen Testserver.
        src = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)['src'][0]
        pg.evaluate('''url => window.postMessage({kadriTestXhr: {
          id: 'm9', url, method: 'GET', headers: { Range: 'bytes=0-4095' },
          kadriPurpose: 'diagnose', anonymous: false, timeout: 10000
        }}, '*')''', src)
        return
    # H1 P3-1: echter Tipp (Maus über CDP, isTrusted) statt HTMLElement.click() – nur echte Eingabe gibt die angemeldete
    # Typprobe frei. Erreicht er den Knopf nicht, bricht der Prüfer ab (unvollständig, kein PASS).
    if not real_tap(pg):
        raise RuntimeError('H1: echter Tipp erreicht Kadris Knopf nicht')


POLL_START = '''() => { window.__tl = []; clearInterval(window.__poll);
  window.__poll = setInterval(async () => { try { const r = await chrome.declarativeNetRequest.getSessionRules();
    const s = r.find((x) => x.id === 80);
    window.__tl.push([Date.now(), s ? (s.condition.excludedRequestDomains || []).join(',') : '(keine Regel 80)', r.filter((x) => x.id >= 1000 && x.id <= 900000).length]);
  } catch (e) { window.__tl.push([Date.now(), 'fehler', 0]); } }, 20); }'''


def poll_start(xp):
    xp.evaluate(POLL_START)


def poll_take(xp):
    return xp.evaluate('() => { const t = window.__tl || []; window.__tl = []; return t; }')


def spans(tl, dom):
    """Intervalle [erstes Sehen, erstes Nicht-mehr-Sehen) der Ausnahme dom in der Zeitleiste."""
    out, on = [], None
    for t, ex, _ in tl:
        has = dom in ex.split(',')
        if has and on is None:
            on = t
        elif not has and on is not None:
            out.append([on, t])
            on = None
    if on is not None:
        out.append([on, None])
    return out


def probe(path, since):
    """Serverprotokoll der Typprobe (Erweiterung, Range bytes=0-4095) auf path ab Index since."""
    xs = [e for e in S.LOG[since:] if e['origin'] == 'ext' and e['path'] == path]
    return xs[0] if xs else None


def ext_reqs(since, host_end):
    # Kadri-Abrufe des Hintergrunds: Typprobe (Klasse ext) und der 2-Byte-Abruf player-resolve (Range bytes=0-1, ohne Origin;
    # das Serverprotokoll klassifiziert ihn als none). Seiten- und Elementabrufe haben andere Range-Köpfe.
    return [e for e in S.LOG[since:] if (e['origin'] == 'ext' or (e['range'] == 'bytes=0-1' and e['origin'] == 'none'))
            and e['host'].endswith(host_end)]


def uncovered(tl, dom, since, host_end):
    """Abfragezeitpunkte, an denen die Ausnahme dom stand, ohne dass ein angemeldeter Kadri-Abruf an diese Site in seiner
    Kopfphase war: Fenster [Ankunft − 300 ms (Regel wird vor dem Abruf gesetzt), Kopf + SLACK]; ohne Kopf bis Ankunft + 10,6 s
    (Probenzeitlimit)."""
    rs = [e for e in ext_reqs(since, host_end) if e['cookies']]
    out = []
    for t, ex, _ in tl:
        if dom not in ex.split(','):
            continue
        if not any(e['t'] * 1000 - 300 <= t <= (e['th'] * 1000 + SLACK if e.get('th') else e['t'] * 1000 + 10000 + SLACK) for e in rs):
            out.append(t)
    return out


def req_view(since, host_end, t0):
    return [[e['path'], e['range'], rel(e['t'] * 1000, t0), rel(e.get('th') and e['th'] * 1000, t0), e['cookies']] for e in ext_reqs(since, host_end)]


def rel(x, base):
    return None if x is None or base is None else round(x - base)


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def sw_versions(ctx, pg):
    cdp = ctx.new_cdp_session(pg)
    versions = []
    cdp.on('ServiceWorker.workerVersionUpdated', lambda e: versions.extend(e.get('versions', [])))
    cdp.send('ServiceWorker.enable')
    return cdp, versions


def case_a(ctx, xp):
    """Kopf verzögert + konkurrierende Probe."""
    i0 = len(S.LOG)
    poll_start(xp)
    pa = ctx.new_page()
    open_and_tap(pa, page_for(CA + 'videos/m9a.mp4?auth=lax&ext=delay&ms=4000'))
    time.sleep(1.0)
    pb = ctx.new_page()
    tb_tap = time.time() * 1000
    open_and_tap(pb, page_for(CB + 'videos/m9b.mp4?auth=bsess&ext=delay&ms=500', base=B))
    time.sleep(6.5)
    tl = poll_take(xp)
    ra, rb = probe('/videos/m9a.mp4', i0), probe('/videos/m9b.mp4', i0)
    sa, sb = spans(tl, 'kadri-a.test'), spans(tl, 'kadri-b.test')
    both = [t for t, ex, _ in tl if 'kadri-a.test' in ex.split(',') and 'kadri-b.test' in ex.split(',')]
    t0 = ra['t'] * 1000 if ra else None
    m = dict(arrivalA=0 if ra else None, headA=rel(ra and ra.get('th', 0) * 1000, t0), exclA=[[rel(a, t0), rel(b, t0)] for a, b in sa],
             tapB=rel(tb_tap, t0), arrivalB=rel(rb and rb['t'] * 1000, t0), headB=rel(rb and rb.get('th', 0) * 1000, t0),
             exclB=[[rel(a, t0), rel(b, t0)] for a, b in sb], bothAtOnce=len(both), samples=len(tl),
             cookiesA=ra and ra['cookies'], cookiesB=rb and rb['cookies'],
             reqsA=req_view(i0, 'kadri-a.test', t0), reqsB=req_view(i0, 'kadri-b.test', t0))
    report('A Kopf verzögert + konkurrierend', **m)
    ok_pre = bool(ra and rb and ra.get('th') and rb.get('th') and len(sa) >= 1 and len(sb) >= 1 and ra['cookies'] == ['lax'] and rb['cookies'] == ['bsess'])
    check('A Voraussetzung: beide angemeldeten Proben erreicht, Ausnahmen für kadri-a.test und kadri-b.test gesehen', ok_pre, m)
    check('A jede gesehene Ausnahme liegt in der Kopfphase eines angemeldeten Kadri-Abrufs an diese Site',
          ok_pre and not uncovered(tl, 'kadri-a.test', i0, 'kadri-a.test') and not uncovered(tl, 'kadri-b.test', i0, 'kadri-b.test'), m)
    if ok_pre:
        check('A Ausnahme A steht ab spätestens der Ankunft und endet höchstens %d ms nach dem Kopf (nicht später)' % SLACK,
              sa[0][0] <= ra['t'] * 1000 + 50 and sa[0][1] is not None and ra['th'] * 1000 <= sa[0][1] + 25 <= ra['th'] * 1000 + SLACK + 25, m)
        check('A headerGate: konkurrierende Probe B (getippt in der Kopfphase von A) erreicht den Server erst nach dem Kopf von A',
              tb_tap < ra['th'] * 1000 and rb['t'] >= ra['th'] - 0.005, m)
        check('A Gate-Freigabe: B startet höchstens %d ms nach der Entfernung der Ausnahme A' % (SLACK + 400),
              rb['t'] * 1000 - sa[0][1] <= SLACK + 400, m)
        check('A nie zwei Ausnahmen gleichzeitig; Ausnahme B (Probe) erst nach Ende von A und höchstens %d ms nach dem Kopf von B beendet' % SLACK,
              not both and sb[0][0] >= sa[0][1] and sb[0][1] is not None and sb[0][1] <= rb['th'] * 1000 + SLACK, m)
    pa.close()
    pb.close()


def case_b(ctx, xp):
    """Kopf sofort, Körper verzögert."""
    i0 = len(S.LOG)
    poll_start(xp)
    pg = ctx.new_page()
    open_and_tap(pg, page_for(CA + 'videos/m9c.mp4?auth=lax&ext=slowbody&ms=4000'))
    time.sleep(5.5)
    tl = poll_take(xp)
    r = probe('/videos/m9c.mp4', i0)
    sa = spans(tl, 'kadri-a.test')
    t0 = r['t'] * 1000 if r else None
    m = dict(head=rel(r and r.get('th', 0) * 1000, t0), bodyAfter=4000, excl=[[rel(a, t0), rel(b, t0)] for a, b in sa], sent=r and r['sent'],
             reqs=req_view(i0, 'kadri-a.test', t0))
    report('B Körper verzögert', **m)
    ok_pre = bool(r and r.get('th') and r['cookies'] == ['lax'])
    check('B Voraussetzung: angemeldete Probe erreicht, Kopf gesendet', ok_pre, m)
    if ok_pre:
        # Ausnahme kann so kurz sein, dass die 20-ms-Abfrage sie nicht sieht – dann ist sie sicher nicht über den Körper gelaufen
        # Ausnahme der Probe = Spanne, die vor Kopf + SLACK beginnt (spätere Spannen gehören zu Folgeabrufen, s. u.)
        own = [x for x in sa if x[0] <= r['th'] * 1000 + SLACK]
        m['probeExclSeen'] = bool(own)
        check('B Ausnahme der Probe endet mit dem Kopf (≤ %d ms danach), nicht mit dem verzögerten Körper' % SLACK,
              all(x[1] is not None and x[1] <= r['th'] * 1000 + SLACK for x in own), m)
        check('B jede gesehene Ausnahme liegt in der Kopfphase eines angemeldeten Kadri-Abrufs (spätere = Folgeabruf mit eigenem Kopf)',
              not uncovered(tl, 'kadri-a.test', i0, 'kadri-a.test'), m)
        check('B nach dem Kopf keine Ausnahme mehr während der Körperverzögerung',
              all('kadri-a.test' not in ex.split(',') for t, ex, _ in tl if r['th'] * 1000 + SLACK < t < r['th'] * 1000 + 3900), m)
    pg.close()


def case_c(ctx, xp):
    """Abbruch durch Schließen des Tabs in der Kopfphase."""
    i0 = len(S.LOG)
    poll_start(xp)
    pg = ctx.new_page()
    open_and_tap(pg, page_for(CA + 'videos/m9d.mp4?auth=lax&ext=delay&ms=6000'))
    time.sleep(1.5)
    tc = time.time() * 1000
    pg.close()
    time.sleep(2.0)
    tl = poll_take(xp)
    r = probe('/videos/m9d.mp4', i0)
    sa = spans(tl, 'kadri-a.test')
    t0 = r['t'] * 1000 if r else None
    m = dict(close=rel(tc, t0), excl=[[rel(a, t0), rel(b, t0)] for a, b in sa], reqs=req_view(i0, 'kadri-a.test', t0))
    report('C Abbruch (Tab geschlossen)', **m)
    ok_pre = bool(r and len(sa) >= 1 and sa[0][0] < tc)
    check('C Voraussetzung: Ausnahme stand vor dem Schließen', ok_pre, m)
    if ok_pre:
        check('C Ausnahme höchstens %d ms nach dem Schließen entfernt (nicht erst nach der Kopfverzögerung)' % (SLACK + 400),
              sa[0][1] is not None and sa[0][1] - tc <= SLACK + 400 and len(sa) == 1, m)


def case_d(ctx, xp):
    """Zeitlimit: Kopf erst nach 13 s; konkurrierende Probe in der Wartezeit."""
    i0 = len(S.LOG)
    poll_start(xp)
    pa = ctx.new_page()
    open_and_tap(pa, page_for(CA + 'videos/m9e.mp4?auth=lax&ext=delay&ms=13000'))
    time.sleep(2.5)
    pb = ctx.new_page()
    tb_tap = time.time() * 1000
    open_and_tap(pb, page_for(CB + 'videos/m9f.mp4?auth=bsess&ext=delay&ms=300', base=B))
    time.sleep(12.5)
    tl = poll_take(xp)
    ra, rb = probe('/videos/m9e.mp4', i0), probe('/videos/m9f.mp4', i0)
    sa, sb = spans(tl, 'kadri-a.test'), spans(tl, 'kadri-b.test')
    t0 = ra['t'] * 1000 if ra else None
    m = dict(excl=[[rel(a, t0), rel(b, t0)] for a, b in sa], headA=rel(ra and ra.get('th') and ra['th'] * 1000, t0),
             tapB=rel(tb_tap, t0), arrivalB=rel(rb and rb['t'] * 1000, t0), exclB=[[rel(a, t0), rel(b, t0)] for a, b in sb],
             reqsA=req_view(i0, 'kadri-a.test', t0), reqsB=req_view(i0, 'kadri-b.test', t0))
    report('D Zeitlimit + konkurrierend', **m)
    ok_pre = bool(ra and len(sa) >= 1 and sa[0][1] is not None)
    check('D Voraussetzung: Ausnahme der hängenden Probe stand und endete', ok_pre, m)
    check('D jede gesehene Ausnahme liegt in der Kopfphase eines angemeldeten Kadri-Abrufs an diese Site',
          ok_pre and not uncovered(tl, 'kadri-a.test', i0, 'kadri-a.test') and not uncovered(tl, 'kadri-b.test', i0, 'kadri-b.test'), m)
    if ok_pre:
        check('D Ausnahme endet am Probenzeitlimit (≤ 10 s + %d ms nach Ankunft), vor dem verspäteten Kopf' % SLACK,
              sa[0][1] - ra['t'] * 1000 <= 10000 + SLACK and (not ra.get('th') or sa[0][1] <= ra['th'] * 1000), m)
        if rb:
            check('D Gate-Freigabe nach Zeitlimit: konkurrierende Probe startet erst nach dem Ende der Ausnahme A (≤ %d ms danach)' % (SLACK + 400),
                  rb['t'] * 1000 >= sa[0][1] - 50 and rb['t'] * 1000 - sa[0][1] <= SLACK + 400, m)
        else:
            # B wartete in der Warteschlange und lief selbst ins Probenzeitlimit (das Zeitlimit zählt ab Annahme, nicht ab Gate)
            check('D konkurrierende Probe: kein Abruf vor dem Ende der Ausnahme A (sie lief in der Warteschlange ab)',
                  not [e for e in S.LOG[i0:] if e['origin'] == 'ext' and e['host'] == 'cdn.kadri-b.test' and e['t'] * 1000 < sa[0][1] - 50], m)
    pa.close()
    pb.close()


def case_e(ctx, xp, sw):
    """Worker-Stopp in der Kopfphase, danach Wecken ohne Kadri-Abruf."""
    i0 = len(S.LOG)
    poll_start(xp)
    pg = ctx.new_page()
    cdp, versions = sw_versions(ctx, pg)
    open_and_tap(pg, page_for(CA + 'videos/m9g.mp4?auth=lax&ext=delay&ms=8000'))
    time.sleep(1.5)
    c = [v for v in versions if v.get('scriptURL') == sw.url and v.get('status') == 'activated']
    stopped, tstop = False, None
    if c:
        tstop = time.time() * 1000
        cdp.send('ServiceWorker.stopWorker', {'versionId': c[-1]['versionId']})
        for _ in range(100):
            if any(v.get('scriptURL') == sw.url and v.get('runningStatus') == 'stopped' for v in versions):
                stopped = True
                break
            pg.wait_for_timeout(50)
    time.sleep(3.0)
    i1 = len(S.LOG)
    twake = time.time() * 1000
    try:
        xp.evaluate('() => new Promise((r) => { try { chrome.runtime.sendMessage({ t: "p0b-wake" }, () => { void chrome.runtime.lastError; r(); }); } catch (e) { r(); } setTimeout(r, 1500); })')
    except Exception:
        pass
    time.sleep(1.5)
    tl = poll_take(xp)
    r = probe('/videos/m9g.mp4', i0)
    sa = spans(tl, 'kadri-a.test')
    quiet = not [e for e in S.LOG[i1:] if e['origin'] == 'ext']
    t0 = r['t'] * 1000 if r else None
    m = dict(stopped=stopped, stop=rel(tstop, t0), wake=rel(twake, t0), excl=[[rel(a, t0), rel(b, t0)] for a, b in sa], quiet=quiet,
             reqs=req_view(i0, 'kadri-a.test', t0))
    report('E Worker-Stopp', **m)
    ok_pre = bool(r and stopped and len(sa) >= 1)
    check('E Voraussetzung: Ausnahme stand, Stopp bestätigt', ok_pre, m)
    if ok_pre:
        # Im gestoppten Zustand kann niemand die Sitzungsregel entfernen (bekannt aus P0-A, dort nur protokolliert);
        # gemessen wird, dass sie mit dem nächsten Start des Hintergrunds – ohne weiteren Kadri-Abruf – verschwindet
        end = sa[0][1]
        check('E Ausnahme endet spätestens %d ms nach dem Wecken (Start-netGuard), ohne weiteren Kadri-Abruf' % (SLACK + 1000),
              quiet and end is not None and end - twake <= SLACK + 1000 and len(sa) == 1, m)
    pg.close()


def wait_rec(path, since, timeout=15):
    """Serverprotokoll der Typprobe auf path abwarten, bis ihr Kopf gesendet ist (th)."""
    t_end = time.time() + timeout
    while time.time() < t_end:
        r = probe(path, since)
        if r and r.get('th'):
            return r
        time.sleep(0.02)
    return probe(path, since)


def case_f(ctx, xp):
    """Körper verzögert (5 s) + konkurrierende Probe während des Body-Reads: das Gate ist ab dem Kopf frei."""
    i0 = len(S.LOG)
    poll_start(xp)
    pa = ctx.new_page()
    open_and_tap(pa, page_for(CA + 'videos/m9h.mp4?auth=lax&ext=slowbody&ms=5000'))
    ra = wait_rec('/videos/m9h.mp4', i0)
    pb = ctx.new_page()
    open_and_tap(pb, page_for(CB + 'videos/m9i.mp4?auth=bsess&ext=delay&ms=300', base=B))
    tb_click = time.time() * 1000
    time.sleep(6.0)
    tl = poll_take(xp)
    rb = probe('/videos/m9i.mp4', i0)
    t0 = ra['t'] * 1000 if ra else None
    body_end = ra['th'] * 1000 + 5000 if ra and ra.get('th') else None
    m = dict(headA=rel(ra and ra.get('th') and ra['th'] * 1000, t0), bodyEndA=rel(body_end, t0), clickB=rel(tb_click, t0),
             arrivalB=rel(rb and rb['t'] * 1000, t0), exclA=[[rel(a, t0), rel(b, t0)] for a, b in spans(tl, 'kadri-a.test')],
             exclB=[[rel(a, t0), rel(b, t0)] for a, b in spans(tl, 'kadri-b.test')],
             reqsA=req_view(i0, 'kadri-a.test', t0), reqsB=req_view(i0, 'kadri-b.test', t0))
    report('F Körper verzögert + konkurrierend', **m)
    ok_pre = bool(ra and ra.get('th') and rb and tb_click < body_end - 1500)
    check('F Voraussetzung: angemeldete Probe A im Body-Read (Kopf gesendet), konkurrierende Probe B während des Body-Reads getippt', ok_pre, m)
    if ok_pre:
        check('F Gate während des Body-Reads frei: konkurrierende Probe B erreicht den Server vor dem Ende des verzögerten Körpers von A',
              rb['t'] * 1000 < body_end - 500, m)
        check('F jede gesehene Ausnahme liegt in der Kopfphase eines angemeldeten Kadri-Abrufs (keine Ausnahme über den Body-Read von A)',
              not uncovered(tl, 'kadri-a.test', i0, 'kadri-a.test') and not uncovered(tl, 'kadri-b.test', i0, 'kadri-b.test'), m)
    pa.close()
    pb.close()


def case_g(ctx, xp):
    """Abbruch (Tab geschlossen) während des Body-Reads; danach konkurrierende Probe."""
    i0 = len(S.LOG)
    poll_start(xp)
    pa = ctx.new_page()
    open_and_tap(pa, page_for(CA + 'videos/m9j.mp4?auth=lax&ext=slowbody&ms=6000'))
    ra = wait_rec('/videos/m9j.mp4', i0)
    time.sleep(1.0)
    tc = time.time() * 1000
    pa.close()
    pb = ctx.new_page()
    open_and_tap(pb, page_for(CB + 'videos/m9k.mp4?auth=bsess&ext=delay&ms=300', base=B))
    tb_click = time.time() * 1000
    time.sleep(2.5)
    tl = poll_take(xp)
    rb = probe('/videos/m9k.mp4', i0)
    t0 = ra['t'] * 1000 if ra else None
    m = dict(headA=rel(ra and ra.get('th') and ra['th'] * 1000, t0), close=rel(tc, t0), clickB=rel(tb_click, t0), arrivalB=rel(rb and rb['t'] * 1000, t0),
             exclA=[[rel(a, t0), rel(b, t0)] for a, b in spans(tl, 'kadri-a.test')], reqsA=req_view(i0, 'kadri-a.test', t0), reqsB=req_view(i0, 'kadri-b.test', t0))
    report('G Abbruch im Body-Read', **m)
    ok_pre = bool(ra and ra.get('th') and tc > ra['th'] * 1000 + 500 and tc < ra['th'] * 1000 + 6000 and rb)
    check('G Voraussetzung: Tab während des Body-Reads geschlossen, danach konkurrierende Probe gestellt', ok_pre, m)
    if ok_pre:
        check('G keine Ausnahme kadri-a.test nach dem Kopf (auch nicht nach dem Abbruch)',
              all('kadri-a.test' not in ex.split(',') for t, ex, _ in tl if t > ra['th'] * 1000 + SLACK), m)
        check('G Gate frei nach dem Abbruch: konkurrierende Probe B höchstens 1500 ms nach dem Tipp am Server und vor dem Körperende von A',
              rb['t'] * 1000 - tb_click <= 1500 and rb['t'] * 1000 < ra['th'] * 1000 + 6000, m)
    pb.close()


def case_h(ctx, xp, sw):
    """Worker-Stopp während des Body-Reads, danach Wecken ohne Kadri-Abruf."""
    i0 = len(S.LOG)
    poll_start(xp)
    pg = ctx.new_page()
    cdp, versions = sw_versions(ctx, pg)
    open_and_tap(pg, page_for(CA + 'videos/m9l.mp4?auth=lax&ext=slowbody&ms=8000'))
    r = wait_rec('/videos/m9l.mp4', i0)
    time.sleep(1.0)
    c = [v for v in versions if v.get('scriptURL') == sw.url and v.get('status') == 'activated']
    stopped, tstop = False, None
    if c:
        tstop = time.time() * 1000
        cdp.send('ServiceWorker.stopWorker', {'versionId': c[-1]['versionId']})
        for _ in range(100):
            if any(v.get('scriptURL') == sw.url and v.get('runningStatus') == 'stopped' for v in versions):
                stopped = True
                break
            pg.wait_for_timeout(50)
    time.sleep(2.0)
    i1 = len(S.LOG)
    twake = time.time() * 1000
    try:
        xp.evaluate('() => new Promise((r) => { try { chrome.runtime.sendMessage({ t: "p0b-wake" }, () => { void chrome.runtime.lastError; r(); }); } catch (e) { r(); } setTimeout(r, 1500); })')
    except Exception:
        pass
    time.sleep(1.5)
    tl = poll_take(xp)
    last = tl[-1] if tl else None
    quiet = not [e for e in S.LOG[i1:] if e['origin'] == 'ext' or e['range'] == 'bytes=0-1']
    t0 = r['t'] * 1000 if r else None
    m = dict(head=rel(r and r.get('th') and r['th'] * 1000, t0), stopped=stopped, stop=rel(tstop, t0), wake=rel(twake, t0),
             excl=[[rel(a, t0), rel(b, t0)] for a, b in spans(tl, 'kadri-a.test')], quiet=quiet, last=last and [rel(last[0], t0), last[1], last[2]],
             reqs=req_view(i0, 'kadri-a.test', t0))
    report('H Worker-Stopp im Body-Read', **m)
    ok_pre = bool(r and r.get('th') and stopped and tstop > r['th'] * 1000 + 500)
    check('H Voraussetzung: Worker während des Body-Reads gestoppt (nach dem Kopf), Stopp bestätigt', ok_pre, m)
    if ok_pre:
        check('H keine Ausnahme nach dem Kopf – weder im Body-Read noch im gestoppten Zustand noch nach dem Wecken',
              all('kadri-a.test' not in ex.split(',') for t, ex, _ in tl if t > r['th'] * 1000 + SLACK), m)
        check('H nach dem Wecken: Regel 80 ohne Ausnahme, keine temporären Regeln, kein weiterer Kadri-Abruf',
              quiet and last is not None and last[1] == '' and last[2] == 0, m)
    pg.close()


def run(ctx, sw):
    ext_id = sw.url.split('/')[2]
    xp = ctx.new_page()
    xp.goto('chrome-extension://%s/options.html' % ext_id)
    ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                     {'name': 'bsess', 'value': '1', 'domain': '.kadri-b.test', 'path': '/'}])
    case_a(ctx, xp)
    case_b(ctx, xp)
    case_c(ctx, xp)
    case_d(ctx, xp)
    case_e(ctx, xp, sw)
    case_f(ctx, xp)
    case_g(ctx, xp)
    case_h(ctx, xp, sw)
    xp.evaluate('() => clearInterval(window.__poll)')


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
