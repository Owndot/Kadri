# P0-B NO-GO F-T-2: Gegenproben für den Exitcode-Vertrag der Prüfprogramme – erfolgreiche, fehlgeschlagene, ungültige,
# nicht ausgeführte und vorzeitig abgebrochene Läufe. Jeder Fall ist ein eigener Kindprozess mit der ECHTEN Infrastruktur:
#  - Python: tests/common.py (Vertrag beim Prozessende: 0 PASS, 1 FAIL/Absturz, 2 INVALID/nicht ausgeführt/ohne Check,
#    3 unvollständig/Messmodus)
#  - Node: tests/channel/lib.js (check/summary) sowie guard_check.js und ff_net_check.js gegen eine absichtlich verfälschte
#    Kopie des jeweiligen Hintergrunds (eine erwartete Meldung umbenannt → genau ein Check muss FAIL sein → Exitcode ≠ 0)
# Gezählt wird nur der beobachtete Exitcode; dieser Prüfer startet keinen Browser.
#   python3 tests/exit_contract_check.py
import os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
res = []
def check(name, ok, info=''):
    res.append(bool(ok)); print(('OK   ' if ok else 'FAIL ') + name + ('' if ok else '  – ' + str(info)), flush=True)

PY = {
    'pass':            "check('a', True); check('b', True); done()",
    'fail':            "check('a', True); check('b', False); done()",
    'invalid':         "check('a', True); guarded('b', True, False, why='Voraussetzung fehlt'); done()",
    'not-run':         "check('a', True); not_run('b', 'übersprungen'); done()",
    'no-checks':       "done()",
    'no-done':         "check('a', True)",
    'early-exit0':     "check('a', True); sys.exit(0)",
    'exit0-after-fail': "check('a', False); done(); sys.exit(0)",
    'crash-before':    "check('a', True); raise RuntimeError('Absturz')",
    'crash-after':     "check('a', True); done(); raise RuntimeError('Absturz nach dem Abschluss')",
    'syntaxerror-js':  "check('a', True); raise Exception('Page.evaluate: SyntaxError: missing ) after argument list')",
    'explicit-exit1':  "check('a', True); done(); sys.exit(1)",
    'check-after-done-fail': "check('a', True); done(); check('nachgereicht', False)",
    'measure':         "measurement_only('Test')",
    # H3 (N-T-1): Ausnahme in einem Nebenthread, danach done() bzw. explizites sys.exit(0)
    'thread-exception': "import threading\ncheck('a', True)\nt = threading.Thread(target=lambda: 1/0); t.start(); t.join()\ndone()",
    'thread-exc-exit0': "import threading\ncheck('a', True)\nt = threading.Thread(target=lambda: 1/0); t.start(); t.join()\ndone(); sys.exit(0)",
}
WANT = {'pass': 0, 'fail': 1, 'invalid': 2, 'not-run': 2, 'no-checks': 2, 'no-done': 3, 'early-exit0': 3, 'exit0-after-fail': 1,
        'crash-before': 1, 'crash-after': 1, 'syntaxerror-js': 1, 'explicit-exit1': 1, 'check-after-done-fail': 1, 'measure': 3,
        'thread-exception': 1, 'thread-exc-exit0': 1}
