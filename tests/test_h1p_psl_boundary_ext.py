"""H1 A2-1 – Sitzungsgrenze bei eingebetteten öffentlichen Endungen, gemessen beim Server JE SCHRITT (echter Browser).

Befund (Re-Audit eb50d21, A2-1): Die Site einer angemeldeten Anfrage kommt aus der PSL (pslBase), die DNR-Bedingungen
requestDomains/excludedRequestDomains vergleichen aber per Domain-Suffix. Eine Sitzung von www.amazonaws.com (Site
amazonaws.com) folgte deshalb einer Weiterleitung zu evil.s3.amazonaws.com – laut PSL eine ANDERE Site – und sendete dort
die Anmeldung des Ziels (host-only Cookies, hinterlegte HTTP-Anmeldung).

Vertrag nach der Korrektur:
  - Kein Schritt einer angemeldeten Anfrage erreicht einen Host, dessen PSL-Site von der Sitzungs-Site abweicht – auch nicht
    unter eingebetteten öffentlichen Endungen (s3.amazonaws.com, *.compute.amazonaws.com, us-east-1.amazonaws.com,
    global.ssl.fastly.net, os.hedmark.no, IDN-Endungen), nicht nach erlaubten Schritten, nicht mit Challenge (401), nicht mit
    abschließendem Punkt oder Großschreibung. Beim gesperrten Ziel kommt NULL an; der Aufrufer erhält nur einen Fehler.
  - Gleiche Site (cdn.amazonaws.com, cdn.fastly.net) bleibt mit Sitzung erreichbar (Positivkontrollen).
  - H1-Abschluss (Vertrag, Produktentscheidung): Dokumente direkt auf einer öffentlichen Endung (github.io,
    s3.amazonaws.com) haben keine darstellbare Sitzungsgrenze. Ein Sitzungsauftrag (anonymous false, Zweck mit
    Sitzungsvertrag) wird dort JE ZWECK vor dem ersten Abruf abgelehnt – NULL Anfragen bei jedem Schritt, auch zum eigenen
    Host; kein anonymer Ersatz. Ausdrücklich anonyme Aufträge laufen nach dem anonymen Vertrag (ohne Cookies und ohne
    Authorization, Weiterleitung gefolgt). (Bis 2068173: Sitzungsauftrag lief dort anonym – Originalprüfer g1/g1b.)
  - Ziel ist der reine Namensknoten eines Platzhalters (compute.amazonaws.com): Sitzungsauftrag abgelehnt, ausdrücklich
    anonym möglich.
  - Während der Kopfphase steht Regel 85 (block, nur Kadris eigene Anfragen); danach Grundstellung.

Echter Chromium mit der ungepackten Testfassung (KADRI_EXT, background.js byte-gleich mit dist/chrome), echte lokale Server
(tests/h1n_hop_servers.py), alle Hosts per --host-resolver-rules auf 127.0.0.1, nur synthetische Zugangsdaten (kadri:kadri)
und Cookies mit Wert 1. Ausgabe nur Anzahl Anfragen je Schritt, Methode, Cookie-NAMEN, Authorization ja/nein.
Jeder Sperrfall hat eine Erreichbarkeitskontrolle (dieselbe Browserinstanz erreicht das Ziel per Navigation) – sonst INVALID.

  KADRI_EXT=<dist/test> python3 tests/test_h1p_psl_boundary_ext.py   (im isolierten Netz: nur Loopback)"""
import json, time

import h1n_hop_servers as S
import test_h1n_redirect_boundary_ext as H
from common import check, done, exit_code, invalid, launch, shutdown, sync_playwright

P = S.HTTPS
o = lambda host: 'https://%s:%d' % (host, P)
AWW, ACDN, EVIL, S3 = o('www.amazonaws.com'), o('cdn.amazonaws.com'), o('evil.s3.amazonaws.com'), o('s3.amazonaws.com')
CMP, CMPQ, USE1 = o('a.b.compute.amazonaws.com'), o('compute.amazonaws.com'), o('x.us-east-1.amazonaws.com')
EVILDOT, EVILUP = o('evil.s3.amazonaws.com.'), o('EVIL.S3.AMAZONAWS.COM')
FW, FCDN, FEVIL = o('www.fastly.net'), o('cdn.fastly.net'), o('x.global.ssl.fastly.net')
HW, HEVIL, HIDN = o('www.hedmark.no'), o('x.os.hedmark.no'), o('x.xn--vler-qoa.hedmark.no')
GH, GHX = o('github.io'), o('x.github.io')
ARGS = ['--host-resolver-rules=MAP * 127.0.0.1', '--ignore-certificate-errors', '--no-proxy-server']
SESSION = ['lax', 'nonesec', 'strict']
TARGETS = [EVIL, CMP, USE1, FEVIL, HEVIL, HIDN]
PURPOSES = H.PURPOSES


