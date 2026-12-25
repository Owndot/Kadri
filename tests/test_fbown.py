# Facebook mit EIGENEM Player: Die fertige MP4 wird nur genommen, wenn sie sicher zum laufenden Video
# gehört (gleiche Video-ID wie die gerade geladenen Stücke). Sonst – und wenn ihre Länge nicht passt – wird gespiegelt.
# Nachgebaut wie der Reels-Feed: vier Reels werden vorgeladen, eines (A) läuft und lädt Stück für Stück nach.
import os, time, json, base64, subprocess, tempfile
from common import *

CLIP30 = open(WEB + '/clip_mse.webm', 'rb').read()   # gleich lang wie das laufende Video (30 s)
CLIP60 = open(WEB + '/clip.webm', 'rb').read()       # anderes Video (60 s)
R4 = ['4492197337662979', '2124988348408949', '1589423489311856', '1021815134245564']
A = R4[0]
def efg(d): return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
Q = {'res': 720}   # Qualität der fertigen MP4 (laut Facebook-Kennung); das laufende Video ist 320×180
def prog(a): return 'https://scontent-ber1-1.xx.fbcdn.net/o1/v/t2/f2/m367/' + a + '.mp4?efg=' + efg({'vencode_tag': 'xpv_progressive.FACEBOOK..C3.%d.progressive_h264-basic-gen2_%dp' % (Q['res'], Q['res']), 'xpv_asset_id': a})
def seg(a, n): return 'https://scontent-ber1-1.xx.fbcdn.net/o1/v/t2/f2/m69/' + a + '_%d.mp4?bytestart=%d&efg=' % (n, n * 1000) + efg({'vencode_tag': 'dash_h264_' + ('video' if n % 2 else 'audio'), 'xpv_asset_id': a})
def page(order, plain=False):
    if state.get('feed') and not plain:   # Startseite: ein Beitrag mit genau einem Video, seine Stücke wurden schon vor dem Öffnen geladen
        return page(order, True).replace('<div id="list">', '<div id="list" hidden>').replace(
            '<div id="player">', '<div id="player" data-video-url="%s" data-store=\'{"videoID":"%s"}\'>' % (prog(A).replace('&', '&amp;'), A))
    reels = ''.join('<div class="reel" data-video-url="%s" data-store=\'{"videoID":"%s"}\'></div>' % (prog(a).replace('&', '&amp;'), a) for a in R4)
    return '''<!doctype html><html><head><title>Reels</title></head><body style="margin:0">
<div id="list">%s</div>
<div id="player"><video id=v muted playsinline style="width:100%%;display:block"></video></div>
<script>
const nc = (u) => fetch(u, { mode: 'no-cors' }).catch(() => {});
const R4 = %s, SEG = {}; R4.forEach((a) => SEG[a] = %s[a]);
const w = (ms) => new Promise(r => setTimeout(r, ms));
(async () => {
  const v = document.getElementById('v');
  const ms = new MediaSource(); v.src = URL.createObjectURL(ms);
  await new Promise(r => ms.addEventListener('sourceopen', r, { once: true }));
  const sv = ms.addSourceBuffer('video/webm; codecs="vp8"'), sa = ms.addSourceBuffer('audio/webm; codecs="opus"');
  const V = new Uint8Array(await (await fetch('/data/mse_v.webm')).arrayBuffer()), Au = new Uint8Array(await (await fetch('/data/mse_a.webm')).arrayBuffer());
  const N = 8; let k = 0;
  const app = (sb, buf, i) => new Promise((r) => { sb.addEventListener('updateend', r, { once: true }); sb.appendBuffer(buf.slice(Math.floor(buf.length * i / N), Math.floor(buf.length * (i + 1) / N))); });
  const feed = async () => { if (k >= N) return; await app(sv, V, k); await app(sa, Au, k); k++; };
  await feed(); v.play().catch(() => {});
  const idx = {}; R4.forEach((a) => idx[a] = 0);
  for (const st of %s) {
    if (st[0] === 'wait') { await w(st[1]); continue; }
    const a = R4[st[0]];
    for (let i = 0; i < st[1]; i++) { nc(SEG[a][idx[a]++]); await w(st[2]); }
    if (st[3]) { await w(250); await feed(); }
  }
  window.__ready = true;
})();
</script></body></html>''' % (reels, json.dumps(R4), json.dumps({a: [seg(a, n) for n in range(30)] for a in R4}), json.dumps(order))
PLAYING = [[1, 6, 25, 0], [2, 6, 25, 0], [3, 7, 25, 0], ['wait', 1500],
           [0, 1, 10, 1], ['wait', 400], [3, 2, 30, 0], ['wait', 400], [0, 1, 10, 1], ['wait', 300], [1, 2, 30, 0], ['wait', 500], [0, 1, 10, 1], ['wait', 400],
           [0, 1, 10, 1], ['wait', 350], [2, 1, 30, 0], ['wait', 450], [0, 1, 10, 1], ['wait', 400]]
