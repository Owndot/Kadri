"""Re-Audit MA4: angemeldete Typprobe in der PRODUKTFASSUNG (ohne Test-Hooks) mit echter Browserautomation.

Die Produktfassung wird aus diesem Arbeitsbaum ohne ZIP gebaut (tests/build_unpacked.js prod) – oder, für Mutationsläufe,
aus KADRI_PROD_EXT genommen. Kadris Knopf liegt dort in einem GESCHLOSSENEN Shadow-DOM: kein Test greift über die Seite
darauf zu, und es gibt kein HTMLElement.click(). Eingaben kommen nur als echte Zeigereingabe (CDP DOM.getDocument mit pierce
→ Box-Modell → Playwright-Maus). Geprüft:
  - Fassung: geschlossenes Shadow-DOM, keine Testmarkierung (Voraussetzung und Sicherheitsgrenze; offenes Shadow-DOM = FAIL)
  - Seitenskript (MAIN-Welt): Host-click, elementFromPoint, synthetische Zeiger-/Tastatur-/Videoereignisse – keine Öffnung,
    keine angemeldete Probe
  - echte Eingabe: genau eine angemeldete Probe (Cookie-NAME sess), eigener Player setzt die Quelle
  - Umschreiben von orig.src nach dem Tipp und Quellenwechsel nach dem Schließen: keine weitere Probe
  - zweiter echter Vorgang mit neuer Adresse: genau eine weitere Probe (positive Gegenkontrolle)
Server: tests/auth_probe_servers.py (Protokoll nur Pfade, Cookie-NAMEN, Zähler). isTrusted wird hier NICHT vorausgesetzt
(Wiedereinführung vor Gate 2, Restbefund P3-1)."""
import json, os, subprocess, tempfile, time, urllib.parse

import auth_probe_servers as S
import common
from common import check, done, exit_code, guarded, invalid, launch, shutdown, sync_playwright

A = 'http://www.kadri-a.test:8791/'
CA = 'http://cdn.kadri-a.test:8791/'
LABEL = 'Im Videoplayer öffnen'
HERE = os.path.dirname(os.path.abspath(__file__))


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def page_for(src):
    return A + 'page?src=' + urllib.parse.quote(src, safe='')


def find_nodes(node, pred, out):
    if pred(node): out.append(node)
    for k in ('children', 'shadowRoots'):
        for c in node.get(k, []) or []: find_nodes(c, pred, out)
    if node.get('templateContent'): find_nodes(node['templateContent'], pred, out)
    return out


def attrs(n):
    a = n.get('attributes') or []
    return dict(zip(a[0::2], a[1::2]))


def dom(cdp):
    return cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']


def box(cdp, label):
    for h in find_nodes(dom(cdp), lambda n: n.get('nodeName') == 'BUTTON' and attrs(n).get('aria-label') == label, []):
        try:
            q = cdp.send('DOM.getBoxModel', {'nodeId': h['nodeId']})['model']['border']
        except Exception:
            continue
        x, y = sum(q[0::2]) / 4, sum(q[1::2]) / 4
        if x > 0 and y > 0: return (x, y)
    return None


def shadow_modes(cdp):
    return [s.get('shadowRootType') for n in find_nodes(dom(cdp), lambda n: bool(n.get('shadowRoots')), []) for s in n['shadowRoots']]


def own_video_src(cdp):
    v = find_nodes(dom(cdp), lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (attrs(n).get('class') or '').split(), [])
    return attrs(v[0]).get('src', '') if v else None   # None = kein Kadri-Player offen


def wait_box(cdp, pg, label=LABEL, secs=15):
    t = time.time()
    while time.time() - t < secs:
        b = box(cdp, label)
        if b: return b
        pg.wait_for_timeout(200)
    return None


def real_tap(cdp, pg):
    b = wait_box(cdp, pg)
    if not b: return False
    pg.mouse.click(b[0], b[1])
    return True


