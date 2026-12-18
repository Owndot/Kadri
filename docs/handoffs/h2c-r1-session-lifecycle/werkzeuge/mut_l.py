"""Gezielte Rückbauten H2-C R1-Lebenszyklus (gemeinsame Sitzungsentscheidung je Öffnungsvorgang): je Rückbau eine Kopie des
Arbeitsbaums, jede Ersetzung genau einmal, Neubau, benannte Prüfer gegen den PRODUKTBAU (dist/chrome). Erkannt = mindestens ein
benannter Prüfer endet mit Exit != 0 und meldet mindestens ein FAIL. 'Modell' = nur über die Modellprüfer erkennbar (im Browser
durch eine zweite Schicht verdeckt oder nicht beobachtbar); die Browserprüfer laufen dort trotzdem und werden mit ausgewiesen.
Aufruf aus der Repo-Wurzel:
  NS_WRAP=<loopback-huelle.sh> AUDIT_ROOT=<arbeitsbaum audit b43d2c2> TMPDIR=<medienordner> \\
    python3 docs/handoffs/h2c-r1-session-lifecycle/werkzeuge/mut_l.py [L-M…]
NS_WRAP: Hülle, die einen Befehl in einem eigenen Netz-Namespace (nur Loopback) mit xvfb startet (KADRI_EXT wird durchgereicht).
AUDIT_ROOT: unveränderter Auditbaum (für 'a:'-Prüfer = docs/handoffs/audit-h2c-r1/wechsel.py); fehlt er, entfallen diese Prüfer."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.getcwd()
WRAP = os.environ.get('NS_WRAP', '')
AUDIT = os.environ.get('AUDIT_ROOT', '')
SP = tempfile.mkdtemp(prefix='kadri-mutl-')
C040, C127, C170 = 'src/040-quellen-netzwerk.js', 'src/127-player-mp4.js', 'src/170-player-laden.js'
MUT = {
  'L-M1 Typprobe ohne gemeinsame Entscheidung (fest same-origin, Stand 3cbfe6e)': (
      [(C040, "credentials: tk.cred, redirect: 'follow'", "credentials: 'same-origin', redirect: 'follow'")],
      ['a:probe', 's:L-probe,L-cors', 'node:h2c_session_gate_check.js'], 'Browser'),
  'L-M2 Controller ohne gemeinsame Entscheidung (neue Instanz nur mit eigener Obergrenze)': (
      [(C170, "        session: openingSession(),\n", "")],
      ['s:L-sesslate,L-double'], 'Browser'),
  'L-M3 anonymer Versand an fremde Origin senkt den Öffnungsvorgang nicht': (
      [(C127, "if (!m4sameOrigin(target)) { g.lower('Abruf an fremde Origin'); return", "if (!m4sameOrigin(target)) { return")],
      ['a:cors', 's:L-cors,L-late', 'node:h2c_session_gate_check.js'], 'Browser'),
  'L-M4 offener angemeldeter Verlauf nicht beachtet (gleichzeitiger Sitzungsabruf erlaubt)': (
      [(C127, "if (g.open > 0) { g.lower('gleichzeitiger Abruf bei offenem Verlauf'); return { cred: 'omit', open: false }; }", "")],
      ['s:L-sesslate', 'node:h2c_session_gate_check.js', 'node:h2c_mp4_ctl_check.js'], 'Browser'),
  'L-M5 unklarer Ausgang (Fehler, Abbruch, Zeitüberschreitung) senkt nicht': (
      [(C127, "if (!fin || !r) g.lower('Verlauf unklar (Fehler, Abbruch oder Zeitüberschreitung)');", "if (!fin || !r) {}")],
      ['s:L-sesslate', 'node:h2c_session_gate_check.js', 'node:h2c_mp4_ctl_check.js'], 'Modell'),
  'L-M6 Controllermodus sinkt erst nach gültiger 206 (Wiederholung nach erster 503, Stand 3cbfe6e)': (
      [(C127, "          if (after === 'omit') this.cred = 'omit';\n", ""), (C127, "          if (first) this.cred = 'omit';\n", "")],
      ['a:retry', 's:L-503', 'node:h2c_mp4_ctl_check.js'], 'Modell'),
  'L-M7 Probenbefund nicht nach Modus getrennt (anonymer Leerbefund gilt für neue Auswahl)': (
      [(C040, "function probeKey(ukey, mode) { return mode === 'omit' ? ukey + '\\nomit' : ukey; }", "function probeKey(ukey, mode) { return ukey; }")],
      ['s:L-anew', 'node:h2c_session_gate_check.js'], 'Browser'),
  'L-M8 verspätete Antwort auf abgeschlossenen Abruf hebt die Entscheidung wieder an': (
      [(C127, "      if (!t || !t.open) return;",
        "      if (!t) return; if (!t.open) { if (fin && r && m4credAfter('same-origin', fin, r) === 'same-origin') g.cred = 'same-origin'; return; }")],
      ['s:L-sesslate', 'node:h2c_session_gate_check.js'], 'Modell'),
}


def run_check(d, chk):
    if chk.startswith('node:'):
        r = subprocess.run(['node', 'tests/' + chk[5:]], cwd=d, capture_output=True, text=True, timeout=600)
        out = r.stdout + r.stderr; lines = out.splitlines()
        return r.returncode, [l for l in lines if l.startswith('FAIL')], ([l for l in lines if l.startswith('RESULT')] or [''])[-1], out
    kind, only = chk.split(':', 1)
    if kind == 'a':
        if not AUDIT:
            return 0, [], 'AUDIT_ROOT fehlt – nicht gemessen', ''
        cmd = ['bash', WRAP, 'python3', '-u', AUDIT + '/docs/handoffs/audit-h2c-r1/wechsel.py'] + only.split(',')
        cwd, env = AUDIT, dict(os.environ, KADRI_EXT=d + '/dist/chrome', PYTHONPATH=AUDIT + '/tests')
    else:
        cmd = ['bash', WRAP, 'python3', '-u', {'s': 'test_h2c_session_ext.py', 'm': 'test_h2c_mp4_ext.py'}[kind]]
        cwd, env = d + '/tests', dict(os.environ, KADRI_EXT=d + '/dist/chrome', H2C_ONLY=only)
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env, timeout=1500)
        out, rc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = str(e.stdout or ''), 124
    lines = out.splitlines()
    fails = [l for l in lines if re.match(r'^\s*FAIL', l)]
    res = [l for l in lines if l.startswith('ERGEBNIS')]
    return rc, fails, (res[-1] if res else ''), out


def one(name):
    reps, checks, where = MUT[name]
    tag = re.sub(r'\W+', '_', name.split()[0])
    d = os.path.join(SP, tag)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    subprocess.run('git ls-files -co --exclude-standard -z | grep -zv "^dist/" | grep -zv "^docs/" | xargs -0 tar -cf - | tar -xf - -C ' + d,
                   shell=True, cwd=ROOT, check=True)
    for f, a, b in reps:
        p = os.path.join(d, f); s = open(p).read()
        if s.count(a) != 1:
            return 'ANKER %s | %s | %d' % (name, f, s.count(a))
        open(p, 'w').write(s.replace(a, b))
    bb = subprocess.run(['node', 'tools/build.js', '--test'], cwd=d, capture_output=True, text=True)
    if bb.returncode:
        return 'BAU-FEHLER | ' + name + ' | ' + bb.stderr[-300:]
    built = open(os.path.join(d, 'dist/chrome/content.js')).read()
    act = all((b.strip()[:40] in built) if b.strip() else (a.strip()[:40] not in built) for f, a, b in reps)
    parts, det, det_browser = [], False, False
    os.makedirs(SP + '/logs', exist_ok=True)
    for c in checks:
        rc, fails, res, out = run_check(d, c)
        open(SP + '/logs/' + tag + '_' + re.sub(r'\W+', '_', c) + '.txt', 'w').write(out)
        if rc != 0 and fails:
            det = True
            det_browser = det_browser or not c.startswith('node:')
        parts.append('%s rc=%d %s FAIL=%d%s' % (c, rc, res, len(fails), (' [' + fails[0].strip()[5:170] + ']') if fails else ''))
    shutil.rmtree(d, ignore_errors=True)
    return ('ERKANNT' if det else 'NICHT ERKANNT') + ' | erwartet über: ' + where + ' | im Browser: ' + ('ja' if det_browser else 'nein') + \
        ' | ' + name + ' | aktiv=' + str(act) + ' | ' + ' | '.join(parts)


if __name__ == '__main__':
    if not WRAP:
        sys.exit('NS_WRAP fehlt (Loopback-Hülle)')
    print('Protokolle: ' + SP + '/logs', flush=True)
    names = [n for n in MUT if any(n.startswith(o + ' ') for o in sys.argv[1:])] if sys.argv[1:] else list(MUT)
    with ThreadPoolExecutor(int(os.environ.get('MUT_PAR', '3'))) as ex:
        for line in ex.map(one, names):
            print(line, flush=True)
