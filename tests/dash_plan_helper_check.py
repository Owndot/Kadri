# P0-B NO-GO B4 (F-B4-1..4): Kadris Stückindex (echte src/038 + src/039, Zusammensetzung wie src/040 notePlaylist:
# dashParse -> dashFingerprint -> dashSegmentIndex(parsed, url, urlq, f.win) -> dashMatchSegment) gegen das Modell des
# gepinnten Helpers – AUSSERHALB von Kadris Entscheider: tests/dash_ref/HelperPlanRef.java ruft die echten Klassen
# de.evp.helfer.dash (DashManifest.parse, DashPlan.build) und die Download-Optionen de.evp.helfer.dashdl.DashEngine.options
# auf (Helper unverändert; Klassen aus dem Helper-Harness, HELPER_HOST_DIR/classes).
#
# Referenz M[u] = Menge der (Darstellung, Position) einer Stückadresse u über ALLE zulässigen vollständigen BaseURL-Projektionen
# (Projektion zulässig: DashPlan baut und die Darstellung gehört zu den Download-Optionen des Helpers). Harte Eigenschaften:
#   PLAN/SOUND  jeder Kadri-Treffer (g, k) für u erfüllt M[u] == {(g, k)} – kein Treffer außerhalb des zulässigen Plans
#               (Text/Bild, HEVC, HE-AAC, ausgeschlossene Projektion), keine falsche Position
#   AMBIG       |M[u]| > 1 (verschiedene Darstellungen/Positionen unter zulässigen Projektionen) -> kein Treffer (kein first-wins)
#   REJECT      keine zulässige Projektion (Plan abgelehnt: Mehrperioden, Live, Kollision, Adressierung, Grenzen) -> 0 Treffer
#   COMPL       jede eindeutige Adresse (|M[u]| == 1) wird genau so zugeordnet (zulässige Qualitäten/Alternativen nicht verloren)
#   REF         handgerechnete Fenster = Kadri-Manifestfenster (f.win) = Helper-Fenster (FIRST)
# Dazu Laufzeit/Speicher je MPD (gemessen, mit fester Obergrenze) und ein Grenzfall mit vielen Projektionen.
#   python3 tests/dash_plan_helper_check.py      (HELPER_HOST_DIR = Helper-Harness mit classes/)
import itertools, os, re, shutil, subprocess, tempfile, time, xml.etree.ElementTree as ET
from common import *   # noqa: E402

ROOT = os.path.join(HERE, '..')
FIX = os.path.join(WEB, 'dash')
DOC = 'https://cdn.example/m/manifest.mpd'
NS = '{urn:mpeg:dash:schema:mpd:2011}'
SRC = open(os.path.join(ROOT, 'src', '038-dash-manifest.js'), encoding='utf-8').read() + '\n' + open(os.path.join(ROOT, 'src', '039-dash-fingerprint.js'), encoding='utf-8').read()
HARN = os.environ.get('HELPER_HOST_DIR') or ''
CLS = os.path.join(HARN, 'classes')
pre = bool(HARN) and os.path.isfile(os.path.join(CLS, 'de', 'evp', 'helfer', 'dash', 'DashPlan.class')) and os.path.isfile(os.path.join(CLS, 'de', 'evp', 'helfer', 'dashdl', 'DashEngine.class')) and shutil.which('javac')
JDIR = tempfile.mkdtemp(prefix='kadri-helperref-')
if pre:
    cp = subprocess.run(['javac', '-cp', CLS, '-d', JDIR, os.path.join(HERE, 'dash_ref', 'HelperPlanRef.java')], capture_output=True, text=True)
    pre = cp.returncode == 0
guarded('Helper-Referenz (HelperPlanRef gegen die Klassen des Helper-Harness) übersetzt', True, pre, why='HELPER_HOST_DIR/classes oder javac fehlt')

_hc = {}
def helper(path, sel):
    k = (path, sel)
    if k not in _hc:
        out = subprocess.run(['java', '-cp', CLS + ':' + JDIR, 'HelperPlanRef', path, DOC, sel or 'FIRST'], capture_output=True, text=True).stdout
        _hc[k] = json.loads([l for l in out.splitlines() if l.startswith('{')][-1])
    return _hc[k]