PRELOAD_ONLY = [[1, 6, 25, 0], [2, 6, 25, 0], [3, 7, 25, 0], ['wait', 600]]   # nur vorgeladen – unklar, was läuft
# Reel als gewöhnliche Datei im Element (ohne eigenen Datenstrom), mit und ohne Lesefreigabe
def fileq(co): return '''<!doctype html><title>Reels</title><body style="margin:0"><video id=v playsinline muted autoplay loop %s style="width:100%%;display:block" src="https://scontent-ber1-1.xx.fbcdn.net/o1/v/t2/f2/m412/einzeln.mp4?efg=abc"></video><script>setTimeout(() => { window.__ready = true; }, 1500)</script>''' % co
MP4 = open(os.path.join(os.environ['FIXTURE_MEDIA'], 'clip.mp4'), 'rb').read() if os.environ.get('FIXTURE_MEDIA') else None
state = {'order': PLAYING, 'clip': CLIP30}
def fb(route):
    u = route.request.url
    if '/reel/' in u and 'co' in state: route.fulfill(status=200, content_type='text/html', body=fileq(state['co']))
    elif '/reel/' in u: route.fulfill(status=200, content_type='text/html', body=page(state['order']))
    elif '/data/mse_' in u: route.fulfill(status=200, content_type='video/webm', body=open(WEB + '/' + u.split('/data/')[1], 'rb').read())
    else: route.fulfill(status=404, body='')
def cdn(route):
    u = route.request.url
    if '/m69/' in u: route.fulfill(status=200, content_type='video/mp4', body=b'x' * 4000); return
    if '/m412/' in u:
        a, _, z = route.request.headers.get('range', 'bytes=0-')[6:].partition('-'); a = int(a or 0); n = len(MP4); z = min(int(z) if z else n - 1, n - 1); state['net'] = state.get('net', 0) + 1
        route.fulfill(status=206, content_type='video/mp4', body=MP4[a:z + 1], headers=dict({'Content-Range': 'bytes %d-%d/%d' % (a, z, n), 'Accept-Ranges': 'bytes'}, **({'Access-Control-Allow-Origin': '*'} if state['co'] else {}))); return
    state.setdefault('files', []).append(u.split('/')[-1].split('?')[0])
    data = state['clip']; rg = route.request.headers.get('range', ''); n = len(data)
    if rg.startswith('bytes='):
        a, _, z = rg[6:].partition('-'); a = int(a or 0); z = min(int(z) if z else n - 1, n - 1)
        route.fulfill(status=206, content_type='video/webm', body=data[a:z + 1], headers=dict({'Content-Range': 'bytes %d-%d/%d' % (a, z, n), 'Accept-Ranges': 'bytes'}, **state.get('cors', {})))
    else: route.fulfill(status=200, content_type='video/webm', body=data, headers={'Accept-Ranges': 'bytes'})

def vp9(data):
    with tempfile.TemporaryDirectory() as d:
        with open(d + '/a.webm', 'wb') as f: f.write(data)
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', d + '/a.webm', '-c:v', 'libvpx-vp9', '-deadline', 'realtime',
                        '-cpu-used', '8', '-g', '30', '-c:a', 'copy', d + '/b.webm'], check=True)
        return open(d + '/b.webm', 'rb').read()

def run(pg):
    pg.goto('https://m.facebook.com/reel/1874944457203372/')
    pg.wait_for_function('window.__ready', timeout=40000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }'); time.sleep(0.8)
    pg.wait_for_function('() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot.querySelector("button[aria-label=\'Im Videoplayer öffnen\']"); }', timeout=15000)
    pg.evaluate('() => %s.querySelector("button[aria-label=\'Im Videoplayer öffnen\']").click()' % R)
    pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && (v.srcObject || v.closest(".direct") || (v.currentSrc && v.readyState >= 1)); }' % R, timeout=20000)
    time.sleep(1.5)
    return pg.evaluate('''() => { const r = %s, v = r.querySelector(".vv"), b = r.querySelector("button[aria-label='Bild-in-Bild']");
        return { mirror: !!v.srcObject, src: v.currentSrc || "", dur: Math.round(v.duration), pip: b ? getComputedStyle(b).display !== "none" : false, vnopip: v.disablePictureInPicture }; }''' % R)

