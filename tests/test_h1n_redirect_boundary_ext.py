"""H1-NOGO N-H1-1/N-H1-7 – Weiterleitungs- und Anmeldegrenze angemeldeter Kadri-Anfragen, gemessen beim Server JE SCHRITT.

Vertrag (H1-NOGO §4): Eine angemeldete Anfrage (Sitzung: Cookies UND im Browser hinterlegte HTTP-Anmeldung) bleibt bei JEDEM
tatsächlich gesendeten Schritt innerhalb des Schemas und der Site, die bei der Freigabe galten. Ein abweichender Schritt
beendet die Anfrage, BEVOR er gesendet wird: beim gesperrten Ziel kommt NULL an – auch mit vorab gefülltem Anmeldecache, auch
mit Challenge (401), auch nach erlaubten Schritten; kein anonymer Wiederholungsversuch, keine Rückkehr zu A nach einem
gesperrten Schritt zu B, keine Ausgabe von Köpfen, Körper, Adresse oder Erfolg der gesperrten Antwort. Anonyme Zwecke behalten
ihre Weiterleitungen (gemessen: ohne Cookies und ohne Authorization). Fehlende Credentials allein genügen NICHT.

Echter Browser (Chromium, ungepackte Testfassung KADRI_EXT), echter Service Worker, echte lokale Server
(tests/h1n_hop_servers.py), nur synthetische Zugangsdaten (kadri:kadri, lokal) und synthetische Cookies. Ausgabe nur:
Anzahl Anfragen je Schritt, Methode, Cookie-NAMEN, Authorization/Proxy-Authorization ja/nein.
Jeder Sperrfall hat eine Erreichbarkeitskontrolle (derselbe Browser erreicht das Ziel per Navigation) – sonst INVALID, nie PASS.
Die Anmeldung ist erst nach einer Kontrolle hinterlegt (frische Navigation OHNE Zugangsdaten in der Adresse sendet Authorization).

  KADRI_EXT=<dist/test> python3 tests/test_h1n_redirect_boundary_ext.py   (im isolierten Netz: nur Loopback)"""
import json, os, sys, tempfile, time, urllib.parse

import h1n_hop_servers as S
import common
from common import check, done, exit_code, invalid, launch, shutdown, sync_playwright
# Aufrufargumente wie die Umgebungsvariablen (für Mutationsläufe): only=<abschnitte,…> und accept-no-ipv6
for _a in sys.argv[1:]:
    if _a.startswith('only='): os.environ['H1N_ONLY'] = _a[5:]
    elif _a == 'accept-no-ipv6': os.environ['H1N_ACCEPT_NO_IPV6'] = '1'

AH, AW, AH2 = 'https://cdn.kadri-a.test:18443', 'https://www.kadri-a.test:18443', 'https://cdn.kadri-a.test:18444'
ASUB = 'https://x.cdn.kadri-a.test:18443'
AHP, AWP = 'http://cdn.kadri-a.test:18791', 'http://www.kadri-a.test:18791'
BH, BW, BHP, BH2 = 'https://cdn.kadri-b.test:18443', 'https://www.kadri-b.test:18443', 'http://cdn.kadri-b.test:18791', 'https://cdn.kadri-b.test:18444'
GX, GY = 'https://x.github.io:18443', 'https://y.github.io:18443'
ALL_HTTPS, ALL_HTTP = ['lax', 'nonesec', 'strict'], ['lax', 'strict']
PURPOSES = ['subtitle', 'attachment-probe', 'browser-download', 'helper-pull', 'player-resolve', 'diagnose']
ARGS = ['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1, MAP *.github.io 127.0.0.1',
        '--ignore-certificate-errors', '--no-proxy-server']
BRIDGE = '''(o) => new Promise((res) => {
  const id = "n" + Math.random().toString(36).slice(2);
  const on = (e) => { const d = e.data; if (d && d.kadriTestRes && d.kadriTestRes.id === id) { removeEventListener("message", on); res(d.kadriTestRes); } };
  addEventListener("message", on);
  postMessage({ kadriTestXhr: Object.assign({ id }, o.req) }, "*");
  setTimeout(() => { removeEventListener("message", on); res({ error: "keine Antwort" }); }, o.wait);
})'''
FIRE = '''(r) => { postMessage({ kadriTestXhr: Object.assign({ id: r.id }, r) }, "*"); }'''
RULES = '() => chrome.declarativeNetRequest.getSessionRules().then((r) => r.map((x) => ({ id: x.id, prio: x.priority, type: x.action.type, cond: x.condition })))'
SEQ = [0]
SEEDED = {}


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def tag(prefix):
    SEQ[0] += 1
    return '%s%d' % (prefix, SEQ[0])


def R(base, to, t, code=302, **q):
    d = {'code': str(code), 'to': to, 'tag': t}
    d.update({k: str(v) for k, v in q.items()})
    return base + '/r?' + urllib.parse.urlencode(d)


def F(base, kind, t, **q):
    d = {'tag': t}
    d.update({k: str(v) for k, v in q.items()})
    return base + '/%s/x?%s' % (kind, urllib.parse.urlencode(d))


def send(frame, url, purpose='subtitle', anonymous=None, method='GET', wait=9000, **extra):
    # H1-Vertragsabschluss: ohne Angabe ausdrücklich Sitzungswunsch (False) – bisher implizit, ein fehlendes Feld wird
    # jetzt vor dem Abruf abgelehnt („Sitzungswunsch unklar“)
    r = {'url': url, 'method': method, 'kadriPurpose': purpose, 'anonymous': False if anonymous is None else anonymous}
    r.update(extra)
    try:
        return frame.evaluate(BRIDGE, {'req': r, 'wait': wait})
    except Exception as e:
        return {'error': 'evaluate: ' + str(e)[:80]}


