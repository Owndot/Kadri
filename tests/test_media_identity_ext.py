"""Closed Chromium build, genuine page hls.js, no credentials or external servers."""
import http.server
import os
from pathlib import Path
import socket
import threading
import time

import common as C
import h2c_ui as U
import test_h2c_hls_session_ext as H
from test_hls_reopen_ext import pick, menu

PAGE = b"""<!doctype html><body style="margin:0">
<video id=v playsinline style="width:100%;height:225px"></video><script src="/hls.js"></script>
<script>
const instances = new Map();
async function select(key) {
  if (window.current) current.detachMedia();
  if (!instances.has(key)) {
    const h = new Hls({enableWorker:false,maxBufferLength:6});
    instances.set(key,h);
    h.loadSource('/'+key+'/index.m3u8');
  }
  window.current=instances.get(key);
  current.attachMedia(v);
  await v.play();
}
</script>"""
TONE = """async function(){
  const ctx=new AudioContext(), stream=this.captureStream();
  try {
    const src=ctx.createMediaStreamSource(stream), fft=ctx.createAnalyser();
    fft.fftSize=4096; src.connect(fft); await ctx.resume();
    await new Promise(r=>setTimeout(r,500));
    const data=new Float32Array(fft.frequencyBinCount);
    fft.getFloatFrequencyData(data);
    const peak=Math.max(...data);
    return peak > -80 ? data.indexOf(peak)*ctx.sampleRate/fft.fftSize : 0;
  } finally { stream.getTracks().forEach(t=>t.stop()); await ctx.close(); }
}"""
RGB = """function(){
  const c=document.createElement('canvas'), g=c.getContext('2d');
  g.drawImage(this,0,0,8,8); return Array.from(g.getImageData(4,4,1,1).data).slice(0,3);
}"""


class Server(H.Srv):
    def handle(self):
        try:
            super().handle()
        except ConnectionResetError:
            pass  # Chromium discarded a keep-alive connection on element change.

    def do_GET(self):
        path = self.path.split('?')[0]
        if path.startswith('/view'):
            return self.send(200, PAGE, {'Content-Type': 'text/html'})
        if path == '/hls.js':
            return self.send(200, self.server.hls, {'Content-Type': 'text/javascript'})
        if path not in self.server.media:
            return self.send(404, b'', {})
        self.server.hits.append(path)
        body = self.server.media[path]
        mime = 'video/mp4' if path.endswith('.mp4') else (
            'video/mp2t' if path.endswith('.ts') else 'application/vnd.apple.mpegurl')
        headers = {'Content-Type': mime, 'Accept-Ranges': 'bytes'}
        if self.headers.get('Range'):
            lo, _, hi = self.headers['Range'][6:].partition('-')
            lo, hi = int(lo), min(int(hi or len(body)), len(body)-1)
            headers['Content-Range'] = f'bytes {lo}-{hi}/{len(body)}'
            return self.send(206, body[lo:hi+1], headers)
        self.send(200, body, headers)


def ready(pg):
    pg.wait_for_function('v.currentTime > .8 && v.readyState >= 3', timeout=15000)
    pg.wait_for_timeout(1000)


def tap(pg):
    if not C.real_tap(pg):
        raise RuntimeError('Tipp fehlt')
    elapsed, m = U.wait_play(pg, time.time()+12)
    if elapsed is None:
        raise RuntimeError('Wiedergabe fehlt')
    pg.wait_for_timeout(1250)
    return m


def close(pg):
    if not U.click(pg, 'Schließen'):
        raise RuntimeError('Schließen fehlt')
    pg.wait_for_timeout(700)


def identity(pg, srv, case):
    pg.goto(H.W + '/view')
    intents = []
    cdp = C._cdp(pg)
    cdp.send('Network.enable')

    def observe(event):
        url = event['request']['url']
        if url.startswith('intent:'):
            intents.append(url.split('#Intent')[0].replace('intent:', 'http:', 1))

    cdp.on('Network.requestWillBeSent', observe)
    pg.evaluate("select('a')")
    ready(pg)
    tap(pg)
    close(pg)
    start = len(srv.hits)
    if case in ('ABA', 'AB'):
        pg.evaluate("select('b')")
        ready(pg)
        C.check(case + ' Seite zeigt B', U.color(pg.evaluate('('+RGB+').call(v)')) == 'blau')
        if case == 'ABA':
            pg.evaluate("select('a')")
    elif case == 'renew':
        pg.evaluate('current.recoverMediaError()')
    else:
        pg.evaluate("""async () => {
          await (await fetch('/b/index.m3u8')).text();
          await (await fetch('/b/hi.m3u8')).text();
          await (await fetch('/b/hi00.ts')).arrayBuffer();
          history.pushState({},'', '/view/next?q=2#post');
        }""")
    ready(pg)
    key = 'b' if case == 'AB' else 'a'
    expected = 'blau' if key == 'b' else 'rot'
    path = '/' + key + '/index.m3u8'
    C.check(case + ' kein neuer A-Master der Seite', '/a/index.m3u8' not in srv.hits[start:])
    C.check(case + ' Seite vor Tipp', U.color(pg.evaluate('('+RGB+').call(v)')) == expected)
    start = len(srv.hits)
    m = tap(pg)
    C.check(case + ' eigene Wiedergabe', m['src'] == 'blob' and not m['obj'])
    U.click(pg, 'Mehr')
    pg.wait_for_timeout(400)
    quality = pick(pg, 'Qualität')
    C.check(case + ' Stufen', quality and {'180p', '360p'} <= menu(pg).keys())
    if quality:
        pick(pg, '180p')
    pg.wait_for_timeout(2200)
    frame = U.frame_now(pg) or {}
    hz = U._main_call(pg, TONE, await_promise=True)
    m = U.kadri(pg)['main']
    hits = srv.hits[start:]
    C.check(case + ' Bild und Stufe', U.color(frame.get('rgb')) == expected and m['w'] == 320)
    C.check(case + ' Frequenz und Ton', hz and abs(hz - (880 if key == 'b' else 440)) < 20 and
            not m['muted'] and m['vol'] > 0, hz)
    C.check(case + ' nur richtige Familie', path in hits and '/'+key+'/audio.m3u8' in hits and
            all(p.startswith('/'+key+'/') for p in hits))
    C.check(case + ' keine automatische Übergabe', not intents)
    if quality:
        U.click(pg, 'Mehr')
        pg.wait_for_timeout(400)
    clicked = pick(pg, 'In App öffnen')
    pg.wait_for_timeout(1800)
    C.check(case + ' exaktes App-Ziel', clicked and 1 <= len(intents) <= 2 and set(intents) == {H.W+path})


