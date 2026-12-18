"""Produktmessungen in einem isolierten Loopback-Netz. Aufruf siehe Bericht."""
import collections
import http.server
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import common as C
import h2c_ui as U

ROOT = Path(os.environ['TMPDIR'])
W, F, B = hosts = ['http://' + h + ':8791' for h in
                   ('www.kadri-a.test', 'cdn.kadri-a.test', 'www.kadri-b.test')]
marker = 'synthetic7429'
blocked, release = threading.Event(), threading.Event()
hits, switched, browser, ids = [], set(), [], {}
files = {k: (ROOT / (k + '.mp4')).read_bytes() for k in
         ['kadri-h2c-large-v1', 'av1', 'red', 'blue']}
assert len(files['red']) == len(files['blue'])


def medium(case):
    return {'av1': 'av1', 'mix': 'red', 'identity': 'red', 'guest': 'red', 'save': 'red'}.get(case, 'kadri-h2c-large-v1')


class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def out(self, status, data, headers, row=None):
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        for k, v in headers.items():
            self.send_header(k, v)
        try:
            self.end_headers()
            for i in range(0, len(data), 16384):
                b = data[i:i + 16384]
                self.wfile.write(b)
                if row:
                    row['sent'] += len(b)
                if row and row['kind'] == 'ctl' and row['case'] == 'slow':
                    time.sleep(.022)
        except OSError:
            pass

    def do_OPTIONS(self):
        self.out(204, b'', {'Access-Control-Allow-Origin': '*',
                            'Access-Control-Allow-Headers': 'Range,If-Range'})

    def do_GET(self):
        p = self.path.split('?')[0].split('/')
        if len(p) < 3:
            return self.out(404, b'', {})
        _, case, path = p
        if path == 'view':
            src = (B if case in ('cross','identity','guest') else F if case in ('return', 'cors', 'hidden') else W)
            url = f'{src}/{case}/film7429.mp4?q={marker}'
            html = ('<!doctype html><body style="margin:0"><video id=v autoplay loop '
                    f'playsinline muted style="width:100%;height:225px" src="{url}"></video>')
            return self.out(200, html.encode(), {'Content-Type': 'text/html'})
        rg = self.headers.get('Range', '')
        dest = self.headers.get('Sec-Fetch-Dest')
        kind = ('native' if dest in ('video', 'audio') else 'probe' if rg == 'bytes=0-4095'
                else 'resolve' if rg == 'bytes=0-1' else 'ctl' if rg else 'other')
        row = dict(case=case, kind=kind, final=path.startswith('end'), sent=0,
                   host=hosts.index('http://' + self.headers['Host']),
                   session=bool(self.headers.get('Cookie')), switched=case in switched)
        hits.append(row)
        hdr = {'Access-Control-Allow-Origin': '*', 'Content-Type': 'video/mp4',
               'Accept-Ranges': 'bytes'}
        if case != 'hidden':
            hdr['Access-Control-Expose-Headers'] = 'Content-Range, ETag'
        if case not in ('mix','identity','guest'):
            hdr['ETag'] = '"synthetic-v1"'
        if path == 'part.ts':
            return self.out(404, b'', {})
        if not row['final'] and (kind == 'resolve' or
                                 (case in ('return', 'cross', 'identity', 'guest', 'away') and kind == 'ctl')):
            target = {'away': B, 'appB': B, 'appF': F}.get(case, W)
            hdr['Location'] = f'{target}/{case}/end.mp4'
            return self.out(302, b'', hdr)
        change = row['switched'] and kind == 'ctl'
        data = files['blue' if (case == 'mix' and change) or (case in ('identity','guest') and row['session'] and row['final']) else medium(case)]
        if not rg:
            return self.out(200, data, hdr, row)
        a, b = rg[6:].split('-')
        start, end = int(a), min(int(b or len(data)), len(data)-1)
        hdr['Content-Range'] = f'bytes {start}-{end}/{len(data)}'
        block = data[start:end+1]
        if kind == 'ctl' and (case == 'reject' or (case == 'late' and change)):
            block = b'#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXTINF:4,\npart.ts\n#EXT-X-ENDLIST\n'.ljust(len(block))[:len(block)]
        if case == 'switch' and kind == 'ctl' and start>2200000 and not blocked.is_set():
            blocked.set()
            row['waited'] = release.wait(30)
        return self.out(206, block, hdr, row)


