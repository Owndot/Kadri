"""Sollmatrix zum H1-Vertragsabschluss (Gegenstück zu audit-h1-finalization-review/vertrag.py, das die ALTEN
Beobachtungen festhält und unverändert bleibt). Nur im isolierten Loopback-Netz mit den a2-Fixtures aus eb50d21
(a2_common, a2_server im PYTHONPATH), Testfassung unter A2_EXT, Zertifikate unter A2_CERTS.

Sollvertrag (je Fall mit eigenen Messmarken für Start und Ziel und abschließender Nachzählung beim Server):
  - anonymous false = Sitzungswunsch: Sitzung im zulässigen Kontext ODER Ablehnung vor dem Abruf (null Anfragen),
    nie still anonym. Fremde Site → „Ziel außerhalb der Sitzungsgrenze (andere Site)“; nicht darstellbare Grenze →
    „Sitzungsgrenze nicht darstellbar“; leerer/unbekannter Zweck → „Zweck ohne Sitzungsvertrag“.
  - anonymous true = anonymer Vertrag (ohne Cookies/Authorization), unverändert, auch für fremde Site und jeden Zweck.
  - jeder andere Wert (fehlt, 0, 1, "false", "true") = unklar → „Sitzungswunsch unklar“, null Anfragen.
  - jede Ablehnung trägt die Fehlerart session.
Exit 0 nur ohne FAIL/INVALID (a2_common.summary)."""
import os
import socket
import time
from pathlib import Path
from a2_common import S, M, R, check, invalid, launch, nav, open_page, send, summary, sync_playwright, tag

if [name for _, name in socket.if_nameindex()] != ['lo']:
    raise SystemExit('Loopback-Netz erforderlich')
ext = Path(os.environ['A2_EXT']).resolve()
same = (ext / 'background.js').read_bytes() == (ext.parent / 'chrome/background.js').read_bytes()
check('Testfassung: background.js byte-identisch mit der Produktfassung', same)
purposes = ('subtitle', 'player-resolve', 'attachment-probe', 'browser-download', 'helper-pull', 'diagnose')
rows = []          # (Erwartung 'refused'|'request', Startmarke, Zielmarke oder None)
false_anon = []    # Antworten auf anonymous false, die ohne Sitzung ausgeführt wurden (Auditkennzahl, Soll 0)


def site(h):
    return 'https://' + h + ':28443'


def anonymous(hits):
    return len(hits) == 1 and not any(hits[0][k] for k in ('cookies', 'auth', 'pauth'))


def refused(r, hits, why):
    return not hits and set(r) == {'id', 'error', 'code'} and r.get('error') == 'nicht erlaubt: ' + why and r.get('code') == 'session'


def exercise(ctx, doc, target, path):
    a, b = site(doc), site(target)
    nav(ctx, a + '/hc')
    nav(ctx, b + '/hc')
    if path == '/b':
        nav(ctx, b.replace('://', '://' + S.USER + ':' + S.PASS + '@') + '/b')   # nur lokaler Testserver
    ctl = tag()
    nav(ctx, M(b, ctl, path))
    h = S.by(ctl)
    if not (len(h) == 1 and 'tgt_lax' in h[0]['cookies'] and (path != '/b' or h[0]['auth'])):
        invalid('Kontrollnavigation %s%s: Ziel hat keine Cookies/Anmeldung (Fall nicht prüfbar)' % (target, path), len(h)); return
    pg = open_page(ctx, a)
    if not pg:
        invalid('Testbrücke auf %s nicht erreicht' % doc); return
    for purpose in purposes:
        for anon in (False, True):
            start, end = tag(), tag()
            r = send(pg, R(a, M(b, end, path), start), purpose, anon)
            time.sleep(0.3)
            x, y = S.by(start), S.by(end)
            if anon:
                check('Kette %s → %s%s, %s, anonym: Start und Ziel ohne Cookies/Authorization' % (doc, target, path, purpose),
                      anonymous(x) and anonymous(y) and r.get('status') == (401 if path == '/b' else 200), dict(r=sorted(r), status=r.get('status')))
                rows.append(('request', start, end))
            else:
                check('Kette %s → %s%s, %s, Sitzungswunsch: abgelehnt „Sitzungsgrenze nicht darstellbar“, null Anfragen' % (doc, target, path, purpose),
                      refused(r, x + y, 'Sitzungsgrenze nicht darstellbar'), dict(r=r, start=len(x), end=len(y)))
                rows.append(('refused', start, end))
    pg.close()


