"""Gesamtaudit: laufender eigener Player, waehrend die Seite Umgebung oder Medium aendert. Produktbau, nur Loopback."""
import http.server, json, os, socket, threading, time
from pathlib import Path
import common as C, h2c_ui as U
P=8795; W='http://www.kadri-a.test:%d'%P
D=Path(os.environ['GA_LANG']); FILES={'/'+str(p.relative_to(D)):p.read_bytes() for p in D.glob('[ab]/*')}
HLSJS=Path(os.environ['GA_HLSJS']).read_bytes();
FILES.update({k.replace('index','gross'):v.replace(b'BANDWIDTH=200000',b'BANDWIDTH=9000000').replace(b'BANDWIDTH=450000',b'BANDWIDTH=20000000') for k,v in list(FILES.items()) if k.endswith('index.m3u8')})
LOG=[]; T0=time.monotonic()
PAGE=b'''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><body style="margin:0">
<div id=box><video id=v playsinline style="width:100%;height:225px"></video></div><script src="/hls.js"></script><script>
const v=document.getElementById('v'); window.v=v; const inst={};
window.sel=async(u,o={})=>{ if(window.cur){cur.detachMedia();window.cur=null;}
  if(u.endsWith('.m3u8')){ let h=inst[u]; if(!h||!o.keep){h=inst[u]=new Hls({enableWorker:false,maxBufferLength:10}); h.loadSource(u);} window.cur=h; h.attachMedia(v);} else {v.src=u;}
  await v.play().catch(()=>{}); };
</script>'''
class S(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a): pass
    def do_GET(self):
        p=self.path.split('?')[0]; d=self.headers.get('Sec-Fetch-Dest','')
        if p.startswith('/view'): b,ct=PAGE,'text/html'
        elif p=='/hls.js': b,ct=HLSJS,'application/javascript'
        elif p in FILES: b=FILES[p]; ct='video/mp4' if p.endswith('.mp4') else 'application/vnd.apple.mpegurl' if p.endswith('.m3u8') else 'video/mp2t'
        else: b,ct=b'','text/plain'
        rg=self.headers.get('Range'); st=200; h={}
        if rg and b:
            lo,_,hi=rg[6:].partition('-'); lo=int(lo); hi=min(int(hi) if hi else len(b)-1,len(b)-1)
            h['Content-Range']='bytes %d-%d/%d'%(lo,hi,len(b)); b=b[lo:hi+1]; st=206
        LOG.append((round(time.monotonic()-T0,2),d,p,rg))
        self.send_response(st if b else 404)
        for k,x in dict(h,**{'Content-Type':ct,'Content-Length':str(len(b)),'Cache-Control':'no-store','Accept-Ranges':'bytes'}).items(): self.send_header(k,x)
        self.end_headers()
        try: self.wfile.write(b)
        except OSError: pass
def st(pg,frame=True):
    k=U.kadri(pg); m=k.get('main') or {}; f=(U.frame_now(pg) or {}) if frame and k.get('vp') and m.get('rs',0)>=2 else {}
    o=pg.evaluate('()=>({m:v.muted,p:v.paused,t:+v.currentTime.toFixed(1),s:v.currentSrc.replace(/^.*test:\\d+/,"").slice(0,16)})')
    return dict(offen=bool(k.get('vp')),art='Spiegel' if m.get('obj') else m.get('src'),t=round(m.get('t') or 0,1),rs=m.get('rs'),laeuft=not m.get('paused',True),
        farbe=U.color(f.get('rgb')),mt=f.get('mt'),buf=m.get('buf'),toast=(k.get('toast') or {}).get('text','')[:70] if (k.get('toast') or {}).get('on') else '',seite=o)
def out(c,s,x): print('OBS %s | %s | %s'%(c,s,json.dumps(x,ensure_ascii=False)),flush=True)
def begin(pg,u,mute=False):
    pg.goto(W+'/view'); pg.evaluate('u=>sel(u)',u); pg.wait_for_function('v.currentTime>1&&v.readyState>=3',timeout=15000); pg.wait_for_timeout(1000)
def tap(pg,c):
    ok=C.real_tap(pg)
    if not ok: C.invalid(c,'Tipp')
    pg.wait_for_timeout(2500); return ok
def seek(pg,frac):
    U.show_ctl(pg); p=U.seek_plan(pg,frac,120.0); pg.mouse.click(p['x'],p['y']); return round(p['target'],1)
def advance(pg,secs=10,near=None):
    dt,m=U.wait_play(pg,time.time()+secs,near=near); return dt is not None
