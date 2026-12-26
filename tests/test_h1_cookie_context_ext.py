"""H1 P2-2/P3-2 – Cookie-Vertrauensgrenze ALLER Brückenzwecke, End-zu-Ende mit echten Cookies und echter Netzmessung.

Ungepackte TESTFASSUNG (KADRI_EXT), echter Service Worker, echte Server (tests/auth_probe_servers.py: http 8791,
https 8443, selbstsigniert), Hosts *.kadri-a.test / *.kadri-b.test / *.github.io → 127.0.0.1. Synthetische Cookies NUR
für die lokalen Testdomains (keine echten Zugangsdaten): lax (SameSite Lax), strict (SameSite Strict), nonesec
(SameSite=None; Secure). Der Server protokolliert je Anfrage nur Cookie-NAMEN, nie Werte.

Teil 1 (Brücke): Die Testfassung enthält eine Testbrücke (Seite → GM_xmlhttpRequest des Inhaltsskripts); darüber stellt
dieser Prüfer je Kontext Anfragen mit jedem Zweck (kadriPurpose) – echter Inhaltsskript-Weg, echter Hintergrund, echtes
Netz, aber KEIN UI-Nachweis (simulierter Aufrufer). Teil 2 (UI): Untertitelsuche und „Hier speichern“ über die echte
Oberfläche des Players, im Hauptfenster (Positivkontrolle) und im eingebetteten Dokument. Teil 3: Weiterleitungen,
Navigation während einer wartenden Anfrage, Tabwechsel. Teil 4: Drittanbieter-Cookie-Sperre und partitionierte Cookies
(CHIPS) in einem eigenen Browserprofil – nicht reproduzierbare Browserfunktionen werden als ungültig gemeldet, nie als PASS.
Eine gesperrte Oberfläche allein gilt nie als Nachweis: gemessen wird, was beim Server ankommt."""
import json, os, time, urllib.parse

import auth_probe_servers as S
from common import R, check, done, exit_code, invalid, launch, real_tap, shutdown, sync_playwright

HA, HCA = 'https://www.kadri-a.test:8443/', 'https://cdn.kadri-a.test:8443/'
A, CA = 'http://www.kadri-a.test:8791/', 'http://cdn.kadri-a.test:8791/'
HB, HSUB = 'https://www.kadri-b.test:8443/', 'https://sub.kadri-a.test:8443/'
PUB = 'videos/h1pub.mp4'   # öffentliche MP4 mit CORS: die Seite spielt sie überall ohne Cookie
ALL_HTTPS = {'lax', 'strict', 'nonesec'}
ALL_HTTP = {'lax', 'strict'}   # (nonesec ist Secure: nie über http)
SESSION = ['subtitle', 'attachment-probe', 'browser-download', 'helper-pull', 'player-resolve', 'diagnose']
NOSESSION = ['', 'irgendwas']
BRIDGE = '''(o) => new Promise((res) => {
  const id = "h" + Math.random().toString(36).slice(2);
  const on = (e) => { const d = e.data; if (d && d.kadriTestRes && d.kadriTestRes.id === id) { removeEventListener("message", on); res(d.kadriTestRes); } };
  addEventListener("message", on);
  postMessage({ kadriTestXhr: Object.assign({ id }, o.req) }, "*");
  setTimeout(() => { removeEventListener("message", on); res({ error: "keine Antwort" }); }, o.wait);
})'''
SEQ = [0]


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def page(base, src=None, **extra):
    q = {'src': src or (base.replace('www.', 'cdn.') + PUB)}
    q.update(extra)
    return base + 'page?' + urllib.parse.urlencode(q)


def top(base, frame_url):
    return base + 'top?frame=' + urllib.parse.quote(frame_url, safe='')


MISSING = object()   # Feld anonymous weglassen (unklarer Wunsch)


def send(frame, url, purpose, anonymous=False, wait=8000):
    # H1-Vertragsabschluss: Standard ist der ausdrückliche Sitzungswunsch (False) wie bei den Aufrufern des Produkts für die
    # eigene Site; MISSING lässt das Feld weg (unklarer Wunsch → Ablehnung vor dem Abruf)
    r = {'url': url, 'method': 'GET', 'kadriPurpose': purpose}
    if anonymous is not MISSING:
        r['anonymous'] = anonymous
    try:
        return frame.evaluate(BRIDGE, {'req': r, 'wait': wait})
    except Exception as e:
        return {'error': 'evaluate: ' + str(e)[:80]}


