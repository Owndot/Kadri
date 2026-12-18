"""Lokale Produktprobe zur Bindung über Quellengrenzen. Nur in Loopback-Namespace starten."""
import http.server
import json
import sys
import threading
import time
from pathlib import Path

import common as C
import h2c_ui as U
import h2c_media

PORT = 8794
W, B = origins = ['http://' + name + ':' + str(PORT) for name in
                   ('www.kadri-a.test', 'www.kadri-b.test')]
images = {c: Path(p).read_bytes() for c, p in h2c_media.colors().items()}
assert len(images['red']) == len(images['blue'])
rows = []
starts = {}


class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, data, headers):
        try:
            self.send_response(status)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            for key, val in headers.items():
                self.send_header(key, val)
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass

    def do_OPTIONS(self):
        self.send(204, b'', {'Access-Control-Allow-Origin': '*',
                             'Access-Control-Allow-Headers': 'Range, X-Page, If-Range'})

    def do_GET(self):
        parts = self.path.strip('/').split('/')
        if len(parts) != 2:
            return self.send(404, b'', {})
        case, name = parts
        key = name.split('.')[0]
        root = f'/{case}/'
        end = W + root + 'end.mp4'
        first = B + root + 'film.mp4'
        if key == 'view':
            choices = [end, first]
            if case == 'single':
                choices = [first]
            elif case in ('retry', 'retryLater'):
                choices = [W + root + 'start.mp4']
            elif case == 'direct':
                choices = [end]
            page = '''<!doctype html><meta charset=utf-8><body style="margin:0">
            <video id=v autoplay muted loop playsinline style="width:100%;height:225px"></video>
            <script>(async()=>{
              for(const u of CHOICES) await (await fetch(u,{headers:{"X-Page":"1",Range:"bytes=0-1023"}})).arrayBuffer();
              v.src=URL.createObjectURL(await (await fetch("blobdata",{headers:{"X-Page":"1"}})).blob());
              await v.play()
            })()</script>'''.replace('CHOICES', json.dumps(choices))
            return self.send(200, page.encode(), {'Content-Type':'text/html'})
        rg = self.headers.get('Range', '')
        dest = self.headers.get('Sec-Fetch-Dest')
        role = ('page' if self.headers.get('X-Page') else 'native' if dest in ('audio','video')
                else 'probe' if rg=='bytes=0-4095' else 'resolve' if rg=='bytes=0-1'
                else 'ctl' if rg else 'other')
        logged = bool(self.headers.get('Cookie'))
        host = 'W' if 'http://'+self.headers['Host']==W else 'B'
        row = dict(case=case, ms=round(1000*(time.monotonic()-starts[case])), host=host,
                   path=key, role=role, session=logged, rg=rg, status=0)
        rows.append(row)
        hd = {'Content-Type':'video/mp4', 'Accept-Ranges':'bytes',
              'Access-Control-Allow-Origin':'*','Access-Control-Expose-Headers':'Content-Range,ETag'}

        def emit(status, body=b''):
            row['status'] = status
            return self.send(status, body, hd)

        if key=='blobdata':
            hd['Content-Type']='application/octet-stream'
            return emit(200,images['red'])
        if key in ('start','film') and (role=='ctl' or case=='probe' and role=='probe'):
            hd['Location'] = end if key=='film' else first
            return emit(302)
        if key=='end' and role in ('ctl','probe') and not logged:
            previous = [r for r in rows if r['case']==case and r['path']=='end' and r['role']==role]
            if case in ('retry','retryLater'):
                if len(previous)==(1 if case=='retry' else 4):
                    return emit(503)
            elif case=='hidden':
                hd.pop('Access-Control-Expose-Headers')
            else:
                if case=='cors':
                    hd.pop('Access-Control-Allow-Origin')
                if case=='late' and len(previous)==1:
                    time.sleep(10.7)
                    row['reply_ms']=round(1000*(time.monotonic()-starts[case]))
                return emit(401)
        data = images['blue' if logged and key=='end' and role!='page' else 'red']
        if case in ('direct','retry','retryLater'):
            hd['ETag']='"fixed"'
        if not rg:
            return emit(200,data)
        low, high = rg[6:].split('-')
        lo, hi = int(low), min(int(high or len(data)),len(data)-1)
        hd['Content-Range']=f'bytes {lo}-{hi}/{len(data)}'
        return emit(206, data[lo:hi+1])