# Spulen auf der Leiste: Leiste festhalten und ziehen, dann schauen, ob die Vorschau ein Bild hat (oder nur die Zeit).
# Gespiegelt springt das Video der Seite selbst mit; die kleine Vorschau ist eine Kopie davon. Ein Bild gilt nur, wenn es
# genau das des laufenden Videos ist (Pixelvergleich mit dem Element der Seite) und Kadri dafür keine Datei geholt hat.
SAME = '''() => { const r = %s, c = r.querySelector(".vprev canvas"), v = document.getElementById("v");
  const px = (s) => { const k = document.createElement("canvas"); k.width = 32; k.height = 18; const g = k.getContext("2d"); g.drawImage(s, 0, 0, 32, 18); return g.getImageData(0, 0, 32, 18).data; };
  const a = px(c), b = px(v); let d = 0; for (let i = 0; i < a.length; i++) d += Math.abs(a[i] - b[i]); return [+(d / a.length).toFixed(1), v.currentTime, v.paused]; }''' % R
POS = '() => { const v = document.getElementById("v"); return [v.currentTime, v.paused]; }'
# Welche Stelle des Reels zeigt das Vorschaubild? Ein zweites Element mit denselben Daten der Testseite (nicht Kadri) spielt
# jede halbe Sekunde ab; am ähnlichsten muss die Fingerstelle sein (Vorschau bis 1 s daneben erlaubt).
WHERE = '''async () => { const r = %s, c = r.querySelector(".vprev canvas");
  const px = (s) => { const k = document.createElement("canvas"); k.width = 64; k.height = 36; const g = k.getContext("2d"); g.drawImage(s, 0, 0, 64, 36); return g.getImageData(0, 0, 64, 36).data; };
  const a = px(c), x = document.createElement("video"); x.muted = true; x.src = URL.createObjectURL(await (await fetch("/data/mse_v.webm")).blob());
  await new Promise((f) => { x.onloadeddata = f; }); let best = [1e9, -1];
  for (let t = 0.25; t < x.duration - 0.3; t += 0.5) { x.currentTime = t; await new Promise((f) => { x.onseeked = f; }); await new Promise((f) => setTimeout(f, 60));
    const b = px(x); let d = 0; for (let i = 0; i < a.length; i++) d += Math.abs(a[i] - b[i]); if (d < best[0]) best = [d, t]; }
  return best[1]; }''' % R
def scrub_img(pg, cmp=True):
    pg.evaluate('() => %s.querySelector(".vp").classList.add("ctl")' % R); time.sleep(0.3)
    x, y, w = pg.evaluate('() => { const r = %s.querySelector(".vbar").getBoundingClientRect(); return [r.left, r.top + r.height / 2, r.width]; }' % R)
    t0 = pg.evaluate(POS)[0]; pg.mouse.move(x + 0.1 * w, y); pg.mouse.down(); pg.mouse.move(x + 0.5 * w, y, steps=4)
    img = False; same = None; n0 = len(state.get('files', []))
    for i in range(30):
        time.sleep(0.2); pg.mouse.move(x + (0.5 + 0.004 * (i % 2)) * w, y)
        img = pg.evaluate('() => { const p = %s.querySelector(".vprev"); return p.classList.contains("on") && p.classList.contains("img") && !p.classList.contains("stale"); }' % R)   # (abgedunkelt = noch das vorige Bild)
        if img: break
    noimg = pg.evaluate('() => %s.querySelector(".vprev").classList.contains("noimg")' % R)
    if img and cmp: time.sleep(0.6); same = pg.evaluate(SAME); same[0] = pg.evaluate(WHERE)
    pg.mouse.move(x + 0.5 * w, y - 200, steps=4); pg.mouse.up(); time.sleep(0.8)   # nach oben weg = abbrechen
    return img, noimg, same, t0, pg.evaluate(POS), len(state.get('files', [])) - n0

