"""Unabhängige v2-Prüfungen der Diagnose (Kopiersperre, normale Kopierwege, Lifecycle). Kein Teil der Produkttests.

Audit von dev/privacy-lifecycle-v2 @ 4794dce gegen v1 5ed0583. Nur lokale synthetische Daten: Loopback-Testserver aus
tests/common.py, Testseiten aus tests/web, keine echten Konten oder Ziele.

Beobachtung von außen: CDP-DOM mit pierce (auch geschlossenes Shadow-DOM), DOM.getNodeForLocation als Treffertest,
echte Playwright-Maus/-Tastatur, navigator.clipboard.readText() des Testprofils.
Fehlerinjektion nur in Abschnitt C/P: navigator.clipboard.writeText im isolierten Inhaltsskript wird durch eine
Warteschlange ersetzt, die jeden Auftrag festhält, bis der Prüfer ihn freigibt (dann ECHTER Schreibvorgang über die
Original-API, Inhalt danach über readText geprüft) oder ablehnt (NotAllowedError, z. B. fehlende Aktivierung).
Produktlogik wird nicht ersetzt.

Aufruf: OWN_MODE=prod|test OWN_PART=all|clip|life|http|player python3 own_v2_checks.py <tests-Verzeichnis des Stands>
"""
import os, sys, time, json
TESTS = os.path.abspath(sys.argv[1])
sys.path.insert(0, TESTS)
import common
from common import B, PORT, check, done, launch, shutdown, sync_playwright

MODE = os.environ.get('OWN_MODE', 'prod')
PART = os.environ.get('OWN_PART', 'all')
common.EXT = os.path.join(TESTS, '..', 'dist', 'chrome' if MODE == 'prod' else 'test')
REQ = []
_orig = common.Q.send_head
def _logged(self):
    REQ.append(self.path)
    return _orig(self)
common.Q.send_head = _logged

def info(name, val=''):
    print('INFO ' + name + ('  – ' + json.dumps(val, ensure_ascii=False)[:500] if val != '' else ''), flush=True)

SESS = {}
def cdp(pg):
    if id(pg) not in SESS: SESS[id(pg)] = pg.context.new_cdp_session(pg)
    return SESS[id(pg)]
def attrs(n):
    a = n.get('attributes') or []
    return dict(zip(a[0::2], a[1::2]))
def nodes(pg, pred):
    root = cdp(pg).send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    return common._find(root, pred, [])
def cls(n): return (attrs(n).get('class') or '').split()
def diag_nodes(pg): return nodes(pg, lambda n: n.get('nodeName') == 'DIV' and 'diag' in cls(n))
def in_diag(pg, pred):
    out = []
    for d in diag_nodes(pg): common._find(d, pred, out)
    return out
def oid(pg, node): return cdp(pg).send('DOM.resolveNode', {'backendNodeId': node['backendNodeId']})['object']['objectId']
def call(pg, objid, fn):
    r = cdp(pg).send('Runtime.callFunctionOn', {'objectId': objid, 'functionDeclaration': fn, 'returnByValue': True})
    return r.get('result', {}).get('value')
def textarea(pg):
    t = in_diag(pg, lambda n: n.get('nodeName') == 'TEXTAREA')
    return oid(pg, t[0]) if t else None
def field(pg):
    o = textarea(pg)
    return call(pg, o, 'function(){return this.value}') if o else None
def selected_all(pg):
    o = textarea(pg)
    return bool(o) and call(pg, o, 'function(){return this.value.length>0&&this.selectionStart===0&&this.selectionEnd===this.value.length}')
def status(pg):
    s = in_diag(pg, lambda n: attrs(n).get('role') == 'status')
    return (call(pg, oid(pg, s[0]), 'function(){return this.textContent}') or '') if s else None
def button(pg, c=None, text=None):
    for b in in_diag(pg, lambda n: n.get('nodeName') == 'BUTTON'):
        if c and c in cls(b): return b
        if text and call(pg, oid(pg, b), 'function(){return this.textContent}') == text: return b
    return None
def disabled(pg, c):
    b = button(pg, c)
    return bool(b) and call(pg, oid(pg, b), 'function(){return this.disabled}')
def center(pg, node):
    q = cdp(pg).send('DOM.getBoxModel', {'backendNodeId': node['backendNodeId']})['model']['border']
    return sum(q[::2]) / 4, sum(q[1::2]) / 4