def bridge_error(res):
    """Fehlerantwort des Produkts – nicht die eigene Zeitgrenze des Prüfers („keine Antwort“) und kein evaluate-Fehler."""
    e = res.get('error') if isinstance(res, dict) else None
    return isinstance(e, str) and bool(e) and not e.startswith('keine Antwort') and not e.startswith('evaluate')


def leaked(res, t):
    """Erreicht etwas der gesperrten Antwort den Aufrufer? (Marke, Status, Endadresse)"""
    s = json.dumps(res)
    return S.MARK in s or 'status' in res or 'finalUrl' in res


def page(base, **q):
    q.setdefault('v', base + '/v.mp4')
    return base + '/page?' + urllib.parse.urlencode(q)


def top(base, frame_url):
    return base + '/top?frame=' + urllib.parse.quote(frame_url, safe='')


def ready(frame, base, secs=25):
    t0 = time.time()
    while time.time() - t0 < secs:
        r = send(frame, base + '/m/ping?tag=' + tag('ping'), '', True, wait=2500)
        if r.get('error') != 'keine Antwort' and not str(r.get('error', '')).startswith('evaluate'):
            return True
        time.sleep(0.5)
    return False


def frame_of(pg, needle, secs=20):
    t0 = time.time()
    while time.time() - t0 < secs:
        for f in pg.frames:
            if f != pg.main_frame and needle in (f.url or ''):
                return f
        time.sleep(0.3)
    return None


def reach(ctx, url):
    """Erreichbarkeitskontrolle: dieselbe Browserinstanz navigiert zum Ziel; kommt dort etwas an?"""
    t = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get('tag', [''])[0]
    ctl = url.replace('tag=' + t, 'tag=' + t + '-ctl') if t else url
    q = ctx.new_page()
    try:
        q.goto(ctl, timeout=8000)
    except Exception:
        pass
    time.sleep(0.2)
    q.close()
    return len(S.by_tag(t + '-ctl')) > 0


def _nav(ctx, url):
    q = ctx.new_page()
    try:
        q.goto(url, timeout=8000)
    except Exception:
        pass
    q.close()


def seed(ctx):
    """HTTP-Anmeldung im Browser hinterlegen (Navigation mit Zugangsdaten in der Adresse) und unabhängig kontrollieren:
    frische Navigation OHNE Zugangsdaten → der Browser sendet die hinterlegte Anmeldung ('pre': schon die erste Anfrage unter
    /b/; 'c': nach 401-Challenge unter /c/; 'd': Digest). Bis zu drei Versuche je Origin; die Zahl wird ausgegeben.
    Chromes Anmeldecache hält höchstens 20 Realm-Einträge (ältere werden verdrängt): Basic je Origin (12), Digest nur für B."""
    origins = [AH, AW, AH2, ASUB, AHP, AWP, BH, BW, BHP, BH2, GX, GY]
    tries = {}
    for o in origins:
        sch, rest = o.split('://')
        for n in range(1, 4):
            _nav(ctx, '%s://%s:%s@%s/b/seed?tag=seed' % (sch, S.USER, S.PASS, rest))
            if o == BH:
                _nav(ctx, '%s://%s:%s@%s/d/seed?tag=dseed' % (sch, S.USER, S.PASS, rest))
            for kind in ('b', 'c', 'd') if o == BH else ('b', 'c'):
                t = tag('ctl%s' % kind)
                _nav(ctx, '%s/%s/x?tag=%s' % (o, kind, t))
                h = S.by_tag(t)
                SEEDED[(o, kind)] = any(x['auth'] for x in h)
                if kind == 'b':
                    SEEDED[(o, 'pre')] = bool(h) and h[0]['auth']
            tries[o] = n
            if SEEDED[(o, 'pre')] and SEEDED[(o, 'c')]:
                break
    # Schlusskontrolle (nichts verdrängt): jede Origin sendet ihre Anmeldung weiterhin vorab
    for o in origins:
        t = tag('ctlend')
        _nav(ctx, '%s/b/x?tag=%s' % (o, t))
        h = S.by_tag(t)
        SEEDED[(o, 'pre')] = SEEDED[(o, 'pre')] and bool(h) and h[0]['auth']
    report('Anmeldecache (Kontrolle je Origin, nur ja/nein)', **{'%s %s' % (o, k): SEEDED.get((o, k)) for o in origins for k in ('pre', 'c', 'd')})
    report('Anmeldecache: Versuche je Origin', **tries)


def need(case, origin, kind='b'):
    k = (origin, 'pre' if kind == 'b' else kind)
    if not SEEDED.get(k):
        invalid('%s – Voraussetzung: Anmeldung für %s (%s) im Browser hinterlegt' % (case, origin, kind), '')
        return False
    return True


