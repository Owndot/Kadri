"""Address-only navigation in the closed Chromium build, three independent 60 s runs."""
import http.server
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time

import common as C
import h2c_ui as U
from test_media_identity_ext import H, Server, ready, tap, close


def make_media(folder):
    def ff(*args):
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', *args], cwd=folder, check=True)

    # Generate a long, indexed stream with regular keyframes.
    ff('-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=25:duration=144',
       '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=144',
       '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-threads', '1',
       '-g', '50', '-b:v', '350k', '-c:a', 'libopus', 'long.webm')
    source = Path(os.environ['KADRI_HLS_FIXTURES']).resolve() / 'a/source.mp4'
    ff('-stream_loop', '3', '-i', str(source), '-c', 'copy', '-movflags', '+faststart', 'long.mp4')
    ff('-i', 'long.mp4', '-c', 'copy', '-f', 'hls', '-hls_time', '3', '-hls_playlist_type', 'vod', 'level.m3u8')
    # Prevent hls.js from buffering the entire file before the seek.
    (folder / 'index.m3u8').write_text('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=20000000\nlevel.m3u8\n')
    return {'/a/'+p.name: p.read_bytes() for p in folder.iterdir()}


class LongServer(Server):
    def send(self, status, body, hd):
        if self.path.endswith('.webm'):
            hd['Content-Type'] = 'video/webm'
        super().send(status, body, hd)


def measure(pg, kind):
    pg.goto(H.W + '/view')
    pg.evaluate("history.replaceState({}, '', '/view/before?start=1')")
    if kind == 'hls':
        pg.evaluate("select('a')")
    else:
        pg.evaluate("ext=>{v.src='/a/long.'+ext; return v.play()}", kind)
    ready(pg)
    tap(pg)
    pg.evaluate("history.pushState({}, '', '/view/new?p=2#during')")
    plan = U.seek_plan(pg, .85, 144)
    m = U.kadri(pg)['main']
    own = m['src'] == 'blob' and not m['obj'] and abs(m['d']-144) < 1
    C.check(kind+' eigener Player, Ziel ungepuffert', own and plan and not U.buffered_at(m, plan['target']), m['buf'])
    if not own or not plan:
        return C.invalid(kind, 'Kontrollierte Wiedergabe oder Leiste fehlt')
    jump = U.seek_check(pg, .85, 144)
    C.check(kind+' ungepufferter Sprung, erstes Bild', jump['verdict'] == 'ok', jump)
    point = U.seek_plan(pg, .1, 144)
    pg.mouse.click(point['x'], point['y'])
    dt, m = U.wait_play(pg, time.time()+12, near=point['target'])
    frame = U.frame_now(pg) if dt is not None else {}
    C.check(kind+' zurück', bool(frame and abs(frame['mt']-point['target']) < 3),
            [point['target'], m.get('t'), (frame or {}).get('mt')])
    pg.evaluate("history.replaceState({}, '', '?q=3');location.hash='after'")
    pg.wait_for_timeout(500)
    start = U.kadri(pg)['main']
    samples = [start['t']]
    end = time.monotonic()+62
    while time.monotonic() < end:
        pg.wait_for_timeout(2000)
        m = U.kadri(pg).get('main') or {}
        if m.get('paused', True) or m.get('obj') or m.get('err'):
            break
        samples.append(m['t'])
    C.check(kind+' 60 s kontinuierlich mit Bild und Ton',
            samples[-1]-samples[0] >= 60 and all(y>x for x,y in zip(samples,samples[1:])) and
            m.get('vb',0)>start['vb'] and m.get('ab',0)>start['ab'] and not m['muted'],
            [len(samples), samples[0], samples[-1]])
    close(pg)
    pg.evaluate("history.pushState({}, '', '/view/after')")
    pg.evaluate("v.play()")
    ready(pg)
    reopened = tap(pg)
    C.check(kind+' erneut geöffnet', reopened['src']=='blob' and not reopened['obj'])


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        return C.invalid('Loopback erforderlich')
    with tempfile.TemporaryDirectory() as tmp, http.server.ThreadingHTTPServer(('127.0.0.1', H.P), LongServer) as srv:
        srv.media = make_media(Path(tmp))
        srv.hls = (Path(__file__).resolve().parents[1] / 'vendor/hls.min.js').read_bytes()
        srv.hits = []
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with C.sync_playwright() as pw:
                ctx, _, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                                    '--unsafely-treat-insecure-origin-as-secure='+H.W])
                try:
                    for kind in ('webm', 'hls', 'mp4'):
                        pg = ctx.new_page()
                        try:
                            measure(pg, kind)
                        except Exception as err:
                            C.invalid(kind, type(err).__name__)
                        finally:
                            pg.close()
                finally:
                    ctx.close()
        finally:
            srv.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
