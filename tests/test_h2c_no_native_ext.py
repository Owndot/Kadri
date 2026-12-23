"""H2-C – N1–N8 gegen den kontrollierten MP4-Weg: kein von Kadri ausgelöster nativer Netzabruf, End-zu-Ende in der echten
Erweiterung. Abgeleitet aus tests/test_h2b_no_native_ext.py (dessen historische Ergebnisse unverändert bleiben).

Was sich gegenüber h2b ändert und warum:
  * Zuordnung je Anfrage über Fetch-Metadaten statt über den Origin-Kopf: Kadris kontrollierte Bereichsabrufe derselben
    Origin tragen (wie jeder fetch-GET gleicher Herkunft) KEINEN Origin-Kopf und sähen für h2b wie Elementabrufe aus.
    Die Prüforigins gelten per Startschalter als sicherer Kontext, damit Chromium Sec-Fetch-Dest/-Site sendet:
      native  Sec-Fetch-Dest video/audio (Element)      probe-ext  Skriptabruf aus dem Hintergrund (Sec-Fetch-Site none)
      probe-own  Skriptabruf bytes=0-4095 der Seite      ctl  übrige Skriptabrufe (kontrollierte Bereichsabrufe)
      resolve  bytes=0-1                                   ohne Kennung: unklar (nie geraten)
  * P: die Seite hält ihr Video beim Tipp an – Kadri startet das Original weiterhin NICHT, spielt die gleiche-Origin-MP4
    aber jetzt selbst kontrolliert (blob:/MediaSource). Erwartung angepasst; Vorbedingung (Seite hat angehalten, Probe) bleibt.
  * V: damit der Spiegelpfad erreicht wird, liefert der Server den Bereichsabrufen 200 statt 206 (Range ignoriert) – der
    kontrollierte Weg lehnt ab, Kadri spiegelt die weiterlaufende Seite (Vorbedingung: gespiegelt, Ablehnung belegt).
  * H Schließen: Bedienung über echte Mausklicks (h2c_ui) statt trusted_tap/Testbau-Shadow (im Produktbau „verdeckt“).

Ursprüngliche Beschreibung (h2b):

Echter Chromium mit eingebautem HLS (canPlayType gemessen), ungepackte Erweiterung (KADRI_EXT: Test- oder Produktbau),
eigener Loopback-Server (Port 8795, *.kadri-a.test → 127.0.0.1, --no-proxy-server). Der Server trennt je Anfrage:
  probe-own   Abruf der Seite mit Origin (Kadris eigene Probe, auch hls.js)   probe-ext   angemeldete Probe (bytes=0-4095)
  resolve     2-Byte-Vorababruf                                                 hls-ctl     Init/Stücke über hls.js (mit Origin)
  native-*    jeder Abruf ohne Origin an eine Fall-Adresse (Elementabruf): media, redirect-native, hls-entry, hls-follow
  orig        Abrufe des Seitenoriginals (spielt vor dem Tipp eine eigene HLS-Liste mit eigenen Stücknamen)
Die Szenarien N1–N8 des Rollenprüfers (tests/test_h2n_native_roles_ext.py) laufen hier gegen die neue Entscheidung: Nach
dem echten Tipp entscheidet Kadri (Probe am Server sichtbar) – und darf KEINEN nativen Elementabruf an eine Fall-Adresse
auslösen, auch nicht an dieselbe Adresse (N6 Variante, N7 Stücke). Zuordnung belegt durch die Kontrolle ohne Kadri-Aktion
(K1/K7: dieselbe Seite, dieselbe Wartezeit, kein Tipp → das Original allein ruft keine Fall-Adresse nativ ab).
Zusätzlich:
  H   Positivkontrolle kontrolliertes HLS: Probe liest eine Medienliste → hls.js (MediaSource, src blob:) dekodiert;
      danach Schließen: das von Kadri angehaltene Original (Netzadresse) startet Kadri nicht wieder (Übergabe, src/260)
  P   die Seite hält ihr Video beim Tipp selbst an (gleiches Origin, Netzadresse): Kadri startet es nicht wieder (kein nativer
      Abruf, bleibt angehalten). Ein von vornherein angehaltenes Video ist per Tipp nicht erreichbar (Knopf nur an laufenden
      Videos, src/110 pickPlaying)
  V   gleiches Origin, eigener Weg abgelehnt: Kadri bedient das Original der Seite (Wiedergabe-Knopf hält es an, 10 s vor bleibt
      im geladenen Teil) – ohne einen einzigen Abruf auszulösen
Netzregeln: Medienabruf-Eingrenzung (Kennungen 900001–999999) in jedem Fall laufend abgefragt – erwartet immer 0
(kein Wiedergabeweg braucht sie, keine Sperre anderer Medien, nichts bleibt zurück).
Gegenprobe: Stand 638ba06 lädt nativ (N1 media, N6/N7 Folgeabrufe an derselben Adresse) → FAIL."""
import collections, http.server, json, os, threading, time
from pathlib import Path

