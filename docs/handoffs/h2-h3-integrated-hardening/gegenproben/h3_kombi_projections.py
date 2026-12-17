# H2/H3 (N-B4-1) – Variante des Auditprüfers y_b4_projections.py (audit/p0b-evidence-nogo-recheck) mit GENAU EINER Änderung:
# der Manifesteintrag für dashBindDecision trägt wie im Produkt (src/060 dashBindingFor) die zulässigen vollständigen
# Projektionen des Index (combos: window.__ix.combos). Ohne sie lehnt der Endstand Bindungen über mehrere Darstellungen
# fail-closed ab (0 gebunden) – der unveränderte Auditprüfer wäre dann trivial grün. Mit ihnen werden zulässige Kombinationen
# gebunden und nur die unzulässige (y01 s0:0;s1:0, track-collision) abgelehnt. Aufruf wie das Original:
#   python3 h3_kombi_projections.py <kadri-arbeitsbaum> <harness-dir> <helperproj-dir> <mpd-dir>
# Re-Audit P0-B (NO-GO-Korrekturen) B4 §6.1/§6.2 – Teilprojektionen, Projektionsgrenze, FIRST-Ablehnung, große startNumber,
# ausgeschlossene/zugelassene Überschneidung. Kadri: echte src/038 + src/039 eines Arbeitsbaums in Chromium (dashParse ->
# dashFingerprint -> dashSegmentIndex(parsed,u,uq,f.win) -> dashMatchSegment; dashBindDecision; dashGateFor). Referenz:
# gepinnter Helper je VOLLSTÄNDIGER Auswahl (java HelperProj: DashManifest.parse + DashPlan.build + DashEngine.options),
# Auswahlen unabhängig aus dem MPD aufgezählt (ElementTree, nicht Kadri).
#   SCHLUESSEL  Kadri-Planschlüssel (Darstellung|Teilauswahl) == aus Helper-Projektionen abgeleitete Menge, Fenster gleich
#   SOUND       jeder Kadri-Treffer (rep, idx, alt) liegt in einer zulässigen Helper-Projektion ⊇ alt an derselben Position
#   KOMBI       jede GEBUNDENE Entscheidung (dashBindDecision) über Treffer mehrerer Darstellungen: ihre Auswahl alt ist
#               Teil einer zulässigen vollständigen Helper-Projektion, die ALLE getroffenen Darstellungen enthält
#   python3 y_b4_projections.py <kadri-arbeitsbaum> <harness-dir> <helperproj-dir> <mpd-dir>
import itertools, json, os, subprocess, sys, tempfile, time, xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
WT, HARN, JDIR, MDIR = sys.argv[1:5]
DOC = 'https://cdn.example/m/manifest.mpd'
NS = '{urn:mpeg:dash:schema:mpd:2011}'
SRC = open(os.path.join(WT, 'src', '038-dash-manifest.js'), encoding='utf-8').read() + '\n' + open(os.path.join(WT, 'src', '039-dash-fingerprint.js'), encoding='utf-8').read()
res = []
def check(n, ok, info=''):
    res.append(bool(ok)); print(('OK   ' if ok else 'FAIL ') + n + ('' if ok or info == '' else '  - ' + str(info)[:700]), flush=True)
def info(n, v): print('INFO ' + n + ': ' + (v if isinstance(v, str) else json.dumps(v))[:700], flush=True)

def chains(path):
    """unabhängig: Auswahlschlüssel (m, p<n>, s<n>, r<n> mit >1 BaseURL) und je Darstellung ihre Kette"""
    root = ET.parse(path).getroot(); keys = []; repchain = {}
    nb = lambda el: len(el.findall(NS + 'BaseURL'))
    if nb(root) > 1: keys.append(('m', nb(root)))
    g = gs = -1
    for gp, per in enumerate(root.findall(NS + 'Period')):
        if nb(per) > 1: keys.append(('p%d' % gp, nb(per)))
        for a in per.findall(NS + 'AdaptationSet'):
            gs += 1
            if nb(a) > 1: keys.append(('s%d' % gs, nb(a)))
            for r in a.findall(NS + 'Representation'):
                g += 1
                if nb(r) > 1: keys.append(('r%d' % g, nb(r)))
                repchain[g] = [k for k in ['m', 'p%d' % gp, 's%d' % gs, 'r%d' % g]]
    return keys, repchain

