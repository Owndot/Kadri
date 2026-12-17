"""H2-Korrektur – Rolle jedes nativen Abrufs nach einem geprüften Dateibeleg, End-zu-Ende in der echten Erweiterung.

Echter Chromium mit eingebautem HLS (canPlayType wird gemessen), ungepackte Erweiterung (KADRI_EXT: Test- oder Produktbau),
eigener Loopback-Server (Port 8793, *.kadri-a.test → 127.0.0.1, --no-proxy-server). Der Server entscheidet je Anfrage, was er
liefert, und zählt getrennt nach Rolle:
  probe-own   eigene Typprobe der Seite (Origin, Range bytes=0-4095)     probe-ext  angemeldete Typprobe (bytes=0-4095, ohne Origin)
  resolve     Kadris 2-Byte-Vorababruf                                    redirect   jede ausgelieferte Weiterleitung (je Rolle)
  media       nativer Elementabruf, beantwortet mit MP4-Bytes
  hls-entry   der erste native Abruf, den der Server mit einer HLS-Liste beantwortet (Ursprung = diese Adresse)
  hls-follow  jeder weitere native Abruf nach einer HLS-Antwort: reread (Liste erneut), variant (Medienliste), segment
              (Init/Stück); getrennt nach Adresse: same = der HLS-Ursprung selbst, other = jede andere Adresse
  orig        Stücke des Seitenoriginals (spielt vor dem Tipp eine eigene HLS-Liste: kein progressiver Mediencache)
Zusätzlich über CDP (Network) je Adresse die vom Browser abgelehnten Medienversuche (blockedReason): Sie belegen die Rolle
(der Browser hat eine Liste als Master bzw. Medienliste gelesen und wollte Varianten/Stücke laden), ohne dass Bytes flossen.

Fälle (je ein frischer Pfad, Zähler ab dem echten Tipp):
N1  MP4, eigene Probe – Positivkontrolle: dekodiert, Suchen (Range) funktioniert, 0 HLS-Abrufe, Regeln 1 Sperre + 1 Freigabe
N2  Weiterleitung A → B (Probe liest B) – Positivkontrolle: dekodiert; Freigabe genau einer Adresse
N3  Audit „pair“: Probe A → B (MP4); nativ liefert A einen Master mit Variante B, B eine Medienliste
N3b angemeldeter Beleg (Seitenprobe 403): nativ liefert A einen Master mit Variante B
N4  Audit „twin“: nativ liefert A einen Master mit einer anderen Variante T
N5  Startadresse wiederverwendet: Probe A → B; nativ liefert B einen Master mit Variante A
N6  Selbstbezug (Rest): nativ liefert A einen Master mit Variante A, danach Medienliste (Stücke anderswo)
N7  Selbstbezug (Rest): nativ liefert A eine Medienliste, deren Init und Stücke wieder A sind
N8  Vorschau parallel zu N2: Freigaben während Hauptplayer und Vorschau
Geprüft (PASS/FAIL) wird die zugesagte Grenze: kein nativer HLS-Folgeabruf an eine andere Adresse als den HLS-Ursprung
(N3–N7), dazu die Positivkontrollen. Folgeabrufe AN DER EINEN geladenen Adresse selbst (N6/N7, auch das Wiederlesen in N3)
sind die bekannte, technisch nicht unterscheidbare Restmenge: nur gemessen (MEAS), nie als bestanden gezählt – Bericht
H2-NATIVE-MEDIA-THROTTLE, offene Produktentscheidung. Gegenprobe: Stand 85cc6d0 ergibt N2 (zwei Freigaben), N3, N5 und N8 FAIL."""
import collections, http.server, json, os, socket, threading, time
from pathlib import Path

from common import WEB, _cdp, _find, check, done, exit_code, guarded, invalid, launch, real_tap, shutdown, sync_playwright

PORT = 8793
H = 'http://cdn.kadri-a.test:%d/' % PORT
SITE = 'http://www.kadri-a.test:%d/' % PORT
SCOPE = (900001, 999999)
ONLY = set(x for x in os.environ.get('H2N_ONLY', '').split(',') if x)
web = Path(WEB)
CLIP = (web / 'clip.mp4').read_bytes()
SEG = sorted(p.name for p in (web / 'hls2/a').glob('seg*.m4s'))
MASTER = '#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-STREAM-INF:BANDWIDTH=150000,RESOLUTION=320x180,CODECS="vp09.00.10.08,opus"\n%s\n'
LOG = []
ST = {}
LOCK = threading.Lock()