def bridge_error(res):
    """Fehlerantwort des Produkts – nicht die eigene Zeitgrenze des Prüfers („keine Antwort“) und kein evaluate-Fehler."""
    e = res.get('error') if isinstance(res, dict) else None
    return isinstance(e, str) and bool(e) and not e.startswith('keine Antwort') and not e.startswith('evaluate')


def ready(frame, base, secs=25):
    """Testbrücke im Dokument erreichbar? (Inhaltsskript geladen – in eingebetteten Fenstern erst nach dem Video)"""
    t = time.time()
    while time.time() - t < secs:
        SEQ[0] += 1
        r = send(frame, base.replace('www.', 'cdn.') + 'videos/h1ping%d.mp4' % SEQ[0], '', True, 2500)
        if r.get('error') != 'keine Antwort' and not str(r.get('error', '')).startswith('evaluate'):
            return True
        time.sleep(0.5)
    return False


def frame_of(pg, needle, secs=20):
    t = time.time()
    while time.time() - t < secs:
        for f in pg.frames:
            if f != pg.main_frame and needle in (f.url or ''):
                return f
        time.sleep(0.3)
    return None


def measure(frame, base, ctx_label, purpose, anonymous=False):
    SEQ[0] += 1
    path = '/videos/h1c%d.mp4' % SEQ[0]
    i = len(S.LOG)
    res = send(frame, base.replace('www.', 'cdn.') + path[1:], purpose, anonymous)
    time.sleep(0.3)
    recs = S.since(i, path=path)
    return res, recs


def cookie_set(recs):
    return set(sum((r['cookies'] for r in recs), []))


# H1-Abschluss: Beobachter im Service Worker – belegt, dass ein Sitzungsauftrag Kadris Brücke ERREICHT hat und dort vor dem
# Abruf abgelehnt wurde (sonst wäre „null Anfragen beim Server“ nicht von einem nicht erreichten Aufrufpfad zu unterscheiden).
# Zusätzlicher onConnect-Hörer: protokolliert Zweck, Pfad und die Antworttypen des Produkts (Fehlertext), nie Inhalte.
OBS_ON = '''() => { if (self.__kadriObs) return true; self.__kadriObs = [];
  chrome.runtime.onConnect.addListener((p) => { if (p.name !== "kadri-xhr") return; const rec = { purpose: null, path: "", reply: [] }; self.__kadriObs.push(rec);
    const pm = p.postMessage.bind(p); p.postMessage = (m) => { rec.reply.push(m && m.t === "error" ? "error:" + m.msg : String(m && m.t)); return pm(m); };
    p.onMessage.addListener((m) => { if (m && m.t === "req") { rec.purpose = m.purpose; try { rec.path = new URL(m.url).pathname; } catch (e) {} } }); });
  return true; }'''
OBS = '(path) => (self.__kadriObs || []).filter((r) => r.path === path)'
SW = [None]


def observed(path):
    try:
        return SW[0].evaluate(OBS, path) if SW[0] else None
    except Exception:
        return None


def shadow_text(pg, needle, secs=6):
    t = time.time()
    while time.time() - t < secs:
        for f in pg.frames:
            try:
                if f.evaluate('(n) => { const h = document.querySelector("[data-kadri-test]"); return !!h && h.shadowRoot.textContent.includes(n); }', needle):
                    return True
            except Exception:
                pass
        time.sleep(0.3)
    return False


