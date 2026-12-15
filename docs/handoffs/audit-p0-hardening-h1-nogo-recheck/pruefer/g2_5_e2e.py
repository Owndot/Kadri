"""Gegenproben 2–5 (echter Chromium, Testbrücke; background.js = Produktfassung). Deterministische Server-Synchronisation:
?hold=T hält den Antwortkopf, bis der Treiber freigibt (Ankunft per Ereignis gemeldet) – keine Sleeps als Beleg.
 G2 Schema/HSTS · G3 Prioritäten, Helfer-Kanal, fremder Service Worker, private Exact-Freigabe · G4 Asynchronität,
 Regel-Lebensdauer, Körperphase, Kopf-Zeitgrenze, SW-Stopp mit verzögerter Freigabe und konkurrierendem Abruf ·
 G5 Abbruch/Porttrennung NACH dem Versand (Z4-Frage)."""
import faulthandler, json, os, sys, time
faulthandler.dump_traceback_later(240, repeat=True, file=open(os.environ.get('A2_FH', '/dev/null'), 'w'))
sys.path.insert(0, os.path.dirname(__file__))
from a2_common import *
from swctl import SW as SWC
EXT = os.environ['A2_EXT']; ONLY = os.environ.get('A2_ONLY', '')
A, A2, B = 'https://www.kadri-a.test:28443', 'https://cdn.kadri-a.test:28443', 'https://www.kadri-b.test:28443'
AP = 'http://www.kadri-a.test:28080'
BASE = {40, 51, 52, 53, 54, 55, 56, 57, 58, 70, 80}
COLLECT = '''() => { if (window.__a2) return; window.__a2 = {}; addEventListener("message", (e) => { const d = e.data; if (d && d.kadriTestRes) window.__a2[d.kadriTestRes.id] = d.kadriTestRes; }); }'''
def fire(pg, rid, url, purpose='subtitle', anonymous=False):
    pg.evaluate(COLLECT)
    pg.evaluate(FIRE, {'id': rid, 'url': url, 'method': 'GET', 'kadriPurpose': purpose, 'anonymous': anonymous})
def result(pg, rid, secs=20):
    t0 = time.time()
    while time.time() - t0 < secs:
        try: r = pg.evaluate('(id) => window.__a2 && window.__a2[id]', rid)
        except Exception as e: return {'error': 'evaluate ' + str(e)[:40]}
        if r: return r
        time.sleep(0.1)
    return {'error': 'A2-PRUEFER-ZEITGRENZE'}
def ids(rs): return sorted(r['id'] for r in rs) if isinstance(rs, list) else rs
def baseline(rs):
    if not isinstance(rs, list): return False
    r80 = [r for r in rs if r['id'] == 80]
    return set(r['id'] for r in rs) == BASE and r80 and not r80[0]['cond'].get('excludedRequestDomains')
def arrived(t, secs=10): return S.gate(t)['arrived'].wait(secs)
def release(t): S.gate(t)['go'].set()
def setup(ctx):
    for o, d in ((A, 'kadri-a.test'), (B, 'kadri-b.test'), (AP, 'kadri-a.test')): nav(ctx, o + '/setc?d=' + d)

