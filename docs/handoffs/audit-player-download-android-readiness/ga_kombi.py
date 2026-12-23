"""Gesamtaudit: Wechsel bei ausstehender Antwort, erneutes Oeffnen, Position/Liste/Ton und tatsaechliches Ziel. Produktbau, Helper, Loopback."""
import hashlib, http.server, json, os, re, socket, threading, time
from pathlib import Path
import common as C, h2c_ui as U, test_h2c_app_output_ext as A, test_mp4_origin_ext as M
P=8791; W='http://www.kadri-a.test:%d'%P; WB='http://www.kadri-b.test:%d'%P
D=Path(os.environ['GA_LANG']); F={'/'+str(p.relative_to(D)):p.read_bytes() for p in D.glob('[ab]/*')}
HJS=Path(os.environ['GA_HLSJS']).read_bytes(); LOG=[]; HOLD={}; T0=time.monotonic(); REL=threading.Event()
SHA={k:hashlib.sha256(F['/%s/source.mp4'%k]).hexdigest() for k in 'ab'}
PAGE=b'''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Beitrag</title><body style="margin:0">
<video id=v playsinline style="width:100%;height:225px"></video><script src="/hls.js"></script><script>
const v=document.getElementById('v');window.v=v;let cur=null;
window.sel=async u=>{if(cur){cur.destroy();cur=null;} v.muted=false; if(u.includes('.m3u8')){cur=new Hls({enableWorker:false});cur.loadSource(u);cur.attachMedia(v);}else v.src=u; await v.play().catch(()=>{});};
</script>'''
class S(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a): pass
    def do_GET(self):
        p=self.path.split('?')[0]; d=self.headers.get('Sec-Fetch-Dest'); rg=self.headers.get('Range'); ck='sitz=' in self.headers.get('Cookie','')
        wer='helper' if d is None else 'seite' if d in('video','audio','document','script') else 'skript'
        LOG.append(dict(t=round(time.monotonic()-T0,2),wer=wer,host=self.headers.get('Host','')[4:11],p=self.path,rg=rg,ck=ck,auth=bool(self.headers.get('Authorization')),ref=bool(self.headers.get('Referer'))))
        m=re.fullmatch(r'/m/([ab])',p); ct='application/octet-stream'
        if p=='/view': b,ct=PAGE,'text/html'
        elif p=='/hls.js': b,ct=HJS,'application/javascript'
        elif m: b=F['/%s/source.mp4'%m[1]]
        elif p in F: b=F[p]; ct='video/mp4' if p.endswith('.mp4') else 'application/vnd.apple.mpegurl' if p.endswith('.m3u8') else 'video/mp2t'
        else: b,ct=b'','text/plain'
        for key,ev in list(HOLD.items()):
            if wer=='skript' and p==key[0] and (key[1] is None or key[1]==rg): HOLD.pop(key); LOG[-1]['gehalten']=True; ev[0].set(); ev[1].wait(12)
        st=200; h={}
        if rg and b:
            lo,_,hi=rg[6:].partition('-'); lo=int(lo); hi=min(int(hi) if hi else len(b)-1,len(b)-1); h['Content-Range']='bytes %d-%d/%d'%(lo,hi,len(b)); b=b[lo:hi+1]; st=206
        self.send_response(st if b else 404)
        o=self.headers.get('Origin')
        if o: h['Access-Control-Allow-Origin']=o; h['Access-Control-Expose-Headers']='Content-Range, Content-Length'
        for k,x in dict(h,**{'Content-Type':ct,'Content-Length':str(len(b)),'Cache-Control':'no-store','Accept-Ranges':'bytes'}).items(): self.send_header(k,x)
        self.end_headers()
        try: self.wfile.write(b)
        except OSError: pass
