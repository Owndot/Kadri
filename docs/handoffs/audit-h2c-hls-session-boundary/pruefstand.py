"""Zwei kurze Kontrollen der Testannahmen. Keine Änderung eines Builds."""
import os
from pathlib import Path
import socket
import sys
transport, expected=sys.argv[1:]
import common as C
import nocors_servers as S
import type_evidence_lib as L

assert {i for _, i in socket.if_nameindex()} == {'lo'}
root=Path.cwd()
src=root/'tests/test_p0a_source_type.py'
types={'__file__':str(src)}
exec(compile(src.read_text().split('def run(page, net):')[0],str(src),'exec'),types)
try:
    S.start()
    with C.sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ['KADRI_CHROMIUM'])
        pg=browser.new_page()
        guard=types['Net'](pg)
        u=C.B+'gen/epoch'
        guard.serve['/gen/epoch']=(types['MASTER_TEXT'],types['HLS_CT'])
        types['setup'](pg,u)
        pg.evaluate('observe',u)
        types['mark_kids'](pg,guard)
        guard.hold=u
        pg.evaluate('k.openBrowserPlayer(v)')
        pg.wait_for_timeout(1000)
        held=[(r.request.resource_type, bool(r.request.headers.get('range'))) for r in guard.held]
        C.check('offenes Manifest',held==[(transport,False)] and types['snap'](pg)['hlsMade']==1,held)
        pg.evaluate("() => {log.plays=0;v.src='/clip.mp4';v.load()}")
        types['wait'](pg,'v.readyState>=1')
        pg.evaluate('k.closePlayer()')
        pg.wait_for_timeout(600)
        C.check('genau ein Originalstart',types['snap'](pg)['plays']==1)
        guard.release()
        pg.close()
        # Dieselbe Konstellation wie K1, je einmal mit und ohne künstlichen Hook.
        source=L.SOURCE
        hook='function authTypeProbeHook() {'
        for mock in (False,True):
            pg=browser.new_page()
            L.SOURCE=source.replace('window.k = {','window.k = {IS_KADRI, NATIVE_NET_START, authProbeUseful, authTypeProbeHook,')
            if mock:
                L.SOURCE=L.SOURCE.replace(hook,hook+' return window.__authHook || null;',1)
            L.setup(pg,'http://127.0.0.1:%d/f/k1.mp4'%S.MEDIA_PORT)
            pg.evaluate("""() => {
              window.calls=0;window.__authHook=()=>{calls++;return Promise.resolve('')};
              k.openBrowserPlayer(v,{userTap:true})
            }""")
            pg.wait_for_timeout(1800)
            state=pg.evaluate('() => [k.IS_KADRI,k.NATIVE_NET_START,k.authProbeUseful(),!!k.authTypeProbeHook(),calls]')
            C.check('Hook-Modell '+str(mock),state==[False,True,True,mock,int(expected) if mock else 0],state)
            pg.close()
        browser.close()
finally:
    S.stop()
    C.shutdown()
C.done()