def g2(ctx):
    # https-Dokument: http derselben Site; http-Dokument: https derselben Site; Rückkehr nach Schemawechsel
    pg = open_page(ctx, A)
    for name, to in (('https→http gleiche Site', 'http://cdn.kadri-a.test:28080'), ('https→http→https Rückkehr', None)):
        t1, t2, t3 = tag('s'), tag('s'), tag('s')
        if to: url = R(A, M(to, t2), t1)
        else: url = R(A, R('http://cdn.kadri-a.test:28080', M(A2, t3), t2), t1)
        res = send(pg, url)
        time.sleep(0.2)
        check('G2 %s: Schritt mit anderem Schema 0 Anfragen' % name, len(S.by(t1)) == 1 and len(S.by(t2)) == 0 and len(S.by(t3)) == 0, [brief(t1), brief(t2), brief(t3)])
        check('G2 %s: Aufrufer nur Produktfehler' % name, product_error(res) and not leak(res), res)
    pg.close()
    pp = open_page(ctx, AP)
    t1, t2 = tag('s'), tag('s')
    res = send(pp, R(AP, M('https://cdn.kadri-a.test:28443', t2), t1))
    check('G2 http-Dokument → https derselben Site: 0 Anfragen', len(S.by(t1)) == 1 and not S.by(t2), [brief(t1), brief(t2), res.get('error')])
    t1, t2 = tag('s'), tag('s')
    res = send(pp, R(AP, M('http://cdn.kadri-a.test:28081', t2), t1))
    check('G2 http-Dokument → http derselben Site, anderer Port (Positivkontrolle)', len(S.by(t2)) == 1 and 'plax' in S.by(t2)[0]['cookies'] and res.get('status') == 200, [brief(t1), brief(t2)])
    pp.close()
    # HSTS (Dokument und Positivkontrolle VOR dem HSTS-Eintrag; Kopf-Zeitgrenzen beachten)-Upgrade eines http-Sitzungsabrufs (Browser-eigene interne Weiterleitung)
    H = 'http://www.kadri-h.test:28090'
    nav(ctx, H + '/setc?d=kadri-h.test')
    ph = open_page(ctx, H)
    if not ph: invalid('G2 HSTS: Dokument auf dem http/https-Port nicht geöffnet'); return
    t0 = tag('h'); r0 = send(ph, M(H, t0))
    pre = brief(t0)
    ok_pre = len(S.by(t0)) == 1 and S.by(t0)[0]['s'] == 'http' and r0.get('status') == 200
    q = ctx.new_page()
    hs = False
    try:
        q.goto('chrome://net-internals/#hsts', timeout=8000)
        q.fill('#hsts-view-add-input', 'kadri-h.test'); q.check('#hsts-view-check-sts-input'); q.click('#hsts-view-add-submit')
        q.fill('#hsts-view-query-input', 'www.kadri-h.test'); q.click('#hsts-view-query-submit'); time.sleep(0.5)
        hs = 'dynamic_sts_domain: kadri-h.test' in (q.inner_text('body') or '')
        info('G2 HSTS-Abfrage', [l for l in q.inner_text('body').splitlines() if 'sts' in l][:6])
    except Exception as e:
        info('G2 HSTS: net-internals nicht bedienbar', str(e)[:100])
    q.close()
    tn = tag('hn'); nav(ctx, M(H, tn))
    upg = [x['s'] for x in S.by(tn)]
    if not (ok_pre and hs and upg == ['https']):
        invalid('G2 HSTS: Voraussetzung (Positivkontrolle http, HSTS aktiv, Browsernavigation wird zu https umgeschrieben)', {'pre': pre, 'hsts': hs, 'nav': upg})
    else:
        t1 = tag('h'); res = send(ph, M(H, t1))
        info('G2 HSTS: Sitzungsabruf http-Dokument nach HSTS-Eintrag', {'ankunft': brief(t1), 'antwort': res.get('status') or res.get('error')})
        check('G2 HSTS: kein Sitzungsschritt über https (anderes Schema als bei der Freigabe) – fail closed', not S.by(t1), brief(t1))
        check('G2 HSTS: Aufrufer erhält Produktfehler, keine Antwort', product_error(res) and not leak(res), res)
    ph.close()

