"""H1-NOGO: echte lokale Server für die Weiterleitungs-/Anmeldegrenze (keine Playwright-Routen, keine echten Websites).

Ports (alle nur 127.0.0.1 bzw. ::1, im isolierten Netz): http 18791 und 18792, https 18443 und 18444 (selbstsigniert,
Chromium mit --ignore-certificate-errors). Hosts per --host-resolver-rules auf 127.0.0.1: *.kadri-a.test (Site A),
*.kadri-b.test (Site B), *.github.io (Public-Suffix-Nachbarn x.github.io / y.github.io). Dazu 127.0.0.1, [::1] und
localhost direkt; Attrappe des Helfer-Kanals auf 127.0.0.1:47899 (zählt nur; den alten Port 47811 zählt tests/common.py).

Protokoll je ANGEKOMMENER Anfrage (nur Klassen, nie Werte): Schema, Host, Port, Pfad, tag, Methode, Cookie-NAMEN,
Authorization vorhanden ja/nein, Proxy-Authorization vorhanden ja/nein, Range, Sec-Fetch-Dest, Herkunftsklasse (ext =
Origin chrome-extension://, page = Origin http(s), none), Zeitpunkt. Zugangsdaten sind synthetisch und lokal
(kadri:kadri) und erscheinen nie in einer Ausgabe.

Pfade:
  /r?code=302&to=LOC&tag=T     Weiterleitung (301/302/303/307/308) mit Location = LOC unverändert (relativ, absolut,
                               protokollrelativ); to=SELF: auf sich selbst (Schleife); hold=<ms> verzögert den Kopf
  /m/<n>?tag=T                 200 text/plain „H1N-MARK-<tag>“ (synthetische Antwortmarke, CORS *); <n>.vtt: WebVTT mit
                               der Marke als Stichwort; <n>.mp4: Video (Range). nocors=1 (jeder Pfad): ohne CORS-Freigabe;
                               expose=1: zusätzlich Access-Control-Expose-Headers (Content-Range/-Length) – nötig, damit
                               Kadris kontrollierte MP4-Wiedergabe (H2-C) die Teilbereiche einer fremden Quelle prüfen kann
  /b/<n>, /c/<n>?tag=T         Basic (Realm kadri-h1n): ohne gültige Anmeldung 401 + WWW-Authenticate, sonst 200 Marke.
                               /b/ wird beim Hinterlegen besucht (Chrome sendet dort vorab), /c/ nie (erst nach Challenge)
  /d/<n>?tag=T                 Digest MD5, qop=auth (Realm kadri-h1n-d), sonst wie /b/
  /page?v=URL[&sub=URL]        Testseite mit <video src=URL> (sub: Untertitel in den Daten der Seite); /top?frame=URL
                               Hauptseite mit iframe; …&csp=1 opak
  /psw.js, /pswpage            Service Worker einer WEBSEITE (nicht Kadri): holt auf Nachricht eine Adresse mit Cookies
  /v.mp4                       öffentliches Video (tests/web/clip.mp4)
  jeder Pfad: hold=<ms> (Kopf später), bodyhold=<ms> (Kopf sofort, Körper später)
"""
import base64, hashlib, http.server, json, os, socket, ssl, subprocess, tempfile, threading, time, urllib.parse, urllib.request
from pathlib import Path

WEB = Path(__file__).resolve().parent / 'web'
CLIP = (WEB / 'clip.mp4').read_bytes()
HTTP, HTTP2, HTTPS, HTTPS2 = 18791, 18792, 18443, 18444
CHANNEL_PORT, OLD_PORT = 47899, 47811
USER, PASS = 'kadri', 'kadri'   # synthetisch, nur lokal
REALM, DREALM = 'kadri-h1n', 'kadri-h1n-d'
LOG = []
CHANNEL = []
V6 = {'ok': False, 'why': ''}
MARK = 'H1N-MARK-'
PAGE = ('<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>h1n</title>'
        '<body style="margin:0"><video id=v autoplay muted loop playsinline style="width:100%%;height:225px;background:#000" src="%s"></video></body>')
PSW = ("self.addEventListener('install', (e) => self.skipWaiting());\n"
       "self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));\n"
       "self.addEventListener('message', (e) => { fetch(e.data.url, { credentials: 'include', mode: 'no-cors', cache: 'no-store' })"
       ".then((r) => e.source.postMessage({ done: e.data.url, type: r.type }), (x) => e.source.postMessage({ done: e.data.url, error: String(x) })); });\n")