def node(cls, fn, many=False):
    cdp = C._cdp(pg)
    root = cdp.send('DOM.getDocument', dict(depth=-1, pierce=True))['root']
    vals = []
    for n in C._find(root, lambda n: 'attributes' in n, []):
        a = n['attributes']
        if cls not in dict(zip(a[::2], a[1::2])).get('class', '').split():
            continue
        obj = cdp.send('DOM.resolveNode', {'nodeId': n['nodeId']})['object']
        ans = cdp.send('Runtime.callFunctionOn', dict(objectId=obj['objectId'],
                       returnByValue=True, awaitPromise=True, functionDeclaration='function(){'+fn+'}'))
        vals.append(ans['result'].get('value'))
    return vals if many else next(iter(vals), None)


def frame():
    return node('vv', '''return new Promise(ok=>{
        setTimeout(()=>ok(null),4000);
        this.requestVideoFrameCallback((_,m)=>{
          let c=document.createElement("canvas"); c.width=c.height=1;
          let x=c.getContext("2d");x.drawImage(this,0,0,1,1);
          let [r,g,b]=x.getImageData(0,0,1,1).data;
          ok([+m.mediaTime.toFixed(3),r,g,b])
        })})''')


def jump(case, fraction):
    dur = float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration',
                '-of','csv=p=0',str(ROOT / (medium(case)+'.mp4'))]))
    U.show_ctl(pg)
    a,b,y = U.bar_box(pg)
    x = round(a + 7 + fraction*(b-a-14))
    target = dur*(x-a-7)/(b-a-14)
    m = U.kadri(pg)['main']
    before = U.ctlstats(U.kadri(pg))
    switched.add(case)
    pg.mouse.click(x,y)
    pg.wait_for_timeout(180)
    img = frame() if case != 'late' else None
    pg.wait_for_timeout(900)
    after = U.kadri(pg)
    result = dict(target=round(target,3), frame=img, before=m['buf'],
                  after=after.get('main',{}).get('buf'), readBefore=before.get('read'),
                  stats=U.ctlstats(after))
    print('JUMP',case,json.dumps(result))
    if case != 'late':
        C.check(case+' frame', img and abs(img[0]-target)<1 and not U.buffered_at(m,target)
                and after['main']['ab']>m['ab'] and not after['main']['paused'])
    return img


def request(e):
    req = e['request']
    if not re.search('/(film7429|end|part)\\.',req['url']):
        return
    item = dict(case=req['url'].split('/')[3], kind=e['type'], size=0, received=0, scheme=req['url'].split(':')[0],
                final='/end.mp4' in req['url'],
                rg=next((v for k,v in req['headers'].items() if k.lower()=='range'), ''))
    browser.append(item)
    ids[e['requestId']] = item