# Elemente mit mehreren BaseURL (Schlüssel wie BaseSelection: m, p<n>, s<n>, r<n>, Nummern über das ganze MPD)
def multi_keys(text):
    root = ET.fromstring(text.encode('utf-8'))
    out = []
    nb = lambda e: len(e.findall(NS + 'BaseURL'))
    if nb(root) > 1: out.append(('m', nb(root)))
    s = r = 0
    for pi, per in enumerate(root.findall(NS + 'Period')):
        if nb(per) > 1: out.append(('p%d' % pi, nb(per)))
        for a in per.findall(NS + 'AdaptationSet'):
            if nb(a) > 1: out.append(('s%d' % s, nb(a)))
            for rep in a.findall(NS + 'Representation'):
                if nb(rep) > 1: out.append(('r%d' % r, nb(rep)))
                r += 1
            s += 1
    return out

def projections(text):
    ks = multi_keys(text)
    if not ks: return [None]
    combos = list(itertools.product(*[range(n) for _, n in ks]))
    if len(combos) > 256: return None
    return [';'.join('%s:%d' % (k, i) for (k, _), i in zip(ks, c)) for c in combos]

JS = r'''
window.__k = (t, u, keys) => {
  const pp = dashParse(t);
  if (pp.error) return { error: pp.error };
  const h0 = performance.memory ? performance.memory.usedJSHeapSize : 0, t0 = performance.now();
  const f = dashFingerprint(t, pp, u);
  const uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
  const win = f && f.fp && Array.isArray(f.win) ? f.win : null;
  const ix = dashSegmentIndex(pp, u, uq, win);
  const ms = performance.now() - t0, heap = performance.memory ? performance.memory.usedJSHeapSize - h0 : 0;
  return { fpErr: (f && f.error) || '', win: win ? Array.from(win) : null, reps: ix.reps.length, noplan: ix.noplan, overflow: ix.overflow, ms: ms, heap: heap,
    m: keys.map((k) => { const x = dashMatchSegment(ix, dashUrlKey(k)); return x ? { rep: x.rep, idx: x.idx, init: !!x.init, alt: x.alt || '' } : null; }),
    norm: keys.map((k) => dashUrlKey(k)) };
};
'''

def neighbours(urls):
    out = set()
    for u in urls:
        m = list(re.finditer(r'\d+', re.sub(r'\.[A-Za-z0-9]+$', '', u.split('?')[0])))
        if not m: continue
        x = m[-1]; v = int(x.group(0)); w = len(x.group(0)) if x.group(0).startswith('0') and len(x.group(0)) > 1 else 0
        for d in list(range(-3, 4)) + [-20, 20]:
            n = v + d
            if n < 0: continue
            s = str(n).zfill(w) if w else str(n)
            out.add(u[:x.start()] + s + u[x.end():])
    return out

# handgerechnete Manifestfenster (first, count) je Darstellung – unabhängig hergeleitet (Audit-Bericht §8.3)
REF = {
    'g02-number-duration.mpd': {0: (0, 5)}, 's04-windows-differ.mpd': {0: (0, 3), 1: (0, 6), 2: (0, 3)},
    's05-time-r-1.mpd': {0: (1, 11), 1: (0, 9)}, 's12-number-timeline-pto.mpd': {0: (2, 4)}, 's01-two-periods.mpd': {0: (0, 2), 2: (0, 3)},
    's02-text-image-first.mpd': {0: (0, 10), 1: (0, 4), 2: (0, 5), 3: (0, 5)}, 's03-excluded-middle.mpd': {0: None, 1: (0, 5)},
}
SUMMARY = {}

