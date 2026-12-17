# H3 (R-PERF): hartes Zeitbudget der MPD-Auswertung (src/038 DASH_BUDGET, dashWithBudget) – echte src/038 + src/039 in
# Chromium (echter DOMParser), Zusammensetzung wie im Produkt (src/040 notePlaylist: dashParse → dashFingerprint mit Budget →
# dashSegmentIndex mit Budget; Vorprüfung dashGateFor mit Budget).
#  1. Gleichheit: für alle Prüfer-MPDs unter tests/web/dash (rekursiv) liefert der Produktpfad MIT Budget exakt dasselbe wie
#     ohne Budget (Abdruck, Fehlergrund, Vorprüfung, Planfenster, Planmitgliedschaft, Projektionen, Indexeinträge) – kein
#     Prüfer-MPD erreicht die Zeitgrenze.
#  2. Grenzfälle (Audit-MPDs bis ≈ 1 MB): jede Stufe endet innerhalb Budget + Toleranz; Ergebnis ist entweder vollständig
#     oder fail-closed (Abdruck time-limit bzw. Index time/leer, nie ein Teilplan).
#  3. Erzwungene Überschreitung (Budget 0 ms) an einem normalen MPD: Abdruck time-limit, Index leer + time, planNone falsch,
#     Bindung nicht-pruefbar, dashGateFor mpd-time-limit; Positivkontrolle mit großem Budget: identisch zum Lauf ohne Budget.
#   python3 tests/h3_dash_budget_check.py
import json, os
from common import check, done, sync_playwright
def info(n, v): print('INFO %s: %s' % (n, json.dumps(v, ensure_ascii=False)), flush=True)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(ROOT, 'src', '038-dash-manifest.js'), encoding='utf-8').read() + '\n' + open(os.path.join(ROOT, 'src', '039-dash-fingerprint.js'), encoding='utf-8').read()
DOC = 'https://cdn.example/m/manifest.mpd'
H = '<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT%dS" profiles="urn:mpeg:dash:profile:isoff-live:2011">%s<Period id="0">%s</Period></MPD>'
B = lambda xs: ''.join('<BaseURL>%s</BaseURL>' % x for x in xs)
def tl(n, d): return '<SegmentTimeline>' + ''.join('<S t="%d" d="%d"/>' % (i * d, d) for i in range(n)) + '</SegmentTimeline>'
def mk(nv, vb, ab, mb, n, timeline, d=2):   # wie y_b4_perf.py (audit/p0b-evidence-nogo-recheck)
    seg = ('<SegmentTemplate timescale="1" initialization="$RepresentationID$-i.mp4" media="$RepresentationID$-$Time$.m4s">%s</SegmentTemplate>' % tl(n, d)) if timeline \
        else '<SegmentTemplate timescale="1" initialization="$RepresentationID$-i.mp4" media="$RepresentationID$-$Number$.m4s" startNumber="1" duration="%d"/>' % d
    v = '<AdaptationSet contentType="video">%s%s%s</AdaptationSet>' % (B(['v%d/' % i for i in range(vb)]) if vb > 1 else '', seg,
        ''.join('<Representation id="v%d" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="%d" width="640" height="360"/>' % (i, 100000 + i) for i in range(nv)))
    a = '<AdaptationSet contentType="audio">%s%s<Representation id="a0" mimeType="audio/mp4" codecs="mp4a.40.2" bandwidth="48000"/></AdaptationSet>' % (B(['a%d/' % i for i in range(ab)]) if ab > 1 else '', seg)
    return H % (n * d, B(['https://m%d.example/' % i for i in range(mb)]) if mb > 1 else '', v + a)