def judge(ctx, case, res, hops, cookies=ALL_HTTPS, final_ok=True, reason=None):
    """hops: Liste (tag, url, erwartung) mit erwartung 'session'|'session-auth'|'blocked'|'anon'|'refused'.
    Sperrfälle: 0 Anfragen beim Ziel UND Erreichbarkeitskontrolle; danach keine weiteren Schritte; nichts erreicht den Aufrufer.
    'refused' (H1-Abschluss): Sitzungsauftrag vor dem ersten Abruf abgelehnt – 0 Anfragen bei JEDEM Schritt (der erste mit
    Erreichbarkeitskontrolle), Aufrufer erhält nur die Ablehnung (optional mit genau diesem Grund)."""
    seen = [(t, S.brief(S.by_tag(t))) for t, _, _ in hops]
    report(case, hops=[(t, len(h), [(x['method'], x['cookies'], x['auth'], x['pauth']) for x in h]) for t, h in seen],
           answer=res.get('status') or res.get('error'))
    if any(w == 'refused' for _, _, w in hops):
        t, url, _ = hops[0]
        if not reach(ctx, url):
            invalid('%s – erster Schritt %s für den Browser nicht erreichbar (Kontrolle), Ablehnung nicht prüfbar' % (case, t), '')
            return
        check('%s: vor dem ersten Abruf abgelehnt – NULL Anfragen bei allen %d Schritten' % (case, len(hops)), all(len(h) == 0 for _, h in seen), [(t, len(h)) for t, h in seen])
        e = str(res.get('error', '')) if isinstance(res, dict) else ''
        check('%s: Aufrufer erhält nur die Ablehnung%s (kein Status, keine Marke, keine Endadresse)' % (case, ' „' + reason + '“' if reason else ''),
              bridge_error(res) and e.startswith('nicht erlaubt: ') and (not reason or e == 'nicht erlaubt: ' + reason) and not leaked(res, hops[-1][0]), res)
        return
    blocked = False
    for (t, url, want), (_, h) in zip(hops, seen):
        if want == 'blocked':
            ctl = reach(ctx, url)
            if not ctl:
                invalid('%s – Schritt %s: Ziel für den Browser nicht erreichbar (Kontrolle), Sperre nicht prüfbar' % (case, t), '')
            else:
                check('%s – Schritt %s: NULL Anfragen beim gesperrten Ziel' % (case, t), len(h) == 0, h)
            blocked = True
        elif blocked:
            check('%s – Schritt %s nach gesperrtem Schritt: nie gesendet (keine Rückkehr)' % (case, t), len(h) == 0, h)
        elif want in ('session', 'session-auth'):
            ok = len(h) >= 1 and all(x['cookies'] == cookies for x in h)
            if want == 'session-auth':
                ok = ok and h[-1]['auth']
            check('%s – Schritt %s: erlaubt, mit Sitzung %s%s' % (case, t, cookies, ' und Anmeldung' if want == 'session-auth' else ''), ok, h)
        elif want == 'anon':
            check('%s – Schritt %s: gesendet, ohne Cookies und ohne Authorization/Proxy-Authorization' % (case, t),
                  len(h) >= 1 and not any(x['cookies'] or x['auth'] or x['pauth'] for x in h), h)
    if blocked:
        check('%s: Aufrufer erhält nur einen Fehler (keine Marke, kein Status, keine Endadresse)' % case, bridge_error(res) and not leaked(res, hops[-1][0]), res)
    elif final_ok:
        check('%s: erlaubte Kette liefert die Antwort (Positivkontrolle)' % case, res.get('status') == 200 and S.MARK + hops[-1][0] in json.dumps(res), res)


def chain(spec):
    """spec: Liste (Basis, Art) – Art 'r' für Weiterleitung, sonst Endpunkt m/b/c/d; letzter Eintrag ist das Ziel.
    → (Startadresse, [(tag, url, None)…])"""
    t0 = tag('k')
    tags = ['%s.%d' % (t0, i + 1) for i in range(len(spec))]
    urls = [None] * len(spec)
    base, kind = spec[-1]
    urls[-1] = F(base, kind, tags[-1])
    for i in range(len(spec) - 2, -1, -1):
        urls[i] = R(spec[i][0], urls[i + 1], tags[i], code=spec[i][1] if spec[i][1] != 'r' else 302)
    return urls[0], list(zip(tags, urls))


def run_chain(ctx, fr, case, spec, wants, purpose='subtitle', method='GET', cookies=ALL_HTTPS, anonymous=None, final_ok=True, reason=None):
    start, hops = chain(spec)
    res = send(fr, start, purpose, anonymous, method)
    time.sleep(0.25)
    judge(ctx, case, res, [(t, u, w) for (t, u), w in zip(hops, wants)], cookies, final_ok and method == 'GET', reason)
    return res


