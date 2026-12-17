"""Mandantengrenzen im echten Browser (Audit 41c610e): direkte Abrufe und Weiterleitungen über die echte Brücke, für ALLE
34 bisherigen Hosting-Endungen (SHARED_SUFFIX in src/070). Nur im isolierten Loopback-Netz mit den a2-Fixtures aus
eb50d21 (a2_common, a2_server im PYTHONPATH), Testfassung unter A2_EXT, Zertifikate unter A2_CERTS.

Je Endung T (Dokument a.T; Host-Cookies tgt_* auf a.T, cdn.a.T und b.T; jede Messung mit eigener Marke beim Server):
  D1 Sitzungswunsch a.T → b.T            abgelehnt „Ziel außerhalb der Sitzungsgrenze (andere Site)“, Fehlerart session, 0 Anfragen
  D2 ausdrücklich anonym a.T → b.T       Antwort 200, genau 1 Anfrage ohne Cookies/Authorization       (Gegenkontrolle)
  D3 Sitzungswunsch a.T → cdn.a.T        Antwort 200, genau 1 Anfrage mit Cookie                        (Positivkontrolle)
  W1 Sitzung a.T/r → b.T                 Start 1 mit Cookie, Ziel 0 (vor dem Versand gesperrt), Fehlerart boundary
  W2 Sitzung a.T/r → T                   Start 1, Ziel 0, boundary                                     (Endung selbst)
  W3 Sitzung a.T/r → cdn.a.T             Start und Ziel je 1 mit Cookie, 200                            (Positivkontrolle)
  W4 anonym  a.T/r → b.T                 Start und Ziel je 1 ohne Cookies, 200                          (Gegenkontrolle)
  E1 Dokument auf T, Sitzungswunsch T    abgelehnt „Sitzungsgrenze nicht darstellbar“, 0 Anfragen
Vorbedingung je Endung: eine Kontrollnavigation zu b.T trägt tgt_lax (sonst INVALID: Cookie-Abfluss wäre unsichtbar).
Abschließend Nachzählung aller Marken beim Server. Gegenkontrollen normale Sites: www.kadri-a.test → cdn.kadri-a.test
mit Sitzung, a.eu.org → b.eu.org abgelehnt. Exit 0 nur ohne FAIL/INVALID (a2_common.summary).
Optional ein Argument: Liste von Endungen (Komma), sonst alle 34 aus src/070 des Repositorys (Arbeitsverzeichnis)."""
import ast
import os
import re
import socket
import sys
import time
from pathlib import Path
from a2_common import S, M, R, check, invalid, launch, nav, open_page, send, summary, sync_playwright, tag

if [name for _, name in socket.if_nameindex()] != ['lo']:
    raise SystemExit('Loopback-Netz erforderlich')
ext = Path(os.environ['A2_EXT']).resolve()
src = Path('src/070-extern-ytdlnis.js').read_text()
TEN = ast.literal_eval(re.search(r'const SHARED_SUFFIX = (\[[^\]]*\]);', src).group(1))
if len(sys.argv) > 1:
    TEN = sys.argv[1].split(',')
check('Schutzliste: %d Endungen' % len(TEN), len(TEN) in (34,) or len(sys.argv) > 1, len(TEN))
rows = []   # (Erwartung 'refused'|'request', Marke)


def site(h):
    return 'https://' + h + ':28443'


def clean(hits):
    return len(hits) == 1 and not any(hits[0][k] for k in ('cookies', 'auth', 'pauth'))


def withc(hits):
    return len(hits) == 1 and 'tgt_lax' in hits[0]['cookies']


def refused(r, hits, why):
    return not hits and set(r) == {'id', 'error', 'code'} and r.get('error') == 'nicht erlaubt: ' + why and r.get('code') == 'session'


