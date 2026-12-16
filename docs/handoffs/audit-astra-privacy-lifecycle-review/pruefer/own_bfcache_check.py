"""BFCache lifecycle of the diagnosis dialog with REAL navigation (no synthetic pagehide). Synthetic local data only.
Requires KADRI_CHROMIUM pointing to a wrapper that drops Playwright's --disable-back-forward-cache.
Usage: OWN_MODE=prod|test python3 own_bfcache_check.py <tests-dir>"""
import os, sys, time, json
TESTS = os.path.abspath(sys.argv[1]); sys.path.insert(0, TESTS)
sys.argv = sys.argv[:1] + ['__noop__']
import common
from common import B, check, done, launch, shutdown, sync_playwright
MODE = os.environ.get('OWN_MODE', 'prod')
common.EXT = os.path.join(TESTS, '..', 'dist', 'chrome' if MODE == 'prod' else 'test')
import http.server
# own server configuration: no 'Cache-Control: no-store' (it makes every page BFCache-ineligible); product untouched
common.Q.end_headers = lambda self: http.server.SimpleHTTPRequestHandler.end_headers(self)
def info(n, v=''): print('INFO ' + n + ('  – ' + json.dumps(v, ensure_ascii=False)[:500] if v != '' else ''), flush=True)
def attrs(n): a = n.get('attributes') or []; return dict(zip(a[0::2], a[1::2]))
def diag_nodes(pg):
    root = common._cdp(pg).send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    return common._find(root, lambda n: n.get('nodeName') == 'DIV' and attrs(n).get('class') == 'diag', [])
def textarea_value_and_conn(pg, backend):
    o = common._cdp(pg).send('DOM.resolveNode', {'backendNodeId': backend})['object']['objectId']
    return common._cdp(pg).send('Runtime.callFunctionOn', {'objectId': o, 'functionDeclaration': 'function(){return [this.isConnected, this.value.length]}', 'returnByValue': True})['result']['value']
with sync_playwright() as p:
    ctx, sw, _ = launch(p)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=B.rstrip('/'))
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        pg.goto(B + 'direct.html'); pg.wait_for_function('document.querySelector("video").currentTime > 0.3')
        pg.evaluate("window.__m = 1; window.__ps = []; addEventListener('pageshow', e => __ps.push(e.persisted)); addEventListener('pagehide', e => (window.__ph = e.persisted))")
        sw.evaluate("""async () => { const [t] = await chrome.tabs.query({active: true, currentWindow: true}); await chrome.tabs.sendMessage(t.id, {t: 'kadri-menu'}, {frameId: 0}); }""")
        time.sleep(1.0)
        d = diag_nodes(pg)
        ta = [n for n in common._find(d[0], lambda n: n.get('nodeName') == 'TEXTAREA', [])][0] if d else None
        btn = [n for n in common._find(d[0], lambda n: n.get('nodeName') == 'BUTTON' and attrs(n).get('class') == 'dfull', [])][0]
        q = common._cdp(pg).send('DOM.getBoxModel', {'backendNodeId': btn['backendNodeId']})['model']['border']
        pg.mouse.click(sum(q[::2]) / 4, sum(q[1::2]) / 4); time.sleep(0.8)
        check('precondition: full report in the dialog before navigating', textarea_value_and_conn(pg, ta['backendNodeId'])[1] > 200)
        pg.goto(B + 'hls.html'); time.sleep(1.0)
        pg.go_back(wait_until='commit'); time.sleep(2.0)
        restored = pg.evaluate('window.__m === 1 && __ps.includes(true)')
        nrr = pg.evaluate("(() => { const n = performance.getEntriesByType('navigation')[0]; return n && n.notRestoredReasons ? JSON.stringify(n.notRestoredReasons) : 'null'; })()")
        info('restored from BFCache', restored); info('pagehide.persisted', pg.evaluate('window.__ph === undefined ? null : window.__ph'))
        if not restored:
            info('notRestoredReasons', nrr)
            common.not_run('BFCache: dialog cleared on real restore', 'no BFCache restore')
        else:
            check('BFCache (real Back): restored document shows no diagnosis dialog', not diag_nodes(pg))
            # the old textarea node: detached and emptied before freezing
            try: info('old textarea after restore [isConnected, value length]', textarea_value_and_conn(pg, ta['backendNodeId']))
            except Exception as e: info('old textarea handle not resolvable after restore', type(e).__name__)
            check('BFCache: Kadri UI still works after restore (dialog can be reopened)', (sw.evaluate("""async () => { const [t] = await chrome.tabs.query({active: true, currentWindow: true}); await chrome.tabs.sendMessage(t.id, {t: 'kadri-menu'}, {frameId: 0}); return 1; }""") == 1) and (time.sleep(1.0) or bool(diag_nodes(pg))))
    finally:
        ctx.close(); shutdown()
done()
