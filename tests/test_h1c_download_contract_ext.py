"""H1-Vertragsabschluss (Audit 619d387) – echter Browsernachweis für „Hier speichern“ (Zweck browser-download).

Ungepackte TESTFASSUNG (KADRI_EXT), echter Service Worker, echte Server (tests/auth_probe_servers.py: https 8443,
selbstsigniert), Hosts *.kadri-a.test / *.kadri-b.test / *.eu.org → 127.0.0.1. Synthetische Cookies nur für diese
lokalen Testdomains (Server protokolliert nur Cookie-NAMEN). Bedienung über die echte Oberfläche: Kadri-Knopf (echter
Tipp), Player, ⬇, Eintrag „Hier speichern“.

Gemessen wird beim Server, je Fall getrennt nach Startadresse und Zieladresse (nur Anfragen OHNE Range – die Wiedergabe
der Seite und des Players fragt mit Range; Kadris Download und ein Abruf über die Seite ohne):
  start   Anfragen an die Adresse, die „Hier speichern“ lädt
  target  Anfragen an das Ziel einer Weiterleitung (nur Fall Weiterleitung)
  page    davon mit Origin der Seite (= ein Ersatzabruf über die Seite, fetch credentials include) – muss immer 0 sein
Dazu: Hinweistexte des Players (alle während des Falls gezeigten), Download-Ereignisse des Browsers, Antworttypen des
Hintergrunds (Beobachter im Service Worker; nur Zweck, Pfad, Antworttyp und Fehlertext/-art, nie Inhalte). Der Beobachter
hört NACH dem Hintergrund zu, der das Feld anonymous mit der wirksamen Betriebsart überschreibt: effAnon ist die
Entscheidung des Hintergrunds (true = ohne Sitzung), nicht der Wunsch des Aufrufers. Der Wunsch folgt aus dem Ergebnis:
„keine Sitzung in diesem Kontext“ entsteht nur bei Sitzungswunsch; eine erfolgreiche anonyme Anfrage an eine fremde Site
nur bei ausdrücklich anonymem Wunsch (Sitzungswunsch an fremde Site → Ablehnung „andere Site“).

Fälle:
  1 Sitzung erlaubt (Hauptfenster A, Datei auf cdn.A): eine Anfrage mit Cookies, Datei gespeichert.
  2 Anonym erlaubt (Hauptfenster A, Datei auf cdn.B): eine Anfrage OHNE Cookies, Datei gespeichert (ausdrücklich anonym).
  3 Gleiche Site laut Heuristik, fremd laut PSL (a.eu.org → b.eu.org): Aufrufer und Hintergrund entscheiden gleich
    (anonym), eine Anfrage ohne Cookies, gespeichert – nie „Ablehnung“ und nie Sitzung.
  4 Sitzungswunsch abgelehnt (Player im iframe A unter fremder Hauptseite B): NULL Anfragen, Hinweis „nicht zulässig“.
  5 Schutzfehler vor dem Abruf (Regelphase scheitert, im Service Worker der Testfassung gezielt eingespeist): NULL Anfragen,
    Hinweis „abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)“, kein Ersatzabruf über die Seite.
  6 Rücksetzfehler nach dem Abruf (genau ein Rücksetzaufruf scheitert): genau EINE Anfrage (die geschützte), Ergebnis
    verworfen (kein Download), Hinweis „Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)“, kein zweiter Abruf.
  7 Weiterleitung A → B bei Sitzung: Start 1, Ziel 0, Hinweis „Weiterleitung … gesperrt“, kein Ersatzabruf über die Seite.
Nicht erreichte Startvoraussetzungen sind UNGÜLTIG, nie PASS.

  KADRI_EXT=<dist/test> python3 tests/test_h1c_download_contract_ext.py"""
import json, time, urllib.parse

import auth_probe_servers as S
from common import R, check, done, exit_code, invalid, launch, real_tap, shutdown, sync_playwright

HA, HCA = 'https://www.kadri-a.test:8443/', 'https://cdn.kadri-a.test:8443/'
HB, HCB = 'https://www.kadri-b.test:8443/', 'https://cdn.kadri-b.test:8443/'
EUA, EUB = 'https://a.eu.org:8443/', 'https://b.eu.org:8443/'
ALL_HTTPS = {'lax', 'strict', 'nonesec'}
SEQ = [0]

