"""NO-GO-Korrektur B-1/B-3 (Komponente): angemeldeter Dateibeleg nur für den eigenen Öffnungsvorgang, höchstens eine
angemeldete Typprobe je Öffnungsvorgang, Auswahl beim Tipp festgehalten.

Produktquelltext, echte Server (tests/nocors_servers.py; Seite 127.0.0.1:18891, Medien 127.0.0.1:18892 = gleiche Site,
ohne CORS). Der Test-Hook (authTypeProbeHook) ersetzt die Hintergrundbrücke: Er zählt Aufrufe und liefert je Aufruf den
nächsten Wert einer Liste – so wird das Verhalten des Hintergrunds nachgebildet (erster Versuch 'file', danach gedrosselt
''). Die echte Drosselung und Herkunftsprüfung prüfen tests/test_p0a_auth_nogo_ext.py und tests/type_probe_bridge_check.js.
Öffnungsvorgänge entstehen wie im Produkt über einen Nutzer-Tipp (openBrowserPlayer mit userTap); ein Aufruf ohne diese
Angabe steht für einen nicht vertrauenswürdigen Auslöser."""
import os

import nocors_servers as S
import type_evidence_lib as L
from common import check, done, results, shutdown, sync_playwright
from type_evidence_lib import kids, mark_kids, snap, wait

MS = 'http://127.0.0.1:%d/' % S.MEDIA_PORT
HOOK = 'function authTypeProbeHook() {'
L.SOURCE = L.SOURCE.replace(HOOK, HOOK + ' return window.__authHook || null;', 1)
TAP = 'k.openBrowserPlayer(v, { userTap: true })'


def setup(page, src, answers, delay=0, preload='none'):
    L.setup(page, src, preload=preload)
    page.evaluate('''([a, d]) => { window.__auth = {calls: [], answers: a, delay: d};
      window.__authHook = (u) => { __auth.calls.push(u); const t = __auth.answers.length > 1 ? __auth.answers.shift() : __auth.answers[0];
        return new Promise((r) => setTimeout(() => r(t), __auth.delay)); }; }''', [answers, delay])


def calls(page):
    return page.evaluate('__auth.calls.length')