def hop_matrix(ctx, pg):
    """§5 Schrittfälle aus dem https-Erstkontext www.kadri-a.test (Zweck subtitle, GET)."""
    pg.goto(page(AW))
    fr = pg.main_frame
    if not ready(fr, AH):
        invalid('Schrittmatrix: Testbrücke im https-Hauptfenster nicht erreicht', ''); return
    P = 'N1 '
    if need(P + 'https A → http A', AHP):
        run_chain(ctx, fr, P + 'https A → http A (Basic der http-Origin hinterlegt)', [(AH, 'r'), (AHP, 'b')], ['session', 'blocked'])
    if need(P + 'https A → https B', BH):
        run_chain(ctx, fr, P + 'https A → https B (Basic vorab hinterlegt)', [(AH, 'r'), (BH, 'b')], ['session', 'blocked'])
    if need(P + 'https A → https B Challenge', BH, 'c'):
        run_chain(ctx, fr, P + 'https A → https B (Basic erst nach 401-Challenge)', [(AH, 'r'), (BH, 'c')], ['session', 'blocked'])
    if SEEDED.get((BH, 'd')):
        run_chain(ctx, fr, P + 'https A → https B (Digest hinterlegt)', [(AH, 'r'), (BH, 'd')], ['session', 'blocked'])
    else:
        invalid(P + 'Digest: im Browser nicht reproduzierbar hinterlegt (nicht gemessen)', '')
    run_chain(ctx, fr, P + 'A → B → A', [(AH, 'r'), (BH, 'r'), (AW, 'b')], ['session', 'blocked', 'blocked'])
    run_chain(ctx, fr, P + 'https → http → https (dieselbe Site)', [(AH, 'r'), (AHP, 'r'), (AW, 'b')], ['session', 'blocked', 'blocked'])
    run_chain(ctx, fr, P + 'erlaubte Kette (Port, Subdomain), späterer Verstoß', [(AH, 'r'), (AW, 'r'), (AH2, 'r'), (ASUB, 'r'), (BH, 'b')],
              ['session', 'session', 'session', 'session', 'blocked'])
    if need(P + 'Positivkontrolle', AW):
        run_chain(ctx, fr, P + 'Positivkontrolle: https A → https www.A /b/ (dieselbe Site, Anmeldung vorab)', [(AH, 'r'), (AW, 'b')], ['session', 'session-auth'])
    if need(P + 'Positivkontrolle Challenge', AW, 'c'):
        run_chain(ctx, fr, P + 'Positivkontrolle: https A → https www.A /c/ (dieselbe Site, Challenge)', [(AH, 'r'), (AW, 'c')], ['session', 'session-auth'])
    run_chain(ctx, fr, P + 'Positivkontrolle: anderer Port derselben Site', [(AH, 'r'), (AH2, 'm')], ['session', 'session'])
    run_chain(ctx, fr, P + 'Positivkontrolle: Subdomain derselben Site', [(AH, 'r'), (ASUB, 'm')], ['session', 'session'])
    # Weiterleitungsarten
    for code in (301, 302, 303, 307, 308):
        run_chain(ctx, fr, P + '%d → fremde Site B' % code, [(AH, code), (BH, 'b')], ['session', 'blocked'])
        run_chain(ctx, fr, P + '%d → dieselbe Site (Positivkontrolle)' % code, [(AH, code), (AW, 'm')], ['session', 'session'])
    # Location-Formen
    for label, loc, want in [('relativ (/m/…)', '/m/rel', 'session'), ('protokollrelativ fremde Site', '//cdn.kadri-b.test:18443/b/x', 'blocked'),
                             ('protokollrelativ dieselbe Site', '//www.kadri-a.test:18443/m/x', 'session'),
                             ('Großschreibung fremde Site', 'https://CDN.KADRI-B.TEST:18443/b/x', 'blocked'),
                             ('Prozentkodierung fremde Site', 'https://cdn.kadri-%62.test:18443/b/x', 'blocked'),
                             ('Zugangsdaten in der Adresse, fremde Site', 'https://kadri:kadri@cdn.kadri-b.test:18443/b/x', 'blocked'),
                             ('fremde Site anderer Port', BH2 + '/b/x', 'blocked'),
                             ('http derselben Site anderer Port', 'http://cdn.kadri-a.test:18792/b/x', 'blocked'),
                             ('IP 127.0.0.1', 'https://127.0.0.1:18443/b/x', 'blocked'),
                             ('IPv6 [::1]', 'https://[::1]:18443/b/x', 'blocked'),
                             ('localhost', 'http://localhost:18791/b/x', 'blocked')]:
        t1, t2 = tag('l'), tag('l')
        to = loc + ('&' if '?' in loc else '?') + 'tag=' + t2
        if 'IPv6' in label and not S.V6['ok']:
            # Ohne IPv6 im Kernel ist der Fall nicht messbar: INVALID (Exit ≠ 0), außer der Lauf quittiert die Umgebungsgrenze
            # ausdrücklich (H1N_ACCEPT_NO_IPV6=1) – dann als NICHT GEMESSEN ausgegeben, nie als PASS gezählt.
            if os.environ.get('H1N_ACCEPT_NO_IPV6') == '1':
                print('NICHT GEMESSEN %sLocation %s – Umgebung ohne IPv6 (%s), ausdrücklich quittiert' % (P, label, S.V6['why']), flush=True)
            else:
                invalid(P + 'Location ' + label + ' – IPv6-Server nicht verfügbar (%s)' % S.V6['why'], '')
            continue
        res = send(fr, R(AH, to, t1), 'subtitle')
        time.sleep(0.25)
        absu = urllib.parse.urljoin(AH + '/r', to)
        judge(ctx, P + 'Location ' + label, res, [(t1, R(AH, to, t1), 'session'), (t2, absu, want)])
    # Schleife derselben Site (Location auf sich selbst): endet mit Fehler (Weiterleitungsgrenze), nur Site A
    t = tag('loop')
    res = send(fr, AH + '/r?code=302&to=SELF&tag=' + t, 'subtitle', wait=15000)
    h = S.by_tag(t)
    report(P + 'Schleife', requests=len(h), answer=res.get('status') or res.get('error'))
    check(P + 'Schleife derselben Site: endet mit Fehler, alle Schritte nur Site A, keine Marke', bridge_error(res) and h and all(x['host'] == 'cdn.kadri-a.test' for x in h) and not leaked(res, t), (len(h), res))
    # Schleife über die fremde Site: A → B → A … endet beim ersten Schritt zu B
    run_chain(ctx, fr, P + 'Schleife A → B → A → B', [(AH, 'r'), (BH, 'r'), (AH, 'r'), (BH, 'b')], ['session', 'blocked', 'blocked', 'blocked'])