OBS_ON = '''() => { if (self.__kadriObs) return true; self.__kadriObs = [];
  chrome.runtime.onConnect.addListener((p) => { if (p.name !== "kadri-xhr") return; const rec = { purpose: null, path: "", effAnon: null, reply: [] }; self.__kadriObs.push(rec);
    const pm = p.postMessage.bind(p); p.postMessage = (m) => { if (m && m.t !== "chunk" && m.t !== "prog") rec.reply.push(m && m.t === "error" ? "error:" + m.msg + "|" + m.code : String(m && m.t)); return pm(m); };
    p.onMessage.addListener((m) => { if (m && m.t === "req") { rec.purpose = m.purpose; rec.effAnon = m.anonymous; try { rec.path = new URL(m.url).pathname; } catch (e) {} } }); });
  return true; }'''
OBS = '(path) => (self.__kadriObs || []).filter((r) => r.path === path)'

# Fehlereinspeisung im Service Worker der Testfassung (Ersatz des API-Aufrufs zur Laufzeit, nur in diesem Prüfprofil):
#  setup: jede Regeländerung, die eine temporäre Regel (≥ 1000) oder die Sitzungsausnahme (Regel 80 mit Ausnahmen) setzt,
#         scheitert – die Regelphase vor dem Abruf kann nicht hergestellt werden;
#  reset: GENAU EIN Rücksetzaufruf scheitert (reine Entfernung temporärer Regeln oder Regel 80 ohne Ausnahmen, ohne neue
#         temporäre Regeln) – das Zurücksetzen nach dem Abruf.
INJECT = '''(mode) => { const dnr = chrome.declarativeNetRequest; if (!self.__origUpd) self.__origUpd = dnr.updateSessionRules.bind(dnr);
  self.__injMode = mode; self.__injLeft = mode === "reset" ? 1 : 1e9; self.__injHits = 0;
  dnr.updateSessionRules = (o) => { const rm = (o && o.removeRuleIds) || [], add = (o && o.addRules) || [];
    const setup = add.some((r) => r.id >= 1000 || (r.id === 80 && r.condition && r.condition.excludedRequestDomains));
    const reset = !add.some((r) => r.id >= 1000) && (rm.some((id) => id >= 1000) || add.some((r) => r.id === 80 && !(r.condition && r.condition.excludedRequestDomains)));
    if (self.__injLeft > 0 && ((self.__injMode === "setup" && setup) || (self.__injMode === "reset" && reset))) {
      self.__injLeft--; self.__injHits++; return Promise.reject(new Error("Prüfprofil: Regeländerung abgelehnt")); }
    return self.__origUpd(o); };
  return true; }'''
UNINJECT = '() => { self.__injMode = ""; self.__injLeft = 0; return self.__injHits || 0; }'
TEMP = '() => chrome.declarativeNetRequest.getSessionRules().then((r) => r.filter((x) => (x.id >= 1000 && x.id <= 900000) || x.id === 81 || (x.id === 80 && x.condition.excludedRequestDomains)).length)'

# alle Hinweise des Players während eines Falls sammeln (der Hinweis wechselt: „Download startet …“, dann das Ergebnis)
TOAST_ON = '''() => { const h = document.querySelector("[data-kadri-test]"); if (!h) return false; const t = h.shadowRoot.querySelector(".toast");
  if (!t) return false; window.__kt = []; if (window.__ktObs) window.__ktObs.disconnect();
  const note = () => { const s = t.textContent; if (s && window.__kt[window.__kt.length - 1] !== s) window.__kt.push(s); };
  window.__ktObs = new MutationObserver(note); window.__ktObs.observe(t, { childList: true, characterData: true, subtree: true }); note(); return true; }'''


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def page(base, src):
    return base + 'page?' + urllib.parse.urlencode({'src': src})


def top(base, frame_url):
    return base + 'top?frame=' + urllib.parse.quote(frame_url, safe='')


def frame_of(pg, needle, secs=20):
    t = time.time()
    while time.time() - t < secs:
        for f in pg.frames:
            if f != pg.main_frame and needle in (f.url or ''):
                return f
        time.sleep(0.3)
    return None


def cookie_set(recs):
    return set(sum((r['cookies'] for r in recs), []))


def player_frame(pg, secs=20):
    t = time.time()
    while time.time() - t < secs:
        for f in pg.frames:
            try:
                if f.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); return !!h && !!h.shadowRoot.querySelector(".vv"); }'):
                    return f
            except Exception:
                pass
        time.sleep(0.3)
    return None


