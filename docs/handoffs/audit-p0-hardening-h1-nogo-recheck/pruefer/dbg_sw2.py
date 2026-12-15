import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from a2_common import *
def sws(cdp): return [(t['targetId'], t['url'][:40]) for t in cdp.send('Target.getTargets')['targetInfos'] if t['type'] == 'service_worker']
with sync_playwright() as p:
    ctx, ud = launch(p, os.environ['A2_EXT'])
    w = sw(ctx); closed = []; w.on('close', lambda x: closed.append(1))
    pg = ctx.new_page(); pg.goto('about:blank')
    cdp = ctx.new_cdp_session(pg)
    ev = []
    cdp.on('ServiceWorker.workerVersionUpdated', lambda e: ev.append(e))
    cdp.send('ServiceWorker.enable'); time.sleep(1)
    print('versions', [(v['versionId'], v['scriptURL'][:40], v['runningStatus']) for e in ev for v in e['versions']])
    for e in ev:
        for v in e['versions']:
            if 'chrome-extension' in v['scriptURL']:
                try: cdp.send('ServiceWorker.stopWorker', {'versionId': v['versionId']}); print('stopWorker gesendet')
                except Exception as x: print('stopWorker', str(x)[:80])
    time.sleep(2); print('nach stopWorker', sws(cdp), closed)
    if not closed:
        tid = sws(cdp)[0][0]
        try: print(cdp.send('Target.closeTarget', {'targetId': tid}))
        except Exception as x: print('closeTarget', str(x)[:80])
        time.sleep(2); print('nach closeTarget', sws(cdp), closed)
    ctx.close()