BIG = [
    ('64 Proj., 5V+1A, $Number$, 3600 Stücke', mk(5, 4, 8, 2, 3600, False)),
    ('64 Proj., 8V+1A, Timeline 19999 S', mk(8, 4, 8, 2, 19999, True)),
    ('64 Proj., 8V+1A, Timeline 19999 S, 7200 s', mk(8, 4, 8, 2, 19999, True, d=7200)),
    ('32 Proj., 40V+1A, Timeline 5000 S', mk(40, 2, 8, 2, 5000, True)),
    ('1 Proj., 64V+1A, Timeline 19999 S', mk(64, 1, 1, 1, 19999, True)),
    ('256 Proj. (>64), 8V+1A, Timeline 19999 S', mk(8, 8, 8, 4, 19999, True)),
]
JS = r'''
window.__sum = (ix, f) => ({
  fp: f ? (f.fp || '') : '', err: f ? (f.error || '') : 'none', gate: f && f.gate ? [f.gate.ok, f.gate.code, f.gate.reason] : null,
  win: f && Array.isArray(f.win) ? JSON.stringify(Array.from(f.win)) : null,
  plan: f && f.win && f.win.plan ? JSON.stringify({ l: f.win.plan.limit, p: f.win.plan.projections, a: f.win.plan.admitted,
    k: Array.from(f.win.plan.admit.entries()).map(([k, v]) => [k, v ? [v.first, v.count] : null]),
    c: (f.win.plan.combos || []).map((c) => [Array.from(c.pick.entries()), Array.from(c.reps)]) }) : null,
  reps: ix ? ix.reps.map((r) => [r.rep, r.alt, r.lo, r.hi, r.mode]).join('|') : null, noplanSeen: ix ? ix.noplan > 0 : null,
  planNone: ix ? ix.planNone : null, overflow: ix ? ix.overflow : null, time: ix ? !!ix.time : null });
window.__run = (t, budgets) => {
  const pp = dashParse(t);
  if (pp.error) return { parseErr: pp.error };
  const T = (fn, ms) => { const t0 = performance.now(); const r = ms === null ? { v: fn(), over: false } : dashWithBudget(ms, fn); return { v: r.v, over: r.over, ms: performance.now() - t0 }; };
  const F = T(() => dashFingerprint(t, pp, DOC), budgets ? budgets.fp : null);
  const f = F.v;
  const uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
  const win = f && f.fp && Array.isArray(f.win) ? f.win : null;
  const I = T(() => dashSegmentIndex(pp, DOC, uq, win), budgets ? budgets.index : null);
  const G = T(() => dashGateFor(t, pp, DOC, null), budgets ? budgets.gate : null);
  return Object.assign(window.__sum(I.v, f), { msFp: F.ms, msIx: I.ms, msGate: G.ms, overFp: F.over, overIx: I.over, gateFor: [G.v.ok, G.v.code] });
};
window.__bindOf = (t) => {   // Bindung über einen Index mit erzwungener Zeitüberschreitung (Budget −1)
  const pp = dashParse(t);
  const f = dashFingerprint(t, pp, DOC);
  const win = f && f.fp && Array.isArray(f.win) ? f.win : null;
  const ix = dashWithBudget(-1, () => dashSegmentIndex(pp, DOC, f && f.fp ? (f.urlq || { reps: [] }) : { error: 'fp' }, win)).v;
  const now = performance.timeOrigin + performance.now(), hits = [0, 1, 2].map((i) => ({ rep: 0, idx: i, s: now - 3000 + i * 100, t: now - 2950 + i * 100 }));
  return dashBindDecision({ manifests: [{ key: 'A', hits: hits, duration: 0, checkable: ix.reps.length > 0, overflow: ix.overflow, noplan: ix.planNone, combos: ix.combos }],
    from: 1, video: { duration: NaN, othersPlaying: false } }).A;
};
'''
PROD = {'fp': 200, 'index': 200, 'gate': 200}
TOL = 120   # ms Toleranz über dem Budget (Uhrblick je 256 Schritte, Aufräumen, Messrauschen)

files = []
for dp, dn, fn in os.walk(os.path.join(ROOT, 'tests', 'web', 'dash')):
    for n in sorted(fn):
        if n.endswith('.mpd'): files.append(os.path.join(dp, n))
files.sort()

