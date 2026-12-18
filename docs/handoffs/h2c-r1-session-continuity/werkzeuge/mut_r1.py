"""Gegenmutationen H2-C R1 (Sitzungsmodus) und Sprungprüfung: je Mutation eine Kopie des Arbeitsbaums, jede Ersetzung genau
einmal, Neubau, benannte Prüfer gegen den PRODUKTBAU (dist/chrome). Erkannt = ein benannter Prüfer endet mit Exit != 0 und
meldet mindestens ein FAIL. 'äquivalent' = bewusst redundante Absicherung; Nichterkennung ist dort das erwartete Ergebnis.
Aufruf aus der Repo-Wurzel: NS_WRAP=<loopback-huelle.sh> python3 docs/handoffs/h2c-r1-session-continuity/werkzeuge/mut_r1.py [R-M…]
NS_WRAP: Hülle, die einen Befehl in einem eigenen Netz-Namespace (nur Loopback) mit xvfb startet."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.getcwd()
WRAP = os.environ.get('NS_WRAP', '')
SP = tempfile.mkdtemp(prefix='kadri-mutr1-')
C127, C170, C220 = 'src/127-player-mp4.js', 'src/170-player-laden.js', 'src/220-player-tonspur-standbild.js'
MUT = {
  'R-M1 Korrektur zurückgesetzt (Anmeldedaten je Abruf aus dem Ziel, Stand 06e486f)': (
      [(C127, "const cred = m4credFor(this.cred, target);", "const cred = m4sameOrigin(target) ? 'same-origin' : 'omit';")],
      ['s:R-identity,R-wbw,C-direct', 'node:h2c_mp4_ctl_check.js'], 'erkennen'),
  'R-M2 Antworttyp ignoriert (Kette W → B → W gewinnt die Sitzung zurück)': (
      [(C127, "return r.type === 'basic' || (!r.redirected && r.type === undefined) ? 'same-origin' : 'omit';", "return 'same-origin';")],
      ['s:R-wbw,C-ww', 'node:h2c_mp4_ctl_check.js'], 'erkennen'),
  'R-M3 Modus nach der ersten Antwort nicht festgelegt (Obergrenze der Auswahl bleibt)': (
      [(C127, "          this.cred = m4credAfter(cred, fin, r);   // R1: endgültig; kann nur sinken (nie mehr als beim ersten Abruf)\n", "")],
      ['s:R-wbw', 'node:h2c_mp4_ctl_check.js'], 'erkennen'),
  'R-M4 If-Range an die Sitzung gekoppelt': (
      [(C127, "if (!first && m4sameOrigin(target) && this.val && this.val.strong)", "if (!first && cred === 'same-origin' && this.val && this.val.strong)")],
      ['node:h2c_mp4_ctl_check.js'], 'erkennen'),
  'R-M5 Anmeldedaten immer (credentials include)': (
      [(C127, "credentials: cred, cache: 'no-store',", "credentials: 'include', cache: 'no-store',")],
      ['s:R-identity,C-cors', 'node:h2c_mp4_ctl_check.js'], 'erkennen'),
  'R-M6 Zieladresse nicht zusätzlich geprüft (m4credFor ohne Ziel)': (
      [(C127, "function m4credFor(cred, target) { return cred === 'same-origin' && m4sameOrigin(target) ? 'same-origin' : 'omit'; }",
        "function m4credFor(cred, target) { return cred; }")],
      ['s:R-identity,R-wbw,C-wb', 'node:h2c_mp4_ctl_check.js'], 'äquivalent'),
  'R-M7 Wiederverwendung: anonym erreichte Endadresse nicht an anonym gebunden (anonOnly)': (
      [(C170, "        anonOnly: !!(st.anonFinals && st.anonFinals.has(u)),", "        anonOnly: false,")],
      ['s:R-fallback'], 'erkennen'),
  'R-M8 Wiederverwendung: Typprobe (mit Sitzung) für anonym erreichte Endadresse nicht übersprungen': (
      [(C170, "      if (!NATIVE_NET_START && type !== 'hls' && st.anonFinals && st.anonFinals.has(u)) { startCtl(u); return; }\n", "")],
      ['s:R-fallback'], 'erkennen'),
  'R-M9 Endadresse erst nach gültiger 206 gemeldet (abgelehnte anonyme Antwort zählt nicht)': (
      [(C127, "        if (first && this.h.onMode) this.h.onMode(", "        if (false && first && this.h.onMode) this.h.onMode(")],
      ['s:R-fallback', 'node:h2c_mp4_ctl_check.js'], 'erkennen'),
  'S-M1 Sprung landet 6 s zu früh (Audit-Gegenmutation)': (
      [(C220, "to = clamp(to, r.a, r.b);", "to = clamp(to - 6, r.a, r.b);")],
      ['m:G1', 's:C-direct'], 'erkennen'),
}


def run_check(d, chk):
    if chk.startswith('node:'):
        r = subprocess.run(['node', 'tests/' + chk[5:]], cwd=d, capture_output=True, text=True, timeout=600)
        out = r.stdout + r.stderr; lines = out.splitlines()
        return r.returncode, [l for l in lines if l.startswith('FAIL')], ([l for l in lines if l.startswith('RESULT')] or [''])[-1], out
    kind, only = chk.split(':', 1)
    env = dict(os.environ, KADRI_EXT=d + '/dist/chrome', H2C_ONLY=only)
    cmd = ['bash', WRAP, 'python3', '-u', {'s': 'test_h2c_session_ext.py', 'm': 'test_h2c_mp4_ext.py'}[kind]]
    try:
        r = subprocess.run(cmd, cwd=d + '/tests', capture_output=True, text=True, env=env, timeout=1500)
        out, rc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = str(e.stdout or ''), 124
    lines = out.splitlines()
    fails = [l for l in lines if re.match(r'^\s*FAIL', l)]
    res = [l for l in lines if l.startswith('ERGEBNIS')]
    return rc, fails, (res[-1] if res else ''), out


def one(name):
    reps, checks, want = MUT[name]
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
    parts, det = [], False
    os.makedirs(SP + '/logs', exist_ok=True)
    for c in checks:
        rc, fails, res, out = run_check(d, c)
        open(SP + '/logs/' + tag + '_' + re.sub(r'\W+', '_', c) + '.txt', 'w').write(out)
        if rc != 0 and fails:
            det = True
        parts.append('%s rc=%d %s FAIL=%d%s' % (c, rc, res, len(fails), (' [' + fails[0].strip()[5:170] + ']') if fails else ''))
    shutil.rmtree(d, ignore_errors=True)
    return ('ERKANNT' if det else 'NICHT ERKANNT') + ' | erwartet: ' + want + ' | ' + name + ' | aktiv=' + str(act) + ' | ' + ' | '.join(parts)


if __name__ == '__main__':
    if not WRAP:
        sys.exit('NS_WRAP fehlt (Loopback-Hülle)')
    print('Protokolle: ' + SP + '/logs', flush=True)
    names = [n for n in MUT if any(n.startswith(o + ' ') for o in sys.argv[1:])] if sys.argv[1:] else list(MUT)
    with ThreadPoolExecutor(int(os.environ.get('MUT_PAR', '3'))) as ex:
        for line in ex.map(one, names):
            print(line, flush=True)
