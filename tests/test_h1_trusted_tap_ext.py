"""H1 P3-1 – zweite Linie der Nutzerinteraktion: nur ein vom Browser als echt gemeldeter Tipp (isTrusted) gibt die
angemeldete Typprobe frei. End-zu-Ende in der ungepackten TESTFASSUNG (KADRI_EXT): dort ist das Shadow-DOM absichtlich
OFFEN – die Seite erreicht Kadris Knopf. Genau das ist der Prüffall „offene Oberfläche allein“: Synthetische Klicks,
Zeiger-, Maus- und Tastaturereignisse der Seite dürfen bei intaktem isTrusted-Schutz keine angemeldete Probe auslösen
(die erste Linie, das geschlossene Shadow-DOM, fehlt hier). Positivkontrollen mit echter Eingabe: Playwright-Maus auf die
Knopfmitte (CDP DOM.getBoxModel) und echte Tastatur (Enter auf dem fokussierten Knopf).

Echte Server (tests/auth_probe_servers.py, http 8791), echter Service Worker, Hosts *.kadri-a.test/*.kadri-b.test →
127.0.0.1. Gemessen wird serverseitig: angemeldete Typprobe = Anfrage des Service Workers mit Range bytes=0-4095 (origin
'ext'), mit Cookie-NAMEN (nie Werten). Ein Fall, der Kadris Knopf oder den Ladeweg nicht erreicht, ist ungültig (kein PASS).
Die Produktfassung (geschlossenes Shadow-DOM) prüfen tests/test_p0a_auth_prod_ext.py und der Auditprüfer x_audit_ext.py."""
import json, time, urllib.parse

import auth_probe_servers as S
from common import LAST_TAP, R, check, done, exit_code, invalid, launch, real_tap, shutdown, sync_playwright

A = 'http://www.kadri-a.test:8791/'
CA = 'http://cdn.kadri-a.test:8791/'
BTOP = 'http://www.kadri-b.test:8791/'
OPEN = "button[aria-label='Im Videoplayer öffnen']"
SEL = '%s.querySelector("%s")' % (R, OPEN.replace('"', '\\"'))


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def page_for(src, base=A):
    return base + 'page?src=' + urllib.parse.quote(src, safe='')


def open_page(pg, url):
    pg.goto(url)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
    pg.wait_for_function('() => !!%s' % SEL, timeout=15000)


def probes(i, path):
    return [e for e in S.since(i, path=path) if e['origin'] == 'ext']


def player_open(pg):
    return pg.evaluate('() => !!%s.querySelector(".vv")' % R)


def any_player(pg):
    for f in pg.frames:
        try:
            if f.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); return !!h && !!h.shadowRoot.querySelector(".vv"); }'):
                return True
        except Exception:
            pass
    return False


def decoded(pg, secs=15):
    try:
        pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return !!v && v.videoWidth > 0 && v.currentTime > 0.3; }' % R, timeout=secs * 1000)
        return True
    except Exception:
        return False


def close_any(pg):
    for f in pg.frames:
        try:
            f.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); const b = h && h.shadowRoot.querySelector(".vp button[aria-label=Schließen]"); if (b) b.click(); }')
        except Exception:
            pass
    time.sleep(0.8)


def close(pg):
    pg.evaluate('() => { const b = %s.querySelector(".vp button[aria-label=Schließen]"); if (b) b.click(); }' % R)
    time.sleep(0.8)


