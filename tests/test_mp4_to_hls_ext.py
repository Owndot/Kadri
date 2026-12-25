"""Measure the actual MP4 → HLS transition even when explicit playlists rank first."""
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
import hls_reopen_fixture
import test_h2c_hls_session_ext as H

CASE = 'carry'
# Two file-shaped candidates. Only the extension's probe discovers the second
# one's HLS type. A regular .m3u8 would start ahead of the .mp4.
H.CASES[CASE] = dict(pagefetch=[('W', 'fallback.mp4'), ('B', 'film.mp4')],
                     master='W', level='W', seg=['W/part.ts'])
H.DUR = 36


class Server(H.Srv):
    def do_GET(self):
        if self.path == '/' + CASE + '/fallback.mp4':
            if self.headers.get('X-Page'):
                return self.send(200, b'fixture', {'Content-Type': 'application/octet-stream'})
            # Same HTTP response, no redirect. Record the request role and
            # address independently of the manifest body served by the fixture.
            role = 'probe' if self.headers.get('Range') else 'master'
            if self.headers.get('Sec-Fetch-Dest') in ('video', 'audio'):
                role = 'native'
            entry = dict(case=CASE, step=0, host=H.HOSTS.get(self.headers.get('Host'), '?'),
                         path='fallback.mp4', role=role, cookie='demo=' in self.headers.get('Cookie', ''),
                         t=time.time(), status=200)
            with H.LOCK:
                H.LOG.append(entry)
            body = b'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=450000,RESOLUTION=640x360\nlevel.m3u8\n'
            return self.send(200, body, {'Content-Type': 'application/vnd.apple.mpegurl'})
        super().do_GET()


def preview(pg):
    session = C._cdp(pg)
    root = session.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    for node in C._find(root, lambda n: n.get('nodeName') == 'VIDEO', []):
        attrs = node.get('attributes', [])
        if 'vpv' not in dict(zip(attrs[::2], attrs[1::2])).get('class', '').split():
            continue
        obj = session.send('DOM.resolveNode', {'nodeId': node['nodeId']})['object']
        return session.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True,
            'functionDeclaration': """function(){return this.currentSrc.startsWith('blob:') &&
                this.videoWidth === 640 && this.webkitVideoDecodedByteCount > 0;}"""})['result']['value']
    return False


def measure(pg):
    pg.goto(H.W + '/' + CASE + '/view')
    pg.wait_for_function('v.currentTime>1 && v.readyState>=3')
    pg.evaluate('v.muted=false')
    pg.wait_for_timeout(1400)
    if not any(r['role'] == 'page' and r['host'] == 'W' and r['cookie'] for r in H.LOG):
        return C.invalid('Cookie-Positivkontrolle fehlt')
    if not C.real_tap(pg):
        return C.invalid('Tipp fehlt')
    colour = H.frame(pg)
    end = time.monotonic() + 8
    while time.monotonic() < end and not preview(pg):
        pg.wait_for_timeout(200)
    decoded = preview(pg)
    U.click(pg, 'Schließen')
    pg.wait_for_timeout(700)
    rows = H.rows_of(CASE, 0)
    print('Kette', H.chain(rows))
    prefix = [(r['host'], r['path'], r['role'], r['status']) for r in rows[:2]]
    C.check('Tatsächliche fremde MP4-Probe und abgelehnter Controller', prefix == [
        ('B', 'film.mp4', 'probe', 206), ('B', 'film.mp4', 'ctl', 401)])
    # Ohne Origin-Kopfzeile fragt der Hintergrund dieselbe Adresse genau einmal anonym nach (media-range)
    if len(rows) > 2 and (rows[2]['host'], rows[2]['path'], rows[2]['role'], rows[2]['status']) == ('B', 'film.mp4', 'ctl', 401):
        rows = rows[:2] + rows[3:]
    C.check('Nächste Probe bereits an der Seiten-Origin', len(rows) > 2 and
            (rows[2]['host'], rows[2]['path'], rows[2]['role']) == ('W', 'fallback.mp4', 'probe'))
    C.check('Hauptplayer und Vorschau dekodieren nach dem Fehler', colour == 'rot' and decoded)
    # (die Vorschau liest ihre Bilder aus der schon geladenen Liste, ohne sie ein zweites Mal zu holen)
    C.check('Vollständige HLS-Ladefolge an der Seiten-Origin, Film und Vorschau lesen dort',
            all(sum(r['host'] == 'W' and r['role'] == role and r['path'] == path and r['status'] == 200
                    for r in rows[2:]) >= n for role, path, n in
                [('master', 'fallback.mp4', 1), ('hls', 'level.m3u8', 1), ('hls', 'part.ts', 2)]))
    C.check('Keine Sitzungsaufwertung oder native Umgehung', bool(rows) and not any(r['cookie'] for r in H.rows_of(CASE, 0))
            and not any(r['role'] == 'native' for r in H.LOG))


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        return C.invalid('Loopback erforderlich')
    with tempfile.TemporaryDirectory() as tmp, http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server) as srv:
        folder = Path(os.environ.get('KADRI_HLS_FIXTURES') or tmp)
        if folder == Path(tmp):
            hls_reopen_fixture.generate(folder)
        for tag, post in [('red', 'a'), ('blue', 'b')]:
            src = folder / post / 'source.mp4'
            H.MEDIA[tag + '.mp4'] = src.read_bytes()
            H.MEDIA[tag + '.ts'] = subprocess.check_output(
                ['ffmpeg', '-v', 'error', '-nostdin', '-i', str(src), '-c', 'copy', '-f', 'mpegts', '-'])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with C.sync_playwright() as pw:
                ctx, _, _ = C.launch(pw, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server'])
                try:
                    ctx.add_cookies([dict(url=u, name='demo', value='1') for u in H.BASE.values()])
                    measure(ctx.pages[0])
                finally:
                    ctx.close()
        finally:
            srv.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
