"""H2-C – Bild-Ton-Gleichlauf H.264/AAC und VP9/Opus: Kadris kontrollierte MP4-Wiedergabe gegen die native Wiedergabe derselben Datei.

MESSUNG IM TESTBAU (KADRI_EXT = dist/test, offenes Shadow-DOM): Die Messung hängt sich an Kadris Videoelement – das geht nur
im Testbau. Bedienung (Tipp, „10 s vor“, Schließen) wie im Produkt über echte Mausklicks. Kein Produktnachweis; die
Funktion im Produktbau belegt test_h2c_mp4_ext.py.

Medien tests/web/h2c/avc_fs.mp4 (H.264 High mit B-Frames + AAC-LC, 40 s) und vp9_fs.mp4 (VP9 + Opus mit Vorlauf/Schnittliste,
40 s; Erzeugung in h2c_media.py): zu jeder vollen Sekunde 40 ms weißes Bild und gleichzeitig 50 ms 1-kHz-Ton. Gemessen je Ereignis auf der Leistungszeitachse (performance.now):
  Bild  requestVideoFrameCallback am Element, Helligkeit des gezeigten Bildes (8×8), Beginn des weißen Bildes →
        expectedDisplayTime
  Ton   captureStream() des Elements → AudioWorklet erkennt den Toneinsatz → Kontextzeit → getOutputTimestamp → Leistungszeit
Versatz = Ton − Bild (ms). Die Messkette selbst hat einen festen Versatz; er wird an der NATIVEN Wiedergabe derselben Datei
(eigenes <video> der Seite, gleicher Browser) bestimmt. Kadris Anteil = Kadri − Referenz.
Phasen: Start · nach „10 s vor“ (ungepufferte Stelle möglich) · nach Schließen und Wiederöffnen.
Bewertung: |Kadri − Referenz| ≤ 45 ms im Median je Phase (ein Bild bei 25 fps sind 40 ms; ITU-R BT.1359 nennt +45 ms Ton voraus
als Wahrnehmungsschwelle) und mindestens 4 Ereignispaare je Phase."""
import http.server, json, os, statistics, threading, time
from functools import partial
from pathlib import Path

from common import WEB, check, done, exit_code, invalid, launch, real_tap, shutdown, sync_playwright
from h2c_ui import click, kadri, meas, wait_play

PORT = 8800
B = 'http://cdn.kadri-a.test:%d/' % PORT
W = Path(WEB)

WORKLET = r"""
class Onset extends AudioWorkletProcessor {
  constructor() { super(); this.quiet = 0; }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    let e = 0; for (let i = 0; i < ch.length; i++) e = Math.max(e, Math.abs(ch[i]));
    if (e > 0.2) {
      if (this.quiet > 0.5 * sampleRate) {
        // genauer Einsatz im Block: erste Probe über der Schwelle
        let k = 0; while (k < ch.length && Math.abs(ch[k]) <= 0.2) k++;
        this.port.postMessage((currentFrame + k) / sampleRate);
      }
      this.quiet = 0;
    } else this.quiet += ch.length;
    return true;
  }
}
registerProcessor('onset', Onset);
"""

ATTACH = r"""async (args) => {
  const [sel, wsrc] = args;
  const el = sel === 'kadri' ? document.querySelector('[data-kadri-test]').shadowRoot.querySelector('.vv') : document.getElementById(sel);
  const M = window.__av = { flash: [], beep: [], err: '' };
  try {
    const ctx = new AudioContext();
    await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([wsrc], { type: 'text/javascript' })));
    const st = el.captureStream();
    const src = ctx.createMediaStreamSource(new MediaStream(st.getAudioTracks()));
    const node = new AudioWorkletNode(ctx, 'onset');
    src.connect(node);
    node.port.onmessage = (e) => {
      const ts = ctx.getOutputTimestamp();
      M.beep.push(ts.performanceTime + (e.data - ts.contextTime) * 1000);
    };
    await ctx.resume();
    M.ctx = ctx;
  } catch (e) { M.err = 'audio: ' + e; }
  const cv = document.createElement('canvas'); cv.width = 8; cv.height = 8; const g = cv.getContext('2d', { willReadFrequently: true });
  let prev = 0;
  const cb = (now, md) => {
    try {
      g.drawImage(el, 0, 0, 8, 8);
      const d = g.getImageData(0, 0, 8, 8).data; let s = 0; for (let i = 0; i < d.length; i += 4) s += d[i] + d[i + 1] + d[i + 2];
      const lum = s / (64 * 3);
      if (lum > 200 && prev <= 200) M.flash.push(md.expectedDisplayTime);
      prev = lum;
    } catch (e) { M.err = 'video: ' + e; }
    if (!M.stop) el.requestVideoFrameCallback(cb);
  };
  el.requestVideoFrameCallback(cb);
  return true;
}"""


