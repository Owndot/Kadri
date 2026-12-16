"""Independent functional checks of the diagnosis dialog (privacy + lifecycle).

Audit of dev/privacy-lifecycle @ 5ed0583 (product a6e734b/b67624e). Not part of the product test suite.
Synthetic local data only: loopback test server from tests/common.py, PRIV* placeholder markers, no real accounts.

Observation is external: CDP DOM (pierce) to locate nodes in the closed production shadow DOM, DOM.getNodeForLocation
for hit testing, the real Playwright mouse/keyboard for input, navigator.clipboard.readText() of the test profile.
Exactly one block (OWN-C3/C4) uses fault injection: navigator.clipboard.writeText in the extension's isolated world is
wrapped to DELAY a call and then forward it to the real API. Product logic is not replaced.

Usage: OWN_MODE=prod|test python3 own_diag_checks.py <path-to-tests-dir-of-pinned-tree>
"""
import os, sys, time, json
TESTS = os.path.abspath(sys.argv[1])
sys.path.insert(0, TESTS)
import common
from common import B, PORT, check, done, launch, shutdown, sync_playwright

MODE = os.environ.get('OWN_MODE', 'prod')
common.EXT = os.path.join(TESTS, '..', 'dist', 'chrome' if MODE == 'prod' else 'test')
REQ = []
_orig_send_head = common.Q.send_head
def _logged(self):
    REQ.append(self.path)
    return _orig_send_head(self)
common.Q.send_head = _logged

def info(name, val=''):
    print('INFO ' + name + ('  – ' + json.dumps(val, ensure_ascii=False)[:600] if val != '' else ''), flush=True)

# ---------- CDP helpers (work for open and closed shadow roots) ----------
def cdp(pg): return common._cdp(pg)
def attrs(n):
    a = n.get('attributes') or []
    return dict(zip(a[0::2], a[1::2]))
def nodes(pg, pred):
    root = cdp(pg).send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    return common._find(root, pred, [])
def diag_nodes(pg): return nodes(pg, lambda n: n.get('nodeName') == 'DIV' and attrs(n).get('class') == 'diag')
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
def status(pg):
    s = in_diag(pg, lambda n: attrs(n).get('role') == 'status')
    return call(pg, oid(pg, s[0]), 'function(){return this.textContent}') if s else None
def button(pg, cls=None, text=None):
    bs = in_diag(pg, lambda n: n.get('nodeName') == 'BUTTON')
    for b in bs:
        if cls and attrs(b).get('class') == cls: return b
        if text and call(pg, oid(pg, b), 'function(){return this.textContent}') == text: return b
    return None
def real_click(pg, cls=None, text=None):
    """Real mouse click at the button centre. Returns True only if hit testing says the button is on top."""
    b = button(pg, cls, text)
    if not b: return False
    q = cdp(pg).send('DOM.getBoxModel', {'backendNodeId': b['backendNodeId']})['model']['border']
    x, y = sum(q[::2]) / 4, sum(q[1::2]) / 4
    hit = cdp(pg).send('DOM.getNodeForLocation', {'x': int(x), 'y': int(y), 'includeUserAgentShadowDOM': False, 'ignorePointerEventsNone': True})
    on_top = hit.get('backendNodeId') == b['backendNodeId']
    pg.mouse.click(x, y)
    return on_top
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
def wait_clip(pg, pred, secs=4):
    t0 = time.time(); c = clip(pg)
    while time.time() - t0 < secs and not pred(c):
        time.sleep(0.1); c = clip(pg)
    return c
def kadri_world(pg):
    """executionContextId of Kadri's content-script isolated world in the main frame (for fault injection only)."""
    s = cdp(pg); ctxs = []
    s.on('Runtime.executionContextCreated', lambda e: ctxs.append(e['context']))
    s.send('Runtime.enable'); time.sleep(0.4)
    fid = s.send('Page.getFrameTree')['frameTree']['frame']['id']
    c = [x for x in ctxs if (x.get('auxData') or {}).get('frameId') == fid and (x.get('auxData') or {}).get('type') == 'isolated'
         and str(x.get('origin', '')).startswith('chrome-extension://')]
    s.send('Runtime.disable')
    return c[-1]['id'] if c else None