def run(case):
    if case == 'guest':
        ctx.clear_cookies()
    pg.goto(f'{W}/{case}/view')
    pg.wait_for_function('v.currentTime>1 && v.readyState>=3',timeout=20000)
    pg.evaluate('v.muted=false')
    pg.wait_for_timeout(1500)
    pre = len(hits)
    cd = len(browser)
    print('PRE',case,[i['kind'] for i in browser if i['case']==case])
    watch()
    C.check(case+' tap',C.real_tap(pg))
    pg.wait_for_timeout(300)
    watch()
    dt,m = U.wait_play(pg,time.time()+ (3 if case in ('reject','hidden') else 14))
    own = dt is not None and m['src']=='blob' and not m['obj']
    for _ in range(65):
        pg.wait_for_timeout(200)
        z = U.kadri(pg).get('main', {})
        if not own or (U.orig(pg)['paused'] and not z.get('muted') and z.get('ab',0)>m['ab']):
            break
    k = U.kadri(pg)
    orig = U.orig(pg)
    print('START',case,own,m.get('w'),orig['paused'],U.ctlstats(k))
    if case in ('reject','hidden'):
        C.check(case+' rejection',not own)
    else:
        C.check(case+' player',own and orig['paused'] and k['main']['ab']>m['ab']
                and not k['main']['muted'] and k['main']['vol']>0)
    if own and case in ('slow','fast','av1','mix','late'):
        if case=='fast':
            C.check('pause',U.click(pg,'Wiedergabe'))
            pg.wait_for_timeout(500)
            t = U.kadri(pg)['main']
            pg.wait_for_timeout(550)
            C.check('paused',t['paused'] and t['t']==U.kadri(pg)['main']['t'])
            C.check('resume',U.click(pg,'Wiedergabe') and U.wait_play(pg,time.time()+6)[0] is not None)
        first = frame()
        print('FRAME',case,first)
        img = jump(case,.78)
        if case=='mix':
            C.check('red to blue observed',first and first[1]>220 and img and img[3]>220)
        if case in ('slow','fast'):
            jump(case,.13)
        if case=='late':
            C.check('late rejection',U.kadri(pg).get('main',{}).get('src')!='blob')
        if case=='fast':
            C.check('close',U.click(pg,'Schließen'))
            pg.wait_for_timeout(1400)
            C.check('handback',not U.kadri(pg).get('vp') and U.orig(pg)['paused'])
            pg.evaluate('v.play()')
            pg.wait_for_timeout(1650)
            C.check('reopen',C.real_tap(pg) and U.wait_play(pg,time.time()+10)[1].get('src')=='blob')
    if case=='preview' and own:
        U.show_ctl(pg)
        a,b,y = U.bar_box(pg)
        pg.mouse.move(a+(b-a)*.5,y)
        pg.mouse.down()
        pg.mouse.move(a+(b-a)*.72,y,steps=9)
        pg.wait_for_timeout(650)
        vis = node('vprev','return [this.classList.contains("on"),this.classList.contains("timeonly")]')
        empty = node('vpv','return !(this.currentSrc || this.getAttribute("src") || this.srcObject)')
        print('PREVIEW',vis,empty,U.kadri(pg)['main']['src'])
        C.check('time only',vis==[True,True] and empty and U.kadri(pg)['main']['src']=='blob')
        pg.mouse.up()
        pg.wait_for_timeout(1800)
    if case=='save' and own:
        media = node('vv','return this.currentSrc')
        C.check('download menu',U.click(pg,'Herunterladen (z. B. mit YTDLnis)'))
        pg.wait_for_timeout(550)
        opts = node('vmi','''let r=this.getBoundingClientRect();return this.textContent.includes("Hier speichern")?[r.x+r.width/2,r.y+r.height/2]:null''',True)
        x,y = next(i for i in opts if i)
        start = len(hits)
        with pg.expect_download(timeout=15000) as pending:
            pg.mouse.click(x,y)
        download = pending.value
        correct = Path(download.path()).read_bytes()==files['red']
        network = [i for i in hits[start:] if i['case']==case and i['kind']=='other']
        C.check('save original',media.startswith('blob:') and download.url!=media and correct
                and len(network)==1 and network[0]['session'] and not leak(store()))
        print('SAVE',len(network),download.url==media,correct,leak(store()))
    if case in ('identity','guest') and own:
        sample = frame()
        print('COLOR',case,sample)
        C.check(case+' anonymous version',sample and sample[1]>220)
    if case=='switch' and own:
        C.check('old fetch pending',blocked.wait(5))
        C.check('old player closed',U.click(pg,'Schließen'))
        pg.wait_for_timeout(1600)
        pg.evaluate('''u=>{v.src=u;return v.play()}''',W+'/av1/film7429.mp4')
        pg.wait_for_timeout(2200)
        C.check('new tap',C.real_tap(pg))
        second=U.wait_play(pg,time.time()+10)[1]
        cut=len(hits)
        release.set()
        pg.wait_for_timeout(2600)
        end=U.kadri(pg)['main']
        old=sum(1 for i in hits[cut:] if i['case']=='switch' and i['kind']=='ctl')
        print('SWITCH',m['w'],second['w'],end['w'],old)
        C.check('switch stable',second['w']==end['w']==320 and end['t']>second['t']
                and end['src']=='blob' and not old and any(i.get('waited') for i in hits))
    if own and case.startswith('app'):
        C.check('no prefetch',not any(i['kind']=='resolve' for i in hits[pre:]))
        C.check('more',U.click(pg,'Mehr'))
        pg.wait_for_timeout(400)
        opts = node('vmi','''let r=this.getBoundingClientRect();return this.textContent.includes("In App öffnen")?[r.x+r.width/2,r.y+r.height/2]:null''',True)
        x,y = next(i for i in opts if i)
        pg.mouse.click(x,y)
        pg.wait_for_timeout(4000)
        chain = [(i['host'],i['session']) for i in hits[pre:] if i['kind']=='resolve']
        print('APP',case,chain)
        expected = [(0,True)] + {'appW':[(0,True)],'appF':[(1,True)],'appB':[]}[case]
        C.check(case+' resolve',chain==expected)
    if case in ('fast','late','reject','hidden'):
        privacy(case)
    records = [i for i in hits[pre:] if i['case']==case]
    events = [i for i in browser[cd:] if i['case']==case]
    print('NET',case,dict(collections.Counter((i['kind'],i['host'],i['final'],i['session'],i['switched']) for i in records)),
          dict(collections.Counter(i['kind'] for i in events)),
          'ctl writes',sum(i['sent'] for i in records if i['kind']=='ctl'),
          'CDP payload',sum(i['received'] for i in events if i['kind']=='Fetch' and i['rg'] not in ('bytes=0-4095','bytes=0-1')),
          'CDP complete',sum(i['size'] for i in events if i['kind']=='Fetch' and i['rg'] not in ('bytes=0-4095','bytes=0-1')))
    if case.startswith('app'):
        print('OUT',case,[(i['scheme'],i['final']) for i in events if i['kind']=='Document'])
    if case in ('return','cross','identity','guest'):
        modes = [i['session'] for i in records if i['kind']=='ctl' and i['final']]
        C.check(case+' stable anonymous',len(modes)>1 and not any(modes))
    if case != 'switch':
        C.check(case+' no native',not any(i['kind']=='native' for i in records)
                and not any(i['kind']=='Media' for i in events))
    C.check(case+' foreign anonymous',not any(i['kind']=='ctl' and i['host']!=0 and i['session'] for i in records))
    if case=='guest':
        ctx.add_cookies([dict(url=h,name='demo',value='1') for h in hosts])
    pg.goto('about:blank')
    pg.wait_for_timeout(400)


