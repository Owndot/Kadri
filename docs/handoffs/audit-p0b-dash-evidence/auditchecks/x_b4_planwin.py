# Audit P0-B B4 (unabhängig): Stückindex von Kadri (echte src/038 + src/039 eines Arbeitsbaums, Zusammensetzung wie
# src/040 notePlaylist: dashParse -> dashFingerprint -> dashSegmentIndex(parsed, url, urlq, f.win) -> dashMatchSegment)
# gegen das Modell des gepinnten Helpers (de.evp.helfer.dash @ 6e553fc, java HelperWin) und gegen handgerechnete Sollfenster.
#
# Eigenschaften je MPD und Projektion:
#   SOUND  jeder Kadri-Treffer (Darstellung g, Position k, Alternative a) ist im Helper-Modell der Projektion a genau das
#          Stück an Position k der nicht ausgeschlossenen Darstellung g (gleiche Adresse). Verletzung = FAIL (Sicherheit).
#   PLAN   Treffer auf Darstellungen, die nicht im Helper-Plan (DashPlan: Video/Ton nach Profil) liegen, werden gezählt.
#   COMPL  jede Planadresse des Helpers wird von Kadri derselben Darstellung/Position zugeordnet oder gar nicht (fail-closed,
#          nur gezählt); eine andere Zuordnung = FAIL.
#   REF    handgerechnete Fenster (unabhängig von Kadri und Helper) == Kadri-Fenster == Helper-Fenster.
#
#   python3 x_b4_planwin.py <kadri-arbeitsbaum> <harness-dir> <java-dir> <mpd-dir> [<gate-fixture-dir>]
import json, os, re, subprocess, sys
from playwright.sync_api import sync_playwright

WT, HARN, JDIR, MDIR = sys.argv[1:5]
GDIR = sys.argv[5] if len(sys.argv) > 5 else os.path.join(WT, 'tests', 'web', 'dash', 'gate')
DOC = 'https://cdn.example/m/manifest.mpd'
SRC = open(os.path.join(WT, 'src', '038-dash-manifest.js'), encoding='utf-8').read() + '\n' + open(os.path.join(WT, 'src', '039-dash-fingerprint.js'), encoding='utf-8').read()
res = []
def check(name, ok, info=''):
    res.append(bool(ok)); print(('OK   ' if ok else 'FAIL ') + name + ('' if ok or info == '' else '  - ' + str(info)[:900]), flush=True)

_hc = {}
def helper(path, sel):
    k = (path, sel)
    if k not in _hc:
        out = subprocess.run(['java', '-cp', os.path.join(HARN, 'classes') + ':' + JDIR, 'HelperWin', path, DOC, sel or 'FIRST'], capture_output=True, text=True).stdout
        _hc[k] = json.loads([l for l in out.splitlines() if l.startswith('{')][-1])
    return _hc[k]

JS = r'''
window.__k = (t, u, keys) => {
  const pp = dashParse(t);
  if (pp.error) return { error: pp.error };
  const f = dashFingerprint(t, pp, u);
  const uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
  const win = f && f.fp && Array.isArray(f.win) ? f.win : null;
  const ix = dashSegmentIndex(pp, u, uq, win);
  return { fpErr: (f && f.error) || '', win: win, reps: ix.reps.length, noplan: ix.noplan, overflow: ix.overflow,
    m: keys.map((k) => { const x = dashMatchSegment(ix, dashUrlKey(k)); return x ? { rep: x.rep, idx: x.idx, init: !!x.init, alt: x.alt || '' } : null; }),
    norm: keys.map((k) => dashUrlKey(k)) };
};
window.__norm = (keys) => keys.map((k) => dashUrlKey(k));
'''

def neighbours(urls):
    out = set()
    for u in urls:
        # letzte Ziffernfolge VOR der Dateiendung (nicht die 4 aus „.m4s“) – Korrektur im Audit, siehe Bericht §8
        m = list(re.finditer(r'\d+', re.sub(r'\.[A-Za-z0-9]+$', '', u.split('?')[0])))
        if not m: continue
        x = m[-1]; v = int(x.group(0)); w = len(x.group(0)) if x.group(0).startswith('0') and len(x.group(0)) > 1 else 0
        for d in list(range(-12, 13)) + [-40, -30, -20, 20, 30, 40]:
            n = v + d
            if n < 0: continue
            s = str(n).zfill(w) if w else str(n)
            out.add(u[:x.start()] + s + u[x.end():])
    return out

# handgerechnete Sollfenster (first, count) je Darstellung – unabhängig hergeleitet (siehe Bericht §8.3)
REF = {
    'g02-number-duration.mpd': {0: (0, 5)},                               # 20 s / 4 s, startNumber 1 -> Nummern 1..5
    's04-windows-differ.mpd': {0: (0, 3), 1: (0, 6), 2: (0, 3)},          # @duration: Folge beginnt am Periodenbeginn (PTO verschiebt nur Medienzeit)
    's05-time-r-1.mpd': {0: (1, 11), 1: (0, 9)},                          # PTO 30/10: t=20..220; zweite: 0,30,60,90,110,130,150,170,190
    's12-number-timeline-pto.mpd': {0: (2, 4)},                           # PTO 6, d 3: t=6..15 -> Nummern 002..005
    's01-two-periods.mpd': {0: (0, 2), 2: (0, 3)},                        # Perioden 8 s / 12 s, d 4
    's02-text-image-first.mpd': {0: (0, 10), 1: (0, 4), 2: (0, 5), 3: (0, 5)},
    's03-excluded-middle.mpd': {0: None, 1: (0, 5)},
}

