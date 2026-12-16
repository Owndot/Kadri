"""A2-4 (Re-Audit eb50d21): Bauhygiene bei Parallelbau und Abbruch – an einer Wegwerfkopie des Arbeitsbaums.
  python3 tests/h1p_build_lock_check.py
Fälle:
  P  Parallelbau 2× und 3×: genau ein Lauf Exit 0, alle übrigen Exit 1; danach vollständiger Ausgabesatz, keine Reste.
  K  SIGKILL/SIGTERM/SIGINT während eines Laufs: veröffentlichte Ausgabe ist entweder vollständig oder leer (nie ein halber
     Fassungsordner); der nächste Lauf übernimmt die verwaiste Sperre, baut vollständig und räumt alle .build-*-Reste weg.
  V  Verwaiste Sperre eines nicht laufenden Prozesses: wird übernommen. Sperre eines laufenden Prozesses: Lauf bricht ab,
     dist/ bleibt byte-gleich.
Exitcode 0 nur ohne FAIL."""
import hashlib, os, shutil, signal, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
RES = []


def check(name, ok, info=''):
    RES.append(bool(ok))
    print(('OK   ' if ok else 'FAIL ') + name + (('  – ' + str(info)) if not ok and info != '' else ''), flush=True)


def tree(d):
    h = hashlib.sha256()
    for r, ds, fs in sorted(os.walk(d)):
        ds.sort()
        for f in sorted(fs):
            p = os.path.join(r, f)
            h.update(os.path.relpath(p, d).encode() + b'\0' + hashlib.sha256(open(p, 'rb').read()).digest())
    return h.hexdigest()


W = tempfile.mkdtemp(prefix='kadri-buildlock-')
shutil.copytree(ROOT, W, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git', 'dist', 'node_modules', 'out'))
DIST = os.path.join(W, 'dist')
PUB = ['chrome', 'firefox', 'kadri-chrome-*.zip', 'kadri-firefox-*.zip']


def build():
    return subprocess.Popen(['node', os.path.join(W, 'tools', 'build.js')], cwd=W, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def names():
    try:
        return sorted(os.listdir(DIST))
    except FileNotFoundError:
        return []


def published():
    return [n for n in names() if not n.startswith('.build-')]


p = build(); p.communicate()
REF = {'pub': published(), 'chrome': tree(os.path.join(DIST, 'chrome')), 'firefox': tree(os.path.join(DIST, 'firefox'))}
check('Referenzbau: Exit 0, vier Ausgaben, keine Reste', p.returncode == 0 and len(REF['pub']) == 4 and names() == REF['pub'], names())


def complete():
    return published() == REF['pub'] and tree(os.path.join(DIST, 'chrome')) == REF['chrome'] and tree(os.path.join(DIST, 'firefox')) == REF['firefox']


for n in (2, 3):
    for rep in range(3):
        ps = [build() for _ in range(n)]
        codes = sorted(q.communicate() and q.returncode for q in ps)
        check('P Parallelbau %d× (Wdh. %d): genau ein Lauf erfolgreich, übrige Exit 1, Ausgabe vollständig, keine Reste' % (n, rep + 1),
              codes == [0] + [1] * (n - 1) and complete() and names() == REF['pub'], {'codes': codes, 'names': names()})

for sig in (signal.SIGKILL, signal.SIGTERM, signal.SIGINT):
    for ms in (30, 120, 300, 600):
        build().communicate()
        p = build(); time.sleep(ms / 1000.0); p.send_signal(sig); p.communicate()
        pub = published()
        whole = (not pub) or complete()
        partial_dirs = [d for d in ('chrome', 'firefox') if d in pub and tree(os.path.join(DIST, d)) != REF[d]]
        check('K %s nach %d ms: veröffentlichte Ausgabe vollständig oder leer, kein halber Fassungsordner' % (sig.name, ms),
              whole or (not partial_dirs and set(pub) <= set(REF['pub'])), {'pub': pub, 'partial': partial_dirs})
        q = build(); q.communicate()
        check('K %s nach %d ms: nächster Lauf übernimmt, baut vollständig und räumt alle Reste weg' % (sig.name, ms),
              q.returncode == 0 and complete() and names() == REF['pub'], names())

# V: verwaiste Sperre (Prozess existiert nicht) und Sperre eines laufenden Prozesses
dead = subprocess.Popen(['true']); dead.wait()
with open(os.path.join(DIST, '.build-lock'), 'w') as f:
    f.write(str(dead.pid))
q = build(); q.communicate()
check('V verwaiste Sperre (pid %d beendet): übernommen, Bau vollständig, Sperre danach entfernt' % dead.pid, q.returncode == 0 and complete() and names() == REF['pub'], names())
holder = subprocess.Popen(['sleep', '30'])
try:
    with open(os.path.join(DIST, '.build-lock'), 'w') as f:
        f.write(str(holder.pid))
    before = {'chrome': tree(os.path.join(DIST, 'chrome')), 'pub': published()}
    q = build(); out = q.communicate()[0].decode()
    check('V Sperre eines laufenden Prozesses: Exit 1, Meldung, dist/ unverändert',
          q.returncode == 1 and 'anderer Bau' in out and published() == before['pub'] and tree(os.path.join(DIST, 'chrome')) == before['chrome'], (q.returncode, out[-120:]))
finally:
    holder.kill(); holder.wait()
os.unlink(os.path.join(DIST, '.build-lock'))
shutil.rmtree(W, ignore_errors=True)
print('ERGEBNIS: %d von %d' % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