def helper(path, sels):
    with tempfile.NamedTemporaryFile('w', delete=False) as f: f.write('\n'.join(sels) + '\n'); fn = f.name
    out = subprocess.run(['java', '-cp', os.path.join(HARN, 'classes') + ':' + JDIR, 'HelperProj', path, DOC, fn], capture_output=True, text=True).stdout
    os.unlink(fn)
    return {j['sel']: j for j in (json.loads(l) for l in out.splitlines() if l.startswith('{'))}

JS = r'''
window.__k = (t, u, urls) => {
  const t0 = performance.now();
  const pp = dashParse(t);
  if (pp.error) return { error: pp.error };
  const f = dashFingerprint(t, pp, u);
  const t1 = performance.now();
  const uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
  const win = f && f.fp && Array.isArray(f.win) ? f.win : null;
  const ix = dashSegmentIndex(pp, u, uq, win);
  const plan = win && win.plan ? { limit: win.plan.limit, projections: win.plan.projections, admitted: win.plan.admitted,
    admit: Array.from(win.plan.admit.entries()).map(([k, v]) => [k, v ? [v.first, v.count] : null]) } : null;
  window.__ix = ix; window.__pp = pp; window.__t = t;
  return { fpErr: (f && f.error) || '', plan: plan, reps: ix.reps.length, noplan: ix.noplan, planNone: ix.planNone, planLimit: ix.planLimit,
    overflow: ix.overflow, ms: t1 - t0,
    m: urls.map((k) => { const x = dashMatchSegment(ix, dashUrlKey(k)); return x ? { rep: x.rep, idx: x.idx, init: !!x.init, alt: x.alt || '' } : null; }) };
};
window.__bind = (groups) => {
  // groups: [[{rep, idx, alt}], ...] -> je Gruppe EINE Entscheidung über ein Manifest mit genau diesen Treffern
  const now0 = typeof dashNow === 'function' ? dashNow() : Date.now(), from = now0 - 10000;   // Stand vor B3: c.now
  return groups.map((hs) => {
    const hits = hs.map((h, i) => ({ rep: h.rep, idx: h.idx, alt: h.alt, s: now0 - 5000 + i * 10, t: now0 - 5000 + i * 10 + 5 }));
    const d = dashBindDecision({ manifests: [{ key: 'k', hits: hits, duration: 20, checkable: true, overflow: false, noplan: !!window.__ix.planNone, combos: window.__ix.combos }], from: from, now: now0, video: { duration: 20 } }).k;
    let gate = null;
    if (d.state === 'bound') { const g = dashGateFor(window.__t, window.__pp, 'https://cdn.example/m/manifest.mpd', d.alt); gate = { ok: !!g.ok, code: g.code || '', reason: g.reason || '' }; }
    return { state: d.state, reason: d.reason, alt: d.alt === undefined ? null : d.alt, gate: gate };
  });
};
'''

def consistent(alt, sel):
    s = dict(x.split(':') for x in sel.split(';') if ':' in x)
    return all(s.get(k) == v for k, v in (x.split(':') for x in alt.split(';') if x))