# Synthetische Auslöser aus der Seite (Hauptwelt): erreichen den Knopf, weil die Testfassung das Shadow-DOM öffnet
SYNTH = {
    'HTMLElement.click() auf Kadris Knopf': '() => { %s.click(); }' % SEL,
    'dispatchEvent(new MouseEvent("click")) auf Kadris Knopf': '() => { %s.dispatchEvent(new MouseEvent("click", { bubbles: true, composed: true })); }' % SEL,
    'Zeiger-/Mausfolge (pointerdown … click) als synthetische Ereignisse': '''() => { const b = %s; const r = b.getBoundingClientRect();
        const o = { bubbles: true, composed: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, pointerType: "touch", isPrimary: true };
        for (const t of ["pointerdown", "mousedown", "pointerup", "mouseup"]) b.dispatchEvent(t.startsWith("pointer") ? new PointerEvent(t, o) : new MouseEvent(t, o));
        b.dispatchEvent(new MouseEvent("click", o)); }''' % SEL,
    'Tastatur (keydown/keypress/keyup Enter und Leertaste) als synthetische Ereignisse': '''() => { const b = %s; b.focus();
        for (const k of ["Enter", " "]) for (const t of ["keydown", "keypress", "keyup"]) b.dispatchEvent(new KeyboardEvent(t, { key: k, code: k === " " ? "Space" : "Enter", bubbles: true, composed: true })); }''' % SEL,
    'Klick auf den Host (document.elementFromPoint)': '''() => { const b = %s; const r = b.getBoundingClientRect();
        const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); if (el) el.click(); }''' % SEL,
}


# N-H1-9: Voraussetzungen des Relaisfalls einzeln und nacheinander prüfen, mit Zustand bei Zeitablauf – so ist ein
# INVALID eindeutig einer Stufe zuzuordnen (Fenster fehlt / Video läuft nicht / Knopf oben fehlt oder unsichtbar).
VSTATE = '() => { const v = document.getElementById("v"); return v ? { t: +v.currentTime.toFixed(2), rs: v.readyState, ns: v.networkState, paused: v.paused, err: v.error ? v.error.code : 0 } : null; }'
BSTATE = ('() => { const h = document.querySelector("[data-kadri-test]"); const b = h && h.shadowRoot && h.shadowRoot.querySelector("%s");'
          ' if (!b) return { host: !!h, button: false }; const r = b.getBoundingClientRect(); const cs = getComputedStyle(b);'
          ' return { host: true, button: true, w: Math.round(r.width), h: Math.round(r.height), vis: cs.visibility, disp: cs.display, op: cs.opacity }; }') % OPEN.replace('"', '\\"')


def relay_ready(pg, secs=25):
    """→ (True, frame, state) oder (False, stufe, zustand). Stufen: frame, video, knopf."""
    t0, last = time.time(), {}
    fr = None
    while time.time() - t0 < secs and not fr:
        fs = [f for f in pg.frames if f != pg.main_frame and '/page' in (f.url or '')]
        fr = fs[0] if fs else None
        if not fr:
            last = {'frames': [f.url for f in pg.frames]}
            time.sleep(0.2)
    if not fr:
        return False, 'frame', last
    while time.time() - t0 < secs:
        try:
            last = fr.evaluate(VSTATE)
        except Exception as e:
            last = {'evaluate': str(e)[:80]}
        if last and isinstance(last, dict) and last.get('t', 0) > 0.8:
            break
        time.sleep(0.2)
    else:
        return False, 'video', last
    vstate = last
    while time.time() - t0 < secs:
        try:
            last = pg.evaluate(BSTATE)
        except Exception as e:
            last = {'evaluate': str(e)[:80]}
        if last.get('button') and last.get('w', 0) > 0 and last.get('h', 0) > 0 and last.get('vis') == 'visible' and last.get('disp') != 'none':
            return True, fr, {'video': vstate, 'button': last, 'ms': int((time.time() - t0) * 1000)}
        time.sleep(0.2)
    return False, 'knopf', {'video': vstate, 'button': last}


# Beobachter im Service Worker (wie test_h1_cookie_context_ext): Zweck, Pfad und Antworttypen jeder Brückenanfrage.
OBS_ON = '''() => { if (self.__kadriObs) return true; self.__kadriObs = [];
  chrome.runtime.onConnect.addListener((p) => { if (p.name !== "kadri-xhr") return; const rec = { purpose: null, path: "", reply: [] }; self.__kadriObs.push(rec);
    const pm = p.postMessage.bind(p); p.postMessage = (m) => { rec.reply.push(m && m.t === "error" ? "error:" + m.msg : m && m.t === "type" ? "type:" + m.type : String(m && m.t)); return pm(m); };
    p.onMessage.addListener((m) => { if (m && m.t === "req") { rec.purpose = m.purpose; try { rec.path = new URL(m.url).pathname; } catch (e) {} } }); });
  return true; }'''