def bridge_matrix(pg):
    """Teil 1: jeder Zweck × jeder Kontext, Cookies beim Server."""
    contexts = [
        # (Bezeichnung, Hauptseite, Teilstring der Dokumentadresse des eingebetteten Fensters oder None, Basis der Ziele, Erstkontext?, erwartete Cookies)
        ('Hauptfenster https (Erstkontext)', page(HA), None, HA, True, ALL_HTTPS),
        ('Hauptfenster http (Erstkontext)', page(A), None, A, True, ALL_HTTP),
        ('iframe A unter fremder Hauptseite B (https)', top(HB, page(HA)), 'www.kadri-a.test:8443/page', HA, False, set()),
        ('iframe A unter fremder Hauptseite B (http)', top('http://www.kadri-b.test:8791/', page(A)), 'www.kadri-a.test:8791/page', A, False, set()),
        ('verschachtelt A→B→A (https)', top(HA, top(HB, page(HA))), 'www.kadri-a.test:8443/page', HA, False, set()),
        ('iframe derselben Site, andere Origin (https)', top(HA, page(HSUB, src=HCA + PUB)), 'sub.kadri-a.test:8443/page', HSUB, False, set()),
        ('opakes Hauptfenster (CSP sandbox, https)', page(HA, csp='1'), None, HA, False, set()),
    ]
    for label, url, sub, base, first, want in contexts:
        pg.goto(url)
        fr = frame_of(pg, sub) if sub else pg.main_frame
        if not fr or not ready(fr, base):
            invalid('P2-2 Brücke: ' + label + ' – Inhaltsskript/Testbrücke im Dokument nicht erreicht (Fall nicht prüfbar)', '')
            continue
        for p in SESSION + NOSESSION:
            res, recs = measure(fr, base, label, p, False)
            got = cookie_set(recs)
            report('Brücke %s Zweck "%s"' % (label, p), requests=len(recs), cookies=sorted(got), answer=res.get('status') or res.get('error'))
            if first and p in SESSION:
                check('P2-2 positiv: %s, Zweck %s → genau eine Anfrage mit den Cookies, die die Seite selbst erhielte %s' % (label, p, sorted(want)),
                      len(recs) == 1 and got == want, dict(requests=len(recs), cookies=sorted(got)))
            elif p == 'diagnose' and not first:
                check('P2-2: %s, Diagnose „mit Browsersitzung“ → keine Anfrage' % label, not recs, dict(requests=len(recs), cookies=sorted(got)))
            elif p in SESSION and not first:
                # H1-Abschluss: Sitzungsauftrag ohne Erstkontext → vor dem Abruf abgelehnt (bis 2068173: anonym ausgeführt)
                check('Vertrag: %s, Zweck "%s", Sitzungsauftrag → abgelehnt („keine Sitzung in diesem Kontext“), NULL Anfragen' % (label, p),
                      not recs and bridge_error(res) and 'keine Sitzung in diesem Kontext' in str(res.get('error')), dict(requests=len(recs), answer=res.get('error')))
                ares, arecs = measure(fr, base, label, p, True)
                check('P2-2: %s, Zweck "%s" ausdrücklich anonym → Anfrage ohne Cookies' % (label, p), len(arecs) == 1 and not cookie_set(arecs),
                      dict(requests=len(arecs), cookies=sorted(cookie_set(arecs))))
            else:
                # H1-Vertragsabschluss (Audit 619d387 #1): Zweck ohne Sitzungsvertrag mit Sitzungswunsch → abgelehnt, NULL
                # Anfragen (bis f561628: still anonym ausgeführt); ausdrücklich anonym → Anfrage ohne Cookies (Gegenprobe)
                check('Vertrag: %s, Zweck "%s" mit Sitzungswunsch → abgelehnt („Zweck ohne Sitzungsvertrag“, Fehlerart session), NULL Anfragen' % (label, p),
                      not recs and bridge_error(res) and 'Zweck ohne Sitzungsvertrag' in str(res.get('error')) and res.get('code') == 'session',
                      dict(requests=len(recs), answer=res.get('error'), code=res.get('code')))
                ares, arecs = measure(fr, base, label, p, True)
                check('P2-2: %s, Zweck "%s" ausdrücklich anonym → Anfrage ohne Cookies' % (label, p), len(arecs) == 1 and not cookie_set(arecs),
                      dict(requests=len(arecs), cookies=sorted(cookie_set(arecs))))
        if first:
            # H1-Vertragsabschluss: unklarer Wunsch (Feld fehlt, Zeichenkette "false", 0, null) → im echten Prelude nicht geraten,
            # im Hintergrund vor dem Abruf abgelehnt; Fehlerart session
            for lab, a in (('fehlt', MISSING), ('"false"', 'false'), ('0', 0), ('null', None)):
                res, recs = measure(fr, base, label, 'subtitle', a)
                check('Vertrag: %s, anonymous %s → „Sitzungswunsch unklar“, NULL Anfragen' % (label, lab),
                      not recs and bridge_error(res) and 'Sitzungswunsch unklar' in str(res.get('error')) and res.get('code') == 'session',
                      dict(requests=len(recs), answer=res.get('error'), code=res.get('code')))
        # Variante A/B der Diagnose (ausdrücklich anonym) bleibt überall möglich
        res, recs = measure(fr, base, label, 'diagnose', True)
        check('P2-2: %s, Diagnose ohne Sitzung (anonym) → Anfrage ohne Cookies' % label, len(recs) == 1 and not cookie_set(recs), dict(requests=len(recs), cookies=sorted(cookie_set(recs))))


