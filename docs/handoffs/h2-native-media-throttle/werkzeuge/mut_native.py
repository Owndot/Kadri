"""Gegenmutationen H2-Korrektur (native Medien): je Mutation Kopie des Arbeitsbaums, jede Ersetzung genau einmal, Neubau (Testfassung), benannte Prüfer.
Erkannt = mindestens ein benannter Prüfer endet mit Exit != 0 und meldet mindestens ein FAIL (Absturz ohne FAIL zählt nicht).
Browserprüfer laufen je in einem eigenen Netz-Namespace (ns.sh), daher parallel."""
import os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
# Aufruf aus der Wurzel des Repos: NS_WRAP=<ns.sh> HELPER_HOST_DIR=<helper> python3 docs/handoffs/h2-native-media-throttle/werkzeuge/mut_native.py [N-M…]
# NS_WRAP: Hülle, die einen Befehl in einem eigenen Netz-Namespace (nur Loopback) mit xvfb startet (wie bei allen Browserprüfern dieses Repos).
import tempfile
ROOT = os.getcwd()
WRAP = os.environ.get('NS_WRAP', '')
SP = tempfile.mkdtemp(prefix='kadri-mutn-')
HB = os.environ.get('HELPER_HOST_DIR', '')
C170, C040, C230, C180, C038, C060, C065, BG, PRE = ('src/170-player-laden.js', 'src/040-quellen-netzwerk.js', 'src/230-player-vorschau.js',
    'src/180-player-bedienung.js', 'src/038-dash-manifest.js', 'src/060-quellen-zuordnung.js', 'src/065-media-registry.js', 'chrome/background.js', 'chrome/prelude.js')
MUT = {
  'N-M1 Start und Ende zusammen freigegeben (frühere Vereinigung)': ([
      (C170, "return Promise.resolve(sc.h.set([k])).then(", "return Promise.resolve(sc.h.set(Array.from(new Set([k, scopeKey(st.cur)])))).then("),
      (BG, "SCOPE_URLS = 1,", "SCOPE_URLS = 2,"), (BG, "if (urls.length !== SCOPE_URLS ||", "if (urls.length > SCOPE_URLS ||")],
      ['rol:N2,N3,N5']),
  'N-M2 Element lädt die Startadresse statt der beobachteten Endadresse': ([(C170, "const nativeSrcOf = (u) => { if (!scopeNeeded) return u; const f = mediaProbeFinal(u); return f || u; };",
      "const nativeSrcOf = (u) => u;")], ['node:tests/h2n_scope_model_check.js', 'rol:N2']),
  'N-M3 Hintergrund nimmt mehrere Adressen je Port': ([(BG, "if (urls.length !== SCOPE_URLS ||", "if (urls.length > 4 ||")], ['node:tests/h2_scope_bg_check.js']),
  'N-M4 keine Exklusivität je Tab': ([(BG, "      for (const [p, h] of scopeHeld) if (p !== me && h.tab === tab && h.url !== urls[0]) return false;   // eine Adresse je Tab\n", "")],
      ['node:tests/h2_scope_bg_check.js']),
  'N-M5 Vorschau übernimmt trotz nativ ladendem Hauptelement': ([(C170, "      if (st.nativeOn) return Promise.resolve(st.nativeScopeHas(u));\n", "")], ['node:tests/h2n_scope_model_check.js']),
  'N-M6 Freigabe endet vor dem Entladen': ([(C170, "      unloadNative();   // erst entladen, dann die Freigabe beenden\n      if (!sc) return;\n      st.scope = null;\n      try { sc.h.close(); } catch (e) {}",
      "      if (sc) { st.scope = null; try { sc.h.close(); } catch (e) {} }\n      unloadNative();\n      if (!sc) return;")], ['node:tests/h2n_scope_model_check.js']),
  'N-M7 Verlust: schließen vor dem Entladen': ([(C170, "      const main = st.nativeOn && st.mode === 'own' && !st.hls;\n", "      const main = st.nativeOn && st.mode === 'own' && !st.hls;\n      try { sc.h.close(); } catch (e) {}\n")],
      ['node:tests/h2n_scope_model_check.js']),
  'N-M8 Hook trennt vor onLost': ([(PRE, "        if (lost) { try { lost(); } catch (e) {} }\n        cut();", "        cut();\n        if (lost) { try { lost(); } catch (e) {} }")], ['node:tests/h2_scope_hook_check.js']),
  'N-M9 Hintergrund entfernt Regeln beim Fehlschlag sofort': ([(BG, "    reply({ t: ok && !gone ? 'ok' : 'fail', q: m.q });", "    reply({ t: ok && !gone ? 'ok' : 'fail', q: m.q }); if (!ok) { finish(); try { port.disconnect(); } catch (e) {} }")],
      ['node:tests/h2_scope_bg_check.js']),
  'N-M10 Eingrenzung nur nach canPlayType': ([(C170, "const scopeNeeded = IS_KADRI && (nativeHls || !!scopeHook());", "const scopeNeeded = IS_KADRI && nativeHls;")], ['node:tests/h2n_scope_model_check.js']),
  'N-M11 Endadresse ohne Zielprüfung': ([(C170, "      if (!playbackAllowed(src)) { tryNext(); return; }\n", ""), (C170, "if (!ok || !playbackAllowed(u) || !playbackAllowed(src))", "if (!ok || !playbackAllowed(u))")],
      ['node:tests/h2n_scope_model_check.js']),
  'N-M12 Vorschau lädt die Startadresse': ([(C230, "        pv.src = st.nativeSrcOf(u);", "        pv.src = u;"), (C230, "pvs.src = st.cur; pv.src = st.nativeSrcOf(st.cur); pvs.key = key; return;", "pvs.src = st.cur; pv.src = st.cur; pvs.key = key; return;")],
      ['rol:N8']),
}


