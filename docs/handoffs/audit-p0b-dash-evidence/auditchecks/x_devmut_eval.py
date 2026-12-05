#!/usr/bin/env python3
# Nachauswertung der 30 Entwicklermutationen (tests/p0b_mutation_check.py, Protokolle unter <AUDIT_DIR>/logs/mut/<ID>/)
# gegen die UNMUTIERTE Kontrolle derselben Prüfer aus der eigenen Vollregression am Endstand (<AUDIT_DIR>/logs/end/).
# Der Entwicklerprüfer zählt jedes FAIL als Erkennung; hier gilt eine Mutation nur als erkannt, wenn dieselbe Zusicherung
# (Name bis zum Trenner „ – “) in der Kontrolle OK und im Mutanten FAIL ist. Ein Prüfer ohne Ergebniszeile im Mutanten
# (Absturz, Importfehler, Zeitgrenze) zählt nicht; ebenso nicht ein Prüfer, für den keine Kontrolle vorliegt.
# Aufruf: x_devmut_eval.py <AUDIT_DIR>
import json, os, re, sys

def key(line):
    t = re.sub(r'^(OK|FAIL|PASS|ok|not ok)\s+', '', line.strip())
    return re.split(r'\s+[–-]\s+', t, maxsplit=1)[0].strip()

def parse(path):
    oks, fails, erg = set(), set(), None
    for l in open(path, encoding='utf-8', errors='replace').read().splitlines():
        if l.startswith('OK') or l.startswith('PASS '): oks.add(key(l))
        elif l.startswith('FAIL'): fails.add(key(l))
        elif l.startswith('AssertionError') and ']: ' in l: fails.add(key(l.split(']: ', 1)[1]))
        if re.match(r'^(ERGEBNIS|RESULT |ERGEBNIS:)', l) or re.search(r'\b\d+ von \d+\b', l) and l.startswith('ERGEBNIS'): erg = l
    return oks, fails, erg

def control(S, tester):
    b = re.sub(r'(\[[^\]]*\])?(_\(prod\))?$', '', os.path.basename(tester))   # Teilläufe x[b2] und Produktfassung _(prod): Kontrolle = Gesamtlauf
    cands = []
    if b.endswith('.py'): cands = [S + '/logs/end/comp/' + b[:-3] + '.log', S + '/logs/end/ext/' + b[:-3] + '.log', S + '/logs/end/' + b[:-3] + '.log']
    elif b.endswith('.js'): cands = [S + '/logs/end/node/' + b[:-3] + '.log', S + '/logs/end/' + b[:-3] + '.log']
    for c in cands:
        if os.path.exists(c): return c
    return None

def main():
    S = sys.argv[1]; d = S + '/logs/mut'
    rows = []
    for mid in sorted(os.listdir(d)):
        rp = os.path.join(d, mid, 'result.json')
        if not os.path.exists(rp): continue
        res = json.load(open(rp, encoding='utf-8'))
        per = {}
        for f in sorted(os.listdir(os.path.join(d, mid))):
            if not f.endswith('.log') or f.startswith('build'): continue
            tester = f[:-4]; oks, fails, erg = parse(os.path.join(d, mid, f))
            cp = control(S, tester)
            if cp: c_oks, c_fails, c_erg = parse(cp)
            else: c_oks, c_fails, c_erg = set(), set(), None
            killed = sorted(k for k in fails if k in c_oks and k not in c_fails)
            per[tester] = {'control': c_erg, 'controlLog': cp and os.path.relpath(cp, S), 'mutant': erg, 'killedBy': killed}
        act = res.get('activation') or {}
        det = any(v['killedBy'] and v['mutant'] and v['control'] for v in per.values())
        rows.append({'id': mid, 'diffSha256': res.get('diffSha256'), 'activated': bool(act) and all(act.values()), 'devDetected': res.get('detected'),
                     'devCrashOnly': res.get('crashOnly'), 'detectedVsControl': det, 'cleanedUp': res.get('cleanedUp'), 'testers': per})
    print(json.dumps(rows, ensure_ascii=False, indent=1))
    for r in rows:
        print('#', r['id'], r['diffSha256'][:12] if r['diffSha256'] else '-', 'aktiviert' if r['activated'] else 'NICHT AKTIVIERT',
              '| Entwickler:', r['devDetected'], '| gegen Kontrolle:', 'erkannt' if r['detectedVsControl'] else 'NICHT erkannt', '| aufgeräumt', r['cleanedUp'], file=sys.stderr)
        for t, v in r['testers'].items():
            print('   %-40s %s -> %s  %s' % (t, (v['control'] or 'KEINE KONTROLLE')[:30], (v['mutant'] or 'OHNE ERGEBNIS')[:30],
                  ('· ' + ' | '.join(k[:80] for k in v['killedBy'][:2])) if v['killedBy'] else ''), file=sys.stderr)

if __name__ == '__main__':
    main()
