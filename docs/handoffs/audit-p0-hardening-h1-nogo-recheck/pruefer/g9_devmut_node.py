"""Unabhängiger Nachlauf der Entwicklermutanten (DEV 51, H1 25, NEW 22) – NUR deren Node-Zusicherungen.
Eigener Treiber: Mutationstexte und vorab benannte Erwartungen werden aus den Entwicklerdateien des Endstands GELESEN
(tests/h1n_mutation_check.py, h1_mutation_check.py, p0b_mutation_check.py, unverändert), Ausführung/Bewertung hier:
Wegwerf-Arbeitsbaum, Reset per git checkout/clean vor jeder Mutation, jede Ersetzung genau 1× (sonst NICHT ANWENDBAR),
Node-Prüfer ('node' = Prüfer + Zieldatei, 'nodewt' = Prüfer + Arbeitsbaum). ERKANNT nur, wenn eine benannte Zusicherung im
Kontrolllauf OK und im Mutanten FAIL ist; Absturz/Zeitgrenze zählt nie. Browser-Erwartungen (e2e) werden NICHT wiederholt
und als solche ausgewiesen.
  python3 g9_devmut_node.py <endstand-tests-ordner> <wegwerf-arbeitsbaum> <logordner>"""
import hashlib, json, os, subprocess, sys
TESTS, WT, LOG = [os.path.abspath(x) for x in sys.argv[1:4]]
sys.path.insert(0, TESTS); sys.argv = sys.argv[:1]
import h1n_mutation_check as N
H = N.H; P = H.P
def sh(cmd, cwd, timeout=900):
    try: return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e: return subprocess.CompletedProcess(cmd, 124, e.stdout or '', 'ZEITGRENZE')
def reset():
    sh(['git', 'checkout', '--', '.'], WT); sh(['git', 'clean', '-fdq', '-e', 'node_modules'], WT)
def plan(mid):
    if mid in N.NEW: d, edits, testers, exp = N.NEW[mid]; return edits, exp
    return P.M[mid][0], P.EXPECT.get(mid, [])
def run_tester(tn):
    t = P.TESTERS[tn]
    if t[0] == 'node': r = sh(['node', os.path.join(WT, t[1]), os.path.join(WT, t[2])], WT)
    elif t[0] == 'nodewt': r = sh(['node', os.path.join(WT, t[1]), WT], WT)
    else: return None
    out = r.stdout + r.stderr
    lines = out.splitlines(); oks, fails = P.parse(out)   # Zeilenformat der Entwicklerprüfer (OK/PASS/ok, FAIL, AssertionError)
    return {'exit': r.returncode, 'oks': oks, 'fails': fails,
            'erg': ([l for l in lines if l.startswith('ERGEBNIS') or l.startswith('RESULT')] or [None])[-1], 'out': out}
def has(lines, pre): return any(pre[1:] in l.split('  – ')[0] for l in lines) if pre.startswith('*') else any(l.startswith(pre) for l in lines)
ids = H.DEV + H.H1_IDS + N.NEW_IDS
node_testers = sorted({tn for m in ids for tn, _ in plan(m)[1] if P.TESTERS.get(tn, ('x',))[0] in ('node', 'nodewt')})
os.makedirs(LOG, exist_ok=True)
reset(); ctrl = {}
for tn in node_testers:
    ctrl[tn] = run_tester(tn); open(os.path.join(LOG, 'CTRL-' + tn + '.txt'), 'w').write(ctrl[tn]['out'])
    print('CTRL', tn, ctrl[tn]['exit'], ctrl[tn]['erg'], flush=True)
summary = {}
for mid in ids:
    edits, exp = plan(mid)
    nexp = [(tn, pre) for tn, pre in exp if tn in node_testers]
    if not nexp:
        summary[mid] = {'status': 'NUR-BROWSER', 'erwartungen': [tn for tn, _ in exp]}; print(mid, 'NUR-BROWSER', flush=True); continue
    reset(); bad = None
    for f, a, b in edits:
        p = os.path.join(WT, f); t = open(p, encoding='utf-8').read()
        if t.count(a) != 1: bad = '%s: %d×' % (f, t.count(a)); break
        open(p, 'w', encoding='utf-8').write(t.replace(a, b))
    if bad:
        summary[mid] = {'status': 'NICHT-ANWENDBAR', 'grund': bad}; print(mid, 'NICHT-ANWENDBAR', bad, flush=True); continue
    diff = sh(['git', 'diff'], WT).stdout
    d = os.path.join(LOG, mid); os.makedirs(d, exist_ok=True); open(os.path.join(d, 'diff.patch'), 'w').write(diff)
    res = {}; det = []
    for tn in sorted({tn for tn, _ in nexp}):
        r = run_tester(tn); open(os.path.join(d, tn + '.txt'), 'w').write(r['out']); res[tn] = r
    for tn, pre in nexp:
        c, m = ctrl[tn], res[tn]
        okc = has(c['oks'], pre) and not has(c['fails'], pre); failm = has(m['fails'], pre)
        det.append({'tester': tn, 'zusicherung': pre, 'okKontrolle': okc, 'failMutant': failm})
    crashed = sorted(tn for tn, r in res.items() if r['exit'] not in (0, 1) or not r['erg'])
    s = {'status': 'ERKANNT' if any(x['okKontrolle'] and x['failMutant'] for x in det) else 'NICHT-ERKANNT-NODE',
         'diff_sha256': hashlib.sha256(diff.encode()).hexdigest(), 'erwartungen': det, 'absturz': crashed,
         'browser_erwartungen_nicht_wiederholt': [tn for tn, _ in exp if tn not in node_testers]}
    summary[mid] = s; open(os.path.join(d, 'result.json'), 'w').write(json.dumps(s, ensure_ascii=False, indent=1))
    print(mid, s['status'], s['diff_sha256'][:16], 'absturz=' + ','.join(crashed), flush=True)
reset()
open(os.path.join(LOG, 'summary.json'), 'w').write(json.dumps(summary, ensure_ascii=False, indent=1))
from collections import Counter
print('ZAEHLUNG', json.dumps(Counter(v['status'] for v in summary.values())), 'von', len(ids))