def hier_speichern(fr, secs=12, entry='Mit deiner Anmeldung speichern'):
    fr.evaluate('() => { const r = %s; r.querySelector(".vp").classList.add("ctl"); const b = r.querySelector("button[aria-label^=Herunterladen]"); if (b) b.click(); }' % R)
    t = time.time()
    while time.time() - t < secs:
        if fr.evaluate('() => { const b = Array.from(%s.querySelectorAll(".vmenu.on .vmi")).find((x) => x.firstChild && (x.getAttribute("aria-label") || (x.querySelector("span > span") || x.firstChild).textContent) === "%s"); if (b) b.click(); return !!b; }' % (R, entry)):
            return True
        time.sleep(0.4)
    return False


def toasts(fr):
    try:
        return fr.evaluate('() => window.__kt || []')
    except Exception:
        return []


def run_case(ctx, pg, sw, name, doc, start, target=None, frame_needle=None, inject=None, settle=6.0, entry='Mit deiner Anmeldung speichern', names=None):
    """Ein Fall über die echte Oberfläche. Liefert Messwerte oder None (Startvoraussetzung nicht erreicht → UNGÜLTIG)."""
    downloads = []
    on_dl = lambda d: downloads.append(d.suggested_filename)
    pg.on('download', on_dl)
    try:
        pg.goto(doc)
        fr = frame_of(pg, frame_needle) if frame_needle else pg.main_frame
        if not fr:
            invalid('%s – eingebettetes Dokument fehlt' % name, ''); return None
        try:
            fr.wait_for_function('document.getElementById("v").currentTime > 0.5', timeout=20000)
        except Exception:
            invalid('%s – Video der Seite spielt nicht' % name, ''); return None
        if not real_tap(pg):
            invalid('%s – Kadri-Knopf nicht erreicht' % name, ''); return None
        pf = player_frame(pg)
        if not pf:
            invalid('%s – Player öffnet nicht' % name, ''); return None
        try:
            pf.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.currentTime > 0.3; }' % R, timeout=20000)
        except Exception:
            pass
        time.sleep(0.8)
        if not pf.evaluate(TOAST_ON):
            invalid('%s – Hinweisfeld des Players nicht gefunden' % name, ''); return None
        if inject:
            sw.evaluate(INJECT, inject)
        sp, tp = urllib.parse.urlsplit(start).path, urllib.parse.urlsplit(target).path if target else None
        i = len(S.LOG)
        picked = hier_speichern(pf, entry=entry)
        if names is not None:   # Namen aller Einträge des Blatts (nach dem Tipp ist es zu, die Einträge stehen noch da)
            names += pf.evaluate('() => Array.from(%s.querySelectorAll(".vmenu .vmi")).map((x) => x.getAttribute("aria-label") || (x.querySelector("span > span") || x).textContent)' % R)
        time.sleep(settle)
        hits = sw.evaluate(UNINJECT) if inject else 0
        srecs = [r for r in S.since(i, path=sp) if not r['range']]
        trecs = [r for r in S.since(i, path=tp) if not r['range']] if tp else []
        all_t = S.since(i, path=tp) if tp else []
        page_recs = [r for r in srecs + trecs if r['origin'] == 'page']
        obs = sw.evaluate(OBS, sp) or []
        obs = [o for o in obs if o.get('purpose') == 'browser-download']
        m = dict(picked=picked, start=len(srecs), start_cookies=sorted(cookie_set(srecs)), start_origin=sorted({r['origin'] for r in srecs}),
                 target=len(trecs), target_any=len(all_t), page=len(page_recs), downloads=len(downloads), toasts=toasts(pf),
                 bridge=obs, injected=hits, player='Hauptfenster' if pf == pg.main_frame else 'eingebettetes Fenster')
        report('Hier speichern ' + name, **m)
        pf.evaluate('() => { const r = %s; const b = r.querySelector(".vp button[aria-label=Schließen]"); if (b) b.click(); }' % R)
        time.sleep(0.8)
        if not picked:
            invalid('%s – Eintrag „Hier speichern“ nicht erreicht' % name, m); return None
        if not obs and names is None:
            invalid('%s – Auftrag browser-download erreichte die Brücke nicht (Aufrufpfad nicht belegt)' % name, m); return None
        return m
    finally:
        pg.remove_listener('download', on_dl)


def nid(prefix):
    SEQ[0] += 1
    return '%s%d' % (prefix, SEQ[0])