def bridge_seen(pg, path):
    try:
        sw = pg.context.service_workers[0]
        sw.evaluate(OBS_ON)
        return sw.evaluate('(p) => (self.__kadriObs || []).filter((r) => r.path === p)', path)
    except Exception:
        return None


def relay_case(pg, kind, name, q):
    """Ein Relaisversuch. → (Ergebnis 'OK'|'FAIL'|'INVALID', Stufe/Grund, Messwerte). Misst serverseitig wie unten."""
    pg.goto(BTOP + 'top?frame=' + urllib.parse.quote(page_for(CA + 'videos/' + name + q), safe=''))
    ok, fr, st = relay_ready(pg)
    if not ok:
        return 'INVALID', 'Voraussetzung ' + fr, st
    time.sleep(0.5)
    if bridge_seen(pg, '/videos/' + name) is None:
        return 'INVALID', 'Voraussetzung Beobachter im Service Worker', st
    i = len(S.LOG)
    tapped = real_tap(pg)
    t = time.time()
    while time.time() - t < 12 and not any_player(pg):
        time.sleep(0.3)
    time.sleep(2)
    e = probes(i, '/videos/' + name)
    opened = any_player(pg)
    seen = bridge_seen(pg, '/videos/' + name) or []
    after = [dict(origin=x['origin'], range=x['range'], dest=x['dest'], cookies=x['cookies']) for x in S.since(i, path='/videos/' + name)]
    m = dict(tapped=tapped, tap=dict(LAST_TAP), playerOpen=opened, probes=S.cls(e), ready=st, bridge=seen, afterTap=after)
    if not tapped:
        return 'INVALID', 'Tipp nicht zugestellt (%s)' % LAST_TAP.get('status'), m
    if kind == 'Positivkontrolle':
        return ('OK' if opened else 'FAIL'), 'Player offen' if opened else 'Player nicht offen', m
    if e:
        return 'FAIL', 'angemeldete Probe', m
    # Gültig ist die Negativkontrolle nur, wenn der Tipp den Ladeweg im iframe erreicht hat: Kadris eigene Seitenprobe
    # (Origin der Seite, ohne Cookies) nach dem Tipp. Sonst wäre „keine angemeldete Probe“ nicht aussagekräftig.
    if not any(x['origin'] == 'page' for x in after):
        return 'INVALID', 'Ladeweg im iframe nach dem Tipp nicht belegt (keine eigene Seitenprobe)', m
    return 'OK', 'Ladeweg erreicht (eigene Seitenprobe), keine angemeldete Probe', m


