"""Gegenmutationen H2-C: je Mutation Kopie des Arbeitsbaums, jede Ersetzung genau einmal, Neubau (--test), benannte Prüfer
gegen den PRODUKTBAU (dist/chrome). Erkannt = ein benannter Prüfer endet mit Exit != 0 und meldet mindestens ein FAIL."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
# Aufruf aus der Wurzel des Repos: NS_WRAP=<loopback-huelle.sh> python3 docs/handoffs/h2c-controlled-mp4/werkzeuge/mut_c.py [C-M…]
# NS_WRAP: Hülle, die einen Befehl in einem eigenen Netz-Namespace (nur Loopback) mit xvfb startet (wie bei allen
# Browserprüfern dieses Repos). Protokolle je Mutation unter dem ausgegebenen Temp-Ordner (logs/).
ROOT = os.getcwd()
WRAP = os.environ.get('NS_WRAP', '')
SP = tempfile.mkdtemp(prefix='kadri-mutc-')
C040, C127, C170 = 'src/040-quellen-netzwerk.js', 'src/127-player-mp4.js', 'src/170-player-laden.js'
MUT = {
  'C-M1 angemeldete Typprobe wieder zugelassen (authProbeUseful wahr)': (
      [(C040, "function authProbeUseful() { return NATIVE_NET_START; }", "function authProbeUseful() { return true; }")], ['g:L1']),
  'C-M2 nativer Rückfall bei Ablehnung (Element bekommt die Netzadresse)': (
      [(C170, "          showInd('MP4 nicht kontrolliert abspielbar – ' + why);\n          tryNext();", "          showInd('MP4 nicht kontrolliert abspielbar – ' + why);\n          vid.src = u; vid.play().catch(() => {});")], ['g:E3,E4', 'node:h2b_native_decision_check.js']),
  'C-M3 Content-Range-Prüfung entfernt': (
      [(C127, "        if (lo >= this.total || a !== lo || b !== want - 1) { drop(); throw m4no('Content-Range passt nicht zur Anfrage', 'range'); }\n", "")], ['g:E3']),
  'C-M4 Validatoren nicht geprüft (kein If-Range, kein Vergleich)': (
      [(C127, "      if (!first && same && this.val && this.val.strong) headers['If-Range'] = this.val.etag;\n", ""),
       (C127, "        else if (val.etag !== this.val.etag || val.lm !== this.val.lm || val.typ !== this.val.typ) { drop(); throw m4no('Quelle geändert (Validator)', 'changed'); }\n", "")], ['g:E2']),
  'C-M5 ignorierte Range: Antwortkörper nicht abgebrochen': (
      [(C127, "        if (r.status !== 206) {\n          drop();\n", "        if (r.status !== 206) {\n")], ['g:E4']),
  'C-M6 Spulen bricht den laufenden Abruf nicht ab': (
      [(C127, "      try { if (this.ac) this.ac.abort(); } catch (e) {}\n      this.seekTo = t;", "      this.seekTo = t;")], ['g:E9,E10', 'node:h2c_mp4_ctl_check.js']),
  'C-M7 Abbruch im Körper nicht als vorübergehend gewertet': (
      [(C127, "          try { x = await rd.read(); } catch (e) {\n            if (timedOut) throw m4no('Zeitüberschreitung', 'transient');\n            if (ac.signal.aborted || !this.live(ep)) throw m4abort();\n            throw m4no('Verbindung abgebrochen', 'transient');\n          }",
        "          x = await rd.read();")], ['g:E5', 'node:h2c_mp4_ctl_check.js']),
  'C-M8 Typerkennung (HLS/MPD-Sniff) entfernt': (
      [(C127, "    if (t === 'hls' || t === 'dash') return t;\n    if (b[0] === 0x1a", "    if (b[0] === 0x1a")], ['g:E1,E1b']),
  'C-M9 blob:-Adresse nicht freigegeben': (
      [(C127, "          try { URL.revokeObjectURL(url); } catch (e) {}   // blob: nur für genau diese Zuweisung\n", "")], ['node:h2c_mp4_ctl_check.js']),
  'C-M10 fremde Quelle mit Sitzung (credentials include)': (
      [(C127, "credentials: same ? 'same-origin' : 'omit'", "credentials: 'include'")], ['m:B2']),
  'C-M11 Filmkopfgrenze 64 MiB statt 16 MiB': (
      [(C127, "moov: 16 << 20,", "moov: 64 << 20,")], ['g:E6']),
  'C-M12 Schließen bricht den laufenden Abruf nicht ab': (
      [(C127, "      clearInterval(this.tick);\n      try { if (this.ac) this.ac.abort(); } catch (e) {}\n", "      clearInterval(this.tick);\n")], ['g:E8,E11']),
  'C-M13 Tonspur um 100 ms verschoben (Fragmentzeit)': (
      [(C127, "      const base = tr.s.dts[t.p.a] + tr.dshift;\n", "      const base = tr.s.dts[t.p.a] + tr.dshift + (tr.handler === 'soun' ? Math.round(0.1 * tr.scale) : 0);\n")], ['a:']),
  'C-M14 Befund der Typprobe (Range ignoriert) nicht genutzt – zweiter Abruf': (
      [(C170, "      if (mediaProbeNoRange(u)) {", "      if (false && mediaProbeNoRange(u)) {")], ['g:E4b']),
}


def run_check(d, chk):
    if chk.startswith('node:'):
        r = subprocess.run(['node', 'tests/' + chk[5:]], cwd=d, capture_output=True, text=True, timeout=600)
        out = r.stdout + r.stderr; lines = out.splitlines()
        return r.returncode, [l for l in lines if l.startswith('FAIL')], ([l for l in lines if l.startswith('RESULT')] or [''])[-1], out
    kind, only = chk.split(':', 1)
    # a: Bild-Ton-Messung nur im Testbau möglich (offenes Shadow-DOM, siehe test_h2c_av_sync_ext.py)
    env = dict(os.environ, KADRI_EXT=d + ('/dist/test' if kind == 'a' else '/dist/chrome'), H2C_ONLY=only)
    cmd = ['bash', WRAP, 'python3', '-u', {'g': 'test_h2c_guard_ext.py', 'm': 'test_h2c_mp4_ext.py', 'a': 'test_h2c_av_sync_ext.py'}[kind]]
    try:
        r = subprocess.run(cmd, cwd=d + '/tests', capture_output=True, text=True, env=env, timeout=1200)
        out, rc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = str(e.stdout or ''), 124
    lines = out.splitlines()
    fails = [l for l in lines if re.match(r'^\s*FAIL', l)]
    res = [l for l in lines if l.startswith('ERGEBNIS')]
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
        parts.append('%s rc=%d %s FAIL=%d%s' % (c, rc, res, len(fails), (' [' + fails[0][5:150] + ']') if fails else ''))
    shutil.rmtree(d, ignore_errors=True)
    return ('ERKANNT' if det else 'NICHT ERKANNT') + ' | ' + name + ' | aktiv=' + str(act) + ' | ' + ' | '.join(parts)


if __name__ == '__main__':
    if not WRAP:
        sys.exit('NS_WRAP fehlt (Loopback-Hülle)')
    print('Protokolle: ' + SP + '/logs', flush=True)
    only = sys.argv[1:] or list(MUT)
    names = [n for n in MUT if any(n.startswith(o + ' ') for o in only)] if sys.argv[1:] else list(MUT)
    with ThreadPoolExecutor(4) as ex:
        for line in ex.map(one, names):
            print(line, flush=True)