def redirects(pg):
    """Teil 3a: Weiterleitungen einer angemeldeten Anfrage aus dem Erstkontext (https)."""
    pg.goto(page(HA))
    if not ready(pg.main_frame, HA):
        invalid('P2-2 Weiterleitung – Testbrücke nicht erreicht', ''); return
    # H1-NOGO N-H1-1: ein Schritt außerhalb von Site oder Schema der Freigabe wird nicht mehr gesendet (früher: gesendet,
    # aber ohne Cookies). want = None: Zielschritt NULL Anfragen, Aufrufer erhält nur einen Fehler ohne Status.
    cases = [
        ('https → http derselben Site (Herabstufung)', CA, ALL_HTTP, None),
        ('https → https fremde Site', 'https://cdn.kadri-b.test:8443/', set(), None),
        ('https → https derselben Site (Positivkontrolle)', HCA, ALL_HTTPS, ALL_HTTPS),
    ]
    for label, dest_base, native_like, want in cases:
        SEQ[0] += 1
        final = '/videos/h1r%d.mp4' % SEQ[0]
        start = HCA + 'r/h1r%d?to=%s' % (SEQ[0], urllib.parse.quote(dest_base + final[1:], safe=''))
        i = len(S.LOG)
        res = send(pg.main_frame, start, 'subtitle')
        time.sleep(0.4)
        first = S.since(i, path='/r/h1r%d' % SEQ[0])
        last = S.since(i, path=final)
        report('Weiterleitung ' + label, first=[sorted(r['cookies']) for r in first], final=[sorted(r['cookies']) for r in last])
        if want is None:
            if not first:
                invalid('P2-2 Weiterleitung ' + label + ' – erster Schritt nicht erreicht', dict(first=0)); continue
            check('P2-2 Weiterleitung %s: erster Schritt (dieselbe Site, https) mit Sitzung' % label, cookie_set(first) == ALL_HTTPS, sorted(cookie_set(first)))
            check('P2-2 Weiterleitung %s: Zielschritt nie gesendet (NULL Anfragen), Aufrufer erhält nur einen Fehler ohne Status' % label,
                  not last and bridge_error(res) and res.get('status') is None,
                  dict(final=len(last), status=res.get('status'), error=str(res.get('error'))[:80], body=len(str(res.get('text') or ''))))
            continue
        if not first or not last:
            invalid('P2-2 Weiterleitung ' + label + ' – Kette nicht erreicht', dict(first=len(first), final=len(last))); continue
        check('P2-2 Weiterleitung %s: erster Schritt (dieselbe Site, https) mit Sitzung' % label, cookie_set(first) == ALL_HTTPS, sorted(cookie_set(first)))
        check('P2-2 Weiterleitung %s: Zielschritt mit genau %s' % (label, sorted(want)), cookie_set(last) == want, sorted(cookie_set(last)))