def on_top(pg, node, x, y):
    hit = cdp(pg).send('DOM.getNodeForLocation', {'x': int(x), 'y': int(y), 'includeUserAgentShadowDOM': False, 'ignorePointerEventsNone': True})
    if hit.get('backendNodeId') == node['backendNodeId']: return True
    h = cdp(pg).send('DOM.resolveNode', {'backendNodeId': hit['backendNodeId']})['object']['objectId']
    r = cdp(pg).send('Runtime.callFunctionOn', {'objectId': oid(pg, node), 'functionDeclaration': 'function(h){return this.contains(h)}',
                                                 'arguments': [{'objectId': h}], 'returnByValue': True})
    return bool(r.get('result', {}).get('value'))   # Treffer auf ein Kind des Knopfs (z. B. Symbol) zählt als Knopf
def real_click(pg, c=None, text=None):
    b = button(pg, c, text)
    if not b: return False
    x, y = center(pg, b); top = on_top(pg, b, x, y)
    pg.mouse.click(x, y)
    return top
def open_dialog(pg, sw):
    sw.evaluate("""async () => { const [t] = await chrome.tabs.query({active: true, currentWindow: true});
        await chrome.tabs.sendMessage(t.id, {t: 'kadri-menu'}, {frameId: 0}); }""")
    t0 = time.time()
    while time.time() - t0 < 8:
        if diag_nodes(pg) and textarea(pg): return True
        time.sleep(0.1)
    return False
def clip(pg):
    try: return pg.evaluate('navigator.clipboard.readText()')
    except Exception as e: return 'ERR:' + type(e).__name__
def kind(t):
    if not isinstance(t, str): return repr(t)
    return 'full' if t.startswith('Kadri 1.') else 'anon' if t.startswith('Kadri – anonymisierte Diagnose') else t[:40]
def claims_success(s): return 'kopiert' in (s or '') and 'Noch nicht kopiert' not in (s or '')
def wait(pred, secs=3.0, step=0.05):
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            if pred(): return round(time.time() - t0, 2)
        except Exception: pass
        time.sleep(step)
    return None
def toasts(pg):
    return [call(pg, oid(pg, n), 'function(){return this.textContent}') for n in nodes(pg, lambda n: 'toast' in cls(n) and 'on' in cls(n))]
def page_textareas(pg):
    pg.evaluate("""() => { if (window.__ownObs) return; window.__ownFields = 0; window.__ownObs = new MutationObserver(rs => {
        for (const r of rs) for (const n of r.addedNodes) if (n.nodeName === 'TEXTAREA') window.__ownFields++; });
        window.__ownObs.observe(document.documentElement, {childList: true, subtree: true}); }""")

class World:
    """Isolierte Welt des Inhaltsskripts im Hauptframe (nur für die Warteschlange der Zwischenablage)."""
    INJ = r"""(() => { if (window.__ownQ) return 'schon';
        const real = navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText.bind(navigator.clipboard) : null;
        window.__ownQ = []; window.__ownW = [];
        const kind = t => t.startsWith('Kadri 1.') ? 'full' : t.startsWith('Kadri – anonymisierte Diagnose') ? 'anon' : 'other';
        navigator.clipboard.writeText = t => new Promise((res, rej) => { __ownW.push(kind(String(t))); __ownQ.push({t: String(t), res, rej}); });
        window.__ownRel = async ok => { const x = __ownQ.shift(); if (!x) return 'none';
            if (!ok) { x.rej(new DOMException('synthetisch', 'NotAllowedError')); return 'rejected'; }
            try { await real(x.t); x.res(); return 'written'; } catch (e) { x.rej(e); return 'real-failed ' + e.name; } };
        return 'ok'; })()"""
    def __init__(self, pg):
        self.pg, s = pg, pg.context.new_cdp_session(pg)
        ctxs = []
        s.on('Runtime.executionContextCreated', lambda e: ctxs.append(e['context']))
        s.send('Runtime.enable'); time.sleep(0.4)
        fid = s.send('Page.getFrameTree')['frameTree']['frame']['id']
        c = [x for x in ctxs if (x.get('auxData') or {}).get('frameId') == fid and (x.get('auxData') or {}).get('type') == 'isolated'
             and str(x.get('origin', '')).startswith('chrome-extension://')]
        self.s, self.id = s, (c[-1]['id'] if c else None)
    def run(self, js, aw=False):
        r = self.s.send('Runtime.evaluate', {'contextId': self.id, 'expression': js, 'returnByValue': True, 'awaitPromise': aw})
        return r.get('result', {}).get('value')
    def inject(self): return self.run(self.INJ)
    def writes(self): return self.run('__ownW.slice()')
    def pending(self): return self.run('__ownQ.length')
    def release(self, ok=True):
        r = self.run('__ownRel(%s)' % ('true' if ok else 'false'), aw=True); time.sleep(0.3); return r
    def reset_log(self): self.run('__ownW.splice(0)')

