"""Seitenplayer, die Kadri nicht direkt beobachten kann: eindeutige Streams spielen selbst, mehrdeutige spiegeln nur.
Echtes hls.js, geschlossener Chromium-Bau, nur Loopback. Aufruf eines Teils: BINDING_ONLY=fall,fall"""
import http.server
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import threading

import common as C
import h2c_ui as U
from test_media_identity_ext import H, RGB, Server as Base, close, menu, pick, ready, tap

VIDEO = '<video id=v playsinline style="width:100%;height:225px"></video>'
START = """
window.start = (key, list) => {
  const h = window.current = new PLAYER({enableWorker:false, maxBufferLength:8});
  h.loadSource(list || '/'+key+'/index.m3u8'); h.attachMedia(window.v);
  return window.v.play();
};
window.preload = async (key) => {
  for (const f of ['index.m3u8','hi.m3u8']) await (await fetch('/'+key+'/'+f)).text();
  await (await fetch('/'+key+'/hi00.ts')).arrayBuffer();
};
window.wait = (ms) => new Promise(r => setTimeout(r, ms));
"""
SHADOW = """<x-player></x-player><script>
const r = document.querySelector('x-player').attachShadow({mode:'open'});
r.innerHTML = '%s'; window.v = r.querySelector('video');
</script>""" % VIDEO
HEAD = '<!doctype html><body style="margin:0">'
PAGES = {
    'global': HEAD + VIDEO + '<script src="/hls.js"></script><script>' + START.replace('PLAYER', 'Hls') + '</script>',
    'bundled': HEAD + VIDEO + '<script src="/bundled.js"></script>',
    'module': HEAD + VIDEO + '<script type=module src="/bundled.js"></script>',
    'instant': HEAD + VIDEO + '<script src="/instant.js"></script>',
    'shadow': HEAD + SHADOW + '<script src="/hls.js"></script><script>' + START.replace('PLAYER', 'Hls') + '</script>',
    'shadow-bundled': HEAD + SHADOW + '<script src="/bundled.js"></script>',
}
# fall: (seite, ablauf, liste) – immer A (rot), eigene Wiedergabe und App-Ziel A
CLEAR = {
    'global': ('global', "start('a')", '/a/index.m3u8'),
    'gebündelt': ('bundled', "start('a')", '/a/index.m3u8'),
    'ES-Modul': ('module', "start('a')", '/a/index.m3u8'),
    'sofort gestartet': ('instant', None, '/a/index.m3u8'),
    'Shadow DOM': ('shadow', "start('a')", '/a/index.m3u8'),
    'Shadow DOM gebündelt': ('shadow-bundled', "start('a')", '/a/index.m3u8'),
    'über 512 Segmente': ('global', "start('a','/long.m3u8').then(()=>{v.currentTime=600})", '/long.m3u8'),
    'lange signierte Adressen': ('bundled', "start('a','/signed.m3u8').then(()=>{v.currentTime=600})", '/signed.m3u8'),
}
# fall: (seite, ablauf, sichtbare Farbe) – nie ein App-Ziel, nur Spiegel
UNCLEAR = {
    'B vorgeladen': ('bundled', "start('a').then(()=>preload('b'))", 'rot'),
    'A dann B': ('bundled', "(async()=>{await start('a');await wait(1500);current.detachMedia();await start('b')})()", 'blau'),
    'zweiter Player offen': ('bundled', """(async()=>{
        // Die sichtbare Quelle liefert keine lesbare Liste. Ein verborgener Player lädt B vollständig.
        const other = document.createElement('video'); other.muted = true;
        const shown = window.v; window.v = other; await start('b'); window.v = shown;
        const ms = new MediaSource(); shown.src = URL.createObjectURL(ms);
        await new Promise(r => ms.addEventListener('sourceopen', r, {once:true}));
        const sb = ms.addSourceBuffer('video/webm; codecs="vp8"');
        sb.appendBuffer(await (await fetch('/plain.webm')).arrayBuffer());
        await new Promise(r => sb.addEventListener('updateend', r, {once:true})); ms.duration = 36; await shown.play();
      })()""", None),
    'andere Länge': ('bundled', """(async()=>{
        await preload('b');
        const ms = new MediaSource(); v.src = URL.createObjectURL(ms);
        await new Promise(r => ms.addEventListener('sourceopen', r, {once:true}));
        const sb = ms.addSourceBuffer('video/webm; codecs="vp8"');
        sb.appendBuffer(await (await fetch('/plain.webm')).arrayBuffer());
        await new Promise(r => sb.addEventListener('updateend', r, {once:true})); ms.endOfStream(); await v.play();
      })()""", None),
    'Blob-Datei': ('bundled', "(async()=>{v.src=URL.createObjectURL(await(await fetch('/a/source.mp4')).blob());await v.play();await preload('b')})()", 'rot'),
    'MPD gelesen': ('bundled', "(async()=>{await (await fetch('/other.mpd')).text();await start('a')})()", 'rot'),
}
MPD = b"""<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT36S" minBufferTime="PT2S" profiles="urn:mpeg:dash:profile:isoff-on-demand:2011"><Period><AdaptationSet mimeType="video/mp4"><Representation id="1" bandwidth="100000" codecs="avc1.42c00d" width="320" height="180"><BaseURL>x.mp4</BaseURL><SegmentBase indexRange="0-100"/></Representation></AdaptationSet></Period></MPD>"""


