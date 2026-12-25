"""Vorschaubilder bei Streams (src/128 HlsPeek): dieselben Bilder auf jedem Weg, geprüft am Bildinhalt (je 10 s eine Farbe).

Formen: TS · TS mit langen Stücken (10 s) · fragmentierte MP4 · Server ohne Teilbereiche · ohne
CORS-Freigabe (Hintergrundleser) · AES-128 (Ersatzweg hls.js, hier werden keine Einzelbilder gelesen) · Stücke mit falscher Endung.
  FORM=ts,aes   einzelne Formen"""
import re, sys
src = open(__file__.replace('test_preview_hls_ext', 'test_preview_speed_ext')).read().split("srv = http.server.ThreadingHTTPServer")[0]
exec(src)
FORMS = [x for x in os.environ.get('FORM', '').split(',') if x] or ['ts', 'lang', 'fmp4', 'norange', 'nocors', 'aes', 'png']
H = TMP / 'formen'


def forms():
    if (H / 'fertig').exists():
        return
    H.mkdir(exist_ok=True); lo, hi = str(TMP / 'low.mp4'), str(TMP / 'f.mp4')
    key = H / 'key.bin'; key.write_bytes(bytes(range(16))); (H / 'ki').write_text('key.bin\n%s\n' % key)
    opt = {'ts': [], 'lang': ['-hls_time', '12'], 'fmp4': ['-hls_segment_type', 'fmp4'], 'bytes': ['-hls_flags', 'single_file'], 'aes': ['-hls_key_info_file', str(H / 'ki')]}
    for n, o in opt.items():
        for q, f in (('l', lo), ('h', hi)):
            pre = [] if n != 'fmp4' else ['-hls_fmp4_init_filename', '%s_%s_init.mp4' % (n, q)]
            ff('-i', f, '-c', 'copy', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'vod', *o, *pre,
               '-hls_segment_filename', str(H / ('%s_%s%s' % (n, q, '.ts' if n == 'bytes' else '%d.m4s' if n == 'fmp4' else '%d.ts'))), str(H / ('%s_%s.m3u8' % (n, q))))
    for n in opt:
        (H / (n + '.m3u8')).write_text('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=320000,RESOLUTION=320x180\n%s_l.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=1000000,RESOLUTION=640x360\n%s_h.m3u8\n' % (n, n))
    (H / 'fertig').touch()


forms()


class S2(Srv):
    def do_GET(self):
        p = self.path.split('?')[0].strip('/').split('/')
        if p[0] == 'page':
            # (Ton an: am stummen Video erscheint kein Knopf)
            tag = '<video id=v src="%s/s/%s/%s" autoplay playsinline style="width:360px;height:202px"></video>' % (CDN, p[1], (p[1] if p[1] not in ('norange', 'nocors', 'png') else 'ts') + '.m3u8')
            return self.out(200, ('<!doctype html><meta name=viewport content="width=device-width"><title>Formen</title><body style="margin:0"><div style="height:50px"></div>' + tag).encode(), 'text/html; charset=utf-8')
        if p[0] != 's' or not (H / p[-1].replace('.png', '.ts')).exists():
            return self.out(404)
        form, leaf = p[1], p[-1]; native = self.headers.get('Sec-Fetch-Dest', '') in ('video', 'audio'); rg = self.headers.get('Range', '')
        LOG.append(dict(t=time.time(), leaf=leaf, native=native, range=rg, cookie=self.headers.get('Cookie', '')))
        body = (H / leaf.replace('.png', '.ts')).read_bytes(); ct = {'m3u8': 'application/vnd.apple.mpegurl', 'png': 'image/png', 'bin': 'application/octet-stream'}.get(leaf.rsplit('.', 1)[1], 'video/mp2t')
        if form == 'png' and leaf.endswith('.m3u8'):
            body = body.replace(b'.ts', b'.png')
        if not rg or form == 'norange' and not leaf.endswith('.m3u8'):
            return self.out(200, body, ct, slow=True)
        a, _, z = rg[6:].partition('-'); a = int(a); z = min(int(z) if z else len(body) - 1, len(body) - 1)
        if a >= len(body):
            return self.out(416)
        self.out(206, body[a:z + 1], ct, [('Accept-Ranges', 'bytes'), ('Content-Range', 'bytes %d-%d/%d' % (a, z, len(body)))], True)

    def end_headers(self):   # Freigabe wie bei üblichen Stream-Servern: ohne Expose für Content-Range
        if '/s/nocors/' not in self.path:
            self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()