def cookies(ctx):
    c = []
    for dom in ('.amazonaws.com', '.fastly.net', '.hedmark.no'):
        c += [{'name': 'lax', 'value': '1', 'domain': dom, 'path': '/', 'sameSite': 'Lax'},
              {'name': 'strict', 'value': '1', 'domain': dom, 'path': '/', 'sameSite': 'Strict'},
              {'name': 'nonesec', 'value': '1', 'domain': dom, 'path': '/', 'sameSite': 'None', 'secure': True}]
    # host-only Cookies der fremden Mandanten und der Dokumente auf öffentlichen Endungen
    for u in TARGETS + [GH, GHX, S3]:
        c.append({'name': 'tgt', 'value': '1', 'url': u + '/', 'sameSite': 'None', 'secure': True})
    ctx.add_cookies(c)


SEEDED = {}


def seed(ctx):
    """HTTP-Basic-Anmeldung im Browser hinterlegen und kontrollieren (frische Navigation OHNE Zugangsdaten sendet sie vorab)."""
    for origin in TARGETS + [ACDN, GH, GHX, S3]:
        sch, rest = origin.split('://')
        for n in range(3):
            H._nav(ctx, '%s://%s:%s@%s/b/seed?tag=seed' % (sch, S.USER, S.PASS, rest))
            t = H.tag('ctl')
            H._nav(ctx, '%s/b/x?tag=%s' % (origin, t))
            h = S.by_tag(t)
            SEEDED[origin] = bool(h) and h[0]['auth']
            if SEEDED[origin]:
                break
    H.report('Anmeldecache je Origin (nur ja/nein)', **{k: v for k, v in SEEDED.items()})


def need(case, origin):
    if not SEEDED.get(origin):
        invalid('%s – Voraussetzung: Anmeldung für %s im Browser hinterlegt' % (case, origin), '')
        return False
    return True


def open_doc(pg, base):
    pg.goto(H.page(base))
    fr = pg.main_frame
    if not H.ready(fr, base):
        invalid('Testbrücke auf %s nicht erreicht' % base, '')
        return None
    return fr


def run(ctx, fr, case, spec, wants, purpose='subtitle', anonymous=False, final_ok=True, reason=None):
    # anonymous=False: ausdrücklicher Sitzungswunsch (N-H1-6) – geprüft wird, was der Browser tatsächlich sendet
    return H.run_chain(ctx, fr, case, spec, wants, purpose=purpose, cookies=SESSION, anonymous=anonymous, final_ok=final_ok, reason=reason)


def embedded(ctx, pg, sw):
    fr = open_doc(pg, AWW)
    if not fr:
        return
    for p in PURPOSES:
        if need('A2-1 ' + p, EVIL):
            run(ctx, fr, 'A2-1 Zweck %s: www.amazonaws.com → evil.s3.amazonaws.com (Ziel mit Anmeldung)' % p, [(AWW, 'r'), (EVIL, 'b')], ['session', 'blocked'], purpose=p)
    for label, tgt in [('Platzhalter a.b.compute.amazonaws.com', CMP), ('x.us-east-1.amazonaws.com', USE1)]:
        if need('A2-1 ' + label, tgt):
            run(ctx, fr, 'A2-1 www.amazonaws.com → ' + label, [(AWW, 'r'), (tgt, 'b')], ['session', 'blocked'])
    for code in (301, 303, 307, 308):
        run(ctx, fr, 'A2-1 Weiterleitung %d zu evil.s3.amazonaws.com' % code, [(AWW, code), (EVIL, 'b')], ['session', 'blocked'])
    run(ctx, fr, 'A2-1 erst gleiche Site, dann evil.s3.amazonaws.com', [(AWW, 'r'), (ACDN, 'r'), (EVIL, 'b')], ['session', 'session', 'blocked'])
    run(ctx, fr, 'A2-1 Challenge (401) bei evil.s3.amazonaws.com', [(AWW, 'r'), (EVIL, 'c')], ['session', 'blocked'])
    run(ctx, fr, 'A2-1 abschließender Punkt evil.s3.amazonaws.com.', [(AWW, 'r'), (EVILDOT, 'b')], ['session', 'blocked'])
    run(ctx, fr, 'A2-1 Großschreibung EVIL.S3.AMAZONAWS.COM', [(AWW, 'r'), (EVILUP, 'b')], ['session', 'blocked'])
    if need('A2-1 Positivkontrolle', ACDN):
        run(ctx, fr, 'A2-1 Positivkontrolle www.amazonaws.com → cdn.amazonaws.com', [(AWW, 'r'), (ACDN, 'b')], ['session', 'session-auth'])
    # Ziel = Namensknoten des Platzhalters: gehört zur Site, liegt aber im gesperrten Teilbaum → Sitzungsauftrag abgelehnt
    # (H1-Abschluss; bis 2068173 anonym ausgeführt), ausdrücklich anonym bleibt der anonyme Vertrag
    for p in PURPOSES:
        run(ctx, fr, 'Vertrag %s: Ziel compute.amazonaws.com (Platzhalter-Knoten) → abgelehnt' % p, [(CMPQ, 'm')], ['refused'], purpose=p,
            reason='Ziel außerhalb der Sitzungsgrenze')
    run(ctx, fr, 'Vertrag: Ziel compute.amazonaws.com ausdrücklich anonym → anonym', [(CMPQ, 'm')], ['anon'], anonymous=True)
    # Regel 85 während der gehaltenen Kopfphase
    t1, t2 = H.tag('hold'), H.tag('hold')
    H.held(fr, H.R(AWW, H.F(EVIL, 'b', t2), t1, hold=3000), anonymous=False)
    time.sleep(1.2)
    rules = sw.evaluate(H.RULES)
    r85 = [r for r in rules if r['id'] == 85]
    d = r85[0]['cond'].get('requestDomains', []) if r85 else []
    H.report('A2-1 Regeln während der Kopfphase (id/Priorität/Typ)', rules=[(r['id'], r['prio'], r['type']) for r in rules], r85=len(d))
    check('A2-1 Kopfphase: Regel 85 steht (block, Priorität 9, nur Kadris eigene Anfragen, s3.amazonaws.com enthalten)',
          bool(r85) and r85[0]['type'] == 'block' and r85[0]['prio'] == 9 and r85[0]['cond'].get('tabIds') == [-1] and 's3.amazonaws.com' in d, len(d))
    time.sleep(3.5)
    check('A2-1 gehaltene Weiterleitung zu evil.s3.amazonaws.com: NULL Anfragen', len(S.by_tag(t2)) == 0, S.brief(S.by_tag(t2)))
    H.final_rules(sw, 'A2-1 nach amazonaws.com')

    fr = open_doc(pg, FW)
    if fr:
        if need('A2-1 fastly', FEVIL):
            run(ctx, fr, 'A2-1 www.fastly.net → x.global.ssl.fastly.net', [(FW, 'r'), (FEVIL, 'b')], ['session', 'blocked'])
        run(ctx, fr, 'A2-1 Positivkontrolle www.fastly.net → cdn.fastly.net', [(FW, 'r'), (FCDN, 'm')], ['session', 'session'])
    fr = open_doc(pg, HW)
    if fr:
        if need('A2-1 hedmark', HEVIL):
            run(ctx, fr, 'A2-1 www.hedmark.no → x.os.hedmark.no', [(HW, 'r'), (HEVIL, 'b')], ['session', 'blocked'])
        if need('A2-1 IDN', HIDN):
            run(ctx, fr, 'A2-1 www.hedmark.no → x.våler.hedmark.no (IDN-Endung, Punycode)', [(HW, 'r'), (HIDN, 'b')], ['session', 'blocked'])
    H.final_rules(sw, 'A2-1 nach fastly.net/hedmark.no')


