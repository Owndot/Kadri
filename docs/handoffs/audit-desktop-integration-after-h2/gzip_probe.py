"""Warum lehnt der neue Stand eine gzip-Antwort auf den Zwei-Byte-Abruf ab? Direkter fetch im Service Worker."""
import gzip, http.server, threading
import common as C
SEEN = []
class S(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        SEEN.append((self.path, self.headers.get('Range'), self.headers.get('Accept-Encoding')))
        b = gzip.compress(b'x' * 100) if 'gz' in self.path else b'x'
        self.send_response(200)
        if 'gz' in self.path: self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
s = http.server.ThreadingHTTPServer(('127.0.0.1', 8795), S); threading.Thread(target=s.serve_forever, daemon=True).start()
with C.sync_playwright() as p:
    ctx, sw, _ = C.launch(p, extra_args=['--no-proxy-server', '--host-resolver-rules=MAP * 127.0.0.1'])
    for path, rg in (('gz', 1), ('gz', 0), ('plain', 1)):
        r = sw.evaluate("""async ([u, rg]) => { try { const r = await fetch(u, rg ? {headers: {Range: 'bytes=0-1'}} : {});
          const out = {status: r.status}; try { out.len = (await r.arrayBuffer()).byteLength; } catch (e) { out.body = String(e); } return out; } catch (e) { return {fetch: String(e)}; } }""",
          ['http://www.kadri-a.test:8795/' + path, rg])
        print('PROBE', path, 'Range' if rg else 'ohne', r)
    ctx.close()
print(SEEN)
C.shutdown(); C.check('Sonde', len(SEEN) == 3); C.done()