def form(ctx, name):
    pg = ctx.new_page()
    if os.environ.get('SPEED_CON'):
        pg.on('console', lambda m: print('  ', m.text[:200]))
    pg.goto(SITE + '/page/' + name)
    try:
        pg.wait_for_function('() => v.readyState > 2 || v.error', timeout=15000); n0 = len(LOG)
        real_tap(pg); pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".vp"); return !!w && getComputedStyle(w).display !== "none"; }', timeout=15000)
        k = "document.querySelector('[data-kadri-test]').shadowRoot"
        pg.wait_for_function('() => { const x = %s.querySelector(".vv"); return x && x.readyState > 2 && x.currentTime > 0.3; }' % k, timeout=20000)
        pg.evaluate(WATCH); f = Finger(ctx, pg); show_ctl(pg); x0, x1, y = bar_box(pg); X = lambda t: x0 + 7 + (x1 - x0 - 14) * t / D
        f.ev('touchStart', X(8), y); res = []; at = 8
        for t in (127, 248, 63, 191):
            for i in range(1, 5):
                f.ev('touchMove', X(at + (t - at) * i / 4), y); time.sleep(0.015)
            at = t; t0 = pg.evaluate('() => performance.now()'); end = time.time() + 5; good = None; w = []
            while time.time() < end and good is None:
                pg.wait_for_timeout(40); w = pg.evaluate('(t) => window.__w.filter((x) => x[0] > t)', t0 - 5)
                good = next((x for x in w if x[1] >= 0 and abs(x[1] - t) < 5.1 and x[2] is not None and right(x[2], x[1])), None)
            bad = [x[1:3] for x in w if x[1] >= 0 and x[2] is not None and not right(x[2], x[1])]
            res.append((t, good and round(good[0] - t0), good and good[1], bad[:2]))
        main = pg.evaluate('() => %s.querySelector(".vv").currentTime' % k); f.ev('touchEnd')
        spiel = pg.wait_for_function('() => { const x = %s.querySelector(".vv"); return x.currentTime > 191.5 && x.currentTime < 215 && x.readyState > 2; }' % k, timeout=12000)
        E = [e for e in LOG[n0:] if not e['native']]; mode = pg.evaluate('() => { const w = %s.querySelector(".vp"); return w.classList.contains("direct") ? "direkt" : %s.querySelector(".vv").srcObject ? "gespiegelt" : "eigen"; }' % (k, k))
        print('MESSUNG %-8s %s, %s, %d Abrufe, davon Schlüssel %d, %d KB' % (name, mode, [r[:3] for r in res], len(E), sum(e['leaf'] == 'key.bin' for e in E), 0))
        check('%s: eigener Player' % name, mode == 'eigen', mode)
        check('%s: richtiges Bild an jeder nie gesehenen Stelle' % name, all(r[1] is not None for r in res), res)
        check('%s: nie ein Bild unter falscher Zeit' % name, not any(r[3] for r in res), res)
        check('%s: der Film selbst springt beim Ziehen nicht' % name, main < 60, main)
        check('%s: danach spielt der Film an der neuen Stelle' % name, bool(spiel))
        check('%s: ohne Cookies' % name, not any(e['cookie'] for e in E))
        kurz = [e for e in E if e['range'].startswith('bytes=0-') and e['leaf'].endswith(('.ts', '.png', '.m4s')) and int(e['range'][8:]) < 600000]
        if name == 'aes':
            check('aes: verschlüsselte Stücke werden nicht einzeln angelesen', not kurz, kurz[:3])
        elif name in ('ts', 'fmp4', 'png', 'lang'):
            check('%s: nur die Anfänge der Stücke gelesen' % name, len(kurz) >= 4, len(kurz))
    except Exception as e:
        check('%s Ablauf' % name, False, str(e).split('\n')[0][:200])
    finally:
        pg.close()


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), S2); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1,MAP *.kadri-b.test 127.0.0.1', '--no-proxy-server',
                                       '--unsafely-treat-insecure-origin-as-secure=' + ','.join((SITE, CDN))])
    for n in FORMS:
        form(ctx, n)
    ctx.close()
done()
