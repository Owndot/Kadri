"""WebM im Produktbau: nur Loopback, synthetisches VP9/Opus-Video, Bedienung über Mausklicks."""
import http.server
from pathlib import Path
import socket
import threading
import time

import common as C
import h2c_media
import h2c_ui as U

FILE = Path(C.WEB) / 'clip.webm'
DATA = FILE.read_bytes()
ORIGIN = 'http://127.0.0.1:8797/'
REQUESTS = []
HELD = threading.Event()
CANCELLED = threading.Event()


class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.path.startswith('/view/'):
            case = self.path.split('/')[-1]
            page = ('<!doctype html><body style="margin:0"><video id=v muted autoplay loop playsinline '
                    'style="width:100%%" src="/%s.webm"></video>' % case).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(page)
            return
        if not self.path.endswith('.webm'):
            return self.send_error(404)
        case = self.path[1:-5]
        rg = self.headers.get('Range', '')
        role = self.headers.get('Sec-Fetch-Dest', '')
        lo, hi = rg[6:].split('-') if rg else ('0', '')
        lo, end = int(lo), min(len(DATA), int(hi) + 1 if hi else len(DATA))
        REQUESTS.append((case, role, lo, end, time.monotonic()))
        part = DATA[lo:end]
        # Das Original ist gültig. Nur die Antwort auf den kontrollierten
        # ersten Bereich enthält einen unzulässigen Codec.
        ctl = role == 'empty' and rg == 'bytes=0-65535'
        if ctl and case == 'bad':
            part = part.replace(b'V_VP9', b'V_XXX', 1)
        self.send_response(206 if rg else 200)
        if rg:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (lo, end - 1, len(DATA)))
        self.send_header('Content-Length', str(len(part)))
        self.send_header('Content-Type', 'video/webm')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Accept-Ranges', 'bytes')
        self.end_headers()
        if ctl and case == 'hold':
            HELD.set()
            self.connection.settimeout(10)
            try:
                if not self.connection.recv(1, socket.MSG_PEEK):
                    CANCELLED.set()
            except (ConnectionResetError, BrokenPipeError):
                CANCELLED.set()
            except socket.timeout:
                pass
        try:
            self.wfile.write(part)
        except OSError:
            if ctl and case == 'hold':
                CANCELLED.set()


def run(pg, case, duration):
    pg.goto(ORIGIN + 'view/' + case)
    pg.wait_for_function('v.currentTime>1 && v.readyState>=3')
    pg.evaluate('v.muted=false')
    pg.wait_for_timeout(1200)
    if not C.real_tap(pg):
        return C.invalid(case, 'Tipp fehlt')
    if case == 'hold':
        if not HELD.wait(6):
            return C.invalid(case, 'Kein ausstehender Controllerabruf')
        clicked = U.click(pg, 'Schließen')
        pg.wait_for_timeout(900)
        C.check('Schließen bricht offenen Abruf ab', CANCELLED.wait(4))
        pg.wait_for_timeout(1200)
        C.check('Schließen bei offener Antwort ohne Wiederöffnung', clicked and not U.kadri(pg).get('vp'))
        C.check('Kein Anschlussabruf nach Abbruch', len([x for x in REQUESTS if x[:2] == (case, 'empty')]) <= 2)
        return
    dt, media = U.wait_play(pg, time.time() + 15)
    pg.wait_for_timeout(900)
    k = U.kadri(pg)
    ctl = U.ctlstats(k)
    req = [x for x in REQUESTS if x[:2] == (case, 'empty')]
    own = dt is not None and media.get('src') == 'blob' and not media.get('obj') and ctl.get('path') == 'WebM'
    U.meas(case, first=media, controller=ctl, requests=[r[2:4] for r in req], original=U.orig(pg))
    if not any(r[2:4] == (0, 65536) for r in req):
        return C.invalid(case, 'Kontrollierter Abruf fehlt')
    if case == 'bad':
        C.check('Defekte WebM wird vor Anhängen verworfen', not own and ctl.get('state') == 'abgelehnt'
                and not ctl.get('appended') and not media.get('src')
                and bool((k.get('vp') or {}).get('up')) and not U.orig(pg).get('paused') and len(req) <= 2, ctl)   # Kadri bedient das Original (src/165)
        return
    C.check('Eigene kontrollierte WebM statt Spiegel', own)
    C.check('Begrenzter Start, ungepuffertes Sprungziel', own and 0 < ctl.get('read', 0) < len(DATA)
            and not U.buffered_at(media, duration * 0.9))
    if own:
        f = U.functions(pg, k, dict(dur=duration))
        U.meas('Bedienung', **f)
        C.check('Bild und Zeit laufen', f['progress'] and media['vb'] > 0 and not media['err']
                and media['w'] == 640 and abs(media['d'] - duration) < 0.2 and U.orig(pg)['paused'])
        C.check('Opus dekodiert vor und nach Sprung', f['sound'] and f['soundAfterSeek'])
        C.check('Pause und Weiter', f['pauseClick'] and f['pause'] and f['resumeClick'] and f['resume'])
        C.check('10 s vor und zurück', f['fwd'] and f['back'])
        if f['seekInvalid']:
            C.invalid('WebM Bildnachweis', f['seekInvalid'])
        else:
            C.check('Zwei ungepufferte Sprünge, Bildzeit stimmt', f['seekBar'])
    closed = U.click(pg, 'Schließen')
    pg.wait_for_timeout(700)
    cut = time.monotonic()
    pg.wait_for_timeout(1400)
    C.check('Player geschlossen und keine späten Abrufe', closed and not U.kadri(pg).get('vp')
            and not any(x[0] == case and x[1] == 'empty' and x[4] > cut for x in REQUESTS))
    C.check('Alle Skriptabrufe begrenzt', bool(req) and all(0 < x[3] - x[2] <= 2 << 20
            for x in REQUESTS if x[0] == case and x[1] == 'empty'))


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'} or b'V_VP9' not in DATA[:65536] or b'A_OPUS' not in DATA[:65536]:
        return C.invalid('Aufbau', 'Loopback und VP9/Opus erforderlich')
    with http.server.ThreadingHTTPServer(('127.0.0.1', 8797), Server) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with C.sync_playwright() as pw:
                for case in ('good', 'bad', 'hold'):
                    ctx, _, _ = C.launch(pw)
                    try:
                        run(ctx.pages[0], case, h2c_media.duration(str(FILE)))
                    finally:
                        ctx.close()
        finally:
            srv.shutdown()
            C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