def watch():
    for cls in ['toast','vind']:
        node(cls,'''if(!this.review){this.review=[this.textContent];
             new MutationObserver(()=>this.review.push(this.textContent)).observe(this,
             {subtree:true,childList:true,characterData:true})}''')


def store():
    return sw.evaluate('''async()=>JSON.stringify([await chrome.storage.local.get(null),
              await chrome.storage.session.get(null)])''')+pg.evaluate('JSON.stringify([localStorage,sessionStorage])')


def leak(s):
    return bool(re.search(r'kadri-[ab]\.test|:8791|film7429|synthetic7429|blob:http',s,re.I))


def privacy(case):
    texts = [node(cls,'return this.review||[this.textContent]') or [] for cls in ['toast','vind']]
    menu = []
    if U.kadri(pg).get('vp'):
        U.show_ctl(pg)
        pos = C.button_center(pg,'Herunterladen (z. B. mit YTDLnis)')
        if pos:
            pg.mouse.click(*pos,button='right')
            pg.wait_for_timeout(350)
            menu = node('vmi','return this.textContent',True)
    sw.evaluate('''async()=>{let [t]=await chrome.tabs.query({active:true,currentWindow:true});
             await chrome.tabs.sendMessage(t.id,{t:"kadri-menu"},{frameId:0})}''')
    pg.wait_for_timeout(550)
    diag = 'return this.querySelector("textarea").value'
    anon = node('diag',diag) or ''
    xy = node('dfull','this.scrollIntoView({block:"center"});let r=this.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]')
    pg.mouse.click(*xy)
    pg.wait_for_timeout(300)
    full = node('diag',diag) or ''
    flags = [leak(s) for s in [store(),str(texts),str(menu),anon,full]]
    print('PRIV',case,len(anon),[len(a) for a in texts],len(menu),flags)
    C.check(case+' privacy',anon and flags==[False]*4+[True] and
            (bool(menu) if case=='fast' else any(any(t) for t in texts)))


srv = http.server.ThreadingHTTPServer(('127.0.0.1',8791),Server)
threading.Thread(target=srv.serve_forever,daemon=True).start()
with C.sync_playwright() as p:
    ctx,sw,_ = C.launch(p,extra_args=['--host-resolver-rules=MAP * 127.0.0.1',
                       '--no-proxy-server','--unsafely-treat-insecure-origin-as-secure='+','.join(hosts)])
    pg = ctx.pages[0]
    net = ctx.new_cdp_session(pg)
    net.send('Network.enable')
    net.on('Network.requestWillBeSent',request)
    def data(e):
        i = ids.get(e['requestId'])
        if i:
            i['received'] += e['dataLength']
    net.on('Network.dataReceived',data)
    net.on('Network.loadingFinished',lambda e: ids.get(e['requestId'],{}).update(size=e['encodedDataLength']))
    ctx.add_cookies([dict(url=h,name='demo',value='1') for h in hosts])
    pg.goto(W+'/fast/view')
    clean = not leak(store())
    sw.evaluate('(m)=>chrome.storage.local.set({review:m})',marker)
    found = leak(store())
    sw.evaluate('()=>chrome.storage.local.remove("review")')
    C.check('canary',clean and found and not leak(store()))
    for case in sys.argv[1:]:
        try:
            run(case)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            C.invalid(case,type(exc).__name__)
    ctx.close()
srv.shutdown()
C.done()