def fresh(p, extra=None, perms=True):
    ctx, sw, _ = launch(p, extra_args=extra) if extra else launch(p)
    if perms: ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B.rstrip('/'))
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    return ctx, sw, pg, errs
def play(pg, url, audible=False):
    pg.goto(url)
    pg.wait_for_function('document.querySelector("video") && document.querySelector("video").currentTime > 0.3', timeout=20000)
    if audible: pg.evaluate('document.querySelector("video").muted = false'); time.sleep(1.0)
def pill_button(pg, label):
    b = nodes(pg, lambda n: n.get('nodeName') == 'BUTTON' and attrs(n).get('aria-label') == label)
    return b[0] if b else None
def long_press(pg):
    """Echter Langdruck (850 ms) auf Kadris Knopf. → 'zugestellt' | 'verdeckt' | 'kein Knopf'"""
    if not wait(lambda: pill_button(pg, 'Im Videoplayer öffnen') and nodes(pg, lambda n: 'pill' in cls(n) and 'on' in cls(n)), 10): return 'kein Knopf'
    b = pill_button(pg, 'Im Videoplayer öffnen'); x, y = center(pg, b)
    if not on_top(pg, b, x, y): return 'verdeckt'
    pg.mouse.move(x, y); pg.mouse.down(); time.sleep(0.85); pg.mouse.up(); time.sleep(0.3)
    return 'zugestellt'
def share_via_sheet(pg):
    """Echter Tipp auf ⬇ und auf „Teilen …“ im Download-Blatt (Linkkopie ohne navigator.share). → Status"""
    if not wait(lambda: pill_button(pg, 'Video speichern') and nodes(pg, lambda n: 'pill' in cls(n) and 'on' in cls(n)), 10): return 'kein Knopf'
    b = pill_button(pg, 'Video speichern'); x, y = center(pg, b)
    if not on_top(pg, b, x, y): return 'verdeckt'
    pg.mouse.click(x, y)
    it = None
    def find_item():
        nonlocal it
        for n in nodes(pg, lambda n: 'dli' in cls(n)):
            if (call(pg, oid(pg, n), 'function(){return this.textContent}') or '').startswith('Teilen'): it = n; return True
        return False
    if not wait(find_item, 6): return 'kein Eintrag'
    x, y = center(pg, it); pg.mouse.click(x, y); time.sleep(0.5)
    return 'zugestellt'