def run_one(pg, path, name):
    text = open(path, encoding='utf-8').read()
    h0 = helper(path, None)
    urls = set()
    if 'reps' in h0:
        for r in h0['reps']: urls.update(r['urls']); urls.add(r['init'] or '')
    # Alternativen: Adressen jeder Projektion, die Kadri findet (erst nach dem ersten Lauf bekannt)
    # BaseURL-Alternativen: dieselben Adressen unter jeder anderen erklärten Basis (auch dort, wo der Helper sie ausschließt)
    import urllib.parse
    bases = sorted(set(urllib.parse.urljoin(DOC, b.strip()) for b in re.findall(r'<BaseURL>([^<]*)</BaseURL>', text)), key=len, reverse=True)
    for u in list(urls):
        for b in bases:
            if u.startswith(b):
                urls.update(b2 + u[len(b):] for b2 in bases)
                break
    cand = sorted(x for x in (urls | neighbours(urls)) if x)
    k = pg.evaluate('([t,u,k]) => window.__k(t,u,k)', [text, DOC, cand])
    if 'error' in k: check('%s: Kadri liest das MPD' % name, False, k); return
    alts = sorted(set(m['alt'] for m in k['m'] if m and m['alt']))
    for a in alts:
        ha = helper(path, a)
        if 'reps' in ha:
            more = set()
            for r in ha['reps']: more.update(r['urls'])
            cand2 = sorted(set(cand) | more | neighbours(more))
            if len(cand2) != len(cand):
                cand = cand2; k = pg.evaluate('([t,u,k]) => window.__k(t,u,k)', [text, DOC, cand])
    norm = dict(zip(cand, k['norm']))
    bad, offplan, hits = [], 0, 0
    for u, m in zip(cand, k['m']):
        if not m or m['init']: continue
        hits += 1
        h = helper(path, m['alt'] or None)
        if 'error' in h: bad.append((u[-60:], m, 'helper-error:' + h['error'])); continue
        r = h['reps'][m['rep']] if m['rep'] < len(h['reps']) else None
        if not r or r['excluded']: bad.append((u[-60:], m, 'helper-excluded:%s' % (r and r['excluded']))); continue
        i = m['idx'] - r['first']
        hu = r['urls'][i] if 0 <= i < len(r['urls']) else None
        if hu is None or pg.evaluate('(x) => window.__norm([x])[0]', hu) != norm[u]: bad.append((u[-60:], m, 'helper-url:%s' % (hu and hu[-60:]))); continue
        if isinstance(h.get('planTracks'), list) and m['rep'] not in h['planTracks']: offplan += 1
    check('%s: SOUND – jeder Kadri-Treffer ist im Helper-Modell seiner Projektion genau dieses Stück (%d Treffer, %d Adressen geprüft)' % (name, hits, len(cand)), not bad, bad[:4])
    print('INFO %s: Treffer auf Darstellungen außerhalb des Helper-Plans: %d; Fenster Kadri=%s; Helper-Plan=%s; noplan=%s' %
          (name, offplan, json.dumps(k['win']), json.dumps(h0.get('planTracks', h0.get('error'))), k['noplan']), flush=True)
    # COMPL (Projektion FIRST)
    if 'reps' in h0:
        wrong, miss = [], 0
        idx = {u: m for u, m in zip(cand, k['m'])}
        for r in h0['reps']:
            if r['excluded']: continue
            for i, u in enumerate(r['urls']):
                m = idx.get(u)
                if m is None: miss += 1; continue
                if m['rep'] != r['i'] or m['idx'] != r['first'] + i: wrong.append((u[-50:], m, r['i'], r['first'] + i))
        check('%s: COMPL – Planadressen des Helpers werden derselben Darstellung/Position zugeordnet oder gar nicht (nicht zugeordnet: %d)' % (name, miss), not wrong, wrong[:4])
    if name in REF:
        kw = k['win'] or []
        hw = {r['i']: (None if r['excluded'] else (r['first'], r['count'])) for r in h0.get('reps', [])}
        diffs = []
        for g, exp in REF[name].items():
            kv = kw[g] if g < len(kw) else 'fehlt'
            kv = None if kv is None else (kv['first'], kv['count']) if isinstance(kv, dict) else kv
            if kv != exp or hw.get(g) != exp: diffs.append((g, exp, kv, hw.get(g)))
        check('%s: REF – handgerechnete Fenster = Kadri-Fenster = Helper-Fenster' % name, not diffs, diffs)

with sync_playwright() as p:
    br = p.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None)
    pg = br.new_page(); pg.set_content('<!doctype html><title>b4</title>'); pg.add_script_tag(content=SRC + '\n' + JS)
    files = [(os.path.join(MDIR, f), f) for f in sorted(os.listdir(MDIR)) if f.endswith('.mpd')]
    files += [(os.path.join(GDIR, f), f) for f in sorted(os.listdir(GDIR)) if f.endswith('.mpd') and f[0] in 'gb']
    for path, name in files:
        try: run_one(pg, path, name)
        except Exception as e: check('%s: Lauf' % name, False, repr(e)[:300])
    br.close()
print('ERGEBNIS: %d von %d' % (sum(res), len(res)))
sys.exit(0 if all(res) else 1)
