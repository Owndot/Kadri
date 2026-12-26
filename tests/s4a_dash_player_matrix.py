# DASH-Player-Matrix in der ungepackten Test-Erweiterung mit echtem Desktop-Helfer.
# Angebot nur mit Beleg am Videoelement (src/062) und Rückfrage; die getrennten E1-/E3-/E4-Befunde bleiben prüfbar.
# Keine Domain-Sonderregeln: alle Szenarien laufen auf zwei neutralen lokalen Hosts (Seite 127.0.0.1, „CDN“ cdn.example.org,
# im Browser per --host-resolver-rules auf 127.0.0.1). Medien: S3d-Fixture (H.264 + AAC-LC) und tests/make_s4a_fixtures.sh.
#   node tools/build.js --test
#   tests/make_s4a_fixtures.sh /tmp/s4a-fx
#   S4A_FIXTURES=/tmp/s4a-fx S4A_PLAYERS=<Ordner mit dashjs-4.7.4/, dashjs-5.2.1/ (S4b-8) und shaka-player-4.11.7/ (npm pack, entpackt)> \
#   HELPER_HOST_DIR=<Helper 3887569: tests/java/channel/build.sh OUT> xvfb-run -a python3 tests/s4a_dash_player_matrix.py [SZENARIO …]
import os, re, sys, time, json, base64, hashlib, threading, http.server, urllib.parse
KADRI = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, os.path.join(KADRI, 'tests'))
from common import *   # noqa
PORT = 8792
PUB = os.path.join(KADRI, 'tests', 'web', 'public'); H264 = os.path.join(PUB, 's3d-dash'); LIB = os.path.join(KADRI, 'tests', 'web', 's4a')
FX = os.environ.get('S4A_FIXTURES') or ''; PLAYERS = os.environ.get('S4A_PLAYERS') or ''
OUTDIR = os.environ.get('S4A_OUT') or ''
OTHER_NAME = 'cdn.example.org'
FRONT, OTHER = '127.0.0.1:%d' % PORT, '%s:%d' % (OTHER_NAME, PORT)
BASE_MPD = open(os.path.join(H264, 'manifest.mpd'), encoding='utf-8').read()
AUDIO_T = [0, 188416, 380928, 572416, 764928, 957440]   # Startzeiten der Tonstücke (Zeitleiste der Fixture, Zeitskala 48000)

# ---------- MPD-Varianten (alle aus derselben Fixture; nur die Adressierung ändert sich) ----------
def mpd_dur(t):   # SegmentTemplate mit fester Dauer statt Zeitleiste ($Number$)
    t = re.sub(r'\s*<SegmentTimeline>.*?</SegmentTimeline>\s*', '', t, flags=re.S)
    t = re.sub(r'(<SegmentTemplate timescale="(\d+)")', lambda m: m.group(1) + ' duration="%d"' % (4 * int(m.group(2))), t)
    return re.sub(r'<SegmentTemplate([^>]*)>\s*</SegmentTemplate>', r'<SegmentTemplate\1 />', t)
def mpd_list(t, sign=True, timeline=True):   # SegmentList mit einzelnen (signierten) Stück-Adressen
    # timeline=True: Zeiten aus der SegmentTimeline der Fixture (genau); False: feste Dauer 4 s – beim Ton (6 Stücke, das letzte
    # nur 53 ms) beschreibt das MPD dann 24 s statt 20 s (bewusst fehlerhafte Abdeckung für die Vorprüfungs-Gegenprobe e3)
    def rep(m):
        rid, body = m.group(2), m.group(3)
        ts, n = (12800, 5) if rid in ('0', '1') else (48000, 6)
        q = lambda k: ('?sig=' + hashlib.sha256(('%s-%d' % (rid, k)).encode()).hexdigest()[:16]) if sign else ''
        tl = re.search(r'<SegmentTimeline>.*?</SegmentTimeline>', body, re.S).group(0) if timeline else ''
        sl = '<SegmentList timescale="%d"%s><Initialization sourceURL="init-%s.m4s%s"/>%s%s</SegmentList>' % (
            ts, '' if timeline else ' duration="%d"' % (4 * ts), rid, q(0), tl, ''.join('<SegmentURL media="chunk-%s-%05d.m4s%s"/>' % (rid, k, q(k)) for k in range(1, n + 1)))
        return m.group(1) + re.sub(r'<SegmentTemplate.*?</SegmentTemplate>', sl, body, flags=re.S) + '</Representation>'
    return re.sub(r'(<Representation id="(\d)"[^>]*>)(.*?)</Representation>', rep, t, flags=re.S)
def mpd_base(t, *urls): return t.replace('\t<Period ', ''.join('\t<BaseURL>%s</BaseURL>\n' % u for u in urls) + '\t<Period ', 1)
def mpd_drop_rep(t, rid): return re.sub(r'\s*<Representation id="%s".*?</Representation>' % rid, '', t, flags=re.S)
def fx(name):
    p = os.path.join(FX, name, 'manifest.mpd')
    return open(p, encoding='utf-8').read() if FX and os.path.isfile(p) else None

# key → { dir, mpd(): Text, redir: 'mpd' (MPD+Stücke 301 zum CDN, wie githack) | 'seg-signed' (Stücke 302 auf signierte CDN-Adresse), time: bool }
M = {}
def mk(key, text, d=H264, **kw): M[key] = dict(dir=d, mpd=text, **kw)
for k in ('a1', 'a2', 'a3', 'b1', 'b2', 'c1', 'c1n', 'c1w', 'c1t', 'c1x', 'a2w', 'c2', 'c3', 'f1', 'f2a', 'f2b', 'd4'): mk(k, BASE_MPD)
mk('a4', mpd_dur(BASE_MPD)); mk('a5', BASE_MPD.replace('$Number%05d$', '$Time$'), time=True)
mk('d1', BASE_MPD, redir='mpd'); mk('d2', BASE_MPD, redir='mpd'); mk('d3', BASE_MPD, redir='seg-signed')
mk('d5', mpd_base(BASE_MPD, 'http://%s/m/d5/' % FRONT, 'http://%s/m/d5/' % OTHER)); mk('d6', mpd_base(BASE_MPD, 'http://%s/m/d6/' % OTHER))
# S4b-6: CDN-Wechsel mitten in der Folge (Stücke 1–2 von der Seite, ab 3 vom CDN) – nie still akzeptiert
mk('d8', mpd_base(BASE_MPD, 'http://%s/m/d8/' % FRONT, 'http://%s/m/d8/' % OTHER))
mk('e2', mpd_list(BASE_MPD)); mk('e3', mpd_list(BASE_MPD, timeline=False)); mk('f1ad', mpd_drop_rep(BASE_MPD, '1')); mk('f1bad', mpd_drop_rep(BASE_MPD, '1')); mk('f1b', BASE_MPD);
# S4b-4: Medien-Epochen – Vorspann mit verspäteten Antworten, Vorladen, schneller Wechsel (sauber / alter Lader lädt weiter), Shadow-DOM
for k in ('f1cad', 'r1x', 'r2x'): mk(k, mpd_drop_rep(BASE_MPD, '1'))
for k in ('f1c', 'p1', 'r1', 'r2', 's1'): mk(k, BASE_MPD)
# S4b-8: Annex I (UrlQueryInfo) – Descriptor auf MPD-Ebene; der Server verlangt an jedem Stück genau diese Query (sonst 403)
def mpd_up(t, scheme='urn:mpeg:dash:urlparam:2014', el='UrlQueryInfo'):
    d = '<EssentialProperty schemeIdUri="%s"><up:%s xmlns:up="urn:mpeg:dash:schema:urlparam:2014" queryTemplate="$querypart$" useMPDUrlQuery="true"/></EssentialProperty>' % (scheme, el)
    return t.replace('\t<Period ', '\t' + d + '\n\t<Period ', 1)
for k in ('u1', 'u2', 'u3', 'u5'): mk(k, mpd_up(BASE_MPD))
mk('u4', mpd_up(mpd_base(BASE_MPD, 'http://%s/m/u4/' % FRONT, 'http://%s/m/u4/' % OTHER)))
mk('u6', mpd_up(BASE_MPD, 'urn:mpeg:dash:urlparam:2016', 'ExtUrlQueryInfo'))
NEEDQ = {'u1': 'tok=s4a-token', 'u2': 'tok=s4a-token', 'u3': 'tok=s4a-tokenB', 'u4': 'tok=s4a-token'}
FASTSEG = {'a2w'}
SEGDELAY = {'f1cad': 3.0}   # Stücke dieses Szenarios kommen 3 s verspätet an
# P0-B NO-GO F-T-4: g1 und h3 standen hinter dem Kommentar oben und wurden nie erzeugt (Szenarien nie geprüft)
mk('g1', BASE_MPD); mk('h3', BASE_MPD.replace('mp4a.40.2', 'mp4a.40.5'))
if fx('sb'): mk('e1', fx('sb'), d=os.path.join(FX, 'sb'))
if fx('wm'): mk('h1', fx('wm'), d=os.path.join(FX, 'wm'))
# Seite schreibt jede Stückadresse um (/t/<Kennung>): kein Abruf passt zum Manifest – es zählt der Bildvergleich (src/129)
if fx('wm'):
    for k in ('m1', 'm3', 'm5', 'm6'): mk(k, fx('wm'), d=os.path.join(FX, 'wm'))