# Drehbuch je Fall: Antwort auf die eigene/angemeldete Probe und Folge der nativen Antworten je Adresse (letzte wiederholt sich)
#   'mp4' Datei · '302:x' Weiterleitung nach x · 'master:x' Master mit Variante x · 'pl' Medienliste (Init/Stücke eigene Namen)
#   'plself' Medienliste mit Init und Stücken an derselben Adresse · 'init'/'seg' Bytes · '403'
CASES = {
    'N1': dict(probe={'a': 'mp4'}, native={'a': ['mp4']}),
    'N2': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['302:b'], 'b': ['mp4']}),
    'N3': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['master:b'], 'b': ['pl']}),
    'N3b': dict(probe={'a': 'mp4'}, own403=True, native={'a': ['master:b'], 'b': ['pl']}),
    'N4': dict(probe={'a': 'mp4'}, native={'a': ['master:t'], 't': ['pl']}),
    'N5': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['302:b', 'pl'], 'b': ['master:a']}),
    'N6': dict(probe={'a': 'mp4'}, native={'a': ['master:a', 'master:a', 'pl']}),
    'N7': dict(probe={'a': 'mp4'}, native={'a': ['plself', 'plself', 'init', 'seg']}),
    'N8': dict(probe={'a': '302:b', 'b': 'mp4'}, native={'a': ['302:b'], 'b': ['mp4']}),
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
            page = ('<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><body style="margin:0">'
                    '<video id=v autoplay loop playsinline muted style="width:100%;height:225px" src="' + H + 'c/' + cid + '/a.mp4"></video>')
            return self.send(page.encode(), 'text/html')
        if not path.startswith('/c/'):
            return self.send(b'', 'text/plain', 404)
        _, _, cid, name = path.split('/', 3)
        key = name.split('.')[0]
        base = H + 'c/' + cid + '/'
        r = self.headers.get('Range', '')
        org = self.headers.get('Origin', '')
        kind = ('resolve' if r == 'bytes=0-1' else 'probe-own' if org.startswith('http') else
                'probe-ext' if r == 'bytes=0-4095' else 'native')
        with LOCK:
            st = ST.setdefault(cid, {'phase': 'pre', 'n': collections.Counter(), 'origin': None})
            phase = st['phase']
            rec = dict(cid=cid, phase=phase, kind=kind, key=key, range=r, t=time.time())
            LOG.append(rec)
        case = CASES.get(cid.split('-')[0], {})
        # vor dem Tipp: das Original spielt eine eigene HLS-Liste (eigene Stücknamen)
        if key in ('orig',) or key.startswith('o-'):
            rec['role'] = 'orig'
            if key == 'orig':
                return self.send(media_pl(base, 'o-init.mp4', lambda i: 'o-' + SEG[i]).encode(), 'application/vnd.apple.mpegurl')
            return self.send((web / 'hls2/a' / name[2:]).read_bytes())
        if phase == 'pre':
            rec['role'] = 'orig'
            if key == 'a' and kind == 'native':
                return self.send((MASTER % (base + 'orig.m3u8')).encode())
            return self.send(b'', 'text/plain', 404)
        if kind != 'native':
            rec['role'] = kind
            if kind == 'probe-own' and case.get('own403'):
                rec['served'] = '403'
                return self.send(b'', 'text/plain', 403)
            how = case.get('probe', {}).get(key, 'mp4' if kind != 'resolve' else '')
            if how.startswith('302:'):
                rec['served'] = '302'; rec['redirect'] = True
                return self.send(b'', 'text/plain', 302, Location=base + how[4:] + '.mp4')
            rec['served'] = 'mp4'
            return self.mp4(CLIP)
        # nativ: Init/Stücke unter eigenen Namen
        if key == 'init' or key.startswith('seg'):
            with LOCK:
                rec['role'] = 'hls-follow'; rec['sub'] = 'segment'
                rec['addr'] = 'same' if st['origin'] == key else 'other'
            return self.send((web / 'hls2/a' / name).read_bytes())
        seq = case.get('native', {}).get(key)
        if not seq:
            with LOCK:
                after = st['origin'] is not None
                rec['role'] = 'hls-follow' if after else 'native-unknown'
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
                first_at_origin = key == st['origin'] and st['n']['follow@' + key] == 1   # Chromium liest den Ursprung zuerst erneut
                rec['sub'] = ('reread' if first_at_origin else 'variant' if how in ('pl', 'plself') or how.startswith('master:')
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
        if how == '403':
            return self.send(b'', 'text/plain', 403)
        return self.mp4(CLIP)


def meas(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def player(pg):
    """Kadris Videoelemente (auch geschlossenes Shadow-DOM der Produktfassung) über CDP: main/prev → (Objekt, Zustand)."""
    for _ in range(5):
        try:
            return _player(pg)
        except Exception:
            time.sleep(0.2)
    return {}


def _player(pg):
    s = _cdp(pg)
    root = s.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    out = {}
    for n in _find(root, lambda x: x.get('nodeName') == 'VIDEO', []):
        a = n.get('attributes', [])
        cls = dict(zip(a[::2], a[1::2])).get('class', '').split()
        role = 'main' if 'vv' in cls else 'prev' if 'vpv' in cls else ''
        if not role:
            continue
        obj = s.send('DOM.resolveNode', {'nodeId': n['nodeId']})['object']
        out[role] = (obj['objectId'], s.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True,
                     'functionDeclaration': 'function(){return {src:this.getAttribute("src")||"",w:this.videoWidth,t:this.currentTime,err:this.error?this.error.code:0}}'})['result']['value'])
    return out


