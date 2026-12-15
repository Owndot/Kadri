import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from a2_common import *
with sync_playwright() as p:
    ctx, ud = launch(p, os.environ['A2_EXT'])
    w = sw(ctx); closed = []; w.on('close', lambda x: closed.append(1))
    pg = ctx.new_page(); pg.goto('about:blank')
    cdp = ctx.new_cdp_session(pg)
    print('targets vor', [(t['type'], t['url'][:40]) for t in cdp.send('Target.getTargets')['targetInfos'] if t['type'] == 'service_worker'])
    cdp.send('ServiceWorker.enable'); cdp.send('ServiceWorker.stopAllWorkers'); time.sleep(3)
    print('targets nach stopAll', [(t['type'], t['url'][:40]) for t in cdp.send('Target.getTargets')['targetInfos'] if t['type'] == 'service_worker'], 'close', closed)
    q = ctx.new_page(); q.goto('chrome://serviceworker-internals/'); time.sleep(1)
    n = q.evaluate("() => { const b = Array.from(document.querySelectorAll('button')).filter(b => /stop/i.test(b.textContent)); b.forEach(x => x.click()); return b.length }")
    time.sleep(3)
    print('stop-Knöpfe', n, 'targets nach internals', [(t['type'], t['url'][:40]) for t in cdp.send('Target.getTargets')['targetInfos'] if t['type'] == 'service_worker'], 'close', closed)
    ctx.close()
