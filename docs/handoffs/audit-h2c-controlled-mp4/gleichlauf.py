"""Gleicher Referenzaufbau im Produktbau. CDP bindet die Messung an das geschlossene Video."""
import runpy
import common as C
import h2c_ui as U
from playwright.sync_api import Page

original = Page.evaluate
play = U.wait_play


def evaluate(pg, expression, arg=None):
    if isinstance(arg, list) and arg[0]=='kadri' and 'AudioWorkletNode' in expression:
        selector = "document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vv')"
        assert expression.count(selector)==1
        cdp = C._cdp(pg)
        root = cdp.send('DOM.getDocument',dict(depth=-1,pierce=True))['root']
        for n in C._find(root,lambda n:n.get('nodeName')=='VIDEO',[]):
            a = n.get('attributes',[])
            if 'vv' not in dict(zip(a[::2],a[1::2])).get('class','').split():
                continue
            obj = cdp.send('DOM.resolveNode',{'nodeId':n['nodeId']})['object']
            fn = 'async function(args){return await ('+expression.replace(selector,'this')+')(args)}'
            response = cdp.send('Runtime.callFunctionOn',dict(objectId=obj['objectId'],
                                functionDeclaration=fn,arguments=[dict(value=arg)],
                                awaitPromise=True,returnByValue=True))
            assert response['result'].get('value') is True
            return True
        raise RuntimeError('Kein Hauptvideo')
    return original(pg,expression,arg)


def verified(pg, end, near=None):
    dt,m = play(pg,end,near)
    if near is not None:
        print('ZIEL',round(near,2),round(m.get('t',0),2),flush=True)
        if dt is None or abs(near-m['t'])>1 or m['src']!='blob' or m['obj']:
            C.invalid('Sprung nicht belegt')
    return dt,m


Page.evaluate = evaluate
U.wait_play = verified
runpy.run_path('tests/test_h2c_av_sync_ext.py',run_name='__main__')