def purpose_matrix(ctx, pg):
    """Alle Brückenzwecke × GET/HEAD: Sperre zu B und Positivkontrolle derselben Site."""
    pg.goto(page(AW))
    fr = pg.main_frame
    if not ready(fr, AH):
        invalid('Zweckmatrix: Testbrücke nicht erreicht', ''); return
    for p in PURPOSES:
        for meth in ('GET', 'HEAD'):
            run_chain(ctx, fr, 'N2 Zweck %s %s: https A → https B' % (p, meth), [(AH, 'r'), (BH, 'b')], ['session', 'blocked'], purpose=p, method=meth)
            run_chain(ctx, fr, 'N2 Zweck %s %s: https A → http A' % (p, meth), [(AH, 'r'), (AHP, 'b')], ['session', 'blocked'], purpose=p, method=meth)
            run_chain(ctx, fr, 'N2 Zweck %s %s: dieselbe Site (Positivkontrolle)' % (p, meth), [(AH, 'r'), (AW, 'b')], ['session', 'session-auth'], purpose=p, method=meth)


def anonymous_matrix(ctx, pg):
    """Anonyme Zwecke behalten Weiterleitungen – gemessen ohne Cookies UND ohne HTTP-Anmeldung."""
    pg.goto(page(AW))
    fr = pg.main_frame
    if not ready(fr, AH):
        invalid('Anonym: Testbrücke nicht erreicht', ''); return
    P = 'N3 '
    for p in ('subtitle', 'browser-download', ''):
        lab = p or 'ohne Zweck'
        run_chain(ctx, fr, P + 'anonym (%s): A → B /b/ (Weiterleitung bleibt)' % lab, [(AH, 'r'), (BH, 'b')], ['anon', 'anon'], purpose=p, anonymous=True, final_ok=False)
        run_chain(ctx, fr, P + 'anonym (%s): A → B /c/ Challenge (kein Wiederholungsversuch mit Anmeldung)' % lab, [(AH, 'r'), (BH, 'c')], ['anon', 'anon'], purpose=p, anonymous=True, final_ok=False)
        run_chain(ctx, fr, P + 'anonym (%s): direkt B /b/' % lab, [(BH, 'b')], ['anon'], purpose=p, anonymous=True, final_ok=False)
    # fremde Site direkt aus A mit Weiterleitung zu B. H1-Vertragsabschluss (Audit 619d387 #1): Sitzungswunsch an eine fremde
    # Site → vor dem ersten Abruf abgelehnt (bis f561628: „automatisch anonym“ ausgeführt); ausdrücklich anonym → wie bisher
    run_chain(ctx, fr, P + 'Ziel fremde Site, Sitzungswunsch: B → B → abgelehnt', [(BH, 'r'), (BW, 'b')], ['refused', 'refused'],
              reason='Ziel außerhalb der Sitzungsgrenze (andere Site)')
    run_chain(ctx, fr, P + 'Ziel fremde Site, ausdrücklich anonym: B → B', [(BH, 'r'), (BW, 'b')], ['anon', 'anon'], anonymous=True, final_ok=False)
    # http-Dokument: Schema http bleibt, Schritt zu https A gesperrt
    pg.goto(page(AWP))
    fr = pg.main_frame
    if not ready(fr, AHP):
        invalid(P + 'http-Dokument: Testbrücke nicht erreicht', ''); return
    run_chain(ctx, fr, 'N1 http-Dokument: http A → https A', [(AHP, 'r'), (AH, 'b')], ['session', 'blocked'], cookies=ALL_HTTP)
    run_chain(ctx, fr, 'N1 http-Dokument: http A → http B', [(AHP, 'r'), (BHP, 'b')], ['session', 'blocked'], cookies=ALL_HTTP)
    run_chain(ctx, fr, 'N1 http-Dokument: Positivkontrolle http A → http www.A', [(AHP, 'r'), (AWP, 'b')], ['session', 'session-auth'], cookies=ALL_HTTP)


def psl_matrix(ctx, pg):
    pg.goto(page(GX))
    fr = pg.main_frame
    if not ready(fr, GX):
        invalid('PSL: Testbrücke auf x.github.io nicht erreicht', ''); return
    run_chain(ctx, fr, 'N1 PSL-Nachbar: x.github.io → y.github.io', [(GX, 'r'), (GY, 'b')], ['session', 'blocked'], cookies=['xlax'])
    run_chain(ctx, fr, 'N1 PSL: Positivkontrolle x.github.io → x.github.io', [(GX, 'r'), (GX, 'b')], ['session', 'session-auth'], cookies=['xlax'])