def direct(ctx):
    a, b = site('www.kadri-a.test'), site('www.kadri-b.test')
    for host in (a, b):
        nav(ctx, host + '/hc')
    pg = open_page(ctx, a)
    if not pg:
        invalid('Testbrücke auf www.kadri-a.test nicht erreicht'); return
    for purpose in purposes + ('unknown', ''):
        for to in (a, b):
            own = to == a
            lab = '%s %s' % (purpose or 'leer', 'eigene Site' if own else 'fremde Site')
            key = tag()
            r = send(pg, M(to, key), purpose, False)
            time.sleep(0.15)
            hits = S.by(key)
            if purpose in purposes and own:
                check('direkt %s, Sitzungswunsch: genau eine Anfrage mit Sitzung' % lab, r.get('status') == 200 and len(hits) == 1 and 'tgt_lax' in hits[0]['cookies'],
                      dict(status=r.get('status'), n=len(hits)))
                rows.append(('request', key, None))
            elif purpose in purposes:
                check('direkt %s, Sitzungswunsch: abgelehnt „andere Site“, null Anfragen' % lab, refused(r, hits, 'Ziel außerhalb der Sitzungsgrenze (andere Site)'), dict(r=r, n=len(hits)))
                rows.append(('refused', key, None))
            else:
                check('direkt %s, Sitzungswunsch: abgelehnt „Zweck ohne Sitzungsvertrag“, null Anfragen' % lab, refused(r, hits, 'Zweck ohne Sitzungsvertrag'), dict(r=r, n=len(hits)))
                rows.append(('refused', key, None))
            if hits and anonymous(hits):
                false_anon.append(lab)
            key = tag()
            r = send(pg, M(to, key), purpose, True)
            time.sleep(0.15)
            hits = S.by(key)
            check('direkt %s, ausdrücklich anonym: Antwort, Anfrage ohne Cookies' % lab, r.get('status') == 200 and S.MARK + key in r.get('text', '') and anonymous(hits),
                  dict(status=r.get('status'), n=len(hits)))
            rows.append(('request', key, None))
    # Eingaben vor dem Prelude: nur Boolean zählt; alles andere ist unklar
    for value, lab in ((None, 'fehlt'), (0, '0'), (1, '1'), ('false', '"false"'), ('true', '"true"')):
        key = tag()
        r = send(pg, M(a, key), 'subtitle', value)
        time.sleep(0.15)
        hits = S.by(key)
        check('Prelude anonymous %s → „Sitzungswunsch unklar“, null Anfragen' % lab, refused(r, hits, 'Sitzungswunsch unklar'), dict(r=r, n=len(hits)))
        rows.append(('refused', key, None))
    for value, lab in ((False, 'false'), (True, 'true')):
        key = tag()
        r = send(pg, M(a, key), 'subtitle', value)
        time.sleep(0.15)
        hits = S.by(key)
        ok = len(hits) == 1 and ('tgt_lax' in hits[0]['cookies'] if value is False else anonymous(hits))
        check('Prelude anonymous %s (Boolean) → %s' % (lab, 'Sitzung' if value is False else 'anonym'), r.get('status') == 200 and ok, dict(status=r.get('status'), n=len(hits)))
        rows.append(('request', key, None))
    pg.close()
    # PSL-Grenze a.eu.org / b.eu.org (Heuristik „gleiche Site“, PSL „fremd“): an der Brücke Sitzungswunsch → Ablehnung,
    # ausdrücklich anonym → anonymer Vertrag. (Die Oberfläche selbst sendet hier anonym: tests/test_h1c_download_contract_ext.py Fall 3.)
    pg = open_page(ctx, site('a.eu.org'))
    if not pg:
        invalid('Testbrücke auf a.eu.org nicht erreicht'); return
    nav(ctx, site('b.eu.org') + '/hc')
    for purpose in ('subtitle', 'browser-download'):
        key = tag()
        r = send(pg, M(site('b.eu.org'), key), purpose, False)
        time.sleep(0.15)
        hits = S.by(key)
        check('a.eu.org → b.eu.org, %s, Sitzungswunsch: abgelehnt „andere Site“, null Anfragen' % purpose, refused(r, hits, 'Ziel außerhalb der Sitzungsgrenze (andere Site)'), dict(r=r, n=len(hits)))
        if hits and anonymous(hits):
            false_anon.append('eu.org ' + purpose)
        rows.append(('refused', key, None))
        key = tag()
        r = send(pg, M(site('b.eu.org'), key), purpose, True)
        time.sleep(0.15)
        check('a.eu.org → b.eu.org, %s, ausdrücklich anonym: Antwort ohne Cookies' % purpose, r.get('status') == 200 and anonymous(S.by(key)), dict(status=r.get('status')))
        rows.append(('request', key, None))
    pg.close()


S.start(os.environ['A2_CERTS'])
with sync_playwright() as p:
    ctx, _ = launch(p, str(ext))
    try:
        for case in [('github.io', 'x.github.io', '/m'), ('s3.amazonaws.com', 'evil.s3.amazonaws.com', '/m'),
                     ('s3.amazonaws.com', 'victim.s3.amazonaws.com', '/b')]:
            exercise(ctx, *case)
        direct(ctx)
        time.sleep(1)
        bad = [(e, k) for e, k, end in rows if len(S.by(k)) != int(e == 'request') or (end and len(S.by(end)) != int(e == 'request'))]
        check('Nachzählung beim Server nach Abschluss: %d Fälle wie erwartet (abgelehnt = null Anfragen an Start und Ziel)' % len(rows), not bad, bad[:5])
        check('Antworten auf anonymous false, die ohne Sitzung ausgeführt wurden (Auditkennzahl): 0', not false_anon, false_anon)
    finally:
        ctx.close()
raise SystemExit(summary())