from h2c_media import original_hls
from common import WEB, _cdp, _find, button_center, check, done, exit_code, guarded, invalid, launch, real_tap, shutdown, sync_playwright, trusted_tap
from h2c_ui import click as ui_click, ctlstats, kadri

PORT = 8797
H = 'http://cdn.kadri-a.test:%d/' % PORT
SITE = 'http://www.kadri-a.test:%d/' % PORT
SCOPE = (900001, 999999)
ONLY = set(x for x in os.environ.get('H2B_ONLY', '').split(',') if x)
web = Path(WEB)
CLIP = (web / 'clip.mp4').read_bytes()
# P verlangt kontrollierte Wiedergabe, daher muss bereits die Seite denselben
# Film als natives HLS spielen. Der alte 60-s-Stream widersprach dem 12-s-Clip.
PAUSED = original_hls(CLIP)
SEG = sorted(p.name for p in (web / 'hls2/a').glob('seg*.m4s'))
MASTER = '#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-STREAM-INF:BANDWIDTH=150000,RESOLUTION=320x180,CODECS="vp09.00.10.08,opus"\n%s\n'
LOG = []
ST = {}
LOCK = threading.Lock()
NATIVE = ('media/', 'redirect-native/', 'hls-entry/', 'hls-follow/', 'native-unknown/')

# Drehbuch wie im Rollenprüfer; zusätzlich page: 'autoplay' (Standard) | 'paused' (preload=none) | 'same' (Seite am Medien-Host)
CASES = {
    'K1': dict(probe={'a': 'mp4'}, native={'a': ['mp4']}, tap=False),
    'N1': dict(probe={'a': 'mp4'}, native={'a': ['mp4']}),
    'N2': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['302:b'], 'b': ['mp4']}),
    'N3': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['master:b'], 'b': ['pl']}),
    'N3b': dict(probe={'a': 'mp4'}, own403=True, native={'a': ['master:b'], 'b': ['pl']}),
    'N4': dict(probe={'a': 'mp4'}, native={'a': ['master:t'], 't': ['pl']}),
    'N5': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['302:b', 'pl'], 'b': ['master:a']}),
    'N6': dict(probe={'a': 'mp4'}, native={'a': ['master:a', 'master:a', 'pl']}),
    'N7': dict(probe={'a': 'mp4'}, native={'a': ['plself', 'plself', 'init', 'seg']}),
    'K7': dict(probe={'a': 'mp4'}, native={'a': ['plself', 'plself', 'init', 'seg']}, tap=False),
    'N8': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['302:b'], 'b': ['mp4']}),
    'H': dict(probe={'a': 'pl'}, native={'a': ['pl']}, close=True),
    'P': dict(probe={'a': 'mp4'}, native={'a': ['mp4']}, page='same', pause=True),
    'V': dict(probe={'a': 'mp4'}, native={'a': ['mp4']}, page='same', drive=True, ctl200=True),
}


def media_pl(base, init, seg):
    out, i = [], 0
    for line in (web / 'hls2/a/index.m3u8').read_text().splitlines():
        if line.startswith('#EXT-X-MAP'):
            out.append('#EXT-X-MAP:URI="%s"' % (base + init))
        elif line.startswith('seg'):
            out.append(base + seg(i)); i += 1
        else:
            out.append(line)
    return '\n'.join(out) + '\n'


