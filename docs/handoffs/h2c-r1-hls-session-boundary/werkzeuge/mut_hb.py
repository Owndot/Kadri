"""Gezielte Rückbauten H2-C R1 · Sitzungsgrenze über MP4 und HLS: je Rückbau eine Kopie des Arbeitsbaums, jede Ersetzung
genau einmal, Neubau, benannte Prüfer gegen den PRODUKTBAU (dist/chrome). Erkannt = mindestens ein benannter Prüfer endet mit
Exit != 0 und meldet mindestens ein FAIL.
Aufruf aus der Repo-Wurzel:
  NS_WRAP=<loopback-huelle.sh> AUDIT_ROOT=<arbeitsbaum audit 97a9dd2> TMPDIR=<medienordner> \\
    python3 docs/handoffs/h2c-r1-hls-session-boundary/werkzeuge/mut_hb.py [HB-M…]
NS_WRAP: Hülle, die einen Befehl in einem eigenen Netz-Namespace (nur Loopback) startet (KADRI_EXT wird durchgereicht).
AUDIT_ROOT: unveränderter Auditbaum (für 'b:'-Prüfer = docs/handoffs/audit-h2c-session-lifecycle/bedienung.py, je Fall ein Lauf).
Prüferarten: h: eigener HLS-Prüfer (Fälle), b: Audit-Bedienung (Fall), s:/m: Sitzungs-/MP4-Prüfer, p: Testbau-Prüfer (Datei),
node: Modellprüfer.
TMPDIR: Medienordner mit kadri-h2c-{red,blue}-v1.mp4 und {red,blue}.ts (Audit-README), dort legt der HLS-Prüfer seine Segmente ab."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.getcwd()
WRAP = os.environ.get('NS_WRAP', '')
AUDIT = os.environ.get('AUDIT_ROOT', '')
SP = tempfile.mkdtemp(prefix='kadri-muthb-')
C040, C125, C170, C230 = 'src/040-quellen-netzwerk.js', 'src/125-player-hls.js', 'src/170-player-laden.js', 'src/230-player-vorschau.js'
MUT = {
  'HB-M1 hls.js sendet an dieselbe Origin immer mit Sitzung (wie XHR, Weiterleitung folgen)': (
      [(C125, "if (tk.cred !== 'same-origin') return new Request(url, Object.assign({}, init, { credentials: 'omit', redirect: 'follow' }));",
        "if (tk.cred !== 'same-origin') return new Request(url, Object.assign({}, init, { credentials: 'same-origin', redirect: 'follow' }));")],
      ['h:H-seg,H-key', 'b:segment'], 'Browser'),
  'HB-M2 nur Playlists über den geprüften Loader (Segmente, Init, Schlüssel über den Standard-XHR-Loader, Stand 4a75f97)': (
      [(C125, "return Object.assign(cfg, { loader, pLoader: loader, fLoader: loader,", "return Object.assign(cfg, { pLoader: loader,")],
      ['h:H-seg,H-key', 'b:segment'], 'Browser'),
  'HB-M3 anonymer HLS-Versand an fremde Origin senkt die Entscheidung nicht': (
      [(C125, "const tk = session ? session.take(url, m4sameOrigin(url), !!follow) : { cred: 'omit', open: false };",
        "const tk = !m4sameOrigin(url) ? { cred: 'omit', open: false } : session ? session.take(url, true, !!follow) : { cred: 'omit', open: false };")],
      ['h:H-seg,H-switch'], 'Browser'),
  'HB-M4 angemeldeter HLS-Abruf folgt Weiterleitungen': (
      [(C125, "{ credentials: 'same-origin', redirect: 'error' }", "{ credentials: 'same-origin', redirect: 'follow' }")],
      ['h:H-sessredir'], 'Browser'),
  'HB-M5 Vorschau mit eigener Freigabe ohne Sitzungsentscheidung (Standardloader, Stand 4a75f97)': (
      [(C230, """        const hp = new Hls(hlsSafeConfig({ enableWorker: false, autoStartLoad: false, startLevel: 0,
          maxBufferLength: 2, maxMaxBufferLength: 4, backBufferLength: 0 },
          guardedHlsLoader(allowed, (context) => !activePreview() || recoverHlsLevel(hp, context, allowed, pv, true), null, openingSession())));""",
        """        const hp = new Hls({ enableWorker: false, autoStartLoad: false, startLevel: 0,
          maxBufferLength: 2, maxMaxBufferLength: 4, backBufferLength: 0,
          pLoader: Hls.DefaultConfig.loader });""")],
      ['h:H-seg'], 'Browser'),
  'HB-M6 MP4: Probenbefund unter dem Modus vor take (Stand 4a75f97, zweiter Abruf bei ignorierter Range)': (
      [(C040, "    if (session && tk && tk.cred !== 'same-origin') key = probeKey(ukey, 'omit');\n", ""),
       (C040, "function probeMode(session, ukey) { return session && (session.cred !== 'same-origin' || !m4sameOrigin(ukey)) ? 'omit' : 'same-origin'; }",
        "function probeMode(session, ukey) { return session && session.cred !== 'same-origin' ? 'omit' : 'same-origin'; }")],
      ['b:full', 'node:h2c_session_gate_check.js'], 'Browser'),
  'HB-M7 Manifest folgt angemeldet Weiterleitungen, Antwort wird ohne Kettenprüfung abgeschlossen (Typ immer basic)': (
      [(C125, "const settle = (fin, r) => { if (!done) { done = true; session.settle(tk, fin, r); } };",
        "const settle = (fin, r) => { if (!done) { done = true; session.settle(tk, fin || url, { type: 'basic' }); } };")],
      ['h:H-mhop'], 'Browser'),
  'HB-M8 jeder Abruf des Hauptplayers folgt angemeldet Weiterleitungen (nicht nur das Manifest)': (
      [(C125, "hlsRequest(session, context.url, init, !!follow && context.type === 'manifest')", "hlsRequest(session, context.url, init, !!follow)")],
      ['h:H-sessredir'], 'Browser'),
  'HB-M9 Manifest ohne Weiterleitungsfreigabe (Stand 7e4d59e: angemeldete Weiterleitung bricht die Wiedergabe ab)': (
      [(C170, "}, openingSession(), true)));", "}, openingSession())));")],
      ['h:H-mredir', 'p:test_p2_hls_url_length.py'], 'Browser'),
}


def run_check(d, chk):
    if chk.startswith('node:'):
        r = subprocess.run(['node', 'tests/' + chk[5:]], cwd=d, capture_output=True, text=True, timeout=600)
        out = r.stdout + r.stderr; lines = out.splitlines()
        return r.returncode, [l for l in lines if l.startswith('FAIL')], ([l for l in lines if l.startswith('RESULT')] or [''])[-1], out
    kind, only = chk.split(':', 1)
    if kind == 'b':
        if not AUDIT:
            return 0, [], 'AUDIT_ROOT fehlt – nicht gemessen', ''
        cmd = ['bash', WRAP, 'python3', '-u', AUDIT + '/docs/handoffs/audit-h2c-session-lifecycle/bedienung.py', only]
        cwd, env = AUDIT, dict(os.environ, KADRI_EXT=d + '/dist/chrome', PYTHONPATH=AUDIT + '/tests')
    elif kind == 'p':
        # Testbau-Prüfer (dist/test bzw. Quelltext der Kopie), ohne Fallfilter
        cmd = ['bash', WRAP, 'python3', '-u', only]
        cwd, env = d + '/tests', dict(os.environ, KADRI_EXT=d + '/dist/test')
    else:
        cmd = ['bash', WRAP, 'python3', '-u', {'h': 'test_h2c_hls_session_ext.py', 's': 'test_h2c_session_ext.py', 'm': 'test_h2c_mp4_ext.py'}[kind]]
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
