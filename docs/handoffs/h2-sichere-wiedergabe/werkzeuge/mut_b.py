"""Gegenmutationen H2 (b): je Mutation Kopie des Arbeitsbaums, jede Ersetzung genau einmal, Neubau (Testfassung), benannte Prüfer.
Erkannt = ein benannter Prüfer endet mit Exit != 0 und meldet mindestens ein FAIL. Sonderfall 'fbinv': test_fbown misst das
Vorschaubild beim Spiegeln aus der MP4 – am Stand (b) bewusst FAIL (Funktionsverlust); erscheint es wieder (Zeile OK), hat die
Vorschau die Datei nativ geladen → Mutation erkannt."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
# Aufruf aus der Wurzel des Repos: NS_WRAP=<ns.sh> python3 docs/handoffs/h2-sichere-wiedergabe/werkzeuge/mut_b.py [B-M…]
# NS_WRAP: Hülle, die einen Befehl in einem eigenen Netz-Namespace (nur Loopback) mit xvfb startet (wie bei allen Browserprüfern dieses Repos).
ROOT = os.getcwd()
WRAP = os.environ.get('NS_WRAP', '')
SP = tempfile.mkdtemp(prefix='kadri-mutb-')
C010, C130, C170, C230, C260 = 'src/010-kopf.js', 'src/130-player-aufbau.js', 'src/170-player-laden.js', 'src/230-player-vorschau.js', 'src/260-player-schliessen.js'
MUT = {
  'B-M1 Sperre aus (NATIVE_NET_START wahr)': ([(C010, "const NATIVE_NET_START = !IS_KADRI;", "const NATIVE_NET_START = true;")], ['b:K1,N1,N6,N7']),
  'B-M2 Dateibeleg lädt wieder nativ (Wache im Dateizweig entfernt)': ([(C170, "      if (!NATIVE_NET_START) { st.nativeWhy = 'Datei belegt – natives Laden in der Erweiterung gesperrt (H2)'; tryNext(); return; }\n", "")], ['b:K1,N1,N6,N7']),
  'B-M3 Seitenelement gilt immer als steuerbar (origDriveOk wahr)': ([(C260, "    try { return !!o && o.readyState >= 1 && origPageDriven(o); } catch (e) { return false; }", "    return true;")], ['b:H,P,V']),
  'B-M4 Übergabewache ohne Steuerbarkeitsprüfung (origStartGuard)': ([(C260, "        if (!origDriveOk(o)) return false;   // H2 (b): Netzadresse oder nicht geladen – Kadri startet/verstellt nicht\n", "")], ['b:H']),
  'B-M5 Fortsetzen nach Schließen ohne Steuerbarkeitsprüfung (Probe/Start)': ([(C260, "      if (!origDriveOk(o)) return;   // H2 (b): Netzadresse – Start bleibt der Seite (keine Probe, kein Start)\n", "")], ['b:H', 'node']),
  'B-M6 Bedienung wirkt beim Spiegeln wieder aufs Original (M)': ([(C130, "const M = () => (st.mode === 'capture' && origDriveOk(orig) ? orig : vid);", "const M = () => (st.mode === 'capture' ? orig : vid);")], ['b:V']),
  'B-M7 Spiegeln startet angehaltenes Netz-Original': ([(C170, "if (orig.paused && ((originalUrl && !origSourceAllowed(st, originalUrl, playbackAllowed)) || !origDriveOk(orig))) {", "if (orig.paused && ((originalUrl && !origSourceAllowed(st, originalUrl, playbackAllowed)))) {"),
      (C170, "      if (orig.paused && origDriveOk(orig)) orig.play().catch(() => {});", "      if (orig.paused) orig.play().catch(() => {});")], ['b:K1,P']),
  'B-M8 Vorschau lädt wieder nativ (prevDirectOk ohne Sperre)': ([(C230, "const prevDirectOk = (u) => NATIVE_NET_START && prevTypeOk(u);", "const prevDirectOk = (u) => prevTypeOk(u);")], ['fbinv', 'node']),
}


def run_check(d, chk):
    env = dict(os.environ, KADRI_EXT=d + '/dist/test')
    if chk == 'node':
        r = subprocess.run(['node', 'tests/h2b_native_decision_check.js'], cwd=d, capture_output=True, text=True)
        out = r.stdout + r.stderr; lines = out.splitlines()
        return r.returncode, [l for l in lines if l.startswith('FAIL')], ([l for l in lines if l.startswith('RESULT')] or [''])[-1], out
    if chk.startswith('b:'):
        env.update(H2B_ONLY=chk[2:])
        cmd = ['bash', WRAP, 'python3', '-u', 'test_h2b_no_native_ext.py']
    else:
        cmd = ['bash', WRAP, 'python3', '-u', 'test_fbown.py']
    try:
        r = subprocess.run(cmd, cwd=d + '/tests', capture_output=True, text=True, env=env, timeout=900)
        out, rc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = str(e.stdout or ''), 124
    lines = out.splitlines()
    if chk == 'fbinv':
        hit = [l for l in lines if 'Vorschaubild' in l and ('MP4 desselben Videos' in l or 'MP4 des Beitrags' in l) and l.startswith('OK')]
        return (1 if hit else 0), hit, 'fbown Vorschaubild-OK=%d' % len(hit), out
    fails = [l for l in lines if re.match(r'^\s*FAIL', l)]
    res = [l for l in lines if l.startswith('STATUS')]
    return rc, fails, (res[-1] if res else ''), out


def one(name):
    reps, checks = MUT[name]
    tag = re.sub(r'\W+', '_', name.split()[0])
    d = os.path.join(SP, tag)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    subprocess.run('git ls-files -co --exclude-standard -z | grep -zv "^dist/" | xargs -0 tar -cf - | tar -xf - -C ' + d, shell=True, cwd=ROOT, check=True)
    for f, a, b in reps:
        p = os.path.join(d, f); s = open(p).read()
        if s.count(a) != 1:
            return 'ANKER %s | %s | %d' % (name, f, s.count(a))
        open(p, 'w').write(s.replace(a, b))
    bb = subprocess.run(['node', 'tools/build.js', '--test'], cwd=d, capture_output=True, text=True)
    if bb.returncode:
        return 'BAU-FEHLER | ' + name
    built = open(os.path.join(d, 'dist/test/content.js')).read()
    act = all((b.strip()[:40] in built) if b.strip() else (a.strip()[:40] not in built) for f, a, b in reps)
    parts, det = [], False
    os.makedirs(SP + '/logs', exist_ok=True)
    for c in checks:
        rc, fails, res, out = run_check(d, c)
        open(SP + '/logs/' + tag + '_' + re.sub(r'\W+', '_', c) + '.txt', 'w').write(out)
        if rc != 0 and fails:
            det = True
        parts.append('%s rc=%d %s FAIL=%d%s' % (c, rc, res, len(fails), (' [' + fails[0][5:110] + ']') if fails else ''))
    shutil.rmtree(d, ignore_errors=True)
    return ('ERKANNT' if det else 'NICHT ERKANNT') + ' | ' + name + ' | aktiv=' + str(act) + ' | ' + ' | '.join(parts)


if __name__ == '__main__':
    only = sys.argv[1:] or list(MUT)
    names = [n for n in MUT if any(n.startswith(o) for o in only)]
    with ThreadPoolExecutor(3) as ex:
        for line in ex.map(one, names):
            print(line, flush=True)
