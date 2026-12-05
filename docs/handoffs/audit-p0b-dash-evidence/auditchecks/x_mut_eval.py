#!/usr/bin/env python3
# Nachauswertung der eigenen Mutationen (x_own_mutations.py) nach ZUSICHERUNGSNAMEN statt nach vollem Zeilentext.
# Erkannt = mindestens eine Zusicherung desselben Prüfers ist in der unmutierten Kontrolle (CTRL) OK und im Mutanten FAIL.
# Absturz/Importfehler/Timeout allein zählt nicht: ein Prüfer ohne ERGEBNIS-Zeile wird als "ohne Ergebnis" ausgewiesen.
# Aufruf: x_mut_eval.py <logs/omut>
import json, os, re, sys

def key(line):
    t = re.sub(r'^(OK|FAIL|PASS)\s+', '', line.strip())
    return re.split(r'\s+[–-]\s+', t, maxsplit=1)[0].strip()

def parse(path):
    oks, fails, erg = set(), set(), None
    for l in open(path, encoding='utf-8', errors='replace').read().splitlines():
        if l.startswith('OK') or l.startswith('PASS'): oks.add(key(l))
        elif l.startswith('FAIL'): fails.add(key(l))
        elif l.startswith('AssertionError') and ']: ' in l: fails.add(key(l.split(']: ', 1)[1]))
        elif l.startswith('ERGEBNIS') or l.startswith('RESULT '): erg = l
    return oks, fails, erg

def main():
    d = sys.argv[1]
    ctrl = {f[:-4]: parse(os.path.join(d, 'CTRL', f)) for f in os.listdir(os.path.join(d, 'CTRL')) if f.endswith('.log')}
    out = []
    for mid in sorted(x for x in os.listdir(d) if x != 'CTRL' and os.path.isdir(os.path.join(d, x))):
        res = json.load(open(os.path.join(d, mid, 'result.json'), encoding='utf-8'))
        per = {}
        for f in sorted(os.listdir(os.path.join(d, mid))):
            if not f.endswith('.log'): continue
            tn = f[:-4]; oks, fails, erg = parse(os.path.join(d, mid, f))
            c_oks, c_fails, c_erg = ctrl.get(tn, (set(), set(), None))
            killed = sorted(k for k in fails if k in c_oks and k not in c_fails)
            per[tn] = {'ctrl': c_erg, 'mutant': erg, 'killedBy': killed, 'noResult': erg is None}
        det = any(v['killedBy'] and not v['noResult'] for v in per.values())
        out.append({'id': mid, 'diffSha256': res.get('diffSha256'), 'activated': all((res.get('activation') or {}).values()) and bool(res.get('activation')),
                    'declaredExpectationMet': res.get('detected'), 'detectedByName': det, 'cleanedUp': res.get('cleanedUp'), 'testers': per})
    print(json.dumps(out, ensure_ascii=False, indent=1))
    for o in out:
        print('#', o['id'], 'aktiviert' if o['activated'] else 'NICHT AKTIVIERT', '| erkannt' if o['detectedByName'] else '| NICHT ERKANNT',
              '| erklärte Erwartung', 'erfüllt' if o['declaredExpectationMet'] else 'nicht erfüllt', file=sys.stderr)
        for tn, v in o['testers'].items():
            print('   %-9s %s -> %s  %s' % (tn, v['ctrl'], v['mutant'], ('erkannt durch: ' + ' | '.join(k[:90] for k in v['killedBy'][:3])) if v['killedBy'] else ''), file=sys.stderr)

if __name__ == '__main__':
    main()
