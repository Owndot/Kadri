# H3 (R-PERF) – Vergleichsmessung Hauptthreadzeit der MPD-Auswertung, Basis gegen Endstand, unter gleichen Bedingungen.
# Abgeleitet von y_b4_perf.py (audit/p0b-evidence-nogo-recheck): dieselben sechs Grenzfall-MPDs, derselbe Aufbau (frische Seite je
# Lauf, Median aus N Läufen), zusätzlich
#  - Zusammensetzung wie im Produkt (src/040 notePlaylist): dashParse → dashFingerprint → dashSegmentIndex, beim Endstand je
#    mit dem Produktbudget (dashWithBudget, src/038 DASH_BUDGET), bei der Basis ohne (dort gibt es keins);
#  - die Vorprüfung dashGateFor (Angebotspfad) als eigene Stufe;
#  - beide Bäume im selben Browserprozess, Läufe abwechselnd (Basis, Ende, Basis, Ende …), damit Last und Wärme beide treffen.
#   python3 h3_perf_compare.py <basis-arbeitsbaum> <end-arbeitsbaum> [läufe=5]
import json, os, statistics, sys
from playwright.sync_api import sync_playwright

BASE, END = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 5
src = lambda wt: open(os.path.join(wt, 'src', '038-dash-manifest.js'), encoding='utf-8').read() + '\n' + open(os.path.join(wt, 'src', '039-dash-fingerprint.js'), encoding='utf-8').read()
H = '<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT%dS" profiles="urn:mpeg:dash:profile:isoff-live:2011">%s<Period id="0">%s</Period></MPD>'
B = lambda xs: ''.join('<BaseURL>%s</BaseURL>' % x for x in xs)
def tl(n, d): return '<SegmentTimeline>' + ''.join('<S t="%d" d="%d"/>' % (i * d, d) for i in range(n)) + '</SegmentTimeline>'
def mk(nv, vb, ab, mb, n, timeline, d=2):
    seg = ('<SegmentTemplate timescale="1" initialization="$RepresentationID$-i.mp4" media="$RepresentationID$-$Time$.m4s">%s</SegmentTemplate>' % tl(n, d)) if timeline \
        else '<SegmentTemplate timescale="1" initialization="$RepresentationID$-i.mp4" media="$RepresentationID$-$Number$.m4s" startNumber="1" duration="%d"/>' % d
    v = '<AdaptationSet contentType="video">%s%s%s</AdaptationSet>' % (B(['v%d/' % i for i in range(vb)]) if vb > 1 else '', seg,
        ''.join('<Representation id="v%d" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="%d" width="640" height="360"/>' % (i, 100000 + i) for i in range(nv)))
    a = '<AdaptationSet contentType="audio">%s%s<Representation id="a0" mimeType="audio/mp4" codecs="mp4a.40.2" bandwidth="48000"/></AdaptationSet>' % (B(['a%d/' % i for i in range(ab)]) if ab > 1 else '', seg)
    return H % (n * d, B(['https://m%d.example/' % i for i in range(mb)]) if mb > 1 else '', v + a)
CASES = [
    ('64 Proj., 5V+1A, $Number$, 3600 Stücke', mk(5, 4, 8, 2, 3600, False)),
    ('64 Proj., 8V+1A, Timeline 19999 S je Set', mk(8, 4, 8, 2, 19999, True)),
    ('64 Proj., 8V+1A, Timeline 19999 S, 7200 s Stücke', mk(8, 4, 8, 2, 19999, True, d=7200)),
    ('32 Proj., 40V+1A, Timeline 5000 S', mk(40, 2, 8, 2, 5000, True)),
    ('1 Proj., 64V+1A, Timeline 19999 S', mk(64, 1, 1, 1, 19999, True)),
    ('256 Proj. (>64), 8V+1A, Timeline 19999 S', mk(8, 8, 8, 4, 19999, True)),
]
JS = r'''
window.__p = (t, u) => {
  const W = (k, fn) => typeof dashWithBudget === 'function' ? dashWithBudget(DASH_BUDGET[k], fn).v : fn();
  const t0 = performance.now();
  const pp = dashParse(t);
  if (pp.error) return { error: pp.error };
  const t1 = performance.now();
  const f = W('fp', () => dashFingerprint(t, pp, u));
  const t2 = performance.now();
  const uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
  const win = f && f.fp && Array.isArray(f.win) ? f.win : null;
  const ix = W('index', () => dashSegmentIndex(pp, u, uq, win));
  const t3 = performance.now();
  const g = W('gate', () => dashGateFor(t, pp, u, null));
  const t4 = performance.now();
  window.__keep = [pp, f, ix, g];
  return { parse: t1 - t0, fp: t2 - t1, ix: t3 - t2, gate: t4 - t3, note: t3 - t0, reps: ix.reps.length, fpErr: (f && f.error) || '', time: !!ix.time,
    adm: win && win.plan ? win.plan.admitted : null };
};
'''
U = 'https://cdn.example/m/manifest.mpd'
with sync_playwright() as p:
    br = p.chromium.launch(args=['--js-flags=--expose-gc'])
    S = {'basis': src(BASE), 'ende': src(END)}
    print('Läufe je Fall und Stand: %d (abwechselnd), Chromium %s' % (N, br.version), flush=True)
    print('%-44s %-5s %8s %8s %8s %8s %10s %10s  %s' % ('Fall', 'Stand', 'Parse', 'Abdruck', 'Index', 'Vorprüf.', 'note (Med)', 'note (max)', 'Ergebnis'), flush=True)
    for name, text in CASES:
        runs = {'basis': [], 'ende': []}
        for i in range(N):
            for k in ('basis', 'ende'):
                pg = br.new_page(); pg.goto('about:blank'); pg.add_script_tag(content=S[k]); pg.add_script_tag(content=JS)
                pg.evaluate('() => window.gc && window.gc()')
                runs[k].append(pg.evaluate('([t,u]) => window.__p(t,u)', [text, U])); pg.close()
        for k in ('basis', 'ende'):
            rs = runs[k]; med = lambda f: statistics.median(x.get(f, 0) for x in rs)
            r0 = rs[0]
            print('%-44s %-5s %8.1f %8.1f %8.1f %8.1f %10.1f %10.1f  %s' % (name, k, med('parse'), med('fp'), med('ix'), med('gate'), med('note'), max(x.get('note', 0) for x in rs),
                  json.dumps({'fpErr': r0.get('fpErr'), 'reps': r0.get('reps'), 'time': r0.get('time'), 'adm': r0.get('adm')})), flush=True)
    br.close()
