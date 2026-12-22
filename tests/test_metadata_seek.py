# Offene Testoberfläche, künstlicher Eingriff ausschließlich in das eigene MSE-Element.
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
    repeat = pg.evaluate('''async () => {
      const v=%s.querySelector(".vv");
      const before=v.currentTime;
      v.dispatchEvent(new Event("loadedmetadata"));
      await new Promise(resolve => setTimeout(resolve,250));
      v.dispatchEvent(new Event("loadedmetadata"));
      return [before,v.currentTime,v.currentSrc.startsWith("blob:"),v.paused];
    }''' % R)
    check('Repeated metadata does not repeat opening seek (synthetic event)',
          repeat[2] and repeat[3] and all(abs(t-2)<0.5 for t in repeat[:2]), repeat)
    pg.evaluate("async () => { window.second = URL.createObjectURL(await (await fetch('clip.webm')).blob()); }")
    # Keep one reference throughout. Record an observed wrong seek even if
    # the controller subsequently detaches the injected element.
    result = pg.evaluate('''() => new Promise(resolve => {
      const v = %s.querySelector(".vv");
      const samples = [];
      const current = () => v.currentSrc === window.second;
      const record = () => { if (current()) samples.push(v.currentTime); };
      v.pause();
      v.addEventListener("loadedmetadata", record);
      v.addEventListener("seeking", record);
      v.srcObject = null; v.preload = "auto"; v.src = window.second; v.load();
      const until = performance.now() + 8000;
      const watch = setInterval(() => {
        if (v.isConnected && (!current() || v.readyState < 2) && !v.error && performance.now() < until) return;
        clearInterval(watch);
        record();
        resolve({samples, connected:v.isConnected, changed:current(), ready:v.readyState, error:!!v.error});
      }, 50);
    })''' % R)
    if result['samples']:
        check('new source does not inherit opening position', max(result['samples']) < 1, result)
    else:
        invalid('No metadata observed on the injected second source', result)
    if result['connected'] and result['changed']:
        check('new source remains playable without page errors',
              result['ready'] >= 2 and not result['error'] and not errors, result)
    else:
        invalid('Playback of the injected second source: detached or replaced', result)
    ctx.close()
shutdown()
done()
