# Re-Audit P0-B F-T-2 – eigene Gegenproben zum Exitcode-Vertrag (tests/common.py, tests/channel/lib.js) über die 29 Fälle von
# exit_contract_check.py hinaus. Jeder Fall eigener Kindprozess, gezählt wird nur der beobachtete Exitcode.
#   python3 y_exit_probe.py <kadri-arbeitsbaum>
import os, signal, subprocess, sys, tempfile, time
WT = os.path.abspath(sys.argv[1]); T = os.path.join(WT, 'tests')
res = []
def check(n, ok, info=''): res.append(bool(ok)); print(('OK   ' if ok else 'FAIL ') + n + ('' if ok else '  - ' + str(info)[:300]), flush=True)
def info(n, v): print('INFO ' + n + ': ' + str(v), flush=True)
PY = {   # name: (Körper, erwarteter Exitcode oder None = nur Information)
    'thread-exception':   ("import threading\ncheck('a', True)\nt = threading.Thread(target=lambda: 1/0); t.start(); t.join()\ndone()", None),
    'sigterm-self':       ("import os, signal\ncheck('a', True)\nos.kill(os.getpid(), signal.SIGTERM)", 'nonzero'),
    'keyboardinterrupt':  ("check('a', True)\nraise KeyboardInterrupt()", 'nonzero'),
    'sys-exit-none':      ("check('a', True)\nsys.exit()", 3),
    'sys-exit-string':    ("check('a', True)\nsys.exit('abgebrochen')", 'nonzero'),
    'exit-code-explicit': ("check('a', True); invalid('b', 'x'); done(); sys.exit(exit_code())", 2),
    'done-twice-fail':    ("check('a', True); done(); check('b', False); done()", 1),
    'systemexit-caught':  ("check('a', False)\ntry:\n    sys.exit(0)\nexcept SystemExit:\n    pass\ndone()", 1),
    'os-exit0-after-fail':("import os\ncheck('a', False); done(); os._exit(0)", None),
    'not-run-only':       ("not_run('a', 'x'); done()", 2),
}
JS = {
    'process-exit0-after-fail': ("check('a', true); check('b', false); summary('x'); process.exit(0);", None),
    'exitcode0-after-fail':     ("check('a', true); check('b', false); summary('x'); process.exitCode = 0;", 'nonzero'),
    'reject-after-summary':     ("check('a', true); summary('x'); Promise.reject(new Error('spät'));", 'nonzero'),
    'summary-twice':            ("check('a', false); summary('x'); summary('y');", 'nonzero'),
}
with tempfile.TemporaryDirectory() as d:
    for k, (body, want) in PY.items():
        f = os.path.join(d, 'y_%s.py' % k.replace('-', '_'))
        open(f, 'w').write('import sys\nsys.path.insert(0, %r)\nfrom common import *\n%s\n' % (T, body))
        r = subprocess.run([sys.executable, f], capture_output=True, text=True, timeout=60)
        if want is None: info('Python ' + k + ' Exitcode', r.returncode)
        else: check('Python/common: %-20s → %s (beobachtet %d)' % (k, want, r.returncode), r.returncode != 0 if want == 'nonzero' else r.returncode == want, r.stdout[-200:] + r.stderr[-200:])
    LIB = os.path.join(T, 'channel', 'lib.js')
    for k, (body, want) in JS.items():
        f = os.path.join(d, 'y_%s.js' % k.replace('-', '_'))
        open(f, 'w').write("const { check, summary } = require(%r);\n%s\n" % (LIB, body))
        r = subprocess.run(['node', f], capture_output=True, text=True, timeout=60)
        if want is None: info('Node ' + k + ' Exitcode', r.returncode)
        else: check('Node/channel-lib: %-26s → %s (beobachtet %d)' % (k, want, r.returncode), r.returncode != 0 if want == 'nonzero' else r.returncode == want, r.stdout[-200:] + r.stderr[-200:])
print('ERGEBNIS: %d von %d' % (sum(res), len(res)))
sys.exit(0 if all(res) else 1)