def lifecycle(pg, case):
    pg.goto(H.W + '/view')
    if case == 'opaque':
        pg.evaluate("""async () => {
            v.src=URL.createObjectURL(await (await fetch('/a/source.mp4')).blob());
            await v.play(); await (await fetch('/b/index.m3u8')).text();
        }""")
        ready(pg)
        m = tap(pg)
        U.click(pg, 'Mehr')
        pg.wait_for_timeout(450)
        C.check('Ungebundener Blob spiegelt ohne App-Ziel', m['obj'] and 'In App öffnen' not in menu(pg))
        return
    pg.evaluate("v.src='a/source.mp4'; v.play()")
    ready(pg)
    pg.evaluate("history.replaceState({}, '', '/view/path?q=1')")
    if case == 'muted':
        # The button is only offered on audible video. Mute on pointerdown,
        # before the click opens the player. Never unmute on the page.
        pg.evaluate("""window.addEventListener('pointerdown',()=>{
          v.muted=true; window.wasMuted=v.muted;
        },{once:true,capture:true})""")
    tap(pg)
    pg.wait_for_timeout(1800)
    pg.evaluate("history.pushState({}, '', '/view/other?q=2#x')")
    if case == 'muted':
        C.check('Stumm vor der Übernahme', pg.evaluate('window.wasMuted === true'))
    if case == 'manual':
        pg.evaluate('v.muted=false')
        pg.wait_for_timeout(200)
        pg.evaluate('v.muted=true')
    if case in ('manual', 'muted', 'unchanged'):
        close(pg)
        C.check(case + ' Ton und Adresse', pg.evaluate('v.muted') == (case != 'unchanged') and pg.url.endswith('/view/other?q=2#x'))
        return
    if case == 'removed':
        pg.evaluate('v.remove()')
    elif case == 'document':
        pg.goto(H.W + '/view/new')
        C.check('Dokumentwechsel', not U.kadri(pg).get('vp'))
        return
    elif case == 'element':
        pg.evaluate("v.replaceWith(document.createElement('video'))")
    else:
        pg.evaluate("v.src='/a/source.mp4?stufe=2'; v.load()")
    pg.wait_for_timeout(750)
    k = U.kadri(pg)
    notice = k.get('toast') or {}
    C.check(case + ' kontrolliert geschlossen', not k.get('vp') and notice.get('on') and
            ('entfernt' in notice.get('text', '') or 'geändert' in notice.get('text', '')))
    if case == 'exchange':
        C.check('Dateitausch weder alter Seek noch Stummschaltung', pg.evaluate('!v.muted && v.currentTime<1'))


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        return C.invalid('Loopback erforderlich')
    folder = Path(os.environ['KADRI_HLS_FIXTURES'])
    with http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server) as srv, C.sync_playwright() as pw:
        srv.hls = (Path(__file__).resolve().parents[1] / 'vendor/hls.min.js').read_bytes()
        srv.media = {'/'+str(p.relative_to(folder)): p.read_bytes() for p in folder.glob('[ab]/*')}
        srv.hits = []
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        ctx, _, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                            '--unsafely-treat-insecure-origin-as-secure='+H.W])
        try:
            for case in ('ABA', 'preload', 'renew', 'AB', 'opaque', 'removed', 'exchange', 'element',
                         'muted', 'manual', 'unchanged', 'document'):
                pg = ctx.new_page()
                try:
                    if case in ('ABA', 'preload', 'renew', 'AB'):
                        identity(pg, srv, case)
                    else:
                        lifecycle(pg, case)
                except Exception as err:
                    C.invalid(case, type(err).__name__)
                finally:
                    pg.close()
        finally:
            ctx.close()
            srv.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