MP='/a/source.mp4'; HL='/a/index.m3u8'
def change(pg,c,u,js,warten=0):
    begin(pg,u)
    if not tap(pg,c): return
    a=st(pg); out(c,'vor',a)
    if a['art']!='blob' or a['farbe']!='rot': return C.invalid(c,'eigene Wiedergabe fehlt')
    if js: pg.evaluate(js)
    pg.wait_for_timeout(500)
    if warten:
        pg.wait_for_timeout(warten*1000); ok=advance(pg,3); b=st(pg,ok); out(c,'nach %d s ohne Bedienung'%warten,b)
        C.check(c+': eigene Wiedergabe laeuft nach %d s weiter'%warten,ok and b['offen'] and b['art']=='blob',b['t']); return
    t=seek(pg,.7); ok=advance(pg,10,near=t); b=st(pg,ok); out(c,'nach Sprung auf %s'%t,b)
    C.check(c+': Sprung in ungepufferten Bereich spielt',ok and b['farbe']=='rot',[t,b['t'],b['rs']])
URLC="()=>history.replaceState({},'','/view?seite=2')"
HASH="()=>history.replaceState({},'','/view#t=5')"
def weiter(pg,c):
    # Seite wechselt selbst zum naechsten Beitrag; Ton der Seite war an und wird von ihr nicht angefasst
    begin(pg,MP); vor=pg.evaluate('v.muted')
    if c!='naechster-ohne-kadri':
        if not tap(pg,c): return
        out(c,'vor',st(pg))
    pg.evaluate("()=>{v.src='/b/source.mp4';v.load();v.play().catch(()=>{});}"); pg.wait_for_timeout(2500)
    b=st(pg); out(c,'nach Wechsel',b)
    if b['offen']: U.click(pg,'Schließen'); pg.wait_for_timeout(1200); b=st(pg); out(c,'von Hand geschlossen',b)
    C.check(c+': Ton des naechsten Beitrags wie vor Kadri (an)',vor is False and b['seite']['m'] is False,b['seite'])
    C.check(c+': naechster Beitrag laeuft auf der Seite',not b['seite']['p'],b['seite'])
def appziel(pg,c,soll):
    import test_h2c_app_output_ext as A
    ziele=[]; cdp=C._cdp(pg); cdp.send('Network.enable')
    cdp.on('Network.requestWillBeSent',lambda e: ziele.append(e['request']['url'].split('#Intent')[0].replace('intent:','http:',1)) if e['request']['url'].startswith('intent:') else None)
    U.click(pg,'Mehr'); pg.wait_for_timeout(500); q=A.app_item(pg)
    if not q: return C.invalid(c,'App-Eintrag fehlt')
    pg.mouse.click(*q); pg.wait_for_timeout(2500); out(c,'App-Ziel',ziele)
    C.check(c+': App erhaelt das sichtbare Video ('+soll+')',bool(ziele) and set(ziele)=={W+soll},ziele)
def zu(pg,c,js):
    begin(pg,HL)
    if not tap(pg,c): return
    seek(pg,.5); advance(pg,8); a=st(pg); out(c,'vor',a)
    if js: pg.evaluate(js)
    pg.wait_for_timeout(1000); U.click(pg,'Schließen'); pg.wait_for_timeout(2500); b=st(pg); out(c,'nach Schliessen',b)
    C.check(c+': Seite uebernimmt Position, Ton und Wiedergabe',not b['offen'] and not b['seite']['m'] and not b['seite']['p'] and b['seite']['t']>55,b['seite'])
def wieder(pg,c,js,farbe='rot',app=False):
    begin(pg,HL)
    if not tap(pg,c): return
    a=st(pg); out(c,'1. Oeffnen',a); U.click(pg,'Schließen'); pg.wait_for_timeout(900)
    pg.evaluate(js); pg.wait_for_timeout(500); pg.evaluate('()=>{v.muted=false;return v.play()}'); pg.wait_for_function('v.currentTime>1&&v.readyState>=3',timeout=15000); pg.wait_for_timeout(1200)
    n=len(LOG)
    if not tap(pg,c): return
    pg.wait_for_timeout(1500); b=st(pg); req=[x[2] for x in LOG[n:] if x[2].endswith('.m3u8')]; out(c,'2. Oeffnen',dict(b,listen=req[:4]))
    C.check(c+': wieder eigene Wiedergabe desselben Videos',b['art']=='blob' and b['farbe']==farbe,[b['art'],b['farbe']])
    if app: appziel(pg,c,HL)