def run(ctx):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'},
                     {'name': 'strict', 'value': '1', 'domain': '.kadri-a.test', 'path': '/', 'sameSite': 'Strict'}])
    n = 0
    # ---------- Synthetische Auslöser: keine angemeldete Probe ----------
    for label, js in SYNTH.items():
        n += 1
        path = '/videos/h1t%d.mp4' % n
        open_page(pg, page_for(CA + path[1:] + '?auth=lax&nocors=1'))
        i = len(S.LOG)
        try:
            pg.evaluate(js)
        except Exception as e:
            invalid('P3-1 synthetisch: ' + label + ' – Seite erreicht den Knopf nicht (Fall nicht prüfbar)', str(e)[:120]); continue
        time.sleep(4)
        e = probes(i, path)
        opened = player_open(pg)
        report('synthetisch ' + label, playerOpen=opened, probes=S.cls(e))
        check('P3-1 synthetisch (offene Testoberfläche): ' + label + ' → keine angemeldete Typprobe', not e, dict(playerOpen=opened, probes=S.cls(e)))
        if opened:
            close(pg)
    # ---------- Positivkontrolle: echte Maus → genau eine angemeldete Probe, eigener Player dekodiert ----------
    open_page(pg, page_for(CA + 'videos/h1real.mp4?auth=lax&nocors=1'))
    i = len(S.LOG)
    tapped = real_tap(pg)
    ok = decoded(pg, 15)
    time.sleep(1.0)
    e = probes(i, '/videos/h1real.mp4')
    report('echte Maus', tapped=tapped, tap=dict(LAST_TAP), decoded=ok, probes=S.cls(e))
    if not tapped:
        invalid('P3-1 positiv echte Maus – echter Tipp nicht nachweislich zugestellt (%s)' % LAST_TAP.get('status'), '')
    else:
        check('P3-1 positiv: echter Tipp (Playwright-Maus, isTrusted) → genau eine angemeldete Probe mit Cookie, Wiedergabe', ok and len(e) == 1 and 'lax' in e[0]['cookies'], dict(decoded=ok, probes=S.cls(e)))
        # Quellwechsel der Seite nach dem Tipp erneuert das Budget nicht (Kandidatenrotation)
        i2 = len(S.LOG)
        pg.evaluate('''() => { const v = document.getElementById("v"); let k = 0; window.__rot = setInterval(() => { v.src = "%svideos/h1rot" + (k++ %% 20) + ".mp4?auth=lax&nocors=1"; }, 50); }''' % CA)
        time.sleep(3)
        pg.evaluate('() => clearInterval(window.__rot)')
        e2 = [x for x in S.since(i2) if x['origin'] == 'ext']
        check('P3-1: Quellwechsel der Seite nach dem echten Tipp → keine weitere angemeldete Probe', not e2, S.cls(e2))
        close(pg)
    # ---------- Positivkontrolle: echte Tastatur (Enter auf dem fokussierten Knopf) ----------
    open_page(pg, page_for(CA + 'videos/h1key.mp4?auth=lax&nocors=1'))
    i = len(S.LOG)
    pg.evaluate('() => %s.focus()' % SEL)
    focused = pg.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); return !!h && h.shadowRoot.activeElement === %s; }' % SEL)
    pg.keyboard.press('Enter')
    ok = decoded(pg, 15)
    time.sleep(1.0)
    e = probes(i, '/videos/h1key.mp4')
    report('echte Tastatur', focused=focused, decoded=ok, probes=S.cls(e))
    if not focused:
        invalid('P3-1 positiv echte Tastatur – Knopf nicht fokussierbar', '')
    else:
        check('P3-1 positiv: echte Tastatur (Enter auf dem Knopf) → genau eine angemeldete Probe, Wiedergabe', ok and len(e) == 1, dict(decoded=ok, probes=S.cls(e)))
    close(pg)
    # ---------- Relais eines eingebetteten Fensters: echter Tipp oben (Hauptseite B), Video im iframe A ----------
    # Positivkontrolle (CORS-fähige MP4, braucht keine Typprobe): der echte Tipp oben wirkt – Kadris Player öffnet.
    # Prüffall (MP4 ohne CORS: nur mit Typprobe abspielbar): keine angemeldete Probe aus dem eingebetteten Dokument.
    for kind, name, q in (('Positivkontrolle', 'h1frc.mp4', ''), ('Prüffall', 'h1fr.mp4', '?nocors=1')):
        res, why, m = relay_case(pg, kind, name, q)
        report('Relais iframe ' + kind, result=res, why=why, **(m if 'tapped' in m else {'state': m}))
        if res == 'INVALID':
            invalid('P3-1 Relais (%s) – %s' % (kind, why), m)
        elif kind == 'Positivkontrolle':
            check('P3-1 Relais Positivkontrolle: echter Tipp oben wirkt (Kadris Player für das Video im iframe offen)', res == 'OK', m)
        else:
            check('P3-1: echter Tipp oben, Video ohne CORS im eingebetteten Fenster (Relais) → keine angemeldete Probe', res == 'OK', m)
        if kind == 'Positivkontrolle':
            close_any(pg)


def main():
    S.start()
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1',
                                               '--ignore-certificate-errors', '--no-proxy-server'])
            try:
                run(ctx)
            finally:
                ctx.close()
    finally:
        S.stop()
    done()


if __name__ == '__main__':
    main()
    shutdown()
    raise SystemExit(exit_code())