class Srv(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def handle(self):
        try:
            super().handle()
        except OSError:   # vom Client abgebrochene Verbindung (Kadri bricht ab) – gewollt
            pass

    def log_message(self, *a):
        pass

    def send(self, data, typ='video/mp4', status=200, **hd):
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', typ)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Access-Control-Allow-Origin', '*')
        for k, v in hd.items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def mp4(self, data):
        r = self.headers.get('Range', '')
        if r.startswith('bytes='):
            x, _, y = r[6:].partition('-')
            lo = int(x or 0); hi = min(int(y) if y else len(data) - 1, len(data) - 1)
            return self.send(data[lo:hi + 1], status=206, **{'Content-Range': 'bytes %d-%d/%d' % (lo, hi, len(data)), 'Accept-Ranges': 'bytes'})
        return self.send(data)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/view':
            cid = self.path.split('?', 1)[1]
            cfg = CASES.get(cid.split('-')[0], {})
            body = ('<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><body style="margin:0">'
                    '<video id=v autoplay loop playsinline muted style="width:100%%;height:225px" src="%sc/%s/a.mp4"></video>' % (H, cid))
            if cfg.get('pause'):   # die Seite hält ihr Video bei jedem Tipp selbst an (Kadris Knopf: Ereignis steigt aus dem Shadow-DOM auf)
                body += '<script>window.pausedByPage = 0; document.addEventListener("pointerdown", () => { const v = document.getElementById("v"); if (!v.paused) { v.pause(); window.pausedByPage++; } }, true)</script>'
            return self.send(body.encode(), 'text/html')
        if not path.startswith('/c/'):
            return self.send(b'', 'text/plain', 404)
        _, _, cid, name = path.split('/', 3)
        key = name.split('.')[0]
        base = H + 'c/' + cid + '/'
        r = self.headers.get('Range', '')
        dest, site = self.headers.get('Sec-Fetch-Dest', ''), self.headers.get('Sec-Fetch-Site', '')
        kind = ('native' if dest in ('video', 'audio') else 'unklar' if dest != 'empty' else 'probe-ext' if site == 'none' else
                'resolve' if r == 'bytes=0-1' else 'probe-own' if r == 'bytes=0-4095' else 'ctl')
        with LOCK:
            st = ST.setdefault(cid, {'phase': 'pre', 'n': collections.Counter(), 'origin': None})
            phase = st['phase']
            rec = dict(cid=cid, phase=phase, kind=kind, key=key, range=r, t=time.time())
            LOG.append(rec)
        case = CASES.get(cid.split('-')[0], {})
        if key in ('orig',) or key.startswith('o-'):
            rec['role'] = 'orig'
            if case.get('pause') and name in PAUSED:
                return self.send(PAUSED[name], 'application/vnd.apple.mpegurl' if name.endswith('.m3u8') else 'video/mp4')
            if key == 'orig':
                return self.send(media_pl(base, 'o-init.mp4', lambda i: 'o-' + SEG[i]).encode(), 'application/vnd.apple.mpegurl')
            return self.send((web / 'hls2/a' / name[2:]).read_bytes())
        if phase == 'pre':
            rec['role'] = 'orig'
            if key == 'a' and kind == 'native':
                master = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=150000\n%s\n' if case.get('pause') else MASTER
                return self.send((master % (base + 'orig.m3u8')).encode())
            return self.send(b'', 'text/plain', 404)
        if kind == 'unklar':
            rec['role'] = 'unklar'
            return self.send(b'', 'text/plain', 404)
        if kind != 'native':
            if kind == 'ctl' and case.get('ctl200'):   # V: Range ignoriert → kontrollierter Weg lehnt ab → Spiegelpfad
                rec['role'] = 'ctl'; rec['served'] = '200'
                return self.send(CLIP)
            if key == 'init' or key.startswith('seg'):   # Init/Stücke über hls.js (mit Origin)
                rec['role'] = 'hls-ctl'
                return self.send((web / 'hls2/a' / name).read_bytes())
            rec['role'] = kind
            if kind == 'probe-own' and case.get('own403'):
                rec['served'] = '403'
                return self.send(b'', 'text/plain', 403)
            how = case.get('probe', {}).get(key, 'mp4' if kind != 'resolve' else '')
            if how.startswith('302:'):
                rec['served'] = '302'
                return self.send(b'', 'text/plain', 302, Location=base + how[4:] + '.mp4')
            if how == 'pl':
                rec['served'] = 'pl'
                return self.send(media_pl(base, 'init.mp4', lambda i: SEG[i]).encode())
            rec['served'] = 'mp4'
            return self.mp4(CLIP)
        if key == 'init' or key.startswith('seg'):
            with LOCK:
                rec['role'] = 'hls-follow'; rec['sub'] = 'segment'
                rec['addr'] = 'same' if st['origin'] == key else 'other'
            return self.send((web / 'hls2/a' / name).read_bytes())
        seq = case.get('native', {}).get(key)
        if not seq:
            with LOCK:
                rec['role'] = 'hls-follow' if st['origin'] is not None else 'native-unknown'
                rec['sub'] = 'other-target'; rec['addr'] = 'other'
            return self.send(b'', 'text/plain', 404)
        with LOCK:
            st['n'][key] += 1
            how = seq[min(st['n'][key], len(seq)) - 1]
            hls = how.startswith(('master:', 'pl')) or how in ('init', 'seg')
            if st['origin'] is None and hls:
                st['origin'] = key
                rec['role'] = 'hls-entry'
            elif st['origin'] is not None:
                rec['role'] = 'hls-follow'
                rec['addr'] = 'same' if key == st['origin'] else 'other'
                st['n']['follow@' + key] += 1
                first = key == st['origin'] and st['n']['follow@' + key] == 1
                rec['sub'] = ('reread' if first else 'variant' if how in ('pl', 'plself') or how.startswith('master:')
                              else 'segment' if how in ('init', 'seg') else how)
            else:
                rec['role'] = 'redirect-native' if how.startswith('302:') else 'media'
            rec['served'] = how
            n_seg = st['n'][key]
        if how.startswith('302:'):
            return self.send(b'', 'text/plain', 302, Location=base + how[4:] + '.mp4')
        if how.startswith('master:'):
            return self.send((MASTER % (base + how[7:] + '.mp4')).encode())
        if how == 'pl':
            return self.send(media_pl(base, 'init.mp4', lambda i: SEG[i]).encode())
        if how == 'plself':
            return self.send(media_pl('', base + key + '.mp4', lambda i: base + key + '.mp4').encode())
        if how == 'init':
            return self.send((web / 'hls2/a/init.mp4').read_bytes())
        if how == 'seg':
            return self.send((web / 'hls2/a' / SEG[(n_seg - 4) % len(SEG)]).read_bytes())
        return self.mp4(CLIP)