class Server(Base):
    def do_GET(self):
        path = self.path.split('?')[0]
        if path.startswith('/page/'):
            return self.send(200, PAGES[path[6:]].encode(), {'Content-Type': 'text/html; charset=utf-8'})
        if path in self.server.extra:
            body, mime = self.server.extra[path]
            return self.send(200, body, {'Content-Type': mime})
        super().do_GET()


def long_film(folder):
    """620 Sekunden Rot in 1-s-Segmenten, einmal kurz und einmal mit langen Adressparametern."""
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:s=160x90:r=4:d=620', '-f', 'lavfi',
                    '-i', 'sine=f=440:d=620', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '4', '-sc_threshold', '0',
                    '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '32k', '-f', 'hls', '-hls_time', '1', '-hls_playlist_type',
                    'vod', '-hls_segment_filename', folder + '/l%03d.ts', folder + '/long.m3u8'], check=True)
    out = {'/' + p.name: (p.read_bytes(), 'video/mp2t') for p in Path(folder).glob('*.ts')}
    text = Path(folder, 'long.m3u8').read_bytes()
    query = b'?Expires=1893456000&Policy=' + b'P' * 180 + b'&Signature=' + b'S' * 170 + b'&Key-Pair-Id=K0123456789'
    kind = 'application/vnd.apple.mpegurl'
    out['/long.m3u8'] = text, kind
    out['/signed.m3u8'] = re.sub(rb'(l\d+\.ts)', lambda m: m[1] + query, text), kind
    return out, text.count(b'#EXTINF')


def run(pg, case, page, script, target, color):
    intents = []
    cdp = C._cdp(pg)
    cdp.send('Network.enable')
    cdp.on('Network.requestWillBeSent', lambda e: intents.append(e['request']['url'].split('#Intent')[0].replace(
        'intent:', 'http:', 1)) if e['request']['url'].startswith('intent:') else None)
    pg.goto(H.W + '/page/' + page)
    if script:
        pg.evaluate(script)
    pg.evaluate("window.v = window.v || document.getElementById('v')")
    ready(pg)
    if color and U.color(pg.evaluate('(' + RGB + ').call(v)')) != color:
        return C.invalid(case, 'Seite zeigt nicht ' + color)
    m = tap(pg)
    frame = U.color((U.frame_now(pg) or {}).get('rgb'))
    U.click(pg, 'Mehr')
    pg.wait_for_timeout(450)
    if target:
        C.check(case + ': eigene Wiedergabe von A', m['src'] == 'blob' and not m['obj'] and frame == 'rot', [m['src'], frame])
        clicked = pick(pg, 'In App öffnen')
        pg.wait_for_timeout(1800)
        C.check(case + ': App-Ziel A', clicked and set(intents) == {H.W + target}, intents)
    else:
        C.check(case + ': Spiegel mit dem Bild der Seite', m['obj'] and (not color or frame == color), [m['src'], frame])
        C.check(case + ': kein App-Ziel', 'In App öffnen' not in menu(pg) and not intents, intents)


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        return C.invalid('Loopback erforderlich')
    media, tests = Path(os.environ['KADRI_HLS_FIXTURES']), Path(__file__).resolve().parent
    only = set(filter(None, os.environ.get('BINDING_ONLY', '').split(',')))
    with tempfile.TemporaryDirectory() as folder, \
            http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server) as srv, C.sync_playwright() as pw:
        srv.hls = (tests.parent / 'vendor/hls.min.js').read_bytes()
        srv.media = {'/' + str(p.relative_to(media)): p.read_bytes() for p in media.glob('[ab]/*')}
        srv.hits = []
        srv.extra, count = long_film(folder)
        C.check('Langer Film über den früheren Grenzen', count > 512 and len(srv.extra['/signed.m3u8'][0]) > 4 * 65536, count)
        js = 'text/javascript'
        srv.extra.update({
            '/bundled.js': (b'(()=>{const module={exports:{}},exports=module.exports;let define;' + srv.hls + b';' +
                            START.replace('PLAYER', 'module.exports').encode() + b'})();', js),
            '/instant.js': (srv.hls + b';' + START.replace('PLAYER', 'Hls').encode() +
                            b"window.v=document.getElementById('v');start('a');", js),
            '/plain.webm': ((tests / 'web/mse_v.webm').read_bytes(), 'video/webm'),
            '/other.mpd': (MPD, 'application/dash+xml')})
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        ctx, _, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                            '--unsafely-treat-insecure-origin-as-secure=' + H.W])
        try:
            cases = [(k, p, s, t, 'rot') for k, (p, s, t) in CLEAR.items()] + \
                    [(k, p, s, '', c) for k, (p, s, c) in UNCLEAR.items()]
            for case in cases:
                if only and case[0] not in only:
                    continue
                pg = ctx.new_page()
                try:
                    run(pg, *case)
                except Exception as err:
                    C.invalid(case[0], type(err).__name__ + ' ' + str(err)[:160])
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