def run_one(pg, path, name):
    text = open(path, encoding='utf-8').read()
    projs = projections(text)
    if projs is None:
        check('%s: Projektionen aufzählbar (≤ 256)' % name, False); return
    M, urls, adm, rejected = {}, set(), [], []
    for sel in projs:
        h = helper(path, sel)
        if 'error' in h: rejected.append((sel, h['error'])); continue
        for r in h['reps']:
            urls.update(r['urls'])
        eng = h.get('engineTracks')
        if not isinstance(eng, list): rejected.append((sel, eng)); continue
        adm.append(sel)
        for r in h['reps']:
            if r['excluded'] or r['i'] not in eng: continue
            for i, u in enumerate(r['urls']): M.setdefault(u, set()).add((r['i'], r['first'] + i))
    cand = sorted(x for x in (urls | neighbours(urls)) if x)
    k = pg.evaluate('([t,u,k]) => window.__k(t,u,k)', [text, DOC, cand])
    if 'error' in k:
        check('%s: Kadri liest das MPD' % name, False, k); return
    norm = dict(zip(cand, k['norm']))
    MN = {}
    for u, s in M.items(): MN.setdefault(norm.get(u) or u, set()).update(s)
    bad_plan, bad_amb, bad_pos, hits = [], [], [], 0
    for u, m in zip(cand, k['m']):
        if not m or m['init']: continue
        hits += 1
        want = MN.get(norm[u], set())
        if not want: bad_plan.append((u[-48:], m['rep'], m['idx'], m['alt']))
        elif len(want) > 1: bad_amb.append((u[-48:], m['rep'], m['idx'], sorted(want)))
        elif (m['rep'], m['idx']) not in want: bad_pos.append((u[-48:], (m['rep'], m['idx']), sorted(want)))
    SUMMARY[name] = {'hits': hits, 'offplan': len(bad_plan), 'amb': len(bad_amb), 'adm': len(adm), 'proj': len(projs), 'ms': round(k['ms'], 1), 'heap': k['heap']}
    check('%s: PLAN – kein Treffer außerhalb des zulässigen Helper-Plans (Treffer %d, außerhalb %d, zulässige Projektionen %d/%d)'
          % (name, hits, len(bad_plan), len(adm), len(projs)), not bad_plan, bad_plan[:4])
    check('%s: AMBIG – keine Zuordnung mehrdeutiger Adressen (kein first-wins)' % name, not bad_amb, bad_amb[:4])
    check('%s: SOUND – Treffer genau an der Position des Helper-Modells' % name, not bad_pos, bad_pos[:4])
    if not adm:
        check('%s: REJECT – Plan in jeder Projektion abgelehnt (%s) → keine Planfenster, 0 Treffer' % (name, rejected[0][1] if rejected else '?'), hits == 0, hits)
    # COMPL: eindeutige Adressen werden zugeordnet (zulässige Qualitäten/Alternativen bleiben erhalten)
    idx = {norm[u]: m for u, m in zip(cand, k['m'])}
    miss = [(u[-48:], sorted(s)) for u, s in MN.items() if len(s) == 1 and not (idx.get(u) and not idx[u]['init'] and (idx[u]['rep'], idx[u]['idx']) in s)]
    if MN:
        check('%s: COMPL – jede eindeutige Planadresse wird zugeordnet (%d eindeutig, fehlend %d)' % (name, sum(1 for s in MN.values() if len(s) == 1), len(miss)), not miss, miss[:4])
    if name in REF:
        kw = k['win'] or []
        h0 = helper(path, None)
        hw = {r['i']: (None if r['excluded'] else (r['first'], r['count'])) for r in h0.get('reps', [])}
        diffs = []
        for g, exp in REF[name].items():
            kv = kw[g] if g < len(kw) else 'fehlt'
            kv = None if kv is None else (kv['first'], kv['count']) if isinstance(kv, dict) else kv
            if kv != exp or hw.get(g) != exp: diffs.append((g, exp, kv, hw.get(g)))
        check('%s: REF – handgerechnete Fenster = Kadri-Manifestfenster = Helper-Fenster' % name, not diffs, diffs)
    check('%s: Laufzeit Index ≤ 1500 ms (gemessen %.1f ms, Heap-Zuwachs %d B)' % (name, k['ms'], k['heap']), k['ms'] <= 1500, k['ms'])

