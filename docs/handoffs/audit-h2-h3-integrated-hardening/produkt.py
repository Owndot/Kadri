"""Echter Chromium, Produktbau, nur Loopback. Medien aus den Test-Fixtures."""
import collections, http.server, os, socket, sys, threading, time
from pathlib import Path
import common as c
assert [x for _,x in socket.if_nameindex()]==['lo']
assert Path(c.EXT).name=='chrome' and 'data-kadri-test' not in (Path(c.EXT)/'content.js').read_text()
web=Path(c.WEB)
clip=(web/'clip.mp4').read_bytes()
other=Path(sys.argv[1]).read_bytes()
site='http://www.kadri-a.test:8791/'
cdn='http://cdn.kadri-a.test:8791/'
hits=collections.Counter()
mode='idle'
class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,data,typ='video/mp4',status=200,**headers):
        self.send_response(status)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Access-Control-Allow-Origin','*')
        for k,v in headers.items(): self.send_header(k,v)
        self.end_headers()
        try: self.wfile.write(data)
        except OSError: pass
    def do_GET(self):
        path=self.path.split('?')[0].split('/')[-1]
        key=path.split('.')[0]
        r=self.headers.get('Range','')
        if key=='view':
            page=('<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">'
                  '<body style="margin:0"><video id=v autoplay loop playsinline style="width:100%;height:225px" src="'+(cdn if not self.path.endswith('auth-tenant') else 'http://b.glitch.me:8791/')+
                  'start.mp4?'+self.path.split('?')[1]+'"></video>')
            return self.send(page.encode(),'text/html')
        if key=='worker':
            return self.send(b"self.addEventListener('activate',e=>e.waitUntil(clients.claim()))",'text/javascript')
        if key=='favicon': return self.send(b'',status=404)
        kind=('resolve' if r=='bytes=0-1' else 'own' if self.headers.get('Origin','').startswith('http') else
              'extension' if r=='bytes=0-4095' else 'native')
        hits[kind+'_'+('segments' if key.startswith('seg') else 'originalPieces' if key.startswith('old') else key)]+=1
        if kind=='extension' and self.headers.get('Cookie'): hits['extension_with_cookie']+=1
        if kind=='own' and mode.startswith('auth'): return self.send(b'',status=403)
        if key=='start' and mode in ('redirect','changed','pair','twin') and (kind!='native' or mode not in ('pair','twin')):
            end='other' if mode=='changed' and kind=='native' else 'end'
            return self.send(b'',status=302,Location=cdn+end+'.mp4')
        if key=='start' and kind=='native' and mode in ('idle','own-list','auth-list','pair','twin'):
            variant='end.mp4' if mode=='pair' else 'twin.mp4' if mode=='twin' else 'original.m3u8' if mode=='idle' else 'variant.m3u8'
            master='#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-STREAM-INF:BANDWIDTH=150000,RESOLUTION=320x180,CODECS="vp09.00.10.08,opus"\n'+cdn+variant+'\n'
            return self.send(master.encode())
        if key in ('variant','original','twin') or (mode=='pair' and key=='end' and kind=='native'):
            data=(web/'hls2/a/index.m3u8').read_bytes()
            if key=='original': data=data.replace(b'seg0',b'old0').replace(b'init.mp4',b'oldinit.mp4')
            return self.send(data,'application/vnd.apple.mpegurl')
        if key=='init' or key.startswith(('seg','old')):
            path=path.replace('oldinit','init').replace('old0','seg0')
            return self.send((web/'hls2/a'/path).read_bytes())
        data=other if kind=='native' and mode.endswith('swap') else clip
        if r.startswith('bytes='):
            a,b=r[6:].split('-')
            lo=int(a or 0); hi=min(int(b or len(data)-1),len(data)-1)
            return self.send(data[lo:hi+1],status=206,**{'Content-Range':f'bytes {lo}-{hi}/{len(data)}','Accept-Ranges':'bytes'})
        return self.send(data)
def player(pg):
    s=c._cdp(pg)
    root=s.send('DOM.getDocument',{'depth':-1,'pierce':True})['root']
    for n in c._find(root,lambda x:x.get('nodeName')=='VIDEO',[]):
        a=n.get('attributes',[])
        if 'vv' in dict(zip(a[::2],a[1::2])).get('class','').split():
            obj=s.send('DOM.resolveNode',{'nodeId':n['nodeId']})['object']
            return s.send('Runtime.callFunctionOn',{'objectId':obj['objectId'],'returnByValue':True,
               'functionDeclaration':'function(){return [!!this.getAttribute("src"),this.videoWidth,this.currentTime>0.2]}'})['result']['value']
    return []
def rules(sw):
    return sw.evaluate('async()=> (await chrome.declarativeNetRequest.getSessionRules()).filter(r=>r.id>=900001 && r.id<=999999).length')
def attempt(p,key):
    p.evaluate('(url)=>{let m=document.createElement("video");m.muted=true;m.src=url;document.body.append(m);m.play().catch(()=>{})}',cdn+key+'.mp4')
    p.wait_for_timeout(700)
def run(ctx,sw):
    global mode
    ctx.add_cookies([dict(name='fixture',value='1',domain='.kadri-a.test',path='/')])
    pg=ctx.pages[0]
    for case in sys.argv[2:]:
        mode='idle'
        host=site if case!='auth-tenant' else 'http://a.glitch.me:8791/'
        pg.goto(host+'view?'+case)
        pg.wait_for_function('v.currentTime>0.9')
        assert pg.evaluate('!!v.canPlayType("application/vnd.apple.mpegurl")')
        assert hits['native_start']>0
        pg.evaluate('v.muted=false')
        hits.clear()
        mode=case
        assert c.real_tap(pg)
        pg.wait_for_timeout(4200)
        assert hits['own_start'] and (case=='auth-tenant' or hits['native_start'])
        if case.startswith('auth-') and case!='auth-tenant': assert hits['extension_with_cookie']==1
        print(case,player(pg),'rules',rules(sw),dict(hits),flush=True)
        if case=='normal':
            assert player(pg)[1:]==[640,True]
            attempt(pg,'same')
            tab=ctx.new_page()
            tab.goto(site+'view?tab')
            attempt(tab,'otherTab')
            tab.close()
            pg.bring_to_front()
            print('Tabs',hits['native_same'],hits['native_otherTab'])
            pg.evaluate('''async()=>{await navigator.serviceWorker.register('/worker.js');await navigator.serviceWorker.ready}''')
            pg.wait_for_function('!!navigator.serviceWorker.controller')
            pg.wait_for_timeout(700)
            attempt(pg,'after')
            print('controllerchange',player(pg),rules(sw),hits['native_after'])
            pg.evaluate('async()=>{for(let r of await navigator.serviceWorker.getRegistrations())await r.unregister()}')
        pg.goto('about:blank')
        pg.wait_for_timeout(500)
        print('navigation',rules(sw),flush=True)
        hits.clear()
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8791),Server)
threading.Thread(target=srv.serve_forever,daemon=True).start()
with c.sync_playwright() as pw:
    ctx,sw,_=c.launch(pw,extra_args=['--host-resolver-rules=MAP * 127.0.0.1','--unsafely-treat-insecure-origin-as-secure='+site[:-1]])
    try: run(ctx,sw)
    finally: ctx.close()
srv.shutdown()
c.check('Messreihe vollständig',True)
c.done()