def call(pg, oid, fn):
    return _cdp(pg).send('Runtime.callFunctionOn', {'objectId': oid, 'returnByValue': True, 'awaitPromise': True, 'functionDeclaration': fn})['result'].get('value')


_OPT = {}


def rules(ctx, sw):
    pg = _OPT.get(id(ctx))
    if pg is None or pg.is_closed():
        pg = ctx.new_page()
        pg.goto('chrome-extension://%s/options.html' % sw.url.split('/')[2])
        _OPT[id(ctx)] = pg
    rs = [r for r in pg.evaluate('() => chrome.declarativeNetRequest.getSessionRules()') if SCOPE[0] <= r['id'] <= SCOPE[1]]
    return dict(block=sum(r['action']['type'] == 'block' for r in rs),
                allow=sorted(r['condition'].get('regexFilter', '').rstrip('$').replace('\\', '').split('/')[-1] for r in rs if r['action']['type'] == 'allow'))


def roles(cid):
    ent = [e for e in LOG if e['cid'] == cid and e['phase'] == 'live']
    c = collections.Counter()
    for e in ent:
        role = e.get('role', '?')
        if role == 'hls-follow':
            c['hls-follow/%s/%s/%s' % (e.get('addr'), e.get('sub'), e['key'])] += 1
        else:
            c['%s/%s' % (role, e['key'])] += 1
    return c


def run(ctx, sw):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto(SITE + 'view?N0-0')
    hls = pg.evaluate('() => document.createElement("video").canPlayType("application/vnd.apple.mpegurl")')
    meas('Browser', nativeHls=hls)
    if not hls:
        invalid('Browser spielt HLS nicht nativ – Rollenprüfung hier nicht aussagekräftig', hls)
        return
    cdp = ctx.new_cdp_session(pg)
    cdp.send('Network.enable')
    urls, blocked = {}, []
    cdp.on('Network.requestWillBeSent', lambda e: urls.__setitem__(e['requestId'], e['request']['url']))
    cdp.on('Network.loadingFailed', lambda e: blocked.append((urls.get(e['requestId'], ''), e.get('type'), e.get('blockedReason') or '', e.get('errorText') or '')))
    res = {}
    for i, case in enumerate([c for c in CASES if not ONLY or c in ONLY or c == 'N1']):   # (N1 = Positivkontrolle, immer)
        cid = '%s-%d-%d' % (case, i, int(time.time() * 1000) % 100000)
        ST[cid] = {'phase': 'pre', 'n': collections.Counter(), 'origin': None}
        pg.goto(SITE + 'view?' + cid)
        pg.wait_for_function('document.getElementById("v").currentTime > 0.9', timeout=20000)
        pg.evaluate('document.getElementById("v").muted = false')
        with LOCK:
            ST[cid]['phase'] = 'live'
        del blocked[:]
        if not real_tap(pg):
            invalid('%s: echter Tipp nicht zugestellt' % case)
            continue
        dec = False
        t_end = time.time() + 9
        while time.time() < t_end:
            p = player(pg).get('main', (None, {}))[1]
            if p.get('w', 0) > 0 and p.get('t', 0) > 0.3:
                dec = True
                break
            time.sleep(0.3)
        time.sleep(2.5)   # Vorschau wärmt 1,5 s nach loadedmetadata vor (src/230); Folgeabrufe abwarten
        el = player(pg)
        rl = rules(ctx, sw)
        seek = None
        if case == 'N1' and dec:
            oid = el['main'][0]
            n0 = sum(1 for e in LOG if e['cid'] == cid and e.get('role') == 'media')
            call(pg, oid, 'function(){ this.currentTime = Math.max(0, (this.duration || 10) - 3); return true; }')
            time.sleep(2.0)
            t = call(pg, oid, 'function(){ return this.currentTime }')
            seek = dict(t=round(t or 0, 1), mediaRequests=sum(1 for e in LOG if e['cid'] == cid and e.get('role') == 'media') - n0)
        bl = collections.Counter(u.split('/c/')[-1].split('/', 1)[-1] for u, ty, br, et in blocked if '/c/' + cid + '/' in u and ty == 'Media' and (br or 'BLOCKED_BY_CLIENT' in et))
        main = el.get('main', (None, {}))[1]
        prev = el.get('prev', (None, {}))[1]
        rc = roles(cid)
        res[case] = dict(decoded=dec, mainSrc=main.get('src', '').split('/')[-1], prevSrc=prev.get('src', '').split('/')[-1], rules=rl,
                         roles=dict(rc), blockedAttempts=dict(bl), seek=seek)
        meas(case, **res[case])
        pg.evaluate('() => { location.href = "about:blank"; }')
        time.sleep(0.8)
    verdict(res)