MPA,MPB='/m/a?id=1&id=2&s=x%2Fy','/m/b?id=9&id=8&s=z%2Fq'
def seh(pg):
    k=U.kadri(pg); m=k.get('main') or {}; f=(U.frame_now(pg) or {}) if m.get('rs',0)>=2 else {}
    return dict(offen=bool(k.get('vp')),art='Spiegel' if m.get('obj') else m.get('src'),farbe=U.color(f.get('rgb')),mt=f.get('mt'),t=round(m.get('t') or 0,2),ab=m.get('ab'),stumm=m.get('muted'),seite=pg.evaluate('+v.currentTime.toFixed(2)'),toast=(k.get('toast') or {}).get('text','')[:80] if (k.get('toast') or {}).get('on') else '')
def out(c,s,x): print('OBS %s | %s | %s'%(c,s,json.dumps(x,ensure_ascii=False)),flush=True)
def laeuft(pg,farbe):
    pg.wait_for_function('v.currentTime>1&&v.readyState>=3',timeout=15000); pg.evaluate('v.muted=false'); pg.wait_for_timeout(1300)
def helperlog(): return [r for r in LOG if r['wer']=='helper']
def lade(pg,c,helper,key,url):
    """Download ueber das echte Menue; Datei bytegenau vergleichen."""
    U.click(pg,'Herunterladen (z. B. mit YTDLnis)'); q=None
    for _ in range(24):
        pg.wait_for_timeout(250); items,q=M.menu(pg)
        if q: break
    out(c,'Menue',items[:6])
    if not q: return C.check(c+': Helper-Angebot vorhanden',False,items[:6])
    n=len(helperlog()); C.check(c+': vor der Wahl kein Helper-Auftrag',n==0,n); pg.mouse.click(*q)
    d=Path(helper.state)/'downloads'
    for _ in range(80):
        pg.wait_for_timeout(200)
        if helper.cmd('dl-files')!='FILES': break
    fs=list(d.iterdir()) if d.exists() else []; got=[hashlib.sha256(x.read_bytes()).hexdigest() for x in fs]; h=helperlog()
    out(c,'Helper',dict(dateien=len(fs),abrufe=[(r['p'],r['ck'],r['auth'],r['ref']) for r in h]))
    C.check(c+': genau eine Datei, bytegleich mit dem sichtbaren Video',got==[SHA[key]],['falsches Video' if got==[SHA['ab'.replace(key,'')]] else len(got)])
    C.check(c+': ein Auftrag, unveraenderte Adresse, ohne Anmeldedaten',[(r['p'],r['ck'],r['auth'],r['ref']) for r in h]==[(url,False,False,False)])
def halten(p,rg): ev=(threading.Event(),threading.Event()); HOLD[(p,rg)]=ev; return ev
def zweites(pg,c,farbe):
    if not C.real_tap(pg): C.invalid(c,'2. Tipp'); return False
    vor=pg.evaluate('v.currentTime'); dt,_=U.wait_play(pg,time.time()+12); a=seh(pg); pg.wait_for_timeout(2500); b=seh(pg); out(c,'neu geoeffnet',[a,b])
    C.check(c+': neues Video mit Bild und Zeit',dt is not None and b['art']=='blob' and b['farbe']==farbe and abs((a['mt'] or 0)-a['seite'])<3.5,[a['mt'],a['seite']])
    C.check(c+': Ton laeuft',(b['ab'] or 0)>(a['ab'] or 0) and not b['stumm'],[a['ab'],b['ab'],b['stumm']]); return True
def app(pg,c,ziel,url,sw):
    U.click(pg,'Mehr'); pg.wait_for_timeout(500); q=A.app_item(pg)
    if not q: return C.invalid(c,'App-Eintrag')
    C.check(c+': vor der Wahl kein Intent und keine App-Aufloesung',not ziel and sw.evaluate('self.orders')==0,[ziel,sw.evaluate('self.orders')])
    pg.mouse.click(*q); pg.wait_for_timeout(2500); out(c,'App-Ziel',ziel); C.check(c+': App-Ziel ist das sichtbare Video',bool(ziel) and set(ziel)=={W+url},ziel)