def run(case, pg):
    starts[case]=time.monotonic()
    pg.goto(W+'/'+case+'/view')
    pg.wait_for_function('v.currentTime>1 && v.readyState>=3',timeout=15000)
    pg.evaluate('v.muted=false')
    pg.wait_for_timeout(1400)
    cdp = pg.context.new_cdp_session(pg)
    cdp.send('Network.enable')
    events = []
    def observe(e):
        url=e['request']['url']
        if '/'+case+'/' not in url:
            return
        path=url.rsplit('/',1)[1].split('.')[0]
        if path in ('start','film','end'):
            events.append((e['type'],path))
    cdp.on('Network.requestWillBeSent',observe)
    cdp.on('Network.loadingFailed',lambda e: events.append(('failure',
        (e.get('corsErrorStatus') or {}).get('corsError','other'))))
    before = [r for r in rows if r['case']==case]
    if not before or any(r['role']!='page' for r in before) or not C.real_tap(pg):
        C.invalid(case+' Vorbedingung')
        return
    pg.wait_for_timeout(12800 if case=='late' else 4400)
    k=U.kadri(pg)
    m=k.get('main') or {}
    own=m.get('src')=='blob' and not m.get('obj') and m.get('w',0)>0
    color=U.color((U.frame_now(pg) or {}).get('rgb')) if own else '-'
    cdp.detach()
    sequence=[]
    for event in events:
        if sequence and tuple(sequence[-1][:2])==event:
            sequence[-1][2]+=1
        else:
            sequence.append([*event,1])
    print('CDP',case,json.dumps(sequence))
    traffic=[r for r in rows if r['case']==case]
    activity=traffic[len(before):]
    ends=[r for r in activity if r['path']=='end']
    print('TRACE',case,'own',own,'color',color,'page',len(before),'requests',len(activity))
    # Einzeln die 1. und letzte gleichartige Anfrage, dazwischen nur die Anzahl.
    groups=[]
    for r in traffic:
        fields=[r[x] for x in ['host','path','role','session','status']]
        if not groups or groups[-1][:5]!=fields:
            groups.append(fields+[0,r['ms'],r['rg'],r.get('reply_ms')])
        groups[-1][5]+=1
    print('SERVER',case,json.dumps(groups))
    if not ends or (case!='direct' and ends[0]['session']):
        C.invalid(case+' anonyme Ankunft nicht belegt')
        return
    C.check(case+' kein nativer Ersatz',not any(r['role']=='native' for r in activity))
    if case=='direct':
        C.check(case+' direkter Start',own and color=='blau' and all(r['session'] for r in ends))
    else:
        i=activity.index(ends[0])
        C.check(case+' ab anonymer Ankunft null Sitzungsabrufe',
                not any(r['session'] for r in activity[i:]))
    if case=='hidden':
        C.check(case+' rotes Bild ohne Probe am Endpunkt',
                own and color=='rot' and all(r['role']=='ctl' for r in ends))
    if case in ('plain','single'):
        C.check(case+' getrennte Kandidaten',len(ends)==(1 if case=='single' else 2)
                and all(r['role']=='ctl' and r['status']==401 for r in ends) and not own)
    if case in ('retry','retryLater'):
        fail=next((j for j,r in enumerate(ends) if r['status']==503),None)
        C.check(case+' gleicher Bereich nach 503',fail is not None and fail+1<len(ends)
                and ends[fail]['rg']==ends[fail+1]['rg'] and own and color=='rot')
    pg.goto('about:blank')


server=http.server.ThreadingHTTPServer(('127.0.0.1',PORT),Site)
threading.Thread(target=server.serve_forever,daemon=True).start()
with C.sync_playwright() as p:
    ctx,_,_=C.launch(p,extra_args=['--host-resolver-rules=MAP * 127.0.0.1','--no-proxy-server',
                                  '--unsafely-treat-insecure-origin-as-secure='+','.join(origins)])
    ctx.add_cookies([dict(url=u,name='demo',value='1') for u in origins])
    for case in sys.argv[1:]:
        run(case,ctx.pages[0])
    ctx.close()
server.shutdown()
C.done()
raise SystemExit(C.exit_code())