def pairs(m):
    """Bild- und Tonereignisse paaren (jeweils das nächste Gegenstück innerhalb ±300 ms)."""
    out = []
    for f in m['flash']:
        near = [b for b in m['beep'] if abs(b - f) < 300]
        if near:
            out.append(min(near, key=lambda b: abs(b - f)) - f)
    return out


def measure(pg, sel, secs):
    pg.evaluate('() => { if (window.__av) { window.__av.stop = true; if (window.__av.ctx) window.__av.ctx.close(); } }')
    time.sleep(0.2)
    pg.evaluate(ATTACH, [sel, WORKLET])
    time.sleep(secs)
    m = pg.evaluate('() => { const m = window.__av; m.stop = true; return { flash: m.flash, beep: m.beep, err: m.err }; }')
    p = pairs(m)
    return dict(n=len(p), median=round(statistics.median(p), 1) if p else None, spread=round(max(p) - min(p), 1) if p else None,
                flashes=len(m['flash']), beeps=len(m['beep']), err=m['err'], raw=[round(x, 1) for x in p])


def run(ctx, name):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    res = {}
    # Referenz: native Wiedergabe derselben Datei (nur die Seite, keine Kadri-Aktion)
    pg.goto(B + 'ref-%s.html' % name)
    pg.wait_for_function('document.getElementById("r").currentTime > 1', timeout=20000)
    res['ref_start'] = measure(pg, 'r', 7)
    pg.evaluate('() => { document.getElementById("r").currentTime = 25; }')
    time.sleep(0.8)
    res['ref_seek'] = measure(pg, 'r', 7)
    # Kadri
    pg.goto(B + 'view-%s.html' % name)
    pg.wait_for_function('document.getElementById("v").currentTime > 1', timeout=20000)
    pg.evaluate('document.getElementById("v").muted = false')
    time.sleep(2.5)
    if not real_tap(pg):
        invalid(name + ': Tipp nicht zugestellt'); return res
    dt, m = wait_play(pg, time.time() + 12)
    k = kadri(pg).get('main') or {}
    res['kadri_src'] = k.get('src')
    if dt is None or k.get('src') != 'blob':
        invalid('%s: Kadri spielt nicht kontrolliert (src %s)' % (name, k.get('src'))); return res
    res['kadri_start'] = measure(pg, 'kadri', 7)
    t0 = (kadri(pg).get('main') or {}).get('t', 0)
    res['seekClick'] = click(pg, '10 s vor')
    wait_play(pg, time.time() + 8, near=t0 + 10)
    time.sleep(0.5)
    res['kadri_seek'] = measure(pg, 'kadri', 7)
    res['closeClick'] = click(pg, 'Schließen')
    time.sleep(1.5)
    pg.evaluate('() => { const v = document.getElementById("v"); v.muted = false; return v.play().catch(() => {}); }')
    time.sleep(1.5)
    if not real_tap(pg):
        invalid(name + ': Wiederöffnen: Tipp nicht zugestellt'); return res
    dt, m = wait_play(pg, time.time() + 12)
    res['kadri_reopen_src'] = (kadri(pg).get('main') or {}).get('src')
    res['kadri_reopen'] = measure(pg, 'kadri', 7)
    return res