def run(pg, name):
    path = os.path.join(MDIR, name); text = open(path, encoding='utf-8').read()
    keys, repchain = chains(path)
    keys.sort(key=lambda k: ('mpsr'.index(k[0][0]), int(k[0][1:] or 0)))
    total = 1
    for k in keys: total *= k[1]
    sels = [';'.join('%s:%d' % (k[0], i) for k, i in zip(keys, ix)) for ix in itertools.product(*[range(k[1]) for k in keys])] if keys else ['NULL']
    H = helper(path, sels)
    adm = {s: H[s] for s in sels if 'options' in H.get(s, {})}
    # unabhängig abgeleitete Planschlüssel: rep|Teilauswahl der Kette (nur Schlüssel mit >1 BaseURL)
    exp = {}
    for s, j in adm.items():
        sd = dict(x.split(':') for x in s.split(';') if ':' in x)
        for r, w in j['reps'].items():
            part = ';'.join('%s:%s' % (k, sd[k]) for k in repchain[int(r)] if k in sd)
            kk = '%s|%s' % (r, part); v = (w['first'], w['count'])
            exp[kk] = v if kk not in exp or exp[kk] == v else None
    urls = set()
    for j in H.values():
        for r in j.get('reps', {}).values(): urls.update(r['urls']); urls.add(r['init'])
    # dieselben Pfade unter allen in den Projektionen vorkommenden Basen (auch abgelehnter) – Kandidaten außerhalb des Plans
    urls = sorted(u for u in urls if u)
    K = pg.evaluate('([t,u,x]) => window.__k(t,u,x)', [text, DOC, urls])
    tag = name.split('-')[0]
    info(tag + ' Projektionen (unabhängig) / zulässig beim Helper', [total, len(adm)])
    info(tag + ' Kadri plan', {k: K['plan'][k] for k in ('limit', 'projections', 'admitted')} if K['plan'] else None)
    info(tag + ' Kadri Index reps/noplan/planNone/overflow/Zeit ms', [K['reps'], K['noplan'], K['planNone'], K['overflow'], round(K['ms'], 1)])
    return dict(path=path, keys=keys, total=total, sels=sels, H=H, adm=adm, exp=exp, urls=urls, K=K, repchain=repchain)