def race(ctx, pg):
    """Teil 3b: Navigation, während die Anfrage in Kadris serialisierter Kopfphase wartet; Tabwechsel."""
    pg.goto(page(HA))
    if not ready(pg.main_frame, HA):
        invalid('P3-2 Navigation – Testbrücke nicht erreicht', ''); return
    SEQ[0] += 1
    hold, queued = '/videos/h1hold%d.mp4' % SEQ[0], '/videos/h1queued%d.mp4' % SEQ[0]
    i = len(S.LOG)
    # erste Anfrage hält die Kopfphase 5 s (Server antwortet spät), die zweite wartet in der Reihe
    pg.evaluate('''([a, b]) => { for (const u of [a, b]) postMessage({ kadriTestXhr: { id: u, url: u, method: "GET", kadriPurpose: "subtitle", anonymous: false } }, "*"); }''',
                [HCA + hold[1:] + '?hold=5000', HCA + queued[1:]])
    time.sleep(1.0)
    held = S.since(i, path=hold)
    pg.goto(page(HB))   # Dokument wechselt (andere Site), solange die zweite Anfrage noch wartet
    time.sleep(7)
    q = S.since(i, path=queued)
    report('Navigation während wartender Anfrage', held=len(held), queued=[sorted(r['cookies']) for r in q])
    if not held:
        invalid('P3-2 Navigation – erste Anfrage hielt die Kopfphase nicht (Fall nicht prüfbar)', ''); return
    check('P3-2 Navigation zwischen Port/Anfrage und Abruf: die wartende Anfrage des alten Dokuments geht nicht (oder ohne Cookies) hinaus',
          not q or not cookie_set(q), [sorted(r['cookies']) for r in q])
    # Tabwechsel: Hauptfenster A bleibt Erstkontext, auch wenn ein anderer Tab vorn ist; Tab B erhält keine Sitzung für A
    pa = pg
    pa.goto(page(HA))
    pb = ctx.new_page()
    pb.goto(page(HB))
    pb.bring_to_front()
    if not ready(pa.main_frame, HA) or not ready(pb.main_frame, HB):
        invalid('P3-2 Tabwechsel – Testbrücke nicht erreicht', ''); pb.close(); return
    res, recs = measure(pa.main_frame, HA, 'Tab A im Hintergrund', 'subtitle')
    check('P3-2 Tabwechsel: Hauptfenster A im Hintergrund-Tab bleibt Erstkontext (mit Sitzung, Positivkontrolle)', len(recs) == 1 and cookie_set(recs) == ALL_HTTPS, sorted(cookie_set(recs)))
    SEQ[0] += 1
    path = '/videos/h1tab%d.mp4' % SEQ[0]
    i = len(S.LOG)
    res = send(pb.main_frame, HCA + path[1:], 'subtitle')
    time.sleep(0.3)
    recs = S.since(i, path=path)
    # H1-Vertragsabschluss (Audit 619d387 #1): Sitzungswunsch aus Tab B an Site A → abgelehnt, NULL Anfragen (bis f561628:
    # still anonym ausgeführt); ausdrücklich anonym → Anfrage ohne Cookies
    check('Vertrag P3-2 Tabwechsel: Tab B (andere Site), Sitzungswunsch an Site A → abgelehnt („andere Site“), NULL Anfragen', not recs and bridge_error(res) and
          'Ziel außerhalb der Sitzungsgrenze (andere Site)' in str(res.get('error')) and res.get('code') == 'session', dict(requests=len(recs), answer=res.get('error')))
    SEQ[0] += 1
    path = '/videos/h1tab%d.mp4' % SEQ[0]
    i = len(S.LOG)
    send(pb.main_frame, HCA + path[1:], 'subtitle', True)
    time.sleep(0.3)
    recs = S.since(i, path=path)
    check('P3-2 Tabwechsel: Tab B (andere Site) → ausdrücklich anonyme Anfrage an Site A ohne Cookies', bool(recs) and not cookie_set(recs), sorted(cookie_set(recs)))
    pb.close()


