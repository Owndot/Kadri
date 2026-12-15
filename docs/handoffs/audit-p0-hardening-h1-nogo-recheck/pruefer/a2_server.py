"""Re-Audit H1-NOGO: eigener lokaler Fixture-Server (unabhängig von tests/h1n_hop_servers.py).
Nur 127.0.0.1 im isolierten Netz-Namespace. Protokolliert je angekommener Anfrage nur: Schema, Host, Port, Pfad, tag,
Methode, Cookie-NAMEN, Authorization ja/nein. Zugangsdaten synthetisch (aud:aud), nie ausgegeben.
Synchronisation: /hold?tag=T blockiert den Kopf, bis der Treiber /ctl/release?tag=T aufruft (kein Sleep)."""
import base64, http.server, json, os, socket, ssl, subprocess, threading, time, urllib.parse
from pathlib import Path
HTTP, HTTP2, HTTPS, HTTPS2, SNIFF = 28080, 28081, 28443, 28444, 28090
USER, PASS = 'aud', 'aud'
LOG, LOCK = [], threading.Lock()
GATES = {}
MARK = 'A2MARK-'
PAGE = ('<!doctype html><title>a2</title><body><video id=v autoplay muted loop playsinline style="width:320px;height:180px" src="%s"></video>'
        '<button id=b style="font-size:20px">x</button></body>')
CLIP = Path(os.environ['A2_CLIP']).read_bytes() if os.environ.get('A2_CLIP') else b''

def gate(t):
    with LOCK:
        return GATES.setdefault(t, {'arrived': threading.Event(), 'go': threading.Event()})

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    scheme = 'http'
    def log_message(self, *a): pass
    def send(self, code, data=b'', ctype='text/plain', extra=None, cors=True):
        self.send_response(code)
        self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        if cors: self.send_header('Access-Control-Allow-Origin', '*')
        for k, v in (extra or []): self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD' and data:
            try: self.wfile.write(data)
            except Exception: pass
    def do_HEAD(self): self.do_GET()
    def do_POST(self): self.do_GET()
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        host = (self.headers.get('Host') or '').rsplit(':', 1)[0].lower()
        ck = sorted(c.split('=', 1)[0].strip() for c in (self.headers.get('Cookie') or '').split(';') if '=' in c)
        rec = {'s': self.scheme, 'host': host, 'port': self.server.server_port, 'path': u.path, 'tag': q.get('tag', ''),
               'm': self.command, 'cookies': ck, 'auth': bool(self.headers.get('Authorization')),
               'pauth': bool(self.headers.get('Proxy-Authorization')), 'org': (self.headers.get('Origin') or '')[:20], 't': time.time()}
        if u.path.startswith('/ctl/'):
            if u.path == '/ctl/log': return self.send(200, json.dumps(LOG).encode(), 'application/json')
            if u.path == '/ctl/release': gate(q['tag'])['go'].set(); return self.send(200, b'ok')
            if u.path == '/ctl/arrived':
                ok = gate(q['tag'])['arrived'].wait(float(q.get('secs', '10'))); return self.send(200, b'1' if ok else b'0')
            if u.path == '/ctl/clear': LOG.clear(); return self.send(200, b'ok')
        with LOCK: LOG.append(rec)
        if q.get('hold'):            # Kopf erst nach Freigabe durch den Treiber
            g = gate(q['hold']); g['arrived'].set(); g['go'].wait(60)
        if u.path == '/page':
            return self.send(200, (PAGE % q.get('v', '/v.mp4')).encode(), 'text/html')
        if u.path == '/v.mp4':
            return self.send(200, CLIP, 'video/mp4')
        if u.path == '/setc':            # Cookies der Site (Domain=) und host-only
            d = q.get('d', '')
            sec = '; Secure' if self.scheme == 'https' else ''
            if not sec:   # http: eigene Namen (Secure-Cookies gleichen Namens dürfen über http nicht überschrieben werden)
                return self.send(200, b'ok', extra=[('Set-Cookie', 'plax=1; Domain=%s; Path=/; SameSite=Lax' % d) if d else ('Set-Cookie', 'plax=1; Path=/; SameSite=Lax'),
                                                   ('Set-Cookie', 'phonly=1; Path=/; SameSite=Lax')])
            ex = [('Set-Cookie', 'dlax=1; Domain=%s; Path=/; SameSite=Lax%s' % (d, sec)),
                  ('Set-Cookie', 'dstrict=1; Domain=%s; Path=/; SameSite=Strict%s' % (d, sec)),
                  ('Set-Cookie', 'honly=1; Path=/; SameSite=Lax%s' % sec)]
            if sec: ex.append(('Set-Cookie', 'dnone=1; Domain=%s; Path=/; SameSite=None; Secure' % d))
            return self.send(200, b'ok', extra=ex)
        if u.path == '/hsts':
            return self.send(200, b'ok', extra=[('Strict-Transport-Security', 'max-age=3600; includeSubDomains')] if self.scheme == 'https' else [])
        if u.path == '/r':
            to = q.get('to', '')
            # UTF-8-Bytes unverändert in den Kopf (http.server kodiert latin-1)
            return self.send(int(q.get('code', '302')), b'', extra=[('Location', to.encode('utf-8').decode('latin-1'))])
        if u.path == '/hc':            # host-only Cookies dieses Hosts (Ziel-Mandant)
            sec = '; Secure' if self.scheme == 'https' else ''
            ex = [('Set-Cookie', 'tgt_lax=1; Path=/; SameSite=Lax%s' % sec)]
            if sec: ex.append(('Set-Cookie', 'tgt_none=1; Path=/; SameSite=None; Secure'))
            return self.send(200, b'ok', extra=ex)
        if u.path.endswith('/c401'):          # immer zuerst 401 (Challenge), danach mit gültiger Anmeldung Marke
            h = self.headers.get('Authorization') or ''
            if not h: return self.send(401, b'need', extra=[('WWW-Authenticate', 'Basic realm="a2"')])
            return self.send(200, (MARK + q.get('tag', '')).encode())
        if u.path == '/b' or u.path.endswith('/b'):
            h = self.headers.get('Authorization') or ''
            ok = h.startswith('Basic ') and base64.b64decode(h[6:] or '=').decode(errors='replace') == USER + ':' + PASS
            if not ok: return self.send(401, b'need', extra=[('WWW-Authenticate', 'Basic realm="a2"')])
            return self.send(200, (MARK + q.get('tag', '')).encode())
        if u.path == '/body':          # Kopf sofort, Körper erst nach Freigabe
            self.send_response(200); self.send_header('Content-Type', 'text/plain'); self.send_header('Content-Length', '20')
            self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers(); self.wfile.flush()
            gate(q.get('btag', 'b'))['go'].wait(60)
            try: self.wfile.write((MARK + 'body').ljust(20).encode())
            except Exception: pass
            return
        return self.send(200, (MARK + q.get('tag', '')).encode())

