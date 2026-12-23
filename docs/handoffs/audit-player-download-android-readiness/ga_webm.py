"""Gesamtaudit WebM: Varianten echter Dateien, beschaedigte Fortsetzung, Dateiwechsel, Sitzungsgrenze. Produktbau, Loopback."""
import http.server, json, os, threading, time
from pathlib import Path
import common as C, h2c_ui as U
P=8795; W='http://www.kadri-a.test:%d'%P; B='http://www.kadri-b.test:%d'%P; D=Path(os.environ['GA_LANG'])/'webm'; LOG=[]; ST={}
class S(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a): pass
    def do_GET(self):
        p=self.path.split('?')[0]; c,_,f=p.strip('/').partition('/'); d=self.headers.get('Sec-Fetch-Dest'); rg=self.headers.get('Range',''); host='W' if 'kadri-a' in self.headers['Host'] else 'B'
        o=self.headers.get('Origin'); cors={'Access-Control-Allow-Origin':o,'Access-Control-Expose-Headers':'Content-Range, Content-Length, ETag'} if o else {}
        if f=='view':
            src={'fremd-umleitung':B+'/%s/film.webm'%c}.get(c,'/%s/film.webm'%c); b=('<!doctype html><meta name=viewport content="width=device-width"><body style="margin:0"><video id=v autoplay muted loop playsinline style="width:100%%;height:225px" src="%s"></video>'%src).encode()
            self.send_response(200); [self.send_header(*x) for x in (('Content-Type','text/html'),('Content-Length',str(len(b))))]; self.end_headers(); self.wfile.write(b); return
        if d=='empty': LOG.append((host,f,rg,'sitz=' in self.headers.get('Cookie','')))
        if d in('video','audio'): LOG.append((host,f,'NATIV',None))
        if c=='fremd-umleitung' and host=='B' and d=='empty' and rg!='bytes=0-4095':
            self.send_response(302); [self.send_header(k,v) for k,v in dict(cors,**{'Location':W+'/%s/ziel.webm'%c,'Content-Length':'0'}).items()]; self.end_headers(); return
        fn={'kaputt':'vp9opus','wechsel':'vp9opus','fremd-umleitung':'vp9opus'}.get(c,c)
        try: b=(D/(fn+'.webm')).read_bytes()
        except OSError: b=b''
        lo,_,hi=rg[6:].partition('-') if rg else ('0','',''); lo=int(lo or 0); hi=min(int(hi) if hi else len(b)-1,len(b)-1); part=b[lo:hi+1]; tag='"a"'
        if d=='empty' and c=='kaputt' and lo>70000 and hi<len(b)-1 and lo+len(part)<len(b)-5000 and ST.get('scharf'): part=bytes(x^0x55 for x in part)
        tot=len(b)
        if d=='empty' and c=='wechsel' and ST.get('scharf'): tag='"b"'; tot+=1000
        h=dict(cors,**{'Content-Type':'video/webm','Content-Length':str(len(part)),'Accept-Ranges':'bytes','ETag':tag,'Cache-Control':'no-store'})
        if rg: h['Content-Range']='bytes %d-%d/%d'%(lo,hi,tot)
        self.send_response(206 if rg else 200 if b else 404); [self.send_header(k,v) for k,v in h.items()]; self.end_headers()
        try: self.wfile.write(part)
        except OSError: pass
def seh(pg):
    k=U.kadri(pg); m=k.get('main') or {}; f=(U.frame_now(pg) or {}) if m.get('rs',0)>=2 else {}
    return dict(offen=bool(k.get('vp')),art='Spiegel' if m.get('obj') else m.get('src'),mt=f.get('mt'),t=round(m.get('t') or 0,2),seite=pg.evaluate('[v.muted,v.paused,+v.currentTime.toFixed(1)]'),hinweis=((k.get('toast') or {}).get('text') or '')[:120],ab=m.get('ab'),err=m.get('err'),ctl=(k.get('vp') or {}).get('c'))