def run_check(d, chk):
    kind, arg = chk.split(':', 1)
    env = dict(os.environ, KADRI_EXT=d + '/dist/test', HELPER_HOST_DIR=HB)
    if kind == 'node':
        cmd, cwd = ['node', arg], d
    elif kind == 'py':
        cmd, cwd = ['python3', arg], d
    elif kind == 'br':
        cmd, cwd = ['bash', WRAP, 'python3', '-u', os.path.basename(arg)], d + '/tests'
    elif kind == 'rol':
        env.update(H2N_ONLY=arg)
        cmd, cwd = ['bash', WRAP, 'python3', '-u', 'test_h2n_native_roles_ext.py'], d + '/tests'
    else:
        env.update(H2_ONLY=arg, H2_FAST='1')
        cmd, cwd = ['bash', WRAP, 'python3', '-u', 'test_h2_media_scope_ext.py'], d + '/tests'
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env, timeout=900)
        out, rc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = (e.stdout or b'').decode() if isinstance(e.stdout, bytes) else (e.stdout or ''), 124
    # FAIL-Zeilen bzw. eine benannte Zusicherung (assert-Prüfer wie dash_bind_check.js)
    fails = [l for l in out.splitlines() if re.match(r'^\s*FAIL', l) or l.startswith('AssertionError')]
    res = [l for l in out.splitlines() if re.match(r'^(ERGEBNIS|RESULT|SUMMARY)', l)]
    return rc, fails, (res[-1] if res else ''), out


def one(name):
    reps, checks = MUT[name]
    d = os.path.join(SP, re.sub(r'\W+', '_', name.split()[0]))
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run('git ls-files -co --exclude-standard -z | grep -zv "^dist/" | xargs -0 tar -cf - | tar -xf - -C ' + d, shell=True, cwd=ROOT, check=True)
    for f, a, b in reps:
        p = os.path.join(d, f); s = open(p).read()
        if s.count(a) != 1:
            return 'ANKER %s | %s | %s %d' % (name, f, a[:60], s.count(a))
        open(p, 'w').write(s.replace(a, b))
    b = subprocess.run(['node', 'tools/build.js', '--test'], cwd=d, capture_output=True, text=True)
    if b.returncode:
        return 'BAU-FEHLER | ' + name + ' | ' + b.stderr[-200:]
    # Aktivierungsnachweis: mutierter Text im gebauten Inhalts- bzw. Hintergrundskript (für src/ und chrome/)
    act = []
    for f, a, bb in reps:
        if f.startswith('src/') or f.startswith('chrome/'):
            built = open(os.path.join(d, 'dist/test', 'background.js' if f == BG else 'content.js')).read()
            act.append(bb.strip()[:40] in built if bb.strip() else a.strip()[:40] not in built)
    parts, det = [], False
    os.makedirs(SP + '/logs', exist_ok=True)
    for c in checks:
        rc, fails, res, out = run_check(d, c)
        open(SP + '/logs/' + re.sub(r'\W+', '_', name.split()[0]) + '_' + re.sub(r'\W+', '_', c) + '.txt', 'w').write(out)
        if rc != 0 and fails:
            det = True
        parts.append('%s rc=%d %s FAIL=%d%s' % (c, rc, res, len(fails), (' [' + fails[0][5:90] + ']') if fails else ''))
    shutil.rmtree(d, ignore_errors=True)
    return ('ERKANNT' if det else 'NICHT ERKANNT') + ' | ' + name + ' | aktiv=' + str(all(act) if act else 'n/a') + ' | ' + ' | '.join(parts)


if __name__ == '__main__':
    only = sys.argv[1:] or list(MUT)
    names = [n for n in MUT if any(n.startswith(o) for o in only)]
    with ThreadPoolExecutor(3) as ex:
        for line in ex.map(one, names):
            print(line, flush=True)