if pre:
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None, args=['--enable-precise-memory-info'])
        pg = br.new_page(); pg.set_content('<!doctype html><title>b4</title>'); pg.add_script_tag(content=SRC + '\n' + JS)
        files = [(os.path.join(FIX, 'b4', f), f) for f in sorted(os.listdir(os.path.join(FIX, 'b4'))) if f.endswith('.mpd')]
        files += [(os.path.join(FIX, 'gate', f), f) for f in sorted(os.listdir(os.path.join(FIX, 'gate'))) if f.endswith('.mpd')]
        for path, name in files:
            try: run_one(pg, path, name)
            except Exception as e: check('%s: Lauf' % name, False, repr(e)[:300])
        # ---------- benannte Pflichtfälle (Auftrag §B4) ----------
        S = lambda n: SUMMARY.get(n, {})
        check('Pflicht s02-text-image-first: unzulässige Treffer (Text/Bild) 14 → 0', S('s02-text-image-first.mpd').get('offplan') == 0 and S('s02-text-image-first.mpd').get('hits', 0) > 0, S('s02-text-image-first.mpd'))
        check('Pflicht g10-avc-and-hevc: unzulässige Treffer (HEVC) 5 → 0', S('g10-avc-and-hevc.mpd').get('offplan') == 0 and S('g10-avc-and-hevc.mpd').get('hits', 0) > 0, S('g10-avc-and-hevc.mpd'))
        check('Pflicht g08-lc-and-he-aac: HE-AAC (nicht in den Download-Optionen) ohne Treffer, AAC-LC/Video erhalten', S('g08-lc-and-he-aac.mpd').get('offplan') == 0 and S('g08-lc-and-he-aac.mpd').get('hits', 0) > 0, S('g08-lc-and-he-aac.mpd'))
        for n in ('s01-two-periods.mpd', 's04-windows-differ.mpd', 's06-list-dup-pto.mpd', 's09-collision.mpd', 's10-dynamic-with-dur.mpd'):
            check('Pflicht %s: Plan abgelehnt → 0 Treffer (keine Planfenster)' % n, S(n).get('adm') == 0 and S(n).get('hits') == 0, S(n))
        # s08: Projektion m:1 (uri-length) ohne Treffer, Kontrollprojektion m:0 funktioniert
        t8 = open(os.path.join(FIX, 'b4', 's08-alt-urilength.mpd'), encoding='utf-8').read()
        long_base = re.findall(r'<BaseURL>([^<]*)</BaseURL>', t8)[1]
        u1 = [long_base + 'v/%d.m4s' % n for n in range(1, 6)] + [long_base + 'a/%d.m4s' % n for n in range(1, 6)]
        u0 = ['https://cdn1.example/b/v/%d.m4s' % n for n in range(1, 6)] + ['https://cdn1.example/b/a/%d.m4s' % n for n in range(1, 6)]
        k8 = pg.evaluate('([t,u,k]) => window.__k(t,u,k)', [t8, DOC, u1 + u0])
        m1, m0 = k8['m'][:10], k8['m'][10:]
        check('Pflicht s08-alt-urilength: Projektion m:1 (uri-length, vom Helper ausgeschlossen) – 0 Treffer', all(x is None for x in m1), m1)
        check('Pflicht s08-alt-urilength: Kontrollprojektion m:0 – alle 10 Stücke zugeordnet', all(x and x['alt'] == 'm:0' for x in m0), m0)
        # s15: gleiche Adresse unter zwei zulässigen Projektionen in verschiedenen Darstellungen
        t15 = open(os.path.join(FIX, 'b4', 's15-cross-alt-ambiguous.mpd'), encoding='utf-8').read()
        B = 'https://cdn.example/m/'
        k15 = pg.evaluate('([t,u,k]) => window.__k(t,u,k)', [t15, DOC, [B + 'q/%d.m4s' % n for n in range(1, 6)] + [B + 'p/1.m4s', B + 'r/1.m4s']])
        check('Pflicht s15: mehrdeutige Adresse q/<n> (Video unter q, Ton unter q) – nie zugeordnet', all(x is None for x in k15['m'][:5]), k15['m'][:5])
        check('Pflicht s15: eindeutige p/1 (Video) und r/1 (Ton) – zugeordnet', k15['m'][5] and k15['m'][5]['rep'] == 0 and k15['m'][6] and k15['m'][6]['rep'] == 1, k15['m'][5:])
        # Grenzfall Laufzeit: viele Projektionen (8 Darstellungen mit je 2 BaseURL = 256 vollständige Projektionen)
        reps = ''.join('<Representation id="v%d" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="%d" width="640" height="360"><BaseURL>x%d/</BaseURL><BaseURL>y%d/</BaseURL></Representation>'
                       % (i, 300000 + i, i, i) for i in range(7))
        big = ('<?xml version="1.0" encoding="UTF-8"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT2H" profiles="urn:mpeg:dash:profile:isoff-live:2011">'
               '<Period id="0"><AdaptationSet contentType="video"><SegmentTemplate timescale="1" initialization="$RepresentationID$/i.mp4" media="$RepresentationID$/$Number$.m4s" startNumber="1" duration="2"/>%s</AdaptationSet>'
               '<AdaptationSet contentType="audio"><SegmentTemplate timescale="1" initialization="a/i.mp4" media="a/$Number$.m4s" startNumber="1" duration="2"/>'
               '<Representation id="a0" mimeType="audio/mp4" codecs="mp4a.40.2" bandwidth="48000"><BaseURL>p/</BaseURL><BaseURL>q/</BaseURL></Representation></AdaptationSet></Period></MPD>') % reps
        kb = pg.evaluate('([t,u,k]) => window.__k(t,u,k)', [big, DOC, ['https://cdn.example/m/x0/v0/1.m4s']])
        check('Grenzfall 256 Projektionen: Index ≤ 3000 ms, Ergebnis begrenzt (gemessen %.1f ms, Datensätze %d, Heap-Zuwachs %d B)' % (kb['ms'], kb['reps'], kb['heap']),
              kb['ms'] <= 3000, kb)
        print('INFO Laufzeit/Speicher je MPD: ' + json.dumps(SUMMARY, sort_keys=True), flush=True)
        br.close()
shutil.rmtree(JDIR, ignore_errors=True)
done()
