"""Gebündelte Bibliothek und unveränderte Funktionen in einem leeren Browserdokument."""
import os
import socket
from pathlib import Path
from playwright.sync_api import sync_playwright

assert {n for _, n in socket.if_nameindex()} == {'lo'}
src = Path('src/125-player-hls.js').read_text()
gate = Path('src/127-player-mp4.js').read_text()
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ['KADRI_CHROMIUM'])
    page = browser.new_page()
    page.route('**/*', lambda r: r.fulfill(body='<body></body>',content_type='text/html'))
    page.goto('https://w.test/')
    page.add_script_tag(path='vendor/hls.min.js')
    session = page.context.new_cdp_session(page)
    page.evaluate("""() => {
      window.audit={globalListeners:0,timers:0,fetch:0,xhr:0};
      for (const [obj,method,key] of [[window,'addEventListener','globalListeners'],[document,'addEventListener','globalListeners'],
        [window,'setTimeout','timers'],[window,'setInterval','timers'],[window,'fetch','fetch'],[XMLHttpRequest.prototype,'send','xhr']]) {
        const orig=obj[method];
        obj[method]=function(...args) {audit[key]++;return orig.apply(this,args)};
      }
      window.refs=[];
      window.Hls=new Proxy(Hls,{construct(t,args){const instance=Reflect.construct(t,args);refs.push(new WeakRef(instance));return instance}});
    }""")
    page.add_script_tag(content=src[src.index('  let hlsFetchCls'):src.index('  function guardedHlsLoader')]+
                        gate[gate.index('  function m4sameOrigin('):gate.index('  // hooks:')])
    print(page.evaluate("""() => {
      window.Loader=hlsFetchLoader();
      return [Hls.version,!!Loader,Loader===hlsFetchLoader(),refs.length,audit];
    }"""))
    page.wait_for_timeout(500)
    for _ in range(2):
        session.send('HeapProfiler.collectGarbage')
    print(page.evaluate("() => ({alive:refs.filter(x=>x.deref()).length,watch:audit,cached:!!Loader})"))
    print(page.evaluate("""async () => {
      const url=location.origin+'/main',g=m4session(), test=[];
      let release;
      const request=hlsRequest(g,url,{},true);
      const running=request.then(req=>{test.push([req.credentials,req.redirect,g.open]);
        return new Promise(ok=>{release=()=>ok({url,type:'basic'})})});
      const parallel=hlsRequest(g,url,{},false);
      test.push([parallel.credentials,g.open]);
      release();await running;
      test.push([g.cred,g.open]);
      const fresh=m4session();
      await hlsRequest(fresh,url,{},true).then(()=>Promise.reject(Error())).catch(()=>{});
      test.push([fresh.cred,fresh.open]);
      return test;
    }"""))
    browser.close()
