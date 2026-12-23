"""Private, read-only media fixtures. Loopback unless one test device is explicitly selected."""
import argparse
import hashlib
import http.server
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager

from hls_reopen_fixture import generate

ROOT = Path(__file__).resolve().parents[1]
NETWORKS = [ipaddress.ip_network(n) for n in ('192.168.0.0/16', '172.16.0.0/12', '10.0.0.0/8')]
MIME = {'.mp4': 'video/mp4', '.webm': 'video/webm', '.ts': 'video/mp2t',
        '.m3u8': 'application/vnd.apple.mpegurl', '.js': 'application/javascript', '.html': 'text/html; charset=utf-8'}


def addresses(bind, device):
    if bind == '127.0.0.1' and not device:
        return {bind}
    if not device or device == bind or not any(ipaddress.IPv4Address(bind) in n and
                                               ipaddress.IPv4Address(device) in n for n in NETWORKS):
        raise ValueError('Nur Loopback oder zwei explizite Adressen im selben privaten Testnetz')
    return {device, bind}


def files(directory):
    resources = {'/': ROOT / 'tests/android_readiness.html', '/hls.js': ROOT / 'vendor/hls.min.js',
                 '/bundled.js': ROOT / 'vendor/hls.min.js',
                 '/film.webm': ROOT / 'tests/web/clip.webm'}
    for post in 'ab':
        folder = directory / post
        names = ['index.m3u8', 'source.mp4']
        for variant in ('lo', 'hi', 'audio', 'direkt'):
            names.append(variant + '.m3u8')
            entries = (folder / names[-1]).read_text().splitlines()
            segments = [s for s in entries if s and not s.startswith('#')]
            if len(segments) < 12 or not all(re.fullmatch(variant + r'[0-9]{2}\.ts', s) for s in segments):
                raise ValueError('Unerwartete Segmentliste')
            names.extend(segments)
        for name in names:
            resources[f'/{post}/{name}'] = folder / name
    # Frozen allowlist. No directory listing, arbitrary paths or links.
    for path in resources.values():
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError('Testdatei fehlt oder ist ungültig: ' + path.name)
    return resources


def preflight(directory):
    resources = files(directory)
    for name in ('ffmpeg', 'ffprobe'):
        if not shutil.which(name):
            raise SystemExit('Fehlende Voraussetzung: ' + name)
    for key in ('/a/source.mp4', '/b/source.mp4', '/film.webm'):
        info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
                      'stream=codec_name', '-of', 'json', str(resources[key])]))
        expected = {'vp9', 'opus'} if key.endswith('.webm') else {'h264', 'aac'}
        if not expected.issubset({s['codec_name'] for s in info['streams']}):
            raise ValueError('Unerwartete Audio- oder Videospur')
    return resources


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if self.headers.get('Host') != self.server.authority:
            return self.send_error(403)
        name = self.path.partition('?')[0]
        if name == '/file':
            if self.path != '/file?check=demo&part=1&part=2':
                return self.send_error(403)
            # Das Original läuft sofort. Nur den kontrollierten Start verzögern,
            # damit sich das offene Menü vor dem ersten eigenen Bild prüfen lässt.
            if self.headers.get('Range') == 'bytes=0-65535':
                time.sleep(2)
            name = '/a/source.mp4'
        if name == '/expired.mp4':
            if self.headers.get('Range') == 'bytes=0-1':
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.send_header('Content-Length', '6')
                self.end_headers()
                if self.command == 'GET':
                    self.wfile.write(b'<html>')
                return
            name = '/b/source.mp4'
        item = self.server.assets.get(name)
        if not item:
            return self.send_error(404)
        data, content_type, tag = item
        size = len(data)
        lo, hi = 0, size - 1
        value = self.headers.get('Range')
        if value:
            match = re.fullmatch(r'bytes=(\d{1,15})-(\d{0,15})', value)
            if not match:
                return self.send_error(416)
            lo, hi = int(match[1]), min(hi, int(match[2] or hi))
            if lo > hi:
                return self.send_error(416)
        self.send_response(206 if value else 200)
        if value:
            self.send_header('Content-Range', f'bytes {lo}-{hi}/{size}')
        self.send_header('Content-Length', str(hi - lo + 1))
        self.send_header('Content-Type', content_type)
        self.send_header('ETag', tag)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; media-src 'self' blob:; frame-ancestors 'none'")
        self.end_headers()
        if self.command == 'GET':
            try:
                self.wfile.write(data[lo:hi + 1])
            except (BrokenPipeError, ConnectionResetError):
                pass


class Server(http.server.ThreadingHTTPServer):
    def __init__(self, resources, bind='127.0.0.1', port=8791, device=None):
        self.clients = addresses(bind, device)
        self.assets = {}
        for name, file in resources.items():
            data = file.read_bytes()
            if name == '/bundled.js':   # dieselbe Bibliothek, von der Seite aus nicht global erreichbar
                data = b'(()=>{const module={exports:{}},exports=module.exports;let define;' + data + \
                    b';window.bundledPlayer=()=>module.exports;})();'
            self.assets[name] = data, MIME[file.suffix], '"' + hashlib.sha256(data).hexdigest() + '"'
        super().__init__((bind, port), Handler)
        self.authority = '%s:%d' % self.server_address

    def verify_request(self, request, address):
        return address[0] in self.clients


@contextmanager
def local_test():
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(os.environ.get('KADRI_HLS_FIXTURES') or tmp)
        if directory == Path(tmp):
            generate(directory)
        with Server(preflight(directory)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                yield 'http://' + server.authority
            finally:
                server.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--device')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    addresses(args.bind, args.device)
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        raise SystemExit('Bitte FFmpeg mit ffprobe und libx264 bereitstellen.')
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        generate(directory)
        resources = preflight(directory)
        print('Vorprüfung bestanden.', len(resources), 'lokale Testdateien.')
        if args.check:
            return
        with Server(resources, args.bind, device=args.device) as server:
            print('Nur im isolierten Testnetz verwenden. Stopp mit Strg+C.', 'http://' + server.authority, flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == '__main__':
    main()