class Srv(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        kind, _, name = self.path[1:].rpartition('.')[0].partition('-')
        if kind in ('ref', 'view') and name in MEDIA:
            body = ('<!doctype html><body style="margin:0"><video id=%s autoplay loop playsinline %s style="width:100%%;height:225px" src="/m/%s.mp4"></video>'
                    % ('r' if kind == 'ref' else 'v', '' if kind == 'ref' else 'muted', name)).encode()
        elif self.path.startswith('/m/') and self.path[3:-4] in MEDIA:
            return self.media(MEDIA[self.path[3:-4]])
        else:
            return super().do_GET()
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(body))); self.end_headers()
        self.wfile.write(body)

    def media(self, data):
        # Teilbereiche wie ein üblicher Dateiserver (SimpleHTTPRequestHandler kennt kein Range)
        rg = self.headers.get('Range', '')
        try:
            if rg.startswith('bytes='):
                x, _, y = rg[6:].partition('-')
                lo = int(x or 0); hi = min(int(y) if y else len(data) - 1, len(data) - 1)
                self.send_response(206); self.send_header('Content-Range', 'bytes %d-%d/%d' % (lo, hi, len(data)))
            else:
                lo, hi = 0, len(data) - 1
                self.send_response(200)
            for k, v in (('Content-Type', 'video/mp4'), ('Accept-Ranges', 'bytes'), ('ETag', '"%d"' % len(data)),
                         ('Cache-Control', 'no-store'), ('Content-Length', str(hi - lo + 1))):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data[lo:hi + 1])
        except OSError:
            pass


MEDIA = {n: (W / 'h2c' / (n + '_fs.mp4')).read_bytes() for n in ('avc', 'vp9')}
LABEL = {'avc': 'H.264/AAC', 'vp9': 'VP9/Opus'}
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), partial(Srv, directory=str(W)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
ALL = {}
try:
    with sync_playwright() as p:
        for name in MEDIA:
            ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server',
                                                     # AudioWorklet braucht einen sicheren Kontext (nur Messhilfe, ändert keinen Kadri-Pfad)
                                                     '--unsafely-treat-insecure-origin-as-secure=' + B.rstrip('/')])
            try:
                ALL[name] = run(ctx, name)
            finally:
                ctx.close()
finally:
    srv.shutdown()
print('TABELLE Medium | Phase | Paare | Median Ton−Bild ms | Spanne ms | Kadri − Referenz ms', flush=True)
for name, res in ALL.items():
    meas('AV ' + name, **res)
    ref = [res.get('ref_start', {}).get('median'), res.get('ref_seek', {}).get('median')]
    ref = [x for x in ref if x is not None]
    base = statistics.median(ref) if ref else None
    for ph in ('ref_start', 'ref_seek', 'kadri_start', 'kadri_seek', 'kadri_reopen'):
        x = res.get(ph) or {}
        print('TABELLE %s | %s | %s | %s | %s | %s' % (LABEL[name], ph, x.get('n'), x.get('median'), x.get('spread'),
                                                    '–' if ph.startswith('ref') or base is None or x.get('median') is None else round(x['median'] - base, 1)), flush=True)
    if base is None:
        invalid('%s: native Referenz nicht messbar' % LABEL[name], res.get('ref_start'))
        continue
    for ph, label in (('kadri_start', 'Start'), ('kadri_seek', 'nach „10 s vor“'), ('kadri_reopen', 'nach Wiederöffnen')):
        x = res.get(ph)
        if not x:
            continue
        check('%s Bild-Ton-Gleichlauf %s: |Kadri − native Referenz| ≤ 45 ms (Median, %d Paare)' % (LABEL[name], label, x['n']),
              x['n'] >= 4 and x['median'] is not None and abs(x['median'] - base) <= 45, dict(kadri=x['median'], ref=base, raw=x['raw'], err=x['err']))
shutdown()
done()
raise SystemExit(exit_code())