def meas(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def ui(pg):
    """Kadris Videoelemente und Hinweis (auch geschlossenes Shadow-DOM der Produktfassung) über CDP."""
    for _ in range(5):
        try:
            return _ui(pg)
        except Exception:
            time.sleep(0.2)
    return {}


def _ui(pg):
    s = _cdp(pg)
    root = s.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    out = {}
    for n in _find(root, lambda x: x.get('nodeName') in ('VIDEO', 'DIV'), []):
        a = n.get('attributes', [])
        cls = dict(zip(a[::2], a[1::2])).get('class', '').split()
        role = 'main' if 'vv' in cls and n['nodeName'] == 'VIDEO' else 'prev' if 'vpv' in cls else 'toast' if 'toast' in cls else ''
        if not role or role in out:
            continue
        obj = s.send('DOM.resolveNode', {'nodeId': n['nodeId']})['object']
        fn = ('function(){return {text:this.textContent||"",on:this.classList.contains("on")}}' if role == 'toast' else
              'function(){return {src:(this.getAttribute("src")||"").split(":")[0],obj:!!this.srcObject,w:this.videoWidth,t:this.currentTime,err:this.error?this.error.code:0}}')
        out[role] = s.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True, 'functionDeclaration': fn})['result']['value']
    return out


_OPT = {}


def rules(ctx, sw):
    pg = _OPT.get(id(ctx))
    if pg is None or pg.is_closed():
        pg = ctx.new_page()
        pg.goto('chrome-extension://%s/options.html' % sw.url.split('/')[2])
        _OPT[id(ctx)] = pg
    return sum(1 for r in pg.evaluate('() => chrome.declarativeNetRequest.getSessionRules()') if SCOPE[0] <= r['id'] <= SCOPE[1])