def g3(ctx):
    pg = open_page(ctx, A)
    pb = open_page(ctx, B)   # VOR der gehaltenen Kopfphase öffnen (Bereitschaftsabrufe liefen sonst in das Gate)
    S.CHAN.clear()
    t1 = tag('c'); fire(pg, 'c1', M(A, t1) + '&hold=' + t1)
    if not arrived(t1): invalid('G3: Kopfphase nicht erreicht'); return
    rs = rules(ctx)
    have = ids(rs)
    check('G3 Kopfphase: Sperrregeln 82/83 + Regel 80 mit Ausnahme aktiv, Priorität 9 unter 10/20', isinstance(rs, list) and {82, 83} <= set(have) and all(r['prio'] == 9 for r in rs if r['id'] in (82, 83, 84)), have)
    w = sw(ctx)
    def chan(url, method):
        return w.evaluate('([u, m]) => fetch(u, { method: m }).then((r) => "status " + r.status, (e) => "Fehler " + e.name)', [url, method])
    c = [('POST /p1/ch/hs 47899', chan('http://127.0.0.1:47899/p1/ch/hs', 'POST')), ('GET /p1/ch/hs 47899', chan('http://127.0.0.1:47899/p1/ch/hs', 'GET')),
         ('POST /p1/other 47899', chan('http://127.0.0.1:47899/p1/other', 'POST')), ('POST /p1/ch/hs 47811', chan('http://127.0.0.1:47811/p1/ch/hs', 'POST'))]
    srv = [(x['port'], x['m'], x['path']) for x in S.CHAN]
    check('G3 Kopfphase: Helfer-Kanal POST an erlaubten Pfad erreicht (Positivkontrolle)', (47899, 'POST', '/p1/ch/hs') in srv, {'antworten': c, 'server': srv})
    check('G3 Kopfphase: GET, anderer Pfad, alter Port 0 Anfragen', set(srv) <= {(47899, 'POST', '/p1/ch/hs')}, srv)
    # fremde Erweiterungsfremde Anfrage (Webseite B) und eigener anonymer Abruf während der Kopfphase
    tb = tag('c'); pb.evaluate('(u) => fetch(u, { credentials: "include", mode: "no-cors" }).catch(() => 0)', M(B, tb)); time.sleep(0.5)
    check('G3 Kopfphase: Anfrage einer Webseite (Tab B) unbeeinflusst, mit eigenen Cookies', len(S.by(tb)) == 1 and 'dlax' in S.by(tb)[0]['cookies'], brief(tb))
    ta = tag('c'); fire(pb, 'c2', M(B, ta), '', True)
    ok_wait = not S.gate(ta)['arrived'].is_set()
    time.sleep(0.5)
    check('G3 Kopfphase: eigener anonymer Abruf eines anderen Tabs wartet (headerGate), erbt keine Ausnahme', len(S.by(ta)) == 0, brief(ta))
    release(t1)
    r1, r2 = result(pg, 'c1'), result(pb, 'c2')
    check('G3 nach Freigabe: Sitzungsabruf geliefert, anonymer Abruf danach ohne Cookies', r1.get('status') == 200 and len(S.by(ta)) == 1 and not S.by(ta)[0]['cookies'] and not S.by(ta)[0]['auth'], [brief(ta), r2.get('status')])
    check('G3 danach Grundstellung', baseline(rules(ctx)), ids(rules(ctx)))
    pb.close(); pg.close()
    # private Exact-Freigabe (Priorität 20): nur die kanonische Startadresse
    P = 'http://127.0.0.1:28080'
    nav(ctx, P + '/setc?d=')
    pp = open_page(ctx, P)
    t = tag('x'); res = send(pp, M(P, t))
    check('G3 private Startadresse (Dokument im eigenen Netz): genau diese Adresse erreicht', len(S.by(t)) == 1 and res.get('status') == 200, [brief(t), res.get('error')])
    t1, t2 = tag('x'), tag('x'); res = send(pp, R(P, M(P, t2), t1))
    check('G3 private Startadresse → Weiterleitung auf andere Adresse desselben Hosts: 0 Anfragen', len(S.by(t1)) == 1 and not S.by(t2), [brief(t1), brief(t2), res.get('error')])
    t1, t2 = tag('x'), tag('x'); res = send(pp, R(P, M('http://127.0.0.1:28081', t2), t1))
    check('G3 private Startadresse → anderer Port: 0 Anfragen', not S.by(t2), [brief(t2), res.get('error')])
    t = tag('x'); res = send(pp, 'http://127.1:28080/m?tag=' + t)
    check('G3 nicht kanonische Schreibweise (127.1) breitet die Freigabe nicht aus (kein Abruf oder nur genau kanonisch)', len(S.by(t)) <= 1, [brief(t), res.get('status') or res.get('error')])
    info('G3 nicht kanonische Startadresse 127.1: Ergebnis', {'ankunft': brief(t), 'antwort': res.get('status') or res.get('error')})
    check('G3 danach Grundstellung (keine Exact-Freigabe übrig)', baseline(rules(ctx)), ids(rules(ctx)))
    pp.close()