class S(H): scheme = 'https'
class Sniff(H):
    """http und https auf demselben Port (für HSTS-Upgrade mit Nicht-Standardport)"""
    def setup(self):
        super().setup()
        self.scheme = 'https' if isinstance(self.connection, ssl.SSLSocket) else 'http'
class SniffServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    tls = None
    def finish_request(self, sock, addr):
        # Erkennung im Arbeits-Thread (leere Vorverbindungen des Browsers blockieren so nicht die Annahme)
        try:
            sock.settimeout(30)
            b = sock.recv(1, socket.MSG_PEEK)
            if not b: return
            if b == b'\x16': sock = self.tls.wrap_socket(sock, server_side=True)
            sock.settimeout(None)
        except Exception: return
        self.RequestHandlerClass(sock, addr, self)
CHAN = []
class Chan(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def do_ANY(self):
        CHAN.append({'port': self.server.server_port, 'm': self.command, 'path': self.path, 't': time.time()})
        self.send_response(204); self.send_header('Content-Length', '0'); self.end_headers()
    do_GET = do_POST = do_HEAD = do_ANY
class T(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def start(certdir):
    crt, key = os.path.join(certdir, 'c.pem'), os.path.join(certdir, 'k.pem')
    if not os.path.exists(crt):
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=a2',
                        '-keyout', key, '-out', crt], check=True, capture_output=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(crt, key)
    srv = []
    for port, cls in ((HTTP, H), (HTTP2, H), (HTTPS, S), (HTTPS2, S)):
        s = T(('127.0.0.1', port), cls)
        if cls is S: s.socket = ctx.wrap_socket(s.socket, server_side=True)
        threading.Thread(target=s.serve_forever, daemon=True).start(); srv.append(s)
    sn = SniffServer(('127.0.0.1', SNIFF), Sniff); sn.tls = ctx
    threading.Thread(target=sn.serve_forever, daemon=True).start(); srv.append(sn)
    for port in (47899, 47811):
        c = T(('127.0.0.1', port), Chan); threading.Thread(target=c.serve_forever, daemon=True).start(); srv.append(c)
    return srv

def by(tag): return [r for r in LOG if r['tag'] == tag]