def roles(cid, since=0.0):
    c = collections.Counter()
    for e in LOG:
        if e['cid'] != cid or e['phase'] != 'live' or e['t'] < since:
            continue
        role = e.get('role', '?')
        c[('hls-follow/%s/%s/%s' % (e.get('addr'), e.get('sub'), e['key'])) if role == 'hls-follow' else '%s/%s' % (role, e['key'])] += 1
    return c


def hit_desc(pg, label):
    """Was der Treffertest an der Knopfstelle liefert (Diagnose bei „verdeckt“; nur Tag und Klassen)."""
    try:
        b = button_center(pg, label)
        if not b:
            return 'kein Knopf'
        s = _cdp(pg)
        hit = s.send('DOM.getNodeForLocation', {'x': int(b[0]), 'y': int(b[1]), 'includeUserAgentShadowDOM': False, 'ignorePointerEventsNone': True})
        d = s.send('DOM.describeNode', {'backendNodeId': hit['backendNodeId']})['node']
        a = d.get('attributes', [])
        chain = pg.evaluate('([x, y]) => { const h = document.querySelector("[data-kadri-test]"); let e = h && h.shadowRoot && h.shadowRoot.elementFromPoint(x, y); const o = []; while (e && o.length < 6) { o.push(e.tagName + "." + (e.className && e.className.baseVal === undefined ? e.className : "")); e = e.parentElement; } return o.join(" < "); }', [b[0], b[1]])
        return '%s.%s @%d,%d [%s]' % (d.get('nodeName'), dict(zip(a[::2], a[1::2])).get('class', ''), b[0], b[1], chain)
    except Exception as e:
        return 'Fehler ' + type(e).__name__


def pw_click(pg, label):
    """Echter Mausklick über Playwright (eigene Treffer- und Sichtprüfung; trusted_tap scheitert am SVG-Symbol in der
    Knopfmitte – CDP-Treffertest mit ignorePointerEventsNone liefert das darunterliegende Element)."""
    try:
        pg.locator('.vp button[aria-label="%s"]' % label).click(timeout=4000)
        return 'zugestellt'
    except Exception as e:
        return 'nicht zugestellt: ' + type(e).__name__


def ctl(pg):
    """Bedienleiste einblenden (Testbau: offenes Shadow-DOM; Produktbau: Mausbewegung über den Player)."""
    try:
        if pg.evaluate('() => { const h = document.querySelector("[data-kadri-test]"); const vp = h && h.shadowRoot && h.shadowRoot.querySelector(".vp"); if (vp) vp.classList.add("ctl"); return !!vp; }'):
            time.sleep(0.3); return
    except Exception:
        pass
    pg.mouse.move(300, 300); pg.mouse.move(320, 320); time.sleep(0.5)


def orig_state(pg):
    return pg.evaluate('() => { const v = document.getElementById("v"); return {paused: v.paused, rs: v.readyState, t: v.currentTime, wall: performance.now() / 1000, pausedByPage: window.pausedByPage}; }')