def g4(ctx):
    pg = open_page(ctx, A)
    # verzögerter Redirect zu B
    t1, t2 = tag('d'), tag('d'); fire(pg, 'd1', R(A, M(B, t2), t1) + '&hold=' + t1)
    if arrived(t1):
        rs = rules(ctx); release(t1); r = result(pg, 'd1')
        check('G4 verzögerte Weiterleitung zu B: 0 Anfragen bei B, nur Produktfehler', not S.by(t2) and product_error(r) and not leak(r), [brief(t2), r])
        check('G4 während der Wartezeit standen 82/83', {82, 83} <= set(ids(rs)), ids(rs))
    else: invalid('G4 verzögerte Weiterleitung: Ankunft nicht gemeldet')
    check('G4 nach Fehler Grundstellung', baseline(rules(ctx)), ids(rules(ctx)))
    # Körperphase frei
    pb = open_page(ctx, B)
    bt = tag('body'); t1 = tag('d')
    fire(pg, 'd2', A + '/body?tag=%s&btag=%s' % (t1, bt))
    t0 = time.time(); ok = False
    while time.time() - t0 < 10:
        rs = rules(ctx)
        if isinstance(rs, list) and len(S.by(t1)) == 1 and baseline(rs): ok = True; break
        time.sleep(0.1)
    ta = tag('d'); rb = send(pb, M(B, ta), '', True, wait=5000)
    check('G4 Körperphase: Regeln schon in Grundstellung, anderer Abruf läuft parallel', ok and rb.get('status') == 200, [ids(rs), brief(ta)])
    release(bt); r = result(pg, 'd2')
    check('G4 Körperphase: Antwort vollständig (Positivkontrolle)', r.get('status') == 200 and S.MARK + 'body' in json.dumps(r), {k: r.get(k) for k in ('status', 'error')})
    pb.close()
    # Kopf-Zeitgrenze (15 s) mit späterer Freigabe einer Weiterleitung zu B
    t1, t2 = tag('d'), tag('d'); fire(pg, 'd3', R(A, M(B, t2), t1) + '&hold=' + t1)
    arrived(t1); r = result(pg, 'd3', 25); release(t1); time.sleep(0.8)
    check('G4 Kopf-Zeitgrenze: Fehler an den Aufrufer, später freigegebene Weiterleitung erreicht B nicht', bool(r.get('error')) and 'A2-PRUEFER' not in r.get('error') and not S.by(t2), [r, brief(t2)])
    check('G4 nach Zeitgrenze Grundstellung', baseline(rules(ctx)), ids(rules(ctx)))
    pg.close()

NEWSW = []
def g4_sw(ctx):
    """SW-Stopp während ausstehender Antwort; Freigabe der alten Antwort ERST, wenn nach dem Neustart ein neuer angemeldeter
    Abruf aus einem Dokument von B in seiner Kopfphase steht (dann wäre B für eine überlebende alte Anfrage freigegeben)."""
    for label, final in (('Weiterleitung A→B (B mit Anmeldung)', '/b'), ('Challenge-Ziel B', '/b')):
        pg = open_page(ctx, A)
        nav(ctx, 'https://%s:%s@www.kadri-b.test:28443/b?tag=seed' % (S.USER, S.PASS))
        tk = tag('ctl'); nav(ctx, B + '/b?tag=' + tk)
        if not (S.by(tk) and S.by(tk)[0]['auth']): invalid('G4-SW %s: Anmeldung B nicht hinterlegt' % label); continue
        t1, t2 = tag('w'), tag('w'); fire(pg, 'w1', R(A, B + final + '?tag=' + t2, t1) + '&hold=' + t1)
        if not arrived(t1): invalid('G4-SW %s: Kopfphase nicht erreicht' % label); continue
        ctl = SWC(ctx, pg)
        mk = ctl.eval('self.__a2alt = %d' % (len(label)))
        if mk[0] != 'ok': invalid('G4-SW %s: Markierung nicht gesetzt %s' % (label, mk)); continue
        if not ctl.stop(): invalid('G4-SW %s: Worker nicht gestoppt' % label); continue
        pb = open_page(ctx, B)   # startet den Worker neu
        if not pb: invalid('G4-SW %s: Brücke nach Neustart nicht bereit' % label); continue
        tn = tag('w'); fire(pb, 'w2', M(B, tn) + '&hold=' + tn)
        if not arrived(tn): invalid('G4-SW %s: neuer Abruf nicht in der Kopfphase' % label); continue
        rs = rules(ctx)
        fr = ctl.eval('typeof self.__a2alt')
        info('G4-SW %s: Neustart nachgewiesen (Markierung des alten Workers fehlt im neuen)' % label, fr)
        if fr != ('ok', 'undefined'): invalid('G4-SW %s: frischer Worker nicht nachgewiesen' % label); release(t1); release(tn); continue
        release(t1); time.sleep(1.0)
        h2 = S.by(t2)
        check('G4-SW %s: alte Anfrage nach Neustart und verzögerter Freigabe sendet KEINEN Folgeschritt (auch nicht während B freigegeben ist)' % label, not h2, {'B': brief(t2), 'regelnNeu': ids(rs)})
        release(tn); rn = result(pb, 'w2'); ro = result(pg, 'w1', 3)
        check('G4-SW %s: neuer Abruf normal geliefert' % label, rn.get('status') == 200, {k: rn.get(k) for k in ('status', 'error')})
        check('G4-SW %s: alter Aufrufer erhält keine Antwortdaten' % label, not leak(ro), ro)
        check('G4-SW %s: danach Grundstellung' % label, baseline(rules(ctx)), ids(rules(ctx)))
        pg.close(); pb.close()