with tempfile.TemporaryDirectory() as d:
    for k, body in PY.items():
        f = os.path.join(d, 'case_%s.py' % k.replace('-', '_'))
        open(f, 'w').write('import sys\nsys.path.insert(0, %r)\nfrom common import *\n%s\n' % (HERE, body))
        r = subprocess.run([sys.executable, f], capture_output=True, text=True, timeout=60)
        check('Python/common: %-22s → Exitcode %d' % (k, WANT[k]), r.returncode == WANT[k], (r.returncode, r.stdout[-300:], r.stderr[-300:]))
    # ausdrücklich: PASS nur mit Ergebniszeile
    r = subprocess.run([sys.executable, os.path.join(d, 'case_pass.py')], capture_output=True, text=True, timeout=60)
    check('Python/common: PASS-Lauf trägt die Ergebniszeile', r.returncode == 0 and 'ERGEBNIS: 2 von 2' in r.stdout, r.stdout[-200:])
    r = subprocess.run([sys.executable, os.path.join(d, 'case_no_done.py')], capture_output=True, text=True, timeout=60)
    check('Python/common: unvollständiger Lauf ohne Ergebniszeile, mit Statusmeldung', 'ERGEBNIS' not in r.stdout and 'UNVOLLSTÄNDIG' in r.stdout, r.stdout[-200:])

    LIB = os.path.join(HERE, 'channel', 'lib.js')
    JS = {
        'pass': "check('a', true); summary('x');",
        'fail': "check('a', true); check('b', false); summary('x');",
        'no-summary': "check('a', true);",
        'hang-free-end': "check('a', true); new Promise(() => {});",   # Ereignisschleife leer, nie summary
        'throw': "check('a', true); throw new Error('Absturz');",
        'reject': "(async () => { check('a', true); throw new Error('Absturz async'); })();",
        'no-checks-summary': "summary('x');",
        # H3 (N-T-1): spätere Zuweisung durch das Prüfprogramm nach einem FAIL bzw. vor summary()
        'exitcode0-after-fail': "check('a', true); check('b', false); summary('x'); process.exitCode = 0;",
        'exit0-after-fail': "check('a', true); check('b', false); summary('x'); process.exit(0);",
        'exit0-before-summary': "check('a', true); process.exit(0);",
        'exitcode0-pass': "check('a', true); summary('x'); process.exitCode = 0;",
    }
    JWANT = {'pass': 0, 'fail': 1, 'no-summary': 3, 'hang-free-end': 3, 'throw': 1, 'reject': 1, 'no-checks-summary': 1,
             'exitcode0-after-fail': 1, 'exit0-after-fail': 1, 'exit0-before-summary': 3, 'exitcode0-pass': 0}
    for k, body in JS.items():
        f = os.path.join(d, 'case_%s.js' % k.replace('-', '_'))
        open(f, 'w').write("const { check, summary } = require(%r);\n%s\n" % (LIB, body))
        r = subprocess.run(['node', f], capture_output=True, text=True, timeout=60)
        check('Node/channel-lib: %-18s → Exitcode %d' % (k, JWANT[k]), r.returncode == JWANT[k], (r.returncode, r.stdout[-200:], r.stderr[-200:]))

    # guard_check.js / ff_net_check.js: Kontrolle (echter Hintergrund) PASS, verfälschte Kopie FAIL mit Exitcode ≠ 0
    for chk, bg in (('guard_check.js', 'chrome/background.js'), ('ff_net_check.js', 'firefox/background.js')):
        src = os.path.join(ROOT, bg)
        r0 = subprocess.run(['node', os.path.join(HERE, chk), src], capture_output=True, text=True, timeout=120)
        text = open(src, encoding='utf-8').read()
        msg = 'nicht erlaubt: Schutzregeln fehlen'
        # (Verzeichnis samt vendor/ kopieren: der Prüfer lädt ../vendor/psl.js neben dem Hintergrund)
        import shutil
        croot = os.path.join(d, chk + '-root')
        cdir = os.path.join(croot, os.path.basename(os.path.dirname(src)))
        shutil.copytree(os.path.dirname(src), cdir)
        shutil.copytree(os.path.join(ROOT, 'vendor'), os.path.join(croot, 'vendor'))
        bad = os.path.join(cdir, os.path.basename(src))
        open(bad, 'w', encoding='utf-8').write(text.replace(msg, 'nicht erlaubt: Regeln fehlen'))
        r1 = subprocess.run(['node', os.path.join(HERE, chk), bad], capture_output=True, text=True, timeout=120)
        check('%s: Kontrolle am echten Hintergrund Exitcode 0 mit Ergebniszeile' % chk, r0.returncode == 0 and 'ERGEBNIS' in r0.stdout and 'FAIL ' not in r0.stdout, (r0.returncode, r0.stdout[-200:]))
        check('%s: verfälschte Meldung (Text %d× ersetzt) → FAIL-Zeile und Exitcode 1' % (chk, text.count(msg)), text.count(msg) >= 1 and r1.returncode == 1 and 'FAIL ' in r1.stdout, (r1.returncode, r1.stdout[-300:]))
        r2 = subprocess.run(['node', os.path.join(HERE, chk), os.path.join(d, 'fehlt.js')], capture_output=True, text=True, timeout=60)
        check('%s: fehlende Eingabe (Absturz) → Exitcode ≠ 0' % chk, r2.returncode != 0, r2.returncode)

# H3 (N-T-1): nicht abfangbare Umgehungen (os._exit, process.exit(0), process.exitCode = 0) verwendet kein Prüfprogramm unter
# tests/ – statisch geprüft (ausgenommen dieser Vertragsprüfer selbst, der sie nur als Fallkörper erzeugt)
import re
BYPASS = re.compile(r'os\._exit\(|process\.exit\(\s*0\s*\)|process\.exitCode\s*=\s*0\b')
hits = []
for dp, dn, fn in os.walk(HERE):
    dn[:] = [x for x in dn if x not in ('__pycache__', 'node_modules')]
    for n in fn:
        if not n.endswith(('.py', '.js')): continue
        f = os.path.join(dp, n)
        if os.path.abspath(f) in (os.path.abspath(__file__), os.path.join(HERE, 'common.py')): continue
        try: t = open(f, encoding='utf-8', errors='replace').read()
        except Exception: continue
        if BYPASS.search(t): hits.append(os.path.relpath(f, ROOT))
check('statisch: kein Prüfprogramm unter tests/ verwendet os._exit, process.exit(0) oder process.exitCode = 0', not hits, hits[:10])
pass_ = sum(res)
print('ERGEBNIS: %d von %d' % (pass_, len(res)))
sys.exit(0 if res and all(res) else 1)