def run(page):
    # ---------- B-1: gleiches Dokument, neuer Öffnungsvorgang – ein früheres 'file' gibt nicht frei ----------
    u = MS + 'm/b1same.mp4'   # Adresse liefert (inzwischen) einen HLS-Master; MPD-Kinder bekannt
    setup(page, u, ['file', ''])
    mark_kids(page)
    page.evaluate(TAP)
    first = wait(page, "k.state() && k.state().vid.getAttribute('src') === v.src", timeout=8000)
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    page.wait_for_timeout(800)
    since = len(S.LOG)
    page.evaluate('() => { log.own = []; log.plays = 0; log.seeks = 0; }')
    page.evaluate(TAP)
    page.wait_for_timeout(4000)
    s = snap(page)
    native = S.count('/m/b1same.mp4', since, 'video')
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    page.wait_for_timeout(1500)
    s2 = snap(page)
    check('B-1 gleiches Dokument: zweiter Öffnungsvorgang erhält keinen alten Dateibeleg – kein eigenes natives Laden, '
          '0 native Masterabrufe, 0 MPD-Kind-Abrufe, kein Originalstart',
          first and s['ownSrc'] == 0 and native == 0 and kids(since) == 0 and s2['plays'] == 0,
          dict(firstOpeningLoaded=first, ownSrc=s['ownSrc'], native=native, kids=kids(since), plays=s2['plays'], calls=calls(page)))

    # Positiv: aktueller Dateibeleg des laufenden Vorgangs gibt weiterhin frei (Dekodierung und Rückgabe)
    u = MS + 'f/b1pos.mp4'
    setup(page, u, ['file'])
    page.evaluate(TAP)
    ok = wait(page, 'decoded()', timeout=15000)
    page.evaluate('() => { log.plays = 0; k.state() && k.closePlayer(); }')
    page.wait_for_timeout(1200)
    s = snap(page)
    # H2 P3-4 (Erwartung geändert): Der Beleg ist mit dem nativen Start des Hauptplayers verbraucht; die Übergabe an das
    # Original nach dem Schließen startet es damit nicht mehr (bis H1: plays == 1). Positivkontrolle der Übergabe mit
    # dokumentweitem Dateibeleg: tests/test_p0a_auth_type_probe.py „K1 Positivkontrolle“.
    check('B-1 positiv: Dateibeleg des laufenden Öffnungsvorgangs – dekodiert; Original nicht mit dem verbrauchten Beleg gestartet (H2 P3-4)',
          ok and s['plays'] == 0 and calls(page) == 1, dict(decoded=ok, plays=s['plays'], calls=calls(page)))

    # Der angemeldete Dateibeleg ist kein dokumentweiter Beleg: Vorschau/Typabfrage außerhalb des Vorgangs sehen ihn nicht
    check('B-1: angemeldeter Dateibeleg nicht dokumentweit (mediaTypeOf außerhalb des Vorgangs)', page.evaluate('u => k.mediaTypeOf(u)', u) != 'file',
          page.evaluate('u => k.mediaTypeOf(u)', u))

    # ---------- B-3: Rotation von orig.src – höchstens eine angemeldete Probe je Öffnungsvorgang ----------
    cands = [MS + 'f/rot%03d.mp4?delay=60' % i for i in range(120)]
    setup(page, cands[0], [''])
    page.evaluate('''c => {
      // Seite schreibt orig.src laufend auf die Adresse um, die Kadri gerade prüft (wie im Audit X1)
      window.__rot = setInterval(() => { const st = k.state(); if (st && st.cur && v.getAttribute('src') !== st.cur) v.src = st.cur; }, 1);
    }''', cands)
    page.evaluate('c => { ' + TAP + '; const st = k.state(); if (st) c.slice(1).forEach((x) => st.sources.push(x)); }', cands)
    page.wait_for_timeout(15000)
    n = calls(page)
    page.evaluate('() => { clearInterval(__rot); k.state() && k.closePlayer(); }')
    check('B-3 Rotation von orig.src über 120 Kandidaten: höchstens eine angemeldete Typprobe je Öffnungsvorgang', n <= 1, dict(hookCalls=n))

    # Ohne Rotation: genau eine Probe, und nur für die beim Tipp festgehaltene Adresse
    setup(page, cands[0], [''])
    page.evaluate('c => { ' + TAP + '; const st = k.state(); if (st) c.slice(1, 10).forEach((x) => st.sources.push(x)); }', cands)
    page.wait_for_timeout(5000)
    got = page.evaluate('__auth.calls')
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    check('B-3 statisch: genau eine angemeldete Probe, für die beim Tipp festgehaltene Adresse', got == [cands[0]], dict(calls=len(got)))

    # Mehrfachauslösung derselben Adresse innerhalb eines Vorgangs (Kandidaten, die sich nur im Fragment unterscheiden,
    # haben denselben Schlüssel): das Budget erlaubt dennoch genau eine Probe
    base = MS + 'f/frag.mp4?delay=60'
    setup(page, base + '#a', [''])
    page.evaluate('b => { ' + TAP + '; const st = k.state(); if (st) ["#b", "#c", "#d", "#e"].forEach((f) => st.sources.push(b + f)); }', base)
    page.wait_for_timeout(5000)
    n = calls(page)
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    check('B-3: fünf Kandidaten mit demselben Schlüssel (nur Fragment verschieden) – höchstens eine angemeldete Probe', n <= 1, dict(hookCalls=n))

    # Auswahl nach dem Tipp geändert: die neue Adresse erhält keine angemeldete Probe
    setup(page, cands[0], [''], delay=0)
    page.evaluate('c => { ' + TAP + '; v.src = c[1]; const st = k.state(); if (st) st.sources.push(c[1]); }', cands)
    page.wait_for_timeout(4000)
    got = page.evaluate('__auth.calls')
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    check('B-3: nach dem Tipp umgeschriebenes orig.src erhält keine angemeldete Probe', all(g == cands[0] for g in got) and len(got) <= 1, dict(calls=len(got)))

    # Öffnungsvorgang ohne vertrauenswürdigen Auslöser (kein Nutzer-Tipp): keine angemeldete Probe
    setup(page, MS + 'f/notap.mp4', ['file'])
    page.evaluate('k.openBrowserPlayer(v)')
    page.wait_for_timeout(3000)
    s = snap(page)
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    check('B-3: Öffnen ohne Nutzer-Tipp – keine angemeldete Probe, kein eigenes natives Laden', calls(page) == 0 and s['ownSrc'] == 0,
          dict(calls=calls(page), ownSrc=s['ownSrc']))

    # Zweiter echter Vorgang mit neuer zulässiger Adresse funktioniert
    setup(page, MS + 'f/second1.mp4', ['file'])
    page.evaluate(TAP)
    ok1 = wait(page, 'decoded()', timeout=15000)
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    page.wait_for_timeout(800)
    page.evaluate("u => { v.src = u; }", MS + 'f/second2.mp4')
    page.evaluate(TAP)
    ok2 = wait(page, 'decoded()', timeout=15000)
    page.evaluate('() => { k.state() && k.closePlayer(); }')
    check('B-3 positiv: zweiter echter Vorgang mit neuer Adresse – je eine Probe, beide dekodiert', ok1 and ok2 and calls(page) == 2,
          dict(first=ok1, second=ok2, calls=calls(page)))


try:
    S.start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or '/usr/bin/chromium')
        page = browser.new_page()
        page.set_default_timeout(60000)
        run(page)
        browser.close()
finally:
    S.stop()
    shutdown()
done()
raise SystemExit(0 if all(results) else 1)