def g4_401(ctx):
    """SW-Stopp, während eine 401-Challenge DERSELBEN Site aussteht. Anmeldung unter /sub/ hinterlegt (kein Vorabsenden
    an /c401), Chrome wiederholt nach 401 mit der gemerkten Anmeldung (Positivkontrolle ohne Stopp: 2 Anfragen, die zweite mit
    Authorization). Mit SW-Stopp vor der Freigabe der 401: kein zweiter Versuch."""
    nav(ctx, 'https://%s:%s@cdn.kadri-a.test:28443/sub/b?tag=seed' % (S.USER, S.PASS))
    pg = open_page(ctx, A)
    t0 = tag('v'); r0 = send(pg, 'https://cdn.kadri-a.test:28443/p/c401?tag=' + t0)
    h0 = S.by(t0)
    pos = len(h0) == 2 and not h0[0]['auth'] and h0[1]['auth'] and r0.get('status') == 200
    check('G4-401 Positivkontrolle ohne Stopp: Challenge, Wiederholung mit Anmeldung derselben Site', pos, brief(t0))
    if not pos: invalid('G4-401: Challenge-Fixture nicht wirksam'); return
    t1 = tag('v'); fire(pg, 'v1', 'https://cdn.kadri-a.test:28443/q/c401?tag=%s&hold=%s' % (t1, t1))
    if not arrived(t1): invalid('G4-401: Kopfphase nicht erreicht'); return
    ctl = SWC(ctx, pg)
    if ctl.eval('self.__a2alt = 7')[0] != 'ok' or not ctl.stop(): invalid('G4-401: Worker nicht gestoppt'); return
    pb = open_page(ctx, B)
    fr = ctl.eval('typeof self.__a2alt')
    if fr != ('ok', 'undefined'): invalid('G4-401: frischer Worker nicht nachgewiesen', fr); release(t1); return
    release(t1); time.sleep(1.5)
    h = S.by(t1)
    check('G4-401 SW-Stopp während ausstehender 401 derselben Site: kein zweiter Versuch nach Neustart', len(h) == 1 and not h[0]['auth'], brief(t1))
    check('G4-401 danach Grundstellung', baseline(rules(ctx)), ids(rules(ctx)))
    pg.close(); pb.close()

def g5(ctx):
    """Abbruch/Porttrennung NACH dem Versand, bevor der Server einen ERLAUBTEN Folgeschritt (dieselbe Site) freigibt."""
    for label, how in (('Abbruch (kadriTestAbort → GM abort)', 'abort'), ('Porttrennung durch Schließen des Tabs', 'close')):
        pg = open_page(ctx, A)
        t1, t2 = tag('z'), tag('z'); fire(pg, 'z1', R(A, M(A2, t2), t1) + '&hold=' + t1)
        if not arrived(t1): invalid('G5 %s: Kopfphase nicht erreicht' % label); continue
        if how == 'abort': pg.evaluate(ABORT, 'z1')
        else: pg.close()
        t0 = time.time()
        while time.time() - t0 < 5 and not baseline(rules(ctx)): time.sleep(0.1)
        rs = rules(ctx)
        release(t1); time.sleep(1.0)
        check('G5 %s nach Versand: erlaubter Folgeschritt derselben Site wird NICHT mehr gesendet' % label, not S.by(t2), {'A2': brief(t2), 'regelnVorFreigabe': ids(rs)})
        check('G5 %s: Regeln vor der Serverfreigabe zurückgesetzt' % label, baseline(rs), ids(rs))
        t3 = tag('z'); pq = open_page(ctx, A); r = send(pq, M(A, t3))
        check('G5 %s: nächster Abruf normal (Gate frei)' % label, r.get('status') == 200, r.get('error'))
        pq.close()
        if how == 'abort': pg.close()

def main():
    S.start(os.environ['A2_CERTS'])
    with sync_playwright() as p:
        ctx, ud = launch(p, EXT, rules='MAP * 127.0.0.1')
        ctx.on('serviceworker', lambda w: NEWSW.append(w))
        setup(ctx)
        for name, fn in (('g2', g2), ('g3', g3), ('g4', g4), ('g4sw', g4_sw), ('g401', g4_401), ('g5', g5)):
            if ONLY and name not in ONLY.split(','): continue
            info('Abschnitt ' + name)
            try: fn(ctx)
            except Exception as e: invalid('%s: Prüferabbruch %s' % (name, str(e)[:160]))
        ctx.close()
    return summary()
sys.exit(main())
