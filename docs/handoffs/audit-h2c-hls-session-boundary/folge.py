"""Lokale Produktabnahme. Nur Loopback, synthetische Inhalte, ein Prozess pro Fall."""
import collections
import http.server
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

import common as C
import h2c_ui as U
import test_h2c_hls_session_ext as H

assert {i for _, i in socket.if_nameindex()} == {'lo'}
case = sys.argv[1]
assert case in ('label', 'range', 'mixed', 'suffix', 'direct', 'wait', 'error', 'close', 'key', 'jump',
                'preview', 'live', 'retry', 'll', 'cors', 'audio', 'quality')
W, B = H.W, H.B
D = Path(os.environ['TMPDIR'])
assert H.media()
name = 'list.mp4' if case in ('label','direct','range','mixed') else 'master.m3u8'
paths = [('W',name)]
if case in ('wait','error','cors'):
    paths.insert(0, ('W','end.mp4'))
if case in ('label','range'):
    paths.append(('B','film.mp4'))
if case in ('preview','live','ll','retry','audio','quality'):
    paths = [('B',name)]
H.CASES[case] = dict(pagefetch=paths)
release = threading.Event()
pending = threading.Event()
done = threading.Event()
hits = collections.Counter()
zero = time.monotonic()


def ms():
    return round((time.monotonic()-zero)*1000)


class Server(H.Srv):
    def do_GET(self):
        key = self.path.split('?')[0].split('/')[-1]
        if key in ('view','blobdata','end.mp4','film.mp4') or self.headers.get('X-Page'):
            if key == name and self.headers.get('X-Page'):
                self.page(key)
                return
            return super().do_GET()
        if not self.path.startswith('/'+case+'/'):
            return self.send(404,b'',{})
        host = H.HOSTS.get(self.headers['Host'],'?')
        rg = self.headers.get('Range','')
        role = ('native' if self.headers.get('Sec-Fetch-Dest') in ('audio','video') else
                'probe' if rg=='bytes=0-4095' else 'resolve' if rg=='bytes=0-1' else 'hls')
        row = dict(host=host, path=key, role=role, cookie=bool(self.headers.get('Cookie')),
                   t=time.time(), status=0)
        with H.LOCK:
            H.LOG.append(row)
            hits[key] += 1
            n = hits[key]
        def target(u, site=W):
            return site+'/'+case+'/'+u

        def reply(body=b'', mime='application/vnd.apple.mpegurl', code=200, **extra):
            if case in ('range','mixed') and rg and key==name:
                body=body.encode() if isinstance(body,str) else body
                stop=min(int(rg.split('-')[-1]),len(body)-1)
                extra.update({'Content-Range':f'bytes 0-{stop}/{len(body)}','Accept-Ranges':'bytes'})
                body=body[:stop+1]
                code=206
            row['status']=code
            hd={'Content-Type':mime,'Access-Control-Allow-Origin':'*',**extra}
            self.send(code,body.encode() if isinstance(body,str) else body,hd)

        if key == name:
            if case in ('wait','close') and n==1:
                pending.set()
                release.wait(17)
                row['reply_t']=time.time()
                done.set()
            if case == 'cors' and n==1:
                return reply(code=302,Location=target('denied',B))
            if case == 'error' and row['t'] - next(r['t'] for r in H.LOG if r['role']=='hls') < 0.45:
                row['status']='closed'
                self.close_connection=True
                return
            site = B if case in ('suffix','mixed') else W
            top = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=320x180\n'
            if case == 'audio':
                return reply('#EXTM3U\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="a",NAME="Test",DEFAULT=YES,AUTOSELECT=YES,URI="'+
                             target('audio.m3u8')+'"\n#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=320x180,AUDIO="a"\n'+
                             target('level.m3u8')+'\n')
            if case in ('preview','quality'):
                return reply('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=120000,RESOLUTION=256x144\n'+target('low.m3u8')+
                             '\n#EXT-X-STREAM-INF:BANDWIDTH=450000,RESOLUTION=320x180\n'+target('high.m3u8')+'\n')
            return reply(top+target('level.m3u8',site)+'\n')
        if key=='denied':
            row['status']=401
            return self.send(401,b'',{})
        if key.endswith('.m3u8'):
            if case=='ll':
                start=min(n-1,8)
                text='#EXTM3U\n#EXT-X-VERSION:9\n#EXT-X-TARGETDURATION:2\n'
                text+='#EXT-X-PART-INF:PART-TARGET=2.0\n#EXT-X-SERVER-CONTROL:PART-HOLD-BACK=4.0\n'
                text+=f'#EXT-X-MEDIA-SEQUENCE:{start}\n#EXT-X-MAP:URI="'+target('init.mp4')+'"\n'
                for j in range(start,start+5):
                    text+='#EXT-X-PART:DURATION=2.0,INDEPENDENT=YES,URI="'+target('part%d.m4s'%j)+'"\n'
                    text+='#EXTINF:2,\n'+target('unit%d.m4s'%j)+'\n'
                for j in range(start+5,start+6):
                    text+='#EXT-X-PART:DURATION=2.0,INDEPENDENT=YES,URI="'+target('part%d.m4s'%j)+'"\n'
                return reply(text)
            if case=='live':
                start=min(n-1,5)
                text='#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:2\n#EXT-X-MEDIA-SEQUENCE:%d\n'%start
                text+='#EXT-X-MAP:URI="'+target('init.mp4')+'"\n'
                for j in range(start,start+6):
                    text+='#EXTINF:2,\n'+target('unit%d.m4s'%j)+'\n'
                return reply(text)
            text='#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:81\n'
            seg={'high.m3u8':'high.ts','low.m3u8':'low.ts'}.get(key,'part.ts')
            if case=='audio':
                seg='sound.ts' if key=='audio.m3u8' else 'picture.ts'
            if case=='key':
                text+='#EXT-X-KEY:METHOD=AES-128,URI="'+target('start.bin')+'"\n'
                seg='enc.ts'
            if case=='jump':
                seg='start.ts'
            return reply(text+'#EXTINF:80,\n'+target(seg)+'\n#EXT-X-ENDLIST\n')
        if key in ('start.ts','start.bin'):
            return reply(code=302,Location=target('part.ts' if key.endswith('.ts') else 'key.bin'))
        if key == 'key.bin':
            return reply(H.KEY,'application/octet-stream')
        if key == 'init.mp4' or key.endswith('.m4s'):
            return reply((D/key.replace('part','unit')).read_bytes(),'video/mp4')
        if key.endswith('.ts'):
            if key in ('sound.ts','picture.ts'):
                return reply((D/key).read_bytes(),'video/mp2t')
            if case=='retry' and n==1:
                return reply(code=503)
            color='blue' if row['cookie'] else 'red'
            return reply(H.MEDIA[color+('.enc' if key=='enc.ts' else '.ts')],'video/mp2t')
        return reply(code=404)

    def page(self,key):
        H.LOG.append(dict(host=H.HOSTS[self.headers['Host']],path=key,role='page',
                          cookie=bool(self.headers.get('Cookie')),t=time.time(),status=200))
        self.send(200,b'fixture',{'Access-Control-Allow-Origin':'*'})


