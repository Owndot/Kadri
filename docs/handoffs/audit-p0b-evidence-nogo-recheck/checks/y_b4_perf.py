# Re-Audit P0-B B4 §6.2 – Laufzeit/Speicher von dashFingerprint + dashSegmentIndex (echte src/038+039) an eigenen
# Grenzfall-MPDs (erzeugt im Speicher, deterministisch), Median aus 5 Läufen je Stand, Heap-Zuwachs (precise memory info).
#   python3 y_b4_perf.py <kadri-arbeitsbaum>
import os, statistics, sys, json
from playwright.sync_api import sync_playwright
WT = sys.argv[1]
SRC = open(os.path.join(WT, 'src', '038-dash-manifest.js'), encoding='utf-8').read() + '\n' + open(os.path.join(WT, 'src', '039-dash-fingerprint.js'), encoding='utf-8').read()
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
    ('64 Proj., 8V+1A, Timeline 19999 S, 7200 s Stücke (Größe)', mk(8, 4, 8, 2, 19999, True, d=7200)),
    ('32 Proj., 40V+1A, Timeline 5000 S', mk(40, 2, 8, 2, 5000, True)),
    ('1 Proj., 64V+1A, Timeline 19999 S', mk(64, 1, 1, 1, 19999, True)),
    ('256 Proj. (>64), 8V+1A, Timeline 19999 S', mk(8, 8, 8, 4, 19999, True)),
]
JS = r'''
window.__p = (t, u) => {
  const h0 = performance.memory.usedJSHeapSize, t0 = performance.now();
  const pp = dashParse(t);
  if (pp.error) return { error: pp.error };
  const f = dashFingerprint(t, pp, u);
  const t1 = performance.now();
  const uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
  const win = f && f.fp && Array.isArray(f.win) ? f.win : null;
  const ix = dashSegmentIndex(pp, u, uq, win);
  const t2 = performance.now();
  window.__keep = [pp, f, ix];
  return { fp: t1 - t0, ix: t2 - t1, all: t2 - t0, heap: performance.memory.usedJSHeapSize - h0, reps: ix.reps.length, noplan: ix.noplan, overflow: ix.overflow,
    plan: win && win.plan ? { limit: win.plan.limit, proj: win.plan.projections, adm: win.plan.admitted, keys: win.plan.admit.size } : null, fpErr: (f && f.error) || '' };
};
'''
with sync_playwright() as p:
    br = p.chromium.launch(args=['--enable-precise-memory-info', '--js-flags=--expose-gc'])
    for name, text in CASES:
        runs = []
        for i in range(5):
            pg = br.new_page(); pg.goto('about:blank'); pg.add_script_tag(content=SRC); pg.add_script_tag(content=JS)
            pg.evaluate('() => window.gc && window.gc()')
            runs.append(pg.evaluate('([t,u]) => window.__p(t,u)', [text, 'https://cdn.example/m/manifest.mpd'])); pg.close()
        r = runs[0]
        med = lambda k: round(statistics.median(x.get(k, 0) for x in runs), 1)
        print('%-58s %7d B  fp %7.1f ms  index %6.1f ms  gesamt %7.1f ms (max %7.1f)  Heap %5.1f MB  reps %d noplan %d plan %s %s' % (
            name, len(text), med('fp'), med('ix'), med('all'), max(x.get('all', 0) for x in runs), statistics.median(x.get('heap', 0) for x in runs) / 1e6,
            r.get('reps', -1), r.get('noplan', -1), json.dumps(r.get('plan')), r.get('fpErr') or r.get('error') or ''), flush=True)
    br.close()