def close_player(cdp, pg):
    """Schließen wie ein Nutzer: Steuerleiste per echtem Tipp einblenden, dann echter Tipp auf „Schließen“."""
    for _ in range(4):
        if own_video_src(cdp) is None: return True
        vp = pg.viewport_size or {'width': 400, 'height': 800}
        pg.mouse.click(vp['width'] / 2, vp['height'] / 2)
        pg.wait_for_timeout(500)
        b = box(cdp, 'Schließen')
        if b: pg.mouse.click(b[0], b[1])
        pg.wait_for_timeout(1200)
    return own_video_src(cdp) is None


def open_page(pg, url):
    pg.goto(url)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')


def ext(i, **f):
    return S.since(i, origin='ext', **f)


ATTACK = '''([x, y]) => {
  const hosts = Array.from(document.documentElement.querySelectorAll("*")).filter((e) => getComputedStyle(e).zIndex === "2147483647");
  const at = document.elementFromPoint(x, y);
  const targets = Array.from(new Set(hosts.concat(at ? [at] : []).concat(Array.from(document.body.parentNode.children))));
  for (const t of targets) {
    try { t.click(); } catch (e) {}
    for (const ty of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
      const Ev = ty.startsWith("pointer") ? PointerEvent : MouseEvent;
      try { t.dispatchEvent(new Ev(ty, { bubbles: true, composed: true, cancelable: true, clientX: x, clientY: y, isPrimary: true, pointerType: "touch" })); } catch (e) {}
    }
    try { t.focus && t.focus(); t.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, composed: true })); t.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", bubbles: true, composed: true })); } catch (e) {}
    try { t.dispatchEvent(new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true, composed: true })); } catch (e) {}
  }
  for (const e of Array.from(document.querySelectorAll("*"))) { if (e.shadowRoot) for (const b of e.shadowRoot.querySelectorAll("button")) { try { b.click(); } catch (x) {} } }
  const v = document.getElementById("v"); ["click", "dblclick", "touchend", "pointerup"].forEach((ty) => { try { v.dispatchEvent(new Event(ty, { bubbles: true, composed: true })); } catch (e) {} });
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "p", bubbles: true }));
}'''