VOR="async()=>{await (await fetch('/b/index.m3u8')).text();history.replaceState({},'','/view?seite=2')}"
ZUR="async()=>{await sel('/b/index.m3u8');await new Promise(r=>setTimeout(r,2500));await sel('/a/index.m3u8',{keep:1});}"
VNU="async()=>{await (await fetch('/b/index.m3u8')).text()}"
def erst(pg,c,app=True):   # Adresse aendert sich vor dem ersten Oeffnen
    begin(pg,HL); pg.evaluate(URLC); pg.wait_for_timeout(1200)
    if not tap(pg,c): return
    a=st(pg); out(c,'offen',a); C.check(c+': eigene Wiedergabe desselben Videos',a['art']=='blob' and a['farbe']=='rot',[a['art'],a['farbe']]); appziel(pg,c,HL)
def tausch(pg,c):   # Seite tauscht nur die Datei desselben Videos (gleicher Inhalt, Stelle bleibt)
    begin(pg,MP)
    if not tap(pg,c): return
    pg.wait_for_timeout(3000); a=st(pg); pg.evaluate("()=>{const t=v.currentTime;v.src='/a/source.mp4?stufe=2';v.currentTime=t}"); pg.wait_for_timeout(3000); b=st(pg); out(c,'vor/nach',[a,b])
    C.check(c+': Wiedergabe geht an der Kadri-Stelle mit Ton weiter',(b['offen'] and b['t']>a['t']) or (not b['offen'] and b['seite']['t']>a['t'] and not b['seite']['m']),b)
CASES={
 'datei-tausch':tausch,
 'url-erst':erst,
 'nur-vorgeladen':lambda p,c:wieder(p,c,VNU,app=True),'recover-app':lambda p,c:wieder(p,c,'()=>cur.recoverMediaError()',app=True),
 'zurueck-app':lambda p,c:wieder(p,c,ZUR,app=True),'url-wieder':lambda p,c:wieder(p,c,URLC,app=True),'url-wieder-vorgeladen':lambda p,c:wieder(p,c,VOR,app=True),
 'url-gross':lambda p,c:change(p,c,'/a/gross.m3u8',URLC),'kontrolle-gross':lambda p,c:change(p,c,'/a/gross.m3u8',None),'entfernt-gross':lambda p,c:change(p,c,'/a/gross.m3u8','()=>v.remove()'),
 'zu-kontrolle':lambda p,c:zu(p,c,None),'zu-url':lambda p,c:zu(p,c,URLC),
 'kontrolle-mp4':lambda p,c:change(p,c,MP,None),'kontrolle-hls':lambda p,c:change(p,c,HL,None),
 'url-mp4':lambda p,c:change(p,c,MP,URLC),'url-hls':lambda p,c:change(p,c,HL,URLC),'hash-mp4':lambda p,c:change(p,c,MP,HASH),
 'url-mp4-warten':lambda p,c:change(p,c,MP,URLC,45),'url-hls-warten':lambda p,c:change(p,c,HL,URLC,50),
 'entfernt-mp4':lambda p,c:change(p,c,MP,'()=>v.remove()'),'entfernt-hls':lambda p,c:change(p,c,HL,'()=>v.remove()'),
 'umgehaengt-mp4':lambda p,c:change(p,c,MP,"()=>{const d=document.createElement('div');document.body.append(d);d.append(v);}"),
 'naechster':weiter,'naechster-ohne-kadri':weiter,
 'recover-hls':lambda p,c:wieder(p,c,'()=>{cur.recoverMediaError();}'),
 'zurueck-hls':lambda p,c:wieder(p,c,"async()=>{await sel('/b/index.m3u8');await new Promise(r=>setTimeout(r,2500));await sel('/a/index.m3u8',{keep:1});}"),
 'neu-geladen-hls':lambda p,c:wieder(p,c,"()=>sel('/a/index.m3u8')"),
}
def main():
    if {n for _,n in socket.if_nameindex()}!={'lo'}: return C.invalid('Loopback')
    http.server.ThreadingHTTPServer.handle_error=lambda *a:None
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',P),S); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
    with C.sync_playwright() as pw:
        for c in os.environ['GA_ONLY'].split(','):
            ctx,_,_=C.launch(pw,extra_args=['--host-resolver-rules=MAP * 127.0.0.1','--no-proxy-server','--unsafely-treat-insecure-origin-as-secure='+W])
            try: CASES[c](ctx.pages[0],c)
            except Exception as e: C.invalid(c,type(e).__name__+' '+str(e)[:160])
            finally: ctx.close()
    srv.shutdown(); C.shutdown()
main(); C.done(); raise SystemExit(C.exit_code())