def run(ctx, sw):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto(SITE + 'view?K1-0')
    hls = pg.evaluate('() => document.createElement("video").canPlayType("application/vnd.apple.mpegurl")')
    meas('Browser', nativeHls=hls)
    cdp = ctx.new_cdp_session(pg)
    cdp.send('Network.enable')
    urls, blocked = {}, []
    cdp.on('Network.requestWillBeSent', lambda e: urls.__setitem__(e['requestId'], e['request']['url']))
    cdp.on('Network.loadingFailed', lambda e: blocked.append((urls.get(e['requestId'], ''), e.get('type'), e.get('blockedReason') or '', e.get('errorText') or '')))
    res = {}
    for i, case in enumerate([c for c in CASES if not ONLY or c in ONLY]):
        cfg = CASES[case]
        cid = '%s-%d-%d' % (case, i, int(time.time() * 1000) % 100000)
        ST[cid] = {'phase': 'pre', 'n': collections.Counter(), 'origin': None}
        pg.goto((H if cfg.get('page') == 'same' else SITE) + 'view?' + cid)
        pg.wait_for_function('document.getElementById("v").currentTime > 0.9', timeout=20000)
        pg.evaluate('document.getElementById("v").muted = false')
        with LOCK:
            ST[cid]['phase'] = 'live'
        t_live = time.time()
        del blocked[:]
        tapped = None
        if cfg.get('tap', True):
            tapped = real_tap(pg)
            if not tapped:
                invalid('%s: echter Tipp nicht zugestellt' % case)
                continue
        o_tap = orig_state(pg)
        max_rules, dec, seen = 0, False, {}
        t_end = time.time() + 10
        while time.time() < t_end:
            u = ui(pg)
            m = u.get('main') or {}
            if m.get('w', 0) > 0 and m.get('t', 0) > 0.3 and not dec:
                dec = True
                seen['mainSrc'] = m.get('src'); seen['mainObj'] = m.get('obj')
            t = u.get('toast') or {}
            if t.get('on') and t.get('text'):
                seen['toast'] = t['text']
            max_rules = max(max_rules, rules(ctx, sw))
            time.sleep(0.5)
        after = ui(pg)
        o_after = orig_state(pg)
        kk = kadri(pg)
        ctl_why = ' '.join(filter(None, [(kk.get('ind') or {}).get('text'), (kk.get('toast') or {}).get('text'), ctlstats(kk).get('why')]))
        drive = None
        if cfg.get('drive') and after.get('main'):
            o0 = orig_state(pg)
            ctl(pg)
            a1 = 'zugestellt' if ui_click(pg, 'Wiedergabe') else 'nicht zugestellt'
            time.sleep(0.8)
            o1 = orig_state(pg)
            ctl(pg)
            a2 = 'zugestellt' if ui_click(pg, '10 s vor') else 'nicht zugestellt'
            time.sleep(1.2)
            o2 = orig_state(pg)
            drive = dict(play=a1, skip=a2, before=o0, afterPlay=o1, afterSkip=o2, hit=hit_desc(pg, 'Wiedergabe') if a1 != 'zugestellt' else None)
        close = None
        if cfg.get('close') and dec:
            t_close = time.time()
            ctl(pg)
            c1 = 'zugestellt' if ui_click(pg, 'Schließen') else 'nicht zugestellt'
            time.sleep(4.0)
            oc = orig_state(pg)
            rca = roles(cid, t_close)
            close = dict(tap=c1, orig=oc, origRequestsAfter=sum(v for k, v in rca.items() if k.startswith('orig/')),
                         probesAfter=sum(v for k, v in rca.items() if k.startswith(('probe-own/', 'probe-ext/', 'resolve/'))))
        rc = roles(cid)
        bl = collections.Counter(u.split('/c/')[-1].split('/', 1)[-1] for u, ty, br, et in blocked if '/c/' + cid + '/' in u and ty == 'Media' and (br or 'BLOCKED_BY_CLIENT' in et))
        res[case] = dict(tapped=tapped, decoded=dec, seen=seen, maxScopeRules=max_rules, roles=dict(rc), blockedAttempts=dict(bl),
                         native={k: v for k, v in rc.items() if k.startswith(NATIVE)}, origAtTap=o_tap, origAfter=o_after,
                         mainAfter=after.get('main'), drive=drive, close=close, ctlWhy=ctl_why)
        meas(case, **res[case])
        pg.evaluate('() => { location.href = "about:blank"; }')
        time.sleep(0.8)
    verdict(res)