def run(ctx, built):
    content = open(os.path.join(common.EXT, 'content.js'), encoding='utf-8').read()
    static_closed = "attachShadow({ mode: 'closed' })" in content and "attachShadow({ mode: 'open' })" not in content and 'data-kadri-test' not in content
    report('Fassung', ext=('gebaut' if built else 'KADRI_PROD_EXT'), closedShadow=static_closed)
    check('MA4 Produktfassung: geschlossenes Shadow-DOM, keine Testmarkierung im gebauten Inhaltsskript', static_closed, dict(closed=static_closed))
    ctx.add_cookies([{'name': 'sess', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'}])
    pg = ctx.new_page()
    cdp = ctx.new_cdp_session(pg)
    src = CA + 'videos/ma4a.mp4?auth=1&nocors=1'
    open_page(pg, page_for(src))
    b = wait_box(cdp, pg)
    modes = shadow_modes(cdp)
    page_sees = pg.evaluate('() => Array.from(document.querySelectorAll("*")).filter((e) => e.shadowRoot).length')
    report('Laufzeit', shadowModes=modes, pageVisibleShadowRoots=page_sees, button=bool(b))
    if not b:
        invalid('MA4: Kadri-Knopf in der Produktfassung nicht erreicht – keine Aussage', 'kein Knopf')
        return
    check('MA4 Laufzeit: Kadris Oberfläche liegt in einem geschlossenen Shadow-DOM (für die Seite unsichtbar)', 'closed' in modes and 'open' not in modes and page_sees == 0,
          dict(modes=modes, pageVisible=page_sees))

    # Seitenskript-Angriffe (MAIN-Welt)
    i = len(S.LOG)
    pg.evaluate(ATTACK, [b[0], b[1]])
    pg.wait_for_timeout(5000)
    opened = own_video_src(cdp)
    n_script = len(ext(i, path='/videos/ma4a.mp4'))
    report('Seitenskript', authProbes=n_script, playerOpen=opened is not None)

    # echte Eingabe in frischem Dokument
    open_page(pg, page_for(src))
    i = len(S.LOG)
    tapped = real_tap(cdp, pg)
    pg.wait_for_timeout(8000)
    e = ext(i, path='/videos/ma4a.mp4')
    own = own_video_src(cdp)
    report('echte Eingabe', found=tapped, authProbes=S.cls(e), ownSrc=bool(own))
    real_ok = tapped and len(e) == 1 and 'sess' in e[0]['cookies'] and bool(own)
    check('MA4 echte Eingabe (Produktfassung): genau eine angemeldete Typprobe (Cookie sess), eigener Player setzt die Quelle', real_ok,
          dict(tapped=tapped, authProbes=len(e), ownSrc=bool(own)))
    # (das Negativergebnis des Seitenskripts zählt nur, wenn die echte Eingabe denselben Weg tatsächlich auslöst)
    guarded('MA4 Seitenskript (Host-click, elementFromPoint, synthetische Zeiger/Tastatur, Video-Ereignisse): keine Öffnung, keine angemeldete Probe',
            n_script == 0 and opened is None, real_ok, dict(authProbes=n_script, playerOpen=opened is not None),
            why='positive Kontrolle (echte Eingabe → genau eine Probe) nicht erfüllt')

    # Umschreiben von orig.src nach dem Tipp
    i = len(S.LOG)
    pg.evaluate('''() => { let n = 0; window.__rot = setInterval(() => { const v = document.getElementById("v"); v.src = "%svideos/ma4rot" + (n++) + ".mp4?auth=1&nocors=1"; v.play().catch(() => {}); }, 60); }''' % CA)
    pg.wait_for_timeout(6000)
    pg.evaluate('() => clearInterval(window.__rot)')
    rot = [x for x in ext(i) if x['path'].startswith('/videos/ma4rot')]
    check('MA4 nach dem echten Tipp: Umschreiben von orig.src (~100 Adressen) erzeugt keine angemeldete Probe', not rot, dict(authProbes=len(rot)))
    closed = close_player(cdp, pg)
    i = len(S.LOG)
    pg.evaluate('() => { const v = document.getElementById("v"); v.src = "%svideos/ma4after.mp4?auth=1&nocors=1"; v.play().catch(() => {}); }' % CA)
    pg.wait_for_timeout(5000)
    guarded('MA4 nach dem Schließen: Quellenwechsel der Seite ohne Tipp erzeugt keine angemeldete Probe', not ext(i), closed,
            dict(ext=S.cls(ext(i))), why='Player ließ sich nicht per echter Eingabe schließen')

    # zweiter echter Vorgang, neue Adresse (positive Gegenkontrolle)
    open_page(pg, page_for(CA + 'videos/ma4after.mp4?auth=1&nocors=1'))
    i = len(S.LOG)
    t2 = real_tap(cdp, pg)
    pg.wait_for_timeout(7000)
    e2 = ext(i, path='/videos/ma4after.mp4')
    check('MA4 zweiter echter Vorgang (neue Adresse): genau eine weitere angemeldete Probe', t2 and len(e2) == 1, dict(tapped=t2, ext=S.cls(e2)))
    close_player(cdp, pg)
    pg.close()


prod = os.environ.get('KADRI_PROD_EXT')
built = False
if not prod:
    prod = tempfile.mkdtemp(prefix='kadri-prod-')
    r = subprocess.run(['node', os.path.join(HERE, 'build_unpacked.js'), prod, 'prod'], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout + r.stderr)
        raise SystemExit(2)
    built = True
common.EXT = prod   # launch() lädt diese Fassung
S.start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1, MAP *.kadri-b.test 127.0.0.1',
                                           '--ignore-certificate-errors', '--no-proxy-server'])
        try:
            run(ctx, built)
        finally:
            ctx.close()
finally:
    S.stop()
    shutdown()
done()
raise SystemExit(exit_code())
