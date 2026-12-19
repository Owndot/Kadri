# Positionsübernahme am kontrollierten MP4-Start. Das frühere WebM
# benötigt einen nativen Netzstart. Für den unabhängigen Metadatenwechsel
# im Test eine neue lokale Blob-URL verwenden, nie die MSE-URL verändern.
import time
from common import *
with sync_playwright() as p:
    ctx,sw,_=launch(p)
    pg=ctx.new_page();errors=[];pg.on('pageerror',lambda e:errors.append(str(e)))
    pg.goto(B)
    pg.set_content('<video id="v" src="h2c/avc_fs.mp4" autoplay muted playsinline loop style="width:100%"></video>')
    pg.wait_for_function('document.getElementById("v").readyState>=2 && document.getElementById("v").duration>4 && document.getElementById("v").currentTime>0.8')
    pg.evaluate("()=>{document.getElementById('v').muted=false;}")
    pg.wait_for_selector('[data-kadri-test]',state='attached')
    pg.wait_for_function('() => !!%s.querySelector("button[aria-label=\\"Im Videoplayer öffnen\\"]")'%R)
    opening=pg.evaluate('''()=>{const v=document.getElementById("v");v.pause();v.muted=false;
      const t=Math.min(10,v.duration/2);v.currentTime=t;return t;}''')
    pg.wait_for_function('()=>!document.getElementById("v").seeking')
    pg.wait_for_selector('[data-kadri-test]',state='attached')
    pg.wait_for_function('() => !!%s.querySelector("button[aria-label=\\"Im Videoplayer öffnen\\"]")'%R)
    pg.evaluate('() => %s.querySelector("button[aria-label=\\"Im Videoplayer öffnen\\"]").click()'%R)
    pg.wait_for_function('()=>{const v=%s.querySelector(".vv");return v&&v.readyState>=2&&v.currentTime>1;}'%R)
    actual=pg.evaluate('()=>%s.querySelector(".vv").currentTime'%R)
    check('intentional opening keeps playback position',abs(actual-opening)<1.5,[opening,actual])
    # Engere Gegenprobe unabhängig vom nachfolgenden Quelltausch. Sie
    # unterscheidet einen erneut angewandten Öffnungssprung (10 s) von 2 s.
    pg.evaluate('() => { const v=%s.querySelector(".vv"); v.pause(); v.currentTime=2; }' % R)
    pg.wait_for_function('()=>!%s.querySelector(".vv").seeking' % R)
    repeat = pg.evaluate('''() => {
      const v=%s.querySelector(".vv");
      const before=v.currentTime;
      v.dispatchEvent(new Event("loadedmetadata"));
      return [before,v.currentTime,v.currentSrc.startsWith("blob:")];
    }''' % R)
    check('Repeated metadata does not repeat opening seek (synthetic event)',
          repeat[2] and all(abs(t-2)<0.5 for t in repeat[:2]), repeat)
    pg.evaluate("async () => { window.second = URL.createObjectURL(await (await fetch('clip.webm')).blob()); }")
    result=pg.evaluate('''()=>new Promise(resolve=>{
      const v=%s.querySelector(".vv");v.pause();
      v.addEventListener("loadedmetadata",()=>resolve({time:v.currentTime,changed:v.currentSrc===window.second}),{once:true});
      v.srcObject=null; v.preload='auto'; v.src=window.second; v.load();
      setTimeout(()=>resolve({changed:false,rs:v.readyState,connected:v.isConnected,err:v.error?.code}),8000);
    })'''%R)
    if result.get('connected') is False:
        invalid('Independent metadata: controller detached the element before loadedmetadata')
        invalid('Playback of the injected second source: element detached')
    else:
        check('new source does not inherit opening position',result['changed'] and result['time']<1,result)
        pg.wait_for_function('()=>%s.querySelector(".vv").readyState>=2'%R)
        check('new source remains playable without page errors',not errors,errors)
    ctx.close()
shutdown()
done()