PSWPAGE = ('<!doctype html><title>psw</title><body><script>window.swReady = navigator.serviceWorker.register("/psw.js").then(() => navigator.serviceWorker.ready);'
           'window.swFetch = (url) => window.swReady.then((reg) => new Promise((res) => { navigator.serviceWorker.addEventListener("message", function on(e) {'
           ' if (e.data && e.data.done === url) { navigator.serviceWorker.removeEventListener("message", on); res(e.data); } });'
           ' (navigator.serviceWorker.controller || reg.active).postMessage({ url }); setTimeout(() => res({ error: "keine Antwort" }), 8000); }));</script></body>')


def _names(cookie):
    return sorted(c.split('=', 1)[0].strip() for c in (cookie or '').split(';') if '=' in c)


def _basic_ok(h):
    if not h or not h.startswith('Basic '):
        return False
    try:
        return base64.b64decode(h[6:]).decode() == USER + ':' + PASS
    except Exception:
        return False


def _digest_ok(h, method):
    if not h or not h.startswith('Digest '):
        return False
    try:
        f = {}
        for part in urllib.request.parse_http_list(h[7:]):
            k, _, v = part.strip().partition('=')
            f[k] = v.strip('"')
        md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
        ha1 = md5('%s:%s:%s' % (USER, DREALM, PASS))
        ha2 = md5('%s:%s' % (method, f['uri']))
        want = md5(':'.join([ha1, f['nonce'], f['nc'], f['cnonce'], f['qop'], ha2]))
        return f.get('username') == USER and f.get('response') == want
    except Exception:
        return False



class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    scheme = 'http'

    def log_message(self, *a):
        pass

    def send(self, code, data=b'', ctype='text/plain', extra=None):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        if self.q.get('nocors') != '1':
            self.send_header('Access-Control-Allow-Origin', '*')
            if self.q.get('expose') == '1':
                self.send_header('Access-Control-Expose-Headers', 'Content-Range, Content-Length')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.rec['status'] = code
        if self.command != 'HEAD' and data:
            if self.q.get('bodyhold'):
                try:
                    self.wfile.flush()
                except Exception:
                    pass
                time.sleep(min(int(self.q['bodyhold']), 20000) / 1000)
            try:
                self.wfile.write(data)
            except Exception:
                self.rec['aborted'] = True

    def _org(self):
        o = self.headers.get('Origin') or ''
        return 'ext' if o.startswith('chrome-extension://') else 'page' if o.startswith('http') else 'none'

    def media(self, data, ctype):
        rng = self.headers.get('Range', '')
        a, b, code = 0, len(data) - 1, 200
        if rng.startswith('bytes='):
            x, _, y = rng[6:].partition('-')
            a = int(x or 0); b = min(int(y) if y else len(data) - 1, len(data) - 1); code = 206
        extra = {'Accept-Ranges': 'bytes'}
        if code == 206:
            extra['Content-Range'] = 'bytes %d-%d/%d' % (a, b, len(data))
        return self.send(code, data[a:b + 1], ctype, extra)

    def payload(self, p):
        t = self.q.get('tag', '')
        if p.endswith('.mp4'):
            return self.media(CLIP, 'video/mp4')
        if p.endswith('.vtt'):
            return self.send(200, ('WEBVTT\n\n00:00:00.000 --> 00:00:30.000\n%s%s\n' % (MARK, t)).encode(), 'text/vtt')
        return self.send(200, (MARK + t).encode())

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = self.q = dict(urllib.parse.parse_qsl(u.query))
        host = (self.headers.get('Host') or '')
        hn = host.rsplit(':', 1)[0] if not host.startswith('[') else host.split(']')[0] + ']'
        self.rec = {'scheme': self.scheme, 'host': hn.lower(), 'port': self.server.server_port, 'path': u.path,
                    'tag': q.get('tag', ''), 'method': self.command, 'cookies': _names(self.headers.get('Cookie')),
                    'auth': bool(self.headers.get('Authorization')), 'pauth': bool(self.headers.get('Proxy-Authorization')),
                    'range': self.headers.get('Range', ''), 'dest': self.headers.get('Sec-Fetch-Dest', ''),
                    'org': self._org(), 'status': 0, 't': time.time()}
        LOG.append(self.rec)
        if q.get('hold'):
            time.sleep(min(int(q['hold']), 20000) / 1000)
        p = u.path
        if p in ('/r', '/r.vtt', '/r.mp4'):   # (.vtt/.mp4: Kadris Untertitel-/Mediensuche erkennt die Adresse an der Endung)
            loc = self.path if q.get('to') == 'SELF' else q.get('to', '/')   # SELF: Endlosschleife auf sich selbst
            return self.send(int(q.get('code', '302')), b'', 'text/plain', {'Location': loc})
        if p.startswith('/m/'):
            return self.payload(p)
        if p.startswith('/b/') or p.startswith('/c/'):
            if _basic_ok(self.headers.get('Authorization')):
                return self.payload(p)
            return self.send(401, b'', 'text/plain', {'WWW-Authenticate': 'Basic realm="%s"' % REALM})
        if p.startswith('/d/'):
            if _digest_ok(self.headers.get('Authorization'), self.command):
                return self.payload(p)
            nonce = hashlib.sha256(os.urandom(16)).hexdigest()[:32]
            return self.send(401, b'', 'text/plain', {'WWW-Authenticate': 'Digest realm="%s", qop="auth", nonce="%s", algorithm=MD5' % (DREALM, nonce)})
        if p == '/page':
            extra = {'Content-Security-Policy': 'sandbox allow-scripts'} if q.get('csp') == '1' else None
            body = PAGE % q.get('v', '').replace('"', '%22')
            if q.get('sub'):   # Untertitel in den Daten der Seite (Kadris Untertitelsuche)
                body = body.replace('</body>', '<script type="application/json" id="cfg">%s</script></body>' % json.dumps({'subtitles': [{'language': 'deu', 'url': q['sub']}]}).replace('<', '\\u003c'))
            return self.send(200, body.encode(), 'text/html; charset=utf-8', extra)
        if p == '/top':
            body = ('<!doctype html><title>top</title><body style="margin:0"><iframe allow="autoplay" style="width:100%%;height:600px;border:0" '
                    'src="%s"></iframe></body>') % q.get('frame', '').replace('"', '%22')
            return self.send(200, body.encode(), 'text/html; charset=utf-8')
        if p == '/psw.js':
            return self.send(200, PSW.encode(), 'text/javascript')
        if p == '/pswpage':
            return self.send(200, PSWPAGE.encode(), 'text/html; charset=utf-8')
        if p == '/v.mp4':
            return self.media(CLIP, 'video/mp4')
        return self.send(404)

    do_HEAD = do_GET