# m7–m9 wie die Seite der zweiten Diagnose: zwei Server (BaseURL), Query an jeder Vorlage, drei Bildstufen, zehn Tonspuren ohne Sprache
def mpd_many(t, k, first=FRONT, second=OTHER):
    t = mpd_base(t, 'http://%s/m/%s/' % (first, k), 'http://%s/m/%s/' % (second, k)).replace('$RepresentationID$.webm', '#.webm').replace('$RepresentationID$-$Number%05d$.webm', '#-$Number%05d$.webm?sig=s4a-token')
    def many(rx, f):
        nonlocal t
        a = re.search(rx, t, re.S).group(0); t = t.replace(a, f(a))
    many(r'\t\t\t<Representation id="0".*?</Representation>\n', lambda a: ''.join(a.replace('id="0"', 'id="v%d"' % i, 1).replace('bandwidth="400000" width="640" height="360"', 'bandwidth="%d" width="%d" height="%d"' % x).replace('#', '0v%d' % i) for i, x in enumerate([(900000, 960, 540), (400000, 640, 360), (1600000, 1422, 800)])))
    many(r'\t\t<AdaptationSet id="1".*?</AdaptationSet>\n', lambda a: ''.join(a.replace('AdaptationSet id="1"', 'AdaptationSet id="%d"' % (i + 1), 1).replace('Representation id="1"', 'Representation id="a%d"' % i).replace('bandwidth="64000"', 'bandwidth="%d"' % (64000 + 8000 * (i // 2))).replace('#', '1a%d' % i) for i in range(10)))
    return t
if fx('wm'):
    for k in ('m8', 'm9'): mk(k, mpd_many(fx('wm'), k), d=os.path.join(FX, 'wm'))
    for k in ('m7', 'm10'): mk(k, mpd_many(fx('wm'), k, OTHER, FRONT), d=os.path.join(FX, 'wm'))   # erster Server ist ein fremder
    mk('m11', mpd_many(fx('wm'), 'm11', OTHER, FRONT), d=os.path.join(FX, 'wm'), rot=True)
# rot: jeder Abruf des Manifests bringt andere (gültige) Stückadressen, wie auf Seiten mit signierten Adressen – der Helfer kann es nicht
# noch einmal laden und dasselbe erwarten. m11 umgeschrieben (Bildvergleich), a6 mit den Adressen des Manifests
mk('a6', BASE_MPD.replace('$Number%05d$.m4s', '$Number%05d$.m4s?sig=s4a-token').replace('init-$RepresentationID$.m4s', 'init-$RepresentationID$.m4s?sig=s4a-token'), rot=True); ROT = {}
if fx('wn'): mk('m2', fx('wm'), d=os.path.join(FX, 'wm')); mk('m2b', fx('wn'), d=os.path.join(FX, 'wn'))
mk('m4', BASE_MPD)
NOCORS = {'m10'}   # unter den Adressen des Manifests ohne Freigabe für Seiten (Access-Control-Allow-Origin) – umgeschrieben schon
DENY = {'m3': (FRONT, OTHER), 'm8': (FRONT,), 'm9': (FRONT, OTHER)}   # diese Server geben die Stücke unter den Adressen des Manifests nicht heraus
if fx('vm'): mk('h2', fx('vm'), d=os.path.join(FX, 'vm'))

# ---------- Seiten ----------
VID = '<video id=v%d muted playsinline controls style="width:100%%;display:block;background:#000;aspect-ratio:16/9"></video>'
def page(body, title='S4a'): return '<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>%s</title></head><body style="margin:0">%s</body></html>' % (title, body)
def own(*cfgs, seq=False):
    vids = sorted(set(c.get('v', 0) for c in cfgs))
    js = ['const C = %s;' % json.dumps(list(cfgs)), 'C.forEach((c) => { c.video = document.getElementById("v" + (c.v || 0)); });']
    # seq: nacheinander im selben Video; seq=='play': das erste (Vorspann) läuft ≥ 6 s, seq=='tight': das zweite startet 2,5 s nach dem Laden
    if seq in ('fast', 'overlap'):   # S4b-4: zweites start() nach 1,2 s bzw. 1,0 s, ohne auf das erste zu warten
        js.append('C.forEach((c, i) => setTimeout(() => S4A.start(c), i * %d));' % (1200 if seq == 'fast' else 1000))
        return page(''.join(VID % i for i in vids) + '<script src="/lib/own.js"></script><script>' + '\n'.join(js) + '</script>')
    js.append(('(async () => { for (const c of C) { await S4A.start(c); const v = c.video; if (%s) { const t0 = Date.now(); while (v.currentTime < 6 && Date.now() - t0 < 20000) await new Promise((r) => setTimeout(r, 200)); } else await new Promise((r) => setTimeout(r, 2500)); } })();' % ('true' if seq == 'play' else 'false')) if seq else 'C.forEach((c) => S4A.start(c));')
    return page(''.join(VID % i for i in vids) + '<script src="/lib/own.js"></script><script>' + '\n'.join(js) + '</script>')
def dashjs5(mpd): return page(VID % 0 + '<script src="/lib/dash5.all.min.js"></script><script>const p = dashjs.MediaPlayer().create(); p.updateSettings({ debug: { logLevel: 0 } }); p.initialize(document.getElementById("v0"), %s, true);</script>' % json.dumps(mpd))
def dashjs(mpd): return page(VID % 0 + '<script src="/lib/dash.all.min.js"></script><script>const p = dashjs.MediaPlayer().create(); p.updateSettings({ debug: { logLevel: 0 } }); p.initialize(document.getElementById("v0"), %s, true);</script>' % json.dumps(mpd))
def shaka(mpd): return page(VID % 0 + '<script src="/lib/shaka.js"></script><script>shaka.polyfill.installAll(); (async () => { const p = new shaka.Player(); await p.attach(document.getElementById("v0")); await p.load(%s); document.getElementById("v0").play().catch(() => {}); })();</script>' % json.dumps(mpd))
def iframe(src): return page('<div style="padding:6px">Seite mit eingebettetem Player</div><iframe src="%s" allow="autoplay; fullscreen" style="width:100%%;aspect-ratio:16/9;border:0"></iframe>' % src)
def srcdoc(inner): return page('<div style="padding:6px">Seite mit srcdoc-Fenster</div><iframe srcdoc="%s" allow="autoplay; fullscreen" style="width:100%%;aspect-ratio:16/9;border:0"></iframe>' % inner.replace('&', '&amp;').replace('"', '&quot;'))
mp = lambda k, host=FRONT: 'http://%s/m/%s/manifest.mpd' % (host, k)
# Tonmenü der Seite wie auf der Seite des Nutzers: ein Auswahlfeld über dem Video, ein Eintrag je Tonspur (alle Namen erfunden), der fünfte gewählt
SOUNDS = ['Studio Nordlicht', 'Studio Hafen', 'Tonwerk [18+]', 'Mehrstimmig', 'Verleih Süd', 'Studio Kiesel', 'Einzelstimme', 'Studio Birke', 'Studio Farn (ukr)', 'Original']
def with_sounds(html): return html.replace('</body>', '<select style="position:absolute;left:6px;top:6px;max-width:150px">%s</select></body>' % ''.join('<option value="%d"%s>%s</option>' % (i, ' selected' if i == 4 else '', x) for i, x in enumerate(SOUNDS)))
PAGES = {
    'a1': own(dict(mpd=mp('a1'), mode='main')), 'a2': dashjs(mp('a2')), 'a3': shaka(mp('a3')), 'a4': dashjs(mp('a4')), 'a5': dashjs(mp('a5')),
    'b1': own(dict(mpd=mp('b1'), mode='worker')), 'b2': own(dict(mpd=mp('b2'), mode='wmse')),
    'c1': iframe('http://%s/p/c1-inner.html' % OTHER), 'c1-inner': dashjs(mp('c1', OTHER)),
    'c1n': iframe('http://%s/p/c1n-inner.html' % OTHER), 'c1n-inner': dashjs(mp('c1n', OTHER)),
    'c1w': iframe('http://%s/p/c1w-inner.html' % OTHER), 'c1w-inner': dashjs(mp('c1w', OTHER)),
    'c1t': iframe('http://%s/p/c1t-inner.html' % OTHER), 'c1t-inner': dashjs(mp('c1t', OTHER)),
    'c1x': iframe('http://%s/p/c1x-inner.html' % OTHER), 'c1x-inner': dashjs(mp('c1x', OTHER)),
    'a2w': dashjs(mp('a2w')),
    'c2': srcdoc(own(dict(mpd=mp('c2'), mode='main')).replace('src="/lib/', 'src="http://%s/lib/' % FRONT)),
    'c3': iframe('http://%s/p/c3-mid.html' % OTHER), 'c3-mid': iframe('http://%s/p/c3-inner.html' % FRONT), 'c3-inner': dashjs(mp('c3')),
    'd1': dashjs(mp('d1')), 'd2': own(dict(mpd=mp('d2'), mode='main', resolve='initial')), 'd3': dashjs(mp('d3')),
    'd4': own(dict(mpd=mp('d4') + '?tok=s4a-token', mode='main', addQuery='tok=s4a-token')),
    'd5': own(dict(mpd=mp('d5'), mode='main', base=1)), 'd6': dashjs(mp('d6')),
    # S4b-8: Annex I – eigener Player und dash.js 5.2.1 (Referenzplayer mit UrlQueryInfo)
    'u1': own(dict(mpd=mp('u1') + '?tok=s4a-token', mode='main', addQuery='tok=s4a-token')),
    'u2': dashjs5(mp('u2') + '?tok=s4a-token'), 'u3': dashjs5(mp('u3').replace('manifest.mpd', 'start.mpd') + '?tok=s4a-tokenA'),
    'u4': own(dict(mpd=mp('u4') + '?tok=s4a-token', mode='main', base=1, addQuery='tok=s4a-token')),
    'u5': own(dict(mpd=mp('u5') + '?tok=s4a-token', mode='main')), 'u6': dashjs5(mp('u6') + '?tok=s4a-token'),
    'd8': own(dict(mpd=mp('d8'), mode='main', base=0, switchAt=2)),
    'e1': dashjs(mp('e1')), 'e2': shaka(mp('e2')), 'e3': dashjs(mp('e3')),
    'f1': own(dict(mpd=mp('f1ad'), mode='main', vid='0', maxSegs=3, burst=True), dict(mpd=mp('f1'), mode='main'), seq='play'),
    'f1b': own(dict(mpd=mp('f1bad'), mode='main', vid='0', maxSegs=3, burst=True), dict(mpd=mp('f1b'), mode='main'), seq='tight'),
    'f2': own(dict(mpd=mp('f2a'), mode='main', v=0), dict(mpd=mp('f2b'), mode='main', v=1)),
    'f1c': own(dict(mpd=mp('f1cad'), mode='main', vid='0', maxSegs=3, burst=True, parallel=True), dict(mpd=mp('f1c'), mode='main'), seq='overlap'),
    'p1': own(dict(mpd=mp('p1'), mode='main', preload=2)),
    'r1': own(dict(mpd=mp('r1x'), mode='main', vid='0', burst=True), dict(mpd=mp('r1'), mode='main'), seq='fast'),
    'r2': own(dict(mpd=mp('r2x'), mode='main', vid='0', zombie=True, hold=2), dict(mpd=mp('r2'), mode='main'), seq='fast'),
    's1': page('<div id=host></div><script src="/lib/dash.all.min.js"></script><script>const sr = document.getElementById("host").attachShadow({ mode: "open" }); const v = document.createElement("video"); '
               'v.muted = true; v.playsInline = true; v.controls = true; v.style.cssText = "width:100%%;display:block;aspect-ratio:16/9;background:#000"; sr.appendChild(v); '
               'const p = dashjs.MediaPlayer().create(); p.updateSettings({ debug: { logLevel: 0 } }); p.initialize(v, %s, true);</script>' % json.dumps(mp('s1'))),
    'g1': own(dict(inline='/api/g1.json', mode='main')),
    'm1': iframe('http://%s/p/m1-inner.html' % FRONT), 'm1-inner': own(dict(mpd=mp('m1'), mode='main', vid='0', aid='1', token=True)),
    'm6': iframe('http://%s/p/m6-inner.html' % FRONT), 'm6-inner': own(dict(mpd=mp('m6'), mode='main', vid='0', aid='1', token=True)),
    'm7': iframe('http://%s/p/m7-inner.html' % FRONT), 'm7-inner': with_sounds(own(dict(mpd=mp('m7'), mode='main', vid='v0', aid='a0', token=True))),
    'm10': iframe('http://%s/p/m10-inner.html' % FRONT), 'm10-inner': own(dict(mpd=mp('m10'), mode='main', vid='v0', aid='a0', token=True)),
    'm11': iframe('http://%s/p/m11-inner.html' % FRONT), 'm11-inner': own(dict(mpd=mp('m11'), mode='main', vid='v0', aid='a0', token=True)), 'a6': dashjs(mp('a6')),
    'm8': own(dict(mpd=mp('m8'), mode='main', vid='v0', aid='a0', token=True)), 'm9': own(dict(mpd=mp('m9'), mode='main', vid='v0', aid='a0', token=True)),
    'm2': own(dict(mpd=mp('m2'), mode='main', vid='0', aid='1', token=True, **{'from': 'm2b'})), 'm3': own(dict(mpd=mp('m3'), mode='main', vid='0', aid='1', token=True)),
    'm4': own(dict(mpd=mp('m4'), mode='main', token=True)), 'm5': own(dict(mpd=mp('m5'), mode='main', vid='0', aid='1', token=True)),
    'h1': dashjs(mp('h1')), 'h2': dashjs(mp('h2')), 'h3': own(dict(mpd=mp('h3'), mode='main')),
}
# Szenarien (Kennung, Gruppe, Beschreibung).
SCN = [
    ('a1', 'A Player', 'eigener Player, Hauptthread, fetch · Timeline + $Number$'),
    ('a2', 'A Player', 'dash.js 4.7.4, Hauptthread, XHR · Timeline + $Number$'),
    ('a3', 'A Player', 'Shaka 4.11.7, Hauptthread, fetch · Timeline + $Number$'),
    ('a4', 'A Adressierung', 'dash.js · SegmentTemplate $Number$ mit fester Dauer (ohne Timeline)'),
    ('a5', 'A Adressierung', 'dash.js · SegmentTemplate $Time$ + Timeline'),
    ('b1', 'B Worker', 'eigener Player · MPD und Stücke per fetch im Dedicated Worker, MSE im Hauptthread'),
    ('b2', 'B Worker', 'eigener Player · MediaSource im Dedicated Worker (MediaSourceHandle)'),
    ('c1', 'C Fenster', 'dash.js in fremd-originigem iframe (CDN-Host)'),
    ('c1n', 'C Fenster', 'wie c1, bisheriger Fall: neuer Tipp während langsamer Planung'),
    ('c1w', 'C Fenster', 'wie c1, bisheriger Fall: Warteblatt während langsamer Planung geschlossen'),
    ('a2w', 'A Player', 'wie a2, bisheriger Fall: Warteblatt während langsamer Planung geschlossen'),
    ('c1t', 'C Fenster', 'wie c1, bisheriger Fall: neuer Tipp vor verspätetem Planungsfehler'),
    ('c1x', 'C Fenster', 'wie c1, bisheriger Fall: Zeitlimit der Planung'),
    ('c2', 'C Fenster', 'eigener Player in srcdoc-iframe'),
    ('c3', 'C Fenster', 'dash.js zweifach verschachtelt (Seite → fremd → Seite)'),
    ('d1', 'D Adressen', 'dash.js · MPD + Stücke 301 auf CDN-Host (wie githack), Auflösung gegen endgültige Adresse'),
    ('d2', 'D Adressen', 'eigener Player · wie d1, aber Auflösung gegen ANGEFRAGTE Adresse (Gegenprobe, Fehler S3h)'),
    ('d3', 'D Adressen', 'dash.js · jedes Stück 302 auf signierte CDN-Adresse (?exp&sig)'),
    ('d4', 'D Adressen', 'eigener Player · MPD mit ?tok=…, Token an jedes Stück angehängt (MPD nennt es nicht)'),
    ('d5', 'D Adressen', 'eigener Player · zwei BaseURL (Seite, CDN), Player nimmt die zweite (Ausweich-CDN) – Stückfolge über die zweite BaseURL'),
    ('d8', 'D Adressen', 'eigener Player · zwei BaseURL, CDN-Wechsel mitten in der Folge (S4b-6: nie still akzeptiert)'),
    ('d6', 'D Adressen', 'dash.js · absolute BaseURL auf CDN-Host'),
    ('u1', 'U Annex I', 'eigener Player · MPD ?tok=…, UrlQueryInfo (MPD-Ebene), Player hängt den Token an Init/Stücke; Server verlangt ihn'),
    ('u2', 'U Annex I', 'dash.js 5.2.1 (Referenzplayer mit Annex I) · UrlQueryInfo, Server verlangt den Token'),
    ('u3', 'U Annex I', 'dash.js 5.2.1 · MPD-Abruf 302 von ?tok=A auf ?tok=B – Query der endgültigen Adresse'),
    ('u4', 'U Annex I', 'eigener Player · zwei BaseURL + UrlQueryInfo, Player nimmt die zweite (Token an den gewählten CDN)'),
    ('u5', 'U Annex I', 'eigener Player · UrlQueryInfo im MPD, Player hängt den Token NICHT an'),
    ('u6', 'U Annex I', 'dash.js 5.2.1 · ExtUrlQueryInfo (2016; dash.js wendet sie an) – von Kadri nicht gedeutet'),
    ('e1', 'E Form', 'dash.js · Einzeldatei je Darstellung, SegmentList mit mediaRange (Byte-Bereiche)'),
    ('e2', 'E Form', 'Shaka · SegmentList + SegmentTimeline mit einzeln signierten SegmentURL'),
    ('e3', 'E Form', 'dash.js · SegmentList mit fester Dauer, Ton-Abdeckung im MPD falsch (24 s statt 20 s) – Vorprüfungs-Gegenprobe'),
    ('f1', 'F Mehrere', 'eigener Player · erst Vorspann-MPD (nur 180p, 3 Stücke), dann Haupt-MPD im selben Video'),
    ('f1b', 'F Mehrere', 'eigener Player · wie f1, aber Haupt-MPD startet 2,5 s nach dem Laden des Vorspanns (Vorspann vorgeladen)'),
    ('f1c', 'F Mehrere', 'S4b-4: Vorspann (3 Stücke gleichzeitig angefragt, Antworten 3 s verspätet); Haupt-MPD startet 1 s nach dem Vorspann'),
    ('p1', 'F Epoche', 'S4b-4: Init + 2 Stücke VOR dem Anlegen der MediaSource geladen (Vorladen), danach angehängt'),
    ('r1', 'F Epoche', 'S4b-4: schneller Wechsel im selben Video nach 1,2 s (neue MediaSource), alter Lader hört auf'),
    ('r2', 'F Epoche', 'S4b-4: schneller Wechsel, alter Lader lädt weiter Stücke des alten MPD (schlecht aufgeräumt)'),
    ('s1', 'F Epoche', 'S4b-4: dash.js-Video in Shadow-DOM (loadstart für das Dokument unsichtbar)'),
    ('f2', 'F Mehrere', 'eigener Player · zwei Videos gleichzeitig, zwei MPDs'),
    ('g1', 'G Quelle', 'eigener Player · MPD-Text aus API-JSON (kein .mpd-Abruf)'),
    ('m1', 'M Bilder', 'eingebettetes Fenster, eigener Player · VP9 + Opus in WebM, jede Stückadresse umgeschrieben (wie in der Diagnose des Nutzers)'),
    ('m2', 'M Bilder', 'wie m1, aber gespielt wird ein ANDERES Video mit gleicher Länge und gleichem Raster als im Manifest'),
    ('m3', 'M Bilder', 'wie m1, aber der Server gibt die Stücke unter den Adressen des Manifests nicht heraus'),
    ('m4', 'M Bilder', 'wie m1 mit H.264 + AAC in fMP4'),
    ('m5', 'M Bilder', 'wie m1, ⬇ schon nach zwei Sekunden: es darf erst nach dem Vergleich angeboten werden'),
    ('m6', 'M Bilder', 'wie m1, aber alles im Videoplayer: ⬇ nach drei Sekunden, Vergleich, Angebot, Rückfrage, Datei'),
    ('m7', 'M Bilder', 'wie m1, dazu zwei Server im Manifest, drei Bildstufen und zehn Tonspuren (wie in der zweiten Diagnose des Nutzers)'),
    ('m8', 'M Bilder', 'wie m7, aber der erste Server gibt nichts heraus: der zweite wird verglichen, und genau von dem lädt der Helfer'),
    ('m10', 'M Bilder', 'wie m7, aber der fremde Server gibt die Stücke für Seiten nur unter den umgeschriebenen Adressen frei'),
    ('m11', 'M Bilder', 'wie m7, dazu liefert der Server bei jedem Abruf ein anderes Manifest (wie in der dritten Diagnose des Nutzers)'),
    ('a6', 'A Player', 'dash.js · der Server liefert bei jedem Abruf ein anderes Manifest (signierte Stückadressen)'),
    ('m9', 'M Bilder', 'wie m7, aber keiner der beiden Server gibt etwas heraus'),
    ('h1', 'H Codec', 'dash.js · VP9 + Opus in WebM'),
    ('h2', 'H Codec', 'dash.js · VP9 + Opus in fMP4'),
    ('h3', 'H Codec', 'eigener Player · AAC als mp4a.40.5 (HE-AAC) gekennzeichnet'),
]
# MATCH: das Video spielt nachweislich diesen Stream (Netzfolge UND Beleg am Element, src/062: Länge, Pufferkanten) – angeboten wird
# er mit Rückfrage; gestartet erst nach „Ja, speichern“ (SAVE: ganzer Weg bis zur Datei; die übrigen haben Stücke auf dem zweiten
# Testhost, den der Desktop-Helfer nicht auflöst). Alle anderen Fälle bleiben ohne Angebot.
# e3 (Abdeckung), h2 (VP9/Opus in fMP4) und h3 (HE-AAC) haben keinen zulässigen Helper-Plan – keine Planfenster, kein
# Stücknachweis; sie melden E2/no-plan, der Formatgrund bleibt unter E3 sichtbar (PROFILE) und steht in der Meldung.
NOPLAN = {'e3', 'h2', 'h3'}
PICS = {'m1', 'm4', 'm5', 'm7', 'm8', 'm10', 'm11', 'd2', 'd4', 'u5'}   # Beleg durch den Bildvergleich statt durch Abrufe
MATCH = PICS | {'h1', 'a1', 'a2', 'a3', 'a4', 'a5', 'a6', 'd1', 'd3', 'd5', 'd6', 'e2', 'f1', 'f1b', 'f1c', 'p1', 'r1',
         'c1', 'c3', 'c1n', 'c1w', 'c1t', 'c1x', 'a2w', 'u1', 'u2', 'u3', 'u4'}
SAVE = {'m1', 'm4', 'm7', 'm8', 'm10', 'm11', 'a6', 'h1', 'a1', 'a2', 'a3', 'a4', 'a5', 'e2', 'f1', 'p1', 'r1', 'a2w', 'c1n', 'c3'}
M_E1 = 'DASH vermutet – Manifest nicht lesbar'
M_E2 = 'DASH-Stream erkannt – Zuordnung zum Video nicht nachgewiesen'
M_NONE = 'Keine speicherbare Videodatei erkannt – Video abspielen und erneut tippen'
LV = {k: ('-', None, None) for k in MATCH}
LV.update({
    'm2': ('E2/pic-other', 'DASH-Stream erkannt – gehört nicht zu diesem Video', r'andere Bilder'), 'm3': ('E2/pic-server', 'DASH-Stream erkannt – Server gibt ihn nicht heraus', r'Ohne deine Anmeldung'), 'm9': ('E2/pic-server', 'DASH-Stream erkannt – Server gibt ihn nicht heraus', r'Ohne deine Anmeldung'),
    'u6': ('E2/urlparam', 'DASH-Stream erkannt – nicht speicherbar', r'Adressparameter \(UrlQueryInfo\)'),
    'd8': ('E2/alt-mixed', M_E2, r'verschiedenen Server-Alternativen \(CDN-Wechsel\)'),
    'e1': ('E2/uncheckable', 'DASH-Stream erkannt – Zuordnung hier nicht möglich', r'^Stream-Form \(Byte-Bereiche einer Datei\) erlaubt keinen sicheren Nachweis$'),
    'f2': ('E2/multi-video', M_E2, r'Mehrere Videos'),
    'r2': ('E2/competing', M_E2, r'Werbung'),
    's1': ('E2/epoch-late', M_E2, r'erst seit kurzem'),
    'g1': (None, M_NONE, None),
})
# P0-B NO-GO §8 (Diagnosevertrag b1/b2/c2): Worker-fetch (b1), MediaSource im Worker (b2) und srcdoc-Player (c2) laden MPD und
# Stücke für Kadri unsichtbar (S4B-7A Punkt 1). Ohne Hooks, Worker-Instrumentierung oder eigene Netzanfragen gibt es dort KEIN
# DASH-Signal (kein MPD-Text, kein DASH-Quelleneintrag); „MSE läuft, kein Abruf sichtbar“ allein belegt kein DASH (ebenso HLS
# oder jeder andere MSE-Player). Vertrag: keine DASH-Aussage – keine DASH-Ebenen-Zeile, allgemeiner Hinweis, keine Bindung,
# kein Angebot, kein Helfer-Plan (wie g1). Die frühere Erwartung E1/unread-invisible („DASH vermutet“) setzte ein Signal
# voraus, das es hier nicht gibt; sie war schon an der Basis 085c79d nie erfüllt.
WEBM = {'h1', 'm1', 'm5', 'm7', 'm8', 'm10', 'm11'}
INVISIBLE = {'b1', 'b2', 'c2'}
LV.update({k: (None, M_NONE, None) for k in INVISIBLE})
LV.update({k: ('E2/no-plan', 'DASH-Stream erkannt – nicht speicherbar', x) for k, x in {'e3': r'Manifest widersprüchlich', 'h2': r'VP9.*nur H\.264 mit AAC-LC \(MP4\) oder VP9 mit Opus \(WebM\)', 'h3': r'HE-AAC'}.items()})
PROFILE = {'e3': 'coverage', 'h2': 'format', 'h3': 'audio-he-aac'}

HITS = []
def time_to_num(rid, t):
    if rid in ('0', '1'): return t // 51200 + 1 if t % 51200 == 0 else None
    return AUDIO_T.index(t) + 1 if t in AUDIO_T else None
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'; closed = False
    def log_message(self, *a): pass
    def out(self, code, body=b'', ct='application/octet-stream', extra=None):
        self.send_response(code)
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body))); self.send_header('X-S4a', '1') if self.closed else self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, Content-Length'); self.send_header('Cache-Control', 'no-store'); self.end_headers()
        if self.command != 'HEAD':
            try: self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError): pass   # (Gegenstelle hat aufgegeben, z. B. Kanal-Frist bei c1x)
    def do_OPTIONS(self):
        self.send_response(204); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Access-Control-Allow-Headers', 'Range'); self.send_header('Content-Length', '0'); self.end_headers()
    def do_HEAD(self): self.do_GET()
    def do_GET(self):
        self.closed = False; u = urllib.parse.urlparse(self.path); host = self.headers.get('Host') or ''; q = urllib.parse.parse_qs(u.query)
        HITS.append({'t': time.time(), 'host': host, 'path': u.path, 'q': u.query, 'range': self.headers.get('Range') or '', 'cookie': self.headers.get('Cookie') or '', 'auth': self.headers.get('Authorization') or ''})
        parts = u.path.strip('/').split('/')
        if parts[0] == 'p' and len(parts) == 2 and parts[1].endswith('.html') and parts[1][:-5] in PAGES:
            return self.out(200, PAGES[parts[1][:-5]].encode(), 'text/html; charset=utf-8')
        if parts[0] == 'lib' and len(parts) == 2:
            src = {'own.js': os.path.join(LIB, 'own.js'), 'own-worker.js': os.path.join(LIB, 'own-worker.js'),
                   'dash.all.min.js': os.path.join(PLAYERS, 'dashjs-4.7.4', 'package', 'dist', 'dash.all.min.js'),
                   'dash5.all.min.js': os.path.join(PLAYERS, 'dashjs-5.2.1', 'package', 'dist', 'modern', 'umd', 'dash.all.min.js'),
                   'shaka.js': os.path.join(PLAYERS, 'shaka-player-4.11.7', 'package', 'dist', 'shaka-player.compiled.js')}.get(parts[1])
            if src and os.path.isfile(src): return self.out(200, open(src, 'rb').read(), 'text/javascript; charset=utf-8')
            return self.out(404)
        if parts[0] == 'api' and len(parts) == 2 and parts[1] == 'g1.json':
            return self.out(200, json.dumps({'mpd': M['g1']['mpd'], 'base': '/m/g1/'}).encode(), 'application/json')
        opaque = parts[0] == 't' and len(parts) == 3
        if opaque:   # umgeschriebene Adresse: dieselbe Datei
            z = parts[1][::-1].replace('-', '+').replace('_', '/'); parts = base64.b64decode(z + '=' * (-len(z) % 4)).decode().strip('/').split('/')
        if parts[0] != 'm' or len(parts) != 3 or parts[1] not in M: return self.out(404)
        self.closed = parts[1] in NOCORS and not opaque and not parts[2].endswith('.mpd')
        if host in DENY.get(parts[1], ()) and not opaque and not parts[2].endswith('.mpd'): return self.out(403)
        key, name = parts[1], parts[2]; m = M[key]
        if m.get('redir') == 'mpd' and host == FRONT and re.search(r'\.(mpd|m4s)$', name):
            return self.out(301, extra={'Location': 'http://%s%s' % (OTHER, self.path)})
        if m.get('redir') == 'seg-signed' and name.endswith('.m4s'):
            if host == FRONT:
                exp = str(int(time.time()) + 300); sig = hashlib.sha256((u.path + exp).encode()).hexdigest()[:20]
                return self.out(302, extra={'Location': 'http://%s%s?exp=%s&sig=%s' % (OTHER, u.path, exp, sig)})
            if not (q.get('exp') and q.get('sig') and hashlib.sha256((u.path + q['exp'][0]).encode()).hexdigest()[:20] == q['sig'][0]): return self.out(403)
        if name == 'start.mpd' and key == 'u3':   # S4b-8: MPD-Weiterleitung mit anderem Token
            return self.out(302, extra={'Location': '/m/u3/manifest.mpd?tok=s4a-tokenB'})
        if NEEDQ.get(key) and name.endswith('.m4s') and u.query != NEEDQ[key]: return self.out(403)
        if m.get('rot'):
            if name == 'manifest.mpd':
                ROT[key] = ROT.get(key, 0) + 1
                return self.out(200, re.sub(r's4a-token', 's4a-token%d' % ROT[key], m['mpd']).encode(), 'application/dash+xml')
            z = re.fullmatch(r'sig=s4a-token(\d+)', u.query if not opaque else 'sig=s4a-token1')
            if name.startswith('chunk-') and not (z and 1 <= int(z[1]) <= ROT.get(key, 0)): return self.out(403)
        if name == 'manifest.mpd':
            return self.out(200, m['mpd'].encode(), 'application/dash+xml')
        # Laufzeit wie im echten Netz (0,12 s je Stück); a2w ohne (das ganze Video in Millisekunden geladen) – beides muss gehen
        if name.startswith('chunk-') and key not in FASTSEG: time.sleep(SEGDELAY.get(key, 0.12))
        if m.get('time'):
            mm = re.match(r'chunk-(\d)-(\d+)\.m4s$', name)
            if mm:
                n = time_to_num(mm.group(1), int(mm.group(2)))
                if not n: return self.out(404)
                name = 'chunk-%s-%05d.m4s' % (mm.group(1), n)
        name = re.sub(r'^(init|chunk)-([01])[va]\d', r'\1-\2', name)   # m7–m9: jede Stufe hat eigene Adressen, dieselbe Datei
        f = os.path.normpath(os.path.join(m['dir'], name))
        if not f.startswith(m['dir']) or not os.path.isfile(f): return self.out(404)
        body = open(f, 'rb').read(); ct = 'video/webm' if f.endswith('.webm') else 'video/mp4'
        rg = re.match(r'bytes=(\d+)-(\d*)$', self.headers.get('Range') or '')
        if rg:
            a = int(rg.group(1)); b = int(rg.group(2)) if rg.group(2) else len(body) - 1
            return self.out(206, body[a:b + 1], ct, {'Content-Range': 'bytes %d-%d/%d' % (a, b, len(body)), 'Accept-Ranges': 'bytes'})
        return self.out(200, body, ct, {'Accept-Ranges': 'bytes', 'ETag': '"%s"' % hashlib.sha256(body).hexdigest()[:16]})
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()

def wait(pred, secs=10):
    end = time.time() + secs
    while time.time() < end:
        try:
            if pred(): return True
        except Exception: pass
        time.sleep(0.25)
    return False
UI = '(() => { const h = document.querySelector("[data-kadri-test]"); return h && h.shadowRoot; })()'
def js(sel): return '() => { const r = %s; if (!r) return null; %s }' % (UI, sel)
ITEMS = 'return Array.from(r.querySelectorAll(".dlm .dli")).map((b) => [(b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent), (b.classList.contains("dgo") ? b.nextElementSibling.textContent : b.querySelector("small") ? b.querySelector("small").textContent : "")]);'
OFFER = 'DASH-Stream mit Kadri Helper herunterladen …'
KEEP = ('Quellen am Video', 'Auswahl', 'DASH', 'Helfer-Fähigkeiten', 'Rahmen', 'Fenster-Ebene', 'Beobachter', 'Download')
want = [a for a in sys.argv[1:] if not a.startswith('-')]
RUN = [s for s in SCN if (not want or s[0] in want) and s[0] in PAGES and (s[0] in M or s[0] in ('c1', 'c3', 'f1', 'f1b', 'f1c', 'r1', 'r2', 'f2'))]
skipped = [s[0] for s in SCN if s not in RUN and (not want or s[0] in want)]
check('Fixtures und Player vollständig (fehlende Fälle: %s)' % (', '.join(skipped) or '–'), not skipped and bool(PLAYERS) and os.path.isfile(os.path.join(PLAYERS, 'dashjs-4.7.4', 'package', 'dist', 'dash.all.min.js'))
      and os.path.isfile(os.path.join(PLAYERS, 'dashjs-5.2.1', 'package', 'dist', 'modern', 'umd', 'dash.all.min.js')), PLAYERS)
# S4b-4: Messmodus (ohne Erweiterung, nur Test-Instrumentierung der Seite): je Szenario die Zeitpunkte von loadstart/emptied
# des Videoelements, sourceopen der MediaSource und Anfragebeginn/-ende jedes Init-/Medienstücks (Resource Timing).
# Ergebnis als JSON (S4A_MEASURE=<Datei>), danach Ende.
MEASURE_JS = """(() => {
  const T = window.__ep = { ev: [] };
  const now = () => performance.timeOrigin + performance.now();
  document.addEventListener('loadstart', (e) => { if (e.target.tagName === 'VIDEO') T.ev.push(['loadstart', now(), String(e.target.currentSrc || e.target.src || '').slice(0, 5)]); }, true);
  document.addEventListener('emptied', (e) => { if (e.target.tagName === 'VIDEO') T.ev.push(['emptied', now()]); }, true);
  const MS = window.MediaSource;
  if (MS) { const add = MS.prototype.addEventListener; window.MediaSource = function () { const m = new MS(); add.call(m, 'sourceopen', () => T.ev.push(['sourceopen', now()])); return m; };
    window.MediaSource.prototype = MS.prototype; window.MediaSource.isTypeSupported = MS.isTypeSupported.bind(MS); window.MediaSource.canConstructInDedicatedWorker = MS.canConstructInDedicatedWorker; }
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (/[.](m4s|webm|mp4|mpd)([?]|$)/.test(e.name)) T.ev.push(['res', performance.timeOrigin + e.startTime, performance.timeOrigin + e.responseEnd, e.name.replace(/^https?:[/][/][^/]+/, '').replace(/[?].*$/, ''), e.initiatorType]); })).observe({ type: 'resource', buffered: true });
})();"""
if os.environ.get('S4A_MEASURE'):
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None, args=['--host-resolver-rules=MAP %s 127.0.0.1' % OTHER_NAME, '--no-proxy-server', '--autoplay-policy=no-user-gesture-required'])
        for sid in [x[0] for x in RUN]:
            ctx = b.new_context(); ctx.add_init_script(MEASURE_JS); pg = ctx.new_page()
            pg.goto('http://%s/p/%s.html' % (FRONT, sid)); time.sleep(14)
            out[sid] = [{'frame': f.url.split('/p/')[-1], 'ev': f.evaluate('() => window.__ep ? window.__ep.ev : null')} for f in pg.frames]
            ctx.close()
        b.close()
    json.dump(out, open(os.environ['S4A_MEASURE'], 'w'), indent=1)
    print('MESSUNG', ', '.join(out)); measurement_only('S4A_MEASURE')