with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page(); pg.goto('about:blank')
    pg.add_script_tag(content='window.DOC = %s;' % json.dumps(DOC)); pg.add_script_tag(content=SRC); pg.add_script_tag(content=JS)
    check('Produktwerte des Budgets: Abdruck/Index/Vorprüfung je 200 ms', pg.evaluate('JSON.stringify(DASH_BUDGET)') == json.dumps(PROD, separators=(',', ':')), pg.evaluate('JSON.stringify(DASH_BUDGET)'))
    # 1. Gleichheit an allen Prüfer-MPDs
    diff, n, slow = [], 0, []
    for f in files:
        t = open(f, encoding='utf-8', errors='replace').read()
        a = pg.evaluate('([t]) => window.__run(t, null)', [t])
        b = pg.evaluate('([t, b]) => window.__run(t, b)', [t, PROD])
        n += 1
        keys = ('parseErr', 'fp', 'err', 'gate', 'win', 'plan', 'reps', 'noplanSeen', 'planNone', 'overflow', 'time', 'gateFor')
        if any(a.get(k) != b.get(k) for k in keys) or b.get('overFp') or b.get('overIx'):
            diff.append((os.path.relpath(f, ROOT), [k for k in keys if a.get(k) != b.get(k)]))
        slow.append(max(b.get('msFp', 0), b.get('msIx', 0), b.get('msGate', 0)))
    info('Prüfer-MPDs ausgewertet', n)
    info('längste Einzelstufe an Prüfer-MPDs (ms)', round(max(slow or [0]), 1))
    check('Gleichheit: %d Prüfer-MPDs – mit Produktbudget exakt wie ohne Budget, keines erreicht die Zeitgrenze' % n, n >= 100 and not diff, diff[:5])
    # 2. Grenzfälle
    for name, t in BIG:
        r = pg.evaluate('([t, b]) => window.__run(t, b)', [t, PROD])
        info('Grenzfall %s' % name, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items() if k in ('msFp', 'msIx', 'msGate', 'err', 'time', 'overFp', 'overIx', 'reps', 'planNone')})
        within = r['msFp'] <= PROD['fp'] + TOL and r['msIx'] <= PROD['index'] + TOL and r['msGate'] <= PROD['gate'] + TOL
        closed_fp = (r['err'] == 'time-limit' and r['fp'] == '' and r['win'] is None) if r['overFp'] else r['err'] != 'time-limit'
        closed_ix = (r['time'] and r['reps'] == '' and r['overflow'] and not r['planNone']) if r['overIx'] else not r['time']
        check('Grenzfall %s: jede Stufe ≤ Budget + %d ms; Ergebnis vollständig oder fail-closed' % (name, TOL), within and closed_fp and closed_ix,
              {k: r[k] for k in ('msFp', 'msIx', 'msGate', 'err', 'time', 'overFp', 'overIx')})
    # 3. erzwungene Überschreitung an einem normalen MPD (Budget 0 ms) und Positivkontrolle (großes Budget)
    t = open(os.path.join(ROOT, 'tests', 'web', 'dash', 'gate', 'g02-number-duration.mpd'), encoding='utf-8').read()
    a = pg.evaluate('([t]) => window.__run(t, null)', [t])
    z = pg.evaluate('([t]) => window.__run(t, { fp: -1, index: -1, gate: -1 })', [t])
    hi = pg.evaluate('([t]) => window.__run(t, { fp: 1e9, index: 1e9, gate: 1e9 })', [t])
    check('Frist abgelaufen (Budget −1 ms): Abdruck fail-closed (time-limit, kein Abdruck, keine Planfenster)', z['err'] == 'time-limit' and z['fp'] == '' and z['win'] is None and z['plan'] is None, z)
    check('Frist abgelaufen (Budget −1 ms): Index leer, time, overflow, planNone falsch (nicht „kein Plan“, sondern nicht prüfbar)', z['reps'] == '' and z['time'] and z['overflow'] and not z['planNone'], z)
    check('Frist abgelaufen (Budget −1 ms): Vorprüfung dashGateFor → mpd-time-limit (kein Angebot)', z['gateFor'] == [False, 'mpd-time-limit'], z['gateFor'])
    b0 = pg.evaluate('([t]) => window.__bindOf(t)', [t])
    check('Frist abgelaufen (Budget −1 ms): Bindung über den Index → nicht gebunden (nicht-pruefbar)', b0['state'] == 'ambiguous' and b0['reason'] == 'nicht-pruefbar', b0)
    keys = ('fp', 'err', 'gate', 'win', 'plan', 'reps', 'planNone', 'overflow', 'time', 'gateFor')
    check('Positivkontrolle: großes Budget → identisch zum Lauf ohne Budget, Abdruck und Index vorhanden', all(a[k] == hi[k] for k in keys) and a['fp'] and a['reps'], [k for k in keys if a[k] != hi[k]])
    check('Budget aufgehoben nach dem Aufruf (keine Frist außerhalb von dashWithBudget)', pg.evaluate('dashBudget.end === Infinity && !dashBudget.over && dashBudgetSpent() === false'))
    br.close()
done()