def tenant(ctx, t):
    A, CDN, B, T = site('a.' + t), site('cdn.a.' + t), site('b.' + t), site(t)
    for h in (A, CDN, B, T):
        nav(ctx, h + '/hc')
    ctl = tag()
    nav(ctx, M(B, ctl))
    h = S.by(ctl)
    if not withc(h):
        invalid('%s: Kontrollnavigation zu b.%s ohne Cookie (nicht prüfbar)' % (t, t), len(h)); return
    pg = open_page(ctx, A)
    if not pg:
        invalid('%s: Testbrücke auf a.%s nicht erreicht' % (t, t)); return
    # D1–D3
    k = tag(); r = send(pg, M(B, k), 'subtitle', False); time.sleep(0.2)
    check('%s D1 Sitzungswunsch a→b: vor dem Abruf abgelehnt, 0 Anfragen' % t, refused(r, S.by(k), 'Ziel außerhalb der Sitzungsgrenze (andere Site)'), dict(r=r, n=len(S.by(k))))
    rows.append(('refused', k))
    k = tag(); r = send(pg, M(B, k), 'subtitle', True); time.sleep(0.2)
    check('%s D2 ausdrücklich anonym a→b: 200, ohne Cookies' % t, r.get('status') == 200 and clean(S.by(k)), dict(status=r.get('status'), n=len(S.by(k))))
    rows.append(('request', k))
    k = tag(); r = send(pg, M(CDN, k), 'subtitle', False); time.sleep(0.2)
    check('%s D3 Sitzungswunsch a→cdn.a: 200, mit Cookie' % t, r.get('status') == 200 and withc(S.by(k)), dict(status=r.get('status'), r=r if 'error' in r else None, hits=[x['cookies'] for x in S.by(k)]))
    rows.append(('request', k))
    # W1–W4
    for lab, to, anon in (('W1 Sitzung a→b', B, False), ('W2 Sitzung a→T', T, False), ('W3 Sitzung a→cdn.a', CDN, False), ('W4 anonym a→b', B, True)):
        s, e = tag(), tag()
        r = send(pg, R(A, M(to, e), s), 'browser-download', anon); time.sleep(0.3)
        x, y = S.by(s), S.by(e)
        if lab.startswith(('W1', 'W2')):
            ok = withc(x) and not y and r.get('code') == 'boundary' and 'status' not in r
            rows.append(('request', s)); rows.append(('refused', e))
        elif lab.startswith('W3'):
            ok = withc(x) and withc(y) and r.get('status') == 200
            rows.append(('request', s)); rows.append(('request', e))
        else:
            ok = clean(x) and clean(y) and r.get('status') == 200
            rows.append(('request', s)); rows.append(('request', e))
        check('%s %s: Start %d, Ziel %d' % (t, lab, len(x), len(y)), ok,
              dict(r={k2: r[k2] for k2 in r if k2 in ('status', 'error', 'code')}, start=[q['cookies'] for q in x], ziel=[q['cookies'] for q in y]))
    pg.close()
    # E1
    pg = open_page(ctx, T)
    if not pg:
        invalid('%s: Testbrücke auf %s nicht erreicht' % (t, t)); return
    k = tag(); r = send(pg, M(T, k), 'subtitle', False); time.sleep(0.2)
    check('%s E1 Dokument auf der Endung, Sitzungswunsch: abgelehnt „nicht darstellbar“, 0 Anfragen' % t, refused(r, S.by(k), 'Sitzungsgrenze nicht darstellbar'), dict(r=r, n=len(S.by(k))))
    rows.append(('refused', k))
    pg.close()


def controls(ctx):
    a, c = site('www.kadri-a.test'), site('cdn.kadri-a.test')
    for h in (a, c):
        nav(ctx, h + '/hc')
    pg = open_page(ctx, a)
    if not pg:
        invalid('Testbrücke auf www.kadri-a.test nicht erreicht'); return
    k = tag(); r = send(pg, M(c, k), 'subtitle', False); time.sleep(0.2)
    check('Gegenkontrolle normale Site www.kadri-a.test → cdn.kadri-a.test: Sitzung, 200, mit Cookie', r.get('status') == 200 and withc(S.by(k)), dict(status=r.get('status')))
    rows.append(('request', k))
    s, e = tag(), tag()
    r = send(pg, R(a, M(c, e), s), 'browser-download', False); time.sleep(0.3)
    check('Gegenkontrolle normale Site, Weiterleitung www → cdn: Sitzung bleibt', r.get('status') == 200 and withc(S.by(s)) and withc(S.by(e)), dict(status=r.get('status')))
    rows.append(('request', s)); rows.append(('request', e))
    pg.close()
    pg = open_page(ctx, site('a.eu.org'))
    if not pg:
        invalid('Testbrücke auf a.eu.org nicht erreicht'); return
    nav(ctx, site('b.eu.org') + '/hc')
    k = tag(); r = send(pg, M(site('b.eu.org'), k), 'subtitle', False); time.sleep(0.2)
    check('Gegenkontrolle PSL-Grenze a.eu.org → b.eu.org: abgelehnt', refused(r, S.by(k), 'Ziel außerhalb der Sitzungsgrenze (andere Site)'), dict(r=r))
    rows.append(('refused', k))
    pg.close()


S.start(os.environ['A2_CERTS'])
try:
    with sync_playwright() as p:
        ctx, _ = launch(p, str(ext))
        try:
            controls(ctx)
            for t in TEN:
                tenant(ctx, t)
        finally:
            ctx.close()
    time.sleep(0.5)
    bad = [(w, k) for w, k in rows if (w == 'refused') != (len(S.by(k)) == 0)]
    check('Nachzählung beim Server nach Abschluss: %d Marken wie erwartet' % len(rows), not bad, bad[:5])
finally:
    S.stop() if hasattr(S, 'stop') else None
raise SystemExit(summary())