with sync_playwright() as p:
    # ============ C: Kopiersperre mit gesteuerten Browserantworten, echter Inhalt der Zwischenablage ============
    if PART in ('all', 'clip'):
        ctx, sw, pg, errs = fresh(p)
        try:
            play(pg, B + 'direct.html', audible=True)
            n0 = len(REQ); time.sleep(1.5); idle = len(REQ) - n0
            pg.evaluate("navigator.clipboard.writeText('OWN_START')")
            n1 = len(REQ); open_dialog(pg, sw); time.sleep(1.0)
            check('V2-A1 Öffnen: anonymes Feld, Zwischenablage unverändert, Fokus im Feld',
                  kind(field(pg)) == 'anon' and clip(pg) == 'OWN_START'
                  and call(pg, textarea(pg), 'function(){return this.getRootNode().activeElement===this}'))
            d = diag_nodes(pg)[0]; a = attrs(d)
            lab = nodes(pg, lambda n: attrs(n).get('id') == a.get('aria-labelledby'))
            txt = call(pg, oid(pg, d), 'function(){return this.textContent}') or ''
            check('V2-A2 Dialog benannt, Feld beschriftet, Warnung vor Hosts/Pfaden/IDs sichtbar',
                  a.get('role') == 'dialog' and bool(lab) and bool(call(pg, textarea(pg), 'function(){return this.getAttribute("aria-label")}'))
                  and 'Hosts, Pfade' in txt, a)
            w = World(pg); info('isolierte Welt gefunden, Warteschlange', w.inject() if w.id else None)
            if not w.id:
                common.not_run('V2-C* gesteuerte Zwischenablage', 'isolierte Welt nicht gefunden')
                raise SystemExit
            # C1 = früherer OWN-C3: Vollkopie hängt, dann anonym
            pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'dfull'); time.sleep(0.2)
            real_click(pg, 'danon'); time.sleep(0.2)
            s1 = status(pg)
            check('V2-C1a OWN-C3: Folgewunsch wartet sichtbar ohne Erfolgsanzeige, beide Knöpfe gesperrt, nichts geschrieben',
                  'Noch nicht kopiert' in s1 and not claims_success(s1) and disabled(pg, 'dfull') and disabled(pg, 'danon')
                  and w.writes() == ['full'] and clip(pg) == 'OWN_RESET', s1)
            w.release(True)
            s2, c2 = status(pg), clip(pg)
            check('V2-C1b nach Bestätigung der Vollkopie startet genau eine anonyme Kopie, noch ohne Erfolgsanzeige',
                  kind(c2) == 'full' and w.writes() == ['full', 'anon'] and w.pending() == 1 and not claims_success(s2), [kind(c2), s2])
            w.release(True)
            c3, f3, s3 = clip(pg), field(pg), status(pg)
            check('V2-C1c Endzustand: Zwischenablage = Feld = anonym, Status „Anonymisierte Diagnose kopiert“',
                  kind(c3) == 'anon' and c3 == f3 and s3 == 'Anonymisierte Diagnose kopiert', [kind(c3), kind(f3), s3])
            # C2 = Gegenrichtung: anonyme Kopie hängt, echter Klick auf Voll
            w.reset_log(); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'danon'); time.sleep(0.2)
            top = real_click(pg, 'dfull'); time.sleep(0.3)
            check('V2-C2a Gegenrichtung: Vollknopf gesperrt, echter Klick löst nichts aus', disabled(pg, 'dfull') and w.writes() == ['anon'] and top, w.writes())
            w.release(True); time.sleep(1.0)
            c, s = clip(pg), status(pg)
            check('V2-C2b keine nachträgliche Vollkopie; Zwischenablage anonym, Status passt', w.writes() == ['anon'] and kind(c) == 'anon'
                  and s == 'Anonymisierte Diagnose kopiert' and not disabled(pg, 'dfull'), [w.writes(), kind(c), s])
            real_click(pg, 'dfull'); time.sleep(0.2); w.release(True)
            c, s = clip(pg), status(pg)
            check('V2-C2c erneuter echter Klick nach Abschluss kopiert die Vollfassung mit Warnstatus',
                  kind(c) == 'full' and c == field(pg) and s.startswith('Vollständige Diagnose kopiert'), s)
            # C3: Vollkopie verzögert abgelehnt
            w.reset_log(); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'dfull'); time.sleep(0.2); w.release(False)
            s = status(pg)
            check('V2-C3 verzögerte Ablehnung: manueller Weg (markiert), kein Erfolg, Zwischenablage unverändert',
                  'manuell' in s and not claims_success(s) and selected_all(pg) and clip(pg) == 'OWN_RESET', s)
            # C4: anonyme Folgekopie abgelehnt (fehlende Aktivierung nachgestellt)
            w.reset_log(); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'dfull'); time.sleep(0.2); real_click(pg, 'danon'); time.sleep(0.2)
            w.release(True); w.release(False)
            c, s = clip(pg), status(pg)
            check('V2-C4 abgelehnte anonyme Folgekopie: ehrliche Warnung (Vollfassung kann in der Zwischenablage stehen), Text markiert',
                  w.writes() == ['full', 'anon'] and kind(c) == 'full' and 'manuell' in s and 'Vollfassung' in s and not claims_success(s)
                  and selected_all(pg) and kind(field(pg)) == 'anon', [kind(c), s])
            # C5: Schließen während laufender Vollkopie, Wiederöffnen
            w.reset_log(); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'dfull'); time.sleep(0.2); real_click(pg, text='Schließen'); time.sleep(0.3)
            gone = not diag_nodes(pg)
            open_dialog(pg, sw); time.sleep(0.3)
            s = status(pg)
            check('V2-C5a Wiederöffnen während laufender Kopie: Hinweis „läuft“, Vollknopf gesperrt, Feld frisch anonym',
                  gone and 'läuft' in s and disabled(pg, 'dfull') and kind(field(pg)) == 'anon', s)
            w.release(True); time.sleep(0.8)
            c, s = clip(pg), status(pg)
            check('V2-C5b fremder Abschluss: Hinweis „Vorheriger Kopiervorgang beendet“, kein Erfolg einer späteren Aktion, keine Folgekopie',
                  s == 'Vorheriger Kopiervorgang beendet.' and not claims_success(s) and w.writes() == ['full'] and not disabled(pg, 'dfull'), [kind(c), s])
            info('C5 Inhalt der Zwischenablage nach fremdem Abschluss (Browserauftrag nicht rücknehmbar)', kind(c))
            # C6: Schließen (Escape), Wiederöffnen, anonyme Auswahl wartet auf den laufenden Auftrag
            w.reset_log(); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'dfull'); time.sleep(0.2); pg.keyboard.press('Escape'); time.sleep(0.3)
            esc = not diag_nodes(pg)
            open_dialog(pg, sw); real_click(pg, 'danon'); time.sleep(0.2)
            s_q = status(pg)
            w.release(True); w.release(True)
            c, s = clip(pg), status(pg)
            check('V2-C6 Escape schließt; nach Wiederöffnen wartet die anonyme Auswahl und wird erst danach bestätigt',
                  esc and 'Noch nicht kopiert' in s_q and w.writes() == ['full', 'anon'] and kind(c) == 'anon' and s == 'Anonymisierte Diagnose kopiert', [s_q, s])
            # C7: Auswahl ungültig (SPA-Navigation) während Vormerkung
            w.reset_log(); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'dfull'); time.sleep(0.2); real_click(pg, 'danon'); time.sleep(0.2)
            pg.evaluate("history.pushState(null, '', '/own-anders.html')")
            lat = wait(lambda: field(pg) == '' and 'gewechselt' in (status(pg) or ''), 2.0)
            w.release(True); time.sleep(0.8)
            c, s = clip(pg), status(pg)
            check('V2-C7 Navigation verwirft Vormerkung und Bericht: kein anonymer Nachschreibvorgang, keine Erfolgsanzeige',
                  lat is not None and w.writes() == ['full'] and field(pg) == '' and not claims_success(s) and 'gewechselt' in s, [lat, s])
            info('C7 Zwischenablage nach verworfener Vormerkung (zuvor ausdrücklich gewählte Vollfassung des alten Stands)', kind(c))
            pg.evaluate("history.pushState(null, '', '/direct.html')"); time.sleep(0.5)
            # L: normale Kopierwege bei offener Diagnose und bei laufender Kopie
            page_textareas(pg); w.reset_log(); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            lp = long_press(pg)
            info('Langdruck bei offener Diagnose – Zustellung', lp)
            if lp == 'zugestellt':
                check('V2-L1 Langdruck bei offener Diagnose: blockiert mit Hinweis, Zwischenablage unverändert',
                      any('blockiert' in t for t in toasts(pg)) and w.writes() == [] and clip(pg) == 'OWN_RESET', toasts(pg))
            else:
                info('V2-L1 Knopf von der Diagnose verdeckt – Langdruck bei offener Diagnose nicht erreichbar (Zustand)', lp)
            real_click(pg, 'dfull'); time.sleep(0.2); real_click(pg, text='Schließen'); time.sleep(0.3)
            lp2 = long_press(pg); t2 = toasts(pg)
            common.guarded('V2-L2 Langdruck während einer laufenden Kopie nach Schließen: blockiert, kein zweiter Auftrag',
                           any('blockiert' in t for t in t2) and w.writes() == ['full'], lp2 == 'zugestellt', [lp2, t2], 'Langdruck nicht zugestellt')
            w.release(True); time.sleep(1.2)
            lp3 = long_press(pg)
            if lp3 == 'zugestellt': w.release(True)
            t3, c = toasts(pg), clip(pg)
            common.guarded('V2-L3 danach: Langdruck kopiert anonym, Erfolg erst nach Bestätigung, kein Seitenfeld',
                           kind(c) == 'anon' and any(t == 'Anonymisierte Diagnose kopiert' for t in t3) and pg.evaluate('window.__ownFields') == 0,
                           lp3 == 'zugestellt', [lp3, t3, kind(c)], 'Langdruck nicht zugestellt')
            check('V2-A3 keine Seitenfehler', not errs, errs)
            info('Anfragen an den Loopback-Server: Leerlauf 1,5 s / ab Öffnen bis Ende C', [idle, len(REQ) - n1])
        except SystemExit:
            pass
        finally:
            ctx.close()

        # ============ R: echte Zwischenablage ohne Injektion, schnelle Klicks, Linkkopie, Netzruhe ============
        ctx, sw, pg, errs = fresh(p)
        try:
            play(pg, B + 'direct.html', audible=True)
            n0 = len(REQ); time.sleep(1.5); idle = REQ[n0:]
            n1 = len(REQ); open_dialog(pg, sw); time.sleep(1.5); w_open = REQ[n1:]
            n2 = len(REQ); real_click(pg, 'dfull'); time.sleep(1.5); w_full = REQ[n2:]
            n3 = len(REQ); real_click(pg, 'danon'); time.sleep(1.5); w_anon = REQ[n3:]
            info('Anfragen je 1,5-s-Fenster (Leerlauf/Öffnen/Voll/Anonym)', [len(idle), len(w_open), len(w_full), len(w_anon)])
            check('V2-N1 Öffnen, Voll- und anonyme Kopie lösen keine HTTP-Anfrage aus (höchstens Leerlaufniveau)',
                  max(len(w_open), len(w_full), len(w_anon)) <= len(idle), [idle, w_open, w_full, w_anon])
            for order in (('dfull', 'danon'), ('danon', 'dfull')):
                real_click(pg, order[0]); real_click(pg, order[1]); time.sleep(1.2)
                c, s, f = clip(pg), status(pg), field(pg)
                ok = (kind(c) == 'anon' and s == 'Anonymisierte Diagnose kopiert') or (kind(c) == 'full' and s.startswith('Vollständige Diagnose kopiert'))
                check('V2-R schnelle echte Klicks %s→%s: Status beschreibt den tatsächlichen Inhalt der Zwischenablage' % order,
                      ok and c == f, [kind(c), kind(f), s])
            real_click(pg, text='Schließen'); time.sleep(0.3)
            page_textareas(pg); pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            info('navigator.share im Seitenkontext vorhanden', pg.evaluate('!!navigator.share'))
            r = share_via_sheet(pg); time.sleep(0.8)
            c, t = clip(pg), toasts(pg)
            common.guarded('V2-K1 Linkkopie (Download-Blatt „Teilen …“) im sicheren Kontext funktioniert: Link in der Zwischenablage, Erfolgshinweis',
                           c.endswith('/clip.webm') and any(x.startswith('Link kopiert') for x in t) and pg.evaluate('window.__ownFields') == 0,
                           r == 'zugestellt', [r, c[-30:] if isinstance(c, str) else c, t], 'Blatt/Eintrag nicht erreichbar')
            check('V2-R3 keine Seitenfehler', not errs, errs)
        finally:
            ctx.close()

    # ============ H: unsicherer HTTP-Kontext ohne Clipboard-API (diag.test → 127.0.0.1) ============
    if PART in ('all', 'http'):
        ctx, sw, pg, errs = fresh(p)
        try:
            play(pg, 'http://diag.test:%d/direct.html' % PORT, audible=True)
            page_textareas(pg)
            w = World(pg)
            info('isSecureContext / Clipboard-API im Inhaltsskript', [pg.evaluate('isSecureContext'), w.run('!!(navigator.clipboard && navigator.clipboard.writeText)') if w.id else None])
            lp = long_press(pg); t_lp = toasts(pg); time.sleep(2.5)
            r = share_via_sheet(pg); time.sleep(0.8); t_sh = toasts(pg)
            fields = pg.evaluate('window.__ownFields')
            other = ctx.new_page(); other.goto(B + 'direct.html'); other.bring_to_front(); time.sleep(0.5)
            c = clip(other)
            info('HTTP: Langdruck-Hinweis / Link-Hinweis / Seitenfelder / Zwischenablage', [lp, t_lp, r, t_sh, fields, kind(c) if not str(c).startswith('http') else c[-30:]])
            common.guarded('V2-H1 HTTP ohne API: Langdruck meldet „Kopieren nicht möglich“, kein Seitenfeld',
                           any(x == 'Kopieren nicht möglich' for x in t_lp) and fields == 0, lp == 'zugestellt', [lp, t_lp], 'Langdruck nicht zugestellt')
            common.guarded('V2-H2 HTTP ohne API: Linkkopie ohne Seitenfeld, Hinweis entspricht dem Ergebnis („Kopieren nicht möglich“)',
                           any(x == 'Kopieren nicht möglich' for x in t_sh) and not any(x.startswith('Link kopiert') for x in t_sh) and fields == 0,
                           r == 'zugestellt', [r, t_sh, fields], 'Blatt/Eintrag nicht erreichbar')
            info('HTTP: Funktion „Link kopieren“ verfügbar (Link tatsächlich in der Zwischenablage; v1 über Seitenfeld, v2 nicht)', isinstance(c, str) and c.endswith('/clip.webm'))
        finally:
            ctx.close()

    # ============ F: Lifecycle (echte Zwischenablage, keine Injektion) ============
    if PART in ('all', 'life'):
        ctx, sw, pg, errs = fresh(p)
        try:
            play(pg, B + 'spa.html'); time.sleep(1.0)
            open_dialog(pg, sw); real_click(pg, 'dfull'); time.sleep(0.6)
            full1 = field(pg)
            pg.evaluate('switchTo()')
            lat = wait(lambda: field(pg) == '' and 'gewechselt' in (status(pg) or ''), 2.0)
            check('V2-F1 (OWN-F1) SPA-Wechsel: alter Vollbericht verschwindet, Hinweis „gewechselt“', '/spa.html' in (full1 or '') and lat is not None, lat)
            info('F1 Latenz bis zur Verwerfung (s)', lat)
            time.sleep(1.5); real_click(pg, 'dfull'); time.sleep(0.6)
            f2 = field(pg) or ''
            check('V2-F2 (OWN-F2) neue Auswahl zeigt den neuen Pfad', '/video/jetzt-folge' in f2 and '/spa.html' not in f2)
            pg.go_back(wait_until='commit')
            lat = wait(lambda: field(pg) == '' and 'gewechselt' in (status(pg) or ''), 2.0)
            check('V2-F3 Zurück (popstate) verwirft den Bericht', lat is not None, lat)
            real_click(pg, 'dfull'); time.sleep(0.6)
            pg.evaluate("location.hash = 'own'")
            check('V2-F4 Fragmentwechsel verwirft den Bericht', wait(lambda: field(pg) == '' and 'gewechselt' in (status(pg) or ''), 2.0) is not None)
            real_click(pg, text='Schließen')
            # Quellen-, Element- und Seitenänderungen auf einer statischen Seite
            play(pg, B + 'direct.html'); open_dialog(pg, sw); real_click(pg, 'dfull'); time.sleep(0.6)
            pg.evaluate("document.querySelector('video').src = '/clip.mp4'")
            lat = wait(lambda: field(pg) == '' and 'gewechselt' in (status(pg) or ''), 2.0)
            check('V2-F5 Medienwechsel verwirft den Bericht (Ereignis)', lat is not None, lat)
            pg.wait_for_function('document.querySelector("video").currentTime > 0.2', timeout=15000)
            real_click(pg, 'dfull'); time.sleep(0.6)
            pg.evaluate("const v2 = document.createElement('video'); v2.muted = true; v2.style.width='120px'; document.body.append(v2)")
            time.sleep(1.2)
            info('F6 weiteres Video eingefügt: Bericht verworfen', field(pg) == '')
            real_click(pg, 'dfull'); time.sleep(0.6)
            pg.evaluate("document.getElementById('v').remove()")
            lat = wait(lambda: field(pg) == '' and 'gewechselt' in (status(pg) or ''), 2.0)
            check('V2-F7 abgetrenntes Video: Bericht verworfen', lat is not None, lat)
            real_click(pg, 'dfull'); time.sleep(0.6); f7 = field(pg) or ''
            check('V2-F8 Vollfassung ohne verbundenes Video wird fehlerfrei erstellt', kind(f7) == 'full' and not errs,
                  [l[:60] for l in f7.split('\n') if l.startswith(('Video', 'Videos'))][:4])
            o_old = textarea(pg)
            open_dialog(pg, sw); time.sleep(0.3)
            check('V2-F9 Wiederöffnen ersetzt den Dialog; altes Feld getrennt und leer',
                  call(pg, o_old, 'function(){return [this.isConnected, this.value.length]}') == [False, 0] and len(diag_nodes(pg)) == 1)
            # Kadri-Element von der Seite entfernt
            host = [n for n in nodes(pg, lambda n: bool(n.get('shadowRoots'))) if any(common._find(sr, lambda m: 'diag' in cls(m), []) for sr in n['shadowRoots'])]
            o_ta = textarea(pg)
            if host:
                call(pg, oid(pg, host[0]), 'function(){this.remove(); return true}'); time.sleep(1.5)   # wie eine Seite, die ihr DOM neu aufbaut
                st = call(pg, o_ta, 'function(){return [this.isConnected, this.value.length]}')
                info('F10 Kadri-Element von der Seite entfernt: [Feld verbunden, Länge]', st)
                check('V2-F10 entferntes Kadri-Element: Dialog geräumt (Feld getrennt und leer), Wiederöffnen funktioniert',
                      st == [False, 0] and open_dialog(pg, sw) and kind(field(pg)) == 'anon', st)
            else:
                common.not_run('V2-F10 Kadri-Element entfernen', 'Element nicht gefunden')
            # Fokus
            real_click(pg, text='Schließen')
            pg.evaluate("const b = document.createElement('button'); b.id='ownfocus'; b.textContent='x'; document.body.prepend(b); b.focus()")
            open_dialog(pg, sw); pg.keyboard.press('Escape'); time.sleep(0.3)
            check('V2-F11 Escape schließt und gibt den Fokus an das vorherige Seitenelement zurück',
                  not diag_nodes(pg) and pg.evaluate("document.activeElement && document.activeElement.id === 'ownfocus'"))
            check('V2-F12 keine Seitenfehler', not errs, errs)
        finally:
            ctx.close()
        # Ohne Navigation API (z. B. ältere Browser): nur der vorhandene 400-ms-Takt erkennt pushState/replaceState.
        # Der Browserschalter ließ sich nicht nutzen; daher wird window.navigation NUR in Kadris isolierter Welt ausgeblendet.
        ctx, sw, pg, errs = fresh(p)
        try:
            play(pg, B + 'direct.html')
            w = World(pg)
            hid = w.run("Object.defineProperty(window, 'navigation', {value: undefined, configurable: true}); window.navigation === undefined") if w.id else None
            info('Navigation API im Inhaltsskript ausgeblendet', hid)
            if not hid:
                common.not_run('V2-F13 Takt ohne Navigation API', 'Ausblenden nicht möglich')
            else:
                open_dialog(pg, sw); real_click(pg, 'dfull'); time.sleep(0.6)
                lats = []
                for i in range(5):
                    pg.evaluate("history.%s(null, '', '/direct.html?own=%d')" % ('replaceState' if i % 2 else 'pushState', i))
                    lats.append(wait(lambda: field(pg) == '' and 'gewechselt' in (status(pg) or ''), 2.0, 0.02))
                    real_click(pg, 'dfull'); time.sleep(0.6)
                info('F13 Latenz push/replaceState → Verwerfung ohne Navigation API (s)', lats)
                check('V2-F13 ohne Navigation API verwirft der vorhandene 400-ms-Takt den Bericht binnen ≤ 1,0 s', all(l is not None and l <= 1.0 for l in lats), lats)
                check('V2-F14 keine Seitenfehler', not errs, errs)
        finally:
            ctx.close()

    # ============ P: Player (Testbuild): Bedienung, Aufräumen bei laufender Kopie ============
    if PART in ('all', 'player') and MODE == 'test':
        ctx, sw, pg, errs = fresh(p)
        try:
            common.open_player(pg, B + 'direct.html')
            open_dialog(pg, sw)
            parent = pg.evaluate('() => { const d = %s.querySelector(".diag"); return d && d.parentElement ? d.parentElement.className : null; }' % common.R)
            info('Elternelement des Dialogs im Player', parent)
            hit = real_click(pg, 'dfull'); time.sleep(0.6)
            check('V2-P1 im Vollbild-Player: Vollknopf oben (Treffertest) und kopiert', hit and kind(clip(pg)) == 'full')
            w = World(pg); w.inject()
            real_click(pg, 'dfull'); time.sleep(0.2); real_click(pg, 'danon'); time.sleep(0.2)
            o = textarea(pg)
            tap = common.trusted_tap(pg, 'Schließen', secs=4)
            closed = wait(lambda: pg.evaluate('() => !%s.querySelector(".vv")' % common.R), 5)
            check('V2-P2 Schließen-Knopf des Players bei offenem Dialog per echtem Tipp erreichbar (früher verdeckt)', tap == 'zugestellt', tap)
            check('V2-P3 Player-Abbau räumt den Dialog trotz laufender Kopie (Feld getrennt und leer)',
                  closed is not None and call(pg, o, 'function(){return [this.isConnected, this.value.length]}') == [False, 0])
            open_dialog(pg, sw); w.release(True); time.sleep(0.8)
            s = status(pg)
            check('V2-P4 nach dem Abbau keine Folgekopie und kein fremder Erfolg', w.writes() == ['full'] and not claims_success(s), [w.writes(), s])
            check('V2-P5 keine Seitenfehler', not errs, errs)
        finally:
            ctx.close()
    shutdown()
done()