def run(pg,c):
    ST.clear(); LOG.clear(); pg.goto(W+'/%s/view'%c); pg.wait_for_function('v.currentTime>1&&v.readyState>=3',timeout=12000); pg.evaluate('v.muted=false'); pg.wait_for_timeout(1300)
    if not C.real_tap(pg): return C.invalid(c,'Tipp')
    U.wait_play(pg,time.time()+12); pg.wait_for_timeout(1200); a=seh(pg); ST['scharf']=1; own=a['art']=='blob'; print('OBS',c,json.dumps(a),flush=True)
    if own:
        U.show_ctl(pg); p=U.seek_plan(pg,.75,60.0); pg.mouse.click(p['x'],p['y']); dt,_=U.wait_play(pg,time.time()+8,near=p['target']); b=seh(pg); pg.wait_for_timeout(1200); e=seh(pg); print('OBS',c,'Sprung',round(p['target'],2),json.dumps([b,e]),flush=True)
        if c in('kaputt','wechsel'): C.check(c+': ungueltige Fortsetzung wird nicht als eigene WebM gespielt',e['art']!='blob' or not (e['mt'] and abs(e['mt']-p['target'])<4),[e['art'],e['mt'],e['ctl']])
        else:
            C.check(c+': eigene WebM, Sprung zeigt Zielbild',dt is not None and e['mt'] is not None and abs(e['mt']-p['target'])<4,[p['target'],e['mt']])
            if 'opus' in c: C.check(c+': Ton dekodiert nach Sprung',(e['ab'] or 0)>(b['ab'] or 0),[b['ab'],e['ab']])
    else: C.check(c+': keine eigene Wiedergabe, sauberer Rueckfall auf Spiegel',a['art']=='Spiegel',a['ctl'])
    if c=='fremd-umleitung':
        r=[x for x in LOG if x[2]!='NATIV']; print('OBS',c,r[:8],flush=True); i=next((i for i,x in enumerate(r) if not x[3]),None); C.check(c+': nach erstem anonymen Abruf kein Cookie',i is not None and not any(x[3] for x in r[i:]) and any(x[0]=='W' for x in r),r[:6])
    n=sum(x[2]=='NATIV' for x in LOG); U.click(pg,'Schließen'); pg.wait_for_timeout(600); k=len([x for x in LOG if x[2]!='NATIV']); pg.wait_for_timeout(1500); C.check(c+': nach Schliessen kein Abruf',len([x for x in LOG if x[2]!='NATIV'])==k)
def seitenwechsel(pg,c):
    ST.clear(); LOG.clear(); pg.goto(W+'/vp9opus/view'); pg.wait_for_function('v.currentTime>1&&v.readyState>=3',timeout=12000); pg.evaluate('v.muted=false'); pg.wait_for_timeout(1300)
    if not C.real_tap(pg): return C.invalid(c,'Tipp')
    U.wait_play(pg,time.time()+12); a=seh(pg); U.show_ctl(pg); p=U.seek_plan(pg,.6,60.0); pg.mouse.click(p['x'],p['y'])   # Sprung laeuft, dann wechselt die Seite
    pg.evaluate("()=>{v.src='/altref-opus/film.webm';v.muted=false;v.play()}"); pg.wait_for_timeout(700); n=len(LOG); pg.wait_for_timeout(2500); b=seh(pg); alt=[x for x in LOG[n:] if x[2]!='NATIV']; print('OBS',c,json.dumps([a,b]),alt,flush=True)
    C.check(c+': alter Player zu, keine weiteren Abrufe',a['art']=='blob' and not b['offen'] and not alt)
def qualitaet(pg,c):   # Seite tauscht nur die Datei desselben Videos (gleiche Laenge, Stelle bleibt)
    ST.clear(); LOG.clear(); pg.goto(W+'/vp9opus/view'); pg.wait_for_function('v.currentTime>1&&v.readyState>=3',timeout=12000); pg.evaluate('v.muted=false'); pg.wait_for_timeout(1300)
    if not C.real_tap(pg): return C.invalid(c,'Tipp')
    U.wait_play(pg,time.time()+12); pg.wait_for_timeout(3000); a=seh(pg); pg.evaluate("()=>{const t=v.currentTime;v.src='/vp9opus/film.webm?stufe=2';v.currentTime=t}"); pg.wait_for_timeout(2500); b=seh(pg); print('OBS',c,json.dumps([a,b]),flush=True)
    C.check(c+': Player bleibt beim Dateitausch desselben Videos offen',b['offen'],b['seite'])
def main():
    http.server.ThreadingHTTPServer.handle_error=lambda *a:None
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',P),S); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
    with C.sync_playwright() as pw:
        for c in os.environ['GA_ONLY'].split(','):
            ctx,_,_=C.launch(pw,extra_args=['--host-resolver-rules=MAP * 127.0.0.1','--no-proxy-server','--unsafely-treat-insecure-origin-as-secure='+W+','+B])
            try: ctx.add_cookies([dict(url=u,name='sitz',value='1') for u in (W,B)]); (dict(seitenwechsel=seitenwechsel,qualitaet=qualitaet).get(c) or run)(ctx.pages[0],c)
            except Exception as e: C.invalid(c,type(e).__name__+' '+str(e)[:160])
            finally: ctx.close()
    srv.shutdown(); C.shutdown()
main(); C.done(); raise SystemExit(C.exit_code())