def common(pg, R, tag, expect_limit=False):
    K = R['K']
    if expect_limit:
        check(tag + ' Grenze: >64 Projektionen -> plan.limit, keine Schlüssel, keine Treffer (fail-closed)', K['plan'] and K['plan'].get('limit') and not K['plan']['admit'] and all(m is None for m in K['m']), K['plan'])
        d = pg.evaluate('(g) => window.__bind(g)', [[{'rep': 0, 'idx': i, 'alt': ''} for i in range(3)]])[0]
        check(tag + ' Grenze: Entscheidung -> kein-plan (nicht bound)', d['state'] != 'bound' and d['reason'] == 'kein-plan', d)
        return
    got = {k: (tuple(v) if v else None) for k, v in (K['plan']['admit'] if K['plan'] else [])}
    check(tag + ' SCHLUESSEL Kadri == Helper-abgeleitet (%d)' % len(R['exp']), got == R['exp'], {'nurKadri': {k: v for k, v in got.items() if R['exp'].get(k, 'X') != v}, 'nurHelper': {k: v for k, v in R['exp'].items() if got.get(k, 'X') != v}})
    bad = []
    for u, m in zip(R['urls'], K['m']):
        if not m or m['init']: continue
        okk = any(consistent(m['alt'], s) and str(m['rep']) in j['reps'] and j['reps'][str(m['rep'])]['urls'][m['idx'] - j['reps'][str(m['rep'])]['first']] == u
                  for s, j in R['adm'].items() if 0 <= m['idx'] - j['reps'].get(str(m['rep']), {'first': 0})['first'] < j['reps'].get(str(m['rep']), {'count': 0})['count'])
        if not okk: bad.append([u, m])
    check(tag + ' SOUND Einzeltreffer (%d Adressen, %d Treffer)' % (len(R['urls']), sum(1 for m in K['m'] if m and not m['init'])), not bad, bad[:5])
    # KOMBI: je Paar (rep a, rep b) und je Paar zulässiger Einzeltreffer-Alternativen
    byrep = {}
    for u, m in zip(R['urls'], K['m']):
        if m and not m['init']: byrep.setdefault(m['rep'], {}).setdefault(m['alt'], []).append(m)
    groups, desc = [], []
    reps = sorted(byrep)
    for a, b in itertools.combinations(reps, 2):
        for aa in byrep[a]:
            for bb in byrep[b]:
                ha = sorted(byrep[a][aa], key=lambda x: x['idx'])[:3]; hb = sorted(byrep[b][bb], key=lambda x: x['idx'])[:3]
                groups.append(ha + hb); desc.append((a, aa, b, bb))
    D = pg.evaluate('(g) => window.__bind(g)', groups) if groups else []
    viol, gated = [], []
    for (a, aa, b, bb), d in zip(desc, D):
        if d['state'] != 'bound': continue
        full = [s for s, j in R['adm'].items() if consistent(d['alt'], s) and str(a) in j['reps'] and str(b) in j['reps']]
        if not full: viol.append({'reps': [a, b], 'alts': [aa, bb], 'bound': d['alt'], 'gate': d['gate'], 'helper': R['H'].get(d['alt'], {}).get('error')})
        if d['gate'] and not d['gate']['ok']: gated.append(d['alt'])
    info(tag + ' KOMBI Paare geprüft / gebunden', [len(D), sum(1 for d in D if d['state'] == 'bound')])
    check(tag + ' KOMBI jede gebundene Auswahl liegt in einer zulässigen vollständigen Projektion', not viol, viol[:4])
    if viol: info(tag + ' KOMBI Angebotspfad dashGateFor(alt) der Verletzungen (Tiefenverteidigung)', [v['gate'] for v in viol[:4]])

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.goto('about:blank')
    pg.add_script_tag(content=SRC + '\n;window.__dashok = typeof dfpPlanAdmit === "function";'); pg.add_script_tag(content=JS)
    if not pg.evaluate('window.__dashok'):
        print('INFO Arbeitsbaum ohne dfpPlanAdmit (Stand vor B4-Korrektur) – Schlüsselvergleich entfällt')
    for n in sorted(os.listdir(MDIR)):
        if not n.endswith('.mpd'): continue
        print('--- ' + n, flush=True)
        try:
            R = run(pg, n)
        except Exception as e:
            check(n + ' Lauf', False, repr(e)[:300]); continue
        tag = n.split('-')[0]
        if not pg.evaluate('window.__dashok'):
            # Stand vor B4: nur SOUND/KOMBI ohne Schlüsselvergleich
            R['K']['plan'] = R['K']['plan'] or {'admit': []}
        common(pg, R, tag, expect_limit=(n.startswith('y03')))
        if n.startswith('y01'):
            info('y01 Helper FIRST', R['H'].get('s0:0;s1:0', {}).get('error'))
            check('y01 FIRST (s0:0;s1:0) beim Helper abgelehnt, die drei anderen zulässig: Kadri plan.admitted == 3',
                  R['K']['plan'].get('admitted') == 3 and len(R['adm']) == 3, R['K']['plan'])
        if n.startswith('y07'):
            vid = [(u.split('example')[1], m) for u, m in zip(R['urls'], R['K']['m']) if '/v-' in u]
            info('y07 Videoadressen (jede in zwei Darstellungen/Teilauswahlen geplant) -> Kadri-Zuordnung', vid[:4])
            check('y07 mehrdeutige Videoadresse (rep0|r0:0 und rep1|r1:1) wird keiner Darstellung zugeordnet (kein first-wins)', all(m is None for u, m in vid) and len(vid) > 0, vid[:4])
        if n.startswith('y05'):
            info('y05 Kadri-Treffer (Auszug)', [[u.rsplit('/', 1)[1], m] for u, m in zip(R['urls'], R['K']['m'])][:8])
        if n.startswith('y06'):
            info('y06 Treffer gleiche Adresse HEVC/AVC -> Darstellung', [[u.rsplit('/', 1)[1], m and m['rep']] for u, m in zip(R['urls'], R['K']['m']) if '/v' in u][:6])
    b.close()
print('ERGEBNIS: %d von %d' % (sum(res), len(res)))
sys.exit(0 if all(res) else 1)