def suffix_documents(ctx, pg, sw):
    """H1-Abschluss: Dokument direkt auf einer öffentlichen Endung – Sitzungsauftrag je Zweck vor dem ersten Abruf
    abgelehnt (auch zum eigenen Host, auch mit fremder Weiterleitung); ausdrücklich anonym nach dem anonymen Vertrag."""
    for doc, nxt in [(GH, GHX), (S3, EVIL)]:
        fr = open_doc(pg, doc)
        if not fr:
            continue
        name, nname = doc.split('//')[1].split(':')[0], nxt.split('//')[1].split(':')[0]
        for p in PURPOSES:
            run(ctx, fr, 'Vertrag %s: Dokument auf %s, eigener Host → abgelehnt' % (p, name), [(doc, 'm')], ['refused'], purpose=p,
                reason='Sitzungsgrenze nicht darstellbar')
            run(ctx, fr, 'Vertrag %s: Dokument auf %s → %s → abgelehnt' % (p, name, nname), [(doc, 'r'), (nxt, 'm')], ['refused', 'refused'], purpose=p,
                reason='Sitzungsgrenze nicht darstellbar')
        # Ausdrücklich anonym: anonymer Vertrag (eigener Host, Weiterleitung zu fremder Site gefolgt)
        run(ctx, fr, 'Vertrag: Dokument auf %s, ausdrücklich anonym → eigener Host anonym' % name, [(doc, 'm')], ['anon'], anonymous=True)
        run(ctx, fr, 'Vertrag: Dokument auf %s → %s ausdrücklich anonym: alle Schritte anonym' % (name, nname), [(doc, 'r'), (nxt, 'm')], ['anon', 'anon'], anonymous=True)
        t = H.tag('diag')
        res = H.send(fr, H.F(doc, 'm', t), 'diagnose', False)
        time.sleep(0.25)
        check('Vertrag: Dokument auf %s: Diagnose mit Browsersitzung abgelehnt (Grenze nicht darstellbar), kein Abruf' % name,
              res.get('error') == 'nicht erlaubt: Sitzungsgrenze nicht darstellbar' and not S.by_tag(t), {'res': res, 'hits': len(S.by_tag(t))})
    H.final_rules(sw, 'A2-1 nach Dokumenten auf öffentlichen Endungen')


def main():
    S.start()
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=ARGS)
            try:
                cookies(ctx)
                seed(ctx)
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                embedded(ctx, pg, sw)
                suffix_documents(ctx, pg, sw)
            finally:
                ctx.close()
    finally:
        S.stop()
    done()


if __name__ == '__main__':
    main()
    shutdown()
    raise SystemExit(exit_code())