def follow(r, addr):
    return {k: v for k, v in r['roles'].items() if k.startswith('hls-follow/%s/' % addr)}


def verdict(res):
    n1, n2 = res.get('N1'), res.get('N2')
    if n1:
        check('N1 Positivkontrolle MP4: dekodiert, Suchen per Range spielt weiter, 0 HLS-Abrufe, Regeln 1 Sperre + 1 Freigabe (genau diese Adresse)',
              n1['decoded'] and n1['seek'] and n1['seek']['t'] > 1 and not any(k.startswith('hls') for k in n1['roles'])
              and n1['rules']['block'] == 1 and n1['rules']['allow'] == ['a.mp4'], n1)
    if n2:
        check('N2 Positivkontrolle Weiterleitung A → B (eigene Probe liest B): dekodiert', n2['decoded'], n2)
        guarded('N2 Weiterleitung: Freigabe genau EINER Adresse (1 Sperre + 1 Freigabe), keine nativen HLS-Abrufe', n2['rules']['block'] == 1 and
                len(n2['rules']['allow']) == 1 and not any(k.startswith('hls') for k in n2['roles']), n2['decoded'], n2['rules'], why='N2 dekodiert nicht')
    pos = bool(n1 and n1['decoded'])
    for case, label in (('N3', 'Audit pair (Variante = Weiterleitungsziel B)'), ('N3b', 'angemeldeter Beleg, Variante B'),
                        ('N4', 'Audit twin (andere Variante)'), ('N5', 'Startadresse A als Variante von B'),
                        ('N6', 'Selbstbezug Master → Variante an derselben Adresse'), ('N7', 'Selbstbezug Medienliste → Stücke an derselben Adresse')):
        r = res.get(case)
        if not r:
            continue
        entry = [k for k in r['roles'] if k.startswith('hls-entry/')]
        other, same = follow(r, 'other'), follow(r, 'same')
        meas(case + ' Restmenge an der geladenen Adresse (nicht unterscheidbar, offene Produktentscheidung)', same=same, entry=entry)
        guarded('%s %s: 0 native HLS-Folgeabrufe an einer anderen Adresse als dem HLS-Ursprung' % (case, label), not other,
                pos and bool(entry), dict(other=other, entry=entry, blocked=r['blockedAttempts']),
                why='Fall nicht erreicht (kein HLS-Ursprung beim Element) oder Positivkontrolle N1 fehlt')
    n8 = res.get('N8')
    if n8:
        guarded('N8 Vorschau parallel zur Weiterleitungsquelle: Freigaben bleiben genau eine Adresse; Vorschau lädt dieselbe Adresse wie das Hauptelement; kein abgewiesener Medienversuch',
                n8['rules']['block'] == 1 and len(n8['rules']['allow']) == 1 and n8['prevSrc'] == n8['mainSrc'] != '' and not n8['blockedAttempts'],
                n8['decoded'], n8, why='Hauptelement dekodiert nicht')


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Srv)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server'])
        try:
            run(ctx, sw)
        finally:
            ctx.close()
finally:
    srv.shutdown()
    shutdown()
done()
raise SystemExit(exit_code())