def ui(pg):
    """Teil 2: echte Oberfläche – Untertitelsuche und „Hier speichern“ (Zwecke subtitle und browser-download)."""
    def open_and_act(label, url, frame_needle, base, want, refused=False):
        SEQ[0] += 1
        sub = '/subs/h1u%d.vtt' % SEQ[0]
        vid = '/videos/h1ui%d.mp4' % SEQ[0]
        cdn = base.replace('www.', 'cdn.')
        doc = page(base, src=cdn + vid[1:], sub=cdn + sub[1:])
        pg.goto(top(HB, doc) if frame_needle else doc)
        fr = frame_of(pg, frame_needle) if frame_needle else pg.main_frame
        if not fr:
            invalid('P2-2 UI ' + label + ' – eingebettetes Dokument fehlt', ''); return
        try:
            fr.wait_for_function('document.getElementById("v").currentTime > 0.5', timeout=20000)
        except Exception:
            invalid('P2-2 UI ' + label + ' – Video der Seite spielt nicht', ''); return
        if not real_tap(pg):
            invalid('P2-2 UI ' + label + ' – Kadri-Knopf nicht erreicht', ''); return
        # Kadris Player öffnet im Dokument, das den Knopf trägt (beim eingebetteten Fenster: Relais ins Hauptfenster)
        pf, t = None, time.time()
        while time.time() - t < 20 and not pf:
            for f in pg.frames:
                try:
                    if f.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); return !!h && !!h.shadowRoot.querySelector(".vv"); }'):
                        pf = f; break
                except Exception:
                    pass
            time.sleep(0.3)
        if not pf:
            invalid('P2-2 UI ' + label + ' – Player öffnet nicht', ''); return
        report('UI Player ' + label, playerIn='Hauptfenster' if pf == pg.main_frame else 'eingebettetes Fenster')
        fr = pf
        # Untertitelsuche über die Oberfläche (findet die Adresse in den Daten der Seite und lädt sie über die Brücke)
        i = len(S.LOG)
        fr.evaluate('() => { const r = document.querySelector("[data-kadri-test]").shadowRoot; r.querySelector(".vp").classList.add("ctl"); const b = r.querySelector("button[aria-label=Untertitel]"); if (b) b.click(); }')
        t = time.time()
        while time.time() - t < 12 and not [r for r in S.since(i, path=sub) if r['origin'] == 'none']:
            time.sleep(0.3)
        subs = [r for r in S.since(i, path=sub)]
        obs = observed(sub)
        report('UI Untertitel ' + label, requests=len(subs), cookies=sorted(cookie_set(subs)), bridge=obs)
        if refused:
            # H1-Abschluss: Sitzungsauftrag aus dem eingebetteten Fenster → vor dem Abruf abgelehnt (bis 2068173: anonym)
            if not obs or not any(r['purpose'] == 'subtitle' for r in obs):
                invalid('P2-2 UI Untertitel ' + label + ' – Untertitelauftrag erreichte die Brücke nicht (Aufrufpfad nicht belegt)', obs)
            else:
                check('Vertrag UI Untertitel %s: Sitzungsauftrag erreicht die Brücke, abgelehnt („keine Sitzung in diesem Kontext“), NULL Anfragen beim Server' % label,
                      not subs and all(r['reply'] == ['error:nicht erlaubt: keine Sitzung in diesem Kontext'] for r in obs if r['purpose'] == 'subtitle'), dict(requests=len(subs), bridge=obs))
        elif not subs:
            invalid('P2-2 UI Untertitel ' + label + ' – Untertitelsuche lud die Datei nicht (Aufrufpfad nicht erreicht)', '')
        else:
            check('P2-2 UI Untertitel %s: Cookies beim Server = %s' % (label, sorted(want)), cookie_set(subs) == want, sorted(cookie_set(subs)))
        fr.evaluate('() => { const r = document.querySelector("[data-kadri-test]").shadowRoot; const m = r.querySelector(".vmenu.on"); if (m) m.classList.remove("on"); }')
        # „Hier speichern“ (Laden über den Browser, Zweck browser-download): ⬇ im Player, dann der Eintrag
        i = len(S.LOG)
        fr.evaluate('() => { const r = document.querySelector("[data-kadri-test]").shadowRoot; r.querySelector(".vp").classList.add("ctl"); const b = r.querySelector("button[aria-label^=Herunterladen]"); if (b) b.click(); }')
        picked = False
        t = time.time()
        while time.time() - t < 10 and not picked:
            picked = fr.evaluate('() => { const r = document.querySelector("[data-kadri-test]").shadowRoot; const b = Array.from(r.querySelectorAll(".vmenu.on .vmi")).find((x) => x.firstChild && (x.getAttribute("aria-label") || (x.querySelector("span > span") || x.firstChild).textContent) === "Mit deiner Anmeldung speichern"); if (b) b.click(); return !!b; }')
            if not picked:
                time.sleep(0.4)
        toasted = shadow_text(pg, 'Download nicht zulässig (in diesem Kontext – kein Abruf)') if refused else False
        time.sleep(3)
        dl = [r for r in S.since(i, path=vid) if not r['range']]
        obs = observed(vid)
        report('UI Hier speichern ' + label, picked=picked, requests=len(dl), cookies=sorted(cookie_set(dl)), bridge=obs, toast=toasted)
        if refused:
            # H1-Abschluss: Ablehnung vor dem Abruf, kein Ersatzweg über die Seite, verständlicher Hinweis in der Oberfläche
            if not picked or not obs or not any(r['purpose'] == 'browser-download' for r in obs):
                invalid('P2-2 UI „Hier speichern“ ' + label + ' – Eintrag oder Brücke nicht erreicht', dict(picked=picked, bridge=obs))
            else:
                allv = [r for r in S.since(i, path=vid)]
                check('Vertrag UI „Hier speichern“ %s: Sitzungsauftrag abgelehnt, NULL Anfragen (auch kein Ersatzabruf über die Seite)' % label,
                      not allv and all(r['reply'] == ['error:nicht erlaubt: keine Sitzung in diesem Kontext'] for r in obs if r['purpose'] == 'browser-download'),
                      dict(requests=len(allv), bridge=obs))
                check('Vertrag UI „Hier speichern“ %s: Hinweis „Download nicht zulässig (in diesem Kontext – kein Abruf)“ sichtbar' % label, toasted, toasted)
        elif not picked or not dl:
            invalid('P2-2 UI „Hier speichern“ ' + label + ' – Eintrag oder Abruf nicht erreicht', dict(picked=picked, requests=len(dl)))
        else:
            check('P2-2 UI „Hier speichern“ %s: Cookies beim Server = %s' % (label, sorted(want)), cookie_set(dl) == want, sorted(cookie_set(dl)))
        fr.evaluate('() => { const r = document.querySelector("[data-kadri-test]").shadowRoot; const b = r.querySelector(".vp button[aria-label=Schließen]"); if (b) b.click(); }')
        time.sleep(0.8)
    open_and_act('Hauptfenster https (Positivkontrolle)', None, None, HA, ALL_HTTPS)
    open_and_act('iframe A unter fremder Hauptseite B (https)', None, 'www.kadri-a.test:8443/page', HA, set(), refused=True)