def context_matrix(ctx, pg):
    """Ohne Erstkontext keine Sitzung: Sitzungsauftrag abgelehnt (H1-Abschluss), ausdrücklich anonym ohne Cookies und ohne
    Anmeldung mit Weiterleitung; Diagnose C: keine Anfrage."""
    cases = [('iframe A unter fremder Hauptseite B', top(BW, page(AW)), 'www.kadri-a.test:18443/page'),
             ('iframe derselben Site (andere Origin)', top(AW, page(ASUB)), 'x.cdn.kadri-a.test:18443/page'),
             ('verschachtelt A → B → A', top(AW, top(BW, page(AW))), 'www.kadri-a.test:18443/page'),
             ('opakes Hauptfenster (CSP sandbox)', page(AW, csp='1'), None)]
    for label, url, sub in cases:
        pg.goto(url)
        fr = frame_of(pg, sub) if sub else pg.main_frame
        base = AH if not sub or 'www.kadri-a' in sub else ASUB
        if not fr or not ready(fr, base):
            invalid('N4 Kontext %s: Testbrücke nicht erreicht' % label, ''); continue
        # H1-Abschluss: Sitzungsauftrag (anonymous false) ohne Erstkontext → vor dem ersten Abruf abgelehnt (bis 2068173: anonym
        # ausgeführt, Weiterleitung gefolgt). Ausdrücklich anonym → anonymer Vertrag wie bisher.
        run_chain(ctx, fr, 'N4 Kontext %s: Sitzungsauftrag A → B /b/ → abgelehnt' % label, [(AH, 'r'), (BH, 'b')], ['refused', 'refused'],
                  reason='keine Sitzung in diesem Kontext')
        run_chain(ctx, fr, 'N4 Kontext %s: Sitzungsauftrag A → A /b/ → abgelehnt (auch dieselbe Site)' % label, [(AH, 'r'), (AW, 'b')], ['refused', 'refused'],
                  reason='keine Sitzung in diesem Kontext')
        run_chain(ctx, fr, 'N4 Kontext %s: ausdrücklich anonym A → B /b/' % label, [(AH, 'r'), (BH, 'b')], ['anon', 'anon'], anonymous=True, final_ok=False)
        run_chain(ctx, fr, 'N4 Kontext %s: ausdrücklich anonym A → A /b/ (auch dieselbe Site)' % label, [(AH, 'r'), (AW, 'b')], ['anon', 'anon'], anonymous=True, final_ok=False)
        start, hops = chain([(AH, 'r'), (BH, 'b')])
        res = send(fr, start, 'diagnose', False)
        time.sleep(0.25)
        n = sum(len(S.by_tag(t)) for t, _ in hops)
        check('N4 Kontext %s: Diagnose C (Sitzung verlangt) → keine Anfrage, verständliche Ablehnung' % label, n == 0 and bridge_error(res), (n, res))


def held(fr, url, purpose='subtitle', **extra):
    rid = tag('fire')
    r = {'id': rid, 'url': url, 'method': 'GET', 'kadriPurpose': purpose, 'anonymous': False}   # H1-Vertragsabschluss: ausdrücklich
    r.update(extra)
    fr.evaluate(FIRE, r)
    return rid


def concurrency(ctx, pg, sw):
    """Gleichzeitigkeit: fremde Webseiten-Abrufe, Helfer-Kanal, Zeitgrenze, Porttrennung, Körperphase."""
    pg.goto(page(AW))
    fr = pg.main_frame
    if not ready(fr, AH):
        invalid('N5: Testbrücke nicht erreicht', ''); return
    pb = ctx.new_page()
    pb.goto(BW + '/pswpage')
    try:
        pb.evaluate('() => window.swReady.then(() => true)')
        psw = True
    except Exception:
        psw = False
    # 1) Sitzung hält die Kopfphase (erster Schritt A 4 s), dahinter Weiterleitung zu B
    t1, t2 = tag('hold'), tag('hold')
    held(fr, R(AH, F(BH, 'b', t2), t1, hold=4000))
    time.sleep(1.2)
    rules = sw.evaluate(RULES)
    report('N5 Regeln während der angemeldeten Kopfphase (nur id/Priorität/Typ)', rules=[(r['id'], r['prio'], r['type']) for r in rules])
    # fremde Webseite B: eigener Abruf der Seite (Tab) und ihres Service Workers – unberührt, mit B-Cookies
    tp, ts = tag('pfetch'), tag('psw')
    try:
        pb.evaluate('(u) => fetch(u, { credentials: "include", mode: "no-cors", cache: "no-store" }).then(() => 1, () => 0)', F(BW, 'b', tp))
    except Exception:
        pass
    if psw:
        try:
            pb.evaluate('(u) => window.swFetch(u)', F(BW, 'm', ts))
        except Exception:
            pass
    # Helfer-Kanal: genau die bestehende Ausnahme (POST an die vier Pfade auf 127.0.0.1:47899); alles andere gesperrt
    ch0, lg0 = len(S.CHANNEL), len(common.LEGACY_HITS)
    sw.evaluate('''() => Promise.all([
      fetch("http://127.0.0.1:47899/p1/ch/hs", { method: "POST", body: "x" }).then(() => 1, () => 0),
      fetch("http://127.0.0.1:47899/p1/ch/hs", { method: "GET" }).then(() => 1, () => 0),
      fetch("http://127.0.0.1:47899/p1/other", { method: "POST", body: "x" }).then(() => 1, () => 0),
      fetch("http://127.0.0.1:47811/p1/ch/hs", { method: "POST", body: "x" }).then(() => 1, () => 0)])''')
    during = S.CHANNEL[ch0:] + [{'port': 47811, 'method': m, 'path': pth} for m, pth, _ in common.LEGACY_HITS[lg0:]]
    time.sleep(3.5)
    pr, sr = S.by_tag(tp), S.by_tag(ts)
    check('N5 fremde Webseite B (Tab) während Kadris Sitzungs-Kopfphase: Abruf erreicht B mit B-Cookies', len(pr) >= 1 and pr[0]['cookies'] == ALL_HTTPS, S.brief(pr))
    if psw:
        check('N5 Service Worker der Webseite B während Kadris Sitzungs-Kopfphase: Abruf erreicht B mit B-Cookies', len(sr) == 1 and sr[0]['cookies'] == ALL_HTTPS, S.brief(sr))
    else:
        invalid('N5 Service Worker der Webseite B nicht registriert – ungeprüft', '')
    report('N5 Helfer-Kanal während der Kopfphase', calls=[(c['port'], c['method'], c['path']) for c in during])
    check('N5 Helfer-Kanal während der Kopfphase: genau POST /p1/ch/hs auf 47899 kommt an, GET/anderer Pfad/alter Port nicht',
          [(c['port'], c['method'], c['path']) for c in during] == [(47899, 'POST', '/p1/ch/hs')], during)
    h1, h2 = S.by_tag(t1), S.by_tag(t2)
    check('N5 gehaltene Sitzung: erster Schritt mit Sitzung, Schritt zu B NULL Anfragen', len(h1) == 1 and h1[0]['cookies'] == ALL_HTTPS and not h2, (S.brief(h1), S.brief(h2)))
    # 2) Anonyme Kadri-Anfrage wartete hinter der Sitzung: danach unbehindert, ohne Anmeldung
    ta = tag('after')
    res = send(fr, F(BH, 'b', ta), 'subtitle', True)
    check('N5 anonyme Anfrage nach der Sitzung erreicht B (keine hängende Sperre), ohne Cookies/Anmeldung',
          len(S.by_tag(ta)) == 1 and not any(x['cookies'] or x['auth'] for x in S.by_tag(ta)), (S.brief(S.by_tag(ta)), res))
    ch1 = len(S.CHANNEL)
    sw.evaluate('() => fetch("http://127.0.0.1:47899/p1/ch/hs", { method: "POST", body: "x" }).then(() => 1, () => 0)')
    time.sleep(0.3)
    check('N5 Helfer-Kanal außerhalb der Kopfphase: POST /p1/ch/hs kommt an (Grundstellung)', len(S.CHANNEL) - ch1 == 1, S.CHANNEL[ch1:])
    # 3) Zeitgrenze im ersten Schritt
    t1, t2 = tag('tmo'), tag('tmo')
    res = send(fr, R(AH, F(BH, 'b', t2), t1, hold=3000), 'subtitle', timeout=1000, wait=8000)
    time.sleep(2.8)
    check('N5 Zeitgrenze während der Kopfphase: Fehler, Schritt zu B NULL Anfragen', bridge_error(res) and not S.by_tag(t2), (res, S.brief(S.by_tag(t2))))
    # 4) Porttrennung (Navigation) während der Kopfphase
    t1, t2 = tag('disc'), tag('disc')
    held(fr, R(AH, F(BH, 'b', t2), t1, hold=3000))
    time.sleep(0.8)
    pg.goto(page(AW, x='2'))
    time.sleep(3.0)
    check('N5 Porttrennung während der Kopfphase: Schritt zu B NULL Anfragen', not S.by_tag(t2), S.brief(S.by_tag(t2)))
    fr = pg.main_frame
    ready(fr, AH)
    # 5) Körperphase: Kopf sofort, Körper verzögert – andere Anfragen laufen frei, ohne Ausnahme
    tb, tc = tag('body'), tag('body')
    held(fr, F(AW, 'b', tb, bodyhold=3000), responseType='arraybuffer')
    time.sleep(0.8)
    rules = sw.evaluate(RULES)
    res = send(fr, R(BH, F(BW, 'm', tc), tag('bodyr')), 'subtitle', True)
    check('N5 Körperphase einer Sitzung: keine Sperr-/Ausnahmeregel aktiv (nur Grundstellung)',
          sorted(r['id'] for r in rules if r['id'] not in (40, 51, 52, 53, 54, 55, 56, 57, 58, 70, 80)) == [], [(r['id'], r['type']) for r in rules])
    check('N5 Körperphase einer Sitzung: gleichzeitige anonyme Weiterleitung B → B erreicht das Ziel', len(S.by_tag(tc)) == 1, (S.brief(S.by_tag(tc)), res))
    time.sleep(2.5)
    pb.close()