def verdict(res):
    k1, k7 = res.get('K1'), res.get('K7')
    for k in (k1, k7):
        if k:
            check('Kontrolle ohne Kadri-Aktion (%s): das Original allein ruft keine Fall-Adresse nativ ab, keine Eingrenzungsregeln' % ('K1' if k is k1 else 'K7'),
                  not k['native'] and k['maxScopeRules'] == 0, k)
    ctl = bool(k1 and not k1['native'])
    labels = [('N1', 'MP4 mit eigener Probe'), ('N2', 'Weiterleitung A → B'), ('N3', 'Audit pair'), ('N3b', 'angemeldeter Beleg, Variante B'),
              ('N4', 'Audit twin'), ('N5', 'Startadresse als Variante'), ('N6', 'Selbstbezug Master → Variante an derselben Adresse'),
              ('N7', 'Selbstbezug Medienliste → Stücke an derselben Adresse'), ('N8', 'Vorschau parallel zur Weiterleitungsquelle')]
    for case, label in labels:
        r = res.get(case)
        if not r:
            continue
        probed = any(k.startswith(('probe-own/', 'probe-ext/')) for k in r['roles'])
        decided = probed and (bool(r['seen'].get('toast')) or r['decoded'])   # Hinweis, Spiegelung oder eigene Wiedergabe
        guarded('%s %s: echter Tipp, Kadri entscheidet (Probe am Server) – 0 von Kadri ausgelöste native Abrufe (kein Element-, Varianten-, Stückabruf, auch nicht an derselben Adresse), 0 Eingrenzungsregeln, kein abgewiesener Versuch' % (case, label),
                not r['native'] and r['maxScopeRules'] == 0 and not r['blockedAttempts'], decided and ctl,
                dict(native=r['native'], rules=r['maxScopeRules'], blocked=r['blockedAttempts'], seen=r['seen']),
                why='Entscheidung nicht belegt (keine Probe bzw. kein Hinweis) oder Kontrolle K1 fehlt')
    h = res.get('H')
    if h:
        ctlhls = sum(v for k, v in h['roles'].items() if k.startswith('hls-ctl/'))
        check('H Positivkontrolle kontrolliertes HLS: hls.js über MediaSource (src blob:) dekodiert, Stücke nur über den bewachten Loader, 0 native Abrufe, 0 Eingrenzungsregeln',
              h['decoded'] and h['seen'].get('mainSrc') == 'blob' and ctlhls > 0 and not h['native'] and h['maxScopeRules'] == 0, h)
        c = h['close']
        guarded('H Schließen: das von Kadri angehaltene Original mit Netzadresse startet Kadri nicht wieder (bleibt angehalten, Zeit steht, keine weitere Probe)',
                bool(c) and c['orig']['paused'] and abs(c['orig']['t'] - h['origAfter']['t']) < 0.5 and c['probesAfter'] == 0, bool(c) and c.get('tap') == 'zugestellt' and h['origAfter']['paused'],
                c, why='Schließen nicht zugestellt oder Original vorher nicht angehalten')
    p = res.get('P')
    if p:
        guarded('P Original beim Tipp von der Seite angehalten (Netzadresse, gleiches Origin): Kadri startet es nicht – bleibt angehalten, Zeit steht, 0 native Abrufe; die MP4 spielt Kadri selbst kontrolliert (blob:)',
                p['origAtTap']['paused'] and p['origAfter']['paused'] and abs(p['origAfter']['t'] - p['origAtTap']['t']) < 0.5 and not p['native'] and p['decoded'] and p['seen'].get('mainSrc') == 'blob'
                and sum(v for k, v in p['roles'].items() if k.startswith('ctl/')) > 0,
                p['origAtTap'].get('pausedByPage') == 1 and any(k.startswith(('probe-own/', 'probe-ext/')) for k in p['roles']), p,
                why='Seite hat ihr Video beim Tipp nicht angehalten oder keine Probe')
    v = res.get('V')
    if v:
        d = v['drive']
        pre = bool(d) and not (v.get('mainAfter') or {}).get('src') and d['play'] == 'zugestellt' and d['skip'] == 'zugestellt' and 'Range ignoriert' in (v.get('ctlWhy') or '')
        guarded('V Original der Seite bedient: Wiedergabe-Knopf hält es an, „10 s vor“ bleibt im geladenen Teil, 0 native Abrufe',
                bool(d) and not d['before']['paused'] and d['afterPlay']['paused'] and 0 <= d['afterSkip']['t'] - d['afterPlay']['t'] <= 10.5 and not v['native'],
                pre, v, why='nicht im Direktmodus oder Bedienung nicht zugestellt')


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server',
                                           '--unsafely-treat-insecure-origin-as-secure=%s,%s' % (H[:-1], SITE[:-1])])
        try:
            run(ctx, sw)
        finally:
            ctx.close()
finally:
    srv.shutdown()
    shutdown()
done()
raise SystemExit(exit_code())