def is_full(t): return isinstance(t, str) and t.startswith('Kadri 1.')
def is_anon(t): return isinstance(t, str) and t.startswith('Kadri – anonymisierte Diagnose')
def fresh(p, perms=True):
    ctx, sw, _ = launch(p)
    if perms: ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B.rstrip('/'))
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    return ctx, sw, pg, errs
def play(pg, url):
    pg.goto(url)
    pg.wait_for_function('document.querySelector("video") && document.querySelector("video").currentTime > 0.3', timeout=20000)

with sync_playwright() as p:
    # ===================== OWN-A: network silence + clipboard untouched on open (session 1) =====================
    ctx, sw, pg, errs = fresh(p)
    try:
        play(pg, B + 'direct.html'); time.sleep(1.5)
        pg.evaluate("navigator.clipboard.writeText('OWN_START')")
        n0 = len(REQ); time.sleep(1.5); idle = REQ[n0:]
        n1 = len(REQ); ok = open_dialog(pg, sw); time.sleep(1.5); w_open = REQ[n1:]
        check('OWN-A1 dialog opens via the toolbar/menu message', ok)
        check('OWN-A2 opening leaves the clipboard unchanged (expected: OWN_START)', clip(pg) == 'OWN_START')
        check('OWN-A3 field starts with the anonymised report (expected)', is_anon(field(pg)))
        n2 = len(REQ); hit = real_click(pg, 'dfull'); c = wait_clip(pg, is_full); time.sleep(1.0); w_full = REQ[n2:]
        check('OWN-A4 Full button is on top at its centre (hit test) and real click copies the full report', hit and is_full(c) and c == field(pg))
        n3 = len(REQ); real_click(pg, 'danon'); wait_clip(pg, is_anon); time.sleep(1.0); w_anon = REQ[n3:]
        info('requests to the loopback server per 1.5 s window (idle/open/full/anon)', [len(idle), len(w_open), len(w_full), len(w_anon)])
        check('OWN-A5 no HTTP request is caused by open / full / anon (expected: no more than idle baseline)',
              len(w_open) <= len(idle) and len(w_full) <= len(idle) and len(w_anon) <= len(idle), [idle, w_open, w_full, w_anon])
        check('OWN-A6 no diagnosis textarea/dialog in the page DOM (main world)',
              pg.evaluate('!document.querySelector(".diag") && document.querySelectorAll("textarea").length === 0'))
    finally:
        ctx.close()

    # ===================== OWN-B: full report field inventory with synthetic placeholders (session 2) =====================
    ctx, sw, pg, errs = fresh(p)
    try:
        play(pg, B + 'direct.html')
        pg.evaluate("""async () => {
            history.replaceState(null, '', '/direct.html;PRIVmatrix=PRIVm?PRIVnoeq&k=PRIVval#PRIVfrag');
            await Promise.all(['/clip.mp4?PRIVnet', '/hls/master.m3u8?PRIVpl#PRIVplf', '/clip-180.mp4?a=PRIVa&PRIVb'].map(u =>
                fetch(u, {headers: {Range: 'bytes=0-1023'}}).then(r => r.arrayBuffer()).catch(() => 0)));
            const v = document.querySelector('video');
            v.src = '/clip.webm?PRIVvq#PRIVvf';
            const v2 = document.createElement('video'); v2.muted = true; v2.style.width = '120px';
            v2.src = 'http://PRIVuser:PRIVpw@127.0.0.1:' + location.port + '/clip.mp4;PRIVmx?PRIVq2#PRIVf2';
            document.body.append(v2);
        }""")
        pg.wait_for_function('document.querySelector("video").currentTime > 0.2', timeout=15000)
        open_dialog(pg, sw)
        anon0 = field(pg)
        real_click(pg, 'dfull'); full = wait_clip(pg, is_full)
        check('OWN-B1 full report (clipboard == field) contains no userinfo/query/fragment/;param placeholder',
              is_full(full) and full == field(pg) and 'PRIV' not in full, [l for l in (full or '').split('\n') if 'PRIV' in l])
        check('OWN-B2 full report keeps origin+path as documented (host and page path visible; it is NOT anonymous)',
              '127.0.0.1' in full and '/direct.html' in full and 'clip.webm' in full)
        url_lines = [l[:140] for l in full.split('\n') if '://' in l or '127.0.0.1' in l]
        info('full report lines that carry an address (documented, not anonymous)', url_lines)
        real_click(pg, 'danon'); anon = wait_clip(pg, is_anon)
        check('OWN-B3 anonymised report: no PRIV marker, host, page path or file name',
              is_anon(anon) and all(x not in anon for x in ('PRIV', '127.0.0.1', 'direct.html', 'clip.webm', 'clip.mp4', 'master.m3u8', '://')), anon[:400])
        check('OWN-B4 anonymised report at open equals a fresh anonymised report in its structure (first line)', anon0.split('\n')[0] == anon.split('\n')[0])
        # user-agent is part of the full report (documented as „Browser“); record only, do not print the value
        info('full report contains a user-agent line', any(l.startswith('Browser: ') for l in full.split('\n')))
    finally:
        ctx.close()

    # ===================== OWN-C: clipboard consistency on fast switching (session 3) =====================
    ctx, sw, pg, errs = fresh(p)
    try:
        play(pg, B + 'direct.html'); open_dialog(pg, sw)
        # C1: real fast switch Full -> Anon without injection
        real_click(pg, 'dfull'); real_click(pg, 'danon'); time.sleep(1.5)
        c = clip(pg)
        check('OWN-C1 real fast Full→Anon: clipboard, field and status all say anonymised (expected)',
              is_anon(c) and c == field(pg) and 'Anonymisierte' in (status(pg) or ''), [c[:40] if c else c, (status(pg) or '')])
        real_click(pg, 'danon'); real_click(pg, 'dfull'); time.sleep(1.5)
        c = clip(pg)
        check('OWN-C2 real fast Anon→Full: clipboard, field and status all say full (expected)',
              is_full(c) and c == field(pg) and 'Vollständige' in (status(pg) or ''), [c[:40] if c else c, (status(pg) or '')])
        # C3: fault injection – the FULL write is delayed 900 ms (platform latency), the ANON write is immediate
        wid = kadri_world(pg)
        info('Kadri isolated world found for fault injection', bool(wid))
        if wid:
            cdp(pg).send('Runtime.evaluate', {'contextId': wid, 'expression': """(() => {
                const real = navigator.clipboard.writeText.bind(navigator.clipboard);
                navigator.clipboard.writeText = (t) => new Promise((res, rej) =>
                    setTimeout(() => real(t).then(res, rej), String(t).startsWith('Kadri 1.') ? 900 : 0));
                return true; })()"""})
            pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'dfull'); time.sleep(0.15); real_click(pg, 'danon'); time.sleep(2.0)
            c, f, s = clip(pg), field(pg), status(pg) or ''
            info('C3 end state', {'clipboard': 'full' if is_full(c) else 'anon' if is_anon(c) else c, 'field': 'full' if is_full(f) else 'anon' if is_anon(f) else f, 'status': s})
            check('OWN-C3 delayed Full write then Anon: clipboard must match the visible field and status (expected: anon everywhere)',
                  is_anon(c) and is_anon(f) and 'Anonymisierte' in s)
            # C4: close during a pending full copy – the explicitly requested write still lands after close
            pg.evaluate("navigator.clipboard.writeText('OWN_RESET')")
            real_click(pg, 'danon'); time.sleep(0.5)
            real_click(pg, 'dfull'); time.sleep(0.1); real_click(pg, text='Schließen'); time.sleep(2.0)
            c = clip(pg)
            info('C4 clipboard after closing during a pending full copy', 'full' if is_full(c) else 'anon' if is_anon(c) else c)
            check('OWN-C4 dialog removed after close even with a pending copy', not diag_nodes(pg))
        else:
            common.not_run('OWN-C3/C4 fault injection', 'isolated world not found')
    finally:
        ctx.close()

    # ===================== OWN-D: clipboard write denied (session 4) =====================
    ctx, sw, pg, errs = fresh(p, perms=False)
    try:
        ctx.grant_permissions(['clipboard-read'], origin=B.rstrip('/'))
        play(pg, B + 'direct.html')
        r = cdp(pg).send('Browser.setPermission', {'permission': {'name': 'clipboard-write'}, 'setting': 'denied', 'origin': B.rstrip('/')})
        pg.evaluate("""() => { window.__ownFields = 0; new MutationObserver(rs => { for (const r of rs) for (const n of r.addedNodes)
            if (n.nodeName === 'TEXTAREA') window.__ownFields++; }).observe(document.documentElement, {childList: true, subtree: true}); }""")
        before = clip(pg)
        open_dialog(pg, sw); real_click(pg, 'dfull'); time.sleep(1.2)
        o = textarea(pg)
        sel = call(pg, o, 'function(){return [this.selectionStart === 0 && this.selectionEnd === this.value.length, this.value.startsWith("Kadri 1.")]}')
        check('OWN-D1 denied write: status asks for manual copy (expected)', 'manuell' in (status(pg) or ''), status(pg))
        check('OWN-D2 denied write: full text fully selected inside the dialog', sel == [True, True], sel)
        check('OWN-D3 denied write: no fallback textarea in the page DOM', pg.evaluate('window.__ownFields') == 0)
        check('OWN-D4 denied write: clipboard unchanged', clip(pg) == before)
        st_nodes = in_diag(pg, lambda n: attrs(n).get('role') == 'status')
        st_vis = bool(st_nodes) and call(pg, oid(pg, st_nodes[0]),
                      'function(){const r=this.getBoundingClientRect();return getComputedStyle(this).display!=="none"&&r.height>0}')
        check('OWN-D5 status line is rendered (visible) after a copy attempt', st_vis)
    finally:
        ctx.close()

    # ===================== OWN-E: keyboard reachability and Escape (session 5) =====================
    ctx, sw, pg, errs = fresh(p)
    try:
        play(pg, B + 'direct.html'); pg.evaluate("navigator.clipboard.writeText('OWN_START')")
        open_dialog(pg, sw)
        # focus the textarea with a real click, then Tab through the dialog
        t = in_diag(pg, lambda n: n.get('nodeName') == 'TEXTAREA')[0]
        q = cdp(pg).send('DOM.getBoxModel', {'backendNodeId': t['backendNodeId']})['model']['border']
        pg.mouse.click(sum(q[::2]) / 4, sum(q[1::2]) / 4)
        seq = []
        for _ in range(2):
            pg.keyboard.press('Tab')
            fb = in_diag(pg, lambda n: n.get('nodeName') == 'BUTTON')
            seq.append([call(pg, oid(pg, b), 'function(){return this.getRootNode().activeElement===this}') for b in fb])
        info('focus after Tab presses [anon, full, close]', seq)
        pg.keyboard.press('Enter'); c = wait_clip(pg, is_full)
        check('OWN-E1 keyboard only: Tab, Tab, Enter on the Full button copies the full report', is_full(c) and c == field(pg))
        pg.keyboard.press('Escape'); time.sleep(0.4)
        info('Escape closes the dialog', not diag_nodes(pg))
        dlg = diag_nodes(pg)
        roles = attrs(dlg[0]) if dlg else {}
        info('dialog element attributes (role/aria)', roles)
    finally:
        ctx.close()

    # ===================== OWN-F: same-document navigation, source change, Back (session 6) =====================
    ctx, sw, pg, errs = fresh(p)
    try:
        play(pg, B + 'spa.html'); time.sleep(1.0)
        open_dialog(pg, sw); real_click(pg, 'dfull'); full1 = wait_clip(pg, is_full)
        check('OWN-F0 precondition: full report shows /spa.html', '/spa.html' in full1)
        pg.evaluate('switchTo()'); time.sleep(2.5)
        f_after = field(pg); s_after = status(pg)
        still = bool(diag_nodes(pg)) and f_after == full1
        info('after SPA switch: dialog still open with the OLD full report', {'open': bool(diag_nodes(pg)), 'unchanged': f_after == full1, 'status': s_after})
        check('OWN-F1 SPA navigation + new stream: an old full report is not shown as current (expected: closed, reset or marked stale)', not still)
        real_click(pg, 'dfull'); full2 = wait_clip(pg, lambda c: is_full(c) and c != full1)
        check('OWN-F2 a new explicit Full selection after SPA switch reflects the new page path', '/video/jetzt-folge' in (full2 or '') and '/spa.html' not in (full2 or ''))
        pg.go_back(); time.sleep(1.5)
        info('after browser Back (popstate): dialog still open', bool(diag_nodes(pg)))
        # video source change on a static page
        play(pg, B + 'direct.html'); open_dialog(pg, sw); real_click(pg, 'dfull'); f1 = wait_clip(pg, is_full)
        pg.evaluate("document.querySelector('video').src = '/clip.mp4'"); pg.wait_for_function('document.querySelector("video").currentSrc.endsWith("/clip.mp4")'); time.sleep(1.0)
        info('after video source change: field still shows the old clip.webm report', bool(diag_nodes(pg)) and field(pg) == f1 and 'clip.webm' in f1)
    finally:
        ctx.close()

    # ===================== OWN-G: real cross-document navigation and Back (BFCache) (session 7) =====================
    ctx, sw, pg, errs = fresh(p)
    try:
        play(pg, B + 'direct.html')
        pg.evaluate("window.__ownMark = 1; window.__ownPs = []; addEventListener('pageshow', e => window.__ownPs.push(e.persisted))")
        open_dialog(pg, sw); real_click(pg, 'dfull'); wait_clip(pg, is_full)
        o = textarea(pg)
        pg.goto(B + 'hls.html'); time.sleep(1.0); pg.go_back(); time.sleep(1.5)
        restored = pg.evaluate('window.__ownMark === 1 && window.__ownPs.includes(true)')
        reasons = pg.evaluate("(() => { const n = performance.getEntriesByType('navigation')[0]; return n && n.notRestoredReasons ? JSON.stringify(n.notRestoredReasons.reasons || []) : null; })()")
        info('restored from BFCache (pageshow persisted)', restored)
        if not restored: info('BFCache notRestoredReasons', reasons)
        if restored:
            check('OWN-G1 BFCache restore: no diagnosis dialog after real Back', not diag_nodes(pg))
        else:
            common.not_run('OWN-G1 BFCache restore', 'page was not restored from BFCache in this browser/profile – no BFCache evidence')
        check('OWN-G2 after real navigation and Back: no diagnosis dialog in the shown document', not diag_nodes(pg))
    finally:
        ctx.close()

    # ===================== OWN-H: player, fullscreen container, cleanup (test build only) =====================
    if MODE == 'test':
        ctx, sw, pg, errs = fresh(p)
        try:
            common.open_player(pg, B + 'direct.html')
            fs = pg.evaluate('!!document.fullscreenElement')
            info('player open; document.fullscreenElement set', fs)
            open_dialog(pg, sw)
            parent = pg.evaluate('() => { const d = %s.querySelector(".diag"); return d && d.parentElement ? d.parentElement.className : null; }' % common.R)
            info('dialog parent while player is open', parent)
            hit = real_click(pg, 'dfull'); c = wait_clip(pg, is_full)
            check('OWN-H1 player open: Full button is hit-testable on top (no gesture layer above) and copies', hit and is_full(c))
            o = textarea(pg)
            tap = common.trusted_tap(pg, 'Schließen', secs=4)
            info('real tap on the player close button while the dialog is open', tap)
            if tap != 'zugestellt':
                # the dialog covers the player's close control. PRECONDITION ONLY: close the player like test_basic.py does
                # (synthetic click on the player's own close button, test build). Observed: product cleanup of the dialog.
                pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % common.R)
            time.sleep(2.5)
            vp_gone = pg.evaluate('() => !%s.querySelector(".vv")' % common.R)
            gone = call(pg, o, 'function(){return [this.isConnected, this.value.length]}')
            common.guarded('OWN-H2 player cleanup (close or Back) removes the dialog and empties its field', gone == [False, 0], vp_gone,
                           [tap, vp_gone, gone], 'player did not close')
            check('OWN-H3 closing does not clear a deliberately copied clipboard', is_full(clip(pg)))
            # dialog opened BEFORE the player, then player opened via the menu-less path is not reachable (pill covered)
            check('OWN-H4 no page errors', not errs, errs)
        finally:
            ctx.close()
    shutdown()
done()
