"""Gesamtaudit Android-Vorbereitung: gelieferter Testserver an privater Adresse, OHNE Sicherheitsausnahme im Browser (wie am Geraet)."""
import json, os, threading, time
from pathlib import Path
import common as C, h2c_ui as U, android_readiness as R, test_h2c_app_output_ext as A
BIND='192.168.50.10'; LOG=[]
class H(R.Handler):
    def do_GET(self): LOG.append((self.path,self.headers.get('Range'))); return super().do_GET()
def main():
    import fcntl,socket,struct   # zweite Adresse am Loopback des eigenen Netz-Namensraums
    fcntl.ioctl(socket.socket(socket.AF_INET,socket.SOCK_DGRAM),0x8916,struct.pack('16sH2s4s8s',b'lo:1',socket.AF_INET,b'\0\0',socket.inet_aton(BIND),b'\0'*8))
    res=R.preflight(Path(os.environ['GA_ANDRO'])); srv=R.Server(res,BIND,device='192.168.50.11'); srv.RequestHandlerClass=H; threading.Thread(target=srv.serve_forever,daemon=True).start(); url='http://'+srv.authority
    with C.sync_playwright() as pw:
        for c,btn in [x for x in (('A','a'),('H','ha'),('L','login'),('L-Kontrolle','b'),('U','hb'),('W','webm')) if os.environ['GA_ONLY'] in ('lan',x[0])]:
            ctx,sw,_=C.launch(pw,extra_args=['--no-proxy-server'])
            try:
                pg=ctx.pages[0]; ziel=[]; cdp=C._cdp(pg); cdp.send('Network.enable'); cdp.on('Network.requestWillBeSent',lambda e: ziel.append(e['request']['url'].split('#Intent')[0]) if e['request']['url'].startswith('intent:') else None)
                pg.goto(url); pg.click('#'+btn); pg.evaluate('scrollTo(0,0)'); pg.wait_for_timeout(3500); assert pg.evaluate('video.currentTime')>1; pg.wait_for_timeout(1300); C.real_tap(pg); U.wait_play(pg,time.time()+10); pg.wait_for_timeout(900)
                k=U.kadri(pg); m=k.get('main') or {}; f=U.frame_now(pg) or {}
                print('OBS',c,json.dumps(dict(sicher=pg.evaluate('isSecureContext'),offen=bool(k.get('vp')),art='Spiegel' if m.get('obj') else m.get('src'),farbe=U.color(f.get('rgb')),mt=f.get('mt'),seite=pg.evaluate('video.currentTime'),ton=m.get('ab'),ctl=(k.get('vp') or {}).get('c'))),flush=True)
                if c in('A','H','W'): C.check(c+': eigene Wiedergabe ohne Sicherheitsausnahme',m.get('src')=='blob' and (m.get('ab') or 0)>0)
                else:
                    n=len(LOG); U.click(pg,'Mehr'); pg.wait_for_timeout(500); q=A.app_item(pg)
                    if not q: C.invalid(c,'App-Eintrag fehlt'); continue
                    pg.mouse.click(*q); pg.wait_for_timeout(2500); k=U.kadri(pg); print('OBS',c,'App',json.dumps(dict(ziel=[z.replace(BIND,'<Testadresse>') for z in ziel],probe=[r for r in LOG[n:] if r[1]=='bytes=0-1'],hinweis=(k.get('toast') or {}).get('text')),ensure_ascii=False),flush=True)
                    probe=[r[0] for r in LOG[n:] if r[1]=='bytes=0-1']; soll={'L':[],'L-Kontrolle':['/b/source.mp4'],'U':['/b/index.m3u8']}[c]
                    C.check(c+': App-Ziel wie erwartet und Zielprobe tatsaechlich gelaufen',sorted({z.split(':8791')[1] for z in ziel})==soll and (c=='U' or len(probe)==1))
            except Exception as e: C.invalid(c,type(e).__name__+' '+str(e)[:160])
            finally: ctx.close()
    srv.shutdown(); C.shutdown()
main(); C.done(); raise SystemExit(C.exit_code())