def worker_rules(ctx, ext_id, secs=15):
    """Sitzungsregeln nach einem Neustart. Playwright führt den gestoppten Worker teils weiter in ctx.service_workers und
    meldet den neuen verspätet – daher alle bekannten Worker (neueste zuerst) und ersatzweise eine Erweiterungsseite
    (popup.html; getSessionRules gilt erweiterungsweit). → (worker oder None, regeln) oder (None, None)."""
    t = time.time()
    while time.time() - t < secs:
        for w in reversed([w for w in ctx.service_workers if ext_id in w.url]):
            try:
                return w, w.evaluate(RULES)
            except Exception:
                pass
        ep = None
        try:
            ep = ctx.new_page()
            ep.goto('chrome-extension://%s/popup.html' % ext_id)
            r = ep.evaluate(RULES)
            ws = [w for w in ctx.service_workers if ext_id in w.url]
            return (ws[-1] if ws else None), r
        except Exception:
            pass
        finally:
            if ep:
                try:
                    ep.close()
                except Exception:
                    pass
        time.sleep(0.5)
    return None, None


def sw_restart(ctx, pg, sw):
    """SW-Stopp mitten in Weiterleitung bzw. 401; danach keine verwaisten Regeln, keine Sperre fremder Anfragen."""
    ext_id = sw.url.split('/')[2]
    for label, final_kind, dest in [('Weiterleitung zu B', 'b', BH), ('Challenge derselben Site', 'c', AW)]:
        pg.goto(page(AW))
        fr = pg.main_frame
        if not ready(fr, AH):
            invalid('N6 %s: Testbrücke nicht erreicht' % label, ''); continue
        t1, t2 = tag('swst'), tag('swst')
        held(fr, R(AH, F(dest, final_kind, t2), t1, hold=3000))
        time.sleep(1.0)
        cdp = ctx.new_cdp_session(pg)
        try:
            cdp.send('ServiceWorker.enable'); cdp.send('ServiceWorker.stopAllWorkers')
        except Exception as e:
            invalid('N6 %s: Worker nicht stoppbar (%s)' % (label, str(e)[:80]), ''); continue
        time.sleep(3.5)
        h2 = S.by_tag(t2)
        if final_kind == 'b':
            check('N6 SW-Stopp während der Kopfphase (%s): Schritt zu B NULL Anfragen' % label, not h2, S.brief(h2))
        else:
            check('N6 SW-Stopp während der Kopfphase (%s): kein späterer Versuch mit Anmeldung' % label, not any(x['auth'] for x in h2), S.brief(h2))
        pb = ctx.new_page()
        pb.goto(page(BW))
        if not ready(pb.main_frame, BH):
            invalid('N6 %s: Testbrücke nach Neustart nicht erreicht' % label, ''); pb.close(); continue
        ta = tag('swafter')
        res = send(pb.main_frame, R(BH, F(BW, 'b', ta + 'x'), ta), 'subtitle')
        check('N6 nach Neustart (%s): erste Anfrage B → B (Erstkontext B) erreicht beide Schritte' % label,
              len(S.by_tag(ta)) == 1 and len(S.by_tag(ta + 'x')) >= 1, (S.brief(S.by_tag(ta)), S.brief(S.by_tag(ta + 'x')), res))
        sw2, rules = worker_rules(ctx, ext_id)
        if rules is None:
            invalid('N6 nach Neustart (%s): Hintergrund-Worker nicht lesbar (Regeln ungeprüft)' % label, ''); pb.close(); continue
        extra = sorted(r['id'] for r in rules if r['id'] not in (40, 51, 52, 53, 54, 55, 56, 57, 58, 70, 80))
        r80 = [r for r in rules if r['id'] == 80]
        check('N6 nach Neustart (%s): nur Grundstellung (keine Sperr-, Ausnahme- oder Streichregel einer früheren Sitzung)' % label,
              not extra and r80 and not r80[0]['cond'].get('excludedRequestDomains'), [(r['id'], r['type']) for r in rules])
        pb.close()
        sw = sw2 or sw