def fall(pg,c,helper,sw,ziel):
    if c=='mp4-dann-hls':      # A: endungslose MP4, erste kontrollierte Antwort haengt. Wechsel auf HLS B
        pg.evaluate('u=>sel(u)',MPA); laeuft(pg,'rot'); ev=halten('/m/a','bytes=0-65535'); ok=C.real_tap(pg)
        if not ok or not ev[0].wait(8): return C.invalid(c,'keine ausstehende Antwort')
        pg.wait_for_timeout(600); pg.evaluate("sel('/b/index.m3u8')"); pg.wait_for_timeout(1200); out(c,'nach Wechsel',seh(pg)); laeuft(pg,'blau')
        n=len(LOG)
        if not U.kadri(pg).get('vp'): pass
        else: U.click(pg,'Schließen'); pg.wait_for_timeout(700)
        threading.Timer(2.0,ev[1].set).start()
        if not zweites(pg,c,'blau'): return
        own=[r['p'] for r in LOG[n:] if r['wer']=='skript' and r['p'].startswith(('/m/','/a/'))]; C.check(c+': kein Abruf des alten Videos nach dem Wechsel',not own,own[:4])
        C.check(c+': kein Helper-Auftrag',not helperlog()); app(pg,c,ziel,'/b/index.m3u8',sw)
    elif c=='hls-dann-mp4':    # A: HLS, Hauptliste des eigenen Players haengt. Wechsel auf endungslose MP4 B, Download
        pg.evaluate("sel('/a/index.m3u8')"); laeuft(pg,'rot'); ev=halten('/a/index.m3u8',None); ok=C.real_tap(pg)
        if not ok or not ev[0].wait(8): return C.invalid(c,'keine ausstehende Antwort')
        pg.wait_for_timeout(600); pg.evaluate('u=>sel(u)',MPB); pg.wait_for_timeout(1200); out(c,'nach Wechsel',seh(pg)); laeuft(pg,'blau')
        if U.kadri(pg).get('vp'): U.click(pg,'Schließen'); pg.wait_for_timeout(700)
        n=len(LOG); threading.Timer(2.0,ev[1].set).start()
        if not zweites(pg,c,'blau'): return
        own=[r['p'] for r in LOG[n:] if r['wer']=='skript' and r['p'].startswith('/a/')]; C.check(c+': kein Abruf des alten Videos nach dem Wechsel',not own,own[:4])
        lade(pg,c,helper,'b',MPB)
    elif c=='menue-wechsel':   # offenes Downloadmenue, Seite wechselt, Tipp auf die alte Stelle
        pg.evaluate('u=>sel(u)',MPA); laeuft(pg,'rot'); C.real_tap(pg); U.wait_play(pg,time.time()+10); U.click(pg,'Herunterladen (z. B. mit YTDLnis)'); q=None
        for _ in range(24):
            pg.wait_for_timeout(250); it,q=M.menu(pg)
            if q: break
        if not q: return C.invalid(c,'kein Angebot fuer A: %s'%it)
        pg.evaluate('u=>{sel(u)}',MPB); pg.mouse.click(*q); pg.wait_for_timeout(1500); out(c,'nach Wechsel+Tipp',seh(pg)); C.check(c+': alter Eintrag loest nichts aus',not helperlog() and helper.cmd('dl-files')=='FILES',helperlog()); laeuft(pg,'blau')
        if U.kadri(pg).get('vp'): U.click(pg,'Schließen'); pg.wait_for_timeout(700)
        if zweites(pg,c,'blau'): lade(pg,c,helper,'b',MPB)
    elif c=='spaet':           # Quelle kommt erst nach 3 s, angemeldete Seite, zweiter Dateikandidat nur geladen
        pg.wait_for_timeout(3000); pg.evaluate("fetch('/m/b?id=9&id=8&s=z%2Fq').then(r=>r.arrayBuffer())"); pg.evaluate('u=>sel(u)',MPA); laeuft(pg,'rot')
        if zweites(pg,c,'rot'): lade(pg,c,helper,'a',MPA)
    elif c in('url-menue','url-app','url-neu'):  # Seite aendert nur ihre Adresse, dann Download/App/erneutes Oeffnen
        U_='history.replaceState({},"","/view?seite=2")'
        pg.evaluate('u=>sel(u)',MPA if c!='url-app' else '/a/index.m3u8'); laeuft(pg,'rot'); C.real_tap(pg); U.wait_play(pg,time.time()+10); pg.evaluate(U_); pg.wait_for_timeout(700)
        if c=='url-neu': U.click(pg,'Schließen'); pg.wait_for_timeout(700); pg.evaluate('v.muted=false;v.play()'); pg.wait_for_timeout(1300); zweites(pg,c,'rot') and lade(pg,c,helper,'a',MPA)
        elif c=='url-menue': lade(pg,c,helper,'a',MPA)
        else: app(pg,c,ziel,'/a/index.m3u8',sw)
    elif c=='blob-datei':      # Seite spielt die MP4 selbst als Blob: keine interne Adresse an Helper oder App
        pg.evaluate("async()=>{const b=await(await fetch('/b/source.mp4')).blob();await sel(URL.createObjectURL(b));}"); laeuft(pg,'blau'); C.real_tap(pg); U.wait_play(pg,time.time()+12); out(c,'offen',seh(pg))
        U.click(pg,'Herunterladen (z. B. mit YTDLnis)'); pg.wait_for_timeout(2500); it,q=M.menu(pg); out(c,'Menue',it[:6])
        if q: pg.mouse.click(*q); pg.wait_for_timeout(4000)
        C.check(c+': nie eine blob-Adresse an Helper oder App',not any('blob' in r['p'] for r in helperlog()) and not any('blob' in z for z in ziel),[helperlog(),ziel])