with sync_playwright() as p:
    ctx, sw, udir = launch(p)
    ctx.route('https://m.facebook.com/**', fb)
    ctx.route('https://scontent-ber1-1.xx.fbcdn.net/**', cdn)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    # VP8 ohne lesbares Content-Range erlaubt nur Spiegelung. Der Probeversuch muss A gelten.
    s1 = run(pg)
    check('Facebook: ausschließlich A geprüft, VP8 ohne Bereichsfreigabe gespiegelt',
          s1['mirror'] and set(state.get('files', [])) == {A + '.mp4'}, s1)
    check('… Bild-in-Bild möglich (Knopf da, nicht gesperrt)', s1['pip'] and s1['vnopip'] is False, s1)
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
    # 1b) Positiver Fall: dieselben Bilder als VP9 mit lesbarem Content-Range → eigener Player, nur A
    state.update(clip=vp9(CLIP30), files=[], cors={'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'Content-Range, Accept-Ranges'})
    s1b = run(pg)
    check('… VP9 mit Bereichsfreigabe → eigener Player, ausschließlich A',
          not s1b['mirror'] and s1b['src'].startswith('blob:') and set(state['files']) == {A + '.mp4'}, s1b)
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
    del state['cors']
    # 2) MP4 hat die falsche Länge (anderes Video) → spiegeln
    state['clip'] = CLIP60
    s2 = run(pg)
    check('… MP4 mit anderer Länge → spiegeln statt falsches Video', s2['mirror'], s2)
    check('… auch beim Spiegeln Bild-in-Bild (Schild)', s2['pip'], s2)
    i2 = scrub_img(pg)
    # i[2] = [Stelle, die das Vorschaubild zeigt, Stelle des großen Bildes, angehalten]
    right = lambda i: i[0] and not i[1] and abs(i[2][0] - i[2][1]) <= 1.3 and 13 < i[2][1] < 17 and i[2][2] and i[5] == 0
    back = lambda i: abs(i[4][0] - i[3]) < 3
    check('… Vorschau beim Spulen: Bild des laufenden Reels, nichts aus der falschen MP4, kein Abruf', right(i2), i2)
    check('… Abbrechen führt zurück an die alte Stelle', back(i2), i2)
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
    # 2b) MP4 unschärfer als das, was Facebook gerade zeigt (144p < 180p) → spiegeln (Qualität zuerst)
    Q['res'] = 144; state['clip'] = CLIP30   # (richtige Länge – gespiegelt wird nur wegen der Schärfe)
    s2b = run(pg)
    check('… MP4 unschärfer als das laufende Video → spiegeln (Qualität zuerst)', s2b['mirror'], s2b)
    i2b = scrub_img(pg)
    check('… auch hier das Bild des laufenden Reels ohne Abruf', right(i2b) and back(i2b), i2b)
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
    Q['res'] = 720
    # 3) nur Vorgeladenes, unklar was läuft → spiegeln
    state['clip'] = CLIP30; state['order'] = PRELOAD_ONLY
    s3 = run(pg)
    check('… unklar, welches Video läuft → spiegeln', s3['mirror'], s3)
    i3 = scrub_img(pg)
    # (diese Seite liefert ihrem Video die gesuchte Stelle nie: es bleibt beim abgedunkelten letzten Bild des laufenden Reels)
    check('… und kein Vorschaubild geraten (vier Reels rundherum)', not i3[0] and i3[5] == 0 and back(i3), i3)
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
    # 4) Startseite: Beitrag mit genau einem Video, nichts mehr im Netz (schon vorher geladen) → gespiegelt, aber
    #    keine spekulative Vorschau aus der MP4 des Beitrags
    state['feed'] = True; state['order'] = [['wait', 300]]
    s4 = run(pg)
    check('Startseite: unsicher → spiegeln', s4['mirror'], s4)
    i4 = scrub_img(pg)
    check('… keine spekulative Vorschau aus der Beitragsdatei', not i4[0] and i4[5] == 0 and back(i4), i4)
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
    # 4b) dieselbe Lage, aber die MP4 ist ein anderes Video (andere Länge) → nichts daraus
    state['clip'] = CLIP60
    s4b = run(pg)
    i4b = scrub_img(pg)
    check('… MP4 des Beitrags mit anderer Länge → kein Bild daraus', s4b['mirror'] and not i4b[0] and i4b[5] == 0, [s4b, i4b])
    pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
    # 5) Das Reel ist eine einzelne Datei. Gespiegelt ließe es sich nur ansehen → Bedienung am Original, mit Vorschau, Pause
    #    und Spulen; nach dem Schließen gehört das Video wieder der Seite.
    for co in ('', 'crossorigin') if MP4 else ():
        state['co'] = co; lab = 'Einzelne Datei %s Lesefreigabe: ' % ('mit' if co else 'ohne')
        s5 = run(pg); d5 = pg.evaluate('() => %s.querySelector(".vp").dataset.direct' % R)
        check(lab + 'volle Bedienung statt nur ansehen', not s5['mirror'] and d5 == 'voll', [s5, d5])
        n5 = state['net']; i5 = scrub_img(pg, False)
        check(lab + 'Vorschaubild beim ersten Ziehen, Abbrechen führt zurück', i5[0] and back(i5), [i5, state['net'] - n5])
        pg.evaluate('() => { const r = %s; r.querySelector(".vp").classList.add("ctl"); r.querySelector("button[aria-label=Wiedergabe]").click(); }' % R); time.sleep(0.5)
        a5 = pg.evaluate(POS); time.sleep(0.5); b5 = pg.evaluate(POS)
        check(lab + 'Pause wirkt', a5[1] and a5 == b5, [a5, b5])
        pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R); time.sleep(0.8)
        check(lab + 'nach dem Schließen gehört das Video der Seite', pg.evaluate('() => { const v = document.getElementById("v"); return v.isConnected && !v.hasAttribute("popover") && v.loop; }'))
    check('keine Fehler der Seite', not errs, errs)
    ctx.close()
shutdown()
done()