def final_rules(sw, label):
    rules = sw.evaluate(RULES)
    extra = sorted(r['id'] for r in rules if r['id'] not in (40, 51, 52, 53, 54, 55, 56, 57, 58, 70, 80))
    r80 = [r for r in rules if r['id'] == 80]
    check('%s: danach nur Grundstellung (keine temporären Regeln, Regel 80 ohne Ausnahme)' % label,
          not extra and r80 and not r80[0]['cond'].get('excludedRequestDomains'), [(r['id'], r['type']) for r in rules])


def cookie_modes(p):
    """Drittanbieter-Cookie-Sperre und partitioniertes Cookie (CHIPS) von B unter A: Sperre zu B bleibt NULL Anfragen."""
    d = tempfile.mkdtemp(prefix='kadri-h1n-3pc-')
    os.makedirs(os.path.join(d, 'Default'), exist_ok=True)
    with open(os.path.join(d, 'Default', 'Preferences'), 'w') as f:
        json.dump({'profile': {'cookie_controls_mode': 1, 'block_third_party_cookies': True}}, f)
    ctx, sw, _ = launch(p, user_dir=d, extra_args=ARGS)
    try:
        cookies(ctx)
        seed(ctx)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.goto(page(AW))
        fr = pg.main_frame
        if not ready(fr, AH):
            invalid('N7 Drittanbieter-Sperre: Testbrücke nicht erreicht', ''); return
        run_chain(ctx, fr, 'N7 Drittanbieter-Sperre: https A → https B', [(AH, 'r'), (BH, 'b')], ['session', 'blocked'])
        run_chain(ctx, fr, 'N7 Drittanbieter-Sperre: Positivkontrolle dieselbe Site', [(AH, 'r'), (AW, 'b')], ['session', 'session-auth'])
        final_rules(sw, 'N7')
    finally:
        ctx.close()


def cookies(ctx):
    c = []
    for dom in ('.kadri-a.test', '.kadri-b.test'):
        c += [{'name': 'lax', 'value': '1', 'domain': dom, 'path': '/', 'sameSite': 'Lax'},
              {'name': 'strict', 'value': '1', 'domain': dom, 'path': '/', 'sameSite': 'Strict'},
              {'name': 'nonesec', 'value': '1', 'domain': dom, 'path': '/', 'sameSite': 'None', 'secure': True}]
    c += [{'name': 'xlax', 'value': '1', 'url': GX + '/', 'sameSite': 'Lax'}, {'name': 'ylax', 'value': '1', 'url': GY + '/', 'sameSite': 'Lax'}]
    ctx.add_cookies(c)


def main():
    S.start()
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=ARGS)
            try:
                cookies(ctx)
                seed(ctx)
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                only = os.environ.get('H1N_ONLY', '')
                for name, fn in [('hops', lambda: hop_matrix(ctx, pg)), ('purposes', lambda: purpose_matrix(ctx, pg)),
                                 ('anon', lambda: anonymous_matrix(ctx, pg)), ('psl', lambda: psl_matrix(ctx, pg)),
                                 ('ctx', lambda: context_matrix(ctx, pg)), ('conc', lambda: concurrency(ctx, pg, sw))]:
                    if not only or name in only.split(','):
                        fn()
                final_rules(sw, 'N8 Hauptprofil')
                if not only or 'sw' in only.split(','):
                    sw_restart(ctx, pg, sw)
            finally:
                ctx.close()
            if not only or '3pc' in only.split(','):
                cookie_modes(p)
    finally:
        S.stop()
    done()


if __name__ == '__main__':
    main()
    shutdown()
    raise SystemExit(exit_code())