def main():
    S.start()
    args = ['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1, MAP *.eu.org 127.0.0.1',
            '--ignore-certificate-errors', '--no-proxy-server']
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=args)
            try:
                if not sw or not sw.evaluate(OBS_ON):
                    invalid('Beobachter im Service Worker nicht installiert', ''); return
                ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                                 {'name': 'strict', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'Strict'},
                                 {'name': 'nonesec', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'None', 'secure': True},
                                 {'name': 'bck', 'value': '1', 'domain': '.kadri-b.test', 'path': '/', 'sameSite': 'None', 'secure': True},
                                 {'name': 'euck', 'value': '1', 'domain': 'b.eu.org', 'path': '/', 'sameSite': 'None', 'secure': True}])
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()

                # 1 Sitzung erlaubt
                v = HCA + 'videos/%s.mp4' % nid('h1c-sess')
                m = run_case(ctx, pg, sw, '1 Sitzung (Hauptfenster A, Datei cdn.A)', page(HA, v), v)
                if m:
                    check('1 Hier speichern Sitzung: Start genau 1 Anfrage mit den Cookies der Seite %s, kein Abruf über die Seite' % sorted(ALL_HTTPS),
                          m['start'] == 1 and set(m['start_cookies']) == ALL_HTTPS and m['page'] == 0, m)
                    check('1 Hier speichern Sitzung: Datei gespeichert (Download-Ereignis), Hinweis „Gespeichert in Downloads“',
                          m['downloads'] == 1 and any(t.startswith('Gespeichert in Downloads') for t in m['toasts']), m)
                    check('1 Hier speichern Sitzung: Hintergrund entscheidet Sitzung (effAnon false), antwortet head/done',
                          all(o['effAnon'] is False for o in m['bridge']) and any('done' in o['reply'] for o in m['bridge']), m['bridge'])

                # 2 Anonym erlaubt (fremde Site)
                v = HCB + 'videos/%s.mp4' % nid('h1c-anon')
                # Seit 1.12.38 bietet das Blatt „Mit deiner Anmeldung“ nur noch für die eigene Site an; eine fremde lädt „Im Browser“, immer anonym
                names = []; m = run_case(ctx, pg, sw, '2 anonym (Hauptfenster A, Datei cdn.B)', page(HA, v), v, entry='Im Browser herunterladen', names=names)
                if m:
                    check('2 fremde Site: „Mit deiner Anmeldung speichern“ nicht angeboten, kein Auftrag mit Sitzung über die Brücke',
                          'Im Browser herunterladen' in names and not any('Anmeldung' in x or x == 'Hier speichern' for x in names) and not m['bridge'], [names, m['bridge']])
                    check('2 fremde Site, „Im Browser“: alle Anfragen OHNE Cookies (auch nicht bck von B), kein Abruf über die Seite',
                          m['start'] >= 1 and not m['start_cookies'] and m['page'] == 0, m)
                    check('2 fremde Site, „Im Browser“: genau eine Datei', m['downloads'] == 1, m)

                # 3 eu.org: Heuristik „gleiche Site“, PSL „fremd“ → Aufrufer entscheidet wie der Hintergrund (anonym)
                v = EUB + 'videos/%s.mp4' % nid('h1c-eu')
                names = []; m = run_case(ctx, pg, sw, '3 a.eu.org → b.eu.org', page(EUA, v), v, entry='Im Browser herunterladen', names=names)
                if m:
                    check('3 a.eu.org → b.eu.org: gilt als fremd (PSL im Inhaltsskript, wie der Hintergrund) – „Mit deiner Anmeldung speichern“ nicht angeboten',
                          'Im Browser herunterladen' in names and not any('Anmeldung' in x or x == 'Hier speichern' for x in names) and not m['bridge'], [names, m['bridge']])
                    check('3 a.eu.org → b.eu.org, „Im Browser“: ohne Cookies (euck nicht gesendet), genau eine Datei',
                          m['start'] >= 1 and not m['start_cookies'] and m['page'] == 0 and m['downloads'] == 1, m)

                # 4 Sitzungswunsch abgelehnt (Player im iframe A unter fremder Hauptseite B)
                v = HCA + 'videos/%s.mp4' % nid('h1c-ifr')
                m = run_case(ctx, pg, sw, '4 iframe A unter B (Sitzungswunsch)', top(HB, page(HA, v)), v, frame_needle='www.kadri-a.test:8443/page')
                if m:
                    if m['player'] != 'eingebettetes Fenster':
                        invalid('4 Player öffnete nicht im eingebetteten Fenster (Fall nicht prüfbar)', m)
                    else:
                        check('4 Hier speichern iframe: Sitzungswunsch vor dem Abruf abgelehnt (Fehlerart session), Start NULL Anfragen, kein Ersatzabruf',
                              m['start'] == 0 and m['page'] == 0 and all(o['reply'] == ['error:nicht erlaubt: keine Sitzung in diesem Kontext|session'] for o in m['bridge']), m)
                        check('4 Hier speichern iframe: Hinweis „Download nicht zulässig (in diesem Kontext – kein Abruf)“, kein Download',
                              'Download nicht zulässig (in diesem Kontext – kein Abruf)' in m['toasts'] and m['downloads'] == 0, m)

                # 5 Schutzfehler vor dem Abruf
                v = HCA + 'videos/%s.mp4' % nid('h1c-prot')
                m = run_case(ctx, pg, sw, '5 Schutzfehler in der Regelphase', page(HA, v), v, inject='setup')
                if m:
                    if not m['injected']:
                        invalid('5 Fehlereinspeisung griff nicht (Fall nicht prüfbar)', m)
                    else:
                        check('5 Hier speichern Schutzfehler: Start NULL Anfragen (weder geschützt noch über die Seite)', m['start'] == 0 and m['page'] == 0, m)
                        check('5 Hier speichern Schutzfehler: Hintergrund meldet Fehlerart protection',
                              all(any(x.startswith('error:') and x.endswith('|protection') for x in o['reply']) for o in m['bridge']), m['bridge'])
                        check('5 Hier speichern Schutzfehler: Hinweis „Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)“, kein Download',
                              'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)' in m['toasts'] and m['downloads'] == 0, m)

                # 6 Rücksetzfehler nach dem Abruf
                v = HCA + 'videos/%s.mp4' % nid('h1c-rst')
                m = run_case(ctx, pg, sw, '6 Rücksetzfehler nach dem Abruf', page(HA, v), v, inject='reset')
                if m:
                    if m['injected'] != 1:
                        invalid('6 Fehlereinspeisung griff nicht genau einmal (%s)' % m['injected'], m)
                    else:
                        check('6 Hier speichern Rücksetzfehler: genau EINE Anfrage (die geschützte, mit Sitzung), kein zweiter Abruf, keiner über die Seite',
                              m['start'] == 1 and set(m['start_cookies']) == ALL_HTTPS and m['page'] == 0, m)
                        check('6 Hier speichern Rücksetzfehler: Fehlerart protection, Ergebnis verworfen (kein head/done an den Aufrufer)',
                              all(o['reply'] == ['error:Schutzregeln konnten nicht zurückgesetzt werden|protection'] for o in m['bridge']), m['bridge'])
                        check('6 Hier speichern Rücksetzfehler: Hinweis „Download Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)“, kein Download',
                              'Download Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)' in m['toasts'] and m['downloads'] == 0, m)

                # 7 Weiterleitung A → B bei Sitzung
                fin = HCB + 'videos/%s.mp4' % nid('h1c-fin')
                v = HCA + 'r/%s?to=%s' % (nid('h1c-r'), urllib.parse.quote(fin, safe=''))
                m = run_case(ctx, pg, sw, '7 Weiterleitung cdn.A → cdn.B (Sitzung)', page(HA, v), v, target=fin)
                if m:
                    check('7 Hier speichern Weiterleitung: Start genau 1 Anfrage (mit Sitzung), Ziel NULL Anfragen ohne Range, kein Abruf über die Seite',
                          m['start'] == 1 and set(m['start_cookies']) == ALL_HTTPS and m['target'] == 0 and m['page'] == 0, m)
                    check('7 Hier speichern Weiterleitung: Fehlerart boundary, Hinweis „Download fehlgeschlagen (Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt)“, kein Download',
                          all(any(x.endswith('|boundary') for x in o['reply']) for o in m['bridge']) and
                          'Download fehlgeschlagen (Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt)' in m['toasts'] and m['downloads'] == 0, m)

                time.sleep(1)
                check('am Ende keine temporären Regeln und keine Sitzungsausnahme (Grundstellung)', sw.evaluate(TEMP) == 0, sw.evaluate(TEMP))
            finally:
                ctx.close()
    finally:
        S.stop()
    done()


if __name__ == '__main__':
    main()
    shutdown()
    raise SystemExit(exit_code())