def require(ok, why):
    if not ok:
        raise ValueError(why)


def menu(pg, label):
    pg.wait_for_timeout(350)
    cdp=C._cdp(pg)
    doc=cdp.send('DOM.getDocument',{'depth':-1,'pierce':True})['root']
    for node in C._find(doc,lambda x:x.get('nodeName')=='BUTTON',[]):
        if 'menuitemradio' not in node.get('attributes',[]):
            continue
        if (node.get('children') or [{}])[0].get('nodeValue')==label:
            q=cdp.send('DOM.getBoxModel',{'nodeId':node['nodeId']})['model']['border']
            pg.mouse.click(sum(q[0::2])/4,sum(q[1::2])/4)
            return
    raise ValueError('Menüpunkt fehlt')


def act(pg):
    pg.goto(W+'/'+case+'/view')
    pg.wait_for_function('v.currentTime>1 && v.readyState>=3',timeout=15000)
    pg.evaluate('v.muted=false')
    pg.wait_for_timeout(1400)
    require(all(r['role']=='page' for r in H.LOG) and any(r['cookie'] and r['host']=='W' for r in H.LOG),'Seitenkontrolle')
    net = pg.context.new_cdp_session(pg)
    net.send('Network.enable')
    seen=[]
    failures=[]
    net.on('Network.loadingFailed',lambda e:failures.append(e.get('errorText','?')))
    def observe(e):
        u=e['request']['url'].split('?')[0]
        if '/'+case+'/' in u:
            seen.append([ms(),e['type'],u.split('/')[-1]])
    net.on('Network.requestWillBeSent',observe)
    workers=[]
    def worker(req):
        if req.service_worker and '/'+case+'/' in req.url:
            workers.append([req.url.split('/')[-1],req.headers.get('range')=='bytes=0-1'])
    pg.context.on('request',worker)
    start=len(H.LOG)
    print('Tipp',ms())
    require(C.real_tap(pg),'Tipp')
    if case in ('wait','close'):
        require(pending.wait(5),'offenes Manifest')
        if case=='close':
            require(U.click(pg,'Schließen'),'Schließen')
            pg.wait_for_timeout(800)
            require(not U.kadri(pg).get('vp'),'geschlossen')
            pg.evaluate('''u=>{v.src=u;v.muted=true;return v.play()}''',W+'/'+case+'/end.mp4')
            pg.wait_for_timeout(1500)
            pg.evaluate('v.muted=false')
            print('Neuwahl',ms())
            start=len(H.LOG)
            require(C.real_tap(pg),'Neuwahl')
        limit=time.monotonic()+13
        while time.monotonic()<limit and not any(r['role']=='ctl' for r in H.LOG[start:]):
            pg.wait_for_timeout(80)
        require(any(r['role']=='ctl' for r in H.LOG[start:]) and not done.is_set(),'Controller vor alter Antwort')
        release.set()
        require(done.wait(2),'Antwortversuch')
    if case in ('key','jump'):
        pg.wait_for_timeout(9000)
        col=H.frame(pg,0.5)
    else:
        col=H.frame(pg,13)
        pg.wait_for_timeout(6500 if case in ('live','ll') else 2800)
    if case=='quality':
        require(col=='rot' and hits['high.ts'] and hits['low.ts'],'Vorwärmen')
        require(U.click(pg,'Mehr'),'Mehr')
        menu(pg,'Qualität')
        mark=len(H.LOG)
        print('Qualität',ms(),'144p')
        menu(pg,'144p')
        pg.wait_for_timeout(1300)
        require(any(r['path']=='low.ts' for r in H.LOG[mark:]),'neues niedriges Segment')
        col=H.frame(pg,4)
    print('Fehler',failures)
    print('Worker',json.dumps(workers))
    print('Bild',col,'CDP',json.dumps(seen))
    seq=H.LOG[start:]
    require(seq,'Versand')
    require(not any(r['host']=='?' for r in seq),'Host')
    if case in ('label','range','direct','mixed','suffix'):
        require(len(workers)==sum(r['role']=='resolve' for r in seq) and all(x==[name,True] for x in workers),'Worker-Zuordnung')
        require(any(r['path']=='part.ts' for r in seq),'HLS-Segment')
    C.check('kein nativer Ersatz',not any(r['role']=='native' for r in seq))
    if case in ('key','jump'):
        sent=[r for r in seq if r['path'].startswith('start.')]
        require(sent and all(r['cookie'] and r['status']==302 for r in sent),'angemeldete Weiterleitung')
        C.check('Weiterleitung beendet',not any(r['path'] in ('part.ts','key.bin') for r in seq) and col=='-')
        return
    if case in ('close','direct'):
        if case=='close':
            require(any(r['role']=='ctl' for r in seq if r['t']>next(x['reply_t'] for x in H.LOG if 'reply_t' in x)),'Folgeabruf')
            C.check('kein alter HLS-Folgeabruf',not any(r['role']=='hls' for r in seq))
        C.check('erlaubte Sitzung',col=='blau' and all(r['cookie'] and r['host']=='W' for r in seq))
        return
    if case in ('label','range'):
        require([(r['path'],r['role']) for r in seq[:2]]==[('film.mp4','probe'),('film.mp4','ctl')],'MP4-Vorlauf')
    if case=='audio':
        require(hits['audio.m3u8'] and hits['sound.ts'] and hits['picture.ts'],'Nebenspur')
    if case in ('preview','quality'):
        require(hits['high.ts'] and hits['low.ts'] and hits[name]>=2,'beide Stufen')
        second=[r['t'] for r in seq if r['path']==name][1]
        require(any(r['path']=='high.ts' and r['t']<second for r in seq) and
                any(r['path']=='low.ts' and r['t']>second for r in seq),'Reihenfolge')
    if case=='ll':
        require(any(k.startswith('part') and k.endswith('.m4s') for k in hits),'LL-Teilsegment')
    if case=='error':
        require(failures and any(r['status']=='closed' for r in seq),'Fetch-Fehler')
    if case=='cors':
        require(failures and hits['denied'],'CORS-Sperre')
    if case=='live':
        require(hits['level.m3u8']>hits[name] and hits['init.mp4'] and any(k.endswith('.m4s') for k in hits),'Live und Init')
    if case=='retry':
        require(hits['part.ts']>=2 and any(r['status']==503 for r in seq),'503')
    if case in ('wait','error','cors'):
        require(seq[0]['cookie'] and seq[0]['path']==name,'berechtigter Start')
        cut=next(i for i,r in enumerate(seq) if r['status']!='closed') if case=='error' else 1
    else:
        cut=next((i for i,r in enumerate(seq) if r['host']=='B'),None)
        require(cut is not None,'B')
    if case in ('wait','error','cors'):
        require(cut<len(seq),'kein zweiter Versuch')
    C.check('keine neue Sitzung',not any(r['cookie'] for r in seq[cut:]))
    C.check('Gastbild',col=='rot')


class Quiet(http.server.ThreadingHTTPServer):
    def handle_error(self,*args):
        pass


server=Quiet(('127.0.0.1',H.P),Server)
threading.Thread(target=server.serve_forever,daemon=True).start()
epoch=time.time()-ms()/1000
with C.sync_playwright() as p:
    ctx,_,_=C.launch(p,extra_args=['--host-resolver-rules=MAP * 127.0.0.1','--no-proxy-server',
                                   '--unsafely-treat-insecure-origin-as-secure='+W+','+B])
    ctx.add_cookies([dict(url=u,name='demo',value='1') for u in (W,B)])
    try:
        act(ctx.pages[0])
    except ValueError as exc:
        C.invalid(case,str(exc))
    finally:
        release.set()
        ctx.close()
        print('Server',json.dumps([[round((r['t']-epoch)*1000),r['host'],r['path'],r['role'],int(r['cookie']),r['status']]+
               ([round((r['reply_t']-epoch)*1000)] if 'reply_t' in r else []) for r in H.LOG]))
server.shutdown()
C.done()
raise SystemExit(C.exit_code())