class TLS(H):
    scheme = 'https'


class Chan(http.server.BaseHTTPRequestHandler):
    """Attrappe des Helfer-Kanals: zählt nur Methode, Port und Pfad (nie Körper)."""
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def any(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n:
            self.rfile.read(min(n, 65536))
        CHANNEL.append({'port': self.server.server_port, 'method': self.command, 'path': self.path, 't': time.time()})
        self.send_response(404)
        self.send_header('Content-Length', '0')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()

    do_GET = do_POST = do_HEAD = do_OPTIONS = any


_servers = []


class Srv(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass   # vom Browser abgebrochene Verbindungen (Sperre, Zeitgrenze, Porttrennung) sind hier erwartet


class V6Server(Srv):
    address_family = socket.AF_INET6


def cert_dir():
    d = tempfile.mkdtemp(prefix='kadri-h1n-tls-')
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', d + '/k.pem', '-out', d + '/c.pem',
                    '-days', '2', '-subj', '/CN=cdn.kadri-a.test',
                    '-addext', 'subjectAltName=DNS:*.kadri-a.test,DNS:*.cdn.kadri-a.test,DNS:*.kadri-b.test,DNS:*.github.io,DNS:localhost,IP:127.0.0.1,IP:::1'],
                   check=True, capture_output=True)
    return d


def _serve(cls, addr, handler, tls=None):
    s = cls(addr, handler)
    s.daemon_threads = True
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(tls + '/c.pem', tls + '/k.pem')
        s.socket = ctx.wrap_socket(s.socket, server_side=True)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    _servers.append(s)
    return s


def start(channel=True):
    d = cert_dir()
    for port in (HTTP, HTTP2):
        _serve(Srv, ('127.0.0.1', port), H)
    for port in (HTTPS, HTTPS2):
        _serve(Srv, ('127.0.0.1', port), TLS, d)
    try:
        _serve(V6Server, ('::1', HTTP), H)
        _serve(V6Server, ('::1', HTTPS), TLS, d)
        V6['ok'] = True
    except Exception as e:
        V6['why'] = str(e)[:120]
    if channel:
        _serve(Srv, ('127.0.0.1', CHANNEL_PORT), Chan)   # (47811 zählt tests/common.py: LEGACY_HITS)


def stop():
    for s in _servers:
        try:
            s.shutdown()
        except Exception:
            pass


def by_tag(tag, i=0):
    return [e for e in LOG[i:] if e['tag'] == tag]


def brief(entries):
    keep = ('scheme', 'host', 'port', 'path', 'method', 'cookies', 'auth', 'pauth', 'status')
    return [{k: e.get(k) for k in keep} for e in entries]