helper = ChannelHelper()
_r = [helper.ready, helper.cmd('downloads %d' % PORT), helper.cmd('hls on'), helper.cmd('dash on')]
check('Kanal-Helfer mit DASH-Engine', _r[0].startswith('READY') and _r[1] == 'DOWNLOADS on' and _r[3] == 'DASH on', _r)
RES = []
with sync_playwright() as p:
    ctx, sw, udir = launch(p, extra_args=['--host-resolver-rules=MAP %s 127.0.0.1' % OTHER_NAME, '--no-proxy-server']); ext_id = sw.url.split('/')[2]
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'])
    check('Kopplung', pair_helper(ctx, ext_id, helper) == 'Verbunden')
    for sid, grp, title in RUN:
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
        r = {'id': sid, 'group': grp, 'title': title}
        n0 = len(HITS)
        pg.goto('http://%s/p/%s.html' % (FRONT, sid)); pg.bring_to_front()
        vids = lambda: [x for f in pg.frames for x in (f.evaluate('() => Array.from(document.querySelectorAll("video")).concat(Array.from(document.querySelectorAll("#host")).flatMap((h) => h.shadowRoot ? Array.from(h.shadowRoot.querySelectorAll("video")) : [])).map((v) => [v.currentTime, v.paused, v.readyState])') or [])]
        def playing():
            # r2: die Konkurrenz besteht erst, wenn auch der alte Lader NACH dem Wechsel eine Folge von drei Stücken geladen hat
            if sid == 'r2' and not {'chunk-0-0000%d.m4s' % n for n in (3, 4, 5)} <= {x['path'].rsplit('/', 1)[-1] for x in HITS[n0:]}: return False
            if sid in ('f1c', 'r1', 'r2'): return pg.evaluate('() => window.S4A && S4A.players.length === 2 && S4A.players[1].segs >= 3 && document.getElementById("v0").currentTime > 2')
            if sid in ('f1', 'f1b'): return pg.evaluate('() => window.S4A && S4A.players.length === 2 && S4A.players[1].segs >= 3 && document.getElementById("v0").currentTime > 2')
            # P0-B B3: p1 lädt Init und Stück 1–2 VOR dem loadstart (Vorladen) – die zählen nicht mehr (keine Rückdatierung);
            # die Netzfolge entsteht aus den danach geladenen Stücken 3–5 (Vorlauf 8 s) – warten, bis diese geladen sind
            if sid == 'p1': return pg.evaluate('() => window.S4A && S4A.players.length === 1 && S4A.players[0].segs >= 5') and any(v[0] > 6 for v in vids())
            return any(v[0] > (2 if sid == 'm5' else 6) for v in vids())
        if sid == 'm6':
            wait(lambda: any(v[0] > 1 for v in vids()), 45)
            for f in pg.frames: f.evaluate('() => document.querySelectorAll("video").forEach((v) => { v.muted = false; })')
            wait(lambda: pg.evaluate(js('return !!r.querySelector(".pill.on");')), 15)
            pg.evaluate(js('r.querySelector(".pill.on button[aria-label=\\"Im Videoplayer öffnen\\"]").click(); return true;'))
            pf = [None]; wait(lambda: pf.__setitem__(0, next((f for f in pg.frames if f.evaluate(js('return !!r.querySelector(".vp button[aria-label^=Herunterladen]");'))), None)) or pf[0], 15); pf = pf[0]
            check('[m6] Videoplayer im eingebetteten Fenster offen', bool(pf) and pf != pg.main_frame)
            plist = lambda: pf.evaluate(js('const m = r.querySelector(".vmenu.on"); return m ? Array.from(m.querySelectorAll(".vmlist button, .vmlist .vmi, .vmlist > *")).map((x) => x.innerText.replace(/\\n+/g, " | ").trim()) : [];')) or []
            press = lambda t: pf.evaluate(js('const b = Array.from(r.querySelectorAll(".vmenu.on .vmlist *")).filter((x) => x.innerText && x.innerText.trim().indexOf(%s) === 0).pop(); if (!b) return false; (b.closest("button") || b).click(); return true;' % json.dumps(t)))
            before = helper.cmd('dl-files'); pf.evaluate(js('r.querySelector(".vp button[aria-label^=Herunterladen]").dispatchEvent(new MouseEvent("contextmenu", { bubbles: true })); return true;'))
            wait(lambda: any('DASH' in x for x in plist()), 8); l0 = plist()
            check('[m6] ⬇ im Player nach drei Sekunden: noch kein Angebot, sondern der Hinweis auf den Vergleich', any('Bilder werden verglichen' in x or 'noch zu wenig gesehen' in x for x in l0) and not any(OFFER[:12] in x and 'herunterladen' in x for x in l0), l0)
            off = lambda: next((x for x in plist() if 'herunterladen' in x and 'DASH' in x), '')
            wait(off, 25); l1 = plist()
            check('[m6] … dann von selbst das Angebot, mit den Bildern als Grund', 'Bilder, Länge und Puffer passen zu diesem Video' in ' '.join(l1), l1)
            press(off().split(' | ')[0] or '-'); wait(lambda: any(re.search(r'\d+p · Ton', x) for x in plist()), 15); l2 = plist(); q = next((x for x in l2 if re.search(r'\d+p · Ton', x)), '-')
            press(q.split(' | ')[0]); wait(lambda: any('Ja, speichern' in x for x in plist()), 6); l3 = plist()
            check('[m6] Rückfrage im Player: Länge, Qualität, Hinweis; bis hierher keine Datei', any('Länge 0:20' in x for x in l3) and any('Bilder an mehreren Stellen' in x for x in l3) and helper.cmd('dl-files') == before, [l2, l3])
            press('Ja, speichern'); wait(lambda: helper.cmd('dl-files') != before, 25); new = [x for x in helper.cmd('dl-files').split(' ')[1:] if x not in before.split(' ')[1:]]
            check('[m6] „Ja, speichern“: genau eine WebM-Datei', len(new) == 1 and '.webm' in new[0], new)
            check('[m6] alle Abrufe von Kadri und Helfer ohne Cookies und Anmeldung', not [x for x in HITS[n0:] if x['path'].startswith('/m/') and (x['cookie'] or x['auth'])])
            pg.close(); continue
        r['plays'] = wait(playing, 45)
        for f in pg.frames:
            try: f.evaluate('() => { document.querySelectorAll("video").forEach((v) => { v.muted = false; }); document.querySelectorAll("#host").forEach((h) => h.shadowRoot && h.shadowRoot.querySelectorAll("video").forEach((v) => { v.muted = false; })); }')
            except Exception: pass
        time.sleep(1.5)
        r['video'] = vids()
        # Stückabrufe des Browsers bis hierher (nur Datei + Zeit relativ, für die Auswertung des Prüfstands)
        r['seg_hits'] = [[round(x['t'] - HITS[n0]['t'], 1), x['host'].split(':')[0], x['path'].rsplit('/', 1)[-1]] for x in HITS[n0:] if re.search(r'\.(m4s|webm|mp4)$', x['path'])]
        r['own'] = None
        try: r['own'] = pg.evaluate('() => window.S4A ? S4A.players.map((p) => ({ segs: p.segs, err: p.err })) : null')
        except Exception: pass
        # Diagnose (anonym) – zuerst Hauptfenster, sonst das Fenster mit dem Video
        def diag(frame_all=False):
            tab = sw.evaluate('async () => (await chrome.tabs.query({})).filter((t) => /\\/p\\//.test(t.url)).pop().id')
            pg.evaluate('() => navigator.clipboard.writeText("-")')
            if frame_all: sw.evaluate('(t) => chrome.tabs.sendMessage(t, { t: "kadri-menu" })', tab)
            else: sw.evaluate('(t) => chrome.tabs.sendMessage(t, { t: "kadri-menu" }, { frameId: 0 })', tab)
            fr = [None]
            order = [f for f in pg.frames if f != pg.main_frame] + [pg.main_frame] if frame_all else [pg.main_frame]
            wait(lambda: fr.__setitem__(0, next((f for f in order if f.evaluate(js('return !!r.querySelector(".diag .danon");'))), None)) or fr[0], 8)
            if not fr[0]: return ''
            fr[0].evaluate(js('r.querySelector(".diag .danon").click(); return true;'))
            got = ['']
            wait(lambda: got.__setitem__(0, pg.evaluate('() => navigator.clipboard.readText()')) or got[0].startswith('Kadri – anonymisierte Diagnose'), 8)
            for f in pg.frames:
                try: f.evaluate(js('const b = Array.from(r.querySelectorAll(".diag button")).find((x) => x.textContent === "Schließen"); if (b) b.click(); return true;'))
                except Exception: pass
            return got[0]
        # Diagnose des Fensters, in dem das Video läuft: lange auf ▶ der Pille drücken (wie auf dem Gerät, src/035)
        cdp = ctx.new_cdp_session(pg)
        def diag_press(raw=False):
            if not wait(lambda: pg.evaluate(js('return !!r.querySelector(".pill.on button[aria-label=\\"Im Videoplayer öffnen\\"]");')), 12): return ''
            rc = pg.evaluate(js('const b = r.querySelector(".pill.on button[aria-label=\\"Im Videoplayer öffnen\\"]").getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2];'))
            pg.evaluate('() => navigator.clipboard.writeText("-")')
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': rc[0], 'y': rc[1]}]}); time.sleep(1.0)
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            got = ['']
            wait(lambda: got.__setitem__(0, pg.evaluate('() => navigator.clipboard.readText()')) or got[0].startswith('Kadri – anonymisierte Diagnose'), 8)
            # nur die anonyme Fassung übernehmen (bei einem Video im Hauptfenster bzw. im srcdoc-Fenster kopiert der Langdruck die
            # vollständige lokale Diagnose mit Adressen – die gehört nicht ins Protokoll)
            if raw: return got[0]
            return got[0] if got[0].startswith('Kadri – anonymisierte Diagnose') else ''
        dg = diag()
        if sid in ('a1', 'c2'): r['longpress'] = diag_press(raw=True)   # S4b: Langdruck oben auf ▶ (Video im Hauptfenster bzw. srcdoc)
        if sid.startswith('c'):
            dg2 = diag_press()
            if dg2: r['diag_frame'] = dg2
        r['diag'] = dg
        allg = dg + '\n' + r.get('diag_frame', '')
        r['lines'] = [l for l in allg.split('\n') if l.strip().startswith(KEEP) or 'Bindung' in l]
        b = re.findall(r'dash:manifest · Bindung (\w+)\(([^)]*)\)', allg); r['bindung'] = b
        r['bound'] = any(x[0] == 'bound' for x in b)
        r['pruef'] = re.findall(r'Ergebnis (Netzfolge passt|\w+) \(([^)]*)\)(?: · ([^\n·]+))?', allg)
        # Menü
        it = []
        n_menu = len(HITS)
        files_before = helper.cmd('dl-files')
        journal = lambda: sw.evaluate('async () => (await chrome.storage.local.get("kadri-dl-jobs"))["kadri-dl-jobs"] || []')
        jobs_before = journal()
        if wait(lambda: pg.evaluate(js('return !!r.querySelector(".pill.on");')), 12):
            time.sleep(0.3)
            pg.evaluate(js('r.querySelector(".pill.on button[aria-label=\\"Video speichern\\"]").click(); return true;'))
            wait(lambda: any(x[0] != 'Schließen' for x in (pg.evaluate(js(ITEMS)) or [])), 24 if sid[0] == 'm' or sid in PICS else 15)
            it = [x for x in (pg.evaluate(js(ITEMS)) or []) if x[0] != 'Schließen']
        else: r['pill'] = False
        r['menu'] = it
        r['offer'] = OFFER in [x[0] for x in it]
        time.sleep(0.5)
        # Das MPD ist bereits gelesen. Eine Neuplanung würde erneut auf das MPD zugreifen.
        r['mpd_after_menu'] = sum(x['path'].endswith('.mpd') for x in HITS[n_menu:])
        check('[%s] Vor einer Auswahl: kein Helfer-Plan, neuer Job oder Datei' % sid,
              r['mpd_after_menu'] == 0 and journal() == jobs_before and helper.cmd('dl-files') == files_before)
        if sid not in MATCH:
            check('[%s] Produkt: keine Bindung, kein DASH-Angebot' % sid, not r['bound'] and not r['offer'], [r['bindung'], it])
            # Der Pufferbeleg sagt nur „diese Stücke laufen in diesem Video“ – das kann auch bei einem nicht eindeutigen Stream stimmen
            # (d8: vermischte Server-Alternativen, r2: zweites Manifest). Entscheidend: nie Bindung UND Beleg zusammen.
            check('[%s] In der Diagnose nie zugleich gebunden und belegt' % sid, not any(x[0] == 'Netzfolge passt' and 'am Video belegt' in x[2] for x in r['pruef']), r['pruef'])
        else:
            kind = 'WebM' if sid in WEBM else 'MP4'
            if sid in PICS:
                # nach dem ⬇-Tipp noch einmal lesen: die Diagnose oben war vor dem Vergleich
                it2 = [x[1] for x in it if x[0] == OFFER]; pics = [x for x in HITS[n0:] if '/m/' in x['path'] and re.search(r'chunk-[01](?:[va]\d)?-\d+\.(webm|m4s)$', x['path'])] if sid[0] == 'm' else [1]
                check('[%s] Bildvergleich belegt das Video, Angebot mit richtigem Format' % sid, it2 == ['mit Kadri Helper · Qualität wählbar'], [r['pruef'], it])
                check('[%s] … dafür nur wenige Stücke gelesen, ohne Cookies und Anmeldung' % sid, 1 <= len(pics) <= (6 if sid == 'm8' else 5) and not [x for x in pics if x != 1 and (x['cookie'] or x['auth'])], [x if x == 1 else x['path'] for x in pics])
            else: check('[%s] Netzfolge und Beleg am Video passen, Angebot mit richtigem Format' % sid, any(x[0] == 'Netzfolge passt' and x[2].startswith('am Video belegt') for x in r['pruef'])
                  and [x[1] for x in it if x[0] == OFFER] == ['mit Kadri Helper · Qualität wählbar'], [r['pruef'], it])
        if sid in SAVE and r['offer']:
            tap = lambda t: pg.evaluate(js('const b = Array.from(r.querySelectorAll(".dlm .dli")).find((x) => (x.getAttribute("aria-label") || (x.querySelector("span > span") || x.firstChild).textContent).indexOf(%s) === 0); if (b) b.click(); return !!b;' % json.dumps(t)))
            head = lambda: pg.evaluate(js('const h = r.querySelector(".dlm .dlh"); return h ? h.textContent : "";')) or ''
            rows = lambda: [x for x in (pg.evaluate(js(ITEMS)) or []) if x[0] != 'Schließen']
            tap(OFFER)
            wait(lambda: head() == 'Qualität wählen', 20)
            opts = rows(); many = sid in ('m7', 'm8', 'm10', 'm11')   # zehn Tonspuren: zweiter Schritt
            check('[%s] Auswahl der Qualität: Optionen mit Format' % sid, head() == 'Qualität wählen' and opts and all(re.match(r'(\d+p|\d+ × \d+)$', x[0]) for x in opts)
                  and all(x[1].endswith('VP9 + Opus (WebM)' if sid in WEBM else 'H.264 + AAC (MP4)') and ('Ton: ' in x[1]) != many for x in opts), [head(), opts])
            check('[%s] Kein Hinweis von eben schimmert hinter der Auswahl durch' % sid, not pg.evaluate(js('return !!r.querySelector(".toast.on");')))
            tap(opts[0][0] if opts else '-')
            if many:
                wait(lambda: head() == 'Ton wählen', 8); snd = rows(); r['ton'] = snd
                want = [SOUNDS[4]] + SOUNDS[:4] + SOUNDS[5:] if sid == 'm7' else ['Tonspur %d' % i for i in range(1, 11)]
                check('[%s] Auswahl des Tons: %s' % (sid, 'Namen aus dem Menü der Seite, der dort gewählte zuerst' if sid == 'm7' else 'zehn nummerierte Spuren'), head() == 'Ton wählen' and [x[0] for x in snd] == want + ['Andere Qualität wählen']
                      and (sid != 'm7' or (snd[0][1] == 'auf der Seite gewählt · Tonspur 5' and all('laut Seite' in x[1] for x in snd[1:-1]))), [head(), snd])
                tap('Andere Qualität wählen'); check('[%s] … zurück zur Qualität und wieder zum Ton' % sid, wait(lambda: head() == 'Qualität wählen', 8) and not tap(opts[0][0]) is None and wait(lambda: head() == 'Ton wählen', 8), head())
                tap(want[3])
            wait(lambda: head() == 'Video speichern?', 8); time.sleep(0.4)
            ask = rows()
            check('[%s] Rückfrage mit Titel, Länge und Qualität – bis hierher kein Auftrag' % sid, head() == 'Video speichern?' and len(ask) == 3 and ask[0][0] == 'S4a' and re.match(r'Länge 0:20 · (\d+p( \(\d+ × \d+\))?|\d+ × \d+) · Ton: ', ask[0][1]) and (not many or (SOUNDS[2] + ' (laut Seite, Tonspur 3)' if sid == 'm7' else 'Tonspur 4') in ask[0][1])
                  and ask[2][0] == 'Ja, speichern' and journal() == jobs_before and helper.cmd('dl-files') == files_before, [head(), ask])
            n_save = len(HITS); tap('Ja, speichern')
            wait(lambda: helper.cmd('dl-files') != files_before, 25)
            fl = helper.cmd('dl-files').split(' ')[1:]; old = files_before.split(' ')[1:]
            new = [x for x in fl if x not in old]
            check('[%s] „Ja, speichern“: genau ein Auftrag, genau eine Datei (%s)' % (sid, kind), len(journal()) == len(jobs_before) + 1 and len(new) == 1 and ('.webm' in new[0]) == (sid in WEBM), [new, [x.get('state') for x in journal()][:3]])
            if sid in ('m7', 'm8', 'm10', 'm11'):
                srvs = {x['host'] for x in HITS[n_save:] if x['path'].startswith('/m/%s/chunk-' % sid)}
                check('[%s] Der Helfer lädt genau von dem verglichenen Server' % sid, srvs == {OTHER}, sorted(srvs))
            if sid in ('m7', 'm11', 'a6', 'a1'):   # Manifest: nach dem Bildvergleich gibt es Kadri mit; sonst lädt der Helfer selbst und bekommt es nur, wenn seines anders ist
                n = sum(x['path'].endswith('.mpd') for x in HITS[n_menu:])
                check('[%s] Der Helfer lädt das Manifest %s' % (sid, {'a1': 'wie bisher selbst', 'a6': 'einmal selbst, dann nimmt er das von Kadri'}.get(sid, 'nicht noch einmal')), n >= 1 if sid == 'a1' else n == (1 if sid == 'a6' else 0), n)
            check('[%s] Der Helfer bekommt keine Cookies und keine Anmeldung' % sid, not [x for x in HITS[n_menu:] if x['cookie'] or x['auth']])
        if sid == 'u3':
            check('[u3] Kein Stückabruf mit der Query der Anfrageadresse', not any(
                's4a-tokenA' in x['q'] for x in HITS if '/m/u3/' in x['path'] and x['path'].endswith('.m4s')))
        if sid in ('c1', 'c3', 'c1n', 'c1w', 'c1t', 'c1x'):
            check('[%s] Relay: Angebot steht im Hauptfenster (einmal)' % sid, len([1 for x in it if x[0] == OFFER]) == 1, it)
        try: pg.evaluate(js('const b = r.querySelector(".dlm .dlx"); if (b) b.click(); return true;'))
        except Exception: pass
        r['errs'] = errs
        r['anon'] = not re.search(r'://|127\.0\.0|example\.org|manifest\.mpd|chunk-|init-\d|/m/|s4a-token|sig=', allg)
        RES.append(r)
        print('[%s] spielt=%s Prüfung=%s Menü=%s' % (sid, r['plays'], r['pruef'][:2], it[:3]))
        for l in r['lines']: print('     ' + l.strip()[:260])
        check('[%s] Diagnose anonym' % sid, r['anon'])
        if sid == 'm2': check('[m2] Anderes Video: kein Angebot, keine Bindung', not r['offer'] and not r['bound'], it)
        # ---- S4b: Ebenen und Meldungen (hart) ----
        if sid in PICS | {'m2', 'm3', 'm9'}:   # Stand nach dem Vergleich
            allg = diag() + '\n' + (diag_press() if sid in ('m1', 'm7', 'm10', 'm11') else ''); r['anon'] = r['anon'] and not re.search(r'://|127\.0\.0|example\.org|manifest\.mpd|chunk-|init-\d|/m/|/t/|s4a-token', allg)
            pz = re.search(r'DASH-Bildvergleich 1/1: (passt|nicht belegt: \S+) · gleiche Bilder (\d+) · andere (\d+) · ohne Aussage (\d+) · gemerkt (\d+) · gelesene Stücke (\d+) \((\d+) KB\) · Pufferkanten passend (\d+) daneben (\d+)', allg)
            print('     ' + (pz.group(0) if pz else 'KEINE BILDZEILE'))
            check('[%s] Diagnose nennt das Ergebnis des Bildvergleichs, weiter anonym' % sid, bool(pz) and r['anon'] and pz[1] == {'m2': 'nicht belegt: bild-anders', 'm3': 'nicht belegt: server', 'm9': 'nicht belegt: server'}.get(sid, 'passt') and (sid not in PICS or int(pz[2]) >= 6 and int(pz[3]) <= int(pz[2]) // 6), pz and pz.groups())
        if sid in LV:
            want_lv, want_msg, want_sub = LV[sid]
            lvl = next((l.strip() for l in allg.split('\n') if l.strip().startswith('DASH-Ebenen:')), '')
            mm = re.search(r'erste blockierende Ebene (\S+)(?: \((\S+)\))?', lvl)
            got_lv = None if not lvl else (mm.group(2) or mm.group(1)) if mm else '?'
            r['levels'] = lvl
            if sid in PROFILE:
                check('[%s] E3-Profilgrund bleibt sichtbar' % sid, ' · E3 ' + PROFILE[sid] + ' · ' in lvl, lvl)
            check('[%s] Ebenen: erste blockierende Ebene %s' % (sid, want_lv), got_lv == want_lv, lvl or '(keine DASH-Ebenen-Zeile)')
            if want_msg:
                m0 = it[0] if it else ['', '']
                check('[%s] Menü: „%s“' % (sid, want_msg), m0[0] == want_msg and (not want_sub or re.search(want_sub, m0[1])), m0)
                hint = next((l for l in allg.split('\n') if 'Hinweis im Menü: ' in l), '').split('Hinweis im Menü: ', 1)[-1]
                check('[%s] Diagnose nennt denselben Hinweis wie das Menü (eine Entscheidungsfunktion)' % sid, hint == (m0[0] + (' – ' + m0[1] if m0[1] else '')), [hint, m0])
        if sid in INVISIBLE:
            check('[%s] Diagnosevertrag verdeckter Player: keine DASH-Aussage in Menü und Diagnose (keine Ebenen-, Epochen-, Stückzeile)' % sid,
                  not any('DASH' in (x[0] + x[1]) for x in it) and not re.search(r'^\s*(DASH-Ebenen|DASH-Stückprüfung|DASH-Manifest):', allg, re.M), [it, [l for l in allg.split('\n') if 'DASH' in l][:4]])
        check('[%s] Menü ohne „derzeit nicht unterstützt“' % sid, not any('derzeit nicht unterstützt' in (x[0] + x[1]) for x in it), it)
        if 'longpress' in r:
            lp = r['longpress']
            check('[%s] Langdruck auf ▶ kopiert die anonymisierte Diagnose (keine Adresse, kein Token)' % sid, lp.startswith('Kadri – anonymisierte Diagnose')
                  and not re.search(r'://|127\.0\.0|example\.org|manifest\.mpd|chunk-|/m/|/p/|s4a-token|sig=', lp), lp[:200])
        pg.close()
    ctx.close()
helper.stop()
srv.shutdown()
shutdown()
if OUTDIR:
    os.makedirs(OUTDIR, exist_ok=True)
    json.dump(RES, open(os.path.join(OUTDIR, 's4a-matrix.json'), 'w'), ensure_ascii=False, indent=1)
done()