def cookie_modes(p, ext_args):
    """Teil 4: Drittanbieter-Cookie-Sperre und partitionierte Cookies (CHIPS), eigenes Profil."""
    import tempfile
    d = tempfile.mkdtemp(prefix='kadri-h1-3pc-')
    os.makedirs(os.path.join(d, 'Default'), exist_ok=True)
    with open(os.path.join(d, 'Default', 'Preferences'), 'w') as f:
        json.dump({'profile': {'cookie_controls_mode': 1, 'block_third_party_cookies': True}}, f)
    ctx, sw, _ = launch(p, user_dir=d, extra_args=ext_args)
    try:
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        ctx.add_cookies([{'name': 'nonesec', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'None', 'secure': True}])
        # Partitioniertes Cookie im Drittkontext setzen: iframe A unter B lädt /setck mit part=1 (eigener Abruf des iframes)
        pg.goto(top(HB, page(HA)))
        fr = frame_of(pg, 'www.kadri-a.test:8443/page')
        if fr:
            try:
                fr.evaluate('() => fetch("/setck?name=part&part=1", { credentials: "include" }).then((r) => r.text())')
            except Exception:
                pass
        # Bezug: was schickt der Browser selbst aus dem iframe (gesperrte Drittanbieter-Cookies, eigene Partition)?
        SEQ[0] += 1
        ref = '/videos/h1nat%d.mp4' % SEQ[0]
        i = len(S.LOG)
        if fr:
            try:
                fr.evaluate('(u) => fetch(u, { credentials: "include" }).then((r) => r.status)', HA + ref[1:])
            except Exception:
                pass
        time.sleep(0.3)
        nat = cookie_set(S.since(i, path=ref))
        report('Drittanbieter-Sperre/CHIPS: Cookies des iframes selbst (Bezug)', cookies=sorted(nat))
        blocked = 'nonesec' not in nat
        partitioned = 'part' in nat
        if not fr or not ready(fr, HA):
            invalid('P2-2 Drittanbieter-Sperre/CHIPS – Testbrücke im iframe nicht erreicht', '')
            return
        res, recs = measure(fr, HA, 'iframe 3PC', 'subtitle')
        ares, arecs = measure(fr, HA, 'iframe 3PC ausdrücklich anonym', 'subtitle', True)
        if blocked:
            # H1-Abschluss: Sitzungsauftrag aus dem iframe → abgelehnt (bis 2068173: anonym ausgeführt); ausdrücklich anonym: ohne Cookies
            check('Vertrag Drittanbieter-Cookies gesperrt: Sitzungsauftrag aus dem iframe abgelehnt, NULL Anfragen', not recs and bridge_error(res) and
                  'keine Sitzung in diesem Kontext' in str(res.get('error')), dict(requests=len(recs), answer=res.get('error')))
            check('P2-2 Drittanbieter-Cookies gesperrt: ausdrücklich anonyme Anfrage aus dem iframe ohne Cookies', bool(arecs) and not cookie_set(arecs), sorted(cookie_set(arecs)))
        else:
            invalid('P2-2 Drittanbieter-Sperre im Testprofil nicht wirksam (Browser schickt nonesec) – ungeprüft', sorted(nat))
        if partitioned:
            check('P2-2 partitioniertes Cookie (Partition B) aus dem iframe: Kadri sendet es nicht', bool(arecs) and 'part' not in cookie_set(recs + arecs), sorted(cookie_set(recs + arecs)))
        else:
            invalid('P2-2 partitioniertes Cookie im iframe nicht gesetzt/gesendet (CHIPS nicht reproduziert) – ungeprüft', sorted(nat))
        # Erstkontext A: Sitzung weiterhin vorhanden (Positivkontrolle), die Partition B gehört nicht dazu
        pg.goto(page(HA))
        if ready(pg.main_frame, HA):
            res, recs = measure(pg.main_frame, HA, 'Erstkontext 3PC', 'subtitle')
            got = cookie_set(recs)
            report('Drittanbieter-Sperre/CHIPS: Kadri im Erstkontext A', cookies=sorted(got))
            check('P2-2 Erstkontext bei Drittanbieter-Sperre: Sitzung (nonesec) bleibt, ohne das partitionierte Cookie der Partition B', len(recs) == 1 and 'nonesec' in got and 'part' not in got, sorted(got))
        else:
            invalid('P2-2 Erstkontext bei Drittanbieter-Sperre – Testbrücke nicht erreicht', '')
    finally:
        ctx.close()


def main():
    S.start()
    args = ['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1', '--ignore-certificate-errors', '--no-proxy-server']
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=args)
            SW[0] = sw
            try:
                if not sw or not sw.evaluate(OBS_ON):
                    invalid('Beobachter im Service Worker nicht installiert', '')
                ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                                 {'name': 'strict', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'Strict'},
                                 {'name': 'nonesec', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'None', 'secure': True}])
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                bridge_matrix(pg)
                redirects(pg)
                race(ctx, pg)
                ui(pg)
                rules = sw.evaluate('() => chrome.declarativeNetRequest.getSessionRules()') if sw else []
                temp = [r['id'] for r in rules if 1000 <= r['id'] <= 900000 or r['id'] == 81]
                strip = [r for r in rules if r['id'] == 80]
                check('danach keine hängenden Ausnahmen (keine temporären Regeln, keine Regel 81, Regel 80 ohne Ausnahme)',
                      not temp and strip and not strip[0]['condition'].get('excludedRequestDomains'), dict(temp=temp))
            finally:
                ctx.close()
            cookie_modes(p, args)
    finally:
        S.stop()
    done()


if __name__ == '__main__':
    main()
    shutdown()
    raise SystemExit(exit_code())