def main():
    if {n for _,n in socket.if_nameindex()}!={'lo'}: return C.invalid('Loopback')
    http.server.ThreadingHTTPServer.handle_error=lambda *a:None
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',P),S); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
    with C.sync_playwright() as pw:
        for c in os.environ['GA_ONLY'].split(','):
            helper=C.ChannelHelper(); LOG.clear(); HOLD.clear(); ziel=[]
            helper.cmd('downloads %d'%P)
            ctx,sw,_=C.launch(pw,extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1','--no-proxy-server','--unsafely-treat-insecure-origin-as-secure='+W])
            try:
                if not C.pair_helper(ctx,sw.url.split('/')[2],helper): return C.invalid(c,'Kopplung')
                sw=ctx.service_workers[0]; sw.evaluate("()=>{self.orders=0;chrome.runtime.onConnect.addListener(p=>p.onMessage.addListener(m=>{if(m.t==='req'&&m.purpose==='player-resolve')self.orders++;}));}")
                ctx.add_cookies([dict(url=W,name='sitz',value='1')]); pg=ctx.pages[0]; cdp=C._cdp(pg); cdp.send('Network.enable')
                cdp.on('Network.requestWillBeSent',lambda e: ziel.append(e['request']['url'].split('#Intent')[0].replace('intent:','http:',1)) if e['request']['url'].startswith('intent:') else None)
                pg.goto(W+'/view'); fall(pg,c,helper,sw,ziel)
                s=sw.evaluate('async()=>JSON.stringify([await chrome.storage.local.get(null),await chrome.storage.session.get(null)])'); C.check(c+': Speicher ohne Medienadresse',not re.search(r'/m/[ab]|index\.m3u8|x%2Fy|z%2Fq',s))
                C.check(c+': Seite war angemeldet (Kontrolle)',any(r['wer']=='seite' and r['ck'] for r in LOG))
            except Exception as e: C.invalid(c,type(e).__name__+' '+str(e)[:200])
            finally: ctx.close(); helper.stop()
    srv.shutdown(); C.shutdown()
main(); C.done(); raise SystemExit(C.exit_code())
